// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "DatIdxWriter.h"
#include "BobWriter.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Bitmap_Raw.h>
#include <libsiedler2/ArchivItem_Bitmap_Shadow.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/prototypen.h>
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <limits>
#include <sstream>
#include <stdexcept>

namespace bfs = boost::filesystem;
using namespace libsiedler2;

namespace weiler::datatool {
namespace {
void putU16(std::ostream& out, uint16_t v)
{
    const char b[2] = {static_cast<char>(v & 0xFF), static_cast<char>(v >> 8)};
    out.write(b, 2);
}
void putU32(std::ostream& out, uint32_t v)
{
    const char b[4] = {static_cast<char>(v & 0xFF), static_cast<char>((v >> 8) & 0xFF),
                       static_cast<char>((v >> 16) & 0xFF), static_cast<char>(v >> 24)};
    out.write(b, 4);
}

/// Player images use 16 bit offsets for the rows (relative to the start of the offset table)
void checkPlayer(const ArchivItem_Bitmap_Player& bmp, const ArchivItem_Palette& palette)
{
    size_t size = 2u * bmp.getHeight();
    for(uint16_t y = 0; y < bmp.getHeight(); ++y)
        size += encodePlayerRow(bmp, y, palette).size();
    if(size > std::numeric_limits<uint16_t>::max())
        throw std::runtime_error("player bitmap " + std::to_string(bmp.getWidth()) + "x"
                                 + std::to_string(bmp.getHeight()) + " needs " + std::to_string(size)
                                 + " bytes, the format allows 65535");
}

/// Shadow images use 8 bit run lengths (the libsiedler2 writer does not split longer runs) and 16 bit offsets
void checkShadow(const baseArchivItem_Bitmap_Shadow& bmp, const ArchivItem_Palette& palette)
{
    size_t size = 2u * bmp.getHeight() + 1;
    for(uint16_t y = 0; y < bmp.getHeight(); ++y)
    {
        uint16_t x = 0;
        while(x < bmp.getWidth())
        {
            for(const bool shadow : {true, false})
            {
                unsigned run = 0;
                for(; x < bmp.getWidth() && palette.isTransparent(bmp.getPixelClrIdx(x, y, &palette)) != shadow; ++x)
                    ++run;
                if(run > 255)
                    throw std::runtime_error("shadow bitmap row " + std::to_string(y) + " has a run of "
                                             + std::to_string(run) + " pixels, the format allows 255");
                ++size;
            }
        }
        ++size;
    }
    if(size > std::numeric_limits<uint16_t>::max())
        throw std::runtime_error("shadow bitmap needs " + std::to_string(size) + " bytes, the format allows 65535");
}
} // namespace

void writeArchiveItem(std::ostream& out, const ArchivItem& item, const ArchivItem_Palette& palette)
{
    const BobType type = item.getBobType();
    const ArchivItem* toWrite = &item;
    const ArchivItem_Palette* pal = &palette;
    std::unique_ptr<ArchivItem> copy;
    ArchivItem_Palette opaque(palette);
    if(type == BobType::Bitmap)
    {
        // print() skips transparent pixels, which would turn the transparent index into 0
        opaque.removeTransparency();
        pal = &opaque;
        const auto* bmp = dynamic_cast<const ArchivItem_BitmapBase*>(&item);
        if(bmp && bmp->getPalette() && bmp->getPalette()->hasTransparency())
        {
            ArchivItem_Palette own(*bmp->getPalette());
            own.removeTransparency();
            copy = libsiedler2::clone(item);
            dynamic_cast<ArchivItem_BitmapBase&>(*copy).setPaletteCopy(own);
            toWrite = copy.get();
        }
    } else if(type == BobType::BitmapPlayer)
        checkPlayer(dynamic_cast<const ArchivItem_Bitmap_Player&>(item), palette);
    else if(type == BobType::BitmapShadow)
        checkShadow(dynamic_cast<const baseArchivItem_Bitmap_Shadow&>(item), palette);
    if(int ec = loader::writeType(type, out, *toWrite, pal))
        throw std::runtime_error("cannot write item: " + getErrorString(ec));
    if(!out)
        throw std::runtime_error("write error");
}

void writeLst(const bfs::path& file, const Archiv& items, const ArchivItem_Palette& palette)
{
    std::ostringstream out(std::ios::binary);
    putU16(out, 0x4E20);
    putU32(out, static_cast<uint32_t>(items.size()));
    for(unsigned i = 0; i < items.size(); ++i)
    {
        const ArchivItem* item = items[i];
        putU16(out, item ? 1 : 0);
        if(!item)
            continue;
        putU16(out, static_cast<uint16_t>(item->getBobType()));
        try
        {
            writeArchiveItem(out, *item, palette);
        } catch(const std::exception& e)
        {
            throw std::runtime_error("#" + std::to_string(i) + ": " + e.what());
        }
    }
    bfs::create_directories(file.parent_path());
    bfs::ofstream f(file, std::ios::binary);
    const std::string data = out.str();
    f.write(data.data(), static_cast<std::streamsize>(data.size()));
    if(!f)
        throw std::runtime_error("cannot write " + file.string());
}

void writeDatIdx(const bfs::path& datFile, const Archiv& items, const ArchivItem_Palette& palette)
{
    std::ostringstream dat(std::ios::binary), idx(std::ios::binary);
    putU32(idx, static_cast<uint32_t>(items.size()));
    for(unsigned i = 0; i < items.size(); ++i)
    {
        const ArchivItem* item = items[i];
        const BobType type = item ? item->getBobType() : BobType::None;
        std::array<char, 16> name{};
        if(item)
            item->getName().copy(name.data(), name.size() - 1);
        const auto offset = static_cast<uint64_t>(dat.tellp());
        if(offset > std::numeric_limits<uint32_t>::max())
            throw std::runtime_error("DAT file exceeds 4 GiB");
        idx.write(name.data(), name.size());
        putU32(idx, static_cast<uint32_t>(offset));
        idx.write("\0\0\0\0\0\0", 6);
        putU16(idx, static_cast<uint16_t>(type));
        putU16(dat, static_cast<uint16_t>(type));
        if(!item)
            continue;
        try
        {
            writeArchiveItem(dat, *item, palette);
        } catch(const std::exception& e)
        {
            throw std::runtime_error("#" + std::to_string(i) + ": " + e.what());
        }
    }
    bfs::create_directories(datFile.parent_path());
    // libsiedler2 looks for the upper case extensions
    const bfs::path idxFile = bfs::path(datFile).replace_extension("IDX");
    for(const auto& [path, stream] : {std::make_pair(datFile, &dat), std::make_pair(idxFile, &idx)})
    {
        bfs::ofstream f(path, std::ios::binary);
        const std::string data = stream->str();
        f.write(data.data(), static_cast<std::streamsize>(data.size()));
        if(!f)
            throw std::runtime_error("cannot write " + path.string());
    }
}

} // namespace weiler::datatool
