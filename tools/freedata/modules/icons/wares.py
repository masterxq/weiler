# SPDX-License-Identifier: GPL-2.0-or-later
"""The wares of Spandorf: one toy model per GoodType, rendered as interface icon (MAP_0_Z 2250 + ware), as the stack
at flags and building sites (2200 + ware) and as the load of donkeys and boats (2350 + ware).

model(gt) builds a ware in the *picture frame*: x right, z up, the front towards +y, standing on z = 0 around the
origin, about 10-14 units (game pixels) large, i.e. the size a porter carries. Two poses derive from it:

    icon(gt)     turned to the camera (common.facing) with a slight three-quarter turn: the interface icon
    ground(gt)   as the ware lies on the map (flat things lie down, upright things stand), seen by the game camera

AP12 (porters, donkeys, boats) should reuse model()/ground() for the carried wares, so that a ware looks the same in
the store, at the flag and on the porter's shoulder.

Design rules (PLAN 2.2, AP11): every ware has its own silhouette and at most three or four colours; similar raw
materials differ in colour *and* shape (ore: rust-red rounded lumps with grey grains, coal: black angular lumps,
gold: shiny yellow nuggets, building blocks: grey toy blocks of different shapes); tools differ in the head and in
the colour of the handle; water is blue (filled bucket and a drop), the bucket is empty and dark inside.
"""

import math

from freedata import material as mat, mesh as M

from ..buildings import extras
from .common import facing

# GoodType (gameTypes/GoodTypes.h)
(BEER, TONGS, HAMMER, AXE, SAW, PICKAXE, SHOVEL, CRUCIBLE, ROD, SCYTHE, BUCKET, WATER, CLEAVER, ROLLINGPIN, BOW, BOAT,
 SWORD, IRON, FLOUR, FISH, BREAD, SHIELD_ROMANS, WOOD, BOARDS, STONES, SHIELD_VIKINGS, SHIELD_AFRICANS, GRAIN, COINS,
 GOLD, IRONORE, COAL, MEAT, HAM, SHIELD_JAPANESE) = range(35)
#: Number of wares with graphics in MAP_0_Z (the addon wares 35-39 come from other archives)
COUNT = 35
SHIELDS = (SHIELD_ROMANS, SHIELD_VIKINGS, SHIELD_AFRICANS, SHIELD_JAPANESE)
TOOLS = (TONGS, HAMMER, AXE, SAW, PICKAXE, SHOVEL, CRUCIBLE, ROD, SCYTHE, CLEAVER, ROLLINGPIN, BOW)

# Materials -----------------------------------------------------------------------------------------------------------

#: Bright tool steel (the plain 'iron' is too dark on the dark interface)
STEEL = mat.get('iron').variant('steel', lo=0.3, hi=1.0, spec=0.6)
EDGE = mat.get('iron').variant('edge', lo=0.6, hi=1.0, spec=0.7)
HANDLE = mat.get('birch').variant('handle', lo=0.2, hi=0.95)
GLOW = mat.get('yellow').variant('glow', lo=0.55, hi=1.0, ambient=0.75, diffuse=0.25, ao=0.0, spec=0.3)
GLOW_RIM = mat.get('orange').variant('glow_rim', lo=0.45, hi=0.95, ambient=0.6, diffuse=0.3, ao=0.0)
WATER_M = mat.get('blue').variant('water', lo=0.35, hi=1.0, spec=0.6)
COAL_M = mat.get('black').variant('coal_lump', spec=0.9, shininess=8)
ORE_M = mat.get('orange').variant('ore_lump', lo=0.12, hi=0.62, spec=0.2)
ORE_GRAIN = mat.get('slate').variant('ore_grain', lo=0.6, hi=1.0, spec=0.6)
GOLD_M = mat.get('gold_metal').variant('nugget', lo=0.3, hi=1.0, spec=0.8, shininess=20)
COIN_M = mat.get('gold_metal').variant('coin', lo=0.25, hi=1.0, spec=0.7)
BLOCK = mat.get('stone').variant('block', lo=0.35, hi=1.0)
BLOCK_SAND = mat.get('sand').variant('block_sand', lo=0.3, hi=0.95)
FLOUR_M = mat.get('plaster').variant('flour', lo=0.45, hi=1.0)
SACK = mat.get('cream').variant('sack', lo=0.0, hi=0.85, spec=0.05, grain=0.04, grain_scale=2.5)
CRUST = mat.get('orange').variant('crust', lo=0.15, hi=0.75, spec=0.2)
CRUMB = mat.get('birch').variant('crumb', lo=0.55, hi=1.0, grain=0.0)
MEAT_M = mat.get('red').variant('meat', lo=0.2, hi=0.85, spec=0.25)
FAT = mat.get('cream').variant('fat', lo=0.2, hi=0.9)
BONE = mat.get('cream').variant('bone', lo=0.35, hi=1.0)
PIG = extras.PIG
BARK = mat.get('oak').variant('bark', lo=0.05, hi=0.7, grain=0.12, grain_scale=1.4)
LOG_END = mat.get('birch').variant('log_end', lo=0.45, hi=1.0, grain=0.0)
PLANK = mat.get('birch').variant('plank', lo=0.25, hi=1.0)
BOTTLE = mat.get('teal').variant('bottle', spec=0.6, shininess=24)
FISH_M = mat.get('blue').variant('fish', lo=0.15, hi=0.95, spec=0.5)
FISH_BELLY = mat.get('glass').variant('fish_belly', lo=0.45, hi=1.0, spec=0.4)
BUCKET_WOOD = mat.get('oak').variant('bucket', lo=0.15, hi=0.95)
INSIDE = mat.get('nut').variant('inside', lo=0.0, hi=0.45, grain=0.0)


