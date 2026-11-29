// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Local safeguard against accidental similarity: compares every bitmap of the free data set with the bitmap at the
// same index of the original data (shape, colors, details) and writes a ranked list plus contact sheets
// (original | free) for a visual check. The output contains original pixels: it is refused inside a git work tree
// and must never be committed. Never runs in CI (needs the original data).

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct CompareOptions
{
    /// Game data folder of the original (Gold Edition)
    boost::filesystem::path orig;
    /// Game data folder of the free data set (free/S2)
    boost::filesystem::path free;
    /// Output folder for report.tsv and sheet_NN.png (outside of any git work tree)
    boost::filesystem::path out;
    /// Number of entries on the contact sheets (highest score first; flagged entries always)
    unsigned top = 48;
    /// provenance.json of the source tree (generator module per entry); default: <free>/../../src/provenance.json
    boost::filesystem::path provenance;
    /// Entries need a visible area of at least minSize x minSize px in both data sets
    unsigned minSize = 9;
    /// Calibration: compare the original Romans with the other original nations (same function, other artwork)
    /// instead of original with free
    bool baseline = false;
};

/// Run the comparison, print a summary. Returns 0, or 1 when entries other than placeholders are flagged as
/// suspicious (2 on errors).
int runCompare(const CompareOptions& options, std::ostream& out);

} // namespace weiler::datatool
