// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

// weiler-headless: runs a game without user interface (AI players only) for tests and benchmarks.

#include "Campaign.h"
#include "DataPaths.h"
#include "ForeignEntryLog.h"
#include "ILocalGameState.h"
#include "RttrConfig.h"
#include "files.h"
#include "Session.h"
#include "GamePlayer.h"
#include "SerializedGameData.h"
#include "buildings/nobBaseWarehouse.h"
#include "figures/noFigure.h"
#include "notifications/ExpeditionNote.h"
#include "notifications/FigureNote.h"
#include "notifications/ShipNote.h"
#include "nodeObjs/noGranite.h"
#include "RttrForeachPt.h"
#include "gameTypes/BuildingQuality.h"
#include "figures/nofFlagWorker.h"
#include "nodeObjs/noFlag.h"
#include "RoadSegment.h"
#include "world/GameWorld.h"
#include "Names.h"
#include "gameData/GameConsts.h"
#include "gameData/MaxPlayers.h"
#include "s25util/Log.h"
#include "s25util/colors.h"
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <boost/program_options.hpp>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <map>
#include <unordered_map>
#include <unordered_set>
#include <optional>
#include <random>
#include <vector>

namespace bfs = boost::filesystem;
namespace po = boost::program_options;
using namespace weiler;

