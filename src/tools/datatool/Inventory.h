// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Structure inventory of a game data folder: index, type, size, anchor, visible box, frame, overlay and link counts,
// sound channels and lengths. Never pixels, colors, samples or names.

#include <boost/filesystem/path.hpp>
#include <array>
#include <cstdint>
#include <iosfwd>
#include <string>
#include <vector>

namespace libsiedler2 {
class ArchivItem_Palette;
}

namespace weiler::datatool {

/// Archives (relative to the game folder) that the loader and Weiler use, see tools/freedata/PLAN.md 1.1
const std::vector<std::string>& inventoryArchives();

/// Structure of one archive item
struct ItemInfo
{
    unsigned index = 0;
    /// rle, shadow, player, bitmap, palette, palanim, sound, font, text, raw, map, mapheader, ini, bob, none
    std::string type;
    // Bitmaps
    int w = 0, h = 0, nx = 0, ny = 0;
    /// Visible area relative to the anchor: x, y, w, h (all 0 if fully transparent)
    std::array<int, 4> box{};
    /// Player bitmap with at least one player color pixel
    bool playerPixels = false;
    // Palette animation (CRNG)
    int first = 0, last = 0, rate = 0;
    bool active = false, up = false;
    // Sound: wave, midi, xmidi, other
    std::string soundType;
    int channels = 0, bits = 0;
    long samples = 0;
    // Font
    int dx = 0, dy = 0, glyphs = 0;
    // Raw, text: size in bytes
    long bytes = 0;

    bool isBitmap() const;
};

/// One image of a BOB file (always 32 px wide with nx 16)
struct BobImage
{
    bool present = false;
    int h = 0, ny = 0;
    std::array<int, 4> box{};
    bool playerPixels = false;
};

/// Links of one bob id ([step][fat][dir] = 96 sprites)
struct BobIdInfo
{
    unsigned id = 0;
    /// Number of distinct overlays used by the id
    unsigned overlays = 0;
    int nyMin = 0, nyMax = 0;
};

struct BobInfo
{
    std::vector<BobImage> bodies;   // [fat][dir][step] = 96
    std::vector<BobImage> overlays; // numOverlayImgs, entries without a link are not present
    unsigned links = 0;
    std::vector<BobIdInfo> ids;
};

struct ArchiveInfo
{
    /// Relative path in upper case, e.g. DATA/MAP_0_Z.LST
    std::string path;
    /// "archive" (LST, DAT/IDX, BBM, LBM) or "bob"
    std::string kind;
    /// Number of entries including empty ones
    unsigned count = 0;
    /// Occupied entries, sorted by index
    std::vector<ItemInfo> items;
    BobInfo bob;
    /// Load error (empty if loaded); not part of the JSON
    std::string error;

    const ItemInfo* find(unsigned index) const;
};

struct Inventory
{
    std::vector<ArchiveInfo> archives;
    const ArchiveInfo* find(const std::string& path) const;
};

/// Load all archives of inventoryArchives() from gameDir (PAL5 first, passed to every load).
/// Missing or broken archives get an error text.
Inventory scanGameData(const boost::filesystem::path& gameDir);
/// Load one archive (relative path) from gameDir with the given palette (may be null)
ArchiveInfo scanArchive(const boost::filesystem::path& gameDir, const std::string& relPath,
                        const libsiedler2::ArchivItem_Palette* pal5);

/// Write the inventory as JSON (sorted, deterministic, one item per line)
void writeInventoryJson(const Inventory& inv, std::ostream& out);
/// Read an inventory written by writeInventoryJson. Throws std::runtime_error on errors.
Inventory readInventoryJson(const boost::filesystem::path& file);

} // namespace weiler::datatool
