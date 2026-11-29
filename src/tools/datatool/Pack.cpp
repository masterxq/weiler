// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Pack.h"
#include "BobWriter.h"
#include "DatIdxWriter.h"
#include "Inventory.h"
#include "Json.h"
#include "Roles.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_Bitmap.h>
#include <libsiedler2/ArchivItem_Bitmap_Player.h>
#include <libsiedler2/ArchivItem_Bitmap_RLE.h>
#include <libsiedler2/ArchivItem_Bitmap_Raw.h>
#include <libsiedler2/ArchivItem_Bitmap_Shadow.h>
#include <libsiedler2/ArchivItem_Font.h>
#include <libsiedler2/ArchivItem_Palette.h>
#include <libsiedler2/ArchivItem_PaletteAnimation.h>
#include <libsiedler2/ArchivItem_Sound.h>
#include <libsiedler2/ArchivItem_Sound_Wave.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/IAllocator.h>
#include <libsiedler2/libsiedler2.h>
#include <libsiedler2/prototypen.h>
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <algorithm>
#include <cctype>
#include <cstring>
#include <iterator>
#include <map>
#include <memory>
#include <optional>
#include <ostream>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>

namespace bfs = boost::filesystem;
using namespace libsiedler2;

namespace weiler::datatool {
namespace {

constexpr const char* freeMarker = "FREEDATA.INI";
constexpr const char* pal5Path = "GFX/PALETTE/PAL5.BBM";

enum class Kind
{
    None,
    Lst,
    Dat,
    Bbm,
    Lbm,
    Bob
};

Kind kindOf(const std::string& path)
{
    std::string ext = bfs::path(path).extension().string();
    std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) { return std::toupper(c); });
    if(ext == ".LST")
        return Kind::Lst;
    if(ext == ".DAT")
        return Kind::Dat;
    if(ext == ".BBM")
        return Kind::Bbm;
    if(ext == ".LBM")
        return Kind::Lbm;
    if(ext == ".BOB")
        return Kind::Bob;
    return Kind::None;
}

class Messages
{
public:
    Messages(std::ostream& out, bool verbose) : out_(out), verbose_(verbose) {}

    void error(const std::string& where, const std::string& msg) { add("ERROR", where, msg, errors_); }
    void warn(const std::string& where, const std::string& msg) { add("WARN", where, msg, warnings_); }
    void info(const std::string& msg) { out_ << msg << '\n'; }
    unsigned errors() const { return errors_; }
    unsigned warnings() const { return warnings_; }
    void finish()
    {
        for(const auto& [key, n] : perKey_)
        {
            if(n > maxPerKey && !verbose_)
                out_ << "  (" << (n - maxPerKey) << " more " << key << ", use --verbose)\n";
        }
    }

private:
    static constexpr unsigned maxPerKey = 20;
    void add(const char* level, const std::string& where, const std::string& msg, unsigned& counter)
    {
        ++counter;
        const std::string archive = where.substr(0, where.find(' '));
        unsigned& n = perKey_[std::string(level == std::string("ERROR") ? "errors" : "warnings") + " in " + archive];
        if(++n <= maxPerKey || verbose_)
            out_ << level << " " << where << ": " << msg << '\n';
    }
    std::ostream& out_;
    bool verbose_;
    unsigned errors_ = 0, warnings_ = 0;
    std::map<std::string, unsigned> perKey_;
};

/// 8 bit image as read from a BMP (top row first)
struct Indexed
{
    unsigned w = 0, h = 0;
    std::vector<uint8_t> px;
};

/// Read a paletted BMP; its palette must agree with PAL5 at every used index (the indices are used as they are)
Indexed readIndexedBmp(const bfs::path& file, const ArchivItem_Palette& pal5)
{
    Archiv tmp;
    if(int ec = loader::loadBMP(file, tmp, nullptr))
        throw std::runtime_error("cannot read BMP: " + getErrorString(ec));
    const auto* bmp = dynamic_cast<const ArchivItem_BitmapBase*>(tmp.get(0));
    if(!bmp || bmp->getFormat() != TextureFormat::Paletted || !bmp->getPalette())
        throw std::runtime_error("not a paletted (8 bit) BMP");
    Indexed img;
    img.w = bmp->getWidth();
    img.h = bmp->getHeight();
    img.px = bmp->getPixelData();
    std::array<bool, 256> used{};
    for(uint8_t c : img.px)
        used[c] = true;
    for(unsigned i = 0; i < 256; ++i)
    {
        const auto idx = static_cast<uint8_t>(i);
        if(used[i] && !(bmp->getPalette()->get(idx) == pal5.get(idx)))
            throw std::runtime_error("the palette of the BMP differs from PAL5 at the used index " + std::to_string(i)
                                     + " (write the BMP with the PAL5 palette)");
    }
    return img;
}

