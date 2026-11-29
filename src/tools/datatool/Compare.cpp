// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Compare.h"
#include "Inventory.h"
#include "Json.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_BitmapBase.h>
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Bob.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/ColorBGRA.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/libsiedler2.h>
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <map>
#include <memory>
#include <ostream>
#include <set>
#include <sstream>
#include <tuple>
#include <utility>

namespace bfs = boost::filesystem;
using namespace libsiedler2;

namespace weiler::datatool {
namespace {

/// Visible areas are resampled to normSize x normSize for the size independent measures
constexpr int normSize = 32;
/// Entries per contact sheet page
constexpr unsigned rowsPerSheet = 12;
/// Longest side of an image on the contact sheet
constexpr int sheetMaxSide = 192;

// ---------------------------------------------------------------------------------------------------------------
// Images

struct Pic
{
    int w = 0, h = 0, nx = 0, ny = 0;
    bool shadow = false;
    std::vector<uint8_t> alpha; // 1 opaque
    std::vector<std::array<uint8_t, 3>> rgb;
    /// Visible box in image coordinates
    int bx = 0, by = 0, bw = 0, bh = 0;
    uint64_t hash = 1469598103934665603ull;

    bool opaqueAt(int x, int y) const { return x >= 0 && y >= 0 && x < w && y < h && alpha[y * w + x]; }
};

/// Fixed colors for the player color layer (same in both data sets)
std::array<uint8_t, 3> playerColor(uint8_t idx)
{
    const uint8_t v = static_cast<uint8_t>(110 + 30 * std::min<int>(idx, 3));
    return {20, 40, v};
}

Pic toPic(const ArchivItem_BitmapBase& bmp, const ArchivItem_Palette* fallbackPal)
{
    Pic p;
    p.w = bmp.getWidth();
    p.h = bmp.getHeight();
    p.nx = bmp.getNx();
    p.ny = bmp.getNy();
    p.shadow = bmp.getBobType() == BobType::BitmapShadow;
    const bool opaqueBitmap = bmp.getBobType() == BobType::Bitmap;
    const auto* player = dynamic_cast<const ArchivItem_Bitmap_Player*>(&bmp);
    const ArchivItem_Palette* pal = bmp.getPalette() ? bmp.getPalette() : fallbackPal;
    p.alpha.assign(static_cast<size_t>(p.w) * p.h, 0);
    p.rgb.assign(p.alpha.size(), {0, 0, 0});
    int x0 = p.w, y0 = p.h, x1 = -1, y1 = -1;
    for(int y = 0; y < p.h; ++y)
    {
        for(int x = 0; x < p.w; ++x)
        {
            const size_t i = static_cast<size_t>(y) * p.w + x;
            const auto ux = static_cast<uint16_t>(x), uy = static_cast<uint16_t>(y);
            bool opaque = false;
            std::array<uint8_t, 3> c{0, 0, 0};
            if(player && player->isPlayerColor(ux, uy))
            {
                opaque = true;
                c = playerColor(player->getPlayerColorIdx(ux, uy));
            } else if(bmp.getFormat() == TextureFormat::Paletted)
            {
                const uint8_t idx = bmp.getPixelClrIdx(ux, uy);
                opaque = opaqueBitmap || !pal || !pal->isTransparent(idx);
                if(pal)
                {
                    const ColorRGB rgb = pal->get(idx);
                    c = {rgb.r, rgb.g, rgb.b};
                } else
                    c = {idx, idx, idx};
            } else
            {
                const ColorBGRA clr = bmp.getPixel(ux, uy);
                opaque = opaqueBitmap || clr.getAlpha() > 127;
                c = {clr.getRed(), clr.getGreen(), clr.getBlue()};
            }
            if(!opaque)
                continue;
            p.alpha[i] = 1;
            p.rgb[i] = c;
            x0 = std::min(x0, x);
            y0 = std::min(y0, y);
            x1 = std::max(x1, x);
            y1 = std::max(y1, y);
        }
    }
    if(x1 >= 0)
    {
        p.bx = x0;
        p.by = y0;
        p.bw = x1 - x0 + 1;
        p.bh = y1 - y0 + 1;
    }
    // Content hash (FNV-1a over geometry, mask and colors) to skip repeated pairs from copy rules
    auto mix = [&p](uint64_t v) {
        p.hash ^= v;
        p.hash *= 1099511628211ull;
    };
    mix(static_cast<uint64_t>(p.w) << 32 | static_cast<uint32_t>(p.h));
    mix(static_cast<uint64_t>(p.nx + 70000) << 32 | static_cast<uint32_t>(p.ny + 70000));
    for(size_t i = 0; i < p.alpha.size(); ++i)
        mix(p.alpha[i] ? (1u << 24 | p.rgb[i][0] << 16 | p.rgb[i][1] << 8 | p.rgb[i][2]) : 0u);
    return p;
}

double luma(const std::array<uint8_t, 3>& c)
{
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2];
}

/// Visible area resampled to normSize x normSize: coverage, mean luma and mean color per cell
struct Norm
{
    std::array<bool, normSize * normSize> mask{};
    std::array<double, normSize * normSize> luma{};
};

Norm normalize(const Pic& p)
{
    Norm n;
    std::array<double, normSize * normSize> cover{}, lsum{};
    std::array<int, normSize * normSize> samples{};
    for(int y = 0; y < p.bh; ++y)
    {
        for(int x = 0; x < p.bw; ++x)
        {
            // every source pixel spreads over the cells it covers (area weighted with 4x4 sub samples)
            for(int sy = 0; sy < 4; ++sy)
            {
                for(int sx = 0; sx < 4; ++sx)
                {
                    const int cx = std::min(normSize - 1, static_cast<int>((x + (sx + 0.5) / 4) * normSize / p.bw));
                    const int cy = std::min(normSize - 1, static_cast<int>((y + (sy + 0.5) / 4) * normSize / p.bh));
                    const int c = cy * normSize + cx;
                    ++samples[c];
                    const size_t i = static_cast<size_t>(p.by + y) * p.w + p.bx + x;
                    if(p.alpha[i])
                    {
                        cover[c] += 1;
                        lsum[c] += luma(p.rgb[i]);
                    }
                }
            }
        }
    }
    for(int c = 0; c < normSize * normSize; ++c)
    {
        n.mask[c] = samples[c] && cover[c] >= 0.5 * samples[c];
        n.luma[c] = cover[c] > 0 ? lsum[c] / cover[c] : 0;
    }
    return n;
}

/// Pearson correlation over the cells/pixels where both are set; 0 if too few
double correlation(const std::vector<std::pair<double, double>>& v)
{
    if(v.size() < 24)
        return 0;
    double ma = 0, mb = 0;
    for(const auto& [a, b] : v)
    {
        ma += a;
        mb += b;
    }
    ma /= v.size();
    mb /= v.size();
    double sab = 0, saa = 0, sbb = 0;
    for(const auto& [a, b] : v)
    {
        sab += (a - ma) * (b - mb);
        saa += (a - ma) * (a - ma);
        sbb += (b - mb) * (b - mb);
    }
    if(saa < 1e-6 || sbb < 1e-6)
        return 0;
    return sab / std::sqrt(saa * sbb);
}

/// Luma minus its local 3x3 mean (inside the mask): the details without the overall shading
std::array<double, normSize * normSize> highPass(const Norm& n)
{
    std::array<double, normSize * normSize> d{};
    for(int y = 0; y < normSize; ++y)
    {
        for(int x = 0; x < normSize; ++x)
        {
            const int c = y * normSize + x;
            if(!n.mask[c])
                continue;
            double sum = 0;
            int cnt = 0;
            for(int dy = -1; dy <= 1; ++dy)
            {
                for(int dx = -1; dx <= 1; ++dx)
                {
                    const int xx = x + dx, yy = y + dy;
                    if(xx < 0 || yy < 0 || xx >= normSize || yy >= normSize || !n.mask[yy * normSize + xx])
                        continue;
                    sum += n.luma[yy * normSize + xx];
                    ++cnt;
                }
            }
            d[c] = n.luma[c] - sum / cnt;
        }
    }
    return d;
}

/// Color histogram 4x4x4 of the opaque pixels, normalized
std::array<double, 64> histogram(const Pic& p)
{
    std::array<double, 64> h{};
    double total = 0;
    for(size_t i = 0; i < p.alpha.size(); ++i)
    {
        if(!p.alpha[i])
            continue;
        h[(p.rgb[i][0] >> 6) * 16 + (p.rgb[i][1] >> 6) * 4 + (p.rgb[i][2] >> 6)] += 1;
        total += 1;
    }
    if(total > 0)
    {
        for(double& v : h)
            v /= total;
    }
    return h;
}

// ---------------------------------------------------------------------------------------------------------------
// Measures

struct Result
{
    std::string archive;
    std::string entry;
    /// Generator module of the free entry (provenance.json), "copy" for entries of copy rules, empty if unknown
    std::string module;
    unsigned sortIndex = 0;
    std::shared_ptr<const Pic> a, b;
    double iouAnchor = 0, iouShape = 0, hist = 0, corrLuma = 0, corrDetail = 0;
    /// Histogram and luma are meaningless for shadows
    bool shadow = false;
    double score = 0;
    bool flagged = false;
};

void measure(Result& r)
{
    const Pic& a = *r.a;
    const Pic& b = *r.b;
    r.shadow = a.shadow || b.shadow;
    // Alpha IoU with both anchors on top of each other
    {
        const int x0 = std::min(-a.nx, -b.nx), y0 = std::min(-a.ny, -b.ny);
        const int x1 = std::max(a.w - a.nx, b.w - b.nx), y1 = std::max(a.h - a.ny, b.h - b.ny);
        long inter = 0, uni = 0;
        std::vector<std::pair<double, double>> lumas;
        for(int y = y0; y < y1; ++y)
        {
            for(int x = x0; x < x1; ++x)
            {
                const bool oa = a.opaqueAt(x + a.nx, y + a.ny), ob = b.opaqueAt(x + b.nx, y + b.ny);
                inter += oa && ob;
                uni += oa || ob;
                if(oa && ob && !r.shadow)
                    lumas.emplace_back(luma(a.rgb[(y + a.ny) * a.w + x + a.nx]),
                                       luma(b.rgb[(y + b.ny) * b.w + x + b.nx]));
            }
        }
        r.iouAnchor = uni ? static_cast<double>(inter) / uni : 0;
        r.corrLuma = correlation(lumas);
    }
    // Silhouette: both visible areas scaled to the same size
    const Norm na = normalize(a), nb = normalize(b);
    {
        int inter = 0, uni = 0;
        std::vector<std::pair<double, double>> lumas, details;
        const auto da = highPass(na), db = highPass(nb);
        for(int c = 0; c < normSize * normSize; ++c)
        {
            inter += na.mask[c] && nb.mask[c];
            uni += na.mask[c] || nb.mask[c];
            if(na.mask[c] && nb.mask[c] && !r.shadow)
            {
                lumas.emplace_back(na.luma[c], nb.luma[c]);
                details.emplace_back(da[c], db[c]);
            }
        }
        r.iouShape = uni ? static_cast<double>(inter) / uni : 0;
        r.corrLuma = std::max(r.corrLuma, correlation(lumas));
        r.corrDetail = correlation(details);
    }
    if(!r.shadow)
    {
        const auto ha = histogram(a), hb = histogram(b);
        for(unsigned i = 0; i < ha.size(); ++i)
            r.hist += std::min(ha[i], hb[i]);
    }
    const double cl = std::max(0.0, r.corrLuma), cd = std::max(0.0, r.corrDetail);
    if(r.shadow)
        r.score = 0.5 * r.iouShape + 0.3 * r.iouAnchor;
    else
        r.score = 0.25 * r.iouShape + 0.15 * r.iouAnchor + 0.15 * r.hist + 0.2 * cl + 0.25 * cd;
    // Same silhouette and same details, or almost the same image: worth a look by a human
    if(r.shadow)
        r.flagged = r.iouShape >= 0.92 && r.iouAnchor >= 0.9;
    else
        r.flagged = (r.iouShape >= 0.7 && cd >= 0.5) || (r.iouShape >= 0.85 && r.hist >= 0.7 && cl >= 0.7);
}

// ---------------------------------------------------------------------------------------------------------------
// Loading

class DataSet
{
public:
    explicit DataSet(bfs::path dir) : dir_(std::move(dir))
    {
        const bfs::path palFile = dir_ / "GFX/PALETTE/PAL5.BBM";
        boost::system::error_code ec;
        if(bfs::is_regular_file(palFile, ec) && libsiedler2::load(palFile, palArchive_) == 0)
            pal5_ = dynamic_cast<const ArchivItem_Palette*>(palArchive_.get(0));
    }
    const bfs::path& dir() const { return dir_; }
    const ArchivItem_Palette* pal5() const { return pal5_; }

