// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace weiler::datatool {

struct CheckOptions
{
    /// Game data folder to check (may be empty: only the role map is checked)
    boost::filesystem::path data;
    /// Reference inventory (structure of the original data)
    boost::filesystem::path inventory;
    /// Role map: every occupied index of the inventory needs a role
    boost::filesystem::path roles;
    /// RTTR folder (gamedata/world/*.lua, sound.scs); empty: found like the game does
    boost::filesystem::path rttr;
    /// Rules of the free data set (also enabled by FREEDATA.INI in the data folder)
    bool free = false;
    bool verbose = false;
};

/// Run all checks, print errors, warnings and a summary line. Returns the exit code (0: no errors).
int runCheck(const CheckOptions& options, std::ostream& out);

} // namespace weiler::datatool