/// Cut transparent borders, returns the offset of the new image in the old one
std::pair<unsigned, unsigned> trimIndexed(Indexed& img, const ArchivItem_Palette& pal5)
{
    unsigned x0 = img.w, y0 = img.h, x1 = 0, y1 = 0;
    for(unsigned y = 0; y < img.h; ++y)
    {
        for(unsigned x = 0; x < img.w; ++x)
        {
            if(!pal5.isTransparent(img.px[y * img.w + x]))
            {
                x0 = std::min(x0, x);
                y0 = std::min(y0, y);
                x1 = std::max(x1, x + 1);
                y1 = std::max(y1, y + 1);
            }
        }
    }
    if(x0 >= x1 || (x0 == 0 && y0 == 0 && x1 == img.w && y1 == img.h))
        return {0, 0}; // fully transparent images keep their size
    Indexed out;
    out.w = x1 - x0;
    out.h = y1 - y0;
    for(unsigned y = y0; y < y1; ++y)
        out.px.insert(out.px.end(), img.px.begin() + y * img.w + x0, img.px.begin() + y * img.w + x1);
    img = std::move(out);
    return {x0, y0};
}

int16_t toInt16(int v, const char* what)
{
    if(v < std::numeric_limits<int16_t>::min() || v > std::numeric_limits<int16_t>::max())
        throw std::runtime_error(std::string(what) + " " + std::to_string(v) + " out of range");
    return static_cast<int16_t>(v);
}

std::unique_ptr<ArchivItem> makeBitmap(BobType type, const Indexed& img, int nx, int ny,
                                       const ArchivItem_Palette& pal5, const ArchivItem_Palette& opaque)
{
    if(img.w > 0xFFFF || img.h > 0xFFFF)
        throw std::runtime_error("image too large");
    const auto w = static_cast<uint16_t>(img.w), h = static_cast<uint16_t>(img.h);
    std::unique_ptr<ArchivItem_BitmapBase> result;
    int ec = 0;
    switch(type)
    {
        case BobType::BitmapRLE:
        {
            auto bmp = getAllocator().create<baseArchivItem_Bitmap_RLE>(BobType::BitmapRLE);
            ec = bmp->create(w, h, img.px.data(), w, h, TextureFormat::Paletted, &pal5);
            result = std::move(bmp);
            break;
        }
        case BobType::BitmapShadow:
        {
            auto bmp = getAllocator().create<baseArchivItem_Bitmap_Shadow>(BobType::BitmapShadow);
            ec = bmp->create(w, h, img.px.data(), w, h, TextureFormat::Paletted, &pal5);
            result = std::move(bmp);
            break;
        }
        case BobType::Bitmap:
        {
            // Uncompressed bitmaps keep every index, the transparent one too
            auto bmp = getAllocator().create<baseArchivItem_Bitmap_Raw>(BobType::Bitmap);
            ec = bmp->create(w, h, img.px.data(), w, h, TextureFormat::Paletted, &opaque);
            result = std::move(bmp);
            break;
        }
        case BobType::BitmapPlayer:
        {
            auto bmp = getAllocator().create<ArchivItem_Bitmap_Player>(BobType::BitmapPlayer);
            ec = bmp->create(w, h, img.px.data(), w, h, TextureFormat::Paletted, &pal5, 128);
            result = std::move(bmp);
            break;
        }
        default: throw std::runtime_error("not a bitmap type");
    }
    if(ec)
        throw std::runtime_error("cannot create bitmap: " + getErrorString(ec));
    result->setNx(toInt16(nx, "nx"));
    result->setNy(toInt16(ny, "ny"));
    return result;
}

uint16_t getU16(const std::string& s, size_t pos)
{
    return static_cast<uint16_t>(static_cast<uint8_t>(s[pos]) | (static_cast<uint8_t>(s[pos + 1]) << 8));
}
uint32_t getU32(const std::string& s, size_t pos)
{
    return getU16(s, pos) | (static_cast<uint32_t>(getU16(s, pos + 2)) << 16);
}

std::string readFile(const bfs::path& file)
{
    bfs::ifstream in(file, std::ios::binary);
    if(!in)
        throw std::runtime_error("cannot read " + file.string());
    return std::string(std::istreambuf_iterator<char>(in), {});
}

