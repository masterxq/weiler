// Copyright (C) 2026 Weiler contributors
//
// SPDX-License-Identifier: GPL-2.0-or-later

#include "Names.h"
#include "helpers/MaxEnumValue.h"
#include <boost/filesystem/fstream.hpp>
#include <array>
#include <cstdint>
#include <memory>
#include <set>
#include <sstream>

namespace weiler {

namespace {

constexpr unsigned NUM_BUILDINGS = helpers::NumEnumValues_v<BuildingType>;
constexpr unsigned NUM_WARES = helpers::NumEnumValues_v<GoodType>;
constexpr unsigned NUM_JOBS = helpers::NumEnumValues_v<Job>;

// Weiler's names for the original data
constexpr std::array<const char*, NUM_BUILDINGS> BUILDING_DE = {
  "Hauptquartier", "Baracke",        "Wachstube",      "Abdeckerei",     "Wachturm",     "Weinberg",
  "Winzerei",      "Tempel",         "Gerberei",       "Festung",        "Granitmine",   "Kohlemine",
  "Eisenmine",     "Goldmine",       "Spähturm",       "Lederwerkstatt", "Katapult",     "Holzfäller",
  "Fischerei",     "Steinbruch",     "Förster",        "Schlachterei",   "Jäger",        "Brauerei",
  "Schmiede",      "Schlosserei",    "Eisenschmelze",  "Köhlerei",       "Schweinezucht", "Lagerhaus",
  "",              "Mühle",          "Bäckerei",       "Sägewerk",       "Münzprägerei", "Brunnen",
  "Werft",         "Bauernhof",      "Eselzucht",      "Hafengebäude"};
constexpr std::array<const char*, NUM_WARES> WARE_DE = {
  "Bier",       "Zange",     "Hammer",   "Axt",      "Säge",     "Spitzhacke", "Schaufel", "Schmelztiegel",
  "Angel",      "Sense",     "Wasser",   "Wasser",   "Beil",     "Nudelholz",  "Bogen",    "Boot",
  "Schwert",    "Eisen",     "Mehl",     "Fisch",    "Brot",     "Schild",     "Holz",     "Bretter",
  "Steine",     "Schild",    "Schild",   "Getreide", "Münzen",   "Gold",       "Eisenerz", "Kohle",
  "Fleisch",    "Schinken",  "Schild",   "Trauben",  "Wein",     "Felle",      "Leder",    "Rüstung"};
constexpr std::array<const char*, NUM_JOBS> JOB_DE = {
  "Träger",      "Holzfäller",  "Fischer",      "Förster",     "Schreiner",   "Steinmetz",   "Jäger",
  "Bauer",       "Müller",      "Bäcker",       "Metzger",     "Bergmann",    "Brauer",      "Schweinezüchter",
  "Eselzüchter", "Schmelzer",   "Münzpräger",   "Schlosser",   "Schmied",     "Bauarbeiter", "Planierer",
  "Gefreiter",   "Obergefreiter", "Feldwebel",  "Offizier",    "General",     "Geologe",     "Schiffbauer",
  "Späher",      "Packesel",    "Bootsträger",  "Köhler",      "Winzer",      "Weinbauer",   "Tempeldiener",
  "Abdecker",    "Gerber",      "Lederarbeiter"};
constexpr std::array<const char*, NUM_THEME_TEXTS> TEXT_DE = {
  "Granit",
  "Mine",
  "Gold",
  "Tippe auf einen freien Bauplatz und wähle im Kreismenü ein Gebäude, zum Beispiel den Holzfäller.",
  "Dreieck: kleines Gebäude, Haus mit Schornstein: mittleres, Burg: großes, Hacke: Mine.",
  "Eine Meldung antippen springt zum Ort. Der Haus-Knopf springt zuerst zur neuesten Meldung, dann reihum zu "
  "Hauptquartier und Lagerhäusern. Im Postbuch filtern und löschen.",
  "Leertaste Pause, +/- Tempo, F5/F9 Schnellspeichern/-laden, B Bauplätze, M Karte, H Hauptquartier, "
  "N Nachrichten, P Gebäudenamen."};

// Identifiers of the enumerators of the core (keys in names.tsv)
constexpr std::array<const char*, NUM_BUILDINGS> BUILDING_IDS = {
  "Headquarters", "Barracks",     "Guardhouse",     "Skinner",     "Watchtower",   "Vineyard",       "Winery",
  "Temple",       "Tannery",      "Fortress",       "GraniteMine", "CoalMine",     "IronMine",       "GoldMine",
  "LookoutTower", "LeatherWorks", "Catapult",       "Woodcutter",  "Fishery",      "Quarry",         "Forester",
  "Slaughterhouse", "Hunter",     "Brewery",        "Armory",      "Metalworks",   "Ironsmelter",    "Charburner",
  "PigFarm",      "Storehouse",   "",               "Mill",        "Bakery",       "Sawmill",        "Mint",
  "Well",         "Shipyard",     "Farm",           "DonkeyBreeder", "HarborBuilding"};
constexpr std::array<const char*, NUM_WARES> WARE_IDS = {
  "Beer",       "Tongs",      "Hammer",         "Axe",           "Saw",        "PickAxe",     "Shovel",
  "Crucible",   "RodAndLine", "Scythe",         "WaterEmpty",    "Water",      "Cleaver",     "Rollingpin",
  "Bow",        "Boat",       "Sword",          "Iron",          "Flour",      "Fish",        "Bread",
  "ShieldRomans", "Wood",     "Boards",         "Stones",        "ShieldVikings", "ShieldAfricans", "Grain",
  "Coins",      "Gold",       "IronOre",        "Coal",          "Meat",       "Ham",         "ShieldJapanese",
  "Grapes",     "Wine",       "Skins",          "Leather",       "Armor"};
constexpr std::array<const char*, NUM_JOBS> JOB_IDS = {
  "Helper",     "Woodcutter",  "Fisher",       "Forester",    "Carpenter",     "Stonemason",  "Hunter",
  "Farmer",     "Miller",      "Baker",        "Butcher",     "Miner",         "Brewer",      "PigBreeder",
  "DonkeyBreeder", "IronFounder", "Minter",    "Metalworker", "Armorer",       "Builder",     "Planer",
  "Private",    "PrivateFirstClass", "Sergeant", "Officer",   "General",       "Geologist",   "Shipwright",
  "Scout",      "PackDonkey",  "BoatCarrier",  "CharBurner",  "Winegrower",    "Vintner",     "TempleServant",
  "Skinner",    "Tanner",      "LeatherWorker"};
constexpr std::array<const char*, NUM_THEME_TEXTS> TEXT_IDS = {
  "Granite", "MineSite", "Coins", "TutorialBuild", "HelpBuildSites", "HelpMessages", "HelpKeys"};

std::unique_ptr<const NameTheme>& activeTheme()
{
    static std::unique_ptr<const NameTheme> theme;
    return theme;
}

template<typename T_Enum, size_t N>
const char* lookup(T_Enum value, const std::array<const char*, N>& fallback,
                   const helpers::EnumArray<NameTheme::Entry, T_Enum>* themed)
{
    const auto i = static_cast<size_t>(value);
    if(i >= N)
        return "";
    if(themed)
        return (*themed)[value].de.c_str();
    return fallback[i];
}

template<size_t N>
int findId(const std::array<const char*, N>& ids, const std::string& id)
{
    for(size_t i = 0; i < N; ++i)
    {
        if(*ids[i] && id == ids[i])
            return static_cast<int>(i);
    }
    return -1;
}

} // namespace

const char* buildingName(BuildingType bt)
{
    const auto& t = activeTheme();
    return lookup(bt, BUILDING_DE, t ? &t->buildings : nullptr);
}

const char* wareName(GoodType gt)
{
    const auto& t = activeTheme();
    return lookup(gt, WARE_DE, t ? &t->wares : nullptr);
}

const char* jobName(Job job)
{
    const auto& t = activeTheme();
    return lookup(job, JOB_DE, t ? &t->jobs : nullptr);
}

const char* themeText(ThemeText text)
{
    const auto i = static_cast<size_t>(text);
    if(i >= NUM_THEME_TEXTS)
        return "";
    const auto& t = activeTheme();
    return t ? t->texts[i].de.c_str() : TEXT_DE[i];
}

const char* enumId(BuildingType bt)
{
    const auto i = static_cast<size_t>(bt);
    return i < NUM_BUILDINGS ? BUILDING_IDS[i] : "";
}

const char* enumId(GoodType gt)
{
    const auto i = static_cast<size_t>(gt);
    return i < NUM_WARES ? WARE_IDS[i] : "";
}

const char* enumId(Job job)
{
    const auto i = static_cast<size_t>(job);
    return i < NUM_JOBS ? JOB_IDS[i] : "";
}

const char* enumId(ThemeText t)
{
    const auto i = static_cast<size_t>(t);
    return i < NUM_THEME_TEXTS ? TEXT_IDS[i] : "";
}

bool NameTheme::load(const boost::filesystem::path& file, std::vector<std::string>& errors)
{
    boost::filesystem::ifstream in(file);
    if(!in)
    {
        errors.push_back("cannot read " + file.string());
        return false;
    }
    std::array<bool, NUM_BUILDINGS> seenBld{};
    std::array<bool, NUM_WARES> seenWare{};
    std::array<bool, NUM_JOBS> seenJob{};
    std::array<bool, NUM_THEME_TEXTS> seenText{};
    std::set<std::string> seenShip;
    std::string line;
    unsigned lineNr = 0;
    bool header = false;
    while(std::getline(in, line))
    {
        ++lineNr;
        if(!line.empty() && line.back() == '\r')
            line.pop_back();
        if(line.empty() || line[0] == '#')
            continue;
        std::vector<std::string> cols;
        std::stringstream ss(line);
        std::string col;
        while(std::getline(ss, col, '\t'))
            cols.push_back(col);
        if(!line.empty() && line.back() == '\t')
            cols.emplace_back();
        const std::string where = file.filename().string() + ":" + std::to_string(lineNr) + ": ";
        if(!header)
        {
            header = true;
            if(cols != std::vector<std::string>{"kind", "enum", "de", "en"})
                errors.push_back(where + "header must be: kind<TAB>enum<TAB>de<TAB>en");
            continue;
        }
        if(cols.size() != 4)
        {
            errors.push_back(where + "4 tab separated columns expected, found " + std::to_string(cols.size()));
            continue;
        }
        const std::string& kind = cols[0];
        const std::string& id = cols[1];
        Entry entry{cols[2], cols[3]};
        Entry* target = nullptr;
        bool* seen = nullptr;
        int idx = -1;
        if(kind == "building" && (idx = findId(BUILDING_IDS, id)) >= 0)
        {
            target = &buildings[static_cast<BuildingType>(idx)];
            seen = &seenBld[idx];
        } else if(kind == "ware" && (idx = findId(WARE_IDS, id)) >= 0)
        {
            target = &wares[static_cast<GoodType>(idx)];
            seen = &seenWare[idx];
        } else if(kind == "job" && (idx = findId(JOB_IDS, id)) >= 0)
        {
            target = &jobs[static_cast<Job>(idx)];
            seen = &seenJob[idx];
        } else if(kind == "text" && (idx = findId(TEXT_IDS, id)) >= 0)
        {
            target = &texts[idx];
            seen = &seenText[idx];
        } else if(kind == "ship")
        {
            if(id.empty() || !seenShip.insert(id).second)
                errors.push_back(where + "ship '" + id + "' repeated or without key");
            if(entry.de.empty() || entry.en.empty())
                errors.push_back(where + "ship '" + id + "' needs a German and an English name");
            ships.push_back(std::move(entry));
            continue;
        } else if(kind != "building" && kind != "ware" && kind != "job" && kind != "text")
        {
            errors.push_back(where + "unknown kind '" + kind + "'");
            continue;
        } else
        {
            errors.push_back(where + "unknown " + kind + " '" + id + "'");
            continue;
        }
        if(*seen)
            errors.push_back(where + kind + " '" + id + "' repeated");
        *seen = true;
        if(entry.de.empty() || entry.en.empty())
            errors.push_back(where + kind + " '" + id + "' needs a German and an English name");
        *target = std::move(entry);
    }
    if(!header)
        errors.push_back(file.filename().string() + ": no header line");
    auto missing = [&errors](const char* kind, const auto& ids, const auto& seen) {
        for(size_t i = 0; i < ids.size(); ++i)
        {
            if(*ids[i] && !seen[i])
                errors.push_back(std::string("missing ") + kind + " '" + ids[i] + "'");
        }
    };
    missing("building", BUILDING_IDS, seenBld);
    missing("ware", WARE_IDS, seenWare);
    missing("job", JOB_IDS, seenJob);
    missing("text", TEXT_IDS, seenText);
    return true;
}

bool setNameTheme(const boost::filesystem::path& file, std::string* error)
{
    auto theme = std::make_unique<NameTheme>();
    std::vector<std::string> errors;
    theme->load(file, errors);
    if(!errors.empty())
    {
        if(error)
        {
            *error = errors.front();
            if(errors.size() > 1)
                *error += " (and " + std::to_string(errors.size() - 1) + " more)";
        }
        return false;
    }
    activeTheme() = std::move(theme);
    return true;
}

void resetNameTheme()
{
    activeTheme().reset();
}

bool hasNameTheme()
{
    return activeTheme() != nullptr;
}

std::string shipName(const std::string& coreName)
{
    const NameTheme* theme = activeTheme().get();
    if(!theme || theme->ships.empty())
        return coreName;
    // FNV-1a: stable over runs and platforms, so a ship keeps its name in save games and replays
    uint32_t h = 2166136261u;
    for(const char c : coreName)
    {
        h ^= static_cast<uint8_t>(c);
        h *= 16777619u;
    }
    return theme->ships[h % theme->ships.size()].de;
}

} // namespace weiler
