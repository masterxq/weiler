-- SPDX-License-Identifier: CC0-1.0
-- Spandorf, chapter 2 "Zwei Ufer" (map SP02.WLD, data/free/maps/sp02.json): the player on the west island, an easy
-- AI on the east shore, both joined by a land bridge in the north; gold only on the island in the strait between
-- them (harbor spots 42,59 and 54,60), reachable by ship.
--
-- Goals: 1 harbor and boatyard, 2 colony on the gold island (expedition), 3 gold shaft, coin press and 20 thalers,
-- 4 three soldiers of rank Veteran or higher and own land at the west end of the land bridge. Won when goal 4 is
-- done while the island still belongs to the player. The AI cannot block a goal: its land is limited to the east
-- shore and the east half of the bridge (SetRestrictedArea, set again after loading: the game does not store it).
--
-- State (stored in savegames): step, island and bridge flags (kept up to date by onOccupied, which reports every
-- node that gets a new owner), thalers minted (coins in stock plus promotions, each promotion costs one coin; the
-- highest value is kept because fallen soldiers take their ranks with them) and the rank sum at the start.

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
        title = 'Two Shores',
        intro = 'Spandorf grows!\n\n'
            .. 'Your village stands on the west island. In the strait to the east lies a small island with a gold '
            .. 'mountain, and beyond it the east shore. The people over there are not keen on visitors.\n\n'
            .. 'First you need a Harbour and a Boatyard. The harbour place lies at the east coast of your island; '
            .. 'expand your land with Sentry Boxes or Gatehouses until it is inside. A harbour is a big building: '
            .. 'keep the ground around the place free. Build the Boatyard close to the water.',
        s2 = 'Harbour and Boatyard are ready.\n\n'
            .. 'Open the Boatyard and switch it from "Boote" to "Schiffe". The Boatwright needs planks for a ship. '
            .. 'Then open the Harbour and prepare an expedition. When the ship waits at sea, tap it, '
            .. 'steer it to the gold island and found a colony there.',
        s3 = 'The flag flies on the gold island!\n\n'
            .. 'Build a Gold Shaft on the gold mountain and a Coin Press. The press needs gold and coal, the miners '
            .. 'need food; ships carry the wares between the harbours by themselves. '
            .. 'Mint 20 Thalers.',
        s4 = 'The thalers are shining.\n\n'
            .. 'The people of the east shore are watching your wealth and send soldiers. '
            .. 'Soldiers get promoted with thalers in military buildings. Train three soldiers to Veteran or higher '
            .. 'and take the west end of the land bridge in the north with your own land. '
            .. 'Tower and Castle are allowed now, and for new soldiers Ore Shaft, Smeltery, Weaponsmith and Fizz Works.',
        won = 'Splendid! Both shores know the name of Spandorf.\n\n'
            .. 'Your ships sail, the gold island is yours and the bridge is safe. The campaign is done. '
            .. 'You may keep playing; every building is allowed now.',
        resume = 'Welcome back! Your task:',
        g1 = 'Harbour %s, Boatyard %s',
        g2 = 'colony on the gold island %s',
        g3 = 'Gold Shaft %s, Coin Press %s, Thalers %d/20',
        g4 = 'Veterans or higher %d/3, land at the bridge %s, gold island %s',
        gwon = 'campaign done, play on as you like',
        yes = 'done',
        no = 'open'
    },
    de =
    {
        title = 'Zwei Ufer',
        intro = 'Spandorf wächst!\n\n'
            .. 'Dein Dorf steht auf der Westinsel. In der Meerenge im Osten liegt eine kleine Insel mit einem '
            .. 'Goldberg, dahinter das Ostufer. Die Leute dort mögen keinen Besuch.\n\n'
            .. 'Zuerst brauchst du einen Hafen und eine Bootswerft. Der Hafenplatz liegt an der Ostküste deiner '
            .. 'Insel; erweitere dein Land mit Schilderhäusern oder Torhäusern, bis er drin liegt. Ein Hafen ist ein '
            .. 'großes Gebäude: Lass rund um den Platz frei. Baue die Bootswerft nah am Wasser.',
        s2 = 'Hafen und Bootswerft stehen.\n\n'
            .. 'Öffne die Bootswerft und stelle sie von "Boote" auf "Schiffe" um. Für ein Schiff braucht der '
            .. 'Bootsbauer Bretter. Öffne dann den Hafen und bereite eine Expedition vor. Wartet das Schiff auf dem '
            .. 'Wasser, tippe es an, steuere es zur Goldinsel und gründe dort eine Kolonie.',
        s3 = 'Auf der Goldinsel weht deine Fahne!\n\n'
            .. 'Baue einen Goldstollen am Goldberg und eine Talerpresse. Die Presse braucht Gold und Kohle, die '
            .. 'Hauer brauchen Essen; die Schiffe tragen die Waren von selbst zwischen den Häfen hin und her. '
            .. 'Präge 20 Taler.',
        s4 = 'Die Taler glänzen.\n\n'
            .. 'Die Leute vom Ostufer haben deinen Reichtum bemerkt und schicken Soldaten. '
            .. 'Mit Talern in den Militärgebäuden steigen deine Soldaten im Rang. Bilde drei Soldaten zum Veteranen '
            .. 'oder höher aus und hole dir mit eigenem Land das Westende der Landbrücke im Norden. '
            .. 'Wehrturm und Burg sind jetzt erlaubt, für neue Soldaten auch Erzstollen, Schmelzhütte, Waffenschmiede '
            .. 'und Brauserei.',
        won = 'Prima! Beide Ufer kennen jetzt Spandorf.\n\n'
            .. 'Deine Schiffe segeln, die Goldinsel gehört dir und die Brücke ist sicher. Die Kampagne ist geschafft. '
            .. 'Du kannst weiterspielen, jetzt sind alle Gebäude erlaubt.',
        resume = 'Willkommen zurück! Deine Aufgabe:',
        g1 = 'Hafen %s, Bootswerft %s',
        g2 = 'Kolonie auf der Goldinsel %s',
        g3 = 'Goldstollen %s, Talerpresse %s, Taler %d/20',
        g4 = 'Veteranen oder höher %d/3, Land an der Brücke %s, Goldinsel %s',
        gwon = 'Kampagne geschafft, spiel weiter, wie du magst',
        yes = 'fertig',
        no = 'offen'
    }
})

