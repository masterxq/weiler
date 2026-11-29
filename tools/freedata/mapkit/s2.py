# SPDX-License-Identifier: GPL-2.0-or-later
"""Codes of the S2 map format as read by RTTR (world/MapLoader.cpp, libsiedler2/archives.h) and the green land
terrains of RTTR/gamedata/world/greenland.lua (s2Id, kind, property). weiler-datatool map checks the terrain ids
against the world description again."""

# Terrain building quality as in TerrainDesc::getBQ
CASTLE, MINE, FLAG, NOTHING, DANGER = 'castle', 'mine', 'flag', 'nothing', 'danger'

# name: (s2Id, kind, bq, humidity)
TERRAINS = {
    'savannah': (0x00, 'land', CASTLE, 60),
    'mountain1': (0x01, 'mountain', MINE, 0),
    'snow': (0x02, 'snow', DANGER, 0),
    'swamp': (0x03, 'land', NOTHING, 100),
    'desert1': (0x04, 'land', FLAG, 0),
    'water': (0x05, 'water', NOTHING, 100),
    'desert2': (0x07, 'land', FLAG, 0),
    'meadow1': (0x08, 'land', CASTLE, 95),
    'meadow2': (0x09, 'land', CASTLE, 100),
    'meadow3': (0x0A, 'land', CASTLE, 100),
    'mountain2': (0x0B, 'mountain', MINE, 0),
    'mountain3': (0x0C, 'mountain', MINE, 0),
    'mountain4': (0x0D, 'mountain', MINE, 0),
    'steppe': (0x0E, 'land', CASTLE, 30),
    'flowers': (0x0F, 'land', CASTLE, 100),
    'mountainmeadow': (0x12, 'mountain', CASTLE, 100),
}
BY_ID = {v[0]: k for k, v in TERRAINS.items()}


def tid(name):
    return TERRAINS[name][0]


def ids(predicate):
    return sorted(v[0] for v in TERRAINS.values() if predicate(v))


WATER_IDS = ids(lambda v: v[1] == 'water')
MINE_IDS = ids(lambda v: v[2] == MINE)
CASTLE_IDS = ids(lambda v: v[2] == CASTLE)
FLAG_IDS = ids(lambda v: v[2] == FLAG)
DANGER_IDS = ids(lambda v: v[2] == DANGER)

HARBOR_MASK = 0x40
TERRAIN_MASK = 0x3F

# Objects (layer ObjectType / ObjectIndex)
OT_HQ = 0x80
OT_GRANITE = (0xCC, 0xCD)  # index 1..6 = size
# Tree type (noTree) -> (object type, first index); 8 index values per type
TREE_CODES = {
    0: (0xC4, 0x30), 1: (0xC4, 0x70), 2: (0xC4, 0xB0), 3: (0xC4, 0xF0),
    4: (0xC5, 0x30), 5: (0xC5, 0x70), 6: (0xC5, 0xB0), 7: (0xC5, 0xF0),
    8: (0xC6, 0x30),
}
# Names of the tree types as in RTTR's map generator (the free world draws its own trees for them)
TREES = {'pine': 0, 'birch': 1, 'oak': 2, 'palm1': 3, 'palm2': 4, 'pineapple': 5, 'cypress': 6, 'cherry': 7, 'fir': 8}

# Resources (layer Resources); the amount 1..7 is added to the mineable codes
R_WATER = 0x21
R_FISH = 0x87
R_MINE = {'coal': 0x40, 'iron': 0x48, 'gold': 0x50, 'granite': 0x58}

# Animals (layer Animals)
ANIMALS = {'rabbit': 1, 'fox': 2, 'stag': 3, 'deer': 4, 'duck': 5, 'sheep': 6}

# Decoration: environment objects without function (MapLoader 0xC8, noEnvObject: not blocking, removed by building).
# Object index -> map entry MAP_0_Z 500 + i (0x00-0x0F, without 0x0B: a blocking stone in water), 542 + i - 0x10
# (0x10-0x14), 550 + i - 0x22 (0x22-0x2B); the free world draws them in modules/nature/objects.py (ENV).
OT_DECO = 0xC8
DECO = {
    'pebble': 0x00, 'mushroom': 0x01, 'pebbles2': 0x02, 'pebbles3': 0x03, 'stones': 0x04, 'flowerbed': 0x05,
    'bush_big': 0x06, 'log': 0x07, 'bush_low': 0x08, 'bush_small': 0x09, 'rock': 0x0A, 'cactus_big': 0x0C,
    'cactus': 0x0D, 'agave': 0x0E, 'dry_bush': 0x0F, 'fern': 0x10, 'slabs': 0x11, 'mushrooms': 0x12,
    'sunflowers': 0x13, 'reeds': 0x14, 'red_flower': 0x22, 'grass': 0x23, 'blue_flowers': 0x24,
    'moss_stones': 0x25, 'yellow_flowers': 0x26, 'pebble_pair': 0x27, 'old_stump': 0x28, 'branch': 0x29,
    'leaves': 0x2A, 'toadstool': 0x2B,
}
# Mixes per zone (meadow, forest edge, dry land, rocky, shore)
DECO_ZONES = (
    {'flowerbed': 1, 'bush_low': 2, 'bush_small': 3, 'red_flower': 3, 'grass': 4, 'blue_flowers': 3,
     'yellow_flowers': 3, 'mushroom': 1, 'sunflowers': 1, 'pebble': 1, 'bush_big': 1},
    {'fern': 3, 'mushrooms': 3, 'toadstool': 2, 'mushroom': 2, 'old_stump': 2, 'branch': 2, 'leaves': 2,
     'bush_small': 2, 'log': 1, 'moss_stones': 1},
    {'pebble': 2, 'pebbles2': 2, 'pebble_pair': 2, 'dry_bush': 3, 'agave': 2, 'cactus': 1, 'cactus_big': 1,
     'grass': 2},
    {'pebble': 2, 'pebbles3': 3, 'stones': 3, 'rock': 2, 'slabs': 2, 'moss_stones': 2, 'grass': 1},
    {'reeds': 4, 'pebbles2': 2, 'pebble_pair': 2, 'grass': 2, 'blue_flowers': 1},
)
