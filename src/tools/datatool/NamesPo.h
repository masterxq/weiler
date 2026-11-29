// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Name theme of the free data set (data/free/theme/names.tsv): check it and turn its German names into a gettext
// catalog that replaces the building, ware and job names of the core translation (rttr-de.po).

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct NamesOptions
{
    /// names.tsv to check
    boost::filesystem::path tsv;
    /// If not empty: write a PO file msgid (English name of the core) -> msgstr (German name of the theme)
    boost::filesystem::path po;
};

/// Check the file (every building, ware and job type of the core and every text with German and English name) and
/// write the PO file. Prints the problems and a summary line "names: ..., N problems". Returns the exit code.
int runNames(const NamesOptions& options, std::ostream& out);

} // namespace weiler::datatool
