// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Writer for BOB files (libsiedler2 can only read them): 96 body images, overlay images and the links
// [bobId][step][fat][dir] -> (overlay, y offset). The exact inverse of ArchivItem_Bob::load.

#include <libsiedler2/ArchivItem_Bob.h>
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace libsiedler2 {
class ArchivItem_Bitmap_Player;
class ArchivItem_Palette;
} // namespace libsiedler2

namespace weiler::datatool {

/// Number of body images ([fat][dir][step] = 2 * 6 * 8) and of links per bob id ([step][fat][dir])
constexpr unsigned bobNumBodies = 96;
constexpr unsigned bobLinksPerId = 96;
/// Images of a BOB file are always this wide with this x anchor
constexpr unsigned bobImageWidth = 32;
constexpr int bobImageNx = 16;

/// Row y of a player bitmap in the run length coding of player images (LST and BOB): runs of transparent pixels
/// (< 0x40), player color pixels (0x80 + n, color 0-3) and one palette color (0xC0 + n, color), at most 63 each.
/// Transparent means the transparent index of palette.
std::vector<uint8_t> encodePlayerRow(const libsiedler2::ArchivItem_Bitmap_Player& bmp, uint16_t y,
                                     const libsiedler2::ArchivItem_Palette& palette);

/// Content of a BOB file. The pointers are not owned.
struct BobContent
{
    /// Body images [fat][dir][step], all required
    std::array<const libsiedler2::ArchivItem_Bitmap_Player*, bobNumBodies> bodies{};
    /// Overlay images; may be null if no link uses them
    std::vector<const libsiedler2::ArchivItem_Bitmap_Player*> overlays;
    /// Links [bobId][step][fat][dir], a multiple of bobLinksPerId
    std::vector<libsiedler2::ArchivItem_Bob::OverlayData> links;
};

/// Encode a BOB file. Every image must be 32 px wide with nx 16, height and ny 0-255; every color block (the bodies,
/// and the overlays per direction) must fit 65535 bytes (identical rows are stored once). The data of an overlay goes
/// into the color block of the direction of the first link that uses it, because ArchivItem_Bob::load reads it from
/// there. Throws std::runtime_error with a description on errors.
std::string encodeBob(const BobContent& bob, const libsiedler2::ArchivItem_Palette& palette);

} // namespace weiler::datatool
