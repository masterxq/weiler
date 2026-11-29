-- SPDX-License-Identifier: CC0-1.0
-- Spandorf, chapter 1 "Erste Späne" (map SP01.WLD, data/free/maps/sp01.json): one player on a small island.
-- The mission teaches the production chains step by step; every step enables its buildings.
--
-- State: `step` (active goal, #STEPS + 1 = won) and two flags set by events at any time (territory at the mountain,
-- a resource found by a prospector). Goals are checked every 100 game frames against the current state, so a goal
-- that is already fulfilled when it becomes active passes at the next check. The state is stored in savegames
-- (onSave/onLoad); building permissions and the goal text are not stored by the game and are set again in onStart.

function getRequiredLuaVersion()
    return 1
end

function isMapPreviewEnabled()
    return true
end

rttr:RegisterTranslations(
{
    en =
    {
        title = 'Spandorf',
        intro = 'Welcome to Spandorf!\n\n'
            .. 'Your wooden villagers have arrived on a quiet island. The toy box holds a few planks and blocks, '
            .. 'but they will not last long. Let us start with wood.\n\n'
            .. 'Build a Feller\'s Hut near the trees, a Tree Nursery next to it and a Sawyer\'s. '
            .. 'Connect everything to the Main House with roads. When you have 20 Planks, we go on.',
        s2 = 'Well done, the saw is singing!\n\n'
            .. 'Now you need Blocks. East of the Main House lie big wooden blocks. '
            .. 'Build a Quarry close to them and collect 15 Blocks.',
        s3 = 'Your villagers are getting hungry.\n\n'
            .. 'Build an Angler\'s Hut at the lake in the south and a Hunting Lodge near the meadows. '
            .. 'Fish and meat will feed the miners later.',
        s4 = 'In the north rise the mountains, but they lie outside your land.\n\n'
            .. 'Build Sentry Boxes towards the mountains, one or two will do. When your soldiers move in, the border grows. '
            .. 'Then put a flag on the mountain and send a Prospector there (tap the flag). '
            .. 'Two Prospectors are waiting in the Main House.',
        s5 = 'The Prospector has found something!\n\n'
            .. 'Build a Coal Shaft and an Ore Shaft where the signs show coal and ore, and a Smeltery in the valley. '
            .. 'Miners need fish or meat. Collect 10 Iron.',
        s6 = 'Shiny iron!\n\n'
            .. 'Out of iron and planks the Toolmaker makes new tools for new workers. Build a Toolshop.',
        s7 = 'Last step: bread for everyone.\n\n'
            .. 'Build a Grain Farm on open land, a Windmill, a Well and a Bakehouse. '
            .. 'When you have 10 Bread, the chapter is done.\n\n'
            .. 'Tip: if the shafts eat all the bread, switch their production off for a while.',
        won = 'Splendid! Spandorf is running.\n\n'
            .. 'Wood, blocks, food, iron, tools and bread: you know every chain now. '
            .. 'Chapter 2 is open. You may keep playing here; every building is allowed now.',
        resume = 'Welcome back! Your task:',
        g1 = 'Feller\'s Hut %s, Tree Nursery %s, Sawyer\'s %s, Planks %d/20',
        g2 = 'Quarry %s, Blocks %d/15',
        g3 = 'Angler\'s Hut %s, Hunting Lodge %s',
        g4 = 'land at the mountain %s, Prospector found something %s',
        g5 = 'Coal Shaft %s, Ore Shaft %s, Smeltery %s, Iron %d/10',
        g6 = 'Toolshop %s',
        g7 = 'Grain Farm %s, Windmill %s, Well %s, Bakehouse %s, Bread %d/10',
        gwon = 'chapter done, play on as you like',
        yes = 'done',
        no = 'open'
    },
    de =
    {
        title = 'Spandorf',
        intro = 'Willkommen in Spandorf!\n\n'
            .. 'Deine Holzleute sind auf einer stillen Insel angekommen. In der Spielzeugkiste liegen ein paar '
            .. 'Bretter und Bausteine, aber die reichen nicht lange. Fangen wir mit Holz an.\n\n'
            .. 'Baue eine Fällerhütte nah an den Bäumen, eine Baumschule daneben und eine Sägerei. '
            .. 'Verbinde alles mit Wegen zum Stammhaus. Wenn du 20 Bretter hast, geht es weiter.',
        s2 = 'Gut gemacht, die Säge singt!\n\n'
            .. 'Jetzt brauchst du Bausteine. Östlich vom Stammhaus liegen große Holzklötze. '
            .. 'Baue einen Steinbruch in ihrer Nähe und sammle 15 Bausteine.',
        s3 = 'Deine Leute bekommen Hunger.\n\n'
            .. 'Baue eine Anglerhütte am See im Süden und eine Jagdhütte bei den Wiesen. '
            .. 'Fisch und Fleisch brauchen später die Hauer im Berg.',
        s4 = 'Im Norden liegen die Berge, aber noch außerhalb deines Landes.\n\n'
            .. 'Baue Schilderhäuser in Richtung der Berge, eins oder zwei reichen. Sobald Soldaten einziehen, wächst die Grenze. '
            .. 'Setze dann eine Flagge auf den Berg und schicke einen Schürfer hin (Flagge antippen). '
            .. 'Zwei Schürfer warten im Stammhaus.',
        s5 = 'Der Schürfer hat etwas gefunden!\n\n'
            .. 'Baue einen Kohlestollen und einen Erzstollen dort, wo die Schilder Kohle und Erz zeigen, '
            .. 'und eine Schmelzhütte im Tal. Die Hauer brauchen Fisch oder Fleisch. Sammle 10 Eisen.',
        s6 = 'Glänzendes Eisen!\n\n'
            .. 'Aus Eisen und Brettern macht der Werkzeugmacher neue Werkzeuge für neue Arbeiter. '
            .. 'Baue eine Werkzeugstube.',
        s7 = 'Letzter Schritt: Brot für alle.\n\n'
            .. 'Baue einen Kornhof auf freiem Land, eine Windmühle, einen Brunnen und eine Backstube. '
            .. 'Wenn du 10 Brot hast, ist das Kapitel geschafft.\n\n'
            .. 'Tipp: Essen die Stollen das ganze Brot auf, schalte ihre Produktion eine Weile aus.',
        won = 'Prima! Spandorf läuft.\n\n'
            .. 'Holz, Bausteine, Essen, Eisen, Werkzeug und Brot: Du kennst jetzt jede Kette. '
            .. 'Kapitel 2 ist offen. Du kannst hier weiterspielen, jetzt sind alle Gebäude erlaubt.',
        resume = 'Willkommen zurück! Deine Aufgabe:',
        g1 = 'Fällerhütte %s, Baumschule %s, Sägerei %s, Bretter %d/20',
        g2 = 'Steinbruch %s, Bausteine %d/15',
        g3 = 'Anglerhütte %s, Jagdhütte %s',
        g4 = 'Land am Berg %s, Schürfer hat etwas gefunden %s',
        g5 = 'Kohlestollen %s, Erzstollen %s, Schmelzhütte %s, Eisen %d/10',
        g6 = 'Werkzeugstube %s',
        g7 = 'Kornhof %s, Windmühle %s, Brunnen %s, Backstube %s, Brot %d/10',
        gwon = 'Kapitel geschafft, spiel weiter, wie du magst',
        yes = 'fertig',
        no = 'offen'
    }
})