    /// Loaded archive or null (with error text)
    Archiv* archive(const std::string& rel, std::string& error)
    {
        auto it = archives_.find(rel);
        if(it == archives_.end())
        {
            auto ar = std::make_unique<Archiv>();
            const bfs::path file = dir_ / rel;
            boost::system::error_code ec;
            if(!bfs::is_regular_file(file, ec))
                errors_[rel] = "missing";
            else if(int rc = libsiedler2::load(file, *ar, pal5_))
                errors_[rel] = "load error: " + getErrorString(rc);
            if(errors_.count(rel))
                ar.reset();
            it = archives_.emplace(rel, std::move(ar)).first;
        }
        if(!it->second)
            error = errors_[rel];
        return it->second.get();
    }

private:
    bfs::path dir_;
    Archiv palArchive_;
    const ArchivItem_Palette* pal5_ = nullptr;
    std::map<std::string, std::unique_ptr<Archiv>> archives_;
    std::map<std::string, std::string> errors_;
};

struct Stats
{
    unsigned compared = 0, small = 0, repeated = 0, onlyOne = 0, identical = 0;
};

class Comparer
{
public:
    Comparer(DataSet& a, DataSet& b, unsigned minSize, bool skipIdentical)
        : a_(a), b_(b), minSize_(static_cast<int>(minSize)), skipIdentical_(skipIdentical)
    {}

