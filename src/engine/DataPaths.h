// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include <boost/filesystem/path.hpp>
#include <atomic>
#include <string>
#include <vector>

namespace weiler {

/// Locations of all data the game needs
struct DataPaths
{
    /// The two sets of game data: the original data of the Gold Edition (not shipped) and the free game world
    /// built from tools/freedata (shipped, same formats and layout, marked by FREEDATA.INI)
    enum class DataSet
    {
        Original,
        Free
    };
    /// Where the original game data was found
    enum class Source
    {
        Argument,    // --data
        Environment, // $WEILER_DATA
        Remembered,  // folder chosen earlier (settings)
        Package,     // package weiler-data (weiler-pack-data)
        User,        // $XDG_DATA_HOME/weiler/S2
        Chosen,      // chosen in the running program
        None         // nothing usable found
    };
    /// State of the remembered folder
    enum class Remembered
    {
        None,        // nothing remembered
        Ok,          // valid
        Unreachable, // the folder is gone or an empty mount point (removable medium not inserted)
        Invalid      // the folder exists but holds no game data (to be forgotten)
    };

    /// Game data in use (folder containing DATA and GFX): originalData or freeGameData, see dataSet
    boost::filesystem::path gameData;
    DataSet dataSet = DataSet::Original;
    /// Original game data (may be missing; then the reason is shown) and where it was found
    boost::filesystem::path originalData;
    Source source = Source::None;
    /// Free game world: root folder (S2/, later campaigns/ and languages/), its game data folder (empty if none
    /// was found) and its name (from FREEDATA.INI)
    boost::filesystem::path freeRoot, freeGameData;
    std::string freeName = "Spandorf";
    /// The remembered folder and its state
    boost::filesystem::path rememberedData;
    Remembered remembered = Remembered::None;
    /// Weiler/RTTR data shipped with the program (contains RTTR/)
    boost::filesystem::path appData;
    /// Fonts, music, translations of the core and the list of the game files Weiler loads (gamedata.list)
    boost::filesystem::path fontDir, musicDir, langDir, gameFileList;
    /// Writable per-user folder (saves, settings, logs)
    boost::filesystem::path userData;

    /// Determine the paths. The original game data is searched in this order: gameDataArg (command line),
    /// $WEILER_DATA, the remembered folder, the package weiler-data, $XDG_DATA_HOME/weiler/S2 (or
    /// ~/.local/share/weiler/S2). The free game world: $WEILER_FREE_DATA (only this one if set), <appData>/free,
    /// the build tree (development builds).
    /// The data set in use: a free folder given as gameDataArg or $WEILER_DATA; else the free world if
    /// dataSetSetting is "free" and it exists; else the original data.
    static DataPaths detect(const std::string& gameDataArg = {}, const std::string& rememberedArg = {},
                            const std::string& dataSetSetting = {});

    /// Folders of the package weiler-data (made by weiler-pack-data), first match wins
    static std::vector<boost::filesystem::path> packageDataCandidates();
    /// Default folder for the game data of the user
    static boost::filesystem::path userGameData();

    /// True if dir holds game data (original or free) with the exact (upper case) file names
    static bool isGameData(const boost::filesystem::path& dir);
    /// True if dir holds the free game world (marker FREEDATA.INI and complete game data)
    static bool isFreeData(const boost::filesystem::path& dir);
    /// True if dir holds the original game data, ignoring the case of the file names
    static bool isGameDataAnyCase(const boost::filesystem::path& dir);
    /// Search root and its sub folders (case-insensitive, links to folders are not followed) for the game data.
    /// Returns an empty path if nothing was found or cancel became true.
    static boost::filesystem::path findGameData(const boost::filesystem::path& root,
                                                const std::atomic<bool>* cancel = nullptr);
    /// Copy the game files Weiler loads (gameFileList) from src (any case) to dst (upper case names)
    bool copyGameData(const boost::filesystem::path& src, const boost::filesystem::path& dst,
                      std::string& error) const;

    /// True if the game data in use looks complete
    bool hasGameData() const;
    /// Human readable description of what is missing in the game data in use (empty if complete)
    std::string missingGameDataReason() const;
    /// True if the original game data (not the free world) is usable
    bool hasOriginalData() const;
    /// True if the free game world is usable
    bool hasFreeData() const;
    bool has(DataSet set) const { return set == DataSet::Free ? hasFreeData() : hasOriginalData(); }
    /// Use the given data set (gameData, langDir); call applyGameData() afterwards
    void selectDataSet(DataSet set);
    /// Folders with campaigns of the data set in use besides those of the RTTR data (free world: free/campaigns)
    std::vector<boost::filesystem::path> campaignDirs() const;
    /// Names of the data set in use (free world: <freeRoot>/theme/names.tsv); empty for the original data or if missing
    boost::filesystem::path nameThemeFile() const;
    /// Value of the setting data.set for a data set ("original" or "free")
    static const char* dataSetKey(DataSet set);

    /// Configure RttrConfig, logging and create the user folders (once per program run)
    void apply() const;
    /// Map <RTTR_GAME> to gameData (after selectDataSet or a new original folder; RttrConfig must be set up)
    void applyGameData() const;

    /// Translations of the core for the original data (langDir in the free world unless it brings its own)
    boost::filesystem::path baseLangDir;
};

} // namespace weiler