-------------------------------- settings (lobby) -----------------------------
function onSettingsReady()
    rttr:Log("Spandorf SP01: settings")
    rttr:ResetAddons()
    rttr:SetGameSettings({
        ["fow"] = EXP_CLASSIC,
        ["teamView"] = false,
        ["lockedTeams"] = false,
        ["objective"] = GO_NONE
    })
    local p = rttr:GetPlayer(0)
    p:SetNation(NAT_ROMANS)
    p:SetColor(0)
    for i = 1, rttr:GetNumPlayers() - 1 do
        rttr:GetPlayer(i):Close()
    end
end

function getAllowedChanges()
    return {
        ["addonsAll"] = false,
        ["ownNation"] = false,
        ["ownColor"] = false,
        ["ownTeam"] = false,
        ["ownPortrait"] = false,
        ["aiNation"] = false,
        ["aiColor"] = false,
        ["aiTeam"] = false,
        ["aiPortrait"] = false
    }
end

-------------------------------- mission state --------------------------------
local ME = 0
local SAVE_VERSION = 1
step = 1
atMountain = false
foundResource = false

local function player()
    return rttr:GetPlayer(ME)
end

local function has(bld)
    return player():GetBuildingCount(bld) > 0
end

local function mark(ok)
    return ok and _('yes') or _('no')