    void archivePair(const std::string& relA, const std::string& relB, std::ostream& out)
    {
        std::string errA, errB;
        Archiv* arA = a_.archive(relA, errA);
        Archiv* arB = b_.archive(relB, errB);
        if(!arA || !arB)
        {
            out << "  skipped " << relA << (relA != relB ? " / " + relB : "") << ": " << (arA ? errB : errA) << '\n';
            return;
        }
        const std::string label = relA == relB ? relA : relA + "~" + relB;
        auto* bobA = dynamic_cast<ArchivItem_Bob*>(arA->get(0));
        auto* bobB = dynamic_cast<ArchivItem_Bob*>(arB->get(0));
        if(bobA || bobB)
        {
            if(bobA && bobB)
                bobPair(label, *bobA, *bobB);
            return;
        }
        const size_t n = std::max(arA->size(), arB->size());
        for(size_t i = 0; i < n; ++i)
        {
            const auto* bmpA = dynamic_cast<const ArchivItem_BitmapBase*>(arA->get(i));
            const auto* bmpB = dynamic_cast<const ArchivItem_BitmapBase*>(arB->get(i));
            if(!bmpA || !bmpB)
            {
                stats.onlyOne += (bmpA != nullptr) != (bmpB != nullptr);
                continue;
            }
            add(label, "#" + std::to_string(i), static_cast<unsigned>(i), *bmpA, *bmpB);
        }
    }

