// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Role map (data/free/reference/roles.json): what every index of the original structure is used for (role, group,
// parameter formula, code reference) and which archives or indices are copies of others in the free data set.

#include <boost/filesystem/path.hpp>
#include <functional>
#include <iosfwd>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace weiler::datatool {

struct Inventory;

struct Role
{
    std::string archive;
    /// items (archive entries), ids (bob ids of a BOB file), bodies (body images of a BOB file)
    std::string space = "items";
    unsigned from = 0, to = 0;
    std::string group, role, formula, ref, note;
    /// The free data set may draw these entries at any size ("box": "free" in roles.json, e.g. interface icons that
    /// the interface scales into its cells): check gives no warning for a visible box that differs
    bool freeBox = false;
};

struct CopyRule
{
    enum class Kind
    {
        Archive, // whole archive: target[i] <- source[i]
        Range,   // target [from, to] <- source [sourceFrom, ...]
        Table    // pairs computed from a table of the game code (see copyTables())
    };
    Kind kind = Kind::Archive;
    std::string target, source;
    unsigned from = 0, to = 0, sourceFrom = 0;
    std::string table;
    std::string why;
};

struct RoleMap
{
    std::map<std::string, std::string> groups;
    std::vector<Role> roles;
    std::vector<CopyRule> copies;
};

/// Read roles.json, throws std::runtime_error on syntax errors
RoleMap readRoles(const boost::filesystem::path& file);

/// Names of the tables usable in copy rules of kind Table
std::vector<std::string> copyTables();

/// Index pairs (target, source) of a copy rule of kind Range or Table (empty for Archive)
std::vector<std::pair<unsigned, unsigned>> expandCopy(const CopyRule& rule);

struct RoleStats
{
    unsigned indices = 0, byRole = 0, byCopy = 0, unassigned = 0, roles = 0, copies = 0;
    /// Indices per group (copies count for the group of their source)
    std::map<std::string, unsigned> perGroup;
};

/// Report callback: isError, kind, message
using RoleReport = std::function<void(bool, const std::string&, const std::string&)>;

/// Check the role map against the reference inventory: every occupied index needs exactly one role or a copy rule
/// whose source has the same type and a role; copied indices need the same type as their source.
void checkRoles(const Inventory& ref, const boost::filesystem::path& rolesFile, const RoleReport& report,
                RoleStats& stats);

/// (archive, index) of every occupied index of the reference whose role has "box": "free", including the targets of
/// copy rules whose source index has it
std::set<std::pair<std::string, unsigned>> freeBoxIndices(const Inventory& ref, const RoleMap& map);

/// Write all copy rules expanded to occupied target indices as JSON (input for the packer)
void writeExpandedCopies(const Inventory& ref, const RoleMap& map, std::ostream& out);

} // namespace weiler::datatool
