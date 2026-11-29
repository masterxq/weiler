// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include "gameTypes/BuildingType.h"
#include "gameTypes/GoodTypes.h"
#include "gameTypes/JobTypes.h"
#include "helpers/EnumArray.h"
#include <boost/filesystem/path.hpp>
#include <array>
#include <string>
#include <vector>

namespace weiler {

/// Texts of the user interface that name things of the game world beyond the building, ware and job names
enum class ThemeText
{
    Granite,        // natural rock that the quarry works on
    MineSite,       // building site quality for mines
    Coins,          // short name of the coins (promotion of soldiers, statistics)
    TutorialBuild,  // introduction: step "Bauen"
    HelpBuildSites, // help: marks of the building sites
    HelpMessages,   // help: messages and the house button
    HelpKeys,       // help: keyboard
};
constexpr unsigned NUM_THEME_TEXTS = static_cast<unsigned>(ThemeText::HelpKeys) + 1;

// German names shown in the user interface: those of the active name theme (free game world), else Weiler's names
// for the original data. The pointers stay valid until the name theme changes (setNameTheme/resetNameTheme): use
// them right away or copy them.
const char* buildingName(BuildingType bt);
const char* wareName(GoodType gt);
const char* jobName(Job job);
const char* themeText(ThemeText t);
/// Shown name of a ship: the core picks a name from its own list (stored in save games); a name theme with ship
/// names maps it to one of its names (always the same one for a core name), else the core name is shown
std::string shipName(const std::string& coreName);

/// Names of a game world, read from a names.tsv (tab separated: kind, enum, de, en; kind is building, ware, job, text
/// or ship; enum is the name of the enumerator of the core, for text the key of ThemeText, for ship any unique key;
/// ship names are optional; lines starting with # and empty lines are ignored; the first other line is the header
/// "kind enum de en")
struct NameTheme
{
    struct Entry
    {
        std::string de, en;
    };
    helpers::EnumArray<Entry, BuildingType> buildings;
    helpers::EnumArray<Entry, GoodType> wares;
    helpers::EnumArray<Entry, Job> jobs;
    std::array<Entry, NUM_THEME_TEXTS> texts;
    /// Ship names (may be empty: then the names of the core are shown)
    std::vector<Entry> ships;

    /// Read the file. Problems (syntax, unknown or repeated keys, a building, ware or job type of the core or a text
    /// without German or English name) are added to errors. Returns false if the file could not be read at all.
    bool load(const boost::filesystem::path& file, std::vector<std::string>& errors);
};

/// Use the names of the file (free game world). On problems the names stay as they are and false is returned.
bool setNameTheme(const boost::filesystem::path& file, std::string* error = nullptr);
/// Back to Weiler's names for the original data
void resetNameTheme();
/// True if a name theme is active
bool hasNameTheme();

/// Identifier of the enumerator (as in names.tsv), empty for unused ones (BuildingType::Nothing9)
const char* enumId(BuildingType bt);
const char* enumId(GoodType gt);
const char* enumId(Job job);
const char* enumId(ThemeText t);

} // namespace weiler