namespace {
/// Hash of the complete serialized game state (much stronger than AsyncChecksum)
uint64_t stateHash(const Session& session)
{
    SerializedGameData sgd;
    sgd.makeSnapshot(const_cast<Game&>(session.game()));
    uint64_t h = 1469598103934665603ull;
    const auto* data = sgd.getData();
    for(unsigned i = 0; i < sgd.getLength(); ++i)
    {
        h ^= data[i];
        h *= 1099511628211ull;
    }
    return h;
}

/// Load damaged copies of a savegame or map: every copy has to be rejected with an error or play a few game frames
template<typename StartFn>
int runDamageTests(const std::string& file, bool isSave, unsigned count, const DataPaths& paths, StartFn start)
{
    bfs::path src(file);
    if(!isSave && !src.is_absolute() && !bfs::exists(src))
        src = paths.gameData / src;
    bfs::ifstream in(src, std::ios::binary);
    const std::vector<char> original((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    if(original.empty())
    {
        std::cerr << "Cannot read " << src << std::endl;
        return 2;
    }
    const bfs::path damaged = bfs::path(paths.userData) / ("damaged" + src.extension().string());
    unsigned rejected = 0, played = 0;
    for(unsigned i = 0; i < count; ++i)
    {
        std::minstd_rand rng(i + 1);
        std::vector<char> data = original;
        if(i % 5 == 4)
            data.resize(rng() % data.size()); // truncated
        else
        {
            // Some bytes changed, mostly in the header and the first blocks
            const unsigned n = 1 + rng() % 4;
            const size_t range = i % 2 ? data.size() : std::min<size_t>(data.size(), 4096);
            for(unsigned j = 0; j < n; ++j)
                data[rng() % range] = static_cast<char>(rng());
        }
        {
            bfs::ofstream out(damaged, std::ios::binary | std::ios::trunc);
            out.write(data.data(), static_cast<std::streamsize>(data.size()));
        }
        try
        {
            auto session = isSave ? start(damaged.string(), std::string()) : start(std::string(), damaged.string());
            for(unsigned gf = 0; gf < 100 && !session->isFinished(); ++gf)
                session->runGF();
            ++played;
        } catch(const std::exception&)
        {
            ++rejected;
        }
    }
    bfs::remove(damaged);
    std::cout << "damage test " << src.filename().string() << ": " << count << " copies, " << rejected
              << " rejected, " << played << " played" << std::endl;
    return 0;
}

/// Watches figures that enter the territory of another player: who they belong to, what they do and where they
/// came from (diagnosis of workers leaving for foreign land)
class ForeignWatch
{
public:
    explicit ForeignWatch(bool verbose) : verbose_(verbose) {}
    /// A figure stepped into another player's territory: was there contact between the two territories yet?
    /// Entries without contact (no-man's-land in between) are the suspicious ones.
    void onEntry(const Session& s, const FigureNote& note)
    {
        auto& known = contact_[{note.player, note.territoryOwner}];
        if(!known)
            known = touching(s.world(), note.player, note.territoryOwner);
        if(known || !entered_.insert(note.figure.getObjId()).second)
            return;
        ++beforeContact_;
        std::cout << "[vor-kontakt] " << ForeignEntryLog::describe(s, note).substr(8) << std::endl;
    }
    void scan(const Session& s)
    {
        const GameWorld& w = s.world();
        const MapExtent size = w.getSize();
        for(MapCoord y = 0; y < size.y; ++y)
        {
            for(MapCoord x = 0; x < size.x; ++x)
            {
                const MapPoint pt(x, y);
                const unsigned owner = w.getNode(pt).owner;
                for(const noBase& obj : w.getFigures(pt))
                {
                    const auto* fig = dynamic_cast<const noFigure*>(&obj);
                    if(!fig)
                        continue;
                    auto [it, isNew] = seen_.try_emplace(fig->getObjId());
                    Seen& info = it->second;
                    if(isNew)
                    {
                        info.firstGF = s.getGF();
                        info.firstPos = pt;
                        const auto* wh = w.getSpecObj<nobBaseWarehouse>(pt);
                        info.fromWarehouse = wh && wh->getPlayer() == fig->getPlayer();
                        // Leaving a warehouse without a goal: the figure will wander off
                        if(info.fromWarehouse && fig->isWandering() && !fig->isSoldier())
                            std::cout << "[auszug] GF " << s.getGF() << " (" << s.formatGFTime(s.getGF()) << ") P"
                                      << unsigned(fig->getPlayer()) << " " << jobName(fig->getJobType())
                                      << " verlaesst " << buildingName(wh->getBuildingType()) << " ohne Ziel"
                                      << std::endl;
                    }
                    if(!fig->isSoldier())
                        checkOtherPlayer(s, *fig, pt, info);
                    if(info.reported || owner == fig->getPlayer() + 1u || fig->isSoldier())
                        continue;
                    info.reported = true;
                    const char* state = fig->isWandering()      ? "wandert" :
                                        fig->isDoingJobWorks()  ? "arbeitet" :
                                        fig->isWalkingOnRoad()  ? "auf Strasse" :
                                                                  "anderes";
                    std::string goal = "-";
                    if(const noRoadNode* g = fig->getGoal())
                    {
                        goal = "(" + std::to_string(g->getPos().x) + "," + std::to_string(g->getPos().y) + ") von P"
                               + std::to_string(g->getPlayer());
                        if(const auto* bld = dynamic_cast<const noBaseBuilding*>(g))
                            goal = std::string(buildingName(bld->getBuildingType())) + " " + goal;
                    }
                    const std::string key = std::string(owner ? "fremd / " : "niemand / ") + jobName(fig->getJobType()) + " / " + state + " / "
                                            + (info.fromWarehouse ? "aus Lager" : "von unterwegs");
                    ++counts_[key];
                    if(verbose_ || counts_[key] <= 3)
                        std::cout << "[ausserhalb] GF " << s.getGF() << " P" << unsigned(fig->getPlayer()) << " "
                                  << jobName(fig->getJobType()) << " (GOT " << rttr::enumCast(fig->getGOT())
                                  << ") " << state << " bei (" << pt.x << "," << pt.y << ") " << (owner ? "Gebiet P" + std::to_string(owner - 1) : std::string("Niemandsland"))
                                  << ", Ziel " << goal << ", zuerst GF " << info.firstGF << " bei ("
                                  << info.firstPos.x << "," << info.firstPos.y << ")"
                                  << (info.fromWarehouse ? " im Lager" : "") << std::endl;
                }
            }
        }
    }
    void summary() const
    {
        std::cout << "[fremdziel-summe] Figuren mit Ziel/Strasse geprueft: " << withGoal_
                  << ", davon Ziel/Strasse/Flagge eines anderen Spielers: " << otherPlayer_ << std::endl;
        for(const auto& [key, n] : counts_)
            std::cout << "[ausserhalb-summe] " << key << ": " << n << std::endl;
    }

private:
    struct Seen
    {
        unsigned firstGF = 0;
        MapPoint firstPos;
        bool fromWarehouse = false, reported = false, goalChecked = false, otherReported = false;
    };
    /// Does a figure (no soldier) walk to a building or flag of another player or on another player's road?
    /// (A request of one player must never be served by another player's warehouse.)
    void checkOtherPlayer(const Session& s, const noFigure& fig, MapPoint pt, Seen& info)
    {
        const unsigned me = fig.getPlayer();
        const noRoadNode* goal = fig.getGoal();
        const RoadSegment* road = fig.getCurrentRoad();
        const auto* flagWorker = dynamic_cast<const nofFlagWorker*>(&fig);
        const noFlag* flag = flagWorker ? flagWorker->getFlag() : nullptr;
        if(!goal && !road && !flag)
            return;
        if(!info.goalChecked)
        {
            info.goalChecked = true;
            ++withGoal_;
        }
        std::string what;
        if(goal && goal->getPlayer() != me)
            what = "Ziel";
        else if(road && (road->getF1()->getPlayer() != me || road->getF2()->getPlayer() != me))
            what = "Strasse";
        else if(flag && flag->getPlayer() != me)
            what = "Flagge";
        if(what.empty() || info.otherReported)
            return;
        info.otherReported = true;
        ++otherPlayer_;
        const noRoadNode* other = what == "Ziel" ? goal : what == "Flagge" ? flag : road->getF1();
        std::cout << "[fremdziel] GF " << s.getGF() << " P" << me << " " << jobName(fig.getJobType()) << " bei ("
                  << pt.x << "," << pt.y << "): " << what << " (" << other->getPos().x << "," << other->getPos().y
                  << ") gehoert P" << unsigned(other->getPlayer()) << ", zuerst GF " << info.firstGF
                  << (info.fromWarehouse ? " im Lager" : "") << std::endl;
    }
    unsigned withGoal_ = 0, otherPlayer_ = 0;
    /// Do the territories of two players touch?
    static bool touching(const GameWorld& w, unsigned a, unsigned b)
    {
        const MapExtent size = w.getSize();
        for(MapCoord y = 0; y < size.y; ++y)
        {
            for(MapCoord x = 0; x < size.x; ++x)
            {
                const MapPoint pt(x, y);
                const unsigned o = w.getNode(pt).owner;
                if(o != a + 1 && o != b + 1)
                    continue;
                const unsigned other = o == a + 1 ? b + 1 : a + 1;
                for(const Direction dir : {Direction::East, Direction::SouthEast, Direction::SouthWest})
                {
                    if(w.getNode(w.getNeighbour(pt, dir)).owner == other)
                        return true;
                }
            }
        }
        return false;
    }
    std::map<std::pair<unsigned, unsigned>, bool> contact_;
    std::unordered_set<unsigned> entered_;

public:
    unsigned beforeContact_ = 0;
    bool verbose_;
    std::unordered_map<unsigned, Seen> seen_;
    std::map<std::string, unsigned> counts_;
};

/// Store settings that differ from the default (send out, stop, collect) in all warehouses
void printStoreSettings(const Session& s)
{
    const auto& w = s.world();
    const auto describe = [](InventorySetting st) {
        std::string r;
        if(st.isSet(EInventorySetting::Send))
            r += " auslagern";
        if(st.isSet(EInventorySetting::Stop))
            r += " stopp";
        if(st.isSet(EInventorySetting::Collect))
            r += " einlagern";
        return r;
    };
    for(unsigned i = 0; i < w.getNumPlayers(); ++i)
    {
        const GamePlayer& p = w.getPlayer(i);
        if(!p.isUsed())
            continue;
        for(const nobBaseWarehouse* wh : p.getBuildingRegister().getStorehouses())
        {
            std::string line;
            for(const auto job : helpers::enumRange<Job>())
            {
                const std::string d = describe(wh->getInventorySetting(job));
                if(!d.empty())
                    line += std::string(" ") + jobName(job) + ":" + d + " ("
                            + std::to_string(wh->getNumRealFigures(job)) + ")";
            }
            for(const auto gt : helpers::enumRange<GoodType>())
            {
                const std::string d = describe(wh->getInventorySetting(gt));
                if(!d.empty())
                    line += std::string(" ") + wareName(gt) + ":" + d;
            }
            std::cout << "[lager] P" << i << " " << buildingName(wh->getBuildingType()) << " (" << wh->getPos().x
                      << "," << wh->getPos().y << ")" << (line.empty() ? " Standard" : line) << std::endl;
        }
    }
}

/// Map report: building sites in the territory of every player (as the game computes them) and the resources around
/// the headquarters (trees, stone piles, animals within radius r; deposits, fish and ground water within 2r)
void printMapReport(const Session& s, unsigned r)
{
    const auto& w = s.world();
    std::cout << "[karte] " << w.getWidth() << "x" << w.getHeight() << ", Hafenplätze " << w.getNumHarborPoints()
              << ", Meere " << w.getNumSeas();
    for(unsigned i = 1; i <= w.getNumSeas(); ++i)
        std::cout << (i == 1 ? " (Größe " : ", ") << w.getSeaSize(SeaId(i)) << (i == w.getNumSeas() ? ")" : "");
    std::cout << std::endl;
    for(unsigned i = 1; i <= w.getNumHarborPoints(); ++i)
    {
        const MapPoint hp = w.getHarborPoint(HarborId(i));
        std::cout << "[karte] Hafenplatz " << i << " (" << hp.x << "," << hp.y << ")";
        for(unsigned p = 0; p < w.getNumPlayers(); ++p)
        {
            if(w.getPlayer(p).isUsed() && w.getNode(hp).owner == p + 1)
                std::cout << " Gebiet P" << p;
        }
        std::cout << std::endl;
    }
    for(unsigned i = 0; i < w.getNumPlayers(); ++i)
    {
        const GamePlayer& p = w.getPlayer(i);
        if(!p.isUsed())
            continue;
        const MapPoint hq = p.getHQPos();
        helpers::EnumArray<unsigned, BuildingQuality> bq{};
        unsigned trees = 0, piles = 0, stone = 0, animals = 0, nearestMine = 1000;
        helpers::EnumArray<unsigned, ResourceType> res{};
        RTTR_FOREACH_PT(MapPoint, w.getSize())
        {
            if(w.getNode(pt).owner == i + 1)
                bq[w.getBQ(pt, static_cast<unsigned char>(i))]++;
            const unsigned d = w.calcDistance(hq, pt);
            const Resource rs = w.getNode(pt).resources;
            if(d <= 2 * r)
                res[rs.getType()] += rs.getAmount();
            if(rs.getAmount()
               && (rs.getType() == ResourceType::Coal || rs.getType() == ResourceType::Iron
                   || rs.getType() == ResourceType::Gold || rs.getType() == ResourceType::Granite))
                nearestMine = std::min(nearestMine, d);
            if(d > r)
                continue;
            const auto type = w.getNO(pt)->getType();
            if(type == NodalObjectType::Tree)
                ++trees;
            else if(type == NodalObjectType::Granite)
            {
                ++piles;
                stone += w.getSpecObj<noGranite>(pt)->getSize() + 1u;
            }
            for(const noBase& fig : w.getFigures(pt))
            {
                if(fig.getGOT() == GO_Type::Animal)
                    ++animals;
            }
        }
        std::cout << "[karte] P" << i << " (" << hq.x << "," << hq.y << "): Bauplätze groß " << bq[BuildingQuality::Castle]
                  << " mittel " << bq[BuildingQuality::House] << " klein " << bq[BuildingQuality::Hut] << " Mine "
                  << bq[BuildingQuality::Mine] << " Hafen " << bq[BuildingQuality::Harbor] << " | r" << r
                  << ": Bäume " << trees << ", Steinhaufen " << piles << " (" << stone << "), Tiere " << animals
                  << " | r" << 2 * r << ": Kohle " << res[ResourceType::Coal] << ", Erz " << res[ResourceType::Iron]
                  << ", Gold " << res[ResourceType::Gold] << ", Granit " << res[ResourceType::Granite] << ", Fisch "
                  << res[ResourceType::Fish] << ", Wasser " << res[ResourceType::Water] << " | nächste Lagerstätte "
                  << nearestMine << std::endl;
    }
}

void printStatus(const Session& s)
{
    const auto& w = s.world();
    std::cout << "GF " << s.getGF() << " (" << s.formatGFTime(s.getGF()) << ")";
    for(unsigned i = 0; i < w.getNumPlayers(); ++i)
    {
        const GamePlayer& p = w.getPlayer(i);
        if(!p.isUsed())
            continue;
        std::cout << " | P" << i << " land=" << p.getStatisticCurrentValue(StatisticType::Country)
                  << " bld=" << p.getStatisticCurrentValue(StatisticType::Buildings)
                  << " mil=" << p.getStatisticCurrentValue(StatisticType::Military)
                  << (p.isDefeated() ? " (defeated)" : "");
    }
    std::cout << std::endl;
}
/// Setup of a campaign mission given as "<campaign folder>:<index>": like the campaign screen of the game, player 0
/// played by an AI unless `human`
NewGameSetup makeHeadlessMission(const DataPaths& paths, const std::string& spec, unsigned seed, bool human,
                                 AI::Level level)
{
    const auto colon = spec.rfind(':');
    if(colon == std::string::npos || colon == 0 || colon + 1 == spec.size())
        throw std::runtime_error("--mission: expected <campaign folder>:<index>, got " + spec);
    const bfs::path folder = spec.substr(0, colon);
    const size_t idx = std::stoul(spec.substr(colon + 1));
    std::vector<bfs::path> candidates{folder};
    if(!folder.is_absolute())
    {
        for(const bfs::path& dir : paths.campaignDirs())
            candidates.push_back(dir / folder);
        candidates.push_back(RTTRCONFIG.expandPath(s25::folders::campaignsBuiltin) / folder);
    }
    for(const bfs::path& dir : candidates)
    {
        if(!bfs::exists(dir / "campaign.lua"))
            continue;
        const std::optional<Campaign> campaign = loadCampaign(dir);
        if(!campaign)
            throw std::runtime_error("Campaign cannot be read or a map is missing: " + dir.string());
        if(idx >= campaign->missionTitles.size())
            throw std::runtime_error("Campaign " + campaign->id + " has " + std::to_string(campaign->missionTitles.size())
                                     + " missions");
        NewGameSetup setup = makeMissionSetup(*campaign, idx, "Du", seed);
        if(!human)
        {
            setup.players.at(0).ps = PlayerState::AI;
            setup.players.at(0).aiInfo = AI::Info(AI::Type::Default, level);
        }
        std::cout << "[mission] " << campaign->id << " " << idx + 1 << " \"" << setup.title << "\" ("
                  << setup.lua.string() << "), " << setup.players.size() << " players:";
        for(const PlayerInfo& p : setup.players)
        {
            std::cout << " " << (p.ps == PlayerState::AI ? "AI" : p.ps == PlayerState::Occupied ? "human" : "-");
        }
        std::cout << std::endl;
        return setup;
    }
    throw std::runtime_error("Campaign not found: " + folder.string());
}
} // namespace

int main(int argc, char** argv)
{
    std::string dataDir, map, loadPath, savePath, replayPath, recordDir, mission;
    unsigned numAIs = 2, seed = 1, minutes = 30, extraGFs = 0, reportEvery = 0, damageTests = 0, snapshotEvery = 0;
    bool printHash = false, foreign = false, foreignAll = false, human = false, freeData = false, sea = false;
    unsigned mapReport = 0;
    std::string objective = "domination", level = "hard";
    std::vector<std::string> sendOut;
    po::options_description desc("weiler-headless options");
    desc.add_options()("help,h", "Show help")("data", po::value(&dataDir), "Folder with the original game data (or the free game world)")(
      "free", po::bool_switch(&freeData), "Use the free game world (shipped with Weiler) instead of the original data")(
      "map", po::value(&map), "Map file (relative paths are looked up in the game data)")(
      "mission", po::value(&mission),
      "Campaign mission <campaign folder>:<index from 0> (a folder name is looked up in the campaigns of the game "
      "world in use); the script decides the other players, player 0 is an AI (--level) unless --human is given")(
      "ais", po::value(&numAIs)->default_value(2), "Number of AI players for a new game")(
      "human", po::bool_switch(&human), "Player 0 of a new game is a passive human player (no AI), the AIs follow")(
      "objective", po::value(&objective)->default_value(objective),
      "Victory condition of a new game: domination (the game ends when one player is left) or none")(
      "level", po::value(&level)->default_value(level), "AI level of a new game: easy, medium or hard")(
      "seed", po::value(&seed)->default_value(1), "Random seed (--load: derived from the savegame if not given)")(
      "minutes", po::value(&minutes)->default_value(30), "Game minutes to simulate (normal speed)")(
      "gfs", po::value(&extraGFs), "Game frames to simulate (overrides --minutes)")(
      "load", po::value(&loadPath), "Load a savegame instead of starting a new game")(
      "save", po::value(&savePath), "Write a savegame at the end")(
      "replay", po::value(&replayPath),
      "Play back a recorded game (.rpl), by default up to its end; the commands of all players come from the file")(
      "record", po::value(&recordDir), "Record the game as a replay in this folder")(
      "report", po::value(&reportEvery)->default_value(0), "Print status every N game minutes")(
      "snapshot-every", po::value(&snapshotEvery),
      "Take a snapshot of the game state (as for saving) every N game frames (must not change the game)")(
      "hash", po::bool_switch(&printHash), "Print a hash of the complete game state at the end")(
      "map-report", po::value(&mapReport),
      "Print building sites (territory) and resources around every headquarters (radius N, deposits 2N) at the start")(
      "sea", po::bool_switch(&sea), "Print ships built, expeditions waiting and colonies founded; harbors and ships at the end")(
      "foreign", po::bool_switch(&foreign),
      "Report figures (no soldiers) outside their own territory and every step into another player's territory: "
      "job, state, goal, origin, reason; also store settings and figures walking to other players' objects")(
      "foreign-all", po::bool_switch(&foreignAll), "With --foreign: print every figure, not only 3 per kind")(
      "send-out", po::value(&sendOut)->multitoken(),
      "Set 'send out' for these jobs (enum numbers) in the headquarters of player 0 at the start")(
      "damage-test", po::value(&damageTests),
      "Robustness test: load N damaged copies of the --load or --map file (must fail or play, never crash)");
    po::variables_map vm;
    try
    {
        po::store(po::parse_command_line(argc, argv, desc), vm);
        po::notify(vm);
    } catch(const std::exception& e)
    {
        std::cerr << e.what() << "\n" << desc << std::endl;
        return 2;
    }
    if(vm.count("help") || (map.empty() && loadPath.empty() && replayPath.empty() && mission.empty()))
    {
        std::cout << desc << std::endl;
        return vm.count("help") ? 0 : 2;
    }

    DataPaths paths = DataPaths::detect(dataDir);
    if(freeData)
    {
        if(!paths.hasFreeData())
        {
            std::cerr << "Free game world not found (set WEILER_FREE_DATA to its folder)" << std::endl;
            return 3;
        }
        paths.selectDataSet(DataPaths::DataSet::Free);
    }
    if(!paths.hasGameData())
    {
        std::cerr << "Game data not usable: " << paths.missingGameDataReason() << std::endl;
        return 3;
    }
    paths.apply();

    if((objective != "domination" && objective != "none") || (level != "easy" && level != "medium" && level != "hard"))
    {
        std::cerr << "--objective: domination or none, --level: easy, medium or hard" << std::endl;
        return 2;
    }
    const AI::Level aiLevel = level == "easy" ? AI::Level::Easy : level == "medium" ? AI::Level::Medium : AI::Level::Hard;
    const std::optional<unsigned> loadSeed =
      vm.count("seed") && !vm["seed"].defaulted() ? std::optional<unsigned>(seed) : std::nullopt;
    auto startSession = [&](const std::string& load, const std::string& mapFile) {
        if(!load.empty())
            return Session::loadGame(load, loadSeed);
        if(!mission.empty())
            return Session::newGame(makeHeadlessMission(paths, mission, seed, human, aiLevel));
        NewGameSetup setup;
        bfs::path mapPath(mapFile);
        if(!mapPath.is_absolute() && !bfs::exists(mapPath))
            mapPath = paths.gameData / mapPath;
        setup.map = mapPath;
        setup.seed = seed;
        setup.ggs.objective = objective == "none" ? GameObjective::None : GameObjective::TotalDomination;
        for(unsigned i = 0; i < numAIs + (human ? 1 : 0) && i < MAX_PLAYERS; ++i)
        {
            PlayerInfo pi;
            pi.ps = human && i == 0 ? PlayerState::Occupied : PlayerState::AI;
            pi.aiInfo = AI::Info(AI::Type::Default, aiLevel);
            pi.name = "AI " + std::to_string(i + 1);
            pi.nation = Nation(i % 4);
            pi.color = PLAYER_COLORS[i % PLAYER_COLORS.size()];
            pi.team = Team::None;
            setup.players.push_back(pi);
        }
        return Session::newGame(setup);
    };

    if(damageTests)
        return runDamageTests(loadPath.empty() ? map : loadPath, !loadPath.empty(), damageTests, paths, startSession);

    std::unique_ptr<Session> session;
    try
    {
        session = replayPath.empty() ? startSession(loadPath, map) : Session::loadReplay(replayPath);
    } catch(const std::exception& e)
    {
        std::cerr << "Could not start game: " << e.what() << std::endl;
        return 4;
    }
    if(!recordDir.empty())
    {
        const bfs::path file = session->startRecording(recordDir);
        if(file.empty())
        {
            std::cerr << "Could not record the game in " << recordDir << std::endl;
            return 6;
        }
        std::cout << "recording " << file.string() << std::endl;
    }

    const unsigned gfPerMinute = static_cast<unsigned>(
      std::chrono::minutes(1) / std::chrono::milliseconds(SPEED_GF_LENGTHS[GameSpeed::Normal]));
    unsigned numGFs = vm.count("gfs") ? extraGFs : minutes * gfPerMinute;
    // A replay runs to its end unless a length is given
    if(session->isReplay() && !vm.count("gfs") && vm["minutes"].defaulted())
        numGFs = session->replayEndGF() > session->getGF() ? session->replayEndGF() - session->getGF() : 0;
    const unsigned targetGF = session->getGF() + numGFs;
    for(const std::string& job : sendOut)
    {
        // Same command as the store sheet of the interface, executed for player 0
        const GamePlayer& p0 = session->world().getPlayer(0);
        session->SetInventorySetting(p0.getHQPos(), static_cast<Job>(std::stoi(job)),
                                     InventorySetting(EInventorySetting::Send));
    }
    ForeignWatch watch(foreignAll);
    std::optional<ForeignEntryLog> entries;
    Subscription contactSub;
    if(foreign)
    {
        printStoreSettings(*session);
        entries.emplace(
          *session, [](const std::string& line) { std::cout << line << std::endl; }, std::nullopt, 0);
        contactSub = session->world().getNotifications().subscribe<FigureNote>(
          [&watch, &session](const FigureNote& note) { watch.onEntry(*session, note); });
    }
    if(mapReport)
        printMapReport(*session, mapReport);
    Subscription shipSub, expeditionSub;
    if(sea)
    {
        auto& notes = session->world().getNotifications();
        shipSub = notes.subscribe<ShipNote>([&session](const ShipNote& note) {
            std::cout << "[see] GF " << session->getGF() << " P" << note.player
                      << (note.type == ShipNote::Constructed ? " Schiff gebaut" : " Schiff verloren") << " ("
                      << note.pos.x << "," << note.pos.y << ")" << std::endl;
        });
        expeditionSub = notes.subscribe<ExpeditionNote>([&session](const ExpeditionNote& note) {
            std::cout << "[see] GF " << session->getGF() << " P" << note.player
                      << (note.type == ExpeditionNote::Waiting ? " Expedition wartet" : " Kolonie gegründet") << " ("
                      << note.pos.x << "," << note.pos.y << ")" << std::endl;
        });
    }
    if(session->hasScript())
    {
        // Mission scripts: message boxes and completed chapters as log lines
        session->setLuaMessageHandler([&session](const LuaMessage& msg) {
            std::string text = msg.text.substr(0, msg.text.find('\n'));
            std::cout << "[mission] GF " << session->getGF() << (msg.isMissionStatement ? " statement" : " message")
                      << (msg.isError ? " (error)" : "") << " \"" << msg.title << "\": " << text << std::endl;
        });
        session->onChapterCompleted = [&session](const std::string& id, unsigned chapter) {
            std::cout << "[mission] GF " << session->getGF() << " chapter completed: " << id << " " << chapter
                      << std::endl;
        };
    }
    const auto start = std::chrono::steady_clock::now();
    while(session->getGF() < targetGF && !session->isFinished())
    {
        try
        {
            session->runGF();
        } catch(const std::exception& e)
        {
            // Errors of a mission script end up here (the Lua interface throws)
            std::cerr << "Game stopped at GF " << session->getGF() << ": " << e.what() << std::endl;
            return 7;
        }
        if(foreign && session->getGF() % 10 == 0)
            watch.scan(*session);
        if(snapshotEvery && session->getGF() % snapshotEvery == 0)
            stateHash(*session);
        if(reportEvery && session->getGF() % (reportEvery * gfPerMinute) == 0)
            printStatus(*session);
    }
    const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    printStatus(*session);
    if(sea)
    {
        const auto& w = session->world();
        for(unsigned i = 0; i < w.getNumPlayers(); ++i)
        {
            const GamePlayer& p = w.getPlayer(i);
            if(p.isUsed())
                std::cout << "[see] P" << i << " Häfen " << p.getBuildingRegister().getHarbors().size()
                          << ", Schiffe " << p.getNumShips() << std::endl;
        }
    }
    if(foreign)
    {
        watch.summary();
        std::cout << "[fremd-summe] Figuren im Gebiet eines anderen Spielers: " << entries->count()
                  << ", davon ohne Kontakt der Gebiete: " << watch.beforeContact_ << std::endl;
    }
    if(session->isReplay())
    {
        if(const auto gf = session->replayDesyncGF())
            std::cout << "replay: differs from the recording from GF " << *gf << std::endl;
        else
            std::cout << "replay: matches the recording (end GF " << session->replayEndGF() << ")" << std::endl;
    }
    std::cout << "Simulated " << numGFs << " GF in " << std::fixed << std::setprecision(1) << secs << " s ("
              << std::setprecision(0) << numGFs / std::max(secs, 1e-3) << " GF/s)" << std::endl;
    std::cout << "checksum " << session->checksum() << std::endl;
    if(printHash)
        std::cout << "statehash " << std::hex << stateHash(*session) << std::dec << std::endl;
    if(!savePath.empty())
    {
        if(!session->save(savePath))
        {
            std::cerr << "Saving failed" << std::endl;
            return 5;
        }
        std::cout << "saved " << savePath << std::endl;
    }
    return 0;
}
