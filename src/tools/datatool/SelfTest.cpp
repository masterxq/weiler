// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "SelfTest.h"
#include "BobWriter.h"
#include "DatIdxWriter.h"
#include "Inventory.h"
#include "Pack.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_BitmapBase.h>
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Bob.h>
#include <libsiedler2/ArchivItem_Font.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/ArchivItem_PaletteAnimation.h>
#include <libsiedler2/ArchivItem_Sound.h>
#include <libsiedler2/ArchivItem_Sound_Wave.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/ImgDir.h>
#include <libsiedler2/libsiedler2.h>
#include <libsiedler2/prototypen.h>
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <algorithm>
#include <array>
#include <deque>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <ostream>
#include <sstream>

namespace bfs = boost::filesystem;
using namespace libsiedler2;

namespace weiler::datatool {
namespace {

constexpr uint8_t transparentIdx = 254;

// ---------------------------------------------------------------------------------------------------------------
// Comparable images: value per pixel relative to the anchor (-1 transparent, palette index, 1000 + player color,
// 1 for shadow pixels)

struct Img
{
    int w = 0, h = 0, nx = 0, ny = 0;
    std::vector<int> v;
    int at(int ax, int ay) const
    {
        const int x = ax + nx, y = ay + ny;
        return (x < 0 || y < 0 || x >= w || y >= h) ? -1 : v[y * w + x];
    }
};

int classify(BobType type, uint8_t idx, int player, const ArchivItem_Palette& pal)
{
    if(player >= 0)
        return 1000 + player;
    if(type == BobType::Bitmap)
        return idx;
    if(pal.isTransparent(idx))
        return -1;
    return type == BobType::BitmapShadow ? 1 : idx;
}

/// Image as the source tree describes it (player colors are the indices 128-131 for player bitmaps)
Img imgFromIndices(BobType type, int w, int h, int nx, int ny, const std::vector<uint8_t>& px,
                   const ArchivItem_Palette& pal)
{
    Img img{w, h, nx, ny, {}};
    for(uint8_t c : px)
    {
        const int player = (type == BobType::BitmapPlayer && c >= 128 && c < 132) ? c - 128 : -1;
        img.v.push_back(classify(type, c, player, pal));
    }
    return img;
}

/// Image of a loaded item
Img imgFromItem(const ArchivItem_BitmapBase& bmp, const ArchivItem_Palette& pal)
{
    Img img{bmp.getWidth(), bmp.getHeight(), bmp.getNx(), bmp.getNy(), {}};
    const auto* player = dynamic_cast<const ArchivItem_Bitmap_Player*>(&bmp);
    for(uint16_t y = 0; y < bmp.getHeight(); ++y)
    {
        for(uint16_t x = 0; x < bmp.getWidth(); ++x)
        {
            const int pl = (player && player->isPlayerColor(x, y)) ? player->getPlayerColorIdx(x, y) : -1;
            img.v.push_back(classify(bmp.getBobType(), bmp.getPixelClrIdx(x, y), pl, pal));
        }
    }
    return img;
}

/// Compare two images relative to their anchors; exact geometry for uncompressed bitmaps
bool sameImg(const Img& a, const Img& b, bool exactGeometry, std::string& diff)
{
    if(exactGeometry && (a.w != b.w || a.h != b.h || a.nx != b.nx || a.ny != b.ny))
    {
        diff = "geometry " + std::to_string(a.w) + "x" + std::to_string(a.h) + " anchor " + std::to_string(a.nx) + ","
               + std::to_string(a.ny) + " vs " + std::to_string(b.w) + "x" + std::to_string(b.h) + " anchor "
               + std::to_string(b.nx) + "," + std::to_string(b.ny);
        return false;
    }
    const int x0 = std::min(-a.nx, -b.nx), y0 = std::min(-a.ny, -b.ny);
    const int x1 = std::max(a.w - a.nx, b.w - b.nx), y1 = std::max(a.h - a.ny, b.h - b.ny);
    for(int y = y0; y < y1; ++y)
    {
        for(int x = x0; x < x1; ++x)
        {
            if(a.at(x, y) != b.at(x, y))
            {
                diff = "pixel (" + std::to_string(x) + ", " + std::to_string(y) + ") relative to the anchor: "
                       + std::to_string(a.at(x, y)) + " vs " + std::to_string(b.at(x, y));
                return false;
            }
        }
    }
    return true;
}

std::string serialize(const ArchivItem& item, const ArchivItem_Palette& pal)
{
    std::ostringstream s(std::ios::binary);
    writeArchiveItem(s, item, pal);
    return s.str();
}

std::string readFile(const bfs::path& file)
{
    bfs::ifstream in(file, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), {});
}

// ---------------------------------------------------------------------------------------------------------------
// Writers for the synthetic source tree

void writeFile(const bfs::path& file, const std::string& data)
{
    bfs::create_directories(file.parent_path());
    bfs::ofstream out(file, std::ios::binary);
    out.write(data.data(), static_cast<std::streamsize>(data.size()));
}

void le16(std::string& s, uint16_t v)
{
    s.push_back(static_cast<char>(v & 0xFF));
    s.push_back(static_cast<char>(v >> 8));
}
void le32(std::string& s, uint32_t v)
{
    le16(s, static_cast<uint16_t>(v & 0xFFFF));
    le16(s, static_cast<uint16_t>(v >> 16));
}
void be32(std::string& s, uint32_t v)
{
    for(int shift = 24; shift >= 0; shift -= 8)
        s.push_back(static_cast<char>((v >> shift) & 0xFF));
}

using Colors = std::array<ColorRGB, 256>;

/// 8 bit BMP with a 256 color palette (bottom-up rows unless topDown)
void writeBmp8(const bfs::path& file, unsigned w, unsigned h, const std::vector<uint8_t>& px, const Colors& colors,
               bool topDown = false)
{
    const unsigned rowSize = (w + 3) & ~3u;
    std::string s = "BM";
    le32(s, 14 + 40 + 1024 + rowSize * h);
    le32(s, 0);
    le32(s, 14 + 40 + 1024);
    le32(s, 40);
    le32(s, w);
    le32(s, topDown ? static_cast<uint32_t>(-static_cast<int32_t>(h)) : h);
    le16(s, 1);
    le16(s, 8);
    le32(s, 0);
    le32(s, rowSize * h);
    le32(s, 2835);
    le32(s, 2835);
    le32(s, 256);
    le32(s, 0);
    for(const ColorRGB& c : colors)
    {
        s.push_back(static_cast<char>(c.b));
        s.push_back(static_cast<char>(c.g));
        s.push_back(static_cast<char>(c.r));
        s.push_back(0);
    }
    for(unsigned i = 0; i < h; ++i)
    {
        const unsigned y = topDown ? i : h - 1 - i;
        s.append(reinterpret_cast<const char*>(px.data() + y * w), w);
        s.append(rowSize - w, '\0');
    }
    writeFile(file, s);
}

/// 24 bit BMP (rejected by the packer)
void writeBmp24(const bfs::path& file, unsigned w, unsigned h)
{
    const unsigned rowSize = (3 * w + 3) & ~3u;
    std::string s = "BM";
    le32(s, 14 + 40 + rowSize * h);
    le32(s, 0);
    le32(s, 14 + 40);
    le32(s, 40);
    le32(s, w);
    le32(s, h);
    le16(s, 1);
    le16(s, 24);
    for(int i = 0; i < 6; ++i)
        le32(s, 0);
    s.append(rowSize * h, '\x40');
    writeFile(file, s);
}

void writeAct(const bfs::path& file, const Colors& colors)
{
    std::string s;
    for(const ColorRGB& c : colors)
    {
        s.push_back(static_cast<char>(c.r));
        s.push_back(static_cast<char>(c.g));
        s.push_back(static_cast<char>(c.b));
    }
    writeFile(file, s);
}

/// PCM wave with an extra chunk before the format chunk
std::string makeWave(uint16_t bits, uint32_t rate, const std::vector<uint8_t>& data)
{
    std::string body = "WAVE";
    body += "LIST";
    le32(body, 5);
    body += "abcde";
    body.push_back('\0'); // pad byte of the odd chunk
    body += "fmt ";
    le32(body, 16);
    le16(body, 1);
    le16(body, 1);
    le32(body, rate);
    le32(body, rate * bits / 8);
    le16(body, bits / 8);
    le16(body, bits);
    body += "data";
    le32(body, static_cast<uint32_t>(data.size()));
    body.append(data.begin(), data.end());
    if(data.size() & 1)
        body.push_back('\0');
    std::string s = "RIFF";
    le32(s, static_cast<uint32_t>(body.size()));
    return s + body;
}

/// Minimal XMIDI (one track with an end of track event)
std::string makeXMidi()
{
    const std::string track("\xFF\x2F\x00\x00", 4);
    std::string evnt = "EVNT";
    be32(evnt, static_cast<uint32_t>(track.size()));
    evnt += track;
    std::string form = "FORM";
    be32(form, static_cast<uint32_t>(4 + evnt.size()));
    form += "XMID" + evnt;
    std::string s = "FORM";
    be32(s, 14);
    s += "XDIR";
    s += "INFO";
    be32(s, 2);
    le16(s, 1);
    s += "CAT ";
    be32(s, static_cast<uint32_t>(4 + form.size()));
    s += "XMID" + form;
    return s;
}

struct Rng
{
    uint32_t s;
    unsigned below(unsigned n)
    {
        s = s * 1664525u + 1013904223u;
        return (s >> 8) % n;
    }
    /// A palette index that is neither a player color nor transparent
    uint8_t color()
    {
        const unsigned c = below(250);
        return static_cast<uint8_t>(c < 128 ? c : c + 4);
    }
};

// ---------------------------------------------------------------------------------------------------------------
// Expected entries

struct Src
{
    enum class What
    {
        Bitmap,
        Palette,
        Wave,
        XMidi,
        Font
    };
    What what = What::Bitmap;
    BobType type = BobType::Bitmap;
    unsigned w = 0, h = 0;
    int nx = 0, ny = 0;
    std::vector<uint8_t> px;
    std::string name;
    // Wave
    uint16_t bits = 0;
    uint32_t rate = 0;
    std::vector<uint8_t> samples;
    // Font
    uint8_t dx = 0, dy = 0;
    std::map<unsigned, const Src*> glyphs;
};

class Checker
{
public:
    Checker(std::ostream& out, bool verbose) : out_(out), verbose_(verbose) {}
    bool operator()(bool ok, const std::string& what)
    {
        ++checks_;
        if(!ok)
        {
            ++failed_;
            out_ << "FAIL " << what << '\n';
        } else if(verbose_)
            out_ << "ok   " << what << '\n';
        return ok;
    }
    unsigned checks() const { return checks_; }
    unsigned failed() const { return failed_; }

private:
    std::ostream& out_;
    bool verbose_;
    unsigned checks_ = 0, failed_ = 0;
};

class SyntheticTest
{
public:
    SyntheticTest(const bfs::path& work, std::ostream& out, Checker& check, bool verbose)
        : work_(work), src_(work / "src"), out_(out), check_(check), verbose_(verbose)
    {
        for(unsigned i = 0; i < 256; ++i)
            colors_[i] = ColorRGB(static_cast<uint8_t>(i), static_cast<uint8_t>((i * 37 + 11) & 0xFF),
                                  static_cast<uint8_t>((i * 101 + 7) & 0xFF));
        colors_[transparentIdx] = ColorRGB(255, 0, 143);
        colors_[255] = ColorRGB(255, 255, 255); // shadows are decoded with white
        for(unsigned i = 0; i < 256; ++i)
            pal_.set(static_cast<uint8_t>(i), colors_[i]);
        pal_.setDefaultTransparentIdx();
    }