    std::vector<Result> results;
    Stats stats;

private:
    void bobPair(const std::string& label, ArchivItem_Bob& a, ArchivItem_Bob& b)
    {
        for(unsigned i = 0; i < 96; ++i)
        {
            const auto* ba = dynamic_cast<const ArchivItem_BitmapBase*>(a.get(i));
            const auto* bb = dynamic_cast<const ArchivItem_BitmapBase*>(b.get(i));
            if(ba && bb)
                add(label, "body " + std::to_string(i), i, *ba, *bb);
        }
        // Overlays are numbered differently: pair them through the links
        std::set<std::pair<unsigned, unsigned>> seen;
        const unsigned links = std::min(a.getNumSprites(), b.getNumSprites());
        for(unsigned s = 0; s < links; ++s)
        {
            const auto oa = a.getOverlayData(s).idx, ob = b.getOverlayData(s).idx;
            if(!seen.insert({oa.value, ob.value}).second)
                continue;
            const auto* ba = dynamic_cast<const ArchivItem_BitmapBase*>(a.get(a.getOverlayArchiveIndex(oa)));
            const auto* bb = dynamic_cast<const ArchivItem_BitmapBase*>(b.get(b.getOverlayArchiveIndex(ob)));
            if(ba && bb)
                add(label, "link " + std::to_string(s), 1000 + s, *ba, *bb);
        }
    }

    std::shared_ptr<const Pic> pic(const ArchivItem_BitmapBase& bmp, const ArchivItem_Palette* pal)
    {
        auto it = pics_.find(&bmp);
        if(it == pics_.end())
            it = pics_.emplace(&bmp, std::make_shared<const Pic>(toPic(bmp, pal))).first;
        return it->second;
    }

