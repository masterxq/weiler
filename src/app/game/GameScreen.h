// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "DataPaths.h"
#include "GameInterface.h"
#include "Screen.h"
#include "Session.h"
#include "gfx/Minimap.h"
#include "gfx/WorldView.h"
#include <functional>
#include <future>
#include <memory>

class GameWorldViewer;

namespace weiler {

class ForeignEntryLog;
class Hud;

/// The running game: world view, input gestures, game loop with pause and fast forward.
class GameScreen : public Screen, public GameInterface
{
public:
    GameScreen(App& app, std::unique_ptr<Session> session);
    ~GameScreen() override;

    void update(double dt) override;
    void draw() override;
    const char* name() const override { return "game"; }
    bool still() const override { return paused_; }
    void onPointer(const PointerEvent& ev) override;
    void onWheel(float x, float y, float delta) override;
    void onKey(SDL_Keycode key, bool down) override;
    bool onBack() override;
    void onSuspend() override;
    bool testPoint(const std::string& spec, float& x, float& y) override;
    bool testCommand(const std::string& cmd, const std::vector<std::string>& args) override;

    // Access for the HUD
    Session& session() { return *session_; }
    GameWorldViewer& viewer() { return *gwv_; }
    gfx::WorldView& view() { return view_; }
    gfx::Minimap& minimap() { return minimap_; }
    unsigned speedFactor() const { return speedFactor_; }
    void setSpeedFactor(unsigned f);
    bool paused() const { return paused_; }
    void setPaused(bool p);
    unsigned localPlayer() const;
    void jumpTo(MapPoint pt);
    bool quickSave();
    bool quickLoad();
    bool saveTo(const std::string& path);
    /// Replace this game by a savegame; false (and a message) if the file cannot be read
    bool loadFrom(const std::string& path);
    void startTutorial(bool firstStart = false);
    /// Continue this game with the other data set (original data or free world): save, switch, load. False (and
    /// the game goes on) if the data set is missing or the game cannot be saved.
    bool switchDataSet(DataPaths::DataSet set);

    // GameInterface
    void GI_PlayerDefeated(unsigned playerId) override;
    void GI_UpdateMinimap(MapPoint pt) override;
    void GI_FlagDestroyed(MapPoint pt) override;
    void GI_TreatyOfAllianceChanged(unsigned playerId) override;
    void GI_UpdateMapVisibility() override;
    void GI_Winner(unsigned playerId) override;
    void GI_TeamWinner(unsigned playerId) override;
    void GI_StartRoadBuilding(MapPoint startPt, bool waterRoad) override;
    void GI_CancelRoadBuilding() override;
    void GI_BuildRoad() override;
    Cheats& GI_GetCheats() override;

private:
    void runGame(double dt);
    /// Campaign progress: a chapter reported by the mission script, or a mission won by conquest
    void completeMission(const std::string& campaignId, size_t mission);
    void campaignMissionWon();

    std::unique_ptr<Session> session_;
    std::unique_ptr<GameWorldViewer> gwv_;
    std::unique_ptr<Cheats> cheats_;
    gfx::WorldView view_;
    gfx::Minimap minimap_;
    std::unique_ptr<Hud> hud_;
    /// Own figures stepping into foreign territory are written to the log (diagnosis)
    std::unique_ptr<ForeignEntryLog> foreignLog_;
    double accum_ = 0;
    unsigned speedFactor_ = 1;
    bool paused_ = false;
    /// Savegame being written in the background
    std::shared_future<bool> saving_;
    double lastAutosave_ = 0;
    MapPoint testFound_ = MapPoint::invalid();
    /// Test hooks: connect an own flag by road to the nearest own flag a road reaches
    bool connectTestFlag(MapPoint flagPt);
    float testMarkX_ = 0, testMarkY_ = 0;
    unsigned testMarkFlags_ = 0;
    friend class Hud;
};

/// Create a game screen for a new or loaded game; shows an error message on failure
std::unique_ptr<Screen> createGameScreen(App& app, std::unique_ptr<Session> session);
/// Start a game at the end of the frame. The current screen and its session are closed first: the core keeps
/// global state (object counters, world pointer, random generators) that only one session may use at a time.
/// `prepare` runs on the new screen before it is shown. On failure the main menu shows the error.
void startGame(App& app, std::function<std::unique_ptr<Session>()> create,
               std::function<void(GameScreen&)> prepare = {});
/// Load the files of the game data needed before any game (palettes, fonts of the core, sounds); loads them again
/// when <RTTR_GAME> points to another folder than last time
bool ensureStartFilesLoaded();

} // namespace weiler
