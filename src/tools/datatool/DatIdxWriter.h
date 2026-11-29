// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#pragma once

// Writers for the archive containers: single items (the entry format shared by LST and DAT), LST and DAT/IDX
// (libsiedler2 has no DAT/IDX writer).

#include <boost/filesystem/path.hpp>
#include <iosfwd>

namespace libsiedler2 {
class Archiv;
class ArchivItem;
class ArchivItem_Palette;
} // namespace libsiedler2

namespace weiler::datatool {

/// Write the data of one item as in an LST or DAT entry (after the type), with libsiedler2::loader::writeType.
/// Bitmaps are encoded with the given palette (transparent index). Uncompressed bitmaps (BobType::Bitmap) are written
/// with a palette without transparency so that every index (also the transparent one) is kept. Player and shadow
/// bitmaps that do not fit the format (16 bit offsets, 8 bit run lengths) are rejected. Throws std::runtime_error.
void writeArchiveItem(std::ostream& out, const libsiedler2::ArchivItem& item,
                      const libsiedler2::ArchivItem_Palette& palette);

/// Write an LST file: header 0x4E20, number of entries, per entry a used flag, the type and the item data.
/// Throws std::runtime_error (message contains the index).
void writeLst(const boost::filesystem::path& file, const libsiedler2::Archiv& items,
              const libsiedler2::ArchivItem_Palette& palette);

/// Write a DAT/IDX pair (datFile is the .DAT path, the .IDX gets the same name).
/// IDX: number of entries (u32), per entry the name (16 bytes, zero padded, at most 15 characters), the offset in the
/// DAT (u32), 6 zero bytes and the type (i16). DAT: per entry the type (i16) and the item data. Empty entries have
/// type 0 (BobType::None) and no data. Throws std::runtime_error.
void writeDatIdx(const boost::filesystem::path& datFile, const libsiedler2::Archiv& items,
                 const libsiedler2::ArchivItem_Palette& palette);

} // namespace weiler::datatool
