// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "GameScreen.h"
#include "ForeignEntryLog.h"
#include "Perf.h"
#include "App.h"
#include "Settings.h"
#include "Music.h"
#include "Cheats.h"
#include "Game.h"
#include "GamePlayer.h"
#include "Hud.h"
#include "nodeObjs/noShip.h"
#include "buildings/nobHarborBuilding.h"
#include "factories/BuildingFactory.h"
#include "nodeObjs/noFlag.h"
#include "pathfinding/FindPathForRoad.h"
#include "helpers/EnumRange.h"
#include "postSystem/PostManager.h"
#include "addons/const_addons.h"
#include "gameData/MapConsts.h"
#include "gameData/TerrainDesc.h"
#include "gameData/WorldDescription.h"
#include <iostream>
#include <map>
#include <optional>
#include "gameTypes/BuildingQuality.h"
#include "gameData/BuildingProperties.h"
#include "buildings/nobBaseWarehouse.h"
#include "buildings/nobMilitary.h"
#include "buildings/nobUsual.h"
#include "buildings/noBuildingSite.h"
#include "figures/nofBuildingWorker.h"
#include "buildings/nobShipYard.h"
#include "Names.h"
#include "Loader.h"
#include "RttrConfig.h"
#include "ViewState.h"
#include "files.h"
#include "Savegame.h"
#include "menu/Menus.h"
#include "Campaign.h"
#include "gameData/GameLoader.h"
#include "ogl/glAllocator.h"
#include "libsiedler2/libsiedler2.h"
#include "world/GameWorld.h"
#include "world/GameWorldViewer.h"
#include "gameData/GameConsts.h"
#include "s25util/Log.h"
#include <boost/filesystem.hpp>
#include <algorithm>
#include "nodeObjs/noFlag.h"
#include <cmath>

namespace bfs = boost::filesystem;

