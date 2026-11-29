-- SPDX-License-Identifier: CC0-1.0
-- Campaign of the free game world "Spandorf" (Weiler). Maps: data/free/maps/sp01.json, sp02.json (built into this
-- folder as SP01.WLD and SP02.WLD); missions: SP01.lua, SP02.lua next to the maps.

function getRequiredLuaVersion()
    return 1
end

rttr:RegisterTranslations(
{
    en =
    {
        name = 'Spandorf',
        shortDescription = 'Two chapters on the felt table',
        longDescription = 'The wooden villagers of Spandorf have been set down on a new island. '
            .. 'The toy box is still half full, but every plank and every block will soon have to be made here.\n\n'
            .. 'Chapter 1 shows you step by step how wood, stone, food, ore and bread come together. '
            .. 'Chapter 2 takes you across the water: build ships, found a colony on the gold island, '
            .. 'mint thalers and hold the land bridge against the people of the east shore.'
    },
    de =
    {
        name = 'Spandorf',
        shortDescription = 'Zwei Kapitel auf dem Filztisch',
        longDescription = 'Die Holzleute aus Spandorf sind auf einer neuen Insel abgesetzt worden. '
            .. 'Die Spielzeugkiste ist noch halb voll, aber bald muss jedes Brett und jeder Baustein hier entstehen.\n\n'
            .. 'Kapitel 1 zeigt dir Schritt für Schritt, wie Holz, Steine, Essen, Erz und Brot zusammenkommen. '
            .. 'Kapitel 2 führt dich übers Wasser: Baue Schiffe, gründe eine Kolonie auf der Goldinsel, '
            .. 'präge Taler und halte die Landbrücke gegen die Leute vom Ostufer.'
    }
})

campaign = {
    version = 1,
    author = "Weiler",
    name = _"name",
    shortDescription = _"shortDescription",
    longDescription = _"longDescription",
    maxHumanPlayers = 1,
    difficulty = "easy",
    mapFolder = "",
    maps = { "SP01.WLD", "SP02.WLD" }
}