/// Read a PCM wave file (any chunk order, extra chunks ignored) into a wave item with the canonical 44 byte header
/// that libsiedler2 and the game expect
std::unique_ptr<ArchivItem> readWave(const bfs::path& file)
{
    const std::string s = readFile(file);
    if(s.size() < 12 || s.compare(0, 4, "RIFF") != 0 || s.compare(8, 4, "WAVE") != 0)
        throw std::runtime_error("not a RIFF WAVE file");
    std::optional<std::string> fmt, data;
    for(size_t pos = 12; pos + 8 <= s.size();)
    {
        const std::string id = s.substr(pos, 4);
        const uint32_t size = getU32(s, pos + 4);
        if(pos + 8 + size > s.size())
            throw std::runtime_error("chunk '" + id + "' exceeds the file");
        if(id == "fmt ")
            fmt = s.substr(pos + 8, size);
        else if(id == "data")
            data = s.substr(pos + 8, size);
        pos += 8 + size + (size & 1);
    }
    if(!fmt || fmt->size() < 16 || !data)
        throw std::runtime_error("'fmt ' or 'data' chunk missing");
    const uint16_t tag = getU16(*fmt, 0), channels = getU16(*fmt, 2), bits = getU16(*fmt, 14);
    const uint32_t rate = getU32(*fmt, 4);
    if(tag != 1)
        throw std::runtime_error("only PCM waves are supported (format tag " + std::to_string(tag) + ")");
    if(channels == 0 || (bits != 8 && bits != 16) || rate == 0)
        throw std::runtime_error("unsupported wave format: " + std::to_string(channels) + " channels, "
                                 + std::to_string(bits) + " bits, " + std::to_string(rate) + " Hz");
    WAV_Header hdr;
    std::memcpy(hdr.RIFF_ID.data(), "RIFF", 4);
    hdr.fileSize = static_cast<uint32_t>(36 + data->size());
    std::memcpy(hdr.WAVE_ID.data(), "WAVE", 4);
    std::memcpy(hdr.fmt_ID.data(), "fmt ", 4);
    hdr.fmtSize = 16;
    hdr.fmtTag = 1;
    hdr.numChannels = channels;
    hdr.samplesPerSec = rate;
    hdr.frameSize = static_cast<uint16_t>(channels * bits / 8);
    hdr.bytesPerSec = rate * hdr.frameSize;
    hdr.bitsPerSample = bits;
    std::memcpy(hdr.data_ID.data(), "data", 4);
    hdr.dataSize = static_cast<uint32_t>(data->size());
    auto wave = std::make_unique<ArchivItem_Sound_Wave>();
    wave->setHeader(hdr);
    wave->setData(std::vector<uint8_t>(data->begin(), data->end()));
    return wave;
}

std::vector<FileEntry> sortedFolderInfo(const bfs::path& dir)
{
    std::vector<FileEntry> entries = readFolderInfo(dir);
    std::sort(entries.begin(), entries.end(),
              [](const FileEntry& l, const FileEntry& r) { return l.filePath < r.filePath; });
    return entries;
}

bool isBitmapType(BobType t)
{
    return t == BobType::Bitmap || t == BobType::BitmapRLE || t == BobType::BitmapPlayer
           || t == BobType::BitmapShadow;
}

/// One archive of the output
struct Built
{
    Kind kind = Kind::None;
    Archiv items;
    /// Entry came from the source tree (not from a copy rule)
    std::vector<bool> own;
    /// Encoded BOB file
    std::string bob;
    bool hasFolder = false, failed = false;
    unsigned numOwn = 0, numCopied = 0;

    void place(unsigned index, std::unique_ptr<ArchivItem> item, bool isOwn)
    {
        if(index >= items.size())
            items.allocInc(index + 1 - items.size());
        if(own.size() < items.size())
            own.resize(items.size(), false);
        items.set(index, std::move(item));
        own[index] = isOwn;
    }
    void extend(unsigned count)
    {
        if(count > items.size())
            items.allocInc(count - items.size());
        own.resize(items.size(), false);
    }
};

struct CopyRules
{
    /// target archive -> source archive (whole archive copies)
    std::map<std::string, std::string> archive;
    /// target archive -> (source archive, target index, source index)
    std::map<std::string, std::vector<std::tuple<std::string, unsigned, unsigned>>> indices;
};

CopyRules parseCopies(const JsonValue& root)
{
    CopyRules rules;
    for(const JsonValue& c : root.at("copies").array())
    {
        const std::string target = c.getString("target"), source = c.getString("source");
        if(target.empty() || source.empty())
            throw std::runtime_error("copy rule without target or source");
        if(c.getInt("archive") != 0)
        {
            if(!rules.archive.emplace(target, source).second)
                throw std::runtime_error("two archive copies for " + target);
        } else
        {
            for(const JsonValue& p : c.at("pairs").array())
            {
                if(p.array().size() != 2)
                    throw std::runtime_error("copy pair of " + target + " needs two indices");
                rules.indices[target].emplace_back(source, static_cast<unsigned>(p.array()[0].asNumber()),
                                                   static_cast<unsigned>(p.array()[1].asNumber()));
            }
        }
    }
    return rules;
}

