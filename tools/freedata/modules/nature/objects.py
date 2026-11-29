# SPDX-License-Identifier: GPL-2.0-or-later
"""Signs, fire, decoration and the other static map objects of Spandorf.

Signs (role group "sign"):
    680 + 3 * resource + min(amount / 3, 2)   geologist signs: a turned post with a cream board; the board carries
        one lump of the resource, small, medium or large with the amount (coal black, ore rust red, gold shiny yellow, granite grey blocks); water is
        a blue drop (one size), "nothing" an empty board with a red cross. Gold and granite
        sit on a dark board, the others on a cream one; a knob on the post repeats the colour.
    46   production stopped: a red round sign with a cream bar (drawn at the building).
Fire (group "fire"): 2500 + 8 * big + frame lacquered wooden flames that flicker, 2524/2525 the charred remains,
    2530 + ... the dark smoke above the fire (the game draws these "shadows" dark at 75 %, so they are smoke).
Decoration (group "deco"): the environment objects of map files (500-515, 542-546, 550-559 and their shadows +100),
    skeletons of dead figures (547/548: a toppled peg figure, then a weathered one), the gate (560 closed, 561 open:
    concentric rings in the glow cycle 248-251 that the game turns into a moving portal) and the mission objects of
    MIS0-5BOBS.LST (stranded boat, stalagmites, dead trees, bones, tent, ruins, cross, angler with boat, wood pile,
    whale bones, cave).
"""

import math

import numpy as np

from freedata import iso, material as mat, mesh as M, palette, puppet as P
from freedata.material import Material

from . import trees

# Materials ----------------------------------------------------------------------------------------------------------
POST = mat.get('birch').variant('post', lo=0.25, hi=0.95)
BOARD = mat.get('cream')
COAL = mat.get('black').variant('coal', spec=0.5)
ORE = mat.get('red').variant('ore', lo=0.0, hi=0.55, spec=0.35)
GOLD = mat.get('gold_metal').variant('gold_lump', lo=0.3, hi=1.0)
GRANITE = mat.get('stone').variant('granite_lump', lo=0.45, hi=1.0)
DARK_BOARD = mat.get('nut').variant('dark_board', lo=0.1, hi=0.55)
WATER = mat.get('blue').variant('water_drop', lo=0.3, hi=1.0, spec=0.5)
CROSS = mat.get('red').variant('cross', lo=0.15, hi=0.8)

FLAME_RED = mat.get('orange').variant('flame_red', lo=0.25, hi=0.75, ambient=0.55, diffuse=0.4, ao=0.0, spec=0.2)
FLAME = mat.get('orange').variant('flame', lo=0.5, hi=0.95, ambient=0.6, diffuse=0.35, ao=0.0, spec=0.2)
FLAME_CORE = mat.get('yellow').variant('flame_core', lo=0.6, hi=1.0, ambient=0.7, diffuse=0.3, ao=0.0)
CHAR = mat.get('nut').variant('char', lo=0.0, hi=0.45)
ASH = mat.get('stone').variant('ash', lo=0.2, hi=0.7)
EMBER = mat.get('orange').variant('ember', lo=0.5, hi=1.0, ambient=0.7, ao=0.0)

BUSH = mat.get('felt').variant('bush', lo=0.15, hi=0.95, spec=0.05)
BUSH_DARK = mat.get('felt').variant('bush_dark', lo=0.05, hi=0.75)
LEAF = mat.get('green')
PEBBLE = mat.get('slate').variant('deco_pebble', lo=0.3, hi=1.0, spec=0.15)
ROCK = mat.get('stone').variant('deco_rock', lo=0.25, hi=1.0)
MUSHROOM_CAP = mat.get('red').variant('mushroom', lo=0.15, hi=0.95)
BROWN_CAP = mat.get('oak').variant('brown_cap', lo=0.3, hi=1.0, spec=0.3)
STEM = mat.get('cream')
DRY = mat.get('nut').variant('dry', lo=0.3, hi=1.0)
GREY_WOOD = mat.get('stone').variant('grey_wood', lo=0.2, hi=0.85, grain=0.08, grain_scale=0.8)
BONE = mat.get('cream').variant('bone', lo=0.0, hi=0.9, spec=0.1)
CACTUS = mat.get('green').variant('cactus', lo=0.1, hi=0.85)
REED = mat.get('straw')
CATTAIL = mat.get('nut').variant('cattail', lo=0.3, hi=0.8)
FLOWER_COLORS = ('red', 'yellow', 'blue', 'plum', 'cream', 'orange')
STRIPE = mat.get('cream')


def _ring_material(index):
    """A material of exactly one palette index (used for the glow rings of the gate)."""
    return Material('glow%d' % index, (index,), ambient=1.0, diffuse=0.0, ao=0.0,
                    outline=palette.indices('orange')[1])


# Signs ----------------------------------------------------------------------------------------------------------------

#: index base -> (kind) as in noSign::draw
SIGN_BASES = {680: 'iron', 683: 'gold', 686: 'coal', 689: 'granite', 692: 'water', 695: 'nothing'}
LUMP = {'iron': ORE, 'gold': GOLD, 'coal': COAL, 'granite': GRANITE}


