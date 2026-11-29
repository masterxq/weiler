// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Map writer of the free data set: node layers written by tools/freedata/mapgen.py (folder with meta.json and one
// <layer>.bin per layer, see tools/freedata/mapkit/layers.py) -> WLD file in the original map format.

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct MapWriteOptions
{
    /// Layer folder (meta.json, z.bin, t1.bin, t2.bin, objtype.bin, objinfo.bin, res.bin, animal.bin)
    boost::filesystem::path layers;
    /// Output file (.WLD); its folder is created
    boost::filesystem::path out;
    /// RTTR folder with gamedata/world/*.lua (empty: found like the game does)
    boost::filesystem::path rttr;
};

/// Check the layers (square size, title, terrain ids of the landscape, harbor bits, headquarters), write the map and
/// read it back (all layers compared). Prints one line with title, size, players and harbors.
/// Returns the exit code (0: written).
int runMapWrite(const MapWriteOptions& options, std::ostream& out);

} // namespace weiler::datatool
