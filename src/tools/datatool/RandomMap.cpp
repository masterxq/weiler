// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "RandomMap.h"
#include "DataPaths.h"
#include "mapGenerator/RandomMap.h"
#include "gameData/MaxPlayers.h"
#include "gameData/WorldDescription.h"
#include "lua/GameDataLoader.h"
#include <libsiedler2/Archiv.h>
#include <libsiedler2/ArchivItem_Map.h>
#include <libsiedler2/ArchivItem_Map_Header.h>
#include <libsiedler2/ErrorCodes.h>
#include <libsiedler2/libsiedler2.h>
#include <boost/filesystem.hpp>
#include <memory>
#include <ostream>

namespace bfs = boost::filesystem;

namespace weiler::datatool {

int runRandomMap(const RandomMapOptions& opt, std::ostream& out)
{
    using namespace rttr::mapGenerator;
    if(opt.out.empty())
    {
        out << "randommap: no output file" << std::endl;
        return 2;
    }
    const bfs::path rttr = bfs::absolute(opt.rttr.empty() ? DataPaths::detect().appData / "RTTR" : opt.rttr);
    WorldDescription worldDesc;
    GameDataLoader loader(worldDesc, rttr / "gamedata" / "world");
    if(!loader.load())
    {
        out << "randommap: cannot load the world description from " << (rttr / "gamedata" / "world") << std::endl;
        return 1;
    }
    if(opt.landscape >= worldDesc.landscapes.size())
    {
        out << "randommap: no landscape " << opt.landscape << std::endl;
        return 2;
    }

    MapSettings settings;
    settings.name = opt.name;
    settings.author = opt.author;
    settings.numPlayers = opt.players;
    settings.size = MapExtent::all(opt.size);
    settings.type = DescIdx<LandscapeDesc>(opt.landscape);
    settings.makeValid();
    if(settings.numPlayers != opt.players || settings.size != MapExtent::all(opt.size))
    {
        out << "randommap: " << opt.players << " players on " << opt.size
            << "x" << opt.size << " not possible (even sizes from 16, 1-" << MAX_PLAYERS << " players)" << std::endl;
        return 2;
    }

    RandomUtility rnd(opt.seed);
    const Map map = generateRandomMap(rnd, worldDesc, settings);
    libsiedler2::Archiv generated = map.createArchiv();
    // The generator names every map "Random": copy it with the wanted name and author in the header
    const auto* genMap = dynamic_cast<const libsiedler2::ArchivItem_Map*>(generated.get(0));
    if(!genMap)
    {
        out << "randommap: the generator created no map" << std::endl;
        return 1;
    }
    std::unique_ptr<libsiedler2::ArchivItem_Map_Header> header(genMap->getHeader().clone());
    header->setName(opt.name);
    header->setAuthor(opt.author);
    auto named = std::make_unique<libsiedler2::ArchivItem_Map>();
    named->init(std::move(header));
    for(unsigned i = 0; i < libsiedler2::ArchivItem_Map::NUM_SWD_LAYERS; ++i)
    {
        const auto layer = static_cast<libsiedler2::MapLayer>(i);
        if(genMap->hasLayer(layer))
            named->getLayer(layer) = genMap->getLayer(layer);
    }
    libsiedler2::Archiv archive;
    archive.push(std::move(named));

    if(opt.out.has_parent_path())
        bfs::create_directories(opt.out.parent_path());
    if(const int rc = libsiedler2::write(opt.out, archive))
    {
        out << "randommap: cannot write " << opt.out << ": " << libsiedler2::getErrorString(rc) << std::endl;
        return 1;
    }
    out << "randommap: " << opt.out.filename().string() << " \"" << opt.name << "\" " << opt.size << "x" << opt.size
        << ", " << opt.players << " players, seed " << opt.seed << ", HQs";
    for(const MapPoint& pt : map.hqPositions)
        out << " (" << pt.x << "," << pt.y << ")";
    out << std::endl;
    return 0;
}

} // namespace weiler::datatool