class Packer
{
public:
    Packer(const PackOptions& opt, Messages& msg) : opt_(opt), msg_(msg) {}

    int run();

private:
    const PackOptions& opt_;
    Messages& msg_;
    std::unique_ptr<ArchivItem_Palette> pal5_;
    ArchivItem_Palette opaque_;
    std::set<std::string> folders_;
    std::map<std::string, unsigned> counts_;
    CopyRules rules_;
    std::map<std::string, std::unique_ptr<Built>> built_;
    std::set<std::string> resolving_;

    std::unique_ptr<ArchivItem> loadEntry(const FileEntry& e, const std::string& where);
    std::unique_ptr<ArchivItem> loadBitmap(const FileEntry& e, BobType type, bool trim);
    std::unique_ptr<ArchivItem> loadFont(const FileEntry& e, const std::string& where);
    void loadFolder(const std::string& path, Built& b);
    void loadBob(const std::string& path, Built& b);
    Built& resolve(const std::string& path);
    void write(const std::string& path, Built& b);
    bool loadPalette();
};

std::unique_ptr<ArchivItem> Packer::loadBitmap(const FileEntry& e, BobType type, bool trim)
{
    if(!pal5_)
        throw std::runtime_error("bitmaps need PAL5");
    if(e.filePath.extension() != ".bmp" && e.filePath.extension() != ".BMP")
        throw std::runtime_error("bitmaps must be BMP files");
    Indexed img = readIndexedBmp(e.filePath, *pal5_);
    int nx = e.nx, ny = e.ny;
    if(trim)
    {
        const auto [dx, dy] = trimIndexed(img, *pal5_);
        nx -= static_cast<int>(dx);
        ny -= static_cast<int>(dy);
    }
    return makeBitmap(type, img, nx, ny, *pal5_, opaque_);
}

std::unique_ptr<ArchivItem> Packer::loadFont(const FileEntry& e, const std::string& where)
{
    if(!bfs::is_directory(e.filePath))
        throw std::runtime_error("a font must be a folder of glyph BMPs");
    auto font = getAllocator().create<ArchivItem_Font>(BobType::Font);
    font->isUnicode = e.filePath.extension() == ".fonx" || e.filePath.extension() == ".FONX";
    if(e.nx < 0 || e.nx > 255 || e.ny < 0 || e.ny > 255)
        throw std::runtime_error("dx/dy of a font must be 0-255");
    font->setDx(static_cast<uint8_t>(e.nx));
    font->setDy(static_cast<uint8_t>(e.ny));
    font->alloc(256);
    for(const FileEntry& g : sortedFolderInfo(e.filePath))
    {
        const std::string gWhere = where + "/" + g.filePath.filename().string();
        if(!isBitmapType(g.bobtype) || g.nr < 0)
            throw std::runtime_error(gWhere + ": glyphs must be BMPs named <code>[.type][.nx..][.ny..].bmp");
        if(!font->isUnicode && g.nr > 255)
            throw std::runtime_error(gWhere + ": glyph code above 255 needs a .fonx font");
        if(static_cast<unsigned>(g.nr) >= font->size())
            font->allocInc(g.nr + 1 - font->size());
        if(font->get(g.nr))
            throw std::runtime_error(gWhere + ": glyph " + std::to_string(g.nr) + " given twice");
        font->set(g.nr, loadBitmap(g, g.bobtype, false));
    }
    return font;
}

std::unique_ptr<ArchivItem> Packer::loadEntry(const FileEntry& e, const std::string& where)
{
    switch(e.bobtype)
    {
        case BobType::Bitmap:
        case BobType::BitmapRLE:
        case BobType::BitmapPlayer:
        case BobType::BitmapShadow:
            return loadBitmap(e, e.bobtype, opt_.trim && e.bobtype != BobType::Bitmap);
        case BobType::Palette:
        {
            Archiv tmp;
            if(int ec = libsiedler2::load(e.filePath, tmp))
                throw std::runtime_error("cannot read palette: " + getErrorString(ec));
            if(!tmp.get(0) || tmp.get(0)->getBobType() != BobType::Palette)
                throw std::runtime_error("no palette in the file");
            return tmp.release(0);
        }
        case BobType::Sound:
        {
            std::string ext = e.filePath.extension().string();
            std::transform(ext.begin(), ext.end(), ext.begin(), [](unsigned char c) { return std::tolower(c); });
            if(ext == ".wav")
                return readWave(e.filePath);
            Archiv tmp;
            if(int ec = libsiedler2::load(e.filePath, tmp))
                throw std::runtime_error("cannot read sound: " + getErrorString(ec));
            if(!tmp.get(0) || tmp.get(0)->getBobType() != BobType::Sound)
                throw std::runtime_error("no sound in the file");
            return tmp.release(0);
        }
        case BobType::Font: return loadFont(e, where);
        default: throw std::runtime_error("unsupported entry type");
    }
}

