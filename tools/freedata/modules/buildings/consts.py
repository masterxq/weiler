# SPDX-License-Identifier: GPL-2.0-or-later
"""Roman values of the game that the building graphics have to match (third_party/rttr/libs/s25main).

All offsets are screen pixels relative to the building node (the anchor of the building images). The free data draws
only the Roman layout (PLAN 1.4); the other nations are copies.
"""

# BuildingType (gameTypes/BuildingType.h)
HQ, BARRACKS, GUARDHOUSE, WATCHTOWER, FORTRESS = 0, 1, 2, 4, 9
GRANITE_MINE, COAL_MINE, IRON_MINE, GOLD_MINE = 10, 11, 12, 13
LOOKOUT, CATAPULT = 14, 16
WOODCUTTER, FISHERY, QUARRY, FORESTER, SLAUGHTERHOUSE, HUNTER = 17, 18, 19, 20, 21, 22
BREWERY, ARMORY, METALWORKS, IRONSMELTER = 23, 24, 25, 26
PIGFARM, STOREHOUSE = 28, 29
MILL, BAKERY, SAWMILL, MINT, WELL, SHIPYARD, FARM, DONKEYBREEDER, HARBOR = 31, 32, 33, 34, 35, 36, 37, 38, 39

#: The 32 building types with graphics in ROM_Z (HQ included; addons and Charburner have none)
TYPES = (HQ, BARRACKS, GUARDHOUSE, WATCHTOWER, FORTRESS, GRANITE_MINE, COAL_MINE, IRON_MINE, GOLD_MINE, LOOKOUT,
         CATAPULT, WOODCUTTER, FISHERY, QUARRY, FORESTER, SLAUGHTERHOUSE, HUNTER, BREWERY, ARMORY, METALWORKS,
         IRONSMELTER, PIGFARM, STOREHOUSE, MILL, BAKERY, SAWMILL, MINT, WELL, SHIPYARD, FARM, DONKEYBREEDER, HARBOR)

#: gameData/DoorConsts.h DOOR_CONSTS[Romans]: screen y of the door point (figures vanish at (d, d))
DOOR = (4, 6, 8, 11, 12, 8, 16, 4, 8, -3, 8, 8, 8, 8, 6, 8, 10, 12, 14, 12,
        9, 12, 12, 16, 19, 14, 16, 0, -8, 17, 0, 6, 9, 8, 14, 6, 4, -13, -8, 2)

#: gameData/BuildingConsts.h BUILDING_SIZE: 'hut', 'house', 'castle', 'mine', 'harbor'
SIZE = {HQ: 'castle', BARRACKS: 'hut', GUARDHOUSE: 'hut', WATCHTOWER: 'house', FORTRESS: 'castle',
        GRANITE_MINE: 'mine', COAL_MINE: 'mine', IRON_MINE: 'mine', GOLD_MINE: 'mine', LOOKOUT: 'hut',
        CATAPULT: 'house', WOODCUTTER: 'hut', FISHERY: 'hut', QUARRY: 'hut', FORESTER: 'hut',
        SLAUGHTERHOUSE: 'house', HUNTER: 'hut', BREWERY: 'house', ARMORY: 'house', METALWORKS: 'house',
        IRONSMELTER: 'house', PIGFARM: 'castle', STOREHOUSE: 'house', MILL: 'house', BAKERY: 'house',
        SAWMILL: 'house', MINT: 'house', WELL: 'hut', SHIPYARD: 'house', FARM: 'castle', DONKEYBREEDER: 'castle',
        HARBOR: 'harbor'}

#: gameData/BuildingConsts.cpp BUILDING_SMOKE_CONSTS[Romans]: type -> (smoke type 1-4, offset of the chimney top)
SMOKE = {BREWERY: (1, (-26, -45)), ARMORY: (2, (-36, -34)), IRONSMELTER: (1, (-16, -34)), BAKERY: (4, (-15, -26)),
         MINT: (4, (20, -50))}

#: gameData/BuildingConsts.h BUILDING_SIGN_CONSTS[Romans]: "production stopped" sign (MAP_0_Z 46)
SIGN = {BARRACKS: (15, -3), GUARDHOUSE: (14, -2), WATCHTOWER: (0, 0), FORTRESS: (20, -39), GRANITE_MINE: (15, -2),
        COAL_MINE: (26, 4), IRON_MINE: (21, 4), GOLD_MINE: (21, 4), CATAPULT: (0, 0), WOODCUTTER: (-29, -10),
        FISHERY: (0, 0), QUARRY: (-4, 4), FORESTER: (7, -20), SLAUGHTERHOUSE: (3, -13), HUNTER: (0, 0),
        BREWERY: (22, -8), ARMORY: (18, -11), METALWORKS: (6, -14), IRONSMELTER: (23, -10), PIGFARM: (35, -27),
        MILL: (2, -21), BAKERY: (15, -13), SAWMILL: (11, -30), MINT: (23, -5), WELL: (10, -9), SHIPYARD: (0, -25),
        FARM: (41, -43), DONKEYBREEDER: (-34, -19)}

#: gameData/MilitaryConsts.h TROOPS_FLAG_OFFSET[Romans] (barracks, guardhouse, watchtower, fortress) and
#: TROOPS_FLAG_HQ_OFFSET[Romans]: top of the stack of up to 4 player pennants (MAP_0_Z 3162+, 3 px apart)
TROOPS_FLAG = {BARRACKS: (-24, -36), GUARDHOUSE: (9, -62), WATCHTOWER: (-2, -80), FORTRESS: (23, -75), HQ: (-18, -112)}
#: BORDER_FLAG_OFFSET[Romans]: frontier distance flag (MAP_0_Z 3150+)
BORDER_FLAG = {BARRACKS: (28, -19), GUARDHOUSE: (29, -18), WATCHTOWER: (-27, -12), FORTRESS: (-49, -62)}

#: buildings/nobHarborBuilding.cpp FIRE_POS / EXTRAFIRE_POS [Romans]: harbour fire ROM_Z 500+5f at (0, 0) (the
#: images carry the position), the extra fire MAP_0_Z 740+ at (8, -115)
HARBOR_FIRE = (0, 0)
HARBOR_EXTRA_FIRE = (8, -115)

#: buildings/nobUsual.cpp: catapult on the roof (ROM_BOBS 1776) and figures/nofCatapultMan.cpp
CATAPULT_ON_ROOF = (-7, -19)
#: nobUsual.cpp PIG_POSITIONS[Romans] (big pig first) and DONKEY_OFFSETS[Romans]
PIGS = ((-15, 0), (-4, 9), (-22, 10), (2, 19), (-15, 20))
DONKEYS = ((2, -21), (15, -21), (29, -21))

#: Work positions of the figures (figures/nof*.cpp offsets[Romans]) where the building must leave room: the worker is
#: drawn there (AP13) over the building; (x, y) screen offsets
WORK = {ARMORY: (-14, 16), SLAUGHTERHOUSE: (21, -1), BREWERY: (10, 17), SAWMILL: (30, 8), METALWORKS: (32, 6),
        MINT: (22, -12), IRONSMELTER: (-19, 8), MILL: (23, 8), PIGFARM: (10, 2), GRANITE_MINE: (9, 4),
        COAL_MINE: (9, 4), IRON_MINE: (9, 4), GOLD_MINE: (9, 4), WELL: (-20, 13), BAKERY: (-5, 9),
        DONKEYBREEDER: (16, -3), CATAPULT: CATAPULT_ON_ROOF}
