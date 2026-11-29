// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Check.h"
#include "DataPaths.h"
#include "Inventory.h"
#include "Roles.h"
#include "gameData/EdgeDesc.h"
#include "gameData/LandscapeDesc.h"
#include "gameData/TerrainDesc.h"
#include "gameData/WorldDescription.h"
#include "lua/GameDataLoader.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_BitmapBase.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/libsiedler2.h>
#include <libsiedler2/loadMapping.h>
#include <boost/filesystem.hpp>
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>
#include <optional>
#include <set>
#include <ostream>
#include <tuple>

namespace bfs = boost::filesystem;

namespace weiler::datatool {
namespace {

constexpr const char* gamePrefix = "<RTTR_GAME>/";
/// Marker file of the free data set
constexpr const char* freeMarker = "FREEDATA.INI";
/// Visible boxes that differ more than this (relative) only give a warning
constexpr double boxTolerance = 0.5;

class Report
{
public:
    Report(std::ostream& out, bool verbose) : out_(out), verbose_(verbose) {}

    void error(const std::string& kind, const std::string& msg) { add(kind, "ERROR", msg, errors_); }
    void warn(const std::string& kind, const std::string& msg) { add(kind, "WARN", msg, warnings_); }
    void info(const std::string& msg) { out_ << msg << '\n'; }

    unsigned errors() const { return errors_; }
    unsigned warnings() const { return warnings_; }

    void finish()
    {
        for(const auto& [kind, n] : perKind_)
        {
            if(n > maxPerKind && !verbose_)
                out_ << "  (" << (n - maxPerKind) << " more of '" << kind << "', use --verbose)\n";
        }
    }

private:
    static constexpr unsigned maxPerKind = 20;

    void add(const std::string& kind, const char* level, const std::string& msg, unsigned& counter)
    {
        ++counter;
        unsigned& n = perKind_[std::string(level) + " " + kind];
        if(++n <= maxPerKind || verbose_)
            out_ << level << " [" << kind << "] " << msg << '\n';
    }