namespace weiler {

namespace {
/// Game data folder (<RTTR_GAME>) whose start files are loaded; empty if none
bfs::path gStartFilesOf;
} // namespace

bool ensureStartFilesLoaded()
{
    // Loaded again when <RTTR_GAME> points to another folder (switching between the original data and the free
    // world): the loader reloads every file whose resolved path changed and keeps the others
    const bfs::path game = RTTRCONFIG.expandPath("<RTTR_GAME>");
    if(!gStartFilesOf.empty() && gStartFilesOf == game)
        return true;
    static bool allocator = false;
    if(!allocator)
    {
        libsiedler2::setAllocator(new GlAllocator());
        allocator = true;
    }
    gStartFilesOf.clear();
    LOADER.initResourceFolders();
    if(!LOADER.loadFilesAtStart())
        return false;
    gStartFilesOf = game;
    return true;
}

GameScreen::GameScreen(App& app, std::unique_ptr<Session> session)
    : Screen(app), session_(std::move(session)), view_(app.batch(), app.atlas())
{
    GameLoader loader(LOADER, session_->gamePtr());
    if(!loader.load())
        throw std::runtime_error("Could not load the graphics of the game");
    app.atlas().preloadGameSprites();
    GameWorld& world = session_->world();
    gwv_ = std::make_unique<GameWorldViewer>(session_->getPlayerId(), world);
    // Post messages of the local player (notifications, missions)
    if(!world.getPostMgr().getPostBox(session_->getPlayerId()))
        world.getPostMgr().addPostBox(session_->getPlayerId());
    cheats_ = std::make_unique<Cheats>(world, *session_);
    session_->setGameInterface(this);
    view_.cam.screenW = app.width();
    view_.cam.screenH = app.height();
    view_.cam.zoom = std::clamp(app.uiScale(), 1.f, 6.f);
    view_.setViewer(gwv_.get());
    minimap_.init(*gwv_);
    const MapPoint hq = world.getPlayer(session_->getPlayerId()).getHQPos();
    view_.centerOn(hq.isValid() ? hq : MapPoint(world.getSize().x / 2, world.getSize().y / 2));
    VIEWSTATE.playerId = session_->getPlayerId();
    VIEWSTATE.onDestroyBuilding = [this](MapPoint pt) { session_->DestroyBuilding(pt); };
    VIEWSTATE.onToggleHumanAIPlayer = [this] { session_->toggleLocalAI(); };
    hud_ = std::make_unique<Hud>(*this, app_);
    session_->setLuaMessageHandler([this](const LuaMessage& msg) { hud_->showLuaMessage(msg); });
    session_->onChapterCompleted = [this](const std::string& campaignId, unsigned chapter) {
        if(chapter > 0)
            completeMission(campaignId, chapter - 1);
    };
    // Every game is recorded (commands of all players) so that a problem can be replayed exactly; the newest 5
    // recordings are kept
    const bfs::path recording = session_->startRecording(RTTRCONFIG.expandPath(s25::folders::replays));
    if(!recording.empty())
        LOG.write("Spielaufzeichnung: %1%\n") % recording.string();
    foreignLog_ = std::make_unique<ForeignEntryLog>(
      *session_, [](const std::string& line) { LOG.write("%1%\n") % line; }, session_->getPlayerId());
    lastAutosave_ = app.time();
    app.music().play(Music::Context::Game);
}

GameScreen::~GameScreen()
{
    VIEWSTATE.onDestroyBuilding = nullptr;
    VIEWSTATE.onToggleHumanAIPlayer = nullptr;
    if(session_)
        session_->setGameInterface(nullptr);
    if(gwv_)
        gwv_->setTerrainObserver(nullptr);
}

unsigned GameScreen::localPlayer() const
{
    return session_->getPlayerId();
}

void GameScreen::setSpeedFactor(unsigned f)
{
    speedFactor_ = std::clamp(f, 1u, 8u);
}

void GameScreen::setPaused(bool p)
{
    paused_ = p;
    VIEWSTATE.paused = p;
}

void GameScreen::jumpTo(MapPoint pt)
{
    view_.centerOn(pt);
}

void GameScreen::runGame(double dt)
{
    const auto baseLen = SPEED_GF_LENGTHS[session_->game().ggs_.speed];
    const double gfLen = std::chrono::duration<double>(baseLen).count() / speedFactor_;
    if(!paused_ && !session_->isFinished())
    {
        accum_ += dt;
        // Simulation budget per frame: a slow game frame (AI planning) delays the following ones to the next
        // frames instead of stalling this one; the game catches up when there is time. More than a quarter
        // second behind: drop time (the device is too slow for this speed).
        const auto budget = std::chrono::milliseconds(6);
        perf::Scope timeSim(perf::Phase::Sim);
        const auto start = std::chrono::steady_clock::now();
        while(accum_ >= gfLen)
        {
            const auto gfStart = std::chrono::steady_clock::now();
            session_->runGF();
            const auto gfEnd = std::chrono::steady_clock::now();
            perf::gameFrame(std::chrono::duration<double, std::milli>(gfEnd - gfStart).count());
            accum_ -= gfLen;
            // Not in the test mode: its pictures must not depend on the speed of the computer
            if(gfEnd - start > budget && !app_.testMode())
                break;
        }
        accum_ = std::min(accum_, std::max(gfLen, 0.25));
    }
    VIEWSTATE.gfLength = std::chrono::milliseconds(std::max<long>(1, std::lround(gfLen * 1000)));
    // Interpolation within the current game frame (a backlog would extrapolate figures beyond their target)
    VIEWSTATE.frameTime = std::chrono::milliseconds(std::lround(std::min(accum_, gfLen) * 1000));
    // Global animations (trees, flags) follow the clock; the test mode uses its own clock (reproducible pictures)
    const auto now = app_.testMode() ? ViewState::Clock::time_point(std::chrono::milliseconds(app_.timeMs())) :
                                       ViewState::Clock::now();
    VIEWSTATE.lastTime = now - VIEWSTATE.frameTime;
    VIEWSTATE.currentGF = session_->getGF();
}

void GameScreen::update(double dt)
{
    // Result of a savegame written in the background
    if(saving_.valid() && saving_.wait_for(std::chrono::seconds(0)) == std::future_status::ready)
    {
        if(!saving_.get())
            hud_->toast("Speichern fehlgeschlagen");
        saving_ = {};
    }
    view_.cam.screenW = app_.width();
    view_.cam.screenH = app_.height();
    runGame(dt);
    hud_->update(dt);
    minimap_.update(4);
    // Autosave every 5 minutes of real time
    if(app_.time() - lastAutosave_ > 300)
    {
        lastAutosave_ = app_.time();
        saveTo((RTTRCONFIG.expandPath(s25::folders::save) / "autosave.sav").string());
    }
}

void GameScreen::draw()
{
    {
        perf::Scope timeWorld(perf::Phase::World);
        view_.draw(app_.timeMs());
    }
    hud_->draw();
}

void GameScreen::onPointer(const PointerEvent& ev)
{
    hud_->onPointer(ev);
}

void GameScreen::onWheel(float x, float y, float delta)
{
    hud_->onWheel(x, y, delta);
}

void GameScreen::onKey(SDL_Keycode key, bool down)
{
    hud_->onKey(key, down);
}

bool GameScreen::onBack()
{
    return hud_->onBack();
}

void GameScreen::onSuspend()
{
    session_->flushRecording();
    saveTo((RTTRCONFIG.expandPath(s25::folders::save) / "autosave.sav").string());
}

bool GameScreen::saveTo(const std::string& path)
{
    // The game state is copied now; compressing and writing run on a worker thread (no hitch at autosave)
    const auto t0 = std::chrono::steady_clock::now();
    boost::system::error_code ec;
    bfs::create_directories(bfs::path(path).parent_path(), ec);
    saving_ = session_->saveInBackground(path);
    writeSaveInfo(path, app_.paths().dataSet);
    const auto t1 = std::chrono::steady_clock::now();
    // Picture for the savegame lists (encoded on a worker thread as well)
    app_.saveThumbnail(bfs::path(path).replace_extension(".png").string());
    const auto t2 = std::chrono::steady_clock::now();
    auto ms = [](auto a, auto b) { return static_cast<long>(std::chrono::duration<double, std::milli>(b - a).count()); };
    std::cout << "[time] save: snapshot " << ms(t0, t1) << " ms, picture " << ms(t1, t2) << " ms on the main thread"
              << std::endl;
    return true;
}

bool GameScreen::loadFrom(const std::string& path)
{
    // The file is read completely first: a damaged savegame keeps the running game
    // Shared holder: the start function has to be copyable, it runs once
    auto save = std::make_shared<std::unique_ptr<Savegame>>();
    try
    {
        *save = Session::readSave(path);
    } catch(const std::exception& e)
    {
        std::cerr << e.what() << std::endl;
        hud_->toast("Spielstand ist beschädigt und kann nicht geladen werden.");
        return false;
    }
    startGame(app_, [save, path] { return Session::loadGame(std::move(*save), path); });
    return true;
}

bool GameScreen::switchDataSet(DataPaths::DataSet set)
{
    // Graphics and game logic are separate: the game is saved, the other data set is loaded and the savegame
    // continues there (same game frame, buildings, figures). The savegame stays as a fallback.
    if(!app_.paths().has(set) || set == app_.paths().dataSet)
        return false;
    const std::string path = (RTTRCONFIG.expandPath(s25::folders::save) / "datasetswitch.sav").string();
    Session::waitForSaves();
    boost::system::error_code ec;
    bfs::create_directories(bfs::path(path).parent_path(), ec);
    if(!session_->save(path))
    {
        hud_->toast("Speichern fehlgeschlagen");
        return false;
    }
    writeSaveInfo(path, app_.paths().dataSet);
    std::cout << "Switching the game data at GF " << session_->getGF() << std::endl;
    // The view stays as it was: camera, zoom, speed and pause
    const gfx::Camera cam = view_.cam;
    const unsigned speed = speedFactor_;
    const bool paused = paused_;
    App& app = app_;
    startGame(
      app,
      [&app, set, path] {
          if(!app.switchDataSet(set))
              app.notify("Die andere Spielwelt ließ sich nicht laden.");
          return Session::loadGame(path);
      },
      [cam, speed, paused](GameScreen& screen) {
          screen.view().cam.x = cam.x;
          screen.view().cam.y = cam.y;
          screen.view().cam.zoom = cam.zoom;
          screen.setSpeedFactor(speed);
          screen.setPaused(paused);
      });
    return true;
}

void GameScreen::startTutorial(bool firstStart)
{
    hud_->startTutorial(firstStart);
}

bool GameScreen::quickSave()
{
    return saveTo((RTTRCONFIG.expandPath(s25::folders::save) / "quicksave.sav").string());
}

bool GameScreen::quickLoad()
{
    const bfs::path p = RTTRCONFIG.expandPath(s25::folders::save) / "quicksave.sav";
    if(!bfs::exists(p))
        return false;
    return loadFrom(p.string());
}

// GameInterface
void GameScreen::GI_PlayerDefeated(unsigned playerId)
{
    hud_->notifyDefeated(playerId);
}
void GameScreen::GI_UpdateMinimap(MapPoint) {}
void GameScreen::GI_FlagDestroyed(MapPoint pt)
{
    hud_->flagDestroyed(pt);
}
void GameScreen::GI_TreatyOfAllianceChanged(unsigned) {}
void GameScreen::GI_UpdateMapVisibility()
{
    view_.terrain().allChanged();
    minimap_.invalidateAll();
}
void GameScreen::GI_Winner(unsigned playerId)
{
    if(playerId == localPlayer())
        campaignMissionWon();
    hud_->notifyWinner(playerId, false);
}
void GameScreen::GI_TeamWinner(unsigned playerMask)
{
    // The core passes a bit mask of the winning team's players
    if(playerMask & (1u << localPlayer()))
        campaignMissionWon();
    hud_->notifyWinner(playerMask, true);
}

void GameScreen::completeMission(const std::string& campaignId, size_t mission)
{
    if(missionDone(app_.settings(), campaignId, mission))
        return;
    markMissionDone(app_.settings(), campaignId, mission);
    // The last chapter completes the campaign
    bool last = false;
    for(const Campaign& c : loadCampaigns(app_.paths().campaignDirs()))
    {
        if(c.id == campaignId)
            last = mission + 1 >= c.missionTitles.size();
    }
    hud_->toast("Kapitel " + std::to_string(mission + 1) + " geschafft. "
                + (last ? "Die Kampagne ist komplett." : "Das nächste Kapitel ist offen."));
}

void GameScreen::campaignMissionWon()
{
    // Missions won by conquest: the mission is found by its title (also after loading a savegame); missions always
    // have a script, a free game on the same map does not count
    if(!session_->hasScript())
        return;
    for(const Campaign& c : loadCampaigns(app_.paths().campaignDirs()))
    {
        for(size_t i = 0; i < c.missionTitles.size(); ++i)
        {
            if(c.missionTitles[i] == session_->title())
                completeMission(c.id, i);
        }
    }
}
void GameScreen::GI_StartRoadBuilding(MapPoint startPt, bool waterRoad)
{
    hud_->startRoad(startPt, waterRoad);
}
void GameScreen::GI_CancelRoadBuilding()
{
    hud_->cancelRoad();
}
void GameScreen::GI_BuildRoad() {}
Cheats& GameScreen::GI_GetCheats()
{
    return *cheats_;
}

std::unique_ptr<Screen> createGameScreen(App& app, std::unique_ptr<Session> session)
{
    return std::make_unique<GameScreen>(app, std::move(session));
}

void startGame(App& app, std::function<std::unique_ptr<Session>()> create, std::function<void(GameScreen&)> prepare)
{
    app.post([&app, create = std::move(create), prepare = std::move(prepare)] {
        app.releaseMenuBackdrop();
        app.closeScreen();
        try
        {
            auto screen = std::make_unique<GameScreen>(app, create());
            if(prepare)
                prepare(*screen);
            app.setScreen(std::move(screen));
        } catch(const std::exception& e)
        {
            std::cerr << "Could not start the game: " << e.what() << std::endl;
            app.setScreen(createMainMenu(app));
            app.notify("Das Spiel konnte nicht gestartet werden.");
        }
    });
}


// ---------------------------------------------------------------------------------------------------------------
// Test scripts

namespace {
bool parsePair(const std::string& s, int& a, int& b)
{
    const auto c = s.find(',');
    if(c == std::string::npos)
        return false;
    a = std::stoi(s.substr(0, c));
    b = std::stoi(s.substr(c + 1));
    return true;
}
std::string underscored(std::string s)
{
    std::replace(s.begin(), s.end(), ' ', '_');
    return s;
}

/// bld:<German name, spaces as _>[#n]: n-th own building or building site of that type
MapPoint findBuildingByName(const GamePlayer& me, std::string name)
{
    int nth = 0;
    const auto hash = name.rfind('#');
    if(hash != std::string::npos)
    {
        nth = std::stoi(name.substr(hash + 1));
        name.resize(hash);
    }
    const auto& reg = me.getBuildingRegister();
    std::vector<MapPoint> pts;
    for(unsigned i = 0; i < helpers::NumEnumValues_v<BuildingType>; ++i)
    {
        const auto bt = static_cast<BuildingType>(i);
        if(underscored(buildingName(bt)) != name)
            continue;
        if(BuildingProperties::isMilitary(bt))
        {
            for(const auto* b : reg.getMilitaryBuildings())
            {
                if(b->getBuildingType() == bt)
                    pts.push_back(b->getPos());
            }
        } else if(BuildingProperties::isWareHouse(bt))
        {
            for(const auto* b : reg.getStorehouses())
            {
                if(b->getBuildingType() == bt)
                    pts.push_back(b->getPos());
            }
        } else if(BuildingProperties::isUsual(bt))
        {
            for(const auto* b : reg.getBuildings(bt))
                pts.push_back(b->getPos());
        }
    }
    // Building sites after the finished buildings
    for(const auto* site : reg.getBuildingSites())
    {
        if(underscored(buildingName(site->getBuildingType())) == name)
            pts.push_back(site->getPos());
    }
    return nth < static_cast<int>(pts.size()) ? pts[static_cast<size_t>(nth)] : MapPoint::invalid();
}

/// Own military building with the most soldiers (tests of the garrison)
MapPoint fullestMilitary(const GamePlayer& me)
{
    MapPoint best = MapPoint::invalid();
    unsigned most = 0;
    for(const auto* b : me.getBuildingRegister().getMilitaryBuildings())
    {
        if(b->getNumTroops() > most)
        {
            most = b->getNumTroops();
            best = b->getPos();
        }
    }
    return best;
}
} // namespace

bool GameScreen::testPoint(const std::string& spec, float& x, float& y)
{
    const auto colon = spec.find(':');
    const std::string kind = spec.substr(0, colon), arg = spec.substr(colon + 1);
    const GameWorld& world = session_->world();
    const GamePlayer& me = world.getPlayer(localPlayer());
    MapPoint pt = MapPoint::invalid();
    int dx = 0, dy = 0;
    if(kind == "node")
    {
        int px, py;
        if(!parsePair(arg, px, py))
            return false;
        pt = MapPoint(static_cast<MapCoord>(px), static_cast<MapCoord>(py));
    } else if(kind == "hq" || kind == "found")
    {
        pt = kind == "hq" ? me.getHQPos() : testFound_;
        if(!arg.empty() && !parsePair(arg, dx, dy))
            return false;
    } else if(kind == "ship")
    {
        // A ship waiting for expedition orders first, else the first ship
        if(me.getShips().empty())
            return false;
        pt = me.getShips().front()->getPos();
        for(const noShip* ship : me.getShips())
        {
            if(ship->isWaitingForExpeditionInstructions())
            {
                pt = ship->getPos();
                break;
            }
        }
    } else if(kind == "hqflag" || kind == "foundflag")
    {
        const MapPoint base = kind == "hqflag" ? me.getHQPos() : testFound_;
        if(!base.isValid())
            return false;
        pt = world.getNeighbour(base, Direction::SouthEast);
    } else if(kind == "foundnb")
    {
        // Neighbour node of "found": foundnb:nw|ne|w|e|sw|se (exactly on the node)
        static const std::pair<const char*, Direction> dirs[] = {
          {"w", Direction::West},      {"nw", Direction::NorthWest}, {"ne", Direction::NorthEast},
          {"e", Direction::East},      {"se", Direction::SouthEast}, {"sw", Direction::SouthWest}};
        if(!testFound_.isValid())
            return false;
        for(const auto& d : dirs)
        {
            if(arg == d.first)
                pt = world.getNeighbour(testFound_, d.second);
        }
    } else if(kind == "bld")
    {
        pt = findBuildingByName(me, arg);
    } else if(kind == "mil")
    {
        pt = fullestMilitary(me);
    } else
        return false;
    if(!pt.isValid())
        return false;
    PointF p = view_.worldToScreen(view_.worldPosNear(pt));
    // Offsets in nodes (approximate, screen space)
    p.x += static_cast<float>(dx) * TR_W * view_.cam.zoom;
    p.y += static_cast<float>(dy) * TR_H * view_.cam.zoom;
    x = p.x;
    y = p.y;
    return x >= 0 && y >= 0 && x < static_cast<float>(app_.width()) && y < static_cast<float>(app_.height());
}

bool GameScreen::connectTestFlag(MapPoint flagPt)
{
    GameWorld& world = session_->world();
    const unsigned meId = localPlayer();
    std::vector<MapPoint> flags;
    for(const MapPoint p : world.getPointsInRadius(flagPt, 12))
    {
        const auto* flag = world.getSpecObj<noFlag>(p);
        if(p != flagPt && flag && flag->getPlayer() == meId)
            flags.push_back(p);
    }
    std::stable_sort(flags.begin(), flags.end(), [&](MapPoint a, MapPoint b) {
        return world.calcDistance(flagPt, a) < world.calcDistance(flagPt, b);
    });
    for(const MapPoint target : flags)
    {
        const std::vector<Direction> route = findPathForRoad(world, flagPt, target, false, 30);
        if(route.size() >= 2)
        {
            world.BuildRoad(static_cast<unsigned char>(meId), false, flagPt, route);
            return true;
        }
    }
    return false;
}

bool GameScreen::testCommand(const std::string& cmd, const std::vector<std::string>& args)
{
    GameWorld& world = session_->world();
    const unsigned meId = localPlayer();
    const GamePlayer& me = world.getPlayer(meId);
    auto arg = [&](size_t i) { return i < args.size() ? args[i] : std::string(); };
    if(cmd == "ff")
    {
        // Simulate game frames as fast as possible
        const unsigned n = static_cast<unsigned>(std::stoul(arg(0)));
        for(unsigned i = 0; i < n && !session_->isFinished(); ++i)
            session_->runGF();
        VIEWSTATE.currentGF = session_->getGF();
        return true;
    }
    if(cmd == "center")
    {
        if(arg(0) == "hq")
            jumpTo(me.getHQPos());
        else if(arg(0) == "found" && testFound_.isValid())
            jumpTo(testFound_);
        else if(arg(0) == "mil")
            jumpTo(fullestMilitary(me));
        else if(arg(0).rfind("bld:", 0) == 0)
        {
            const MapPoint pt = findBuildingByName(me, arg(0).substr(4));
            if(!pt.isValid())
                return false;
            jumpTo(pt);
        } else if(arg(0) == "ship")
        {
            if(me.getShips().empty())
                return false;
            std::cout << "[script] ships " << me.getShips().size() << std::endl;
            jumpTo(me.getShips().front()->getPos());
        }
        else
        {
            int px, py;
            if(!parsePair(arg(0), px, py))
                return false;
            jumpTo(MapPoint(static_cast<MapCoord>(px), static_cast<MapCoord>(py)));
        }
        return true;
    }
    if(cmd == "speed")
    {
        setSpeedFactor(static_cast<unsigned>(std::stoul(arg(0))));
        return true;
    }
    if(cmd == "zoom")
    {
        view_.zoomAt(app_.width() / 2.f, app_.height() / 2.f, std::stof(arg(0)));
        return true;
    }
    if(cmd == "findbq")
    {
        // Nearest visible own node (from the HQ or "found") with at least the given building quality
        static const std::pair<const char*, BuildingQuality> names[] = {{"flag", BuildingQuality::Flag},
                                                                        {"small", BuildingQuality::Hut},
                                                                        {"medium", BuildingQuality::House},
                                                                        {"large", BuildingQuality::Castle},
                                                                        {"mine", BuildingQuality::Mine},
                                                                        {"harbor", BuildingQuality::Harbor}};
        BuildingQuality want = BuildingQuality::Hut;
        for(const auto& n : names)
        {
            if(arg(0) == n.first)
                want = n.second;
        }
        // Options: from=hq|found|enemy|x,y min=<n> mil near=tree|granite|water res=coal|iron|gold|granite
        std::map<std::string, std::string> opt;
        for(size_t i = 1; i < args.size(); ++i)
        {
            const auto eq = args[i].find('=');
            opt[args[i].substr(0, eq)] = eq == std::string::npos ? "1" : args[i].substr(eq + 1);
        }
        MapPoint from = opt["from"] == "found" && testFound_.isValid() ? testFound_ : me.getHQPos();
        int fromX, fromY;
        if(parsePair(opt["from"], fromX, fromY))
            from = MapPoint(static_cast<MapCoord>(fromX), static_cast<MapCoord>(fromY));
        const bool towardEnemy = opt["from"] == "enemy";
        if(towardEnemy)
        {
            // Nearest enemy warehouse: the node closest to it is searched
            unsigned best = 100000;
            for(unsigned p = 0; p < world.getNumPlayers(); ++p)
            {
                if(p == meId || world.getPlayer(p).isDefeated())
                    continue;
                for(const auto* wh : world.getPlayer(p).getBuildingRegister().getStorehouses())
                {
                    const unsigned d = world.calcDistance(me.getHQPos(), wh->getPos());
                    if(d < best)
                    {
                        best = d;
                        from = wh->getPos();
                    }
                }
            }
        }
        const unsigned minDist = opt["min"].empty() ? 2u : static_cast<unsigned>(std::stoul(opt["min"]));
        const bool needMil = !opt["mil"].empty();
        const std::string near = opt["near"];
        const std::string res = opt["res"];
        auto resourcesNear = [&](MapPoint pt) {
            unsigned n = 0;
            for(const MapPoint p : world.getPointsInRadius(pt, 4))
            {
                const noBase* o = world.getNO(p);
                if(near == "tree" && o && o->getType() == NodalObjectType::Tree)
                    ++n;
                else if(near == "granite" && o && o->getType() == NodalObjectType::Granite)
                    n += 2;
                else if(near == "water" && world.isWaterPoint(p))
                    ++n;
                else if(near == "mountain")
                {
                    const auto& desc = world.getDescription();
                    if(desc.get(world.getNode(p).t1).kind == TerrainKind::Mountain)
                        ++n;
                }
            }
            return n;
        };
        MapPoint best = MapPoint::invalid();
        unsigned bestDist = 1000;
        for(unsigned yy = 0; yy < world.getHeight(); ++yy)
        {
            for(unsigned xx = 0; xx < world.getWidth(); ++xx)
            {
                const MapPoint pt(static_cast<MapCoord>(xx), static_cast<MapCoord>(yy));
                const BuildingQuality bq = gwv_->getBQ(pt);
                const bool ok = want == BuildingQuality::Mine ? bq == BuildingQuality::Mine :
                                want == BuildingQuality::Flag ? bq != BuildingQuality::Nothing :
                                                                (bq != BuildingQuality::Mine && canUseBq(bq, want));
                if(!ok || gwv_->getVisibility(pt) != Visibility::Visible || world.getNode(pt).owner != meId + 1)
                    continue;
                if(needMil && world.isMilitaryBuildingNearNode(pt, static_cast<unsigned char>(meId)))
                    continue;
                if(!near.empty() && resourcesNear(pt) < 4)
                    continue;
                if(!res.empty())
                {
                    // res=coal|iron|gold|granite: a deposit under the node (mines)
                    const Resource r = world.getNode(pt).resources;
                    static const std::map<std::string, ResourceType> resNames = {{"coal", ResourceType::Coal},
                                                                                 {"iron", ResourceType::Iron},
                                                                                 {"gold", ResourceType::Gold},
                                                                                 {"granite", ResourceType::Granite}};
                    const auto it = resNames.find(res);
                    if(it == resNames.end() || r.getType() != it->second || r.getAmount() == 0)
                        continue;
                }
                const unsigned d = world.calcDistance(from, pt);
                if(d >= minDist && d < bestDist)
                {
                    best = pt;
                    bestDist = d;
                }
            }
        }
        if(!best.isValid())
            return false;
        testFound_ = best;
        jumpTo(best);
        std::cout << "[script] found " << best.x << "," << best.y << " dist " << bestDist << std::endl;
        return true;
    }
    if(cmd == "findroad")
    {
        // Nearest own road node from the HQ without a flag or building on it (a node in the middle of a road);
        // "game findroad flag": only where a flag fits and a new road from the HQ flag can end
        const bool needFlag = arg(0) == "flag";
        const MapPoint hqFlag = world.getNeighbour(me.getHQPos(), Direction::SouthEast);
        MapPoint best = MapPoint::invalid();
        unsigned bestDist = 100000;
        const MapExtent size = world.getSize();
        for(MapCoord y = 0; y < size.y; ++y)
        {
            for(MapCoord x = 0; x < size.x; ++x)
            {
                const MapPoint pt(x, y);
                if(world.getNode(pt).owner != meId + 1 || world.getNO(pt)->getType() != NodalObjectType::Nothing)
                    continue;
                bool road = false;
                for(const auto dir : helpers::EnumRange<Direction>{})
                    road |= world.getPointRoad(pt, dir) != PointRoad::None;
                const unsigned d = world.calcDistance(me.getHQPos(), pt);
                if(road && d < bestDist && needFlag
                   && (gwv_->getBQ(pt) == BuildingQuality::Nothing
                       || findPathForRoad(*gwv_, hqFlag, pt, false, 12).size() < 2))
                    continue;
                if(road && d < bestDist)
                {
                    best = pt;
                    bestDist = d;
                }
            }
        }
        if(!best.isValid())
            return false;
        testFound_ = best;
        jumpTo(best);
        std::cout << "[script] road node " << best.x << "," << best.y << std::endl;
        return true;
    }
    if(cmd == "setting")
    {
        // setting <key> <int>: change a setting (e.g. road.drag, road.dragbuild)
        if(arg(0).empty() || arg(1).empty())
            return false;
        app_.settings().setInt(arg(0), std::stoi(arg(1)));
        return true;
    }
    if(cmd == "findenemy")
    {
        // Nearest attackable enemy military building, preferably one with own soldiers in reach
        MapPoint best = MapPoint::invalid();
        unsigned bestDist = 100000;
        bool bestReachable = false;
        auto consider = [&](MapPoint pos, bool attackable) {
            if(!attackable)
                return;
            const unsigned d = world.calcDistance(me.getHQPos(), pos);
            const bool reachable = gwv_->getNumSoldiersForAttack(pos) > 0;
            if((reachable && !bestReachable) || (reachable == bestReachable && d < bestDist))
            {
                best = pos;
                bestDist = d;
                bestReachable = reachable;
            }
        };
        auto search = [&] {
            best = MapPoint::invalid();
            bestDist = 100000;
            bestReachable = false;
            for(unsigned p = 0; p < world.getNumPlayers(); ++p)
            {
                if(p == meId || world.getPlayer(p).isDefeated())
                    continue;
                for(const auto* b : world.getPlayer(p).getBuildingRegister().getMilitaryBuildings())
                    consider(b->getPos(), b->isAttackable(meId));
                for(const auto* b : world.getPlayer(p).getBuildingRegister().getStorehouses())
                    consider(b->getPos(), b->isAttackable(meId));
            }
        };
        search();
        // "reachable": let the AI play for the local player until own soldiers can attack (at most 2 hours)
        if(arg(0) == "reachable" && !bestReachable)
        {
            session_->toggleLocalAI();
            for(unsigned i = 0; i < 288 && !bestReachable && !session_->isFinished(); ++i)
            {
                for(unsigned gf = 0; gf < 500; ++gf)
                    session_->runGF();
                search();
            }
            session_->toggleLocalAI();
            VIEWSTATE.currentGF = session_->getGF();
        }
        if(!best.isValid())
        {
            std::cout << "[script] no attackable enemy; peaceful " << world.getGGS().getSelection(AddonId::PEACEFULMODE);
            for(unsigned p = 0; p < world.getNumPlayers(); ++p)
                std::cout << " p" << p << " attackable " << world.getPlayer(p).isAttackable(meId);
            std::cout << std::endl;
            return false;
        }
        testFound_ = best;
        jumpTo(best);
        std::cout << "[script] enemy " << best.x << "," << best.y << " soldiers "
                  << gwv_->getNumSoldiersForAttack(best) << std::endl;
        return true;
    }
    if(cmd == "gameover")
    {
        // Test: show the end of game sheet (win or lose)
        if(arg(0) == "lose")
            hud_->notifyDefeated(localPlayer());
        else if(arg(0) == "team")
            GI_TeamWinner(static_cast<unsigned>(std::stoul(arg(1))));
        else
            GI_Winner(localPlayer());
        return true;
    }
    if(cmd == "seafaring")
    {
        // Test: finished harbor at the harbor spot nearest to the HQ with wares for an expedition, a ship at its
        // coast. Used to test the ship sheet without playing an hour.
        HarborId best;
        unsigned bestDist = 100000;
        for(unsigned i = 1; i <= world.getNumHarborPoints(); ++i)
        {
            const HarborId h(i);
            const MapPoint hp = world.getHarborPoint(h);
            const unsigned d = world.calcDistance(me.getHQPos(), hp);
            if(d < bestDist && world.getNO(hp)->getType() != NodalObjectType::Building)
            {
                bestDist = d;
                best = h;
            }
        }
        if(!best)
            return false;
        const MapPoint hp = world.getHarborPoint(best);
        world.destroyNO(hp, false);
        auto* harbor = static_cast<nobHarborBuilding*>(
          BuildingFactory::createBuilding(world, BuildingType::HarborBuilding, hp, static_cast<unsigned char>(meId),
                                          me.nation));
        if(!harbor)
            return false;
        GoodCounts goods;
        goods[GoodType::Boards] = 40;
        goods[GoodType::Stones] = 40;
        harbor->addToInventory(goods, true);
        PeopleCounts people;
        people[Job::Builder] = 4;
        people[Job::Scout] = 4;
        people[Job::Helper] = 10;
        // A boatwright for a boatyard next to the harbor (the harbor is not connected to the HQ)
        people[Job::Shipwright] = 1;
        harbor->addToInventory(people, true);
        for(const auto dir : helpers::EnumRange<Direction>{})
        {
            const SeaId sea = world.getSeaId(best, dir);
            if(!sea)
                continue;
            const MapPoint coast = world.getCoastalPoint(best, sea);
            if(!coast.isValid())
                continue;
            auto& ship = world.addFigure(coast, std::make_unique<noShip>(coast, static_cast<unsigned char>(meId)));
            world.getPlayer(meId).registerShip(ship);
            break;
        }
        testFound_ = hp;
        std::cout << "[script] harbor at " << hp.x << "," << hp.y << ", ships " << me.getNumShips() << std::endl;
        return true;
    }
    if(cmd == "attack")
    {
        // attack <n>: attack the building at "found" (see findenemy) with up to n soldiers
        if(!testFound_.isValid())
            return false;
        world.Attack(static_cast<unsigned char>(meId), testFound_, static_cast<unsigned>(std::stoul(arg(0))), true);
        return true;
    }
    if(cmd == "geologist")
    {
        // geologist: call a geologist to the flag at "found" or of the building at "found" (or the HQ flag)
        const MapPoint base = testFound_.isValid() ? testFound_ : me.getHQPos();
        const MapPoint flagPt = world.getSpecObj<noFlag>(base) ? base : world.getNeighbour(base, Direction::SouthEast);
        world.getPlayer(meId).callFlagWorker(flagPt, Job::Geologist);
        return true;
    }
    if(cmd == "flag")
    {
        // flag: put a flag on "found" (see findbq flag) and connect it by road to the nearest own flag
        if(!testFound_.isValid() || !world.SetFlag(testFound_, meId))
            return false;
        const bool connected = connectTestFlag(testFound_);
        std::cout << "[script] flag at " << testFound_.x << "," << testFound_.y
                  << (connected ? " (connected)" : " (no road)") << std::endl;
        return true;
    }
    if(cmd == "shipyards")
    {
        // shipyards: every own boatyard builds ships instead of boats
        for(const auto* b : me.getBuildingRegister().getBuildings(BuildingType::Shipyard))
        {
            if(auto* yard = world.getSpecObj<nobShipYard>(b->getPos()))
                yard->setMode(nobShipYard::Mode::Ships);
        }
        return true;
    }
    if(cmd == "seek")
    {
        // seek job:<n>|bld:<name>|fight|ship|expedition <max GF>: run the game until a figure of job n works on the
        // map (a building worker in a work state, others standing still), the named own building works, a fight
        // happens, the player has a ship or a ship waits for expedition orders; then centre on it (screenshots of
        // work and fight animations, seafaring)
        const std::string what = arg(0);
        const unsigned maxGf = args.size() > 1 ? static_cast<unsigned>(std::stoul(arg(1))) : 3000u;
        auto working = [](const noFigure& f) {
            if(const auto* bw = dynamic_cast<const nofBuildingWorker*>(&f))
            {
                using S = nofBuildingWorker::State;
                const S st = bw->getState();
                return st == S::Work || st == S::HunterShooting || st == S::HunterEviscerating
                       || st == S::CatapultTargetBuilding;
            }
            return !f.isMoving();
        };
        auto find = [&]() -> MapPoint {
            if(what.rfind("bld:", 0) == 0)
            {
                const MapPoint pt = findBuildingByName(me, what.substr(4));
                const auto* b = pt.isValid() ? world.getSpecObj<nobUsual>(pt) : nullptr;
                const auto* w = b ? b->getWorker() : nullptr;
                using S = nofBuildingWorker::State;
                const bool works = w
                                   && (w->getState() == S::Work || w->getState() == S::CatapultTargetBuilding
                                       || w->getState() == S::CatapultBackoff);
                return works ? pt : MapPoint::invalid();
            }
            if(what == "ship" || what == "expedition")
            {
                // An own ship (built or not), or one waiting for expedition orders
                for(const noShip* ship : me.getShips())
                {
                    if(what == "ship" || ship->isWaitingForExpeditionInstructions())
                        return ship->getPos();
                }
                return MapPoint::invalid();
            }
            const bool fight = what == "fight";
            const int job = fight ? -1 : std::stoi(what.substr(what.find(':') + 1));
            for(unsigned yy = 0; yy < world.getHeight(); ++yy)
            {
                for(unsigned xx = 0; xx < world.getWidth(); ++xx)
                {
                    const MapPoint pt(static_cast<MapCoord>(xx), static_cast<MapCoord>(yy));
                    for(const noBase& o : world.getFigures(pt))
                    {
                        if(fight && o.getGOT() == GO_Type::Fighting)
                            return pt;
                        const auto* f = dynamic_cast<const noFigure*>(&o);
                        if(!fight && f && static_cast<int>(f->getJobType()) == job && working(*f))
                            return pt;
                    }
                }
            }
            return MapPoint::invalid();
        };
        for(unsigned i = 0; i <= maxGf && !session_->isFinished(); ++i)
        {
            const MapPoint pt = find();
            if(pt.isValid())
            {
                VIEWSTATE.currentGF = session_->getGF();
                jumpTo(pt);
                std::cout << "[script] seek " << what << " at " << pt.x << "," << pt.y << " after " << i << " GF"
                          << std::endl;
                return true;
            }
            session_->runGF();
        }
        VIEWSTATE.currentGF = session_->getGF();
        return false;
    }
    if(cmd == "place")
    {
        // Test: finished building (display name) at "found" (see findbq) with its flag, connected by a road to the
        // nearest own flag that a road reaches; screenshots of every building type without a long game.
        // "game place <name> site" sets a building site instead
        if(!testFound_.isValid())
            return false;
        std::optional<BuildingType> type;
        for(unsigned i = 0; i < helpers::NumEnumValues_v<BuildingType>; ++i)
        {
            if(underscored(buildingName(static_cast<BuildingType>(i))) == arg(0))
                type = static_cast<BuildingType>(i);
        }
        if(!type)
            return false;
        const MapPoint pt = testFound_;
        testFound_ = MapPoint::invalid(); // one building per findbq
        const NodalObjectType there = world.getNO(pt)->getType();
        if(there == NodalObjectType::Building || there == NodalObjectType::Buildingsite
           || there == NodalObjectType::Flag)
            return false;
        const MapPoint flagPt = world.getNeighbour(pt, Direction::SouthEast);
        if(world.getNO(flagPt)->getType() != NodalObjectType::Flag && !world.SetFlag(flagPt, meId))
            return false;
        if(arg(1) == "site")
        {
            // A building site instead: the builder comes and builds it (construction stages)
            world.SetBuildingSite(*type, pt, static_cast<unsigned char>(meId));
            if(world.getNO(pt)->getType() != NodalObjectType::Buildingsite)
                return false;
        } else
        {
            world.destroyNO(pt, false);
            BuildingFactory::createBuilding(world, *type, pt, static_cast<unsigned char>(meId), me.nation);
            world.recalcBQAroundPointBig(pt);
        }
        const bool connected = connectTestFlag(flagPt);
        testFound_ = pt;
        std::cout << "[script] placed " << arg(0) << " at " << pt.x << "," << pt.y
                  << (connected ? " (connected)" : " (no road)") << std::endl;
        return true;
    }
    if(cmd == "stock")
    {
        // Test: add wares or people to the HQ: "game stock ware <GoodType> <n>" / "game stock job <Job> <n>"
        // (enum numbers), e.g. boats for boat roads or soldiers of every rank
        auto* hq = world.getSpecObj<nobBaseWarehouse>(me.getHQPos());
        if(!hq || args.size() < 3)
            return false;
        const unsigned what = static_cast<unsigned>(std::stoul(arg(1)));
        const unsigned n = static_cast<unsigned>(std::stoul(arg(2)));
        if(arg(0) == "ware" && what < helpers::NumEnumValues_v<GoodType>)
        {
            GoodCounts goods;
            goods[GoodType(what)] = n;
            hq->addToInventory(goods, true);
        } else if(arg(0) == "job" && what < helpers::NumEnumValues_v<Job>)
        {
            PeopleCounts people;
            people[Job(what)] = n;
            hq->addToInventory(people, true);
        } else
            return false;
        return true;
    }
    if(cmd == "donkeyroads")
    {
        // Test: every road at the HQ flag becomes a donkey road, donkeys wait in the HQ
        auto* flag = world.getSpecObj<noFlag>(world.getNeighbour(me.getHQPos(), Direction::SouthEast));
        auto* hq = world.getSpecObj<nobBaseWarehouse>(me.getHQPos());
        if(!flag || !hq)
            return false;
        unsigned n = 0;
        for(const auto dir : helpers::EnumRange<Direction>{})
        {
            if(dir != Direction::NorthWest && flag->getRoute(dir))
            {
                flag->UpgradeRoad(dir);
                ++n;
            }
        }
        PeopleCounts people;
        people[Job::PackDonkey] = 10;
        hq->addToInventory(people, true);
        std::cout << "[script] donkey roads " << n << std::endl;
        return n > 0;
    }
    if(cmd == "boatroad")
    {
        // Test: a boat road over water near the HQ: two own coastal nodes 3-10 apart whose water route is free,
        // flags on both, each connected by land to the nearest own flag; boats in the HQ for the ferrymen
        const auto coastal = [&](MapPoint p) {
            if(world.isWaterPoint(p) || world.getNode(p).owner != meId + 1
               || gwv_->getBQ(p) == BuildingQuality::Nothing)
                return false;
            for(const auto dir : helpers::EnumRange<Direction>{})
            {
                if(world.isWaterPoint(world.getNeighbour(p, dir)))
                    return true;
            }
            return false;
        };
        std::vector<MapPoint> coast;
        for(const MapPoint p : world.getPointsInRadius(me.getHQPos(), 25))
        {
            if(coastal(p))
                coast.push_back(p);
        }
        std::stable_sort(coast.begin(), coast.end(), [&](MapPoint a, MapPoint b) {
            return world.calcDistance(me.getHQPos(), a) < world.calcDistance(me.getHQPos(), b);
        });
        auto connect = [&](MapPoint flagPt) {
            std::vector<MapPoint> flags;
            for(const MapPoint p : world.getPointsInRadius(flagPt, 12))
            {
                const auto* flag = world.getSpecObj<noFlag>(p);
                if(p != flagPt && flag && flag->getPlayer() == meId
                   && std::any_of(flag->getRoutes().begin(), flag->getRoutes().end(),
                                  [](const RoadSegment* r) { return r != nullptr; }))
                    flags.push_back(p);
            }
            std::stable_sort(flags.begin(), flags.end(), [&](MapPoint a, MapPoint b) {
                return world.calcDistance(flagPt, a) < world.calcDistance(flagPt, b);
            });
            for(const MapPoint target : flags)
            {
                const std::vector<Direction> route = findPathForRoad(world, flagPt, target, false, 30);
                if(route.size() >= 2)
                {
                    world.BuildRoad(static_cast<unsigned char>(meId), false, flagPt, route);
                    return true;
                }
            }
            return false;
        };
        for(size_t i = 0; i < coast.size(); ++i)
        {
            for(size_t j = i + 1; j < coast.size(); ++j)
            {
                const MapPoint a = coast[i], b = coast[j];
                const unsigned d = world.calcDistance(a, b);
                if(d < 3 || d > 10)
                    continue;
                std::vector<Direction> route = findPathForRoad(world, a, b, true, 14);
                if(route.size() < 3)
                    continue;
                // the route must go over water (a land route along the shore is no boat road)
                unsigned wet = 0;
                MapPoint p = a;
                for(const Direction dir : route)
                {
                    p = world.getNeighbour(p, dir);
                    wet += world.isWaterPoint(p);
                }
                if(wet < 2)
                    continue;
                if((world.getNO(a)->getType() != NodalObjectType::Flag && !world.SetFlag(a, meId))
                   || (world.getNO(b)->getType() != NodalObjectType::Flag && !world.SetFlag(b, meId)))
                    continue;
                world.BuildRoad(static_cast<unsigned char>(meId), true, a, route);
                const bool ca = connect(a), cb = connect(b);
                if(auto* hq = world.getSpecObj<nobBaseWarehouse>(me.getHQPos()))
                {
                    GoodCounts goods;
                    goods[GoodType::Boat] = 6;
                    hq->addToInventory(goods, true);
                }
                testFound_ = a;
                jumpTo(a);
                std::cout << "[script] boat road " << a.x << "," << a.y << " -> " << b.x << "," << b.y << " length "
                          << route.size() << (ca && cb ? " (connected)" : " (not connected)") << std::endl;
                return true;
            }
        }
        return false;
    }
    if(cmd == "node")
    {
        int px, py;
        if(!parsePair(arg(0), px, py))
            return false;
        const MapPoint pt(static_cast<MapCoord>(px), static_cast<MapCoord>(py));
        const noBase* obj = world.getNO(pt);
        std::cout << "[script] node " << px << "," << py << " obj " << (obj ? static_cast<int>(obj->getType()) : -1)
                  << " bq " << static_cast<int>(gwv_->getBQ(pt)) << " owner " << int(world.getNode(pt).owner)
                  << " roads";
        for(const auto dir : helpers::EnumRange<Direction>{})
            std::cout << " " << static_cast<int>(world.getPointRoad(pt, dir));
        std::cout << std::endl;
        return true;
    }
    auto ownFlags = [&] {
        unsigned n = 0;
        const MapExtent size = world.getSize();
        for(MapCoord y = 0; y < size.y; ++y)
        {
            for(MapCoord x = 0; x < size.x; ++x)
            {
                const auto* flag = world.getSpecObj<noFlag>(MapPoint(x, y));
                n += flag && flag->getPlayer() == meId;
            }
        }
        return n;
    };
    if(cmd == "mark")
    {
        // Remember camera and number of own flags for "expect moved|still|flags <n>"
        testMarkX_ = view_.cam.x;
        testMarkY_ = view_.cam.y;
        testMarkFlags_ = ownFlags();
        return true;
    }
    if(cmd == "expect" && (arg(0) == "moved" || arg(0) == "still" || arg(0) == "flags" || arg(0) == "flagsmin"))
    {
        bool ok;
        const int newFlags = static_cast<int>(ownFlags()) - static_cast<int>(testMarkFlags_);
        if(arg(0) == "flags")
            ok = newFlags == std::stoi(arg(1));
        else if(arg(0) == "flagsmin")
            ok = newFlags >= std::stoi(arg(1));
        else
        {
            const bool moved = std::abs(view_.cam.x - testMarkX_) > 2 || std::abs(view_.cam.y - testMarkY_) > 2;
            ok = moved == (arg(0) == "moved");
        }
        std::cout << "[script] expect " << arg(0) << " " << arg(1) << ": " << (ok ? "ok" : "no") << " (flags "
                  << ownFlags() << ", marked " << testMarkFlags_ << ")" << std::endl;
        return ok;
    }
    if(cmd == "expect" && (arg(0) == "road" || arg(0) == "noroad" || arg(0) == "cornermap" || arg(0) == "layers"))
        return hud_->testExpect(arg(0), arg(1));
    if(cmd == "expect")
    {
        // expect connected found: the flag of the building at "found" has a road; expect nothing found: no building
        // or site at "found" any more
        const MapPoint at = testFound_;
        if(!at.isValid())
            return false;
        const noBase* obj = world.getNO(at);
        bool ok = false;
        if(arg(0) == "nothing")
            ok = !obj || (obj->getType() != NodalObjectType::Building && obj->getType() != NodalObjectType::Buildingsite);
        else if(arg(0) == "roadat" || arg(0) == "noroadat" || arg(0) == "donkeyat")
        {
            // A road (of donkeys) through "found" / none any more
            bool road = false, donkey = false;
            for(const auto dir : helpers::EnumRange<Direction>{})
            {
                const PointRoad pr = world.getPointRoad(at, dir);
                road |= pr != PointRoad::None;
                donkey |= pr == PointRoad::Donkey;
            }
            ok = arg(0) == "roadat" ? road : arg(0) == "noroadat" ? !road : donkey;
        } else if(arg(0) == "flagat")
            ok = obj && obj->getType() == NodalObjectType::Flag;
        else if(arg(0) == "bld")
        {
            // expect bld <name>: a finished building of this type (display name, spaces as _) at "found"
            ok = obj && obj->getType() == NodalObjectType::Building
                 && underscored(buildingName(static_cast<const noBaseBuilding*>(obj)->getBuildingType())) == arg(1);
        } else if(arg(0) == "upgrading")
        {
            const auto* mil = dynamic_cast<const nobMilitary*>(obj);
            ok = mil && mil->isUpgrading();
        } else if(arg(0) == "connected")
        {
            const MapPoint flag = world.getNeighbour(at, Direction::SouthEast);
            for(const auto dir : helpers::EnumRange<Direction>{})
            {
                if(dir != Direction::NorthWest && world.getPointRoad(flag, dir) != PointRoad::None)
                    ok = true;
            }
        }
        std::cout << "[script] expect " << arg(0) << " " << arg(1) << ": " << (ok ? "ok" : "no") << std::endl;
        return ok;
    }
    if(cmd == "dump")
    {
        std::cout << "[script] GF " << session_->getGF() << " time " << session_->formatGFTime(session_->getGF())
                  << std::endl;
        for(unsigned p = 0; p < world.getNumPlayers(); ++p)
        {
            const GamePlayer& pl = world.getPlayer(p);
            const auto& reg = pl.getBuildingRegister();
            unsigned numBld = 0;
            for(unsigned i = 0; i < helpers::NumEnumValues_v<BuildingType>; ++i)
            {
                const auto bt = static_cast<BuildingType>(i);
                if(BuildingProperties::isUsual(bt))
                    numBld += static_cast<unsigned>(reg.getBuildings(bt).size());
            }
            std::cout << "[script] player " << p << (p == meId ? " (me)" : "") << (pl.isDefeated() ? " defeated" : "")
                      << ": military " << reg.getMilitaryBuildings().size() << ", buildings " << numBld
                      << ", sites " << reg.getBuildingSites().size() << ", stores " << reg.getStorehouses().size()
                      << ", soldiers " << pl.getInventory().people[Job::Private] << std::endl;
        }
        if(arg(0) == "mine")
        {
            const auto& reg = me.getBuildingRegister();
            for(unsigned i = 0; i < helpers::NumEnumValues_v<BuildingType>; ++i)
            {
                const auto bt = static_cast<BuildingType>(i);
                const size_t n = BuildingProperties::isUsual(bt) ? reg.getBuildings(bt).size() : 0;
                if(n)
                    std::cout << "[script]   " << buildingName(bt) << " " << n << std::endl;
            }
            const auto& inv = me.getInventory();
            std::cout << "[script]   wood " << inv.goods[GoodType::Wood] << " boards " << inv.goods[GoodType::Boards]
                      << " stones " << inv.goods[GoodType::Stones] << " food "
                      << inv.goods[GoodType::Fish] + inv.goods[GoodType::Bread] + inv.goods[GoodType::Meat]
                      << " coal " << inv.goods[GoodType::Coal] << " iron " << inv.goods[GoodType::Iron]
                      << " swords " << inv.goods[GoodType::Sword] << std::endl;
        }
        return true;
    }
    return false;
}

} // namespace weiler
