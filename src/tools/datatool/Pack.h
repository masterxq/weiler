// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Packer of the free data set: source tree (data/free/reference/FORMAT.md) -> archives in the original formats
// (LST, DAT/IDX, BBM, LBM, BOB), with the copy rules of the role map.

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct PackOptions
{
    /// Source tree (folder per archive, 8 bit BMPs named after the RTTR folder convention)
    boost::filesystem::path src;
    /// Output folder (gets DATA/..., GFX/...)
    boost::filesystem::path out;
    /// Reference inventory: archives get at least as many entries as the original (optional)
    boost::filesystem::path inventory;
    /// Role map: copy rules are taken from it (needs inventory); otherwise from copies
    boost::filesystem::path roles;
    /// Copy rules as written by "weiler-datatool copies" (default: <src>/copies.json if it exists)
    boost::filesystem::path copies;
    /// Cut transparent borders of RLE, shadow and player bitmaps (anchor corrected)
    bool trim = true;
    bool verbose = false;
};

/// Pack the source tree. Prints errors, warnings, one line per archive and a summary line
/// "pack: N archives, M items (K own, C copied), E errors, W warnings". Archives with errors are not written.
/// Returns the exit code (0: no errors).
int runPack(const PackOptions& options, std::ostream& out);

} // namespace weiler::datatool