void Packer::loadFolder(const std::string& path, Built& b)
{
    std::vector<FileEntry> entries;
    try
    {
        entries = sortedFolderInfo(opt_.src / path);
    } catch(const std::exception& e)
    {
        msg_.error(path, e.what());
        b.failed = true;
        return;
    }
    for(const FileEntry& e : entries)
    {
        const std::string where = path + " " + e.filePath.filename().string();
        try
        {
            if(e.bobtype == BobType::Unset)
            {
                msg_.warn(where, "ignored (unknown file type)");
                continue;
            }
            if(e.bobtype == BobType::PaletteAnim)
            {
                // Palette animations: one file with the archive indices (libsiedler2 text format)
                Archiv tmp;
                if(int ec = libsiedler2::load(e.filePath, tmp))
                    throw std::runtime_error("cannot read palette animations: " + getErrorString(ec));
                for(unsigned i = 0; i < tmp.size(); ++i)
                {
                    if(!tmp.get(i))
                        continue;
                    if(b.items.get(i))
                        throw std::runtime_error("index " + std::to_string(i) + " given twice");
                    b.place(i, tmp.release(i), true);
                }
                continue;
            }
            if(e.nr < 0)
            {
                if(isBitmapType(e.bobtype))
                    throw std::runtime_error("the file name needs an index (<index>.<type>...)");
                msg_.warn(where, "ignored (no index)");
                continue;
            }
            if(b.items.get(e.nr))
                throw std::runtime_error("index " + std::to_string(e.nr) + " given twice");
            if(e.bobtype == BobType::None)
            {
                b.extend(e.nr + 1); // explicit empty entry
                continue;
            }
            auto item = loadEntry(e, where);
            item->setName(e.name); // kept in DAT/IDX files
            b.place(e.nr, std::move(item), true);
        } catch(const std::exception& ex)
        {
            msg_.error(where, ex.what());
            b.failed = true;
        }
    }
}