    std::ostream& out_;
    bool verbose_;
    unsigned errors_ = 0, warnings_ = 0;
    std::map<std::string, unsigned> perKind_;
};

std::string where(const std::string& archive, unsigned index)
{
    return archive + " #" + std::to_string(index);
}

/// Relative deviation of the visible box sizes (0 = same)
double boxDeviation(const std::array<int, 4>& ref, const std::array<int, 4>& cur)
{
    const auto rel = [](int r, int c) { return std::abs(c - r) / static_cast<double>(std::max(r, 1)); };
    return std::max(rel(ref[2], cur[2]), rel(ref[3], cur[3]));
}

void compareBob(const ArchiveInfo& ref, const ArchiveInfo& cur, Report& rep)
{
    const BobInfo& r = ref.bob;
    const BobInfo& c = cur.bob;
    unsigned missingBodies = 0;
    for(unsigned i = 0; i < r.bodies.size(); ++i)
    {
        if(r.bodies[i].present && (i >= c.bodies.size() || !c.bodies[i].present))
            ++missingBodies;
    }
    if(missingBodies)
        rep.error("bob", ref.path + ": " + std::to_string(missingBodies) + " body images missing");
    if(c.links < r.links)
        rep.error("bob", ref.path + ": " + std::to_string(c.links) + " links, the original has "
                           + std::to_string(r.links) + " (" + std::to_string(r.ids.size()) + " bob ids)");
    for(unsigned i = 0; i < std::min(r.bodies.size(), c.bodies.size()); ++i)
    {
        if(r.bodies[i].present && c.bodies[i].present && boxDeviation(r.bodies[i].box, c.bodies[i].box) > boxTolerance)
            rep.warn("box", ref.path + " body " + std::to_string(i) + ": visible box differs more than 50 %");
    }
}

using IndexSet = std::set<std::pair<std::string, unsigned>>;

/// freeBox: entries the free data set may draw at any size (no box warning, see Role::freeBox)
void compareArchive(const ArchiveInfo& ref, const ArchiveInfo& cur, const IndexSet& freeBox, Report& rep)
{
    if(ref.kind == "bob")
    {
        compareBob(ref, cur, rep);
        return;
    }
    for(const ItemInfo& r : ref.items)
    {
        const ItemInfo* c = cur.find(r.index);
        if(!c)
        {
            rep.error("missing", where(ref.path, r.index) + ": missing (original: " + r.type + ")");
            continue;
        }
        if(c->type != r.type)
        {
            rep.error("type", where(ref.path, r.index) + ": type " + c->type + ", the original has " + r.type);
            continue;
        }
        if(r.type == "sound" && c->soundType != r.soundType)
            rep.error("type", where(ref.path, r.index) + ": sound " + c->soundType + ", the original has "
                                + r.soundType);
        if(r.isBitmap() && boxDeviation(r.box, c->box) > boxTolerance && !freeBox.count({ref.path, r.index}))
            rep.warn("box", where(ref.path, r.index) + ": visible box " + std::to_string(c->box[2]) + "x"
                              + std::to_string(c->box[3]) + ", the original has " + std::to_string(r.box[2]) + "x"
                              + std::to_string(r.box[3]));
        if(r.type == "palanim" && (c->first != r.first || c->last != r.last || c->active != r.active))
            rep.warn("palanim", where(ref.path, r.index) + ": color cycle " + std::to_string(c->first) + "-"
                                  + std::to_string(c->last) + (c->active ? "" : " (inactive)")
                                  + ", the original has " + std::to_string(r.first) + "-" + std::to_string(r.last)
                                  + (r.active ? "" : " (inactive)"));
    }
}

/// sound.scs: every listed index needs a mono wave (convertSounds throws otherwise)
void checkSounds(const Inventory& inv, const bfs::path& script, Report& rep)
{
    const ArchiveInfo* sound = inv.find("DATA/SOUNDDAT/SOUND.LST");
    if(!sound || !sound->error.empty())
        return;
    if(!bfs::is_regular_file(script))
    {
        rep.error("rttr", "sound script " + script.string() + " not found");
        return;
    }
    unsigned n = 0;
    libsiedler2::loadMapping(script, [&](unsigned idx, const std::string&) {
        ++n;
        const ItemInfo* it = sound->find(idx);
        if(!it || it->type != "sound" || it->soundType != "wave")
            rep.error("sound", where(sound->path, idx) + ": no wave sound (needed by sound.scs)");
        else if(it->channels != 1)
            rep.error("sound", where(sound->path, idx) + ": " + std::to_string(it->channels)
                                 + " channels, convertSounds needs mono");
    });
    rep.info("sound.scs: " + std::to_string(n) + " indices checked");
}

bool inRange(const Rect& r, const ItemInfo& bmp)
{
    return r.left >= 0 && r.top >= 0 && r.right <= bmp.w && r.bottom <= bmp.h && r.left <= r.right
           && r.top <= r.bottom;
}

std::string gameRelative(const std::string& luaPath)
{
    const std::string prefix(gamePrefix);
    if(luaPath.compare(0, prefix.size(), prefix) != 0)
        return {};
    return luaPath.substr(prefix.size());
}

/// World description (gamedata/world/*.lua): map graphics, textures, positions and palette animations
void checkWorld(const Inventory& inv, const bfs::path& worldDir, Report& rep)
{
    WorldDescription desc;
    try
    {
        GameDataLoader loader(desc, worldDir);
        if(!loader.load())
        {
            rep.error("rttr", "cannot load the world description from " + worldDir.string());
            return;
        }
    } catch(const std::exception& e)
    {
        rep.error("rttr", "cannot load the world description from " + worldDir.string() + ": " + e.what());
        return;
    }
    const auto texture = [&](const std::string& luaPath, const std::string& user) -> const ArchiveInfo* {
        const std::string rel = gameRelative(luaPath);
        if(rel.empty())
            return nullptr; // RTTR asset, not part of the game data
        const ArchiveInfo* a = inv.find(rel);
        if(!a)
            rep.error("world", user + ": " + rel + " is not part of the checked archives");
        else if(!a->error.empty())
            return nullptr; // already reported
        return a;
    };
    const auto checkPos = [&](const ArchiveInfo* a, const Rect& pos, const std::string& user) {
        const ItemInfo* bmp = a ? a->find(0) : nullptr;
        if(!a)
            return;
        if(!bmp || !bmp->isBitmap())
            rep.error("world", user + ": " + a->path + " has no bitmap at index 0");
        else if(!inRange(pos, *bmp))
            rep.error("world", user + ": position outside of " + a->path);
    };
    unsigned anims = 0;
    for(unsigned i = 0; i < desc.landscapes.size(); ++i)
    {
        const LandscapeDesc& l = desc.landscapes.get(DescIdx<LandscapeDesc>(i));
        const std::string rel = gameRelative(l.mapGfxPath);
        const ArchiveInfo* a = rel.empty() ? nullptr : inv.find(rel);
        if(!a)
            rep.error("world", "landscape " + l.name + ": map graphics " + l.mapGfxPath + " not checked");
        for(const auto& road : l.roadTexDesc)
            checkPos(texture(road.texturePath, "road of " + l.name), road.posInTexture, "road of " + l.name);
    }
    for(unsigned i = 0; i < desc.edges.size(); ++i)
    {
        const EdgeDesc& e = desc.edges.get(DescIdx<EdgeDesc>(i));
        checkPos(texture(e.texturePath, "edge " + e.name), e.posInTexture, "edge " + e.name);
    }
    for(unsigned i = 0; i < desc.terrain.size(); ++i)
    {
        const TerrainDesc& t = desc.terrain.get(DescIdx<TerrainDesc>(i));
        const ArchiveInfo* a = texture(t.texturePath, "terrain " + t.name);
        checkPos(a, t.posInTexture, "terrain " + t.name);
        if(a && t.palAnimIdx >= 0)
        {
            ++anims;
            const ItemInfo* anim = a->find(static_cast<unsigned>(t.palAnimIdx));
            if(!anim || anim->type != "palanim")
                rep.error("world", "terrain " + t.name + ": palAnimIdx " + std::to_string(t.palAnimIdx) + " of "
                                     + a->path + " is no palette animation");
            else if(!anim->active)
                rep.error("world", "terrain " + t.name + ": palette animation " + std::to_string(t.palAnimIdx)
                                    + " of " + a->path + " is inactive");
        }
    }
    rep.info("world: " + std::to_string(desc.landscapes.size()) + " landscapes, " + std::to_string(desc.edges.size())
             + " edges, " + std::to_string(desc.terrain.size()) + " terrains, " + std::to_string(anims)
             + " palette animations checked");
}

/// Rules of the free data set (tools/freedata/PLAN.md 2.3): unique colors in PAL5 (lookup takes the first match),
/// black on 0, white on 253 (libsiedler2 decodes shadow bitmaps with the index of white, the lookup throws if white is
/// missing), the transparent color on 254; the other palettes are copies of PAL5; the player color indices 128-131
/// only in player bitmaps (in other bitmaps they would show the placeholder violet instead of the player color).
void checkFreePalette(const bfs::path& data, const Inventory& cur, Report& rep)
{
    libsiedler2::Archiv archive;
    if(libsiedler2::load(data / "GFX/PALETTE/PAL5.BBM", archive) != 0)
        return; // reported by the inventory
    const auto* pal = dynamic_cast<const libsiedler2::ArchivItem_Palette*>(archive.get(0));
    if(!pal)
        return;
    std::map<std::tuple<int, int, int>, unsigned> seen;
    for(unsigned i = 0; i < 256; ++i)
    {
        const libsiedler2::ColorRGB c = pal->get(static_cast<uint8_t>(i));
        const auto key = std::make_tuple(int(c.r), int(c.g), int(c.b));
        const auto it = seen.find(key);
        if(it != seen.end())
            rep.error("palette", "PAL5: index " + std::to_string(i) + " has the same color as index "
                                   + std::to_string(it->second));
        else
            seen.emplace(key, i);
    }
    auto is = [&](unsigned i, int r, int g, int b) {
        const libsiedler2::ColorRGB c = pal->get(static_cast<uint8_t>(i));
        return c.r == r && c.g == g && c.b == b;
    };
    if(!is(254, 255, 0, 143))
        rep.error("palette", "PAL5: index 254 must be the transparent color (255, 0, 143)");
    uint8_t white;
    if(!pal->lookup(libsiedler2::ColorRGB(255, 255, 255), white))
        rep.error("palette", "PAL5: no white (255, 255, 255); shadow bitmaps cannot be loaded without it");
    else if(!is(253, 255, 255, 255))
        rep.error("palette", "PAL5: index 253 must be white");
    if(!is(0, 0, 0, 0))
        rep.error("palette", "PAL5: index 0 must be black");

    // Copies of PAL5: the other palette files and the palette entries inside archives
    auto samePalette = [&](const libsiedler2::ArchivItem_Palette& p) {
        for(unsigned i = 0; i < 256; ++i)
        {
            const libsiedler2::ColorRGB a = p.get(static_cast<uint8_t>(i)), b = pal->get(static_cast<uint8_t>(i));
            if(a.r != b.r || a.g != b.g || a.b != b.b)
                return false;
        }
        return true;
    };
    unsigned palettes = 0, bitmaps = 0;
    for(const ArchiveInfo& a : cur.archives)
    {
        if(!a.error.empty() || a.kind == "bob")
            continue;
        const std::string ext = bfs::path(a.path).extension().string();
        if(ext == ".LBM" || ext == ".WLD" || ext == ".SWD")
            continue;
        libsiedler2::Archiv arch;
        if(libsiedler2::load(data / a.path, arch, pal) != 0)
            continue;
        for(unsigned i = 0; i < arch.size(); ++i)
        {
            const libsiedler2::ArchivItem* item = arch[i];
            if(!item)
                continue;
            if(const auto* p = dynamic_cast<const libsiedler2::ArchivItem_Palette*>(item))
            {
                ++palettes;
                if(!samePalette(*p))
                    rep.error("palette", a.path + " #" + std::to_string(i) + ": palette differs from PAL5");
                continue;
            }
            if(item->getBobType() != libsiedler2::BobType::BitmapRLE && item->getBobType() != libsiedler2::BobType::Bitmap)
                continue;
            const auto* bmp = dynamic_cast<const libsiedler2::ArchivItem_BitmapBase*>(item);
            if(!bmp || bmp->getFormat() != libsiedler2::TextureFormat::Paletted)
                continue;
            ++bitmaps;
            unsigned n = 0;
            for(uint16_t y = 0; y < bmp->getHeight(); ++y)
                for(uint16_t x = 0; x < bmp->getWidth(); ++x)
                {
                    const uint8_t c = bmp->getPixelClrIdx(x, y);
                    if(c >= 128 && c <= 131)
                        ++n;
                }
            if(n)
                rep.warn("palette", a.path + " #" + std::to_string(i) + ": " + std::to_string(n)
                                      + " pixels with player color indices 128-131 in a bitmap without player layer");
        }
    }
    rep.info("palette: PAL5 rules, " + std::to_string(palettes) + " palette copies, " + std::to_string(bitmaps)
             + " bitmaps checked for player color indices");
}
} // namespace

int runCheck(const CheckOptions& opt, std::ostream& out)
{
    Report rep(out, opt.verbose);
    std::optional<Inventory> ref;
    if(!opt.inventory.empty())
    {
        ref = readInventoryJson(opt.inventory);
        rep.info("reference: " + opt.inventory.string() + " (" + std::to_string(ref->archives.size()) + " archives)");
    }

    bfs::path rttr = opt.rttr;
    if(rttr.empty())
        rttr = DataPaths::detect().appData / "RTTR";

    if(!opt.data.empty())
    {
        const bool free = opt.free || bfs::exists(opt.data / freeMarker);
        rep.info("data: " + opt.data.string() + (free ? " (free data set rules)" : ""));
        if(!DataPaths::isGameData(opt.data))
            rep.error("files", "required files missing (DataPaths::isGameData)");
        if(opt.free && !bfs::is_regular_file(opt.data / freeMarker))
            rep.error("files", std::string("marker ") + freeMarker + " missing");

        const Inventory cur = scanGameData(opt.data);
        for(const ArchiveInfo& a : cur.archives)
        {
            if(!a.error.empty())
                rep.error("load", a.path + ": " + a.error);
        }
        for(const char* pal : {"GFX/PALETTE/PAL5.BBM", "GFX/PALETTE/PAL6.BBM", "GFX/PALETTE/PAL7.BBM",
                               "GFX/PALETTE/PALETTI0.BBM", "GFX/PALETTE/PALETTI1.BBM", "GFX/PALETTE/PALETTI8.BBM"})
        {
            const ArchiveInfo* a = cur.find(pal);
            const ItemInfo* p = a ? a->find(0) : nullptr;
            if(a && a->error.empty() && (!p || p->type != "palette"))
                rep.error("palette", std::string(pal) + ": no palette at index 0");
        }
        for(const char* nonEmpty : {"DATA/IO/IO.DAT", "DATA/RESOURCE.DAT"})
        {
            const ArchiveInfo* a = cur.find(nonEmpty);
            if(a && a->error.empty() && a->items.empty())
                rep.error("files", std::string(nonEmpty) + " is empty");
        }
        if(ref)
        {
            IndexSet freeBox;
            if(!opt.roles.empty())
            {
                try
                {
                    freeBox = freeBoxIndices(*ref, readRoles(opt.roles));
                } catch(const std::exception&)
                {
                    // a broken role map is reported by the role check below
                }
            }
            unsigned items = 0;
            for(const ArchiveInfo& r : ref->archives)
            {
                const ArchiveInfo* c = cur.find(r.path);
                if(!c)
                    rep.error("files", r.path + " not checked (not in the archive list)");
                else if(c->error.empty())
                {
                    compareArchive(r, *c, freeBox, rep);
                    items += static_cast<unsigned>(r.items.size());
                }
            }
            rep.info("inventory: " + std::to_string(ref->archives.size()) + " archives, " + std::to_string(items)
                     + " indices compared");
        }
        checkSounds(cur, rttr / "sound.scs", rep);
        checkWorld(cur, rttr / "gamedata" / "world", rep);
        if(free)
            checkFreePalette(opt.data, cur, rep);
    }

    if(!opt.roles.empty())
    {
        if(!ref)
            rep.error("roles", "--roles needs --inventory");
        else
        {
            RoleStats stats;
            checkRoles(*ref, opt.roles,
                       [&](bool isError, const std::string& kind, const std::string& msg) {
                           if(isError)
                               rep.error(kind, msg);
                           else
                               rep.warn(kind, msg);
                       },
                       stats);
            rep.info("roles: " + std::to_string(stats.indices) + " indices, " + std::to_string(stats.byRole)
                     + " by role, " + std::to_string(stats.byCopy) + " by copy rule, "
                     + std::to_string(stats.unassigned) + " unassigned; " + std::to_string(stats.roles) + " roles, "
                     + std::to_string(stats.copies) + " copy rules");
            if(opt.verbose)
            {
                for(const auto& [group, n] : stats.perGroup)
                    rep.info("  group " + group + ": " + std::to_string(n));
            }
        }
    }

    rep.finish();
    out << "check: " << rep.errors() << " errors, " << rep.warnings() << " warnings" << std::endl;
    return rep.errors() ? 1 : 0;
}

} // namespace weiler::datatool