    void run();

private:
    bfs::path work_, src_;
    std::ostream& out_;
    Checker& check_;
    bool verbose_;
    Colors colors_;
    ArchivItem_Palette pal_;
    Rng rng_{4711};
    std::deque<Src> srcs_;
    /// Expected entries per output archive
    std::map<std::string, std::map<unsigned, const Src*>> expected_;
    std::map<std::string, unsigned> expectedSize_;
    // BOB
    std::array<const Src*, bobNumBodies> bodies_{};
    std::vector<const Src*> overlays_;
    std::vector<ArchivItem_Bob::OverlayData> links_;

    const Src& bitmap(const bfs::path& folder, const std::string& file, BobType type, unsigned w, unsigned h, int nx,
                      int ny, std::vector<uint8_t> px, bool topDown = false)
    {
        Src& s = srcs_.emplace_back();
        s.type = type;
        s.w = w;
        s.h = h;
        s.nx = nx;
        s.ny = ny;
        s.px = std::move(px);
        writeBmp8(folder / file, w, h, s.px, colors_, topDown);
        return s;
    }
    std::vector<uint8_t> noise(unsigned w, unsigned h, unsigned transparentPercent, bool player = false)
    {
        std::vector<uint8_t> px(w * h);
        for(uint8_t& c : px)
        {
            const unsigned r = rng_.below(100);
            if(r < transparentPercent)
                c = transparentIdx;
            else if(player && r < transparentPercent + 20)
                c = static_cast<uint8_t>(128 + rng_.below(4));
            else
                c = rng_.color();
        }
        return px;
    }
    void build();
    void buildBob(const bfs::path& dir);
    void verify(const bfs::path& out);
    void verifyBob(const bfs::path& out);
    void negativeTests();
    bool sameEntry(const ArchivItem* item, const Src& s, const std::string& what);
};

void SyntheticTest::build()
{
    bfs::remove_all(src_);
    writeAct(src_ / "GFX/PALETTE/PAL5.BBM/0000.palette.act", colors_);

    // LST with all entry types
    const bfs::path lst = src_ / "DATA/TEST.LST";
    auto& exp = expected_["DATA/TEST.LST"];
    {
        Src& p = srcs_.emplace_back();
        p.what = Src::What::Palette;
        writeAct(lst / "0000.palette.act", colors_);
        exp[0] = &p;
    }
    {
        // Transparent borders (left 3, top 2, right 4, bottom 5) are cut
        std::vector<uint8_t> px = noise(40, 30, 10);
        for(unsigned y = 0; y < 30; ++y)
            for(unsigned x = 0; x < 40; ++x)
                if(x < 3 || y < 2 || x >= 36 || y >= 25)
                    px[y * 40 + x] = transparentIdx;
        px[2 * 40 + 3] = px[24 * 40 + 35] = 77; // corners of the visible area
        exp[1] = &bitmap(lst, "0001.rle.nx10.ny20.bmp", BobType::BitmapRLE, 40, 30, 10, 20, px);
    }
    {
        // Long runs: 200 equal colors, 260 transparent pixels
        std::vector<uint8_t> px = noise(300, 3, 5);
        for(unsigned x = 0; x < 300; ++x)
        {
            px[x] = x < 200 ? 17 : transparentIdx;
            if(x < 260)
                px[300 + x] = transparentIdx;
        }
        exp[2] = &bitmap(lst, "0002.rle.nx5.ny1.bmp", BobType::BitmapRLE, 300, 3, 5, 1, px);
    }
    {
        std::vector<uint8_t> px = noise(50, 20, 30, true);
        for(unsigned y = 0; y < 20; ++y)
            for(unsigned x = 0; x < 50; ++x)
                if(x < 2 || y < 1 || x >= 47)
                    px[y * 50 + x] = transparentIdx;
        exp[3] = &bitmap(lst, "0003.shadow.nx7.ny8.bmp", BobType::BitmapShadow, 50, 20, 7, 8, px);
    }
    {
        // Runs longer than 63 of player colors, one color and transparency
        std::vector<uint8_t> px = noise(70, 12, 20, true);
        for(unsigned x = 0; x < 70; ++x)
        {
            px[x] = 129;
            px[70 + x] = 40;
            px[5 * 70 + x] = transparentIdx;
            px[6 * 70 + x] = static_cast<uint8_t>(x < 66 ? 131 : 130);
        }
        exp[4] = &bitmap(lst, "0004.player.nx-3.ny12.bmp", BobType::BitmapPlayer, 70, 12, -3, 12, px);
    }
    {
        // Uncompressed: every index kept, also 0 and the transparent one
        std::vector<uint8_t> px(16 * 8);
        for(uint8_t& c : px)
            c = static_cast<uint8_t>(rng_.below(256));
        px[0] = transparentIdx;
        px[1] = 0;
        px[17] = 130;
        exp[5] = &bitmap(lst, "0005.nx2.ny3.bmp", BobType::Bitmap, 16, 8, 2, 3, px);
    }
    {
        Src& s = srcs_.emplace_back();
        s.what = Src::What::Wave;
        s.bits = 16;
        s.rate = 22050;
        for(unsigned i = 0; i < 202; ++i)
            s.samples.push_back(static_cast<uint8_t>(rng_.below(256)));
        writeFile(lst / "0006.wav", makeWave(16, 22050, s.samples));
        exp[6] = &s;
    }
    {
        Src& s = srcs_.emplace_back();
        s.what = Src::What::Wave;
        s.bits = 8;
        s.rate = 11025;
        for(unsigned i = 0; i < 33; ++i)
            s.samples.push_back(static_cast<uint8_t>(rng_.below(256)));
        writeFile(lst / "0007.wav", makeWave(8, 11025, s.samples));
        exp[7] = &s;
    }
    {
        Src& s = srcs_.emplace_back();
        s.what = Src::What::XMidi;
        writeFile(lst / "0008.xmi", makeXMidi());
        exp[8] = &s;
    }
    exp[9] = &bitmap(lst, "0009.rle.nx3.ny4.bmp", BobType::BitmapRLE, 5, 5, 3, 4,
                     std::vector<uint8_t>(25, transparentIdx));
    exp[10] = &bitmap(lst, "0010.player.nx5.ny6.bmp", BobType::BitmapPlayer, 20, 10, 5, 6, noise(20, 10, 0, true),
                      true);
    bitmap(lst, "0013.rle.bmp", BobType::BitmapRLE, 8, 8, 0, 0, noise(8, 8, 0)); // replaced by an index copy
    writeFile(lst / "0015.empty", "");
    writeFile(lst / "README.txt", "ignored\n"); // a text file without index: warning
    exp[11] = exp[1];
    exp[12] = exp[2];
    exp[13] = exp[4];
    expectedSize_["DATA/TEST.LST"] = 20; // from the inventory

    // DAT/IDX with a palette, an uncompressed bitmap with a name, a font and an empty entry
    const bfs::path dat = src_ / "DATA/TEST.DAT";
    auto& expDat = expected_["DATA/TEST.DAT"];
    expDat[0] = exp[0];
    writeAct(dat / "0000.palette.act", colors_);
    {
        const Src& s = bitmap(dat, "0001.title.bmp", BobType::Bitmap, 12, 7, 0, 0, noise(12, 7, 10));
        const_cast<Src&>(s).name = "title";
        expDat[1] = &s;
    }
    expDat[2] = &bitmap(dat, "0002.rle.nx1.ny1.bmp", BobType::BitmapRLE, 20, 10, 1, 1, noise(20, 10, 15));
    {
        Src& f = srcs_.emplace_back();
        f.what = Src::What::Font;
        f.dx = 2;
        f.dy = 9;
        const bfs::path fon = dat / "0003.dx2.dy9.fon";
        f.glyphs[65] = &bitmap(fon, "65.player.nx1.ny7.bmp", BobType::BitmapPlayer, 8, 9, 1, 7, noise(8, 9, 40, true));
        f.glyphs[66] = &bitmap(fon, "66.rle.bmp", BobType::BitmapRLE, 6, 9, 0, 0, noise(6, 9, 40));
        f.glyphs[67] = &bitmap(fon, "0x43.player.bmp", BobType::BitmapPlayer, 7, 9, 0, 0, noise(7, 9, 40, true));
        expDat[3] = &f;
    }
    expDat[5] = &bitmap(dat, "0005.shadow.nx2.ny2.bmp", BobType::BitmapShadow, 10, 6, 2, 2, noise(10, 6, 40));
    expectedSize_["DATA/TEST.DAT"] = 6;

    // LBM: image (every index kept) and color cycles at 1 and 3, the gaps are filled
    {
        std::vector<uint8_t> px(64 * 32);
        for(uint8_t& c : px)
            c = static_cast<uint8_t>(rng_.below(256));
        px[0] = 0;
        px[1] = transparentIdx;
        expected_["GFX/TEXTURES/TEST.LBM"][0] =
          &bitmap(src_ / "GFX/TEXTURES/TEST.LBM", "0000.bmp", BobType::Bitmap, 64, 32, 0, 0, px);
        writeFile(src_ / "GFX/TEXTURES/TEST.LBM/paletteanims.txt",
                  "Palette animations V1\n1\t16384\tactive\tforwards\t240\t247\n"
                  "3\t8192\tinactive\tbackwards\t248\t251\n");
        expectedSize_["GFX/TEXTURES/TEST.LBM"] = 6;
    }

    buildBob(src_ / "DATA/BOBS/TEST.BOB");

    // Copy rules: whole archive (own entries take precedence), chain, index copies inside one archive and across
    // archives, BOB and palette copies
    const bfs::path copy = src_ / "DATA/COPY.LST";
    auto& expCopy = expected_["DATA/COPY.LST"];
    expCopy = exp;
    expCopy[1] = &bitmap(copy, "0001.rle.nx4.ny4.bmp", BobType::BitmapRLE, 9, 9, 4, 4, noise(9, 9, 20));
    expCopy[20] = &bitmap(copy, "0020.player.bmp", BobType::BitmapPlayer, 6, 6, 0, 0, noise(6, 6, 20, true));
    expectedSize_["DATA/COPY.LST"] = 21;
    expected_["DATA/COPY2.LST"] = expCopy;
    expected_["DATA/COPY2.LST"][30] = expDat[2];
    expectedSize_["DATA/COPY2.LST"] = 31;
    writeFile(src_ / "copies.json",
              "{\"format\": 1, \"copies\": [\n"
              " {\"target\": \"DATA/COPY.LST\", \"source\": \"DATA/TEST.LST\", \"archive\": 1},\n"
              " {\"target\": \"DATA/COPY2.LST\", \"source\": \"DATA/COPY.LST\", \"archive\": 1},\n"
              " {\"target\": \"DATA/TEST.LST\", \"source\": \"DATA/TEST.LST\", \"pairs\": [[11, 1], [12, 2], "
              "[13, 4]]},\n"
              " {\"target\": \"DATA/COPY2.LST\", \"source\": \"DATA/TEST.DAT\", \"pairs\": [[30, 2]]},\n"
              " {\"target\": \"DATA/BOBS/COPY.BOB\", \"source\": \"DATA/BOBS/TEST.BOB\", \"archive\": 1},\n"
              " {\"target\": \"GFX/PALETTE/PAL6.BBM\", \"source\": \"GFX/PALETTE/PAL5.BBM\", \"archive\": 1}\n"
              "]}\n");
    expected_["GFX/PALETTE/PAL5.BBM"][0] = exp[0];
    expected_["GFX/PALETTE/PAL6.BBM"][0] = exp[0];
    writeFile(src_ / "FREEDATA.INI", "[freedata]\nname=selftest\n");
    writeFile(work_ / "inventory.json",
              "{\"format\": 1, \"archives\": [\n"
              " {\"path\": \"DATA/TEST.LST\", \"kind\": \"archive\", \"count\": 20, \"items\": []},\n"
              " {\"path\": \"GFX/TEXTURES/TEST.LBM\", \"kind\": \"archive\", \"count\": 6, \"items\": []}\n"
              "]}\n");
}

void SyntheticTest::buildBob(const bfs::path& dir)
{
    // Bodies: many equal rows (stored once), player pixels
    for(unsigned fat = 0; fat < 2; ++fat)
    {
        for(unsigned d = 0; d < 6; ++d)
        {
            for(unsigned step = 0; step < 8; ++step)
            {
                const unsigned h = 10 + step % 4, ny = h - 1 + fat;
                std::vector<uint8_t> px(bobImageWidth * h, transparentIdx);
                for(unsigned y = 0; y < h; ++y)
                    for(unsigned x = 12 - fat * 2; x < 20 + fat * 2; ++x)
                        px[y * bobImageWidth + x] = static_cast<uint8_t>(y == 2 ? 128 + d % 4 : 20 + d * 10 + y);
                if(fat)
                    px[(h - 1) * bobImageWidth + rng_.below(32)] = rng_.color();
                const std::string name = "f" + std::to_string(fat) + "_d" + std::to_string(d) + "_s"
                                         + std::to_string(step) + ".ny" + std::to_string(ny) + ".bmp";
                bodies_[(fat * 6 + d) * 8 + step] =
                  &bitmap(dir / "body", name, BobType::BitmapPlayer, bobImageWidth, h, bobImageNx, ny, px);
            }
        }
    }
    // 7 overlays, the last one without a link
    for(unsigned i = 0; i < 7; ++i)
    {
        const unsigned h = 5 + i * 2, ny = 15 + i;
        std::vector<uint8_t> px = noise(bobImageWidth, h, 50, true);
        overlays_.push_back(&bitmap(dir / "overlay", (i < 10 ? "000" : "00") + std::to_string(i) + ".ny"
                                                       + std::to_string(ny) + ".bmp",
                                    BobType::BitmapPlayer, bobImageWidth, h, bobImageNx, static_cast<int>(ny), px));
    }
    std::string links = "# selftest\n";
    for(unsigned id = 0; id < 2; ++id)
    {
        links += "# Job ID " + std::to_string(id) + "\n";
        for(unsigned step = 0; step < 8; ++step)
            for(unsigned fat = 0; fat < 2; ++fat)
                for(unsigned d = 0; d < 6; ++d)
                {
                    ArchivItem_Bob::OverlayData link;
                    link.idx.value = static_cast<uint16_t>((id * 2 + d / 3 + step % 2 + fat) % 6);
                    link.nyOffset = static_cast<int16_t>(static_cast<int>(step % 3) - 1 + static_cast<int>(id));
                    links += std::to_string(links_.size()) + "\t" + std::to_string(link.idx.value);
                    if(link.nyOffset != 0)
                        links += "\t" + std::to_string(link.nyOffset);
                    links += "\n";
                    links_.push_back(link);
                }
    }
    writeFile(dir / "links.txt", links);
}

bool SyntheticTest::sameEntry(const ArchivItem* item, const Src& s, const std::string& what)
{
    if(!check_(item != nullptr, what + ": exists"))
        return false;
    switch(s.what)
    {
        case Src::What::Bitmap:
        {
            const auto* bmp = dynamic_cast<const ArchivItem_BitmapBase*>(item);
            if(!check_(bmp && item->getBobType() == s.type, what + ": bitmap of the same type"))
                return false;
            std::string diff;
            const bool ok = sameImg(imgFromIndices(s.type, s.w, s.h, s.nx, s.ny, s.px, pal_), imgFromItem(*bmp, pal_),
                                    s.type == BobType::Bitmap, diff);
            if(!s.name.empty())
                check_(std::string(item->getName().c_str()) == s.name, what + ": name '" + s.name + "'");
            return check_(ok, what + ": same pixels" + (ok ? "" : " (" + diff + ")"));
        }
        case Src::What::Palette:
        {
            const auto* pal = dynamic_cast<const ArchivItem_Palette*>(item);
            bool ok = pal != nullptr;
            for(unsigned i = 0; ok && i < 256; ++i)
                ok = pal->get(static_cast<uint8_t>(i)) == colors_[i];
            return check_(ok, what + ": same palette");
        }
        case Src::What::Wave:
        {
            const auto* wave = dynamic_cast<const ArchivItem_Sound_Wave*>(item);
            if(!check_(wave != nullptr, what + ": wave"))
                return false;
            const WAV_Header& hdr = wave->getHeader();
            return check_(hdr.numChannels == 1 && hdr.bitsPerSample == s.bits && hdr.samplesPerSec == s.rate
                            && hdr.fmtSize == 16 && hdr.dataSize == s.samples.size() && wave->getData() == s.samples,
                          what + ": same wave (canonical header, data without extra chunks)");
        }
        case Src::What::XMidi:
        {
            const auto* snd = dynamic_cast<const ArchivItem_Sound*>(item);
            return check_(snd && snd->getType() == SoundType::XMidi, what + ": XMIDI");
        }
        case Src::What::Font:
        {
            const auto* font = dynamic_cast<const ArchivItem_Font*>(item);
            if(!check_(font && font->getDx() == s.dx && font->getDy() == s.dy, what + ": font with dx/dy"))
                return false;
            bool ok = true;
            for(unsigned i = 0; i < font->size(); ++i)
            {
                const auto it = s.glyphs.find(i);
                if(it == s.glyphs.end())
                    ok &= check_(font->get(i) == nullptr, what + ": no glyph " + std::to_string(i));
                else
                    ok &= sameEntry(font->get(i), *it->second, what + " glyph " + std::to_string(i));
            }
            return ok;
        }
    }
    return false;
}

void SyntheticTest::verify(const bfs::path& out)
{
    for(const auto& [path, entries] : expected_)
    {
        Archiv archive;
        const int ec = libsiedler2::load(out / path, archive, &pal_);
        if(!check_(ec == 0, path + ": loads with libsiedler2 (" + getErrorString(ec) + ")"))
            continue;
        if(const auto it = expectedSize_.find(path); it != expectedSize_.end())
            check_(archive.size() == it->second,
                   path + ": " + std::to_string(it->second) + " entries (" + std::to_string(archive.size()) + ")");
        for(unsigned i = 0; i < archive.size(); ++i)
        {
            const std::string what = path + " #" + std::to_string(i);
            const auto it = entries.find(i);
            if(it != entries.end())
                sameEntry(archive.get(i), *it->second, what);
            else if(path == "GFX/TEXTURES/TEST.LBM")
            {
                const auto* anim = dynamic_cast<const ArchivItem_PaletteAnimation*>(archive.get(i));
                if(!check_(anim != nullptr, what + ": color cycle"))
                    continue;
                if(i == 1)
                    check_(anim->isActive && anim->moveUp && anim->rate == 16384 && anim->firstClr == 240
                             && anim->lastClr == 247,
                           what + ": color cycle 240-247 active");
                else if(i == 3)
                    check_(!anim->isActive && anim->rate == 0 && anim->firstClr == 248 && anim->lastClr == 251,
                           what + ": color cycle 248-251 inactive (rate 0)");
                else
                    check_(!anim->isActive && anim->rate == 0, what + ": gap filled with an inactive color cycle");
            } else
                check_(archive.get(i) == nullptr, what + ": empty");
        }
    }
    // Details: trimming, palette of the texture, inventory scan, marker
    {
        Archiv a;
        libsiedler2::load(out / "DATA/TEST.LST", a, &pal_);
        const auto* trimmed = dynamic_cast<const ArchivItem_BitmapBase*>(a.get(1));
        check_(trimmed && trimmed->getWidth() == 33 && trimmed->getHeight() == 23 && trimmed->getNx() == 7
                 && trimmed->getNy() == 18,
               "DATA/TEST.LST #1: transparent borders cut, anchor moved");
        const auto* empty = dynamic_cast<const ArchivItem_BitmapBase*>(a.get(9));
        check_(empty && empty->getWidth() == 5 && empty->getHeight() == 5,
               "DATA/TEST.LST #9: fully transparent image keeps its size");
    }
    {
        Archiv a;
        libsiedler2::load(out / "GFX/TEXTURES/TEST.LBM", a);
        const auto* bmp = dynamic_cast<const ArchivItem_BitmapBase*>(a.get(0));
        bool ok = bmp && bmp->getPalette();
        for(unsigned i = 0; ok && i < 256; ++i)
            ok = bmp->getPalette()->get(static_cast<uint8_t>(i)) == colors_[i];
        check_(ok, "GFX/TEXTURES/TEST.LBM: CMAP is PAL5 with unchanged order (no swap of index 0)");
    }
    for(const char* path : {"DATA/TEST.LST", "DATA/TEST.DAT", "DATA/BOBS/TEST.BOB", "GFX/TEXTURES/TEST.LBM"})
    {
        const ArchiveInfo info = scanArchive(out, path, &pal_);
        check_(info.error.empty(), std::string(path) + ": inventory scan without error " + info.error);
    }
    check_(bfs::is_regular_file(out / "DATA/TEST.IDX"), "DATA/TEST.IDX written next to the DAT");
    check_(bfs::is_regular_file(out / "FREEDATA.INI"), "FREEDATA.INI copied");
    verifyBob(out);
}

void SyntheticTest::verifyBob(const bfs::path& out)
{
    Archiv archive;
    const int ec = libsiedler2::load(out / "DATA/BOBS/TEST.BOB", archive, &pal_);
    auto* bob = dynamic_cast<ArchivItem_Bob*>(archive.get(0));
    if(!check_(ec == 0 && bob, "DATA/BOBS/TEST.BOB: loads with libsiedler2 (" + getErrorString(ec) + ")"))
        return;
    check_(bob->getNumSprites() == links_.size(), "DATA/BOBS/TEST.BOB: " + std::to_string(links_.size()) + " links");
    check_(bob->getNumOverlayImgs() == overlays_.size(),
           "DATA/BOBS/TEST.BOB: " + std::to_string(overlays_.size()) + " overlays");
    unsigned bad = 0;
    for(unsigned fat = 0; fat < 2; ++fat)
        for(unsigned d = 0; d < 6; ++d)
            for(unsigned step = 0; step < 8; ++step)
            {
                const Src& s = *bodies_[(fat * 6 + d) * 8 + step];
                const ArchivItem_Bitmap_Player* body = bob->getBody(fat != 0, static_cast<ImgDir>(d), step);
                std::string diff;
                if(!body
                   || !sameImg(imgFromIndices(s.type, s.w, s.h, s.nx, s.ny, s.px, pal_), imgFromItem(*body, pal_),
                               true, diff))
                {
                    if(++bad <= 3)
                        out_ << "  body f" << fat << " d" << d << " s" << step << ": " << diff << '\n';
                }
            }
    check_(bad == 0, "DATA/BOBS/TEST.BOB: getBody gives the same 96 bodies (pixels and player layer)");
    bad = 0;
    for(unsigned id = 0; id < links_.size() / bobLinksPerId; ++id)
        for(unsigned step = 0; step < 8; ++step)
            for(unsigned fat = 0; fat < 2; ++fat)
                for(unsigned d = 0; d < 6; ++d)
                {
                    const auto& link = links_[((id * 8 + step) * 2 + fat) * 6 + d];
                    const Src& s = *overlays_[link.idx.value];
                    const auto [img, nyOffset] = bob->getOverlay(id, fat != 0, static_cast<ImgDir>(d), step);
                    std::string diff = "missing";
                    if(!img || nyOffset != link.nyOffset
                       || !sameImg(imgFromIndices(s.type, s.w, s.h, s.nx, s.ny, s.px, pal_), imgFromItem(*img, pal_),
                                   true, diff))
                    {
                        if(++bad <= 3)
                            out_ << "  overlay id " << id << " s" << step << " f" << fat << " d" << d << ": " << diff
                                 << '\n';
                    }
                }
    check_(bad == 0, "DATA/BOBS/TEST.BOB: getOverlay gives the same overlays and y offsets for every link");
    check_(readFile(out / "DATA/BOBS/COPY.BOB") == readFile(out / "DATA/BOBS/TEST.BOB"),
           "DATA/BOBS/COPY.BOB: archive copy of TEST.BOB");
}

void SyntheticTest::negativeTests()
{
    struct Case
    {
        std::string name, expected;
        std::function<void(const bfs::path&)> make;
    };
    const auto bob = [this](const bfs::path& dir, unsigned overlayWidth, bool missingLink) {
        for(unsigned i = 0; i < bobNumBodies; ++i)
            writeBmp8(dir / "body"
                        / ("f" + std::to_string(i / 48) + "_d" + std::to_string(i / 8 % 6) + "_s"
                           + std::to_string(i % 8) + ".ny5.bmp"),
                      bobImageWidth, 6, noise(bobImageWidth, 6, 50, true), colors_);
        writeBmp8(dir / "overlay/0000.ny9.bmp", overlayWidth, 4, noise(overlayWidth, 4, 50), colors_);
        std::string links;
        for(unsigned i = 0; i < bobLinksPerId; ++i)
            if(!(missingLink && i == 5))
                links += std::to_string(i) + "\t0\n";
        writeFile(dir / "links.txt", links);
    };
    const std::vector<Case> cases = {
      {"24 bit BMP", "not a paletted (8 bit) BMP",
       [](const bfs::path& s) { writeBmp24(s / "DATA/BAD.LST/0000.rle.bmp", 4, 4); }},
      {"BMP palette differs from PAL5", "differs from PAL5 at the used index 7",
       [this](const bfs::path& s) {
           Colors other = colors_;
           other[7] = ColorRGB(1, 2, 3);
           writeBmp8(s / "DATA/BAD.LST/0000.rle.bmp", 2, 1, {7, 8}, other);
       }},
      {"index given twice", "given twice",
       [this](const bfs::path& s) {
           writeBmp8(s / "DATA/BAD.LST/0001.rle.bmp", 2, 1, {7, 8}, colors_);
           writeBmp8(s / "DATA/BAD.LST/0001.player.bmp", 2, 1, {7, 8}, colors_);
       }},
      {"shadow run longer than 255", "run of 300 pixels",
       [this](const bfs::path& s) {
           std::vector<uint8_t> px(302, transparentIdx);
           px[0] = px[301] = 9;
           writeBmp8(s / "DATA/BAD.LST/0000.shadow.bmp", 302, 1, px, colors_);
       }},
      {"BOB overlay not 32 px wide", "BOB images must be 32 px wide",
       [bob](const bfs::path& s) { bob(s / "DATA/BOBS/BAD.BOB", 31, false); }},
      {"BOB link missing", "link 5 missing", [bob](const bfs::path& s) { bob(s / "DATA/BOBS/BAD.BOB", 32, true); }},
      {"PAL5 without white", "no white (255, 255, 255)",
       [this](const bfs::path& s) {
           Colors noWhite = colors_;
           noWhite[255] = ColorRGB(250, 250, 250);
           writeAct(s / "GFX/PALETTE/PAL5.BBM/0000.palette.act", noWhite);
       }},
      {"copy rules form a cycle", "cycle",
       [](const bfs::path& s) {
           writeFile(s / "copies.json", "{\"format\": 1, \"copies\": [\n"
                                        " {\"target\": \"DATA/A.LST\", \"source\": \"DATA/B.LST\", \"archive\": 1},\n"
                                        " {\"target\": \"DATA/B.LST\", \"source\": \"DATA/A.LST\", \"archive\": 1}]}\n");
       }},
    };
    unsigned n = 0;
    for(const Case& c : cases)
    {
        const bfs::path dir = work_ / ("negative" + std::to_string(++n));
        bfs::remove_all(dir);
        writeAct(dir / "src/GFX/PALETTE/PAL5.BBM/0000.palette.act", colors_);
        c.make(dir / "src");
        PackOptions opt;
        opt.src = dir / "src";
        opt.out = dir / "out";
        std::ostringstream log;
        const int rc = runPack(opt, log);
        const bool ok = rc != 0 && log.str().find(c.expected) != std::string::npos;
        if(!check_(ok, "rejected: " + c.name) || verbose_)
            out_ << log.str();
        bfs::remove_all(dir);
    }
}

void SyntheticTest::run()
{
    build();
    for(const char* outName : {"out", "out2"})
    {
        PackOptions opt;
        opt.src = src_;
        opt.out = work_ / outName;
        opt.inventory = work_ / "inventory.json";
        bfs::remove_all(opt.out);
        std::ostringstream log;
        const int rc = runPack(opt, log);
        if(!check_(rc == 0, std::string("pack of the synthetic source tree to ") + outName) || verbose_)
            out_ << log.str();
        check_(log.str().find("own entries replaced by index copies") != std::string::npos,
               "pack warns about own entries replaced by index copies");
        check_(log.str().find("README.txt: ignored") != std::string::npos, "pack warns about unknown files");
        check_(log.str().find("inactive color cycle written with rate 0") != std::string::npos,
               "pack warns about an inactive color cycle with a rate");
    }
    {
        // The comparison itself notices a changed pixel and a moved anchor
        const Src& s = *expected_["DATA/TEST.LST"][1];
        const Img a = imgFromIndices(s.type, s.w, s.h, s.nx, s.ny, s.px, pal_);
        Img b = a;
        b.v[5 * b.w + 5] = b.v[5 * b.w + 5] == 3 ? 4 : 3;
        Img c = a;
        ++c.nx;
        std::string diff;
        check_(!sameImg(a, b, false, diff) && !sameImg(a, c, false, diff) && sameImg(a, a, true, diff),
               "image comparison notices changed pixels and anchors");
    }
    verify(work_ / "out");
    // Deterministic output
    unsigned files = 0, different = 0;
    for(bfs::recursive_directory_iterator it(work_ / "out"), end; it != end; ++it)
    {
        if(!bfs::is_regular_file(it->status()))
            continue;
        ++files;
        const bfs::path other = work_ / "out2" / it->path().lexically_relative(work_ / "out");
        if(!bfs::exists(other) || readFile(it->path()) != readFile(other))
            ++different;
    }
    check_(files > 0 && different == 0,
           "two packs give identical files (" + std::to_string(files) + " files, " + std::to_string(different)
             + " different)");
    bfs::remove_all(work_ / "out2");
    negativeTests();
}

// ---------------------------------------------------------------------------------------------------------------
// Round trip of original archives through the writers (nothing of the data is kept)

void roundtripOriginal(const bfs::path& data, const bfs::path& work, std::ostream& out, Checker& check)
{
    Archiv palArchive;
    if(!check(libsiedler2::load(data / "GFX/PALETTE/PAL5.BBM", palArchive) == 0 && palArchive.get(0),
              "original: PAL5 loads"))
        return;
    const auto& pal = dynamic_cast<const ArchivItem_Palette&>(*palArchive.get(0));
    const bfs::path dir = work / "original";
    unsigned items = 0;
    for(const std::string& path : inventoryArchives())
    {
        const bfs::path in = data / path, rt = dir / path;
        Archiv a;
        if(!check(libsiedler2::load(in, a, &pal) == 0, "original " + path + ": loads"))
            continue;
        try
        {
            const std::string ext = in.extension().string();
            bfs::create_directories(rt.parent_path());
            if(ext == ".BOB")
            {
                auto& bob = dynamic_cast<ArchivItem_Bob&>(*a.get(0));
                BobContent content;
                for(unsigned i = 0; i < bobNumBodies; ++i)
                    content.bodies[i] = dynamic_cast<const ArchivItem_Bitmap_Player*>(bob.get(i));
                for(unsigned i = 0; i < bob.getNumOverlayImgs(); ++i)
                    content.overlays.push_back(dynamic_cast<const ArchivItem_Bitmap_Player*>(
                      bob.get(bob.getOverlayArchiveIndex({static_cast<uint16_t>(i)}))));
                for(unsigned i = 0; i < bob.getNumSprites(); ++i)
                    content.links.push_back(bob.getOverlayData(i));
                const std::string bytes = encodeBob(content, pal);
                writeFile(rt, bytes);
                Archiv b;
                if(!check(libsiedler2::load(rt, b, &pal) == 0, "original " + path + ": written BOB loads"))
                    continue;
                auto& bob2 = dynamic_cast<ArchivItem_Bob&>(*b.get(0));
                unsigned bad = 0;
                for(unsigned i = 0; i < bob.size(); ++i)
                {
                    const auto* x = dynamic_cast<const ArchivItem_BitmapBase*>(bob.get(i));
                    const auto* y = dynamic_cast<const ArchivItem_BitmapBase*>(bob2.get(i));
                    std::string diff = "missing";
                    if(!x && !y)
                        continue;
                    if(!x || !y || !sameImg(imgFromItem(*x, pal), imgFromItem(*y, pal), true, diff))
                    {
                        if(++bad <= 3)
                            out << "  " << path << " image " << i << ": " << diff << '\n';
                    }
                }
                for(unsigned i = 0; i < bob.getNumSprites(); ++i)
                {
                    const auto l = bob.getOverlayData(i), m = bob2.getOverlayData(i);
                    if(l.idx.value != m.idx.value || l.nyOffset != m.nyOffset)
                        ++bad;
                }
                items += static_cast<unsigned>(bob.size());
                check(bad == 0 && bob.getNumSprites() == bob2.getNumSprites(),
                      "original " + path + ": BOB round trip (" + std::to_string(bob.getNumOverlayImgs())
                        + " overlays, " + std::to_string(bytes.size()) + " bytes)");
                continue;
            }
            if(ext == ".LST")
                writeLst(rt, a, pal);
            else if(ext == ".DAT")
                writeDatIdx(rt, a, pal);
            else if(ext == ".BBM")
                check(loader::writeBBM(rt, a) == 0, "original " + path + ": BBM written");
            else if(ext == ".LBM")
                check(loader::writeLBM(rt, a, nullptr) == 0, "original " + path + ": LBM written");
            Archiv b;
            if(!check(libsiedler2::load(rt, b, &pal) == 0, "original " + path + ": written archive loads"))
                continue;
            unsigned bad = 0;
            for(unsigned i = 0; i < std::max(a.size(), b.size()); ++i)
            {
                const ArchivItem* x = a.get(i);
                const ArchivItem* y = b.get(i);
                std::string diff = "type";
                bool ok = (!x && !y) || (x && y && x->getBobType() == y->getBobType());
                if(ok && x)
                {
                    const auto* bx = dynamic_cast<const ArchivItem_BitmapBase*>(x);
                    const auto* by = dynamic_cast<const ArchivItem_BitmapBase*>(y);
                    if(bx && by)
                        ok = sameImg(imgFromItem(*bx, pal), imgFromItem(*by, pal), true, diff);
                    else
                    {
                        ok = serialize(*x, pal) == serialize(*y, pal);
                        diff = "data";
                    }
                    ++items;
                }
                if(!ok && ++bad <= 3)
                    out << "  " << path << " #" << i << ": " << diff << '\n';
            }
            check(bad == 0 && a.size() == b.size(),
                  "original " + path + ": round trip of " + std::to_string(a.size()) + " entries");
        } catch(const std::exception& e)
        {
            check(false, "original " + path + ": " + e.what());
        }
    }
    out << "original round trip: " << items << " items compared\n";
    bfs::remove_all(dir);
}
} // namespace

int runSelfTest(const SelfTestOptions& opt, std::ostream& out)
{
    const bool tempWork = opt.work.empty();
    const bfs::path work =
      tempWork ? bfs::temp_directory_path() / bfs::unique_path("weiler-datatool-%%%%-%%%%-%%%%") : opt.work;
    bfs::create_directories(work);
    Checker check(out, opt.verbose);
    try
    {
        SyntheticTest test(work, out, check, opt.verbose);
        test.run();
        if(!opt.original.empty())
            roundtripOriginal(opt.original, work, out, check);
    } catch(const std::exception& e)
    {
        check(false, std::string("exception: ") + e.what());
    }
    if(!opt.keep)
        bfs::remove_all(work);
    else
        out << "work folder: " << work.string() << '\n';
    out << "selftest: " << check.checks() << " checks, " << check.failed() << " failed" << std::endl;
    return check.failed() ? 1 : 0;
}

} // namespace weiler::datatool
