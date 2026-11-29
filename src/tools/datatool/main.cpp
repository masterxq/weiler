// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

// weiler-datatool: tools for the free game world (structure inventory of a game data folder, coverage check,
// packer of the source tree into the original formats). Not installed; used by the build and by developers.

#include "Check.h"
#include "Compare.h"
#include "Inventory.h"
#include "MapWrite.h"
#include "NamesPo.h"
#include "Pack.h"
#include "RandomMap.h"
#include "Roles.h"
#include "SelfTest.h"
#include <boost/filesystem.hpp>
#include <boost/filesystem/fstream.hpp>
#include <boost/program_options.hpp>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace bfs = boost::filesystem;
namespace po = boost::program_options;
using namespace weiler::datatool;

namespace {
void usage(std::ostream& out)
{
    out << "Usage: weiler-datatool <command> [options]\n"
           "Commands:\n"
           "  inventory <S2> [-o file]   Structure inventory (JSON) of a game data folder\n"
           "  check [<S2>] [--inventory file] [--roles file] [--rttr dir] [--free]\n"
           "                             Check a game data folder against the rules of the loader and the\n"
           "                             reference inventory; with --roles also the role map\n"
           "  copies --inventory file --roles file [-o file]\n"
           "                             Copy rules of the role map expanded to index pairs (JSON)\n"
           "  pack <src> <out> [--inventory file] [--roles file | --copies file] [--no-trim]\n"
           "                             Build the archives (LST, DAT/IDX, BBM, LBM, BOB) from a source tree\n"
           "                             (data/free/reference/FORMAT.md)\n"
           "  randommap <out.WLD> [--seed n] [--players n] [--size n] [--name text] [--rttr dir]\n"
           "                             Random map from the map generator of the core (square, reproducible)\n"
           "  map <layers> <out.WLD> [--rttr dir]\n"
           "                             Write a map from the layer folder of tools/freedata/mapgen.py (square)\n"
           "  names <names.tsv> [--po file]\n"
           "                             Check the names of a game world; write them as translation of the core\n"
           "  compare --orig <S2> --free <S2> --out dir [--top n] [--min-size n] [--baseline]\n"
           "                             Local safeguard: similarity of every free bitmap to the original at the\n"
           "                             same index, ranked report and contact sheets (never in a git work tree)\n"
           "  selftest [--work dir] [--keep] [--original <S2>]\n"
           "                             Pack synthetic data in all formats and compare after loading\n"
           "Run 'weiler-datatool <command> --help' for the options of a command.\n";
}

/// Parse the options of a sub command, returns false (and sets rc) if the program should end
bool parseOptions(const std::vector<std::string>& args, const po::options_description& desc,
                  const po::positional_options_description& pos, po::variables_map& vm, int& rc)
{
    try
    {
        po::store(po::command_line_parser(args).options(desc).positional(pos).run(), vm);
        po::notify(vm);
    } catch(const std::exception& e)
    {
        std::cerr << e.what() << "\n" << desc << std::endl;
        rc = 2;
        return false;
    }
    if(vm.count("help"))
    {
        std::cout << desc << std::endl;
        rc = 0;
        return false;
    }
    return true;
}

int cmdInventory(const std::vector<std::string>& args)
{
    std::string dataDir, outFile;
    po::options_description desc("weiler-datatool inventory <S2> [options]");
    desc.add_options()("help,h", "Show help")("data", po::value(&dataDir), "Game data folder (contains DATA and GFX)")(
      "output,o", po::value(&outFile), "Write the JSON to this file instead of the standard output");
    po::positional_options_description pos;
    pos.add("data", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(dataDir.empty())
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    const Inventory inv = scanGameData(dataDir);
    unsigned errors = 0;
    for(const ArchiveInfo& a : inv.archives)
    {
        if(!a.error.empty())
        {
            std::cerr << a.path << ": " << a.error << std::endl;
            ++errors;
        }
    }
    std::ostringstream json;
    writeInventoryJson(inv, json);
    if(outFile.empty())
        std::cout << json.str();
    else
    {
        bfs::ofstream out(outFile, std::ios::binary);
        out << json.str();
        if(!out)
        {
            std::cerr << "Cannot write " << outFile << std::endl;
            return 1;
        }
    }
    return errors ? 1 : 0;
}

int cmdCheck(const std::vector<std::string>& args)
{
    CheckOptions opt;
    std::string dataDir, inventory, roles, rttr;
    po::options_description desc("weiler-datatool check [<S2>] [options]");
    desc.add_options()("help,h", "Show help")("data", po::value(&dataDir), "Game data folder to check")(
      "inventory", po::value(&inventory), "Reference inventory (data/free/reference/inventory.json)")(
      "roles", po::value(&roles), "Role map (data/free/reference/roles.json): every index of the inventory needs a role")(
      "rttr", po::value(&rttr), "RTTR folder with gamedata/world/*.lua and sound.scs (default: found like the game)")(
      "free", po::bool_switch(&opt.free),
      "Apply the rules of the free data set (palette, marker); default: when FREEDATA.INI exists")(
      "verbose,v", po::bool_switch(&opt.verbose), "Print every warning (default: the first 20 of each kind)");
    po::positional_options_description pos;
    pos.add("data", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(dataDir.empty() && roles.empty())
    {
        std::cerr << "Nothing to check: give a data folder and/or --roles\n" << desc << std::endl;
        return 2;
    }
    opt.data = dataDir;
    opt.inventory = inventory;
    opt.roles = roles;
    opt.rttr = rttr;
    return runCheck(opt, std::cout);
}
int cmdCopies(const std::vector<std::string>& args)
{
    std::string inventory, roles, outFile;
    po::options_description desc("weiler-datatool copies [options]");
    desc.add_options()("help,h", "Show help")("inventory", po::value(&inventory), "Reference inventory")(
      "roles", po::value(&roles), "Role map")("output,o", po::value(&outFile),
                                              "Write the JSON to this file instead of the standard output");
    po::positional_options_description pos;
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(inventory.empty() || roles.empty())
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    std::ostringstream json;
    writeExpandedCopies(readInventoryJson(inventory), readRoles(roles), json);
    if(outFile.empty())
        std::cout << json.str();
    else
    {
        bfs::ofstream out(outFile, std::ios::binary);
        out << json.str();
        if(!out)
        {
            std::cerr << "Cannot write " << outFile << std::endl;
            return 1;
        }
    }
    return 0;
}
int cmdPack(const std::vector<std::string>& args)
{
    PackOptions opt;
    std::string src, out, inventory, roles, copies;
    bool noTrim = false;
    po::options_description desc("weiler-datatool pack <src> <out> [options]");
    desc.add_options()("help,h", "Show help")("src", po::value(&src), "Source tree (folder per archive)")(
      "out", po::value(&out), "Output folder (gets DATA, GFX)")(
      "inventory", po::value(&inventory), "Reference inventory: archives get at least the original number of entries")(
      "roles", po::value(&roles), "Role map: take the copy rules from it (needs --inventory)")(
      "copies", po::value(&copies), "Copy rules as written by 'copies' (default: <src>/copies.json if present)")(
      "no-trim", po::bool_switch(&noTrim), "Keep transparent borders of RLE, shadow and player bitmaps")(
      "verbose,v", po::bool_switch(&opt.verbose), "Print every message");
    po::positional_options_description pos;
    pos.add("src", 1).add("out", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(src.empty() || out.empty() || (!roles.empty() && !copies.empty()))
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    opt.src = src;
    opt.out = out;
    opt.inventory = inventory;
    opt.roles = roles;
    opt.copies = copies;
    opt.trim = !noTrim;
    return runPack(opt, std::cout);
}

int cmdRandomMap(const std::vector<std::string>& args)
{
    RandomMapOptions opt;
    std::string out, rttr;
    po::options_description desc("weiler-datatool randommap <out.WLD> [options]");
    desc.add_options()("help,h", "Show help")("out", po::value(&out), "Map file to write (.WLD)")(
      "seed", po::value(&opt.seed)->default_value(opt.seed), "Seed of the map generator")(
      "players", po::value(&opt.players)->default_value(opt.players), "Number of players (headquarters)")(
      "size", po::value(&opt.size)->default_value(opt.size), "Width and height (square maps only, even)")(
      "landscape", po::value(&opt.landscape)->default_value(opt.landscape),
      "Landscape index of the world description (0 greenland, 1 wasteland, 2 winter)")(
      "name", po::value(&opt.name)->default_value(opt.name), "Map title (at most 19 characters)")(
      "author", po::value(&opt.author)->default_value(opt.author), "Author in the map header")(
      "rttr", po::value(&rttr), "RTTR folder with gamedata/world/*.lua (default: found like the game)");
    po::positional_options_description pos;
    pos.add("out", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(out.empty())
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    if(opt.name.size() > 19)
    {
        std::cerr << "Map title longer than 19 characters: " << opt.name << std::endl;
        return 2;
    }
    opt.out = out;
    opt.rttr = rttr;
    return runRandomMap(opt, std::cout);
}

int cmdMap(const std::vector<std::string>& args)
{
    std::string layers, out, rttr;
    po::options_description desc("weiler-datatool map <layers> <out.WLD> [options]");
    desc.add_options()("help,h", "Show help")("layers", po::value(&layers), "Layer folder of mapgen.py")(
      "out", po::value(&out), "Map file to write (.WLD)")(
      "rttr", po::value(&rttr), "RTTR folder with gamedata/world/*.lua (default: found like the game)");
    po::positional_options_description pos;
    pos.add("layers", 1).add("out", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(layers.empty() || out.empty())
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    MapWriteOptions opt;
    opt.layers = layers;
    opt.out = out;
    opt.rttr = rttr;
    return runMapWrite(opt, std::cout);
}

int cmdNames(const std::vector<std::string>& args)
{
    std::string tsv, poFile;
    po::options_description desc("weiler-datatool names <names.tsv> [options]");
    desc.add_options()("help,h", "Show help")("tsv", po::value(&tsv), "Names of the game world (names.tsv)")(
      "po", po::value(&poFile), "Write the German names as PO file (msgid: name of the core)");
    po::positional_options_description pos;
    pos.add("tsv", 1);
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(tsv.empty())
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    NamesOptions opt;
    opt.tsv = tsv;
    opt.po = poFile;
    return runNames(opt, std::cout);
}

int cmdCompare(const std::vector<std::string>& args)
{
    CompareOptions opt;
    std::string orig, freeDir, outDir, provenance;
    po::options_description desc("weiler-datatool compare --orig <S2> --free <S2> --out dir [options]");
    desc.add_options()("help,h", "Show help")("orig", po::value(&orig), "Game data folder of the original")(
      "free", po::value(&freeDir), "Game data folder of the free data set (free/S2)")(
      "out", po::value(&outDir), "Output folder for report.tsv and the contact sheets (outside of the repository)")(
      "provenance", po::value(&provenance),
      "provenance.json of the source tree (default: <free>/../../src/provenance.json, as in the build folder)")(
      "top", po::value(&opt.top)->default_value(opt.top), "Entries on the contact sheets (flagged ones always)")(
      "min-size", po::value(&opt.minSize)->default_value(opt.minSize),
      "Minimum visible width and height in both data sets")(
      "baseline", po::bool_switch(&opt.baseline),
      "Calibration: original Romans against the other original nations (ignores --free)");
    po::positional_options_description pos;
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    if(orig.empty() || outDir.empty() || (freeDir.empty() && !opt.baseline))
    {
        std::cerr << desc << std::endl;
        return 2;
    }
    opt.orig = orig;
    opt.free = freeDir;
    opt.out = outDir;
    opt.provenance = provenance;
    return runCompare(opt, std::cout);
}

int cmdSelfTest(const std::vector<std::string>& args)
{
    SelfTestOptions opt;
    std::string work, original;
    po::options_description desc("weiler-datatool selftest [options]");
    desc.add_options()("help,h", "Show help")("work", po::value(&work), "Work folder (default: temporary)")(
      "keep", po::bool_switch(&opt.keep), "Keep the work folder (src: synthetic source tree, out: packed)")(
      "original", po::value(&original),
      "Game data folder: also round trip all its archives through the writers (written files are removed)")(
      "verbose,v", po::bool_switch(&opt.verbose), "Print every check and the pack output");
    po::positional_options_description pos;
    po::variables_map vm;
    int rc = 0;
    if(!parseOptions(args, desc, pos, vm, rc))
        return rc;
    opt.work = work;
    opt.original = original;
    return runSelfTest(opt, std::cout);
}
} // namespace

int main(int argc, char** argv)
{
    if(argc < 2)
    {
        usage(std::cerr);
        return 2;
    }
    const std::string cmd = argv[1];
    const std::vector<std::string> args(argv + 2, argv + argc);
    try
    {
        if(cmd == "inventory")
            return cmdInventory(args);
        if(cmd == "check")
            return cmdCheck(args);
        if(cmd == "copies")
            return cmdCopies(args);
        if(cmd == "pack")
            return cmdPack(args);
        if(cmd == "randommap")
            return cmdRandomMap(args);
        if(cmd == "map")
            return cmdMap(args);
        if(cmd == "names")
            return cmdNames(args);
        if(cmd == "compare")
            return cmdCompare(args);
        if(cmd == "selftest")
            return cmdSelfTest(args);
        if(cmd == "--help" || cmd == "-h" || cmd == "help")
        {
            usage(std::cout);
            return 0;
        }
    } catch(const std::exception& e)
    {
        std::cerr << "weiler-datatool " << cmd << ": " << e.what() << std::endl;
        return 1;
    }
    std::cerr << "Unknown command '" << cmd << "'\n";
    usage(std::cerr);
    return 2;
}