# Building blocks of the models ---------------------------------------------------------------------------------------

def plate(poly, depth):
    """Flat part from a polygon [(x, z), ...] in the picture plane, `depth` thick, centred on y = 0."""
    return M.extrude(poly, depth).rotate('x', 90).translate(0, depth / 2.0, 0)


def arc_points(cx, cz, r, a0, a1, n):
    """Points on a circle in the picture plane from angle a0 to a1 (degrees, 0 = +x, 90 = up)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def chain(m, pts, r, material, name, r1=None, thin=False):
    """Round bar along a polyline of (x, z) points in the picture plane (bows, blades, hooks); r tapers to r1."""
    n = len(pts) - 1
    r1 = r if r1 is None else r1
    for k, ((x0, z0), (x1, z1)) in enumerate(zip(pts, pts[1:])):
        ra = r + (r1 - r) * k / n
        rb = r + (r1 - r) * (k + 1) / n
        m.add(M.tube((x0, 0, z0), (x1, 0, z1), ra, 8, r1=rb), material, name, thin=thin)
        if k:
            m.add(M.sphere(ra, 8).translate(x0, 0, z0 - ra), material, name, edge=False, thin=thin)


def handle(m, length, r=0.6, material=HANDLE, knob=True):
    """Tool handle along +z from the origin (a turned knob at the lower end)."""
    m.add(M.tube((0, 0, 0.6), (0, 0, length), r, 8), material, 'handle')
    if knob:
        m.add(M.sphere(r * 1.35, 8).translate(0, 0, 0.0), material, 'knob', edge=False)


# Tools: built along +z (handle at the origin, head at the top) in the picture plane ---------------------------------

def tongs():
    m = M.Model()
    # two arms crossing at a rivet; long red grips below, short jaws above
    for s in (-1.0, 1.0):
        m.add(M.plank((s * 2.8, 0, 0.6), (-s * 0.3, 0, 8.2), 1.0, 0.8, up=(0, 1, 0)), STEEL, 'arm')
        m.add(M.plank((-s * 0.3, 0, 8.2), (s * 1.3, 0, 12.6), 1.3, 0.9, up=(0, 1, 0)), STEEL, 'jaw')
        m.add(M.tube((s * 2.8, 0, 0.4), (s * 1.6, 0, 4.4), 0.9, 8), 'red', 'grip')
    m.add(M.cylinder(0.9, 1.6, 10).rotate('x', 90).translate(0, 0.8, 8.2), 'yellow', 'rivet')
    return m


def hammer():
    m = M.Model()
    handle(m, 10.5, 0.65)
    m.add(M.box(7.0, 2.8, 3.2, bevel=0.5).translate(0, 0, 9.8), STEEL, 'head')
    m.add(M.box(1.2, 3.0, 3.4, bevel=0.3).translate(-3.2, 0, 9.7), EDGE, 'face', edge=False)
    return m


def axe():
    m = M.Model()
    handle(m, 12.0, 0.65, mat.get('oak').variant('axe_handle', lo=0.3, hi=1.0))
    # wedge blade to the left: narrow at the eye, wide curved edge
    m.add(plate([(-0.4, 8.6), (-0.4, 11.4), (-5.2, 13.4), (-6.0, 9.9), (-5.2, 6.4)], 1.0), STEEL, 'blade')
    m.add(plate([(-4.6, 13.1), (-6.0, 9.9), (-4.6, 6.7), (-5.4, 6.4), (-6.8, 9.9), (-5.4, 13.4)], 1.1), EDGE, 'edge',
          edge=False)
    m.add(M.box(2.0, 1.8, 3.6, bevel=0.3).translate(0.2, 0, 8.2), STEEL, 'eye')
    return m


def saw():
    m = M.Model()
    # hand saw: a tapering blade with teeth, the wooden grip at the wide end (bottom)
    teeth = []
    n = 7
    for k in range(n):
        z0 = 3.0 + 10.0 * k / n
        teeth += [(2.4 - 0.9 * k / n, z0), (3.2 - 0.9 * k / n, z0 + 0.7)]
    poly = [(-1.6, 3.0)] + teeth + [(1.6, 13.6), (-0.4, 13.6)]
    m.add(plate(poly, 0.6), STEEL, 'blade')
    m.add(M.sphere(0.5, 6).rotate('x', 90).translate(0.3, 0.4, 12.6), 'black', 'hole', edge=False, thin=True)
    grip = [(-2.4, -0.6), (2.6, -0.6), (2.6, 3.4), (-2.4, 3.4)]
    m.add(plate(grip, 1.8), 'red', 'grip')
    m.add(plate([(-1.0, 0.4), (1.4, 0.4), (1.4, 2.2), (-1.0, 2.2)], 2.2), 'black', 'grip_hole', edge=False)
    return m


def pickaxe():
    m = M.Model()
    handle(m, 11.5, 0.65)
    # curved double pointed head across the top
    for s in (-1.0, 1.0):
        pts = [(0.0, 11.2), (s * 2.6, 11.4), (s * 4.8, 10.6), (s * 6.4, 9.0)]
        chain(m, pts, 1.05, STEEL, 'head', r1=0.25)
    m.add(M.box(2.2, 2.0, 2.4, bevel=0.4).translate(0, 0, 10.0), STEEL, 'eye')
    return m


def shovel():
    m = M.Model()
    # T grip on top, long handle, broad pointed blade at the bottom
    m.add(M.tube((0, 0, 4.6), (0, 0, 13.0), 0.6, 8), HANDLE, 'handle')
    m.add(M.tube((-1.8, 0, 13.4), (1.8, 0, 13.4), 0.65, 8), 'black', 'grip')
    m.add(M.tube((0, 0, 12.6), (0, 0, 13.4), 0.6, 8), HANDLE, 'grip_post', edge=False)
    blade = [(-2.9, 5.2), (2.9, 5.2), (3.0, 2.0), (1.6, 0.0), (0.0, -0.6), (-1.6, 0.0), (-3.0, 2.0)]
    m.add(plate(blade, 0.7), STEEL, 'blade')
    m.add(M.box(1.8, 1.0, 1.8, bevel=0.3).translate(0, 0, 4.6), STEEL, 'socket')
    return m.translate(0, 0, 0.6)


def crucible():
    m = M.Model()
    # a squat clay crucible with molten metal glowing at the top, standing (no handle: not a bucket)
    body = M.lathe([(0.0, 0.0), (2.4, 0.0), (3.0, 0.6), (4.6, 6.2), (5.0, 6.8), (4.4, 7.0)], 16, caps=False)
    m.add(body, mat.get('stone').variant('crucible', lo=0.3, hi=0.95, spec=0.15), 'body')
    m.add(M.disc(4.4, 16).translate(0, 0, 6.8), GLOW, 'melt', edge=False)
    # spout on the left
    m.add(M.lathe([(1.0, 0.0), (0.4, 1.8)], 8).rotate('y', -70).translate(-4.6, 0, 6.2), 'slate', 'spout')
    # sparks above
    for (x, z, r) in ((0.6, 9.0, 0.55), (-1.6, 10.2, 0.45), (1.8, 10.8, 0.4)):
        m.add(M.sphere(r, 6).translate(x, 0.5, z), GLOW, 'spark', edge=False, thin=True)
    return m


def rod():
    m = M.Model()
    # bamboo rod from bottom left to the top right, reel near the grip, line and a red-and-white float
    a, b = (-5.0, 0.0), (4.6, 13.4)
    m.add(M.tube((a[0], 0, a[1]), (b[0], 0, b[1]), 0.55, 8, r1=0.3), mat.get('straw').variant('bamboo', lo=0.35),
          'rod')
    for t in (0.33, 0.62, 0.86):
        x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        m.add(M.sphere(0.62 - 0.2 * t, 6).translate(x, 0, z - 0.6), 'oak', 'node', edge=False)
    m.add(M.tube((a[0], 0, a[1]), (a[0] + 1.4, 0, a[1] + 2.0), 0.85, 8), 'nut', 'grip')
    m.add(M.cylinder(1.3, 0.9, 12).rotate('x', 90).translate(-3.2, 0.9, 3.4), 'red', 'reel')
    m.add(M.tube((b[0], 0, b[1]), (b[0], 0, 5.4), 0.14, 4), 'black', 'line', thin=True)
    m.add(M.sphere(1.3, 10).scale(1.0, 1.0, 0.75).translate(b[0], 0, 3.2), 'red', 'float')
    m.add(M.sphere(1.3, 10).scale(1.0, 1.0, 0.75).translate(b[0], 0, 4.3), 'cream', 'float_top')
    m.add(M.tube((b[0], 0, 3.2), (b[0], 0, 1.4), 0.14, 4), 'black', 'line', thin=True)
    chain(m, [(b[0], 1.4), (b[0] - 0.2, 0.4), (b[0] - 1.0, 0.4), (b[0] - 1.1, 1.0)], 0.22, EDGE, 'hook', thin=True)
    return m


def scythe():
    m = M.Model()
    # long snath (slightly curved) with two grips; a broad crescent blade sweeps from its top to the left
    snath = [(1.2, 0.0), (0.5, 4.6), (0.0, 9.4), (0.0, 13.6)]
    chain(m, snath, 0.6, mat.get('oak').variant('snath', lo=0.3, hi=1.0), 'snath')
    m.add(M.tube((0.5, 0, 4.4), (2.8, 0, 5.4), 0.5, 6), HANDLE, 'grip')
    m.add(M.tube((0.0, 0, 9.4), (2.2, 0, 10.4), 0.5, 6), HANDLE, 'grip')
    cx, cz, r = -1.0, 3.4, 10.6
    n = 8
    outer = arc_points(cx, cz, r, 82, 158, n)
    inner = []
    for k, (x, z) in enumerate(outer):
        w = 3.0 * (1.0 - k / n) ** 0.8
        d = math.hypot(x - cx, z - cz)
        inner.append((x - (x - cx) / d * w, z - (z - cz) / d * w))
    m.add(plate(outer + inner[::-1][1:], 0.6), STEEL, 'blade')
    m.add(plate(inner[:-1] + [(x - (x - cx) * 0.06, z - (z - cz) * 0.06) for x, z in inner[:-1]][::-1], 0.7), EDGE,
          'edge', edge=False)
    m.add(M.box(1.6, 1.4, 1.8, bevel=0.3).translate(0.0, 0, 12.4), STEEL, 'ring')
    return m


def cleaver():
    m = M.Model()
    # broad rectangular blade with a hole, short red handle
    m.add(M.tube((0, 0, 0.6), (0, 0, 5.4), 0.85, 8), 'red', 'handle')
    m.add(M.sphere(1.0, 8).translate(0, 0, 0), 'red', 'knob', edge=False)
    m.add(M.box(1.6, 1.4, 1.2, bevel=0.3).translate(0, 0, 5.2), STEEL, 'bolster')
    blade = [(-1.6, 6.2), (6.2, 6.2), (6.6, 13.4), (-1.6, 13.4)]
    m.add(plate(blade, 0.8), STEEL, 'blade')
    m.add(plate([(5.4, 6.2), (6.2, 6.2), (6.6, 13.4), (5.8, 13.4)], 0.9), EDGE, 'edge', edge=False)
    m.add(M.cylinder(0.75, 1.0, 10).rotate('x', 90).translate(0.2, 0.5, 11.8), 'black', 'hole', edge=False)
    return m


def rollingpin():
    m = M.Model()
    m.add(M.lathe([(0.0, 2.6), (2.2, 2.8), (2.3, 3.4), (2.3, 11.6), (2.2, 12.2), (0.0, 12.4)], 16), 'birch', 'roll')
    for z0, z1 in ((0.0, 2.6), (12.4, 15.0)):
        m.add(M.lathe([(0.7, z0), (1.0, (z0 + z1) / 2), (0.7, z1)], 10), 'red', 'grip')
    return m


def bow():
    m = M.Model()
    # bow standing upright, open to the right, string and an arrow across
    pts = arc_points(-6.0, 7.0, 9.0, -50, 50, 8)
    chain(m, pts, 0.75, 'red', 'bow', r1=0.75)
    chain(m, arc_points(-6.0, 7.0, 9.0, -8, 8, 2), 1.0, 'yellow', 'bow_grip')
    top, bot = pts[-1], pts[0]
    m.add(M.tube((top[0], 0, top[1]), (bot[0], 0, bot[1]), 0.15, 4), 'cream', 'string', thin=True)
    # arrow
    m.add(M.tube((top[0] - 2.4, 0.6, 7.0), (5.0, 0.6, 7.0), 0.28, 6), HANDLE, 'arrow', thin=True)
    m.add(M.lathe([(0.9, 0.0), (0.0, 2.2)], 6).rotate('y', 90).translate(5.0, 0.6, 7.0), STEEL, 'tip')
    for s in (-1.0, 1.0):
        m.add(plate([(top[0] - 2.4, 7.0), (top[0] - 0.6, 7.0), (top[0] - 1.4, 7.0 + s * 1.5),
                     (top[0] - 3.2, 7.0 + s * 1.5)], 0.25).translate(0, 0.6, 0), 'cream', 'feather', thin=True)
    return m


# Other wares ---------------------------------------------------------------------------------------------------------

def beer():
    m = M.Model()
    # a bottle of fizz: green glass, cream label, red swing top, bubbles
    m.add(M.lathe([(2.4, 0.0), (2.6, 0.6), (2.6, 6.6), (1.2, 9.0), (0.95, 11.2), (1.1, 11.6)], 16), BOTTLE, 'bottle')
    m.add(M.lathe([(2.75, 2.2), (2.75, 5.4)], 16, caps=False), 'cream', 'label', edge=False)
    m.add(M.lathe([(0.0, 11.4), (1.15, 11.6), (1.2, 12.6), (0.0, 12.9)], 10), 'red', 'cap')
    for s in (-1.0, 1.0):
        m.add(M.tube((s * 1.15, 0, 10.6), (s * 1.15, 0, 12.2), 0.18, 4), 'iron', 'wire', thin=True, edge=False)
    for (x, z, r) in ((3.8, 9.0, 0.6), (4.4, 11.2, 0.45), (3.4, 12.8, 0.38)):
        m.add(M.sphere(r, 8).translate(x, 0, z), mat.get('glass').variant('bubble', lo=0.5), 'bubble', edge=False)
    return m


def _bucket(m, inside=True):
    prof = [(3.0, 0.0), (3.6, 7.4)]
    m.add(M.lathe(prof, 16, caps=False), BUCKET_WOOD, 'bucket')
    m.add(M.disc(3.0, 16, down=True), BUCKET_WOOD, 'bottom', edge=False)
    for z in (1.4, 6.0):
        r = 3.0 + 0.6 * z / 7.4
        m.add(M.lathe([(r + 0.2, z - 0.45), (r + 0.25, z + 0.45)], 16), 'iron', 'hoop', edge=False)
    # the handle stands up behind
    pts = arc_points(0.0, 7.4, 3.7, 0, 180, 8)
    chain(m, pts, 0.32, 'iron', 'bail', thin=True)
    if inside:
        m.add(M.lathe([(3.5, 7.0), (0.0, 7.0)], 16, caps=False), INSIDE, 'inside', edge=False)


def bucket():
    m = M.Model()
    _bucket(m)
    return m.rotate('x', 18.0)


def water():
    m = M.Model()
    _bucket(m, inside=False)
    # full to the brim, a dome of water and a big drop above
    m.add(M.lathe([(3.5, 7.0), (3.0, 7.8), (0.0, 8.2)], 16), WATER_M, 'water', edge=False)
    drop = M.lathe([(0.0, 0.0), (1.6, 0.5), (2.1, 1.8), (1.6, 3.2), (0.6, 4.6), (0.0, 5.6)], 12)
    m.add(drop.translate(3.2, 0, 9.4), WATER_M, 'drop')
    return m.rotate('x', 18.0)


def boat():
    m = M.Model()
    # small toy sailing dinghy seen from the side: blue hull with raised bow and stern, cream stripe, mast and sail
    L, W, D = 13.0, 5.0, 3.6
    outline = [(L / 2, 0.0), (L * 0.3, W / 2), (-L * 0.38, W * 0.46), (-L / 2, W * 0.18), (-L / 2, -W * 0.18),
               (-L * 0.38, -W * 0.46), (L * 0.3, -W / 2)]

    def sheer(mesh, lift=2.0):
        v = mesh.v.copy()
        v[:, 2] += (v[:, 2] / max(v[:, 2].max(), 1e-9)) * lift * (v[:, 0] / (L / 2.0)) ** 2
        return M.Mesh(v, mesh.f, mesh.n, mesh.uvw)
    m.add(M.extrude([(x * 0.8, y * 0.65) for x, y in outline], D * 0.5), 'blue', 'keel')
    m.add(sheer(M.extrude(outline, D * 0.5).translate(0, 0, D * 0.45)), 'blue', 'hull')
    m.add(sheer(M.extrude([(x * 1.03, y * 1.05) for x, y in outline], 0.8).translate(0, 0, D * 0.9)), 'cream', 'rim')
    m.add(M.extrude([(x * 0.84, y * 0.76) for x, y in outline], 0.3).translate(0, 0, D * 0.9), 'oak', 'deck',
          edge=False)
    m.add(M.tube((0.6, 0, D), (0.6, 0, D + 11.0), 0.4, 6), 'nut', 'mast', thin=True)
    m.add(plate([(1.2, D + 2.2), (7.0, D + 2.2), (1.2, D + 10.6)], 0.4), 'cream', 'sail')
    m.add(plate([(-0.2, D + 3.0), (-0.2, D + 9.6), (-4.6, D + 3.0)], 0.4), 'red', 'jib')
    return m


def sword():
    m = M.Model()
    # sabre: red grip, golden guard, a long curved blade to the top
    m.add(M.tube((0, 0, 0.6), (0, 0, 3.6), 0.7, 8), 'red', 'grip')
    m.add(M.sphere(0.95, 8).translate(0, 0, -0.2), 'yellow', 'pommel')
    chain(m, [(0.0, 3.4), (-1.6, 4.0), (-2.4, 3.0)], 0.4, 'yellow', 'guard')
    m.add(M.box(3.8, 1.2, 0.8, bevel=0.25).translate(0.3, 0, 3.6), 'yellow', 'guard')
    pts = [(0.0, 4.2), (0.35, 7.0), (1.0, 9.8), (2.0, 12.4), (3.4, 14.6)]
    for k, ((x0, z0), (x1, z1)) in enumerate(zip(pts, pts[1:])):
        w = 1.6 * (1.0 - 0.18 * k)
        w1 = 1.6 * (1.0 - 0.18 * (k + 1)) if k < 3 else 0.2
        m.add(plate([(x0 - w / 2, z0), (x1 - w1 / 2, z1), (x1 + w1 / 2, z1 - (0.3 if k == 3 else 0.0)),
                     (x0 + w / 2, z0)], 0.55), EDGE if k % 2 else STEEL, 'blade', edge=False)
    return m


def iron():
    m = M.Model()
    # iron ingots (bars with sloped sides): two side by side, one across on top
    bar = M.lathe([(2.0, 0.0), (1.45, 1.9)], 4, smooth=False, phase=45).scale(2.3, 1.0, 1.0)
    m.add(bar.translate(0.0, -2.0, 0.0), STEEL, 'ingot')
    m.add(bar.translate(0.0, 2.0, 0.0), STEEL.variant(lo=0.2, hi=0.9), 'ingot')
    m.add(bar.rotate('z', 90).translate(0.0, 0.0, 1.9), STEEL.variant(lo=0.4, hi=1.0), 'ingot')
    return m


def flour():
    m = M.Model()
    # a fat cream sack tied at the neck, white flour at the open top, a blue band, a little heap of flour in front
    m.add(M.lathe([(3.4, 0.0), (4.4, 1.4), (4.6, 4.6), (4.0, 7.2), (2.4, 8.8), (1.9, 9.4)], 14), SACK, 'sack')
    m.add(M.lathe([(1.9, 9.2), (2.8, 10.2), (3.2, 11.0), (2.9, 11.2)], 14, caps=False), SACK, 'sack_top')
    m.add(M.lathe([(2.9, 10.9), (1.6, 11.8), (0.0, 12.2)], 14), FLOUR_M, 'flour', edge=False)
    m.add(M.lathe([(2.15, 8.9), (2.15, 9.7)], 14), 'red', 'tie', edge=False)
    m.add(M.lathe([(4.65, 3.0), (4.65, 4.4)], 14, caps=False), 'blue', 'band', edge=False)
    m.add(M.lathe([(2.6, 0.0), (1.4, 0.9), (0.0, 1.3)], 12).translate(3.6, 3.4, 0.0), FLOUR_M, 'heap')
    return m


def fish():
    m = M.Model()
    body = M.sphere(1.0, 14).scale(5.0, 1.6, 2.6)
    m.add(body.translate(-0.6, 0, 3.0), FISH_M, 'body')
    m.add(M.sphere(1.0, 12).scale(3.8, 1.5, 1.2).translate(-0.8, 0.25, 2.8), FISH_BELLY, 'belly', edge=False)
    m.add(plate([(3.8, 5.6), (7.4, 8.6), (6.2, 5.6), (7.4, 2.6)], 0.7), FISH_M, 'tail')
    m.add(plate([(-2.6, 7.4), (0.6, 9.0), (1.6, 7.6)], 0.5), FISH_M, 'fin')
    m.add(M.sphere(0.65, 8).translate(-3.8, 1.25, 5.6), 'cream', 'eye', edge=False)
    m.add(M.sphere(0.36, 6).translate(-3.9, 1.7, 5.9), 'black', 'pupil', edge=False, thin=True)
    return m


def bread():
    m = M.Model()
    m.add(M.sphere(1.0, 16).scale(6.2, 3.6, 3.4), CRUST, 'loaf')
    for k in (-1, 0, 1):
        m.add(M.box(1.0, 4.6, 0.7, bevel=0.2).rotate('z', 60).translate(k * 3.0, 0.2, 6.3), CRUMB, 'cut',
              edge=False)
    return m


def shield():
    m = M.Model()
    # heater shield: blue field, golden rim, a cream cross
    outline = [(-5.0, 13.0), (5.0, 13.0), (5.0, 7.0)] + arc_points(-1.5, 7.0, 6.5, 0, -62, 4)[1:] + \
        [(0.0, 0.6)] + [(-x, z) for x, z in reversed(arc_points(-1.5, 7.0, 6.5, 0, -62, 4)[1:])] + [(-5.0, 7.0)]
    rim = [(x * 1.14, 6.8 + (z - 6.8) * 1.12) for x, z in outline]
    m.add(plate(rim, 1.0), 'yellow', 'rim')
    m.add(plate(outline, 1.4), 'blue', 'field', edge=False)
    m.add(plate([(-0.9, 2.4), (0.9, 2.4), (0.9, 12.2), (-0.9, 12.2)], 1.8), 'cream', 'cross', edge=False)
    m.add(plate([(-4.0, 8.4), (4.0, 8.4), (4.0, 10.2), (-4.0, 10.2)], 1.8), 'cream', 'cross', edge=False)
    return m


def wood():
    m = M.Model()
    # three logs (bark and light cut ends facing the viewer)
    r = 2.4
    for (x, z) in ((-2.5, r), (2.5, r), (0.0, r + 2 * r * 0.86)):
        m.add(M.tube((x, -6.0, z), (x, 5.0, z), r, 12), BARK, 'log')
        m.add(M.disc(r * 0.86, 12).rotate('x', -90).translate(x, 5.05, z), LOG_END, 'end', edge=False)
        m.add(M.disc(r * 0.3, 8).rotate('x', -90).translate(x, 5.1, z), 'oak', 'core', edge=False, thin=True)
    return m


def boards():
    m = M.Model()
    # four planks in a stack, light wood, one slightly turned on top
    for k, (dz, turn, dx, dy) in enumerate(((0.0, 0.0, 0.0, 0.0), (1.5, 0.0, 0.8, 0.7), (3.0, 3.0, -0.4, -0.3),
                                            (4.5, -8.0, 0.6, 0.6))):
        tone = PLANK if k % 2 == 0 else PLANK.variant(lo=0.1, hi=0.8)
        m.add(M.box(14.0, 3.6, 1.3, bevel=0.35).rotate('z', turn).translate(dx, dy, dz), tone, 'plank')
    return m


def stones():
    m = M.Model()
    # toy building blocks: a cube, an arch block and a round tower piece
    m.add(M.box(5.0, 5.0, 5.0, bevel=0.5).translate(-3.2, 0.0, 0.0), BLOCK, 'cube')
    poly = [(1.0, 0.0)] + [(x, z) for x, z in reversed(arc_points(4.5, 0.0, 1.8, 0, 180, 6))] + \
        [(8.0, 0.0), (8.0, 4.6), (1.0, 4.6)]
    m.add(plate(poly, 4.2).translate(-0.2, 0.6, 0.0), BLOCK_SAND, 'arch')
    m.add(M.cylinder(2.2, 4.6, 12).translate(0.6, -0.6, 5.0), BLOCK, 'round')
    m.add(M.cone(2.6, 2.6, 12).translate(0.6, -0.6, 9.6), 'red', 'roof')
    return m


def grain():
    m = M.Model()
    # sheaf of grain: thin stalks bundled by a red band, a wide fan of long ears on top
    m.add(M.lathe([(2.2, 0.0), (1.4, 3.6), (1.4, 5.0), (2.4, 8.0)], 12, smooth=False),
          mat.get('straw').variant('stalks', lo=0.3), 'stalks')
    m.add(M.lathe([(1.65, 3.6), (1.65, 5.0)], 12), 'red', 'band')
    ear = mat.get('yellow').variant('ear', lo=0.25, hi=1.0)
    for k in range(11):
        a = math.radians(-70.0 + 140.0 * k / 10)
        y = 0.6 * ((k * 5) % 3 - 1)
        base = (math.sin(a) * 1.6, y, 7.6)
        tip = (math.sin(a) * 6.4, y, 7.6 + math.cos(a) * 6.0)
        m.add(M.tube(base, tip, 0.22, 4), mat.get('straw').variant('stalk', lo=0.4), 'stalk', thin=True,
              edge=False)
        e = M.sphere(1.0, 8).scale(0.8, 0.8, 2.1).rotate('y', math.degrees(a))
        m.add(e.translate(tip[0], tip[1], tip[2] - 1.6), ear, 'ear')
    return m


def coins():
    m = M.Model()
    # a stack of thalers and one standing in front
    for k in range(4):
        m.add(M.cylinder(3.0, 1.0, 16).translate(-1.6 + 0.2 * (k % 2), -0.6, 1.0 * k), COIN_M, 'coin')
    m.add(M.cylinder(3.8, 1.0, 18).rotate('x', 90).translate(2.6, 2.6, 3.9).rotate('z', -10), COIN_M, 'thaler')
    m.add(M.cylinder(2.6, 1.15, 18).rotate('x', 90).translate(2.6, 2.7, 3.9).rotate('z', -10),
          COIN_M.variant(lo=0.5, hi=1.0), 'relief', edge=False)
    m.add(M.box(0.8, 1.4, 3.4).translate(2.6, 3.3, 2.2).rotate('z', -10), COIN_M.variant(lo=0.15, hi=0.6), 'mark',
          edge=False)
    m.add(M.box(2.4, 1.4, 0.8).translate(2.6, 3.3, 5.2).rotate('z', -10), COIN_M.variant(lo=0.15, hi=0.6), 'mark',
          edge=False)
    return m


def _lumps(m, material, specs, smooth=False, name='lump', segments=7):
    for (x, y, z, r, sx, sz, rot) in specs:
        s = M.sphere(r, segments, smooth=smooth).scale(sx, 1.0, sz).rotate('z', rot)
        m.add(s.translate(x, y, z), material, name)


def gold():
    m = M.Model()
    # irregular faceted nuggets and a sparkle
    _lumps(m, GOLD_M, ((-2.8, 0.0, 0.0, 2.5, 1.3, 0.75, 20), (2.6, 0.4, 0.0, 2.1, 1.15, 0.8, -30),
                       (0.0, -0.4, 3.0, 2.2, 1.1, 0.85, 60), (4.4, 2.4, 0.0, 1.2, 1.2, 0.8, 10)),
           smooth=False, name='nugget', segments=6)
    for (x, z) in ((3.4, 8.4),):
        m.add(M.lathe([(0.0, -1.8), (0.6, 0.0), (0.0, 1.8)], 4, smooth=False).translate(x, 1.0, z), 'cream',
              'sparkle', edge=False)
        m.add(M.lathe([(0.0, -1.8), (0.6, 0.0), (0.0, 1.8)], 4, smooth=False).rotate('y', 90)
              .translate(x, 1.0, z), 'cream', 'sparkle', edge=False)
    return m


def iron_ore():
    m = M.Model()
    # rounded rust-red lumps with grey metal grains
    specs = ((-2.8, 0.0, 0.0, 2.8, 1.1, 0.85, 10), (2.8, 0.4, 0.0, 2.6, 1.15, 0.8, -25), (0.0, -0.6, 3.4, 2.6, 1.1, 0.9,
                                                                                            45))
    _lumps(m, ORE_M, specs, smooth=False, segments=7)
    for (x, y, z) in ((-3.0, 2.6, 2.4), (-1.6, 2.6, 1.0), (2.4, 2.8, 2.0), (3.8, 2.4, 1.0), (0.4, 1.8, 6.0),
                      (-0.8, 2.2, 4.6), (1.2, 2.2, 4.0)):
        m.add(M.sphere(0.55, 6, smooth=False).translate(x, y, z), ORE_GRAIN, 'grain', edge=False)
    return m


def coal():
    m = M.Model()
    # black angular lumps (few facets) with shiny faces
    specs = ((-3.0, 0.0, 0.0, 2.9, 1.15, 0.8, 15), (2.8, 0.2, 0.0, 2.6, 1.2, 0.8, -35), (-0.2, -0.4, 3.4, 2.6, 1.05,
                                                                                            0.95, 50))
    _lumps(m, COAL_M, specs, smooth=False, segments=5)
    return m


def meat():
    m = M.Model()
    # a leg of meat: red with a cream fat rim and a white bone
    m.add(M.sphere(1.0, 14).scale(4.6, 2.6, 3.4).rotate('y', -25).translate(-1.0, 0, 1.4), MEAT_M, 'meat')
    m.add(M.lathe([(2.6, 0.0), (2.6, 0.8)], 14).scale(1.0, 1.0, 1.0).rotate('y', 65).translate(2.0, 0, 6.0), FAT,
          'fat_end')
    m.add(M.tube((2.6, 0, 6.6), (6.0, 0, 9.0), 0.75, 8), BONE, 'bone')
    for s in (-1.0, 1.0):
        m.add(M.sphere(0.85, 8).translate(6.0 + 0.4 * s, 0.3 * s, 8.4 + 0.4 * s), BONE, 'bone_end', edge=False)
    return m


def ham():
    """The pig (GoodType Ham, named "Schwein" in Spandorf): the toy pig of the pigsty, seen from the side."""
    return extras.pig(1.25, 0, 1)


#: GoodType -> model builder (picture frame)
BUILDERS = {BEER: beer, TONGS: tongs, HAMMER: hammer, AXE: axe, SAW: saw, PICKAXE: pickaxe, SHOVEL: shovel,
            CRUCIBLE: crucible, ROD: rod, SCYTHE: scythe, BUCKET: bucket, WATER: water, CLEAVER: cleaver,
            ROLLINGPIN: rollingpin, BOW: bow, BOAT: boat, SWORD: sword, IRON: iron, FLOUR: flour, FISH: fish,
            BREAD: bread, WOOD: wood, BOARDS: boards, STONES: stones, GRAIN: grain, COINS: coins, GOLD: gold,
            IRONORE: iron_ore, COAL: coal, MEAT: meat, HAM: ham}
for _s in SHIELDS:
    BUILDERS[_s] = shield

#: Icon pose: (yaw, tilt, roll in the picture plane) per ware; tools lean 35-45 degrees, solid things turn a bit
_TOOL_ROLL = {TONGS: -30.0, HAMMER: -40.0, AXE: -35.0, SAW: -45.0, PICKAXE: -35.0, SHOVEL: -40.0, ROD: 0.0,
              SCYTHE: -25.0, CLEAVER: -40.0, ROLLINGPIN: -50.0, BOW: -20.0, SWORD: -40.0}
_YAW = {BEER: 0.0, CRUCIBLE: -15.0, BUCKET: 0.0, WATER: 0.0, BOAT: -30.0, IRON: -30.0, FLOUR: -15.0, FISH: -15.0,
        BREAD: -25.0, WOOD: -35.0, BOARDS: -30.0, STONES: -20.0, GRAIN: 0.0, COINS: -20.0, GOLD: -15.0,
        IRONORE: -15.0, COAL: -15.0, MEAT: -15.0, HAM: 30.0}
_TILT = {BOAT: 0.35, IRON: 0.6, BOARDS: 0.45, WOOD: 0.3, STONES: 0.35, BREAD: 0.4, COINS: 0.3, GOLD: 0.3,
         IRONORE: 0.3, COAL: 0.3, HAM: 0.2, FLOUR: 0.3, CRUCIBLE: 0.5, BUCKET: 0.4, WATER: 0.4, GRAIN: 0.2,
         MEAT: 0.4, FISH: 0.6, BEER: 0.3}


def model(gt):
    """The ware in the picture frame (see module doc)."""
    return BUILDERS[gt]()


def icon(gt):
    """The ware turned to the camera for its interface icon."""
    m = model(gt)
    if gt in _TOOL_ROLL:
        return facing(m.rotate('y', _TOOL_ROLL[gt]), yaw=0.0, tilt=0.9)
    return facing(m, yaw=_YAW.get(gt, 0.0), tilt=_TILT.get(gt, 0.6))


def ground(gt):
    """The ware as it lies on the map (stacks at flags, loads): flat things lie down, the rest stands, turned a bit."""
    m = model(gt)
    if gt in TOOLS and gt != CRUCIBLE or gt in SHIELDS or gt == SWORD:
        # tools, weapons and shields lie flat (their picture plane on the ground), slanted
        return m.rotate('x', -90.0).rotate('z', -30.0)
    return m.rotate('z', _YAW.get(gt, -20.0))