def _post():
    m = M.Model()
    m.add(M.lathe([(1.6, 0.0), (1.1, 0.8), (0.75, 2.0), (0.7, 15.0)], 8), POST, 'post')
    return m


def sign(kind, amount):
    """Geologist sign; amount 0-2 (small, medium, large). Gold and granite get a dark board (light lumps), the
    others a cream one."""
    m = _post()
    board_z = 7.0
    board = DARK_BOARD if kind in ('gold', 'granite') else BOARD
    m.add(M.box(10.4, 0.9, 7.0, bevel=0.3).translate(0, 1.1, board_z), board, 'board')
    front = 1.1 + 0.45
    zc = board_z + 3.9
    if kind in LUMP:
        # one lump, small / medium / large
        r = (1.1, 1.6, 2.1)[amount]
        if kind == 'granite':
            y = front + 0.7 * r
            lump = M.box(1.8 * r, 1.2 * r, 1.4 * r, bevel=0.3).translate(0, y, zc - 0.7 * r + 0.7 * (y - 1.1))
        else:
            y = front + 0.5 * r
            lump = M.sphere(r, 10).translate(0, y, zc - r + 0.7 * (y - 1.1))
        m.add(lump, LUMP[kind], 'lump')
        knob = LUMP[kind]
    elif kind == 'water':
        drop = M.lathe([(0.0, 0.0), (1.7, 0.7), (2.1, 1.9), (1.4, 3.4), (0.0, 5.4)], 10)
        m.add(drop.rotate('x', -20).translate(0, front + 1.0, zc - 2.0), WATER, 'drop', edge=False)
        knob = WATER
    else:
        for a in (40.0, -40.0):
            m.add(M.box(6.8, 0.6, 1.2).rotate('y', a).translate(0, front + 0.3, zc - 0.2), CROSS, 'cross',
                  edge=False)
        knob = CROSS
    # a knob in the resource colour on top of the post: the kind still reads when the board is tiny
    m.add(M.sphere(1.5, 10).translate(0, 0, 15.2), knob, 'knob')
    return m


def stopped_sign():
    """Production stopped (46): red round sign with a cream bar, hanging right below the anchor."""
    m = M.Model()
    disc = M.cylinder(3.5, 0.8, 16).rotate('x', 90)
    m.add(disc.translate(4.0, 7.6, 3.6), 'red', 'disc')
    m.add(M.box(4.4, 0.6, 1.3).translate(4.0, 8.0, 3.0), 'cream', 'bar', edge=False)
    return m


# Fire -----------------------------------------------------------------------------------------------------------------

#: Flames of a small/big fire: (x, y, base height, phase)
def _flame_spots(big):
    rx, ry = (26.0, 30.0) if not big else (38.0, 44.0)
    spots = []
    k = 0
    for ring, (f, n) in enumerate(((0.0, 1), (0.45, 5), (0.85, 8))):
        for j in range(n):
            a = 2 * math.pi * (j + 0.5 * ring) / n
            spots.append((f * rx * math.cos(a), f * ry * math.sin(a), 1.0 - 0.35 * f, k * 2.399))
            k += 1
    return spots


def _flame(h, r, lean):
    prof = [(0.0, 0.0), (r * 0.8, h * 0.1), (r, h * 0.28), (r * 0.72, h * 0.55), (r * 0.3, h * 0.8), (0.0, h)]
    return M.lathe(prof, 10).rotate('y', lean)


def fire(big, frame):
    m = M.Model()
    # the charred house under the flames: a few dark beams
    _debris(m, big, embers=False)
    scale = 1.35 if big else 1.0
    for k, (x, y, w, ph) in enumerate(_flame_spots(big)):
        t = 2 * math.pi * frame / 8.0 + ph
        h = (18.0 + 9.0 * math.sin(t) + 4.0 * math.sin(2 * t + ph)) * w * scale
        r = (4.6 + 0.8 * math.sin(t + 1.0)) * w * scale
        lean = 8.0 * math.sin(t * 0.5 + ph)
        base = 3.0 * w
        m.add(_flame(h, r, lean).translate(x, y, base), FLAME_RED, 'flame%d' % k, edge=False)
        m.add(_flame(h * 0.72, r * 0.68, lean).translate(x, y + r * 0.45, base + 0.5), FLAME, 'inner%d' % k,
              edge=False)
        m.add(_flame(h * 0.42, r * 0.4, lean).translate(x, y + r * 0.75, base + 0.8), FLAME_CORE, 'core%d' % k,
              edge=False)
    return m


