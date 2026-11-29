// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Inventory.h"
#include "Json.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_BitmapBase.h>
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Bob.h>
#include <libsiedler2/ArchivItem_Font.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/ArchivItem_PaletteAnimation.h>
#include <libsiedler2/ArchivItem_Raw.h>
#include <libsiedler2/ArchivItem_Sound.h>
#include <libsiedler2/ArchivItem_Sound_Wave.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/libsiedler2.h>
#include <boost/filesystem.hpp>
#include <algorithm>
#include <map>
#include <ostream>
#include <set>
#include <stdexcept>

namespace bfs = boost::filesystem;
using namespace libsiedler2;

namespace weiler::datatool {

const std::vector<std::string>& inventoryArchives()
{
    static const std::vector<std::string> archives = [] {
        std::vector<std::string> a = {
          "GFX/PALETTE/PAL5.BBM",     "GFX/PALETTE/PAL6.BBM",     "GFX/PALETTE/PAL7.BBM",
          "GFX/PALETTE/PALETTI0.BBM", "GFX/PALETTE/PALETTI1.BBM", "GFX/PALETTE/PALETTI8.BBM",
          "GFX/TEXTURES/TEX5.LBM",    "GFX/TEXTURES/TEX6.LBM",    "GFX/TEXTURES/TEX7.LBM",
          "DATA/RESOURCE.DAT",        "DATA/IO/IO.DAT",           "DATA/SOUNDDAT/SOUND.LST",
          "DATA/MAP_0_Z.LST",         "DATA/MAP_1_Z.LST",         "DATA/MAP_2_Z.LST",
          "DATA/CBOB/ROM_BOBS.LST",   "DATA/BOBS/JOBS.BOB",       "DATA/BOBS/CARRIER.BOB",
          "DATA/BOBS/BOAT.LST",       "DATA/BOOT_Z.LST"};
        for(int i = 0; i < 6; ++i)
            a.push_back("DATA/MIS" + std::to_string(i) + "BOBS.LST");
        for(const char* nation : {"ROM", "VIK", "AFR", "JAP"})
        {
            a.push_back(std::string("DATA/MBOB/") + nation + "_Z.LST");
            a.push_back(std::string("DATA/MBOB/W") + nation + "_Z.LST");
            a.push_back(std::string("DATA/MBOB/") + nation + "_ICON.LST");
        }
        std::sort(a.begin(), a.end());
        return a;
    }();
    return archives;
}

bool ItemInfo::isBitmap() const
{
    return type == "rle" || type == "shadow" || type == "player" || type == "bitmap";
}

const ItemInfo* ArchiveInfo::find(unsigned index) const
{
    auto it = std::lower_bound(items.begin(), items.end(), index,
                               [](const ItemInfo& item, unsigned idx) { return item.index < idx; });
    return (it != items.end() && it->index == index) ? &*it : nullptr;
}

const ArchiveInfo* Inventory::find(const std::string& path) const
{
    for(const auto& a : archives)
    {
        if(a.path == path)
            return &a;
    }
    return nullptr;
}

namespace {
const char* typeName(BobType t)
{
    switch(t)
    {
        case BobType::None: return "none";
        case BobType::Sound: return "sound";
        case BobType::BitmapRLE: return "rle";
        case BobType::Font: return "font";
        case BobType::BitmapPlayer: return "player";
        case BobType::Palette: return "palette";
        case BobType::Bob: return "bob";
        case BobType::BitmapShadow: return "shadow";
        case BobType::Map: return "map";
        case BobType::Text: return "text";
        case BobType::Raw: return "raw";
        case BobType::MapHeader: return "mapheader";
        case BobType::Ini: return "ini";
        case BobType::Unset: return "unset";
        case BobType::Bitmap: return "bitmap";
        case BobType::PaletteAnim: return "palanim";
    }
    return "unknown";
}

const char* soundTypeName(SoundType t)
{
    switch(t)
    {
        case SoundType::None: return "none";
        case SoundType::Wave: return "wave";
        case SoundType::Midi: return "midi";
        case SoundType::XMidi: return "xmidi";
        case SoundType::MP3: return "mp3";
        case SoundType::OGG: return "ogg";
        case SoundType::Other: return "other";
    }
    return "unknown";
}

/// Visible area relative to the anchor
std::array<int, 4> visibleBox(const ArchivItem_BitmapBase& bmp)
{
    int vx = 0, vy = 0;
    unsigned vw = 0, vh = 0;
    bmp.getVisibleArea(vx, vy, vw, vh);
    if(vw == 0 || vh == 0)
        return {0, 0, 0, 0};
    return {vx - bmp.getNx(), vy - bmp.getNy(), static_cast<int>(vw), static_cast<int>(vh)};
}

bool hasPlayerPixels(const ArchivItem_Bitmap_Player& bmp)
{
    for(unsigned y = 0; y < bmp.getHeight(); ++y)
    {
        for(unsigned x = 0; x < bmp.getWidth(); ++x)
        {
            if(bmp.isPlayerColor(x, y))
                return true;
        }
    }
    return false;
}

BobImage bobImage(const ArchivItem* item)
{
    BobImage img;
    const auto* bmp = dynamic_cast<const ArchivItem_Bitmap_Player*>(item);
    if(!bmp)
        return img;
    img.present = true;
    img.h = bmp->getHeight();
    img.ny = bmp->getNy();
    img.box = visibleBox(*bmp);
    img.playerPixels = hasPlayerPixels(*bmp);
    return img;
}

ItemInfo itemInfo(unsigned index, const ArchivItem& item)
{
    ItemInfo info;
    info.index = index;
    info.type = typeName(item.getBobType());
    if(const auto* bmp = dynamic_cast<const ArchivItem_BitmapBase*>(&item))
    {
        info.w = bmp->getWidth();
        info.h = bmp->getHeight();
        info.nx = bmp->getNx();
        info.ny = bmp->getNy();
        info.box = visibleBox(*bmp);
        if(const auto* pl = dynamic_cast<const ArchivItem_Bitmap_Player*>(bmp))
            info.playerPixels = hasPlayerPixels(*pl);
    } else if(const auto* anim = dynamic_cast<const ArchivItem_PaletteAnimation*>(&item))
    {
        info.first = anim->firstClr;
        info.last = anim->lastClr;
        info.rate = anim->rate;
        info.active = anim->isActive;
        info.up = anim->moveUp;
    } else if(const auto* snd = dynamic_cast<const ArchivItem_Sound*>(&item))
    {
        info.soundType = soundTypeName(snd->getType());
        if(const auto* wave = dynamic_cast<const ArchivItem_Sound_Wave*>(snd))
        {
            const WAV_Header& hdr = wave->getHeader();
            info.channels = hdr.numChannels;
            info.bits = hdr.bitsPerSample;
            info.samples = hdr.frameSize ? static_cast<long>(wave->getData().size() / hdr.frameSize) : 0;
        }
    } else if(const auto* font = dynamic_cast<const ArchivItem_Font*>(&item))
    {
        info.dx = font->getDx();
        info.dy = font->getDy();
        for(const auto& glyph : *font)
            info.glyphs += glyph ? 1 : 0;
    } else if(const auto* raw = dynamic_cast<const ArchivItem_Raw*>(&item))
        info.bytes = static_cast<long>(raw->getData().size());
    return info;
}

void scanBob(ArchivItem_Bob& bob, ArchiveInfo& info)
{
    constexpr unsigned numBodies = 96, linksPerId = 96;
    for(unsigned i = 0; i < numBodies; ++i)
        info.bob.bodies.push_back(bobImage(bob.get(i)));
    for(unsigned i = 0; i < bob.getNumOverlayImgs(); ++i)
        info.bob.overlays.push_back(bobImage(bob.get(bob.getOverlayArchiveIndex({static_cast<uint16_t>(i)}))));
    info.bob.links = bob.getNumSprites();
    for(unsigned id = 0; id * linksPerId < info.bob.links; ++id)
    {
        BobIdInfo idInfo;
        idInfo.id = id;
        std::set<unsigned> overlays;
        for(unsigned s = id * linksPerId; s < std::min((id + 1) * linksPerId, info.bob.links); ++s)
        {
            const auto data = bob.getOverlayData(s);
            overlays.insert(data.idx.value);
            if(s == id * linksPerId)
                idInfo.nyMin = idInfo.nyMax = data.nyOffset;
            idInfo.nyMin = std::min<int>(idInfo.nyMin, data.nyOffset);
            idInfo.nyMax = std::max<int>(idInfo.nyMax, data.nyOffset);
        }
        idInfo.overlays = static_cast<unsigned>(overlays.size());
        info.bob.ids.push_back(idInfo);
    }
}

void writeBox(JsonWriter& w, const std::array<int, 4>& box)
{
    w.key("box");
    w.raw("[" + std::to_string(box[0]) + ", " + std::to_string(box[1]) + ", " + std::to_string(box[2]) + ", "
          + std::to_string(box[3]) + "]");
}

void writeItem(JsonWriter& w, const ItemInfo& it)
{
    w.beginObject();
    w.field("i", it.index);
    w.field("t", it.type);
    if(it.isBitmap())
    {
        w.field("w", it.w);
        w.field("h", it.h);
        w.field("nx", it.nx);
        w.field("ny", it.ny);
        writeBox(w, it.box);
        if(it.type == "player")
            w.field("pp", it.playerPixels ? 1 : 0);
    } else if(it.type == "palanim")
    {
        w.field("first", it.first);
        w.field("last", it.last);
        w.field("rate", it.rate);
        w.field("active", it.active ? 1 : 0);
        w.field("up", it.up ? 1 : 0);
    } else if(it.type == "sound")
    {
        w.field("st", it.soundType);
        if(it.soundType == "wave")
        {
            w.field("ch", it.channels);
            w.field("bits", it.bits);
            w.field("samples", it.samples);
        }
    } else if(it.type == "font")
    {
        w.field("dx", it.dx);
        w.field("dy", it.dy);
        w.field("glyphs", it.glyphs);
    } else if(it.type == "raw")
        w.field("bytes", it.bytes);
    w.endObject();
}

void writeBobImage(JsonWriter& w, unsigned index, const BobImage& img)
{
    if(!img.present)
    {
        w.raw("null");
        return;
    }
    w.beginObject();
    w.field("i", index);
    w.field("h", img.h);
    w.field("ny", img.ny);
    writeBox(w, img.box);
    w.field("pp", img.playerPixels ? 1 : 0);
    w.endObject();
}

std::array<int, 4> readBox(const JsonValue& v)
{
    std::array<int, 4> box{};
    const JsonValue* b = v.find("box");
    if(b && b->isArray() && b->array().size() == 4)
    {
        for(unsigned i = 0; i < 4; ++i)
            box[i] = static_cast<int>(b->array()[i].asNumber());
    }
    return box;
}

BobImage readBobImage(const JsonValue& v)
{
    BobImage img;
    if(v.isNull())
        return img;
    img.present = true;
    img.h = v.getInt("h");
    img.ny = v.getInt("ny");
    img.box = readBox(v);
    img.playerPixels = v.getInt("pp") != 0;
    return img;
}
} // namespace

ArchiveInfo scanArchive(const bfs::path& gameDir, const std::string& relPath, const ArchivItem_Palette* pal5)
{
    ArchiveInfo info;
    info.path = relPath;
    info.kind = bfs::path(relPath).extension() == ".BOB" ? "bob" : "archive";
    const bfs::path file = gameDir / relPath;
    boost::system::error_code ec;
    if(!bfs::is_regular_file(file, ec))
    {
        info.error = "missing";
        return info;
    }
    Archiv archive;
    if(int rc = libsiedler2::load(file, archive, pal5))
    {
        info.error = "load error: " + getErrorString(rc);
        return info;
    }
    if(info.kind == "bob")
    {
        auto* bob = dynamic_cast<ArchivItem_Bob*>(archive.get(0));
        if(!bob)
        {
            info.error = "no bob item";
            return info;
        }
        info.count = 1;
        scanBob(*bob, info);
        return info;
    }
    info.count = static_cast<unsigned>(archive.size());
    for(unsigned i = 0; i < archive.size(); ++i)
    {
        if(const ArchivItem* item = archive.get(i))
            info.items.push_back(itemInfo(i, *item));
    }
    return info;
}

Inventory scanGameData(const bfs::path& gameDir)
{
    Inventory inv;
    Archiv palArchive;
    const ArchivItem_Palette* pal5 = nullptr;
    boost::system::error_code ec;
    const bfs::path palFile = gameDir / "GFX/PALETTE/PAL5.BBM";
    if(bfs::is_regular_file(palFile, ec) && libsiedler2::load(palFile, palArchive) == 0)
        pal5 = dynamic_cast<const ArchivItem_Palette*>(palArchive.get(0));
    for(const std::string& path : inventoryArchives())
    {
        inv.archives.push_back(scanArchive(gameDir, path, pal5));
        if(!pal5 && inv.archives.back().error.empty() && inv.archives.back().kind == "bob")
            inv.archives.back().error = "PAL5 missing";
    }
    return inv;
}

void writeInventoryJson(const Inventory& inv, std::ostream& out)
{
    JsonWriter w(out);
    w.beginObject();
    w.field("format", 1);
    w.field("content", "Structure numbers only (index, type, size, anchor, visible box relative to the anchor, "
                       "player pixels yes/no, frame/overlay/link counts, sound channels/lengths). No pixels, "
                       "colors, samples or names.");
    w.key("archives");
    w.beginArray();
    for(const ArchiveInfo& a : inv.archives)
    {
        w.newline(1);
        w.beginObject();
        w.field("path", a.path);
        w.field("kind", a.kind);
        if(!a.error.empty())
            w.field("error", a.error);
        if(a.kind == "bob")
        {
            w.field("links", a.bob.links);
            w.key("bodies");
            w.beginArray();
            for(unsigned i = 0; i < a.bob.bodies.size(); ++i)
            {
                w.newline(2);
                writeBobImage(w, i, a.bob.bodies[i]);
            }
            w.endArray();
            w.key("overlays");
            w.beginArray();
            for(unsigned i = 0; i < a.bob.overlays.size(); ++i)
            {
                w.newline(2);
                writeBobImage(w, i, a.bob.overlays[i]);
            }
            w.endArray();
            w.key("ids");
            w.beginArray();
            for(const BobIdInfo& id : a.bob.ids)
            {
                w.newline(2);
                w.beginObject();
                w.field("id", id.id);
                w.field("overlays", id.overlays);
                w.field("nyMin", id.nyMin);
                w.field("nyMax", id.nyMax);
                w.endObject();
            }
            w.endArray();
        } else
        {
            w.field("count", a.count);
            w.key("items");
            w.beginArray();
            for(const ItemInfo& it : a.items)
            {
                w.newline(2);
                writeItem(w, it);
            }
            w.endArray();
        }
        w.endObject();
    }
    w.endArray();
    w.endObject();
    out << '\n';
}

Inventory readInventoryJson(const bfs::path& file)
{
    const JsonValue root = parseJsonFile(file);
    if(root.getInt("format") != 1)
        throw std::runtime_error(file.string() + ": unsupported inventory format");
    Inventory inv;
    for(const JsonValue& a : root.at("archives").array())
    {
        ArchiveInfo info;
        info.path = a.getString("path");
        info.kind = a.getString("kind");
        info.error = a.getString("error");
        if(info.kind == "bob")
        {
            info.count = 1;
            info.bob.links = a.getInt("links");
            for(const JsonValue& b : a.at("bodies").array())
                info.bob.bodies.push_back(readBobImage(b));
            for(const JsonValue& o : a.at("overlays").array())
                info.bob.overlays.push_back(readBobImage(o));
            for(const JsonValue& id : a.at("ids").array())
            {
                BobIdInfo idInfo;
                idInfo.id = id.getInt("id");
                idInfo.overlays = id.getInt("overlays");
                idInfo.nyMin = id.getInt("nyMin");
                idInfo.nyMax = id.getInt("nyMax");
                info.bob.ids.push_back(idInfo);
            }
        } else
        {
            info.count = a.getInt("count");
            for(const JsonValue& v : a.at("items").array())
            {
                ItemInfo it;
                it.index = v.getInt("i");
                it.type = v.getString("t");
                it.w = v.getInt("w");
                it.h = v.getInt("h");
                it.nx = v.getInt("nx");
                it.ny = v.getInt("ny");
                it.box = readBox(v);
                it.playerPixels = v.getInt("pp") != 0;
                it.first = v.getInt("first");
                it.last = v.getInt("last");
                it.rate = v.getInt("rate");
                it.active = v.getInt("active") != 0;
                it.up = v.getInt("up") != 0;
                it.soundType = v.getString("st");
                it.channels = v.getInt("ch");
                it.bits = v.getInt("bits");
                it.samples = v.getInt("samples");
                it.dx = v.getInt("dx");
                it.dy = v.getInt("dy");
                it.glyphs = v.getInt("glyphs");
                it.bytes = v.getInt("bytes");
                info.items.push_back(it);
            }
            std::sort(info.items.begin(), info.items.end(),
                      [](const ItemInfo& l, const ItemInfo& r) { return l.index < r.index; });
        }
        inv.archives.push_back(std::move(info));
    }
    return inv;
}

} // namespace weiler::datatool
