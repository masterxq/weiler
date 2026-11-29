// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Roles.h"
#include "Inventory.h"
#include "Json.h"
#include "gameData/MilitaryConsts.h"
#include "gameData/NationConsts.h"
#include <algorithm>
#include <functional>
#include <map>
#include <ostream>
#include <set>
#include <stdexcept>

namespace weiler::datatool {

namespace {
constexpr const char* fightTable = "fights";

/// Fight and hit animations of the other native nations from the Roman ones, position by position in
/// FIGHT_ANIMATIONS and HIT_SOLDIERS (an index used at several positions takes the first Roman index)
std::vector<std::pair<unsigned, unsigned>> fightPairs()
{
    std::vector<std::pair<unsigned, unsigned>> pairs;
    std::set<unsigned> seen;
    const auto add = [&](unsigned target, unsigned source) {
        if(target != source && seen.insert(target).second)
            pairs.emplace_back(target, source);
    };
    const auto& rom = FIGHT_ANIMATIONS[Nation::Romans];
    for(const Nation nation : {Nation::Vikings, Nation::Japanese, Nation::Africans})
    {
        const auto& nat = FIGHT_ANIMATIONS[nation];
        for(unsigned rank = 0; rank < NUM_SOLDIER_RANKS; ++rank)
        {
            for(unsigned dir = 0; dir < 2; ++dir)
            {
                for(unsigned step = 0; step < 8; ++step)
                    add(nat[rank][dir].attacking[step], rom[rank][dir].attacking[step]);
                for(unsigned i = 0; i < 3; ++i)
                {
                    for(unsigned step = 0; step < 8; ++step)
                        add(nat[rank][dir].defending[i][step], rom[rank][dir].defending[i][step]);
                }
                add(HIT_SOLDIERS[nation][rank] + dir, HIT_SOLDIERS[Nation::Romans][rank] + dir);
            }
        }
    }
    std::sort(pairs.begin(), pairs.end());
    return pairs;
}

std::string describe(const Role& r)
{
    return r.archive + (r.space == "items" ? "" : " " + r.space) + " " + std::to_string(r.from) + "-"
           + std::to_string(r.to) + " (" + r.role + ")";
}

std::string describe(const CopyRule& c)
{
    std::string s = "copy " + c.source + " -> " + c.target;
    if(c.kind == CopyRule::Kind::Range)
        s += " " + std::to_string(c.from) + "-" + std::to_string(c.to);
    else if(c.kind == CopyRule::Kind::Table)
        s += " (table " + c.table + ")";
    return s;
}

/// Number of indices of a space (exclusive upper bound)
unsigned spaceSize(const ArchiveInfo& a, const std::string& space)
{
    if(a.kind == "bob")
    {
        if(space == "ids")
            return static_cast<unsigned>(a.bob.ids.size());
        if(space == "bodies")
            return static_cast<unsigned>(a.bob.bodies.size());
        return 0;
    }
    return space == "items" ? a.count : 0;
}

/// Occupied indices of a space
std::vector<unsigned> occupied(const ArchiveInfo& a, const std::string& space)
{
    std::vector<unsigned> result;
    if(a.kind == "bob")
    {
        for(unsigned i = 0; i < spaceSize(a, space); ++i)
        {
            if(space != "bodies" || a.bob.bodies[i].present)
                result.push_back(i);
        }
    } else if(space == "items")
    {
        for(const ItemInfo& it : a.items)
            result.push_back(it.index);
    }
    return result;
}
} // namespace

std::vector<std::string> copyTables()
{
    return {fightTable};
}

std::vector<std::pair<unsigned, unsigned>> expandCopy(const CopyRule& rule)
{
    std::vector<std::pair<unsigned, unsigned>> pairs;
    if(rule.kind == CopyRule::Kind::Range)
    {
        for(unsigned i = rule.from; i <= rule.to; ++i)
            pairs.emplace_back(i, rule.sourceFrom + (i - rule.from));
    } else if(rule.kind == CopyRule::Kind::Table && rule.table == fightTable)
        pairs = fightPairs();
    return pairs;
}

RoleMap readRoles(const boost::filesystem::path& file)
{
    const JsonValue root = parseJsonFile(file);
    if(root.getInt("format") != 1)
        throw std::runtime_error(file.string() + ": unsupported role map format");
    RoleMap map;
    for(const auto& [name, desc] : root.at("groups").object())
        map.groups[name] = desc.asString();
    for(const JsonValue& v : root.at("roles").array())
    {
        Role r;
        r.archive = v.getString("archive");
        r.space = v.getString("space", "items");
        r.from = static_cast<unsigned>(v.getInt("from", -1));
        r.to = static_cast<unsigned>(v.getInt("to", r.from));
        r.group = v.getString("group");
        r.role = v.getString("role");
        r.formula = v.getString("formula");
        r.ref = v.getString("ref");
        r.note = v.getString("note");
        r.freeBox = v.getString("box") == "free";
        map.roles.push_back(std::move(r));
    }
    if(const JsonValue* copies = root.find("copies"))
    {
        for(const JsonValue& v : copies->array())
        {
            CopyRule c;
            c.target = v.getString("target");
            c.source = v.getString("source");
            if(v.find("table"))
            {
                c.kind = CopyRule::Kind::Table;
                c.table = v.getString("table");
            } else if(v.find("from"))
            {
                c.kind = CopyRule::Kind::Range;
                c.from = static_cast<unsigned>(v.getInt("from"));
                c.to = static_cast<unsigned>(v.getInt("to", c.from));
                c.sourceFrom = static_cast<unsigned>(v.getInt("sourceFrom", c.from));
            }
            c.why = v.getString("why");
            map.copies.push_back(std::move(c));
        }
    }
    return map;
}

void checkRoles(const Inventory& ref, const boost::filesystem::path& rolesFile, const RoleReport& report,
                RoleStats& stats)
{
    const RoleMap map = readRoles(rolesFile);
    stats.roles = static_cast<unsigned>(map.roles.size());
    stats.copies = static_cast<unsigned>(map.copies.size());

    for(const auto& [group, desc] : map.groups)
    {
        if(desc.empty())
            report(true, "roles", "group '" + group + "' has no description");
    }

    // (archive, space) -> index -> role (position in map.roles)
    using Key = std::pair<std::string, std::string>;
    std::map<Key, std::map<unsigned, size_t>> assigned;
    for(size_t ri = 0; ri < map.roles.size(); ++ri)
    {
        const Role& r = map.roles[ri];
        const ArchiveInfo* a = ref.find(r.archive);
        if(!a)
        {
            report(true, "roles", "role for unknown archive " + r.archive);
            continue;
        }
        const unsigned size = spaceSize(*a, r.space);
        if(size == 0)
        {
            report(true, "roles", describe(r) + ": space '" + r.space + "' does not exist in " + a->kind + " archives");
            continue;
        }
        if(r.from > r.to || r.to >= size)
        {
            report(true, "roles", describe(r) + ": bad range (size " + std::to_string(size) + ")");
            continue;
        }
        if(r.role.empty() || r.ref.empty() || r.group.empty())
            report(true, "roles", describe(r) + ": role, group and ref are required");
        if(!map.groups.count(r.group))
            report(true, "roles", describe(r) + ": group '" + r.group + "' is not listed in 'groups'");
        auto& slots = assigned[Key(r.archive, r.space)];
        const auto used = occupied(*a, r.space);
        const std::set<unsigned> usedSet(used.begin(), used.end());
        unsigned hits = 0;
        for(unsigned i = r.from; i <= r.to; ++i)
        {
            const auto [it, inserted] = slots.emplace(i, ri);
            if(!inserted)
                report(true, "roles", describe(r) + ": index " + std::to_string(i) + " already has the role "
                                        + describe(map.roles[it->second]));
            hits += usedSet.count(i) ? 1 : 0;
        }
        if(hits == 0)
            report(false, "roles", describe(r) + ": covers no occupied index");
    }

    // Copy rules: target archive -> target index -> (source archive, source index)
    std::map<std::string, std::map<unsigned, std::pair<std::string, unsigned>>> copied;
    std::map<std::string, std::string> archiveCopies;
    const std::vector<std::string> tables = copyTables();
    for(const CopyRule& c : map.copies)
    {
        const ArchiveInfo* t = ref.find(c.target);
        const ArchiveInfo* s = ref.find(c.source);
        if(!t || !s)
        {
            report(true, "copies", describe(c) + ": unknown archive");
            continue;
        }
        if(t->kind != "archive" || s->kind != "archive")
        {
            report(true, "copies", describe(c) + ": only for LST/DAT/BBM/LBM archives");
            continue;
        }
        if(c.why.empty())
            report(true, "copies", describe(c) + ": 'why' is required");
        if(c.kind == CopyRule::Kind::Archive)
        {
            if(archiveCopies.count(c.target))
                report(true, "copies", describe(c) + ": the target already is a copy of " + archiveCopies[c.target]);
            archiveCopies[c.target] = c.source;
            // Copied indices need the type of the original target (empty source indices need an own role, which
            // the coverage check below reports)
            for(const ItemInfo& ti : t->items)
            {
                const ItemInfo* si = s->find(ti.index);
                if(si && si->type != ti.type)
                    report(true, "copies", describe(c) + ": #" + std::to_string(ti.index) + " has type " + si->type
                                             + " in the source, " + ti.type + " in the original target");
            }
            continue;
        }
        if(c.kind == CopyRule::Kind::Table && std::find(tables.begin(), tables.end(), c.table) == tables.end())
        {
            report(true, "copies", describe(c) + ": unknown table");
            continue;
        }
        const auto pairs = expandCopy(c);
        if(pairs.empty())
            report(true, "copies", describe(c) + ": no indices");
        for(const auto& [target, source] : pairs)
        {
            if(target >= t->count || source >= s->count)
            {
                report(true, "copies", describe(c) + ": #" + std::to_string(target) + " <- #"
                                         + std::to_string(source) + " outside of the archive");
                continue;
            }
            const ItemInfo* ti = t->find(target);
            const ItemInfo* si = s->find(source);
            if(ti && !si)
                report(true, "copies", describe(c) + ": source #" + std::to_string(source) + " is empty");
            else if(ti && si->type != ti->type)
                report(true, "copies", describe(c) + ": #" + std::to_string(target) + " is " + ti->type
                                         + ", source #" + std::to_string(source) + " is " + si->type);
            const auto [it, inserted] = copied[c.target].emplace(target, std::make_pair(c.source, source));
            if(!inserted)
                report(true, "copies", describe(c) + ": #" + std::to_string(target) + " is already copied from "
                                         + it->second.first + " #" + std::to_string(it->second.second));
        }
    }

    // Role of an index (depth limited). Source indices that are empty in the original are fine as long as they
    // resolve further (e.g. a winter file copied from a copy).
    struct Resolved
    {
        const Role* role = nullptr;
        std::string archive;
        unsigned index = 0;
    };
    std::function<Resolved(const std::string&, unsigned, unsigned, std::string&)> resolve;
    // Precedence: index copy (range/table) > own role > archive copy
    resolve = [&](const std::string& archive, unsigned index, unsigned depth, std::string& why) -> Resolved {
        if(depth > 4)
        {
            why = "copy chain too long";
            return {};
        }
        const auto rc = copied.find(archive);
        if(rc != copied.end() && rc->second.count(index))
        {
            const auto& src = rc->second.at(index);
            return resolve(src.first, src.second, depth + 1, why);
        }
        const auto own = assigned.find(Key(archive, "items"));
        if(own != assigned.end())
        {
            const auto it = own->second.find(index);
            if(it != own->second.end())
                return {&map.roles[it->second], archive, index};
        }
        if(archiveCopies.count(archive))
            return resolve(archiveCopies.at(archive), index, depth + 1, why);
        why = depth ? "no role for the copy source " + archive + " #" + std::to_string(index) : "no role";
        return {};
    };

    for(const ArchiveInfo& a : ref.archives)
    {
        const std::vector<std::string> spaces =
          a.kind == "bob" ? std::vector<std::string>{"ids", "bodies"} : std::vector<std::string>{"items"};
        for(const std::string& space : spaces)
        {
            const auto own = assigned.find(Key(a.path, space));
            for(unsigned index : occupied(a, space))
            {
                ++stats.indices;
                Resolved res;
                std::string why;
                if(space == "items")
                {
                    res = resolve(a.path, index, 0, why);
                    // The final source must have the type of the original index
                    const ArchiveInfo* s = res.role ? ref.find(res.archive) : nullptr;
                    const ItemInfo* si = s ? s->find(res.index) : nullptr;
                    const ItemInfo* ti = a.find(index);
                    if(res.role && res.archive != a.path && (!si || si->type != ti->type))
                    {
                        why = "copy source " + res.archive + " #" + std::to_string(res.index)
                              + (si ? " has type " + si->type + " instead of " + ti->type : " is empty in the original");
                        res.role = nullptr;
                    }
                } else if(own != assigned.end() && own->second.count(index))
                    res = {&map.roles[own->second.at(index)], a.path, index};
                else
                    why = "no role";
                if(!res.role)
                {
                    ++stats.unassigned;
                    report(true, "unassigned",
                           a.path + (space == "items" ? "" : " " + space) + " #" + std::to_string(index) + ": " + why);
                    continue;
                }
                if(res.archive == a.path && res.index == index)
                    ++stats.byRole;
                else
                    ++stats.byCopy;
                ++stats.perGroup[res.role->group];
            }
        }
    }
}

std::set<std::pair<std::string, unsigned>> freeBoxIndices(const Inventory& ref, const RoleMap& map)
{
    std::set<std::pair<std::string, unsigned>> out;
    for(const Role& r : map.roles)
    {
        const ArchiveInfo* a = ref.find(r.archive);
        if(!r.freeBox || r.space != "items" || !a)
            continue;
        for(unsigned i = r.from; i <= r.to; ++i)
        {
            if(a->find(i))
                out.emplace(r.archive, i);
        }
    }
    // Copies inherit it from their source; repeat for chains of copy rules
    for(bool changed = true; changed;)
    {
        changed = false;
        for(const CopyRule& c : map.copies)
        {
            const ArchiveInfo* t = ref.find(c.target);
            if(!t)
                continue;
            const auto add = [&](unsigned target, unsigned source) {
                if(t->find(target) && out.count({c.source, source}) && out.emplace(c.target, target).second)
                    changed = true;
            };
            if(c.kind == CopyRule::Kind::Archive)
            {
                for(const ItemInfo& it : t->items)
                    add(it.index, it.index);
            } else
            {
                for(const auto& [target, source] : expandCopy(c))
                    add(target, source);
            }
        }
    }
    return out;
}

void writeExpandedCopies(const Inventory& ref, const RoleMap& map, std::ostream& out)
{
    JsonWriter w(out);
    w.beginObject();
    w.field("format", 1);
    w.key("copies");
    w.beginArray();
    for(const CopyRule& c : map.copies)
    {
        const ArchiveInfo* t = ref.find(c.target);
        w.newline(1);
        w.beginObject();
        w.field("target", c.target);
        w.field("source", c.source);
        w.field("why", c.why);
        if(c.kind == CopyRule::Kind::Archive)
            w.field("archive", 1);
        else
        {
            w.key("pairs");
            w.beginArray();
            for(const auto& [target, source] : expandCopy(c))
            {
                if(t && t->find(target))
                    w.raw("[" + std::to_string(target) + ", " + std::to_string(source) + "]");
            }
            w.endArray();
        }
        w.endObject();
    }
    w.endArray();
    w.endObject();
    out << '\n';
}

} // namespace weiler::datatool