void Packer::loadBob(const std::string& path, Built& b)
{
    const bfs::path dir = opt_.src / path;
    std::array<int, bobNumBodies> bodyIdx;
    bodyIdx.fill(-1);
    std::map<unsigned, unsigned> overlayIdx; // overlay number -> index in b.items
    auto fail = [&](const std::string& where, const std::string& m) {
        msg_.error(path + " " + where, m);
        b.failed = true;
    };
    auto readImage = [&](const FileEntry& e) {
        if(e.bobtype != BobType::Bitmap && e.bobtype != BobType::BitmapPlayer)
            throw std::runtime_error("BOB images must be player bitmaps (.bmp)");
        const Indexed img = readIndexedBmp(e.filePath, *pal5_);
        if(img.w != bobImageWidth)
            throw std::runtime_error("width " + std::to_string(img.w) + ", BOB images must be "
                                     + std::to_string(bobImageWidth) + " px wide (nx is always "
                                     + std::to_string(bobImageNx) + ")");
        return makeBitmap(BobType::BitmapPlayer, img, bobImageNx, e.ny, *pal5_, opaque_);
    };

    static const std::regex bodyName("f([01])_d([0-5])_s([0-7])");
    if(!bfs::is_directory(dir / "body"))
        fail("body", "folder missing");
    else
    {
        for(const FileEntry& e : sortedFolderInfo(dir / "body"))
        {
            const std::string where = "body/" + e.filePath.filename().string();
            std::smatch m;
            if(!std::regex_match(e.name, m, bodyName))
            {
                fail(where, "body images are named f<fat 0-1>_d<dir 0-5>_s<step 0-7>.ny<..>.bmp");
                continue;
            }
            const unsigned idx = (std::stoi(m[1].str()) * 6 + std::stoi(m[2].str())) * 8 + std::stoi(m[3].str());
            if(bodyIdx[idx] >= 0)
            {
                fail(where, "body given twice");
                continue;
            }
            try
            {
                bodyIdx[idx] = static_cast<int>(b.items.size());
                b.place(b.items.size(), readImage(e), true);
            } catch(const std::exception& ex)
            {
                fail(where, ex.what());
            }
        }
        for(unsigned i = 0; i < bobNumBodies; ++i)
        {
            if(bodyIdx[i] < 0)
                fail("body", "f" + std::to_string(i / 48) + "_d" + std::to_string(i / 8 % 6) + "_s"
                               + std::to_string(i % 8) + " missing");
        }
    }
    if(!bfs::is_directory(dir / "overlay"))
        fail("overlay", "folder missing");
    else
    {
        for(const FileEntry& e : sortedFolderInfo(dir / "overlay"))
        {
            const std::string where = "overlay/" + e.filePath.filename().string();
            if(e.nr < 0)
            {
                fail(where, "overlay images are named <number>.ny<..>.bmp");
                continue;
            }
            if(overlayIdx.count(e.nr))
            {
                fail(where, "overlay given twice");
                continue;
            }
            try
            {
                overlayIdx[e.nr] = static_cast<unsigned>(b.items.size());
                b.place(b.items.size(), readImage(e), true);
            } catch(const std::exception& ex)
            {
                fail(where, ex.what());
            }
        }
    }
    std::vector<ArchivItem_Bob::OverlayData> links;
    if(!bfs::is_regular_file(dir / "links.txt"))
        fail("links.txt", "missing");
    else
    {
        try
        {
            bfs::ifstream in(dir / "links.txt");
            const auto map = ArchivItem_Bob::readLinks(in);
            const unsigned num = map.empty() ? 0 : map.rbegin()->first + 1u;
            for(unsigned i = 0; i < num; ++i)
            {
                const auto it = map.find(i);
                if(it == map.end())
                    throw std::runtime_error("link " + std::to_string(i) + " missing");
                links.push_back(it->second);
            }
        } catch(const std::exception& ex)
        {
            fail("links.txt", ex.what());
        }
    }
    if(b.failed)
        return;
    BobContent content;
    for(unsigned i = 0; i < bobNumBodies; ++i)
        content.bodies[i] = dynamic_cast<const ArchivItem_Bitmap_Player*>(b.items.get(bodyIdx[i]));
    const unsigned numOverlays = overlayIdx.empty() ? 0 : overlayIdx.rbegin()->first + 1u;
    content.overlays.resize(numOverlays, nullptr);
    for(const auto& [nr, idx] : overlayIdx)
        content.overlays[nr] = dynamic_cast<const ArchivItem_Bitmap_Player*>(b.items.get(idx));
    content.links = std::move(links);
    try
    {
        b.bob = encodeBob(content, *pal5_);
    } catch(const std::exception& ex)
    {
        fail("", ex.what());
    }
}

Built& Packer::resolve(const std::string& path)
{
    if(const auto it = built_.find(path); it != built_.end())
        return *it->second;
    if(!resolving_.insert(path).second)
        throw std::runtime_error("copy rules form a cycle at " + path);
    auto b = std::make_unique<Built>();
    b->kind = kindOf(path);
    b->hasFolder = folders_.count(path) > 0;
    if(b->hasFolder)
    {
        if(b->kind == Kind::Bob)
            loadBob(path, *b);
        else
            loadFolder(path, *b);
        b->numOwn = static_cast<unsigned>(std::count(b->own.begin(), b->own.end(), true));
        if(b->kind == Kind::Bob)
            b->numOwn = b->bob.empty() ? 0 : 1;
    }

    // Whole archive copy: fills entries without an own item
    if(const auto it = rules_.archive.find(path); it != rules_.archive.end())
    {
        Built& src = resolve(it->second);
        if((src.kind == Kind::Bob) != (b->kind == Kind::Bob))
            msg_.error(path, "cannot copy from " + it->second + " (BOB and other archives do not mix)");
        else if(src.failed)
        {
            msg_.error(path, "source " + it->second + " has errors");
            b->failed = true;
        } else if(b->kind == Kind::Bob)
        {
            if(b->hasFolder)
                msg_.error(path, "a BOB file cannot have an own folder and an archive copy");
            else
            {
                b->bob = src.bob;
                b->numCopied = 1;
            }
        } else
        {
            if(src.items.empty())
                msg_.warn(path, "source " + it->second + " of the archive copy has no entries");
            b->extend(static_cast<unsigned>(src.items.size()));
            for(unsigned i = 0; i < src.items.size(); ++i)
            {
                if(src.items.get(i) && !b->items.get(i))
                {
                    b->place(i, libsiedler2::clone(src.items.get(i)), false);
                    ++b->numCopied;
                }
            }
        }
    }

    // Index copies (ranges, tables): before own items
    if(const auto it = rules_.indices.find(path); it != rules_.indices.end())
    {
        if(b->kind == Kind::Bob)
            msg_.error(path, "index copies are not supported for BOB files");
        else
        {
            // Copies inside one archive read the state before any of its index copies
            std::optional<Archiv> self;
            unsigned overridden = 0, missing = 0;
            for(const auto& [source, target, sourceIdx] : it->second)
            {
                const Archiv* src = nullptr;
                if(source == path)
                {
                    if(!self)
                        self = b->items;
                    src = &*self;
                } else
                {
                    Built& s = resolve(source);
                    if(s.failed)
                        b->failed = true;
                    src = &s.items;
                }
                const ArchivItem* item = src->get(sourceIdx);
                if(!item)
                {
                    if(++missing <= 5 || opt_.verbose)
                        msg_.warn(path + " #" + std::to_string(target),
                                  "copy source " + source + " #" + std::to_string(sourceIdx) + " is empty");
                    continue;
                }
                if(target < b->own.size() && b->own[target])
                {
                    ++overridden;
                    --b->numOwn;
                }
                if(!b->items.get(target) || (target < b->own.size() && b->own[target]))
                    ++b->numCopied;
                b->place(target, libsiedler2::clone(item), false);
            }
            if(missing > 5 && !opt_.verbose)
                msg_.warn(path, std::to_string(missing - 5) + " more empty copy sources");
            if(overridden)
                msg_.warn(path, std::to_string(overridden)
                                  + " own entries replaced by index copies (index copies take precedence)");
        }
    }

    if(b->kind != Kind::Bob)
    {
        if(const auto it = counts_.find(path); it != counts_.end())
            b->extend(it->second);
    }
    resolving_.erase(path);
    return *built_.emplace(path, std::move(b)).first->second;
}

