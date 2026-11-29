// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "BobWriter.h"
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <map>
#include <stdexcept>

using namespace libsiedler2;

namespace weiler::datatool {
namespace {
constexpr uint16_t bobHeader = 0x01F6;
constexpr uint16_t colorBlockHeader = 0x01F5;
constexpr uint16_t imageDataHeader = 0x01F4;
constexpr unsigned numDirections = 6;

void putU8(std::string& out, uint8_t v)
{
    out.push_back(static_cast<char>(v));
}
void putU16(std::string& out, uint16_t v)
{
    out.push_back(static_cast<char>(v & 0xFF));
    out.push_back(static_cast<char>(v >> 8));
}

/// Color data shared by several images; identical rows are stored once
class ColorBlock
{
public:
    explicit ColorBlock(std::string name) noexcept : name_(std::move(name)) {}

    uint16_t addRow(const std::vector<uint8_t>& row)
    {
        const auto it = rows_.find(row);
        if(it != rows_.end())
            return it->second;
        if(data_.size() + row.size() > 0xFFFF)
            throw std::runtime_error("color block of " + name_ + " exceeds 65535 bytes");
        const auto start = static_cast<uint16_t>(data_.size());
        data_.insert(data_.end(), row.begin(), row.end());
        rows_.emplace(row, start);
        return start;
    }

    void write(std::string& out) const
    {
        putU16(out, colorBlockHeader);
        putU16(out, static_cast<uint16_t>(data_.size()));
        out.append(data_.begin(), data_.end());
    }

private:
    std::string name_;
    std::vector<uint8_t> data_;
    std::map<std::vector<uint8_t>, uint16_t> rows_;
};

struct ImageData
{
    uint8_t ny = 0;
    std::vector<uint16_t> starts;

    void write(std::string& out) const
    {
        putU16(out, imageDataHeader);
        putU8(out, static_cast<uint8_t>(starts.size()));
        for(uint16_t s : starts)
            putU16(out, s);
        putU8(out, ny);
    }
};

ImageData addImage(ColorBlock& block, const ArchivItem_Bitmap_Player* img, const ArchivItem_Palette& palette,
                   const std::string& what)
{
    ImageData data;
    if(!img)
        return data; // empty image (height 0)
    if(img->getWidth() != bobImageWidth)
        throw std::runtime_error(what + ": width " + std::to_string(img->getWidth()) + ", must be "
                                 + std::to_string(bobImageWidth));
    if(img->getNx() != bobImageNx)
        throw std::runtime_error(what + ": nx " + std::to_string(img->getNx()) + ", must be "
                                 + std::to_string(bobImageNx));
    if(img->getHeight() > 255)
        throw std::runtime_error(what + ": height " + std::to_string(img->getHeight()) + " exceeds 255");
    if(img->getNy() < 0 || img->getNy() > 255)
        throw std::runtime_error(what + ": ny " + std::to_string(img->getNy()) + " outside 0-255");
    data.ny = static_cast<uint8_t>(img->getNy());
    for(uint16_t y = 0; y < img->getHeight(); ++y)
        data.starts.push_back(block.addRow(encodePlayerRow(*img, y, palette)));
    return data;
}
} // namespace

std::vector<uint8_t> encodePlayerRow(const ArchivItem_Bitmap_Player& bmp, uint16_t y, const ArchivItem_Palette& palette)
{
    constexpr uint8_t maxRun = 63;
    std::vector<uint8_t> out;
    const uint16_t width = bmp.getWidth();
    uint16_t x = 0;
    while(x < width)
    {
        uint8_t count = 1;
        if(bmp.isPlayerColor(x, y))
        {
            const uint8_t color = bmp.getPlayerColorIdx(x, y);
            for(++x; x < width && count < maxRun && bmp.getPlayerColorIdx(x, y) == color; ++x)
                ++count;
            out.push_back(0x80 + count);
            out.push_back(color);
        } else
        {
            const uint8_t color = bmp.getPixelClrIdx(x, y, &palette);
            if(palette.isTransparent(color))
            {
                for(++x; x < width && count < maxRun && !bmp.isPlayerColor(x, y)
                         && palette.isTransparent(bmp.getPixelClrIdx(x, y, &palette));
                    ++x)
                    ++count;
                out.push_back(count);
            } else
            {
                for(++x; x < width && count < maxRun && !bmp.isPlayerColor(x, y)
                         && bmp.getPixelClrIdx(x, y, &palette) == color;
                    ++x)
                    ++count;
                out.push_back(0xC0 + count);
                out.push_back(color);
            }
        }
    }
    return out;
}

std::string encodeBob(const BobContent& bob, const ArchivItem_Palette& palette)
{
    if(bob.links.empty() || bob.links.size() % bobLinksPerId != 0)
        throw std::runtime_error("number of links (" + std::to_string(bob.links.size())
                                 + ") must be a positive multiple of " + std::to_string(bobLinksPerId));
    if(bob.links.size() > 0xFFFF)
        throw std::runtime_error("more than 65535 links");
    if(bob.overlays.empty() || bob.overlays.size() > 0xFFFF)
        throw std::runtime_error("number of overlays (" + std::to_string(bob.overlays.size())
                                 + ") must be 1-65535");

    ColorBlock bodyBlock("the bodies");
    std::vector<ImageData> bodies;
    for(unsigned i = 0; i < bobNumBodies; ++i)
    {
        if(!bob.bodies[i])
            throw std::runtime_error("body " + std::to_string(i) + " missing");
        bodies.push_back(addImage(bodyBlock, bob.bodies[i], palette, "body " + std::to_string(i)));
    }

    // The loader reads an overlay from the color block of the direction (link index % 6) of the first link using it
    std::vector<int> overlayDir(bob.overlays.size(), -1);
    for(unsigned i = 0; i < bob.links.size(); ++i)
    {
        const unsigned idx = bob.links[i].idx.value;
        if(idx >= bob.overlays.size() || !bob.overlays[idx])
            throw std::runtime_error("link " + std::to_string(i) + " uses missing overlay " + std::to_string(idx));
        if(overlayDir[idx] < 0)
            overlayDir[idx] = static_cast<int>(i % numDirections);
    }
    std::vector<ColorBlock> dirBlocks;
    for(unsigned d = 0; d < numDirections; ++d)
        dirBlocks.emplace_back("the overlays of direction " + std::to_string(d));
    std::vector<ImageData> overlays;
    for(unsigned i = 0; i < bob.overlays.size(); ++i)
    {
        // Overlays without a link are never loaded; they are stored in the first block
        const unsigned dir = overlayDir[i] < 0 ? 0 : static_cast<unsigned>(overlayDir[i]);
        overlays.push_back(addImage(dirBlocks[dir], bob.overlays[i], palette, "overlay " + std::to_string(i)));
    }

    std::string out;
    putU16(out, bobHeader);
    bodyBlock.write(out);
    for(const ImageData& img : bodies)
        img.write(out);
    for(const ColorBlock& block : dirBlocks)
        block.write(out);
    putU16(out, static_cast<uint16_t>(overlays.size()));
    for(const ImageData& img : overlays)
        img.write(out);
    putU16(out, static_cast<uint16_t>(bob.links.size()));
    for(const auto& link : bob.links)
    {
        putU16(out, link.idx.value);
        putU16(out, static_cast<uint16_t>(link.nyOffset));
    }
    return out;
}

} // namespace weiler::datatool