def _debris(m, big, embers=True):
    s = 1.4 if big else 1.0
    beams = ((-14, -6, 0, 20, 26), (6, 8, 0, -30, 24), (-4, 12, 2.0, 70, 18), (12, -10, 0, 10, 20),
             (-10, 16, 0, -60, 16), (2, -14, 1.8, 45, 22))
    for k, (x, y, z, yaw, ln) in enumerate(beams):
        b = M.plank((-ln / 2 * s, 0, 1.6), (ln / 2 * s, 0, 1.6 + (2.0 if k % 2 else 0.0)), 3.0, 3.0)
        m.add(b.rotate('z', yaw).translate(x * s, y * s, z), CHAR if k % 3 else CHAR.variant(lo=0.05, hi=0.6),
              'beam%d' % k)
    for k, (x, y) in enumerate(((-6, 2), (8, -2), (0, 10), (-14, 10), (14, 6))):
        m.add(M.box(5.0, 5.0, 4.0, bevel=0.6).rotate('z', 20 * k).translate(x * s, y * s, 0), ASH, 'block%d' % k)
    if embers:
        for k, (x, y) in enumerate(((-3, 4), (9, 3), (-11, -4), (4, -8))):
            m.add(M.sphere(1.1, 6).translate(x * s, y * s, 3.2), EMBER, 'ember%d' % k, edge=False, thin=True)
    m.add(M.lathe([(19.0 * s, 0.0), (15.0 * s, 0.7), (0.0, 1.0)], 18).scale(1.0, 1.3, 1.0), ASH.variant(
        lo=0.2, hi=0.6), 'ash', shadow=False, edge=False)
    return m


def debris(big):
    return _debris(M.Model(), big)


def smoke(big, frame):
    """Dark smoke above the fire (drawn by the game as a translucent dark area)."""
    m = M.Model()
    s = 1.3 if big else 1.0
    for k in range(7):
        t = (k + frame / 8.0) / 7.0  # 0 low .. 1 high, rising with the frames
        z = (18.0 + 62.0 * t) * s
        x = (4.0 + 22.0 * t * t) * s + 3.0 * math.sin(k * 2.1)
        r = (6.0 + 7.0 * t) * s * (1.0 - 0.6 * max(0.0, t - 0.85) / 0.15)
        m.add(M.sphere(max(r, 1.0), 12).translate(x, -6.0 * t * s, z - r), ASH, 'puff%d' % k)
    return m


# Decoration -------------------------------------------------------------------------------------------------------------


def _pebbles(spec, material=PEBBLE):
    m = M.Model()
    for k, (x, y, r, h) in enumerate(spec):
        m.add(M.ellipsoid(r, r * 0.8, h, 12).rotate('z', 30 * k).translate(x, y, 0), material if k % 2 == 0
              else material.variant(lo=material.lo * 0.6, hi=material.hi * 0.9), 'pebble%d' % k)
    return m


def _bush(spec, material=BUSH, berries=()):
    m = M.Model()
    for k, (x, y, z, r) in enumerate(spec):
        m.add(M.sphere(r, 14).translate(x, y, z), material if k % 2 == 0 else BUSH_DARK, 'ball%d' % k)
    for k, (x, y, z) in enumerate(berries):
        m.add(M.sphere(0.9, 6).translate(x, y, z), 'red', 'berry%d' % k, edge=False)
    return m


def _mushroom(x, y, h, r, cap, dots=True):
    m = M.Model()
    m.add(M.lathe([(r * 0.42, 0.0), (r * 0.34, h * 0.6), (r * 0.3, h)], 8).translate(x, y, 0), STEM, 'stem')
    m.add(M.lathe([(r * 0.3, 0.0), (r, r * 0.15), (r * 0.9, r * 0.5), (r * 0.5, r * 0.85), (0.0, r * 0.95)], 12)
          .translate(x, y, h - 0.2), cap, 'cap')
    if dots and r > 2.0:
        for k in range(4):
            a = 2 * math.pi * k / 4 + 0.6
            m.add(M.sphere(r * 0.16, 6).translate(x + r * 0.58 * math.cos(a), y + r * 0.58 * math.sin(a),
                                                  h + r * 0.55), 'cream', 'dot', edge=False, thin=True)
    return m


def _flowers(spots, colors, stem_h=3.0):
    m = M.Model()
    for k, (x, y) in enumerate(spots):
        h = stem_h + (k % 3) * 0.8
        m.add(M.tube((x, y, 0), (x, y, h), 0.35, 4), LEAF, 'stem', thin=True, edge=False)
        m.add(M.sphere(1.1, 8).translate(x, y, h - 0.6), colors[k % len(colors)], 'bloom%d' % k, edge=False)
    return m


def _log(p0, p1, r, material='oak'):
    m = M.Model()
    m.add(M.tube(p0, p1, r, 12), material, 'log')
    for p, q in ((p0, p1), (p1, p0)):
        d = np.subtract(q, p)
        d = d / np.linalg.norm(d)
        end = M.disc(r * 0.82, 12)
        rot, _ = M._frame((0, 0, 0), -d)
        m.add(end.transform(rot, np.asarray(p) - d * 0.05), mat.get('birch').variant(lo=0.5, hi=1.0), 'cut',
              edge=False)
    return m


def _cactus(h, arms):
    m = M.Model()
    m.add(M.lathe([(2.6, 0.0), (2.9, 1.0), (2.8, h - 2.5), (1.8, h - 0.5), (0.0, h)], 10), CACTUS, 'trunk')
    for k, (z, side, ln) in enumerate(arms):
        x0 = side * 2.4
        m.add(M.tube((x0, 0, z), (x0 + side * ln, 0, z + 1.0), 1.5, 8), CACTUS, 'arm%d' % k)
        m.add(M.lathe([(1.5, 0.0), (1.4, ln * 1.1), (0.0, ln * 1.1 + 1.4)], 8)
              .translate(x0 + side * ln, 0, z), CACTUS, 'up%d' % k)
    m.add(M.sphere(1.2, 6).translate(0.5, 0.8, h - 1.4), 'plum', 'blossom', edge=False)
    return m


