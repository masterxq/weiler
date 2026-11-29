// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "MapWrite.h"
#include "DataPaths.h"
#include "Json.h"
#include "gameData/LandscapeDesc.h"
#include "gameData/MaxPlayers.h"
#include "gameData/TerrainDesc.h"
#include "gameData/WorldDescription.h"
#include "lua/GameDataLoader.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_Map.h>
#include <libsiedler2/ArchivItem_Map_Header.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/archives.h>
#include <libsiedler2/libsiedler2.h>
#include <libsiedler2/prototypen.h>
#include <s25util/utf8.h>
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <array>
#include <iterator>
#include <memory>
#include <ostream>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace bfs = boost::filesystem;
using libsiedler2::MapLayer;

namespace weiler::datatool {
namespace {

struct LayerFile
{
    const char* name;
    MapLayer layer;
};
// Layers written by mapgen.py; all other layers of the format stay 0 (the game computes them)
constexpr std::array<LayerFile, 7> LAYER_FILES = {{{"z", MapLayer::Altitude},
                                                   {"t1", MapLayer::Terrain1},
                                                   {"t2", MapLayer::Terrain2},
                                                   {"objinfo", MapLayer::ObjectIndex},
                                                   {"objtype", MapLayer::ObjectType},
                                                   {"animal", MapLayer::Animals},
                                                   {"res", MapLayer::Resources}}};
// Maximum length of the title and the author in the header (20 and 20 bytes with the terminating zero; a longer
// title would overwrite the size fields, see ArchivItem_Map_Header::write)
constexpr size_t MAX_TEXT = 19;

/// UTF-8 -> Windows-1252 as stored in the header (Weiler shows it with s25util::ansiToUTF8). Only Latin-1 letters.
std::string toAnsi(const std::string& utf8, const std::string& what)
{
    if(!s25util::isValidUTF8(utf8))
        throw std::runtime_error(what + " is not valid UTF-8");
    std::string out;
    for(const char32_t c : s25util::utf8to32(utf8))
    {
        if(c >= 0x100 || (c >= 0x80 && c < 0xA0))
            throw std::runtime_error(what + " has a character outside of Latin-1: " + utf8);
        out += static_cast<char>(c);
    }
    if(out.size() > MAX_TEXT)
        throw std::runtime_error(what + " is longer than " + std::to_string(MAX_TEXT) + " characters: " + utf8);
    return out;
}

std::vector<uint8_t> readLayer(const bfs::path& file, size_t size)
{
    bfs::ifstream in(file, std::ios::binary);
    if(!in)
        throw std::runtime_error("cannot read " + file.string());
    std::vector<uint8_t> data((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    if(data.size() != size)
        throw std::runtime_error(file.filename().string() + ": " + std::to_string(data.size()) + " bytes, expected "
                                 + std::to_string(size));
    return data;
}

bool isKnownObject(uint8_t type)
{
    // Trees, nature objects, granite (MapLoader::placeObjects); headquarters are set from meta.json only
    return type == 0 || type == 0xC4 || type == 0xC5 || type == 0xC6 || type == 0xC8 || type == 0xC9 || type == 0xCC
           || type == 0xCD;
}

} // namespace

int runMapWrite(const MapWriteOptions& opt, std::ostream& out)
{
    if(opt.layers.empty() || opt.out.empty())
    {
        out << "map: layer folder and output file needed" << std::endl;
        return 2;
    }
    const JsonValue meta = parseJsonFile(opt.layers / "meta.json");
    const long width = meta.getInt("width"), height = meta.getInt("height");
    if(width < 16 || width > 1024 || width != height || width % 2)
    {
        out << "map: only square maps with an even size from 16 (harbor bits of the format, see PLAN 1.3), got "
            << width << "x" << height << std::endl;
        return 1;
    }
    const std::string title = meta.getString("title");
    const std::string titleAnsi = toAnsi(title, "title");
    const std::string authorAnsi = toAnsi(meta.getString("author", "Weiler"), "author");
    if(titleAnsi.empty())
        throw std::runtime_error("empty title");
    const long gfxSet = meta.getInt("gfxset", 0);
    const long numPlayers = meta.getInt("players");
    std::vector<std::pair<unsigned, unsigned>> hqs;
    for(const JsonValue& p : meta.at("hqs").array())
    {
        if(p.array().size() != 2)
            throw std::runtime_error("hqs: [x, y] pairs expected");
        hqs.emplace_back(static_cast<unsigned>(p.array()[0].asNumber()), static_cast<unsigned>(p.array()[1].asNumber()));
    }
    if(numPlayers < 1 || numPlayers > static_cast<long>(libsiedler2::ArchivItem_Map_Header::maxPlayers)
       || hqs.size() != static_cast<size_t>(numPlayers))
    {
        out << "map: " << numPlayers << " players with " << hqs.size() << " headquarters (1-"
            << libsiedler2::ArchivItem_Map_Header::maxPlayers << " needed)" << std::endl;
        return 1;
    }

    // Terrain ids of the landscape (world description, as MapLoader::getTerrainFromS2)
    const bfs::path rttr = bfs::absolute(opt.rttr.empty() ? DataPaths::detect().appData / "RTTR" : opt.rttr);
    WorldDescription worldDesc;
    GameDataLoader loader(worldDesc, rttr / "gamedata" / "world");
    if(!loader.load())
    {
        out << "map: cannot load the world description from " << (rttr / "gamedata" / "world") << std::endl;
        return 1;
    }
    const DescIdx<LandscapeDesc> landscape =
      worldDesc.landscapes.find([gfxSet](const LandscapeDesc& l) { return l.s2Id == gfxSet; });
    if(!landscape)
    {
        out << "map: no landscape with gfxset " << gfxSet << std::endl;
        return 1;
    }
    std::set<uint8_t> terrainIds;
    for(const auto& t : worldDesc.terrain)
    {
        if(t.landscape == landscape && t.s2Id != 0xFF)
            terrainIds.insert(t.s2Id);
    }

    const size_t numNodes = static_cast<size_t>(width) * static_cast<size_t>(height);
    auto header = std::make_unique<libsiedler2::ArchivItem_Map_Header>();
    header->setName(titleAnsi);
    header->setAuthor(authorAnsi);
    header->setWidth(static_cast<uint16_t>(width));
    header->setHeight(static_cast<uint16_t>(height));
    header->setGfxSet(static_cast<uint8_t>(gfxSet));
    header->setNumPlayers(static_cast<uint8_t>(numPlayers));
    // The header holds the headquarters as well (only 7 players fit)
    for(unsigned p = 0; p < hqs.size(); ++p)
        header->setPlayerHQ(p, static_cast<uint16_t>(hqs[p].first), static_cast<uint16_t>(hqs[p].second));
    auto map = std::make_unique<libsiedler2::ArchivItem_Map>();
    map->init(std::move(header));
    for(const LayerFile& lf : LAYER_FILES)
        map->getLayer(lf.layer) = readLayer(opt.layers / (std::string(lf.name) + ".bin"), numNodes);

    unsigned harbors = 0;
    unsigned errors = 0;
    const auto error = [&](const std::string& msg) {
        if(errors++ < 20)
            out << "map: " << msg << std::endl;
    };
    const auto& t1 = map->getLayer(MapLayer::Terrain1);
    const auto& t2 = map->getLayer(MapLayer::Terrain2);
    auto& objType = map->getLayer(MapLayer::ObjectType);
    auto& objInfo = map->getLayer(MapLayer::ObjectIndex);
    const auto& animals = map->getLayer(MapLayer::Animals);
    for(size_t i = 0; i < numNodes; ++i)
    {
        const std::string at = "(" + std::to_string(i % width) + "," + std::to_string(i / width) + ")";
        // The harbor bit is only read from the first triangle (MapLoader::initNodes); bit 7 is not used
        if(t2[i] & libsiedler2::HARBOR_MASK)
            error("harbor bit in the second triangle at " + at);
        if((t1[i] | t2[i]) & 0x80)
            error("unknown terrain bit at " + at);
        if(t1[i] & libsiedler2::HARBOR_MASK)
            ++harbors;
        for(const uint8_t t : {t1[i], t2[i]})
        {
            if(!terrainIds.count(t & 0x3F))
                error("terrain " + std::to_string(t & 0x3F) + " is not part of the landscape at " + at);
        }
        if(!isKnownObject(objType[i]))
            error("unknown object type " + std::to_string(objType[i]) + " at " + at);
        if(animals[i] > static_cast<uint8_t>(libsiedler2::Animal::Sheep))
            error("unknown animal " + std::to_string(animals[i]) + " at " + at);
    }
    std::set<std::pair<unsigned, unsigned>> seen;
    for(unsigned p = 0; p < hqs.size(); ++p)
    {
        const auto [x, y] = hqs[p];
        if(x >= static_cast<unsigned>(width) || y >= static_cast<unsigned>(height) || !seen.insert(hqs[p]).second)
        {
            error("headquarters " + std::to_string(p) + " outside of the map or twice");
            continue;
        }
        const size_t i = y * static_cast<size_t>(width) + x;
        if(objType[i] != 0)
            error("object at the headquarters " + std::to_string(p));
        objType[i] = libsiedler2::OT_HeadquarterMask;
        objInfo[i] = static_cast<uint8_t>(p);
    }
    if(errors)
    {
        out << "map: " << opt.layers.string() << ": " << errors << " errors, nothing written" << std::endl;
        return 1;
    }

    if(opt.out.has_parent_path())
        bfs::create_directories(opt.out.parent_path());
    libsiedler2::Archiv archive;
    archive.push(std::move(map));
    if(const int rc = libsiedler2::write(opt.out, archive))
    {
        out << "map: cannot write " << opt.out << ": " << libsiedler2::getErrorString(rc) << std::endl;
        return 1;
    }

    // Read back: header and every layer as written
    libsiedler2::Archiv check;
    const auto* written = dynamic_cast<const libsiedler2::ArchivItem_Map*>(archive.get(0));
    if(libsiedler2::loader::loadMAP(opt.out, check) != 0 || !check.get(0))
    {
        out << "map: " << opt.out << " cannot be read back" << std::endl;
        return 1;
    }
    const auto* read = dynamic_cast<const libsiedler2::ArchivItem_Map*>(check.get(0));
    bool same = read && read->getHeader().getName() == titleAnsi && read->getHeader().getWidth() == width
                && read->getHeader().getHeight() == height && read->getHeader().getNumPlayers() == numPlayers
                && read->getHeader().getGfxSet() == gfxSet;
    for(unsigned l = 0; same && l < libsiedler2::ArchivItem_Map::NUM_SWD_LAYERS; ++l)
        same = read->getLayer(static_cast<MapLayer>(l)) == written->getLayer(static_cast<MapLayer>(l));
    for(unsigned p = 0; same && p < hqs.size(); ++p)
    {
        uint16_t x, y;
        read->getHeader().getPlayerHQ(p, x, y);
        same = x == hqs[p].first && y == hqs[p].second;
    }
    if(!same)
    {
        out << "map: " << opt.out << " differs after reading it back" << std::endl;
        return 1;
    }
    out << "map: " << opt.out.filename().string() << " \"" << title << "\" " << width << "x" << height << ", "
        << numPlayers << " players, " << harbors << " harbors" << std::endl;
    return 0;
}

} // namespace weiler::datatool