end

local function count(ware)
    return player():GetWareCount(ware)
end

-- Steps: buildings enabled when the step begins, image, text, goal text (with progress) and the check
local STEPS = {
    {
        enable = {BLD_WOODCUTTER, BLD_FORESTER, BLD_SAWMILL},
        image = IM_AVATAR1, text = 'intro',
        goal = function()
            return string.format(_('g1'), mark(has(BLD_WOODCUTTER)), mark(has(BLD_FORESTER)), mark(has(BLD_SAWMILL)),
                math.min(count(GD_BOARDS), 20))
        end,
        done = function()
            return has(BLD_WOODCUTTER) and has(BLD_FORESTER) and has(BLD_SAWMILL) and count(GD_BOARDS) >= 20
        end
    },
    {
        enable = {BLD_QUARRY},
        image = IM_AVATAR5, text = 's2',
        goal = function()
            return string.format(_('g2'), mark(has(BLD_QUARRY)), math.min(count(GD_STONES), 15))
        end,
        done = function()
            return has(BLD_QUARRY) and count(GD_STONES) >= 15
        end
    },
    {
        enable = {BLD_FISHERY, BLD_HUNTER},
        image = IM_AVATAR2, text = 's3',
        goal = function()
            return string.format(_('g3'), mark(has(BLD_FISHERY)), mark(has(BLD_HUNTER)))
        end,
        done = function()
            return has(BLD_FISHERY) and has(BLD_HUNTER)
        end
    },
    {
        enable = {BLD_BARRACKS},
        image = IM_AVATAR12, text = 's4',
        begin = function()
            player():AddPeople({[JOB_GEOLOGIST] = 2})
        end,
        goal = function()
            return string.format(_('g4'), mark(atMountain), mark(foundResource))
        end,
        done = function()
            return atMountain and foundResource
        end
    },
    {
        enable = {BLD_COALMINE, BLD_IRONMINE, BLD_IRONSMELTER},
        image = IM_AVATAR9, text = 's5',
        goal = function()
            return string.format(_('g5'), mark(has(BLD_COALMINE)), mark(has(BLD_IRONMINE)),
                mark(has(BLD_IRONSMELTER)), math.min(count(GD_IRON), 10))
        end,
        done = function()
            return has(BLD_COALMINE) and has(BLD_IRONMINE) and has(BLD_IRONSMELTER) and count(GD_IRON) >= 10
        end
    },
    {
        enable = {BLD_METALWORKS},
        image = IM_AVATAR10, text = 's6',
        goal = function()
            return string.format(_('g6'), mark(has(BLD_METALWORKS)))
        end,
        done = function()
            return has(BLD_METALWORKS)
        end
    },
    {
        enable = {BLD_FARM, BLD_MILL, BLD_WELL, BLD_BAKERY},
        image = IM_AVATAR8, text = 's7',
        goal = function()
            return string.format(_('g7'), mark(has(BLD_FARM)), mark(has(BLD_MILL)), mark(has(BLD_WELL)),
                mark(has(BLD_BAKERY)), math.min(count(GD_BREAD), 10))
        end,
        done = function()
            return has(BLD_FARM) and has(BLD_MILL) and has(BLD_WELL) and has(BLD_BAKERY) and count(GD_BREAD) >= 10
        end
    }
}

local function won()
    return step > #STEPS
end