def _reeds(spots):
    m = M.Model()
    for k, (x, y, h) in enumerate(spots):
        lean = (k % 3 - 1) * 1.6
        m.add(M.tube((x, y, 0), (x + lean, y, h), 0.4, 4), REED, 'reed', thin=True, edge=False)
        if k % 2 == 0:
            m.add(M.ellipsoid(0.8, 0.8, 2.2, 6).translate(x + lean * 0.9, y, h - 3.2), CATTAIL, 'cattail', edge=False)
    return m


def _twigs(spec, material=DRY):
    m = M.Model()
    for k, (a, b) in enumerate(spec):
        m.add(M.tube(a, b, 0.55, 5, r1=0.35), material, 'twig%d' % k, thin=True)
    return m


def _yucca(r, n, ln, material=BUSH):
    m = M.Model()
    for k in range(n):
        yaw = k * 360.0 / n
        pitch = 30.0 + (k % 3) * 18.0
        m.add(M.lathe([(r, 0.0), (r * 0.7, ln * 0.6), (0.0, ln)], 6).rotate('y', pitch).rotate('z', yaw), material,
              'leaf%d' % k)
    m.add(M.lathe([(r, 0.0), (0.0, ln * 1.1)], 6), material, 'leaf_up')
    return m


def env_object(index):
    """Environment object of map files (500-515, 542-546, 550-559)."""
    b = ENV.get(index)
    if b is None:
        raise KeyError(index)
    return b()


ENV = {
    500: lambda: _pebbles([(0, 0, 2.4, 1.6)]),
    501: lambda: _mushroom(0, 0, 3.0, 3.0, MUSHROOM_CAP),
    502: lambda: _pebbles([(-1.5, 0, 2.0, 0.9), (2.0, 1.2, 1.6, 0.8)]),
    503: lambda: _pebbles([(-3.5, 0, 2.4, 1.6), (1.5, 1.5, 2.0, 1.3), (4.0, -1.5, 1.5, 1.0)]),
    504: lambda: _pebbles([(-4, 1, 3.6, 2.6), (2.5, 2.5, 2.8, 2.0), (4.5, -3, 2.2, 1.6), (-1, -4, 2.0, 1.4)], ROCK),
    505: lambda: _flowers([(x, y) for x in range(-14, 16, 4) for y in (-3, 1, 5) if abs(x) / 16 + abs(y) / 8 < 1.1],
                          ('red', 'yellow', 'cream', 'blue')).extend(
        M.Model().add(M.lathe([(16.0, 0.0), (12.0, 0.6), (0.0, 0.8)], 16).scale(1.0, 0.55, 1.0), BUSH_DARK, 'bed',
                      shadow=False, edge=False)),
    506: lambda: _bush([(0, 0, 0, 10.0), (-9, 4, 0, 7.0), (9, 3, 0, 7.5), (-3, -6, 8, 7.5), (5, -3, 11, 6.5),
                        (-6, 5, 9, 5.5)], berries=((2, 9, 12), (-7, 9, 6), (8, 8, 6), (-1, 4, 18))),
    507: lambda: _log((-46, -4, 3.6), (10, 2, 3.0), 3.4, GREY_WOOD).extend(
        _twigs([((-30, -2, 6), (-27, -6, 12)), ((-14, 0, 5), (-10, 4, 10)), ((2, 1, 5), (6, -3, 9))], GREY_WOOD)),
    508: lambda: _bush([(-7, 0, 0, 5.5), (0, 2, 0, 6.5), (8, 0, 0, 5.0), (2, -4, 4, 4.5)]),
    509: lambda: _bush([(0, 0, 0, 4.8), (-3, 2, 2, 3.6), (3, -1, 3, 3.6)]),
    510: lambda: _pebbles([(0, 0, 9.0, 7.5), (-9, 4, 4.0, 3.0), (8, 5, 3.0, 2.2)], ROCK),
    511: lambda: _pebbles([(-12, 2, 10.0, 8.0), (6, 4, 9.0, 9.5), (18, -2, 7.0, 6.0), (-2, -8, 7.0, 7.0),
                           (-22, -4, 5.0, 4.0)], PEBBLE),
    512: lambda: _cactus(30.0, [(10.0, 1, 4.5), (15.0, -1, 4.0)]),
    513: lambda: _cactus(22.0, [(8.0, -1, 3.5)]),
    514: lambda: _yucca(1.2, 9, 14.0, BUSH.variant(lo=0.25, hi=1.0)),
    515: lambda: _twigs([((0, 0, 0), (-4, 1, 10)), ((0, 0, 0), (5, -1, 9)), ((0, 0, 0), (1, 3, 13)),
                         ((-2, 0.5, 5), (-8, 2, 9)), ((2.5, -0.5, 4.5), (9, 0, 7)), ((0.5, 1.5, 7), (4, 4, 12))]),
    542: lambda: _yucca(2.0, 11, 16.0, LEAF.variant(lo=0.15, hi=0.9)).scale(1.0, 1.0, 0.55),
    543: lambda: _pebbles([(-6, 0, 6.0, 2.0), (5, 2, 5.0, 1.6), (0, -5, 4.0, 1.4)], ROCK),
    544: lambda: _mushroom(-2.5, 0, 3.0, 2.6, BROWN_CAP, False).extend(_mushroom(2.5, 1.5, 2.2, 2.0, BROWN_CAP, False))
    .extend(_mushroom(1.0, -2.5, 1.6, 1.4, BROWN_CAP, False)),
    545: lambda: _flowers([(-3, 0), (2, 1), (0, -3), (4, -2)], ('yellow', 'orange'), stem_h=12.0),
    546: lambda: _reeds([(-2, 0, 14), (0, 1, 17), (2, -1, 13), (1, 2, 11), (-1, -2, 15)]),
    550: lambda: _flowers([(0, 0), (2, 1)], ('red',)),
    551: lambda: _twigs([((0, 0, 0), (-4, 0, 4)), ((0, 0, 0), (-1, 1, 5)), ((0, 0, 0), (2, 0, 5)),
                         ((0, 0, 0), (5, 1, 3.5)), ((1, 1, 0), (-2, 2, 4))], mat.get('felt').variant(lo=0.4)),
    552: lambda: _flowers([(-5, 0), (-2, 2), (1, -1), (4, 1), (0, 4), (6, -2), (-3, -3)], ('blue', 'blue', 'cream')),
    553: lambda: _pebbles([(-6, 0, 5.0, 1.6), (6, 1, 5.0, 1.8), (0, 5, 3.5, 1.2)], mat.get('moss')),
    554: lambda: _flowers([(-4, 0), (-1, 2), (2, -1), (5, 1), (0, -3)], ('yellow', 'cream')),
    555: lambda: _pebbles([(-2, 0, 2.6, 1.6), (3, 1, 2.2, 1.3)], ROCK),
    556: lambda: M.Model().add(M.lathe([(5.0, 0.0), (4.2, 1.0), (3.8, 4.5), (3.9, 5.0)], 12), GREY_WOOD, 'stump')
    .add(M.disc(3.6, 12).translate(0, 0, 5.05), mat.get('birch').variant(lo=0.3, hi=0.7), 'top', edge=False)
    .extend(_mushroom(4.5, 3.5, 2.0, 1.6, BROWN_CAP, False)),
    557: lambda: _twigs([((-10, 0, 1.0), (10, -2, 1.0)), ((-2, -0.8, 1.0), (2, 4, 1.4)), ((4, -1.4, 1.0),
                                                                                         (8, -6, 1.4))]),
    558: lambda: _bush([(-4, 0, -0.8, 3.0), (0, 2, -1.0, 3.2), (4, 0, -0.8, 2.8), (1, -2, -0.6, 2.6)],
                       mat.get('orange').variant(lo=0.25, hi=0.8)),
    559: lambda: _mushroom(0, 0, 6.0, 5.2, MUSHROOM_CAP),
}