void Packer::write(const std::string& path, Built& b)
{
    const bfs::path file = opt_.out / path;
    bfs::create_directories(file.parent_path());
    switch(b.kind)
    {
        case Kind::Lst: writeLst(file, b.items, *pal5_); break;
        case Kind::Dat: writeDatIdx(file, b.items, *pal5_); break;
        case Kind::Bbm:
        {
            for(unsigned i = 0; i < b.items.size(); ++i)
            {
                if(!b.items.get(i) || b.items.get(i)->getBobType() != BobType::Palette)
                    throw std::runtime_error("entry " + std::to_string(i)
                                             + ": a BBM holds palettes only, without gaps");
            }
            if(int ec = loader::writeBBM(file, b.items))
                throw std::runtime_error("cannot write: " + getErrorString(ec));
            break;
        }
        case Kind::Lbm:
        {
            if(!b.items.get(0) || b.items.get(0)->getBobType() != BobType::Bitmap)
                throw std::runtime_error("entry 0 of an LBM must be an uncompressed bitmap (0000.bmp)");
            // The loader treats every color cycle with a rate as active and moving up (as S2 does)
            for(unsigned i = 1; i < b.items.size(); ++i)
            {
                if(!b.items.get(i))
                {
                    auto anim = getAllocator().create<ArchivItem_PaletteAnimation>(BobType::PaletteAnim);
                    anim->isActive = false;
                    anim->rate = 0;
                    b.items.set(i, std::move(anim));
                    continue;
                }
                auto* anim = dynamic_cast<ArchivItem_PaletteAnimation*>(b.items.get(i));
                if(!anim)
                    throw std::runtime_error("entry " + std::to_string(i) + ": an LBM holds palette animations "
                                             + "after the image");
                const std::string where = path + " #" + std::to_string(i);
                if(anim->isActive && anim->rate == 0)
                    throw std::runtime_error("entry " + std::to_string(i) + ": an active color cycle needs a rate");
                if(!anim->isActive && anim->rate != 0)
                {
                    msg_.warn(where, "inactive color cycle written with rate 0 (a rate makes it active)");
                    anim->rate = 0;
                }
                if(anim->isActive && !anim->moveUp)
                    msg_.warn(where, "active color cycles always move up when loaded ('backwards' is ignored)");
            }
            if(int ec = loader::writeLBM(file, b.items, nullptr))
                throw std::runtime_error("cannot write: " + getErrorString(ec));
            break;
        }
        case Kind::Bob:
        {
            bfs::ofstream f(file, std::ios::binary);
            f.write(b.bob.data(), static_cast<std::streamsize>(b.bob.size()));
            if(!f)
                throw std::runtime_error("cannot write " + file.string());
            break;
        }
        case Kind::None: break;
    }
}