    void add(const std::string& archive, const std::string& entry, unsigned sortIndex,
             const ArchivItem_BitmapBase& bmpA, const ArchivItem_BitmapBase& bmpB)
    {
        Result r;
        r.archive = archive;
        r.entry = entry;
        r.sortIndex = sortIndex;
        r.a = pic(bmpA, a_.pal5());
        r.b = pic(bmpB, b_.pal5());
        if(r.a->bw < minSize_ || r.a->bh < minSize_ || r.b->bw < minSize_ || r.b->bh < minSize_)
        {
            ++stats.small;
            return;
        }
        if(!pairs_.insert({r.a->hash, r.b->hash}).second)
        {
            ++stats.repeated;
            return;
        }
        if(r.a->hash == r.b->hash && skipIdentical_)
        {
            ++stats.identical;
            return;
        }
        measure(r);
        ++stats.compared;
        results.push_back(std::move(r));
    }

    DataSet& a_;
    DataSet& b_;
    int minSize_;
    bool skipIdentical_;
    std::map<const void*, std::shared_ptr<const Pic>> pics_;
    std::set<std::pair<uint64_t, uint64_t>> pairs_;
};

// ---------------------------------------------------------------------------------------------------------------
// Contact sheet (PNG without compression: no zlib needed)

class Canvas
{
public:
    Canvas(int w, int h, std::array<uint8_t, 3> bg) : w_(w), h_(h), px_(static_cast<size_t>(w) * h, bg) {}
    int width() const { return w_; }
    int height() const { return h_; }
    void set(int x, int y, const std::array<uint8_t, 3>& c)
    {
        if(x >= 0 && y >= 0 && x < w_ && y < h_)
            px_[static_cast<size_t>(y) * w_ + x] = c;
    }
    void fill(int x, int y, int w, int h, const std::array<uint8_t, 3>& c)
    {
        for(int yy = y; yy < y + h; ++yy)
            for(int xx = x; xx < x + w; ++xx)
                set(xx, yy, c);
    }
    bool writePng(const bfs::path& file) const;

private:
    int w_, h_;
    std::vector<std::array<uint8_t, 3>> px_;
};

uint32_t crc32(const uint8_t* data, size_t len, uint32_t crc = 0)
{
    static const auto table = [] {
        std::array<uint32_t, 256> t{};
        for(uint32_t n = 0; n < 256; ++n)
        {
            uint32_t c = n;
            for(int k = 0; k < 8; ++k)
                c = (c & 1) ? 0xEDB88320u ^ (c >> 1) : c >> 1;
            t[n] = c;
        }
        return t;
    }();
    crc = ~crc;
    for(size_t i = 0; i < len; ++i)
        crc = table[(crc ^ data[i]) & 0xFF] ^ (crc >> 8);
    return ~crc;
}

void putBE32(std::vector<uint8_t>& v, uint32_t x)
{
    for(int s = 24; s >= 0; s -= 8)
        v.push_back(static_cast<uint8_t>(x >> s));
}

void writeChunk(std::ostream& out, const char* type, const std::vector<uint8_t>& data)
{
    std::vector<uint8_t> buf;
    putBE32(buf, static_cast<uint32_t>(data.size()));
    buf.insert(buf.end(), type, type + 4);
    buf.insert(buf.end(), data.begin(), data.end());
    putBE32(buf, crc32(buf.data() + 4, buf.size() - 4));
    out.write(reinterpret_cast<const char*>(buf.data()), static_cast<std::streamsize>(buf.size()));
}

bool Canvas::writePng(const bfs::path& file) const
{
    std::vector<uint8_t> raw;
    raw.reserve(static_cast<size_t>(w_ * 3 + 1) * h_);
    for(int y = 0; y < h_; ++y)
    {
        raw.push_back(0);
        for(int x = 0; x < w_; ++x)
            raw.insert(raw.end(), px_[static_cast<size_t>(y) * w_ + x].begin(), px_[static_cast<size_t>(y) * w_ + x].end());
    }
    std::vector<uint8_t> z = {0x78, 0x01};
    uint32_t s1 = 1, s2 = 0;
    for(uint8_t c : raw)
    {
        s1 = (s1 + c) % 65521;
        s2 = (s2 + s1) % 65521;
    }
    for(size_t pos = 0; pos < raw.size() || pos == 0;)
    {
        const size_t len = std::min<size_t>(65535, raw.size() - pos);
        const bool last = pos + len >= raw.size();
        z.push_back(last ? 1 : 0);
        z.push_back(static_cast<uint8_t>(len & 0xFF));
        z.push_back(static_cast<uint8_t>(len >> 8));
        z.push_back(static_cast<uint8_t>(~len & 0xFF));
        z.push_back(static_cast<uint8_t>((~len >> 8) & 0xFF));
        z.insert(z.end(), raw.begin() + static_cast<std::ptrdiff_t>(pos),
                 raw.begin() + static_cast<std::ptrdiff_t>(pos + len));
        pos += len;
        if(last)
            break;
    }
    putBE32(z, s2 << 16 | s1);
    bfs::ofstream out(file, std::ios::binary);
    static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n'};
    out.write(reinterpret_cast<const char*>(sig), 8);
    std::vector<uint8_t> ihdr;
    putBE32(ihdr, static_cast<uint32_t>(w_));
    putBE32(ihdr, static_cast<uint32_t>(h_));
    ihdr.insert(ihdr.end(), {8, 2, 0, 0, 0});
    writeChunk(out, "IHDR", ihdr);
    writeChunk(out, "IDAT", z);
    writeChunk(out, "IEND", {});
    return static_cast<bool>(out);
}

/// 3x5 digits for the row numbers
void drawNumber(Canvas& c, int x, int y, unsigned number, int scale, const std::array<uint8_t, 3>& clr)
{
    static const char* const digits[10] = {"111101101101111", "010110010010111", "111001111100111", "111001111001111",
                                           "101101111001001", "111100111001111", "111100111101111", "111001001001001",
                                           "111101111101111", "111101111001111"};
    const std::string s = std::to_string(number);
    for(size_t k = 0; k < s.size(); ++k)
    {
        const char* d = digits[s[k] - '0'];
        for(int i = 0; i < 15; ++i)
        {
            if(d[i] == '1')
                c.fill(x + static_cast<int>(k) * 4 * scale + (i % 3) * scale, y + (i / 3) * scale, scale, scale, clr);
        }
    }
}

/// Draw a picture into a cell whose area (relative to the anchor) covers both images of the row
void drawPic(Canvas& c, const Pic& p, int cellX, int cellY, int ax0, int ay0, int ax1, int ay1, int zoom, int shrink)
{
    // blue checker background shows transparency (placeholders of the free set are grey checkers)
    for(int y = ay0; y < ay1; ++y)
    {
        for(int x = ax0; x < ax1; ++x)
        {
            const int sx = cellX + (x - ax0) * zoom / shrink, sy = cellY + (y - ay0) * zoom / shrink;
            const bool odd = (((x - ax0) / 4) + ((y - ay0) / 4)) % 2;
            std::array<uint8_t, 3> clr = odd ? std::array<uint8_t, 3>{70, 100, 120} : std::array<uint8_t, 3>{58, 84, 102};
            if(p.opaqueAt(x + p.nx, y + p.ny))
                clr = p.shadow ? std::array<uint8_t, 3>{40, 30, 50} : p.rgb[(y + p.ny) * p.w + x + p.nx];
            c.fill(sx, sy, std::max(1, zoom / shrink), std::max(1, zoom / shrink), clr);
        }
    }
    // anchor
    const int axs = cellX + (0 - ax0) * zoom / shrink, ays = cellY + (0 - ay0) * zoom / shrink;
    for(int d = -3; d <= 3; ++d)
    {
        c.set(axs + d, ays, {255, 0, 0});
        c.set(axs, ays + d, {255, 0, 0});
    }
}

void writeSheets(const std::vector<const Result*>& rows, const bfs::path& outDir, std::ostream& out)
{
    for(size_t page = 0; page * rowsPerSheet < rows.size(); ++page)
    {
        struct Layout
        {
            int ax0, ay0, ax1, ay1, zoom, shrink, cw, ch;
        };
        std::vector<Layout> layouts;
        int width = 0, height = 8;
        const size_t end = std::min(rows.size(), (page + 1) * rowsPerSheet);
        for(size_t k = page * rowsPerSheet; k < end; ++k)
        {
            const Pic& a = *rows[k]->a;
            const Pic& b = *rows[k]->b;
            Layout l{};
            l.ax0 = std::min(-a.nx, -b.nx);
            l.ay0 = std::min(-a.ny, -b.ny);
            l.ax1 = std::max(a.w - a.nx, b.w - b.nx);
            l.ay1 = std::max(a.h - a.ny, b.h - b.ny);
            const int side = std::max(l.ax1 - l.ax0, l.ay1 - l.ay0);
            l.zoom = std::max(1, std::min(4, sheetMaxSide / std::max(1, side)));
            l.shrink = side > sheetMaxSide ? (side + sheetMaxSide - 1) / sheetMaxSide : 1;
            l.cw = (l.ax1 - l.ax0) * l.zoom / l.shrink;
            l.ch = (l.ay1 - l.ay0) * l.zoom / l.shrink;
            width = std::max(width, 60 + 2 * l.cw + 24);
            height += std::max(l.ch, 24) + 10;
            layouts.push_back(l);
        }
        Canvas c(width, height, {32, 32, 36});
        int y = 8;
        for(size_t k = page * rowsPerSheet; k < end; ++k)
        {
            const Layout& l = layouts[k - page * rowsPerSheet];
            const Result& r = *rows[k];
            drawNumber(c, 6, y + 2, static_cast<unsigned>(k + 1), 3, r.flagged ? std::array<uint8_t, 3>{255, 80, 60} : std::array<uint8_t, 3>{230, 230, 230});
            drawPic(c, *r.a, 60, y, l.ax0, l.ay0, l.ax1, l.ay1, l.zoom, l.shrink);
            drawPic(c, *r.b, 60 + l.cw + 12, y, l.ax0, l.ay0, l.ax1, l.ay1, l.zoom, l.shrink);
            y += std::max(l.ch, 24) + 10;
        }
        std::ostringstream name;
        name << "sheet_" << std::setw(2) << std::setfill('0') << page + 1 << ".png";
        if(!c.writePng(outDir / name.str()))
            out << "Cannot write " << (outDir / name.str()).string() << '\n';
    }
}

/// True if dir or one of its parents is a git work tree
bool insideGitWorkTree(const bfs::path& dir)
{
    boost::system::error_code ec;
    for(bfs::path p = bfs::absolute(dir); !p.empty(); p = p.parent_path())
    {
        if(bfs::exists(p / ".git", ec))
            return true;
        if(p == p.root_path())
            break;
    }
    return false;
}

/// Generator module per archive and index ("*" for whole BOB/LBM files)
using Provenance = std::map<std::string, std::map<std::string, std::string>>;

Provenance readProvenance(const bfs::path& file)
{
    Provenance prov;
    const JsonValue root = parseJsonFile(file);
    const JsonValue* entries = root.find("entries");
    if(!entries)
        return prov;
    for(const auto& [archive, items] : entries->object())
    {
        for(const auto& [index, module] : items.object())
            prov[archive][index] = module.asString();
    }
    return prov;
}

std::string moduleOf(const Provenance& prov, const std::string& archive, unsigned sortIndex)
{
    const auto a = prov.find(archive);
    if(a == prov.end())
        return "copy";
    if(a->second.count("*"))
        return a->second.at("*");
    const auto it = a->second.find(std::to_string(sortIndex));
    return it == a->second.end() ? "copy" : it->second;
}

std::string fmt(double v)
{
    std::ostringstream s;
    s << std::fixed << std::setprecision(2) << v;
    return s.str();
}

} // namespace