# Gate -------------------------------------------------------------------------------------------------------------------


def gate(open_):
    """A fairy tale gate of turned pillars and an arch of blocks, front to the viewer; open: a glowing portal."""
    m = M.Model()
    m.add(M.box(64.0, 18.0, 2.0, bevel=0.6), 'stone', 'plinth', shadow=False)
    for x in (-24.0, 24.0):
        m.add(M.lathe([(7.0, 0.0), (6.4, 3.0), (5.2, 5.0), (4.8, 40.0), (6.2, 44.0), (6.8, 47.0)], 14)
              .translate(x, 0, 2.0), 'stone', 'pillar')
        m.add(M.sphere(4.2, 12).translate(x, 0, 49.0), 'yellow', 'knob')
    # arch of wedge blocks between the pillars
    n = 9
    for k in range(n):
        a0 = math.pi * k / n
        a1 = math.pi * (k + 1) / n
        ri, ro = 19.0, 27.0
        pts = [(ri * math.cos(a0), ri * math.sin(a0)), (ro * math.cos(a0), ro * math.sin(a0)),
               (ro * math.cos(a1), ro * math.sin(a1)), (ri * math.cos(a1), ri * math.sin(a1))]
        blk = M.extrude(pts, 9.0).rotate('x', 90).translate(0, 4.5, 30.0)
        m.add(blk, 'red' if k % 2 == 0 else 'cream', 'arch%d' % k)
    # the opening: below the arch down to the plinth
    if open_:
        rings = [248, 249, 250, 251] * 3
        for k, idx in enumerate(rings):
            r = 19.0 * (1.0 - k / len(rings)) + 0.6
            disc = M.disc(r, 24).rotate('x', 90).translate(0, 0.4 + 0.15 * k, 30.0)
            m.add(disc, _ring_material(idx), 'ring%d' % k, edge=False, shadow=False)
            lower = M.box(2 * r, 0.2, 28.0).translate(0, 0.4 + 0.15 * k, 2.0)
            m.add(lower, _ring_material(idx), 'ringlow%d' % k, edge=False, shadow=False)
    else:
        for k in range(6):
            x = -16.0 + 6.4 * k
            h = 28.0 + math.sqrt(max(0.0, 19.0 ** 2 - (x + 3.2) ** 2))
            m.add(M.box(6.0, 2.0, h - 2.0, bevel=0.3).translate(x + 3.2, 0, 2.0), 'nut' if k % 2 else 'oak',
                  'door%d' % k)
        m.add(M.sphere(1.4, 8).translate(6.0, 1.4, 20.0), 'yellow', 'handle')
    return m