bool Packer::loadPalette()
{
    if(!bfs::is_directory(opt_.src / pal5Path))
    {
        msg_.error(pal5Path, "missing: the packer needs PAL5 (e.g. " + std::string(pal5Path) + "/0000.palette.act)");
        return false;
    }
    Built b;
    loadFolder(pal5Path, b);
    const auto* pal = dynamic_cast<const ArchivItem_Palette*>(b.items.get(0));
    if(!pal)
    {
        msg_.error(pal5Path, "no palette at index 0");
        return false;
    }
    pal5_ = std::make_unique<ArchivItem_Palette>(*pal);
    if(!pal5_->hasTransparency())
        msg_.warn(pal5Path, "no transparent color (255, 0, 143): index 0 is used as transparent");
    uint8_t white;
    if(!pal5_->lookup(ColorRGB(255, 255, 255), white))
    {
        msg_.error(pal5Path, "no white (255, 255, 255): libsiedler2 decodes shadow bitmaps with it");
        return false;
    }
    opaque_ = *pal5_;
    opaque_.removeTransparency();
    return true;
}

int Packer::run()
{
    msg_.info("pack: " + opt_.src.string() + " -> " + opt_.out.string());
    if(!bfs::is_directory(opt_.src))
    {
        msg_.error(opt_.src.string(), "source folder missing");
        return 1;
    }
    if(!loadPalette())
        return 1;

    // Copy rules and entry counts
    try
    {
        std::optional<Inventory> inv;
        if(!opt_.inventory.empty())
        {
            inv = readInventoryJson(opt_.inventory);
            for(const ArchiveInfo& a : inv->archives)
            {
                if(a.kind != "bob")
                    counts_[a.path] = a.count;
            }
        }
        if(!opt_.roles.empty())
        {
            if(!inv)
                throw std::runtime_error("--roles needs --inventory");
            std::ostringstream json;
            writeExpandedCopies(*inv, readRoles(opt_.roles), json);
            rules_ = parseCopies(parseJson(json.str(), "copy rules of " + opt_.roles.string()));
        } else
        {
            bfs::path copies = opt_.copies;
            if(copies.empty() && bfs::is_regular_file(opt_.src / "copies.json"))
                copies = opt_.src / "copies.json";
            if(!copies.empty())
                rules_ = parseCopies(parseJsonFile(copies));
        }
    } catch(const std::exception& e)
    {
        msg_.error("copy rules", e.what());
        return 1;
    }

    // Archive folders of the source tree
    for(bfs::recursive_directory_iterator it(opt_.src), end; it != end; ++it)
    {
        if(!bfs::is_directory(it->status()))
            continue;
        const std::string rel = it->path().lexically_relative(opt_.src).generic_string();
        if(kindOf(rel) != Kind::None)
        {
            folders_.insert(rel);
            it.disable_recursion_pending();
        }
    }

    std::set<std::string> targets = folders_;
    for(const auto& [target, source] : rules_.archive)
        targets.insert(target);
    for(const auto& [target, pairs] : rules_.indices)
        targets.insert(target);

    unsigned written = 0, numOwn = 0, numCopied = 0;
    for(const std::string& path : targets)
    {
        try
        {
            Built& b = resolve(path);
            if(b.failed)
            {
                msg_.error(path, "not written");
                continue;
            }
            write(path, b);
            ++written;
            numOwn += b.numOwn;
            numCopied += b.numCopied;
            if(b.kind == Kind::Bob)
                msg_.info("  " + path + ": " + std::to_string(b.bob.size()) + " bytes"
                          + (b.numCopied ? " (copy)" : ""));
            else
                msg_.info("  " + path + ": " + std::to_string(b.items.size()) + " entries, "
                          + std::to_string(b.numOwn) + " own, " + std::to_string(b.numCopied) + " copied");
        } catch(const std::exception& e)
        {
            msg_.error(path, e.what());
        }
    }

    if(bfs::is_regular_file(opt_.src / freeMarker))
    {
        bfs::create_directories(opt_.out);
        bfs::copy_file(opt_.src / freeMarker, opt_.out / freeMarker, bfs::copy_options::overwrite_existing);
    }

    msg_.finish();
    msg_.info("pack: " + std::to_string(written) + " archives, " + std::to_string(numOwn + numCopied) + " items ("
              + std::to_string(numOwn) + " own, " + std::to_string(numCopied) + " copied), "
              + std::to_string(msg_.errors()) + " errors, " + std::to_string(msg_.warnings()) + " warnings");
    return msg_.errors() ? 1 : 0;
}
} // namespace

int runPack(const PackOptions& options, std::ostream& out)
{
    Messages msg(out, options.verbose);
    Packer packer(options, msg);
    return packer.run();
}

} // namespace weiler::datatool