int runCompare(const CompareOptions& opt, std::ostream& out)
{
    if(opt.out.empty())
    {
        out << "compare: an output folder is required (--out)\n";
        return 2;
    }
    if(insideGitWorkTree(opt.out))
    {
        out << "compare: refusing to write into a git work tree (" << opt.out.string()
            << "): the contact sheets contain original pixels\n";
        return 2;
    }
    boost::system::error_code ec;
    bfs::create_directories(opt.out, ec);
    if(!bfs::is_directory(opt.out, ec))
    {
        out << "compare: cannot create " << opt.out.string() << '\n';
        return 2;
    }

    DataSet orig(opt.orig);
    DataSet other(opt.baseline ? opt.orig : opt.free);
    if(!orig.pal5() || !other.pal5())
    {
        out << "compare: PAL5 missing in " << (orig.pal5() ? other.dir() : orig.dir()).string() << '\n';
        return 2;
    }
    Comparer cmp(orig, other, opt.minSize, opt.baseline);
    if(opt.baseline)
    {
        // Same function, independently drawn: the Romans of the original against the other nations
        for(const char* nation : {"VIK", "AFR", "JAP"})
        {
            cmp.archivePair("DATA/MBOB/ROM_Z.LST", std::string("DATA/MBOB/") + nation + "_Z.LST", out);
            cmp.archivePair("DATA/MBOB/ROM_ICON.LST", std::string("DATA/MBOB/") + nation + "_ICON.LST", out);
        }
    } else
    {
        for(const std::string& rel : inventoryArchives())
        {
            // Palettes have no pixels (fonts and sounds are not bitmaps and are skipped anyway)
            if(rel.rfind("GFX/PALETTE/", 0) == 0)
                continue;
            cmp.archivePair(rel, rel, out);
        }
    }

    std::vector<Result>& results = cmp.results;
    if(!opt.baseline)
    {
        bfs::path provFile = opt.provenance;
        if(provFile.empty())
            provFile = opt.free / ".." / ".." / "src" / "provenance.json";
        if(bfs::is_regular_file(provFile, ec))
        {
            const Provenance prov = readProvenance(provFile);
            for(Result& r : results)
                r.module = moduleOf(prov, r.archive, r.sortIndex);
        } else if(!opt.provenance.empty())
            out << "compare: cannot read " << provFile.string() << '\n';
    }
    std::sort(results.begin(), results.end(), [](const Result& x, const Result& y) {
        if(x.score != y.score)
            return x.score > y.score;
        return std::tie(x.archive, x.sortIndex) < std::tie(y.archive, y.sortIndex);
    });

    // Report (numbers only)
    bfs::ofstream tsv(opt.out / "report.tsv", std::ios::binary);
    tsv << "rank\tarchive\tentry\tmodule\torig_box\tfree_box\tiou_anchor\tiou_shape\thist\tcorr_luma\tcorr_detail\tscore\tflag\n";
    unsigned flagged = 0, flaggedPlaceholders = 0;
    std::array<unsigned, 10> buckets{};
    for(size_t k = 0; k < results.size(); ++k)
    {
        const Result& r = results[k];
        const bool placeholder = r.module == "placeholder";
        flagged += r.flagged && !placeholder;
        flaggedPlaceholders += r.flagged && placeholder;
        ++buckets[std::min(9, static_cast<int>(r.score * 10))];
        tsv << k + 1 << '\t' << r.archive << '\t' << r.entry << '\t' << r.module << '\t' << r.a->bw << 'x' << r.a->bh << '\t' << r.b->bw
            << 'x' << r.b->bh << '\t' << fmt(r.iouAnchor) << '\t' << fmt(r.iouShape) << '\t'
            << (r.shadow ? "-" : fmt(r.hist)) << '\t' << (r.shadow ? "-" : fmt(r.corrLuma)) << '\t'
            << (r.shadow ? "-" : fmt(r.corrDetail)) << '\t' << fmt(r.score) << '\t' << (r.flagged ? "FLAG" : "")
            << '\n';
    }

    // Contact sheets: every flagged entry plus the highest scores of the generated entries (placeholders are drawn
    // into the visible box of the original by design: same silhouette, no drawing)
    std::vector<const Result*> rows;
    unsigned generated = 0;
    for(const Result& r : results)
    {
        const bool take = r.module != "placeholder" && generated < opt.top;
        generated += take;
        if(take || r.flagged)
            rows.push_back(&r);
    }
    writeSheets(rows, opt.out, out);

    const Stats& s = cmp.stats;
    out << "compare: " << s.compared << " pairs compared, " << s.small << " smaller than " << opt.minSize << "x"
        << opt.minSize << " px, " << s.repeated << " repeated (copies), " << s.onlyOne << " only in one set";
    if(opt.baseline)
        out << ", " << s.identical << " identical (skipped)";
    out << '\n';
    out << "score distribution (0.0-0.1 ... 0.9-1.0):";
    for(unsigned b : buckets)
        out << ' ' << b;
    out << '\n';
    for(size_t k = 0; k < std::min<size_t>(results.size(), 10); ++k)
    {
        const Result& r = results[k];
        out << "  " << k + 1 << ". " << r.archive << ' ' << r.entry << (r.module.empty() ? "" : " [" + r.module + "]")
            << " score " << fmt(r.score) << " (shape "
            << fmt(r.iouShape) << ", anchor " << fmt(r.iouAnchor) << (r.shadow ? ", shadow" : ", hist " + fmt(r.hist) + ", luma " + fmt(r.corrLuma) + ", detail " + fmt(r.corrDetail))
            << ")" << (r.flagged ? " FLAG" : "") << '\n';
    }
    out << "compare: " << flagged << " flagged, " << flaggedPlaceholders << " flagged placeholders; report.tsv and " << (rows.size() + rowsPerSheet - 1) / rowsPerSheet
        << " contact sheet(s) (original | free) in " << opt.out.string() << '\n';
    return flagged ? 1 : 0;
}

} // namespace weiler::datatool
