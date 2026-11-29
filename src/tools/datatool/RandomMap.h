// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Random map of the free data set: the map generator of the RTTR core with a fixed seed, written as a WLD file.

#include <boost/filesystem/path.hpp>
#include <cstdint>
#include <iosfwd>
#include <string>

namespace weiler::datatool {

struct RandomMapOptions
{
    /// Output file (.WLD); its folder is created
    boost::filesystem::path out;
    /// RTTR folder with gamedata/world/*.lua (empty: found like the game does)
    boost::filesystem::path rttr;
    /// Map title in the header (at most 19 characters are kept for the original format)
    std::string name = "Random";
    std::string author = "Weiler";
    uint64_t seed = 1;
    unsigned players = 2;
    /// Width and height (only square maps: the harbor bits of the generator assume width == height)
    unsigned size = 64;
    /// Landscape by its index in the world description (0 greenland, 1 wasteland, 2 winter)
    unsigned landscape = 0;
};

/// Generate and write the map. Prints one line with name, size, players and HQ positions.
/// Returns the exit code (0: written).
int runRandomMap(const RandomMapOptions& options, std::ostream& out);

} // namespace weiler::datatool