-------------------------------- settings (lobby) -----------------------------
function onSettingsReady()
    rttr:Log("Spandorf SP02: settings")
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
    local ai = rttr:GetPlayer(1)
    ai:SetAI(1)
    ai:SetNation(NAT_ROMANS)
    ai:SetColor(1)
    ai:SetName("Ostufer")
    for i = 2, rttr:GetNumPlayers() - 1 do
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
local AI = 1
local SAVE_VERSION = 1
step = 1
island = false
bridge = false
minted = 0
rankBase = 0

local function player()
    return rttr:GetPlayer(ME)
end

local function has(bld)
    return player():GetBuildingCount(bld) > 0
end

local function mark(ok)
    return ok and _('yes') or _('no')
end

-- Sum of the ranks of all soldiers (each promotion adds one)
local function rankSum()
    local p = player()
    return p:GetPeopleCount(JOB_PRIVATEFIRSTCLASS) + 2 * p:GetPeopleCount(JOB_SERGEANT)
        + 3 * p:GetPeopleCount(JOB_OFFICER) + 4 * p:GetPeopleCount(JOB_GENERAL)
end

local function veterans()
    local p = player()
    return p:GetPeopleCount(JOB_SERGEANT) + p:GetPeopleCount(JOB_OFFICER) + p:GetPeopleCount(JOB_GENERAL)
end

local function updateMinted()
    local now = player():GetWareCount(GD_COINS) + rankSum() - rankBase
    if now > minted then
        minted = now
    end
end

local STEPS = {
    {
        enable = {BLD_WOODCUTTER, BLD_FORESTER, BLD_SAWMILL, BLD_QUARRY, BLD_FISHERY, BLD_HUNTER, BLD_WELL,
                  BLD_BARRACKS, BLD_GUARDHOUSE, BLD_STOREHOUSE, BLD_HARBORBUILDING, BLD_SHIPYARD},
        image = IM_AVATAR11, text = 'intro',
        goal = function()
            return string.format(_('g1'), mark(has(BLD_HARBORBUILDING)), mark(has(BLD_SHIPYARD)))
        end,
        done = function()
            return has(BLD_HARBORBUILDING) and has(BLD_SHIPYARD)
        end
    },
    {
        enable = {},
        image = IM_RIDER, text = 's2',
        goal = function()
            return string.format(_('g2'), mark(island))
        end,
        done = function()
            return island
        end
    },
    {
        enable = {BLD_GOLDMINE, BLD_COALMINE, BLD_MINT, BLD_FARM, BLD_MILL, BLD_BAKERY, BLD_PIGFARM,
                  BLD_SLAUGHTERHOUSE, BLD_METALWORKS},
        image = IM_AVATAR9, text = 's3',
        goal = function()
            return string.format(_('g3'), mark(has(BLD_GOLDMINE)), mark(has(BLD_MINT)), math.min(minted, 20))
        end,
        done = function()
            return has(BLD_GOLDMINE) and has(BLD_MINT) and minted >= 20
        end
    },
    {
        enable = {BLD_WATCHTOWER, BLD_FORTRESS, BLD_LOOKOUTTOWER, BLD_IRONMINE, BLD_IRONSMELTER, BLD_ARMORY,
                  BLD_BREWERY},
        image = IM_SWORDSMAN, text = 's4',
        goal = function()
            return string.format(_('g4'), math.min(veterans(), 3), mark(bridge), mark(island))
        end,
        done = function()
            return veterans() >= 3 and bridge and island
        end
    }
}

