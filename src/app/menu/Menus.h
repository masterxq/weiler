// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "DataPaths.h"
#include "Session.h"
#include <boost/filesystem/path.hpp>
#include <memory>

namespace weiler {

class App;
class Screen;
class Settings;

/// Game data missing or not reachable: choose a folder (portal dialog or own folder browser), search it, remember it,
/// or play the free world. fromMenu: opened from the settings to set up the original data (back returns to the menu)
std::unique_ptr<Screen> createDataSetupScreen(App& app, bool fromMenu = false);
/// Word mark (emblem above "WEILER"), top = upper edge, scale 1 = about 160 dp high
void drawWordmark(App& app, float cx, float top, float scale, float alpha);
std::unique_ptr<Screen> createMainMenu(App& app);
/// First screen: missing data notice, a game given on the command line, the introduction or the main menu
std::unique_ptr<Screen> createStartScreen(App& app);
void startTutorialGame(App& app, bool firstStart = false);
/// Undo the hand wrapping of original texts (single line breaks), keep paragraphs
std::string reflowText(const std::string& text);
/// Volume sliders and music choice (menu settings and in-game settings sheet); returns the height used
float drawAudioSettings(App& app, float x, float y, float w);
/// Graphics settings (glass effect, frame rate); returns the height used
float drawGraphicsSettings(App& app, float x, float y, float w);
/// Road building settings (drag from flags, building on release, connecting new buildings); returns the height used
float drawRoadSettings(App& app, float x, float y, float w);
/// Second line of a savegame entry: date, map and played time (cached per file version)
std::string saveDescription(const boost::filesystem::path& path);
/// Campaign progress (missions counted from 0): a mission is open when it is the first one or its predecessor is done
void markMissionDone(Settings& settings, const std::string& campaignId, size_t mission);
bool missionDone(const Settings& settings, const std::string& campaignId, size_t mission);
bool missionOpen(const Settings& settings, const std::string& campaignId, size_t mission);
/// Free game: the human player and numAIs AI players. sameNation: the AIs get the nation of the human player (the
/// free world draws only one nation), else the nations alternate
NewGameSetup makeSkirmishSetup(const boost::filesystem::path& map, unsigned numAIs, unsigned seed, AI::Level level,
                               Nation nation, bool sameNation = false);
/// The free world is in use (only one nation, own maps and names)
bool freeWorld(const App& app);

/// A map of the game data in use (or of the user's maps)
struct MapEntry
{
    boost::filesystem::path path;
    std::string name;
    unsigned w = 0, h = 0, players = 0, gfx = 0;
};
/// Maps of the game data in use (DATA/MAPS4, MAPS3, MAPS2, WORLDS) and of the user (WORLDS); maps whose landscape
/// graphics are missing in the game data are left out
std::vector<MapEntry> scanMaps(const DataPaths& paths);

/// Sidecar of a savegame (<file>.ini, e.g. slot1.sav.ini): data set and Weiler version it was saved with
void writeSaveInfo(const boost::filesystem::path& save, DataPaths::DataSet set);
/// Data set a savegame was saved with; false if unknown (savegames of older versions or other programs)
bool readSaveInfo(const boost::filesystem::path& save, DataPaths::DataSet& set);
/// Small badge on a savegame row (top right) when the savegame comes from the other data set
void drawSaveBadge(App& app, const boost::filesystem::path& save, float right, float top);

} // namespace weiler