# Skeletons of dead figures ----------------------------------------------------------------------------------------------


def skeleton(decayed):
    look = P.Look(coat='stone' if decayed else 'blue', sash='cream' if not decayed else 'stone',
                  skin='cream' if decayed else 'skin', hat='none', eyes=not decayed)
    fig = P.figure(look, P.Pose(arm_l=P.Arm(pitch=80, spread=40), arm_r=P.Arm(pitch=100, spread=30)))
    m = fig.rotate('y', 90.0)  # lying, head to the east
    lo, _ = m.bounds()
    m = m.translate(-4.0, 0, -lo[2]).scale(0.8)
    if decayed:
        m = trees.flatten_ground(m.translate(0, 0, -1.2))
    return m.rotate('z', -15.0)


# Mission objects (MIS0-5BOBS.LST) ---------------------------------------------------------------------------------------


def _boat(length, width, depth, material='blue'):
    """Toy boat: an extruded hull with pointed bow and stern, a deck board and a rim."""
    L, W = length / 2.0, width / 2.0
    outline = [(L, 0.0), (L * 0.55, W), (-L * 0.6, W * 0.92), (-L, W * 0.4), (-L, -W * 0.4), (-L * 0.6, -W * 0.92),
               (L * 0.55, -W)]
    m = M.Model()
    m.add(M.extrude([(x * 0.86, y * 0.8) for x, y in outline], depth * 0.4), material, 'keel')
    m.add(M.extrude(outline, depth * 0.6).translate(0, 0, depth * 0.4), material, 'hull')
    m.add(M.extrude([(x * 0.85, y * 0.78) for x, y in outline], 0.5).translate(0, 0, depth - 0.3), 'oak', 'deck',
          edge=False)
    m.add(M.box(length * 0.12, width * 0.7, 1.2).translate(-L * 0.2, 0, depth), 'birch', 'bench')
    return m


def stranded_ship():
    m = _boat(46.0, 18.0, 9.0)
    m.add(M.tube((2, 0, 9), (2, 0, 28), 0.9, 6), 'nut', 'mast', thin=True)
    m.add(M.tube((2, 0, 28), (-8, 4, 33), 0.8, 6), 'nut', 'mast_broken', thin=True)
    m = m.rotate('x', -16.0)
    lo, _ = m.bounds()
    return m.translate(0, 0, -lo[2]).rotate('z', -18.0)