local function won()
    return step > #STEPS
end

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

-- The AI keeps to the east shore and the east half of the land bridge (not stored in savegames)
local function restrictAI()
    if rttr:GetNumPlayers() > AI and not rttr:GetPlayer(AI):IsDefeated() then
        rttr:GetPlayer(AI):SetRestrictedArea(50, 0, 95, 0, 95, 95, 58, 95, 58, 28, 50, 28)
    end
end

local function updateGoal()
    rttr:SetMissionGoal(ME, won() and _('gwon') or STEPS[step].goal())
end

local function showStep(resumed)
    if won() then
        rttr:MissionStatement(ME, _('title'), _('won'), IM_READER, true)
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
        [GD_BOARDS] = 40, [GD_STONES] = 30, [GD_WOOD] = 10, [GD_COAL] = 8,
        [GD_FISH] = 20, [GD_MEAT] = 10, [GD_BREAD] = 10, [GD_WATER] = 6, [GD_GRAIN] = 6,
        [GD_HAMMER] = 4, [GD_AXE] = 2, [GD_SAW] = 1, [GD_PICKAXE] = 4, [GD_SHOVEL] = 2, [GD_RODANDLINE] = 2,
        [GD_BOW] = 1, [GD_SCYTHE] = 2, [GD_ROLLINGPIN] = 1, [GD_CRUCIBLE] = 1, [GD_TONGS] = 1, [GD_CLEAVER] = 1
    })
    p:AddPeople({
        [JOB_HELPER] = 50, [JOB_WOODCUTTER] = 3, [JOB_FORESTER] = 2, [JOB_CARPENTER] = 2, [JOB_STONEMASON] = 2,
        [JOB_FISHER] = 3, [JOB_HUNTER] = 2, [JOB_FARMER] = 2, [JOB_MILLER] = 1, [JOB_BAKER] = 1,
        [JOB_BUTCHER] = 1, [JOB_PIGBREEDER] = 1, [JOB_MINER] = 6, [JOB_MINTER] = 1, [JOB_BUILDER] = 6,
        [JOB_PLANER] = 3, [JOB_GEOLOGIST] = 2, [JOB_SHIPWRIGHT] = 1, [JOB_SCOUT] = 2, [JOB_PACKDONKEY] = 6,
        [JOB_PRIVATE] = 20, [JOB_PRIVATEFIRSTCLASS] = 4
    })
end

-------------------------------- game events ----------------------------------
function onStart(isFirstStart)
    if isFirstStart then
        step = 1
        island = false
        bridge = false
        minted = 0
        addStartResources()
        rankBase = rankSum() + player():GetWareCount(GD_COINS)
    end
    rttr:Log("Spandorf SP02: start, step " .. step)
    restrictAI()
    applyBuildings()
    updateGoal()
    showStep(not isFirstStart)
end

function onSave(saveGame)
    saveGame:PushInt(SAVE_VERSION)
    saveGame:PushInt(step)
    saveGame:PushBool(island)
    saveGame:PushBool(bridge)
    saveGame:PushInt(minted)
    saveGame:PushInt(rankBase)
    return true
end

function onLoad(saveGame)
    if saveGame:PopInt() ~= SAVE_VERSION then
        return false
    end
    step = saveGame:PopInt()
    island = saveGame:PopBool()
    bridge = saveGame:PopBool()
    minted = saveGame:PopInt()
    rankBase = saveGame:PopInt()
    return true
end

function onGameFrame(gf)
    if gf % 100 ~= 0 then
        return
    end
    updateMinted()
    if won() then
        return
    end
    if STEPS[step].done() then
        step = step + 1
        rttr:Log("Spandorf SP02: goal " .. (step - 1) .. " reached at GF " .. gf)
        if won() then
            player():EnableAllBuildings()
            rttr:SetCampaignChapterCompleted("spandorf", 2)
        else
            for _k, bld in ipairs(STEPS[step].enable) do
                player():EnableBuilding(bld, true)
            end
        end
        showStep(false)
    end
    updateGoal()
end

-- Core of the gold island (around the gold mountain 48,55): only buildings on the island reach it
local function onIsland(x, y)
    return x >= 45 and x <= 51 and y >= 53 and y <= 60
end

-- West half of the land bridge in the north (path 30,13 - 40,11 - 48,10); only a military building at the north-east
-- corner of the west island or on the bridge reaches it
local function onBridge(x, y)
    return x >= 37 and x <= 46 and y >= 8 and y <= 13
end

function onOccupied(p, x, y)
    if onIsland(x, y) then
        if p == ME then
            if not island then
                rttr:Log("Spandorf SP02: island reached at " .. x .. "," .. y)
            end
            island = true
        else
            island = false
        end
    elseif onBridge(x, y) then
        bridge = p == ME
    end
end