-- Building permissions of all steps up to the active one (they are not stored in savegames)
local function applyBuildings()
    if won() then
        player():EnableAllBuildings()
        return
    end
    player():DisableAllBuildings()
    for i = 1, step do
        for _k, bld in ipairs(STEPS[i].enable) do
            player():EnableBuilding(bld, false)
        end
    end
end

local function updateGoal()
    rttr:SetMissionGoal(ME, won() and _('gwon') or STEPS[step].goal())
end

local function showStep(resumed)
    if won() then
        rttr:MissionStatement(ME, _('title'), _('won'), IM_RIDER, true)
        return
    end
    local s = STEPS[step]
    local text = _(s.text)
    if resumed then
        text = _('resume') .. '\n\n' .. text
    end
    rttr:MissionStatement(ME, _('title'), text, s.image, true)
end

local function addStartResources()
    local p = player()
    p:ClearResources()
    p:AddWares({
        [GD_BOARDS] = 16, [GD_STONES] = 10, [GD_WOOD] = 4,
        [GD_FISH] = 8, [GD_MEAT] = 6, [GD_BREAD] = 6, [GD_WATER] = 4,
        [GD_HAMMER] = 1, [GD_AXE] = 1, [GD_SAW] = 1, [GD_PICKAXE] = 2, [GD_SHOVEL] = 1,
        [GD_RODANDLINE] = 1, [GD_BOW] = 1, [GD_SCYTHE] = 1, [GD_ROLLINGPIN] = 1, [GD_CRUCIBLE] = 1
    })
    p:AddPeople({
        [JOB_HELPER] = 30, [JOB_WOODCUTTER] = 2, [JOB_FORESTER] = 2, [JOB_CARPENTER] = 1,
        [JOB_STONEMASON] = 2, [JOB_FISHER] = 2, [JOB_HUNTER] = 2, [JOB_FARMER] = 2, [JOB_MILLER] = 1,
        [JOB_BAKER] = 1, [JOB_MINER] = 4, [JOB_IRONFOUNDER] = 1, [JOB_METALWORKER] = 1, [JOB_BUILDER] = 4,
        [JOB_PLANER] = 2, [JOB_SCOUT] = 1, [JOB_PRIVATE] = 10, [JOB_PACKDONKEY] = 4
    })
end

-------------------------------- game events ----------------------------------
function onStart(isFirstStart)
    if isFirstStart then
        step = 1
        atMountain = false
        foundResource = false
        addStartResources()
    end
    rttr:Log("Spandorf SP01: start, step " .. step)
    applyBuildings()
    updateGoal()
    showStep(not isFirstStart)
end

function onSave(saveGame)
    saveGame:PushInt(SAVE_VERSION)
    saveGame:PushInt(step)
    saveGame:PushBool(atMountain)
    saveGame:PushBool(foundResource)
    return true
end

function onLoad(saveGame)
    if saveGame:PopInt() ~= SAVE_VERSION then
        return false
    end
    step = saveGame:PopInt()
    atMountain = saveGame:PopBool()
    foundResource = saveGame:PopBool()
    return true
end

function onGameFrame(gf)
    if gf % 100 ~= 0 or won() then
        return
    end
    if STEPS[step].done() then
        step = step + 1
        rttr:Log("Spandorf SP01: goal " .. (step - 1) .. " reached at GF " .. gf)
        if won() then
            player():EnableAllBuildings()
            rttr:SetCampaignChapterCompleted("spandorf", 1)
        else
            local s = STEPS[step]
            for _k, bld in ipairs(s.enable) do
                player():EnableBuilding(bld, true)
            end
            if s.begin then
                s.begin()
            end
        end
        showStep(false)
    end
    updateGoal()
end

-- Land at the foot of the northern mountains (the mountains start at row 20, the main house stands at 31,34)
function onOccupied(p, x, y)
    if p == ME and y <= 20 and x >= 18 and x <= 46 then
        atMountain = true
    end
end

function onResourceFound(p, x, y, rIdx, q)
    if p == ME and rIdx ~= RES_WATER then
        foundResource = true
    end
end