def stalagmites(v):
    """Seven variants of turned stone spires (MIS1BOBS 2v)."""
    specs = (
        [(0, 0, 4.5, 22)],
        [(0, 0, 4.0, 32), (5, 3, 2.6, 16)],
        [(0, 0, 4.2, 48), (-4, 4, 2.4, 20)],
        [(0, 0, 4.6, 52), (6, 3, 3.0, 26), (-4, 5, 2.0, 14)],
        [(-6, 0, 4.8, 50), (6, -2, 4.2, 40), (1, 6, 2.6, 22)],
        [(-10, 0, 5.2, 58), (6, -4, 5.0, 50), (12, 5, 3.0, 26), (-2, 8, 3.2, 30)],
        [(-6, -2, 6.0, 54), (8, 0, 4.4, 40), (-12, 8, 3.0, 22), (2, 8, 3.4, 30)],
    )[v]
    m = M.Model()
    for k, (x, y, r, h) in enumerate(specs):
        prof = [(r * 1.25, 0.0)]
        rings = max(2, int(h // 9))
        for j in range(rings):
            z = h * (j + 0.6) / (rings + 1)
            rr = r * (1.0 - z / h * 0.85)
            prof += [(rr, z - 1.4), (rr * 1.12, z)]
        prof += [(0.0, h)]
        m.add(M.lathe(prof, 12).translate(x, y, 0), mat.get('stone').variant(lo=0.15 + 0.05 * (k % 2), hi=0.95),
              'spire%d' % k)
    return m


def dead_tree(v):
    m = M.Model()
    h = 30.0 if v == 0 else 38.0
    m.add(M.lathe([(4.0, 0.0), (2.8, 1.5), (2.2, 8.0), (1.4, h)], 10), GREY_WOOD, 'trunk')
    branches = ([((0, 0, 14), (-11, 2, 22)), ((0, 0, 20), (10, -1, 30)), ((0, 0, 25), (-6, 3, 33)),
                 ((-7, 1, 19), (-12, 0, 17))] if v == 0 else
                [((0, 0, 18), (12, 2, 26)), ((0, 0, 24), (-10, -2, 34)), ((0, 0, 30), (6, 4, 40)),
                 ((7, 1, 22), (13, 0, 30)), ((-6, -1, 30), (-14, 1, 30))])
    for k, (a, b) in enumerate(branches):
        m.add(M.tube(a, b, 1.1, 6, r1=0.5), GREY_WOOD, 'branch%d' % k, thin=True)
    return m


def _bone(p0, p1, r):
    m = M.Model()
    m.add(M.tube(p0, p1, r * 0.55, 8), BONE, 'shaft')
    for p in (p0, p1):
        for s in (-1.0, 1.0):
            m.add(M.sphere(r, 8).translate(p[0], p[1] + s * r * 0.6, p[2] - r), BONE, 'knob', edge=False)
    return m


def bones():
    m = M.Model()
    for k, (a, b, r) in enumerate((((-20, -4, 2.0), (-4, 4, 2.0), 2.2), ((0, -6, 1.8), (16, 0, 1.8), 2.0),
                                   ((-10, 8, 1.6), (6, 12, 1.6), 1.8), ((10, 8, 1.4), (22, 4, 1.4), 1.6))):
        m.extend(_bone(a, b, r))
    m.add(M.sphere(6.0, 14).translate(-26, 2, 0), BONE, 'skull')
    for s in (-1.0, 1.0):
        m.add(M.sphere(1.3, 6).translate(-23.0, 2 + s * 2.2, 7.6), 'black', 'eyehole', edge=False)
    return m


def tent():
    m = M.Model()
    n = 6
    for k in range(n):
        seg = M.gable(40.0 / n, 34.0, 24.0, thickness=0.6).translate(-20.0 + (k + 0.5) * 40.0 / n, 0, 0)
        m.add(seg, 'red' if k % 2 == 0 else 'cream', 'stripe%d' % k)
    m.add(M.tube((-22, 0, 0), (-22, 0, 27), 0.6, 6), 'nut', 'pole', thin=True)
    m.add(M.tube((22, 0, 0), (22, 0, 27), 0.6, 6), 'nut', 'pole', thin=True)
    m.add(M.extrude([(-6, 0), (6, 0), (0, 14)], 0.4).rotate('x', 90).translate(20.6, 0, 0), 'black', 'door',
          edge=False)
    return m.rotate('z', -20.0)


def _wall(m, x0, y0, x1, y1, height, holes, tag, block=6.0):
    """Wall of stone blocks from (x0, y0) to (x1, y1); holes: set of (course, k) left out."""
    ln = math.hypot(x1 - x0, y1 - y0)
    yaw = math.degrees(math.atan2(y1 - y0, x1 - x0))
    n = max(1, int(round(ln / block)))
    courses = int(height // 4.0)
    for c in range(courses):
        off = 0.5 if c % 2 else 0.0
        for k in range(n):
            if (c, k) in holes:
                continue
            t = (k + 0.5 + off) / n
            if t > 1.0:
                continue
            cut = height - c * 4.0
            if cut < 4.0:
                continue
            x = x0 + (x1 - x0) * t
            y = y0 + (y1 - y0) * t
            b = M.box(ln / n - 0.4, 5.0, 3.8, bevel=0.5).rotate('z', yaw).translate(x, y, c * 4.0)
            tone = 'stone' if (c + k) % 3 else mat.get('stone').variant(lo=0.1, hi=0.8)
            m.add(b, tone, '%s%d_%d' % (tag, c, k))


def _ruin_holes(n_courses, n, seed, ragged):
    """Deterministic broken top: a column k keeps h(k) courses."""
    holes = set()
    for k in range(n):
        keep = n_courses - int((math.sin(k * 1.9 + seed) * 0.5 + 0.5) * ragged)
        for c in range(keep, n_courses):
            holes.add((c, k))
    return holes


def ruin(kind):
    m = M.Model()
    if kind == 'guardhouse':
        size, height = 28.0, 34.0
    elif kind == 'tower':
        size, height = 26.0, 52.0
    else:
        size, height = 46.0, 44.0
    m.add(M.box(size + 10, size + 10, 1.5, bevel=0.5), mat.get('moss'), 'ground', shadow=False, edge=False)
    h = size / 2
    courses = int(height // 4.0)
    walls = ((-h, -h, h, -h), (h, -h, h, h), (-h, -h, -h, h), (-h, h, h, h))
    for w, (x0, y0, x1, y1) in enumerate(walls):
        n = max(1, int(round(math.hypot(x1 - x0, y1 - y0) / 6.0)))
        ragged = courses * (0.7 if w == 3 else 0.45)
        holes = _ruin_holes(courses, n, w * 1.3 + len(kind), ragged)
        if w == 3:  # front wall: a gap for the door
            for c in range(min(courses, 5)):
                holes.add((c, n // 2))
        _wall(m, x0, y0, x1, y1, height if w < 3 else height * 0.6, holes, 'w%d' % w)
    if kind == 'castle':
        for x, y in ((-h, -h), (h, -h), (-h, h), (h, h)):
            m.add(M.lathe([(8.0, 0.0), (7.4, 2.0), (7.0, height * (0.9 if y < 0 else 0.55))], 14).translate(x, y, 0),
                  'stone', 'corner')
    for k, (x, y) in enumerate(((h + 6, 4), (-h - 4, 8), (4, h + 7))):
        m.add(M.box(5.0, 5.0, 3.6, bevel=0.5).rotate('z', 25 * k).translate(x, y, 0), 'stone', 'rubble%d' % k)
    return m.rotate('z', -12.0)


def cross():
    m = M.Model()
    m.add(M.box(4.0, 3.0, 1.2, bevel=0.3), 'stone', 'foot', shadow=False)
    m.add(M.box(1.8, 1.8, 18.0, bevel=0.3).translate(0, 0, 1.0), 'oak', 'beam')
    m.add(M.box(10.0, 1.8, 1.8, bevel=0.3).translate(0, 0, 13.0), 'oak', 'arm')
    return m.rotate('z', -20.0)


def angler_with_boat():
    m = _boat(26.0, 10.0, 5.0, 'teal').rotate('z', -15.0).translate(-6, -2, 0)
    look = P.Look(coat='green', sash='cream', hat='brim', hat_material='yellow')
    fig = P.figure(look, P.Pose(arm_r=P.Arm(pitch=70, spread=6), arm_l=P.Arm(pitch=20, spread=10)))
    m.extend(fig.turn(iso.DIR_YAW[iso.SE]).translate(14, 6, 0))
    m.add(M.tube((15, 9, 9), (26, 14, 17), 0.35, 4), 'nut', 'rod', thin=True)
    return m


def wood_pile():
    m = M.Model()
    for k, (y, z) in enumerate(((-3.0, 1.6), (0.0, 1.6), (3.0, 1.6), (-1.5, 4.3), (1.5, 4.3), (0.0, 7.0))):
        m.extend(_log((-6.0, y, z), (6.0, y + 1.0, z), 1.55, 'birch' if k % 2 else 'oak'))
    return m.rotate('z', -25.0)


def whale_bones(head_left):
    m = M.Model()
    m.extend(_bone((-26, 0, 1.6), (22, 0, 1.6), 1.6))  # spine
    for k in range(7):
        x = -16.0 + 6.0 * k
        r = 9.0 - abs(k - 2.5) * 1.3
        for s in (-1.0, 1.0):
            pts = [(x, s * 1.0, 2.0), (x + 1.0, s * r * 0.8, r * 0.9), (x + 2.0, s * r, 0.6)]
            m.add(M.tube(pts[0], pts[1], 0.8, 6), BONE, 'rib', thin=True)
            m.add(M.tube(pts[1], pts[2], 0.7, 6), BONE, 'rib', thin=True)
    skull = M.lathe([(0.0, 0.0), (4.6, 1.0), (5.0, 4.0), (3.6, 7.0), (0.0, 8.0)], 12).scale(2.2, 1.0, 0.8)
    m.add(skull.translate(32, 0, 0), BONE, 'skull')
    if head_left:
        m = m.mirror_x()
    return m.rotate('z', -8.0)


def cave():
    m = M.Model()
    m.add(M.ellipsoid(28.0, 16.0, 18.0, 18).translate(0, -6, 0), ROCK, 'hill')
    m.add(M.ellipsoid(12.0, 10.0, 10.0, 14).translate(-20, 2, 0), ROCK.variant(lo=0.15, hi=0.85), 'rock_w')
    m.add(M.ellipsoid(10.0, 9.0, 8.0, 14).translate(22, 0, 0), ROCK.variant(lo=0.15, hi=0.85), 'rock_e')
    m.add(M.lathe([(0.0, 0.0), (7.0, 0.5), (7.5, 5.0), (5.0, 10.0), (0.0, 12.0)], 14).scale(1.0, 0.2, 1.0)
          .translate(0, 9.6, 0), 'black', 'mouth', edge=False, shadow=False)
    m.extend(_bush([(14, 6, 0, 3.0), (17, 8, 0, 2.4)]))
    return m


MIS = {
    ('DATA/MIS0BOBS.LST', 0): stranded_ship,
    ('DATA/MIS1BOBS.LST', 30): bones,
    ('DATA/MIS2BOBS.LST', 0): tent,
    ('DATA/MIS2BOBS.LST', 2): lambda: ruin('guardhouse'),
    ('DATA/MIS2BOBS.LST', 4): lambda: ruin('tower'),
    ('DATA/MIS2BOBS.LST', 6): lambda: ruin('castle'),
    ('DATA/MIS2BOBS.LST', 8): cross,
    ('DATA/MIS3BOBS.LST', 0): angler_with_boat,
    ('DATA/MIS4BOBS.LST', 0): wood_pile,
    ('DATA/MIS5BOBS.LST', 0): lambda: whale_bones(False),
    ('DATA/MIS5BOBS.LST', 2): lambda: whale_bones(True),
    ('DATA/MIS5BOBS.LST', 4): cave,
}
for _v in range(7):
    MIS[('DATA/MIS1BOBS.LST', 2 * _v)] = (lambda v=_v: stalagmites(v))
for _v in range(2):
    MIS[('DATA/MIS1BOBS.LST', 20 + 2 * _v)] = (lambda v=_v: dead_tree(v))
