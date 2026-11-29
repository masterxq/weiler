# SPDX-License-Identifier: GPL-2.0-or-later
"""The 32 buildings of Spandorf (ROM_Z 250 + 5 * type): toy block houses in house space (see kit.py).

Colour code of the roofs (PLAN 2.2): wood and stone ocher ('yellow'), food red, mining and metal slate, military blue
(the player colour comes from the pennants the game draws at TROOPS_FLAG_OFFSET), logistics green. Sizes: huts about
55-65 px wide, houses 70-85 px, castles (large buildings) 95-120 px; one distinctive feature per building.
"""

import math

from freedata import material as mat, mesh as M

from . import consts as C, kit, props
from .kit import House

#: Roof colours of the groups
WOOD, FOOD, METAL, MILITARY, LOGISTIC = 'yellow', 'red', 'slate', 'blue', 'green'
WALL = 'birch'
WALL_LIGHT = mat.get('birch').variant('wall_light', lo=0.3, hi=1.0)
STONE_WALL = mat.get('stone').variant('stone_wall', lo=0.25, hi=1.0)

BUILDINGS = {}


def building(t):
    def reg(fn):
        BUILDINGS[t] = fn
        return fn
    return reg


def make(t):
    """House of a building type."""
    return BUILDINGS[t]()


# Helpers ------------------------------------------------------------------------------------------------------------


def _front(h, x0, x1, depth, height, material, plinth=3.0, **kw):
    """Main block whose front wall carries the door (front at the door point), with a base plate around it."""
    fy = h.door_at[1]
    h.plinth(x0 - plinth, x1 + plinth, fy - depth - plinth, fy + plinth + 1.0)
    return h.block(x0, x1, fy - depth, fy, height, material, **kw)


def _disc_sign(symbol, r=3.6, board='cream'):
    """Round sign board with a symbol (models facing +y, standing on z = 0)."""
    m = props.emblem_disc(r, board)
    c = r + 0.7
    y = 1.6
    if symbol == 'coin':
        m.add(M.cylinder(r * 0.7, 0.8, 16).rotate('x', -90).translate(0, y + 0.4, c), 'gold_metal', 'symbol')
        m.add(M.box(0.8, 0.5, r * 0.8).translate(0, y + 1.3, c - r * 0.4), 'yellow', 'symbol', edge=False)
    elif symbol == 'pretzel':
        for dx in (-1.0, 1.0):
            m.add(M.lathe([(1.1, -0.4), (1.1, 0.4)], 12).rotate('x', 90).translate(dx * 1.0, y + 0.4, c + 0.3),
                  'orange', 'symbol')
        m.add(M.tube((-2.2, y + 0.4, c - 1.6), (2.2, y + 0.4, c - 1.6), 0.5, 6), 'orange', 'symbol')
    elif symbol == 'ham':
        m.add(M.ellipsoid(2.2, 0.8, 1.6, 10).translate(-0.4, y, c - 1.6), mat.get('red').variant(lo=0.25), 'symbol')
        m.add(M.tube((1.4, y + 0.4, c), (2.8, y + 0.4, c + 1.2), 0.5, 6), 'cream', 'symbol')
    elif symbol == 'fish':
        m.add(M.ellipsoid(2.4, 0.6, 1.1, 10).translate(-0.4, y, c - 1.1), 'blue', 'symbol')
        m.add(M.lathe([(1.2, 0.0), (0.0, 1.4)], 3, smooth=False).rotate('y', 90).translate(1.6, y + 0.3, c),
              'blue', 'symbol')
    elif symbol == 'bottle':
        m.add(M.lathe([(1.2, 0.0), (1.2, 2.6), (0.5, 3.4), (0.5, 4.4)], 10).translate(0, y + 0.6, c - 2.4), 'teal',
              'symbol')
    elif symbol == 'target':
        for k, (rr, col) in enumerate(((r * 0.8, 'red'), (r * 0.55, 'cream'), (r * 0.3, 'red'))):
            m.add(M.cylinder(rr, 0.5, 14).rotate('x', -90).translate(0, y + 0.2 + 0.25 * k, c), col, 'symbol',
                  edge=False)
    elif symbol == 'shield':
        m.add(M.lathe([(1.8, 0.0), (2.2, 2.0), (2.2, 3.6)], 4, smooth=False, phase=45).scale(1.0, 0.3, 1.0)
              .translate(0, y + 0.3, c - 2.2), 'blue', 'symbol')
        m.add(M.box(0.7, 0.4, 3.0).translate(0, y + 0.9, c - 1.6), 'yellow', 'symbol', edge=False)
    elif symbol == 'tools':
        for a in (35.0, -35.0):
            m.add(M.box(0.8, 0.5, 5.4).translate(0, 0, -2.7).rotate('y', a).translate(0, y + 0.5, c), 'nut', 'symbol')
        m.add(M.box(2.6, 0.6, 1.2).translate(-1.6, y + 0.9, c + 1.4), 'iron', 'symbol')
    elif symbol == 'saw':
        m.add(M.cylinder(r * 0.72, 0.5, 12, smooth=False).rotate('x', -90).translate(0, y + 0.2, c), 'iron', 'symbol')
        m.add(M.cylinder(0.8, 0.6, 8).rotate('x', -90).translate(0, y + 0.6, c), 'nut', 'symbol')
    elif symbol == 'sapling':
        m.add(M.box(0.6, 0.4, 2.0).translate(0, y + 0.4, c - 2.4), 'nut', 'symbol')
        m.add(M.sphere(1.6, 10).translate(0, y + 0.4, c - 0.8), 'green', 'symbol')
    elif symbol == 'sheaf':
        for a in (-20.0, 0.0, 20.0):
            m.add(M.box(0.6, 0.4, 5.0).translate(0, 0, -2.5).rotate('y', a).translate(0, y + 0.4, c), 'yellow',
                  'symbol')
        m.add(M.box(2.2, 0.5, 0.7).translate(0, y + 0.8, c - 0.4), 'red', 'symbol', edge=False)
    elif symbol == 'anchor':
        m.add(M.box(0.8, 0.5, 4.6).translate(0, y + 0.5, c - 2.4), 'black', 'symbol')
        m.add(M.lathe([(2.0, -0.3), (2.0, 0.3)], 10).rotate('x', 90).translate(0, y + 0.5, c - 1.0)
              .scale(1.0, 1.0, 1.0), 'black', 'symbol')
    elif symbol == 'blocks':
        for (dx, dz) in ((-1.2, -1.6), (1.2, -1.6), (0.0, 0.6)):
            m.add(M.box(2.0, 0.6, 1.9, bevel=0.2).translate(dx, y + 0.5, c + dz), 'stone', 'symbol')
    elif symbol in ('granite', 'coal', 'iron', 'gold'):
        col = {'granite': 'stone', 'coal': 'black', 'iron': mat.get('orange').variant('ore', lo=0.0, hi=0.55),
               'gold': 'gold_metal'}[symbol]
        m.add(M.sphere(r * 0.55, 8, smooth=False).scale(1.0, 0.5, 0.9).translate(0, y, c - r * 0.5), col, 'symbol')
    return m


# Wood and stone ---------------------------------------------------------------------------------------------------

@building(C.WOODCUTTER)
def woodcutter():
    h = House(C.DOOR[C.WOODCUTTER])
    b = _front(h, -15, 11, 30, 21, WALL)
    h.gable(b, 18, WOOD, axis='y', gable_material=WALL)
    h.door(b)
    h.window(b, 'left', 4.0, 8.0, shutters=WOOD)
    h.round_window(b, 'front', b.cx, b.h + 4.0)
    props.log_pile(h.model, -21.5, 6.0, length=20.0, r=1.9, rows=3)
    stump = M.Model()
    stump.add(M.lathe([(3.2, 0), (2.9, 1.0), (2.7, 4.0), (2.9, 4.5)], 12), 'oak', 'stump')
    stump.extend(props.tool('axe', 8.0).rotate('y', -28).translate(0.8, 0, 3.6))
    h.extend(stump.translate(-12.0, b.y1 + 7.0, 0))
    return h


@building(C.FORESTER)
def forester():
    """Tree nursery: small green-shuttered hut, a bed of potted saplings and a watering can."""
    h = House(C.DOOR[C.FORESTER])
    b = _front(h, -12, 12, 28, 20, 'cream')
    h.gable(b, 16, WOOD, axis='x', gable_material='cream')
    h.timber(b, material='oak')
    h.door(b, leaf='green')
    h.window(b, 'left', b.cy, 8.0, shutters='green')
    h.emblem(b, 'front', -7.0, 12.0, _disc_sign('sapling', 2.6))
    # bed with saplings left of the house
    h.add(M.box(10.0, 26.0, 2.4, bevel=0.5).translate(-21.0, b.cy + 2.0, 0), 'nut', 'bed')
    for k, (dy, s) in enumerate(((-9.0, 1.0), (-3.0, 0.8), (3.0, 1.1), (9.0, 0.9))):
        x, y = -21.0, b.cy + 2.0 + dy
        h.add(M.tube((x, y, 2.0), (x, y, 5.0 + 2.5 * s), 0.45, 6), 'nut', 'sapling', thin=True)
        h.add(M.sphere(2.4 * s, 10).translate(x, y, 4.0 + 2.5 * s), 'green' if k % 2 else 'moss', 'sapling_crown')
    can = M.Model()
    can.add(M.cylinder(1.8, 3.2, 10), 'teal', 'can')
    can.add(M.tube((1.4, 0, 2.2), (4.0, 0, 4.0), 0.4, 6), 'teal', 'spout', thin=True)
    h.extend(can.translate(-12.0, b.y1 + 6.0, 0))
    return h


@building(C.QUARRY)
def quarry():
    """Stonemason's shed: open lean-to with a heap of toy building blocks and a pick."""
    h = House(C.DOOR[C.QUARRY])
    fy = h.door_at[1]
    h.plinth(-24, 14, fy - 30, fy + 4)
    b = h.block(-10, 10, fy - 26, fy, 20, WALL)
    h.gable(b, 15, WOOD, axis='y', gable_material=WALL)
    h.door(b)
    h.window(b, 'left', b.cy - 2.0, 8.0, w=4.0, h=5.0, shutters=WOOD)
    # lean-to on the left: four posts and a shed roof over a stack of blocks
    h.block(-22, -10, fy - 24, fy - 4, 13, WALL, frame=False, name='shed_back')
    for (x, y) in ((-22.0, fy - 3.0), (-22.0, fy - 13.0)):
        h.add(M.box(1.6, 1.6, 13.0).translate(x, y, 0), 'oak', 'post', frame=True)
    h.model.add(M.plank((-24.5, fy - 13.0, 12.0), (-10.0, fy - 13.0, 17.5), 24.0, 1.4,
                        up=(-math.sin(math.atan2(5.5, 14.5)), 0.0, math.cos(math.atan2(5.5, 14.5)))), WOOD, 'roof')
    for (x, y, z, s_, t) in ((-17.5, fy - 7.0, 0.0, 4.0, 10), (-17.0, fy - 11.5, 0.0, 4.2, -5),
                             (-17.2, fy - 9.2, 3.4, 3.8, 30), (-6.0, fy + 6.0, 0.0, 3.4, 15)):
        h.add(M.box(s_, s_ * 0.9, s_ * 0.8, bevel=0.5).rotate('z', t).translate(x, y, z), 'stone', 'block')
    h.extend(props.tool('pick', 9.0).rotate('y', 70).rotate('z', 20).translate(-14.0, fy + 3.5, 0.8))
    h.emblem(b, 'front', 0.0, b.h + 2.0, _disc_sign('blocks', 2.8))
    return h


@building(C.SAWMILL)
def sawmill():
    """Sawyer's: long workshop with a big round saw blade on the gable, plank stack on the left; the worker saws
    on the right in front (WORK)."""
    h = House(C.DOOR[C.SAWMILL])
    fy = h.door_at[1]
    h.plinth(-30, 20, fy - 44, fy + 4)
    b = h.block(-16, 16, fy - 40, fy, 22, WALL)
    h.gable(b, 18, WOOD, axis='y', gable_material=WALL)
    h.door(b)
    h.window(b, 'left', fy - 30, 8.0, shutters=WOOD)
    h.window(b, 'left', fy - 14, 8.0, shutters=WOOD)
    h.window(b, 'front', -9.5, 9.0, w=4.0, h=5.0)
    # saw blade emblem on the gable (the feature of the sawmill)
    blade = M.Model()
    blade.add(M.cylinder(6.0, 0.6, 18, smooth=False).rotate('x', -90).translate(0, 0.6, 6.0), 'iron', 'blade')
    blade.add(M.cylinder(1.5, 0.8, 10).rotate('x', -90).translate(0, 1.0, 6.0), 'red', 'hub')
    h.emblem(b, 'front', 0.0, b.h - 2.0, blade)
    # stacks of planks and logs at the left wall
    for k in range(4):
        h.add(M.box(5.0, 24.0, 1.3, bevel=0.2).translate(-22.0 + 0.3 * (k % 2), fy - 22.0, 1.3 * k),
              'birch' if k % 2 else WALL_LIGHT, 'plank')
    props.log_pile(h.model, -24.0, fy - 2.0, length=10.0, r=1.8, rows=2, along='x')
    return h


# Food ---------------------------------------------------------------------------------------------------------------

@building(C.FISHERY)
def fishery():
    """Angler's hut: blue boarded hut, a fish board on the gable, drying rack with fish and a rod."""
    h = House(C.DOOR[C.FISHERY])
    b = _front(h, -13, 11, 26, 20, mat.get('blue').variant('wall_blue', lo=0.35, hi=0.95, spec=0.2))
    h.gable(b, 16, FOOD, axis='y', gable_material=WALL)
    h.door(b, leaf='nut')
    h.window(b, 'left', b.cy, 8.0, frame_mat='cream')
    h.emblem(b, 'front', b.cx, b.h + 2.0, _disc_sign('fish', 3.0))
    fy = h.door_at[1]
    # drying rack with three fish on the left
    for y in (fy - 18.0, fy - 6.0):
        h.add(M.tube((-21.0, y, 0.0), (-21.0, y, 12.0), 0.6, 6), 'oak', 'rack', thin=True)
    h.add(M.tube((-21.0, fy - 19.0, 11.0), (-21.0, fy - 5.0, 11.0), 0.5, 6), 'oak', 'rack', thin=True)
    for k, y in enumerate((fy - 15.0, fy - 12.0, fy - 9.0)):
        h.add(M.ellipsoid(0.9, 1.0, 2.6, 8).translate(-21.0, y, 6.2 + 0.4 * (k % 2)), 'blue' if k != 1 else 'teal',
              'fish')
    # rod leaning on the wall, a bucket
    h.add(M.tube((-14.5, fy + 2.0, 0.0), (-17.0, fy - 14.0, 26.0), 0.35, 5), 'nut', 'rod', thin=True)
    props.barrel(h.model, -9.0, fy + 6.0, r=2.0, h=3.6, material='teal')
    return h


@building(C.HUNTER)
def hunter():
    """Hunting lodge: dark log hut with antlers on the gable and a target leaning at the wall."""
    h = House(C.DOOR[C.HUNTER])
    b = _front(h, -12, 12, 28, 20, 'oak')
    h.gable(b, 17, FOOD, axis='y', gable_material='oak')
    h.door(b, leaf='nut', frame_mat='birch')
    h.window(b, 'left', b.cy, 8.0, frame_mat='birch', shutters=FOOD)
    # antlers on the gable
    fy = h.door_at[1]
    z = b.top + 5.0
    h.add(M.sphere(1.6, 8).translate(0, fy + 1.0, z), 'birch', 'skull')
    for s in (-1.0, 1.0):
        h.add(M.tube((s * 1.0, fy + 1.4, z + 1.0), (s * 5.0, fy + 1.8, z + 5.5), 0.55, 6), 'cream', 'antler',
              thin=True)
        h.add(M.tube((s * 3.0, fy + 1.6, z + 3.2), (s * 2.6, fy + 2.0, z + 7.0), 0.45, 6), 'cream', 'antler',
              thin=True)
    tgt = _disc_sign('target', 4.0, board='cream').rotate('x', -12).rotate('z', 90)
    h.extend(tgt.translate(-13.2, fy - 6.0, 0.0))
    return h


@building(C.WELL)
def well():
    """Well: small pump house with a round stone well and a big crank wheel on its left (the worker cranks at
    WORK = (-20, 13))."""
    h = House(C.DOOR[C.WELL])
    fy = h.door_at[1]
    h.plinth(-14, 12, fy - 26, fy + 4)
    b = h.block(-10, 10, fy - 22, fy, 17, 'cream')
    h.gable(b, 14, FOOD, axis='y', gable_material='cream')
    h.timber(b, material='oak')
    h.door(b, w=7.5, h=12.5)
    h.window(b, 'left', b.cy, 7.0, w=4.0, h=4.5)
    wx, wy = kit.house_point(-20, 13)
    cx, cy = wx - 5.0, wy - 6.0
    h.add(M.lathe([(5.2, 0.0), (5.2, 6.0), (4.2, 6.0), (4.2, 0.5)], 18).translate(cx, cy, 0.0), 'stone', 'well',
          frame=True)
    h.add(M.disc(4.2, 18).translate(cx, cy, 4.0), 'blue', 'water', edge=False)
    for s in (-1.0, 1.0):
        h.add(M.box(1.4, 1.4, 14.0).translate(cx + s * 4.6, cy, 0.0), 'oak', 'well_post', frame=True)
    h.add(M.gable(12.0, 11.0, 5.0, overhang=1.5, thickness=1.0).translate(cx, cy, 14.0), FOOD, 'well_roof')
    h.add(M.tube((cx - 5.6, cy, 10.0), (cx + 6.4, cy, 10.0), 0.5, 6), 'nut', 'axle', thin=True)
    wheel = props.wheel(3.4, 0.8, material='red', hub='iron', spokes=4).rotate('z', 90)
    h.extend(wheel.translate(cx + 6.6, cy, 10.0))
    h.add(M.lathe([(1.2, 0.0), (1.4, 2.2)], 10).translate(cx, cy, 6.5), 'oak', 'bucket')
    return h


@building(C.SLAUGHTERHOUSE)
def slaughterhouse():
    """Butchery: half-timbered house with a red and white striped awning over the counter on the right."""
    h = House(C.DOOR[C.SLAUGHTERHOUSE])
    fy = h.door_at[1]
    h.plinth(-22, 24, fy - 40, fy + 4)
    b = h.block(-18, 14, fy - 36, fy, 24, 'cream')
    h.gable(b, 18, FOOD, axis='y', gable_material='cream')
    h.timber(b)
    h.door(b, leaf='red')
    h.window(b, 'left', fy - 26, 9.0, shutters=FOOD)
    h.window(b, 'left', fy - 10, 9.0, shutters=FOOD)
    h.emblem(b, 'front', -9.0, 10.0, _disc_sign('ham', 3.0))
    # striped awning on the right front corner (red / cream boards)
    for k in range(5):
        x = 14.5 + k * 1.8
        h.add(M.plank((x, fy - 14.0, 15.0 - k * 0.9), (x, fy + 1.0, 15.0 - k * 0.9), 1.8, 0.7),
              FOOD if k % 2 == 0 else 'cream', 'awning')
    h.add(M.box(6.0, 10.0, 5.0, bevel=0.4).translate(18.0, fy - 7.0, 0.0), 'birch', 'counter')
    h.add(M.ellipsoid(1.6, 1.6, 2.4, 8).translate(15.5, fy - 2.0, 9.0), mat.get('red').variant(lo=0.25), 'ham')
    return h


@building(C.BREWERY)
def brewery():
    """Fizz works: house with a big lying barrel in front and a tall brick chimney at the back (smoke)."""
    h = House(C.DOOR[C.BREWERY])
    fy = h.door_at[1]
    h.plinth(-28, 20, fy - 48, fy + 4)
    b = h.block(-14, 16, fy - 34, fy, 23, 'cream')
    h.gable(b, 17, FOOD, axis='y', gable_material='cream')
    h.timber(b)
    h.door(b, leaf='teal')
    h.window(b, 'left', fy - 22, 9.0, shutters='teal')
    h.emblem(b, 'front', 9.0, 11.0, _disc_sign('bottle', 3.0))
    back = h.block(-26, -8, fy - 46, fy - 30, 18, STONE_WALL)
    h.gable(back, 10, FOOD, axis='x', gable_material=STONE_WALL, rows=2)
    st, (sx, sy) = C.SMOKE[C.BREWERY]
    h.chimney_at(sx, sy, 50.0, material=mat.get('red').variant('brick', lo=0.1, hi=0.7, spec=0.0), w=4.6)
    props.barrel(h.model, -21.0, fy - 12.0, r=5.2, h=13.0, material='oak', lying=True)
    props.barrel(h.model, -20.0, fy + 2.0, r=2.4, h=5.0, material='teal')
    return h


@building(C.MILL)
def mill():
    """Windmill: turned octagonal tower with a red cap; the sails are separate images (460-496)."""
    h = House(C.DOOR[C.MILL])
    fy = h.door_at[1]
    cx, cy = MILL_CENTER
    h.plinth(-16, 14, fy - 32, fy + 4)
    h.tower(cx, cy, 13.0, 4.0, 'stone', segments=8, smooth=False, name='mill_base')
    t = h.tower(cx, cy, 11.5, MILL_TOP - 4.0 - kit.PLINTH, 'cream', z0=4.0 + kit.PLINTH, segments=8, smooth=False)
    h.cone(cx, cy, 12.0, MILL_TOP, 12.0, FOOD, segments=8, over=1.0, tip='yellow', smooth=False)
    # front porch with the door (front wall at the door point)
    p = h.block(-5.5, 5.5, fy - 6, fy, 15, 'cream')
    h.gable(p, 7, FOOD, axis='y', gable_material='cream', rows=2)
    h.door(p, w=7.0, h=11.0)
    h.window(t, 'left', cy, 18.0, w=4.0, h=5.0)
    h.window(t, 'left', cy, 30.0, w=4.0, h=5.0)
    # sail axle stub (the sails turn around MILL_HUB)
    hx, hy, hz = MILL_HUB
    h.add(M.tube((hx, cy, hz), (hx, hy, hz), 1.2, 8), 'nut', 'axle')
    for k in range(3):
        props.sack(h.model, 12.0 + 3.0 * (k % 2), fy - 6.0 + 4.0 * k, r=2.2)
    return h


@building(C.BAKERY)
def bakery():
    """Bakehouse: house with a round dome oven on the left (chimney: the smoke anchor) and a pretzel sign."""
    h = House(C.DOOR[C.BAKERY])
    fy = h.door_at[1]
    h.plinth(-28, 18, fy - 40, fy + 4)
    b = h.block(-10, 14, fy - 36, fy, 22, 'cream')
    h.gable(b, 17, FOOD, axis='y', gable_material='cream')
    h.timber(b)
    h.door(b, leaf='orange')
    h.window(b, 'front', 8.0, 8.0, w=4.0, h=5.0)
    h.emblem(b, 'front', b.cx, b.h + 2.0, _disc_sign('pretzel', 3.0))
    # dome oven
    ox, oy = -17.0, fy - 22.0
    h.add(M.box(16.0, 18.0, 4.0, bevel=0.6).translate(ox, oy, 0.0), 'stone', 'oven_base', frame=True)
    dome = M.sphere(8.5, 14).scale(1.0, 1.0, 0.85).translate(0, 0, -1.0)
    h.add(dome.translate(ox, oy, 2.5), mat.get('orange').variant('clay', lo=0.15, hi=0.8, spec=0.05), 'oven')
    h.add(M.box(5.0, 1.0, 4.0).translate(ox, oy + 8.0, 4.5), 'black', 'oven_mouth', edge=False)
    st, (sx, sy) = C.SMOKE[C.BAKERY]
    h.chimney_at(sx, sy, CHIMNEY_TOP[C.BAKERY], material=mat.get('orange').variant('clay2', lo=0.1, hi=0.7),
                 w=3.6, base_z=8.0)
    props.log_pile(h.model, -20.0, fy - 4.0, length=8.0, r=1.4, rows=2, along='x')
    return h


@building(C.PIGFARM)
def pigfarm():
    """Pigsty: long red barn at the back, a fenced mud pen in front on the left (pigs: PIGS)."""
    h = House(C.DOOR[C.PIGFARM])
    fy = h.door_at[1]
    h.plinth(-44, 40, fy - 36, fy + 3)
    b = h.block(-38, 36, fy - 32, fy, 24, mat.get('red').variant('barn', lo=0.15, hi=0.85, spec=0.15))
    h.gable(b, 18, 'slate', axis='x', gable_material='cream', rows=4)
    h.door(b, w=9.0, h=14.0, leaf='nut')
    for x in (-28.0, -14.0, 14.0, 26.0):
        h.window(b, 'front', x, 11.0, w=5.0, h=4.0, cross=False)
    h.window(b, 'left', b.cy, 11.0, w=5.0, h=4.0, cross=False)
    # pen
    pen = [(-40.0, fy + 1.0), (-40.0, 38.0), (-2.0, 38.0), (-2.0, fy + 8.0)]
    h.ground([(-40.0, fy + 0.5), (-2.0, fy + 0.5), (-2.0, 38.0), (-40.0, 38.0)],
             mat.get('nut').variant('mud', lo=0.35, hi=0.8, grain=0.0))
    props.fence(h.model, pen, h=4.0)
    h.add(M.box(12.0, 3.0, 2.2, bevel=0.4).rotate('z', 90).translate(-36.0, 14.0, 0.0), 'oak', 'trough')
    return h


@building(C.FARM)
def farm():
    """Grain farm: big barn at the back with a sheaf on the gable, a round granary tower and straw stacks."""
    h = House(C.DOOR[C.FARM])
    fy = h.door_at[1]
    h.plinth(-48, 30, fy - 40, fy + 4)
    b = h.block(-30, 26, fy - 36, fy, 26, 'cream')
    h.gable(b, 22, FOOD, axis='x', gable_material='cream', rows=5)
    h.timber(b, material='oak', braces=False)
    h.gate(b, 14.0, 16.0, leaf='red')
    for x in (-20.0, 16.0):
        h.window(b, 'front', x, 12.0, shutters=FOOD)
    h.window(b, 'left', b.cy, 12.0, shutters=FOOD)
    h.emblem(b, 'left', b.cy, b.h + 2.5, _disc_sign('sheaf', 3.0))
    # granary tower on the left
    gx, gy = -38.0, fy - 22.0
    g = h.tower(gx, gy, 7.5, 36.0, 'birch')
    for z in (8.0, 20.0):
        h.model.add(M.lathe([(7.75, 0.0), (7.75, 1.6)], 16).translate(gx, gy, z), 'red', 'band', edge=False)
    h.window(g, 'left', gy, 26.0, w=3.0, h=4.0, cross=False)
    h.cone(gx, gy, 7.5, 36.0 + kit.PLINTH, 11.0, FOOD, tip='yellow')
    # sheaves in the yard: bundles of straw tied with a red band
    for (x, y) in ((-38.0, fy + 6.0), (-32.0, fy + 10.0), (-36.0, fy + 15.0), (-29.0, fy + 18.0)):
        h.add(M.lathe([(2.6, 0.0), (1.5, 3.4), (1.6, 4.4), (2.4, 7.4), (1.2, 8.4)], 10, smooth=False)
              .translate(x, y, 0.0), 'straw', 'sheaf')
        h.add(M.lathe([(1.75, 3.6), (1.75, 4.4)], 10).translate(x, y, 0.0), 'red', 'sheaf_band', edge=False)
    return h


@building(C.DONKEYBREEDER)
def donkeybreeder():
    """Donkey farm: stable house at the back left, a stall row with three half doors on the right where the game
    shows the donkey heads (DONKEYS), hay rack."""
    h = House(C.DOOR[C.DONKEYBREEDER])
    fy = h.door_at[1]
    h.plinth(-46, 42, fy - 36, fy + 4)
    b = h.block(-40, 0, fy - 32, fy, 24, WALL)
    h.gable(b, 18, FOOD, axis='x', gable_material=WALL, rows=4)
    h.gate(b, 12.0, 14.0, leaf='oak')
    h.window(b, 'front', -30.0, 11.0, shutters=FOOD)
    h.window(b, 'left', b.cy, 11.0, shutters=FOOD)
    h.extend(_donkey_stalls(), frame=False)
    props.sack(h.model, -20.0, fy + 6.0, r=2.4, material='straw')
    return h


def _donkey_stalls():
    """Stall row aligned to the screen (the game draws the three heads on one screen row): a wall with three dark
    openings whose sills lie under the heads, a lean-to roof; built in world axes and turned into house space."""
    m = M.Model()
    sill = 5.5                          # height of the half doors
    hx = [p[0] for p in C.DONKEYS]
    sy = C.DONKEYS[0][1]
    # wall face at world y so that the sill line is drawn just below the heads (head box reaches y + 1)
    wy = (sy + 1.0 + sill * 0.816) / 0.577
    x0, x1 = hx[0] - 7.0, hx[-1] + 7.0
    depth = 12.0
    wall_h = 15.0
    m.add(M.box(x1 - x0, depth, wall_h, bevel=0.5).translate((x0 + x1) / 2.0, wy - depth / 2.0, kit.PLINTH),
          WALL, 'stall_wall')
    for x in hx:
        m.add(M.box(7.5, 0.6, 7.0).translate(x + 1.0, wy + 0.1, sill + kit.PLINTH), kit.OPENING, 'stall_opening',
              edge=False)
        m.add(M.box(8.5, 0.9, sill).translate(x + 1.0, wy + 0.3, kit.PLINTH), 'nut', 'half_door')
    slope = math.atan2(4.0, depth)
    m.add(M.plank(((x0 + x1) / 2.0, wy + 2.5, wall_h + kit.PLINTH - 0.6),
                  ((x0 + x1) / 2.0, wy - depth - 1.0, wall_h + kit.PLINTH + 4.0), x1 - x0 + 3.0, 1.4,
                  up=(0.0, math.sin(slope), math.cos(slope))), FOOD, 'stall_roof')
    # hay rack at the right end
    m.add(M.box(6.0, 4.0, 5.0, bevel=0.4).translate(x1 + 3.0, wy - 4.0, 0.0), 'straw', 'hay')
    return m.rotate('z', -kit.TURN)


# Mining and metal ---------------------------------------------------------------------------------------------------

#: Lumps of the mined resources (heap beside the shaft, cart, sign)
RESOURCE = {'granite': mat.get('stone').variant('granite_lump', lo=0.4, hi=1.0),
            'coal': mat.get('black').variant('coal', spec=0.5),
            'iron': mat.get('red').variant('ore', lo=0.0, hi=0.6, spec=0.35),
            'gold': mat.get('gold_metal').variant('gold_lump', lo=0.3, hi=1.0)}


def _heap(h, kind, x, y, r=7.0):
    """Heap of the mined resource: blocks for granite, faceted lumps for the others."""
    import random
    rnd = random.Random({'granite': 1, 'coal': 2, 'iron': 3, 'gold': 4}[kind])
    lumps = []
    for ring, (n, rr, z) in enumerate(((7, r * 0.85, 0.0), (5, r * 0.5, 1.8), (3, r * 0.22, 3.6), (1, 0.0, 5.2))):
        for k in range(n):
            a = 2 * math.pi * (k + 0.3 * ring) / n + rnd.uniform(-0.2, 0.2)
            lumps.append((x + rr * math.cos(a), y + rr * math.sin(a) * 0.8, z, rnd.uniform(1.6, 2.4), k))
    for (lx, ly, lz, s, k) in lumps:
        if kind == 'granite':
            mesh = M.box(2.0 * s, 1.7 * s, 1.5 * s, bevel=0.35).rotate('z', 25 * k)
        else:
            mesh = M.sphere(s, 7, smooth=False).scale(1.0, 0.9, 0.75).rotate('z', 40 * k)
        h.add(mesh.translate(lx, ly, lz), RESOURCE[kind], 'heap', edge=False)


def _mine(kind):
    """Shaft: a slate-roofed portal over the dark tunnel mouth (the door point), a head frame (Förderturm) with a big
    red wheel behind it, a heap of the mined resource and a cart on rails; the sign shows the resource."""
    t = {'granite': C.GRANITE_MINE, 'coal': C.COAL_MINE, 'iron': C.IRON_MINE, 'gold': C.GOLD_MINE}[kind]
    h = House(C.DOOR[t])
    fy = h.door_at[1]
    h.plinth(-22, 22, fy - 28, fy + 6, material=mat.get('sand').variant('spoil', lo=0.1, hi=0.7))
    # portal house: timber walls, the mouth on the front
    p = h.block(-8, 8, fy - 14, fy, 13, 'nut', name='portal')
    h.gable(p, 9, METAL, axis='y', gable_material='oak', rows=3, ridge='cream')
    for s in (-1.0, 1.0):
        h.add(M.box(2.6, 2.6, 14.5, bevel=0.3).translate(s * 7.0, fy + 0.4, 0.0), 'oak', 'portal_post')
    h.add(M.box(17.0, 3.0, 2.6, bevel=0.4).translate(0, fy + 0.4, 12.4), 'oak', 'portal_beam')
    h.opening(p, 'front', 0.0, -kit.PLINTH, 9.0, 11.5, arch=True, door=True)
    h.emblem(p, 'front', 0.0, p.h + 1.5, _disc_sign(kind, 2.4, board='cream'))
    # head frame with the wheel, left behind the portal
    hx, hy = -12.0, fy - 18.0
    for (dx, dy) in ((-6.0, -5.0), (6.0, -5.0), (-6.0, 5.0), (6.0, 5.0)):
        h.add(M.plank((hx + dx, hy + dy, 0.0), (hx + dx * 0.3, hy + dy * 0.3, 32.0), 1.1, 1.1), 'nut', 'headframe',
              frame=True, thin=True)
    for z in (10.0, 21.0):
        f = 1.0 - 0.7 * z / 32.0
        for s in (-1.0, 1.0):
            h.add(M.plank((hx - 6.0 * f, hy + s * 5.0 * f, z), (hx + 6.0 * f, hy + s * 5.0 * f, z), 0.9, 0.9), 'nut',
                  'brace', frame=True, thin=True)
            h.add(M.plank((hx + s * 6.0 * f, hy - 5.0 * f, z), (hx + s * 6.0 * f, hy + 5.0 * f, z), 0.9, 0.9), 'nut',
                  'brace', frame=True, thin=True)
    h.add(M.box(5.0, 4.0, 1.4, bevel=0.3).translate(hx, hy, 31.6), 'nut', 'headframe_top')
    w = props.wheel(6.5, 1.3, material='red', hub='yellow', spokes=6)
    h.extend(w.translate(hx, hy, 38.0))
    h.add(M.tube((hx + 6.0, hy, 38.0), (0.0, fy - 12.0, 14.0), 0.3, 4), 'black', 'rope', thin=True)
    # heap of the resource on the right, cart on rails in front of the mouth
    _heap(h, kind, 13.0, fy - 1.0, 7.0)
    for k in range(4):
        y = fy + 2.0 + 3.0 * k
        h.add(M.box(8.0, 1.2, 0.7).translate(2.0, y, 0.0), 'nut', 'sleeper', shadow=False, edge=False)
    for s in (-1.0, 1.0):
        h.add(M.box(0.6, 12.0, 0.6).translate(2.0 + s * 2.6, fy + 7.0, 0.7), 'iron', 'rail', shadow=False,
              edge=False)
    props.ore_cart(h.model, 2.0, fy + 9.0, kind, turn=90.0)
    return h


for _kind in ('granite', 'coal', 'iron', 'gold'):
    building({'granite': C.GRANITE_MINE, 'coal': C.COAL_MINE, 'iron': C.IRON_MINE, 'gold': C.GOLD_MINE}[_kind])(
        (lambda k: lambda: _mine(k))(_kind))


@building(C.IRONSMELTER)
def ironsmelter():
    """Smeltery: slate house with a conical brick furnace on the left (glowing mouth, smoke anchor on top)."""
    h = House(C.DOOR[C.IRONSMELTER])
    fy = h.door_at[1]
    h.plinth(-30, 20, fy - 42, fy + 4)
    b = h.block(-8, 16, fy - 38, fy, 22, STONE_WALL)
    h.gable(b, 16, METAL, axis='y', gable_material=STONE_WALL)
    h.door(b, leaf='nut')
    h.window(b, 'front', 9.0, 8.0, w=4.0, h=5.0)
    st, (sx, sy) = C.SMOKE[C.IRONSMELTER]
    top = CHIMNEY_TOP[C.IRONSMELTER]
    fx, fyy = kit.house_point(sx, sy, top)
    brick = mat.get('red').variant('brick', lo=0.1, hi=0.7, spec=0.0)
    h.add(M.lathe([(10.0, 0.0), (9.0, 8.0), (5.5, top - 6.0), (3.4, top)], 12).translate(fx, fyy, 0.0), brick,
          'furnace', frame=False)
    h.add(M.lathe([(3.9, 0.0), (3.9, 1.2)], 12).translate(fx, fyy, top - 1.2), 'black', 'furnace_rim')
    for k in range(5):
        a = 2 * math.pi * k / 5
        h.frame.add(M.plank((fx + 9.0 * math.cos(a), fyy + 9.0 * math.sin(a), 0.0),
                            (fx + 3.4 * math.cos(a), fyy + 3.4 * math.sin(a), top), 1.5, 1.5), kit.FRAME, 'stick')
    glow = mat.get('orange').variant('glow', lo=0.55, hi=1.0, spec=0.0, ambient=0.8)
    h.add(M.box(5.0, 1.0, 4.0).rotate('z', -60).translate(fx - 4.4, fyy + 7.8, 2.0), glow, 'furnace_mouth',
          edge=False)
    props.ore_cart(h.model, -14.0, fy + 8.0, 'iron', turn=-20.0)
    return h


@building(C.ARMORY)
def armory():
    """Weaponsmith: stone house with a forge annex and chimney on the left, a shield on the gable, swords on a
    rack."""
    h = House(C.DOOR[C.ARMORY])
    fy = h.door_at[1]
    h.plinth(-36, 20, fy - 46, fy + 4)
    b = h.block(-14, 16, fy - 40, fy, 24, STONE_WALL)
    h.gable(b, 17, METAL, axis='y', gable_material=STONE_WALL)
    h.door(b, leaf='blue')
    h.window(b, 'left', fy - 12, 9.0, shutters='blue')
    h.emblem(b, 'front', b.cx, b.h + 2.0, _disc_sign('shield', 3.2))
    f = h.block(-32, -14, fy - 44, fy - 22, 16, STONE_WALL)
    h.shed(f, 6.0, METAL)
    st, (sx, sy) = C.SMOKE[C.ARMORY]
    h.chimney_at(sx, sy, CHIMNEY_TOP[C.ARMORY], material=STONE_WALL, w=5.0, cap='slate')
    # sword rack at the left wall
    for k in range(3):
        y = fy - 12.0 + 3.0 * k
        h.add(M.box(0.6, 1.2, 9.0).translate(-16.5, y, 0.5), 'iron', 'sword', thin=True)
        h.add(M.box(0.8, 3.4, 0.8).translate(-16.5, y, 7.4), 'yellow', 'hilt', thin=True)
    return h


@building(C.METALWORKS)
def metalworks():
    """Toolshop: house with a tool board (crossed hammer and saw) and a workbench outside on the right (WORK)."""
    h = House(C.DOOR[C.METALWORKS])
    fy = h.door_at[1]
    h.plinth(-22, 26, fy - 40, fy + 4)
    b = h.block(-18, 12, fy - 36, fy, 23, WALL)
    h.gable(b, 17, METAL, axis='x', gable_material=WALL)
    h.door(b, leaf='slate')
    h.window(b, 'front', -10.0, 9.0, shutters='slate')
    h.window(b, 'left', b.cy, 9.0, shutters='slate')
    h.emblem(b, 'left', b.cy, b.h + 3.0, _disc_sign('tools', 3.0))
    # lean-to workshop on the right with a bench
    s = h.block(12, 22, fy - 30, fy - 10, 14, WALL)
    h.shed(s, 4.0, METAL)
    h.add(M.box(8.0, 3.0, 5.0, bevel=0.4).translate(17.0, fy - 4.0, 0.0), 'oak', 'bench')
    h.extend(props.tool('hammer', 5.0).rotate('y', 90).translate(15.0, fy - 4.0, 5.6))
    props.crate(h.model, -22.0, fy - 4.0, 5.0)
    return h


@building(C.MINT)
def mint():
    """Coin press: stone house with a big gold coin on the gable and a tall chimney on the right."""
    h = House(C.DOOR[C.MINT])
    fy = h.door_at[1]
    h.plinth(-22, 28, fy - 40, fy + 4)
    b = h.block(-18, 16, fy - 36, fy, 24, 'cream')
    h.gable(b, 18, METAL, axis='y', gable_material='cream')
    h.timber(b, material='slate')
    h.door(b, leaf='plum')
    h.window(b, 'left', fy - 24, 9.0, shutters='plum')
    h.window(b, 'left', fy - 10, 9.0, shutters='plum')
    coin = M.Model()
    coin.add(M.cylinder(5.0, 1.2, 18).rotate('x', -90).translate(0, 1.2, 5.0), 'gold_metal', 'coin')
    coin.add(M.cylinder(3.6, 0.6, 18).rotate('x', -90).translate(0, 1.8, 5.0), 'yellow', 'coin_face')
    h.emblem(b, 'front', b.cx, b.h + 0.5, coin)
    st, (sx, sy) = C.SMOKE[C.MINT]
    h.chimney_at(sx, sy, CHIMNEY_TOP[C.MINT], material=STONE_WALL, w=5.0, cap='slate')
    for k in range(2):
        props.crate(h.model, -22.0, fy - 8.0 + 6.0 * k, 4.6, material='oak')
    return h


# Logistics ----------------------------------------------------------------------------------------------------------

@building(C.STOREHOUSE)
def storehouse():
    """Depot: wide green-roofed barn with a big gate, a hoist beam in the gable, crates and barrels."""
    h = House(C.DOOR[C.STOREHOUSE])
    fy = h.door_at[1]
    h.plinth(-30, 26, fy - 50, fy + 4)
    b = h.block(-24, 20, fy - 46, fy, 26, WALL)
    h.gable(b, 20, LOGISTIC, axis='y', gable_material=WALL, rows=5)
    h.timber(b, material='oak', braces=False)
    h.gate(b, 13.0, 15.0, leaf='green')
    h.window(b, 'left', fy - 34, 10.0, shutters=LOGISTIC)
    h.window(b, 'left', fy - 14, 10.0, shutters=LOGISTIC)
    # hoist: loft door and a beam with a rope
    h.window(b, 'front', 0.0, b.h + 2.0, w=6.0, h=6.0, frame_mat='cream', cross=False)
    h.add(M.plank((0.0, fy - 1.0, b.top + 12.0), (0.0, fy + 7.0, b.top + 12.0), 1.6, 1.6), 'oak', 'hoist')
    h.add(M.tube((0.0, fy + 6.5, b.top + 11.0), (0.0, fy + 6.5, b.top - 2.0), 0.3, 4), 'black', 'rope', thin=True)
    props.crate(h.model, -16.0, fy + 7.0, 5.0)
    props.crate(h.model, 13.0, fy + 6.0, 4.6, turn=20)
    props.barrel(h.model, -27.0, fy - 2.0, r=2.6, h=6.0)
    props.sack(h.model, -27.0, fy - 8.0)
    return h


@building(C.SHIPYARD)
def shipyard():
    """Boatyard: green-roofed shed and a boat hull on a slipway on the left."""
    h = House(C.DOOR[C.SHIPYARD])
    fy = h.door_at[1]
    h.plinth(-48, 18, fy - 34, fy + 6)
    b = h.block(-6, 16, fy - 30, fy, 21, WALL)
    h.gable(b, 15, LOGISTIC, axis='y', gable_material=WALL)
    h.door(b, leaf='green')
    h.emblem(b, 'front', b.cx, b.h + 2.0, _disc_sign('anchor', 2.8))
    # slipway with a half planked hull
    from .ships import hull
    hl = hull(34.0, 13.0, 8.5, planked=0.6).rotate('z', 90).translate(-28.0, fy - 12.0, 3.0)
    h.extend(hl)
    for y in (fy - 24.0, fy - 12.0, fy):
        h.add(M.box(16.0, 2.0, 3.0, bevel=0.3).translate(-28.0, y, 0.0), 'oak', 'cradle', frame=True)
    props.log_pile(h.model, 8.0, fy + 8.0, length=10.0, r=1.5, rows=2, along='x')
    return h


# Military -----------------------------------------------------------------------------------------------------------

STONE = STONE_WALL


@building(C.BARRACKS)
def barracks():
    """Sentry box: small striped guard hut with a pyramid roof and a flag pole at the back (pennants)."""
    h = House(C.DOOR[C.BARRACKS])
    fy = h.door_at[1]
    h.plinth(-17, 13, fy - 30, fy + 4)
    b = h.block(-13, 9, fy - 26, fy, 20, 'cream')
    # blue stripes
    for z in (4.0, 12.0):
        for side in ('front', 'left'):
            span = (b.x1 - b.x0) if side == 'front' else (b.y1 - b.y0)
            c = b.cx if side == 'front' else b.cy
            h.model.add(kit.on_face(M.box(span, 0.5, 3.0), b, side, c, b.z0 + z, 0.2), MILITARY, 'stripe',
                        edge=False)
    h.pyramid(b.cx, b.cy, 11.0, 13.0, b.top, 14.0, MILITARY, tip='yellow')
    h.door(b, leaf=MILITARY)
    h.window(b, 'left', b.cy, 9.0, w=4.0, h=5.0)
    sx, sy = C.TROOPS_FLAG[C.BARRACKS]
    h.pole_at(sx, sy - 4, 34.0)
    return h


@building(C.GUARDHOUSE)
def guardhouse():
    """Gatehouse: stone house with battlements and a small tower on the right carrying the pennants."""
    h = House(C.DOOR[C.GUARDHOUSE])
    fy = h.door_at[1]
    h.plinth(-17, 18, fy - 32, fy + 4)
    b = h.block(-13, 7, fy - 26, fy, 21, STONE)
    h.battlements(b, STONE, sides=('front', 'left', 'back'))
    h.door(b, leaf=MILITARY)
    h.window(b, 'left', b.cy, 10.0, w=3.0, h=6.0, cross=False, arch=True)
    sx, sy = C.TROOPS_FLAG[C.GUARDHOUSE]
    px, py = kit.house_point(sx, sy - 4, 64.0)
    t = h.tower(px, py, 6.5, 40.0, STONE)
    h.cone(px, py, 6.5, 40.0 + kit.PLINTH, 12.0, MILITARY, tip=None)
    h.window(t, 'left', py, 26.0, w=2.6, h=5.0, cross=False, arch=True)
    h.pole_at(sx, sy - 4, 64.0, base_z=48.0)
    return h


@building(C.LOOKOUT)
def lookout():
    """Lookout: tall stilt tower with a ladder and a small hut on top."""
    h = House(C.DOOR[C.LOOKOUT])
    fy = h.door_at[1]
    h.plinth(-12, 10, fy - 22, fy + 4)
    cx, cy = -1.0, fy - 9.0
    top = 40.0
    for (dx, dy) in ((-6.0, -6.0), (6.0, -6.0), (-6.0, 6.0), (6.0, 6.0)):
        h.add(M.plank((cx + dx * 1.25, cy + dy * 1.25, 0.0), (cx + dx, cy + dy, top), 1.8, 1.8), 'oak', 'leg',
              frame=True)
    for z in (12.0, 26.0):
        for s in (-1.0, 1.0):
            h.add(M.plank((cx - 7.0, cy + s * 6.8, z), (cx + 7.0, cy + s * 6.8, z), 1.2, 1.2), 'oak', 'brace',
                  frame=True)
            h.add(M.plank((cx + s * 6.8, cy - 7.0, z), (cx + s * 6.8, cy + 7.0, z), 1.2, 1.2), 'oak', 'brace',
                  frame=True)
    hut = kit.Block(cx - 8.0, cx + 8.0, cy - 8.0, cy + 8.0, 9.0, top)
    h.model.add(M.box(18.0, 18.0, 1.6, bevel=0.4).translate(cx, cy, top), 'oak', 'floor')
    h.model.add(M.box(16.0, 16.0, 9.0, bevel=0.5).translate(cx, cy, top + 1.6), WALL, 'cabin')
    hut = kit.Block(cx - 8.0, cx + 8.0, cy - 8.0, cy + 8.0, 9.0, top + 1.6)
    h.opening(hut, 'front', cx, 3.0, 10.0, 4.0, arch=False)
    h.opening(hut, 'left', cy, 3.0, 10.0, 4.0, arch=False)
    h.pyramid(cx, cy, 8.0, 8.0, hut.top, 10.0, MILITARY, tip='yellow')
    # door block at the foot of the ladder (the door point)
    d = h.block(-4.0, 4.0, fy - 3.0, fy, 12.0, WALL, frame=False)
    h.model.parts[-1].material = WALL
    h.door(d, w=6.0, h=10.0)
    props.ladder(h.model, (cx + 1.0, fy - 2.0, 12.0), (cx + 1.0, cy + 6.0, top), width=3.0)
    return h


@building(C.WATCHTOWER)
def watchtower():
    """Tower: tall square stone tower with battlements and a pole (pennants), a low entrance house in front."""
    h = House(C.DOOR[C.WATCHTOWER])
    fy = h.door_at[1]
    sx, sy = C.TROOPS_FLAG[C.WATCHTOWER]
    top = 86.0
    px, py = kit.house_point(sx, sy - 4, top)
    h.plinth(-24, 20, fy - 44, fy + 4)
    t = h.block(px - 11, px + 11, py - 11, py + 11, 58, STONE)
    h.battlements(t, STONE)
    h.model.add(M.box(16.0, 16.0, 2.0).translate(px, py, t.top), MILITARY, 'floor')
    h.pyramid(px, py, 7.0, 7.0, t.top + 4.0, 12.0, MILITARY, tip='yellow', over=1.5)
    for z in (22.0, 40.0):
        h.window(t, 'left', py, z, w=3.0, h=6.0, cross=False, arch=True)
        h.window(t, 'front', px, z, w=3.0, h=6.0, cross=False, arch=True)
    e = h.block(-12, 10, fy - 14, fy, 16, STONE)
    h.gable(e, 10, MILITARY, axis='x', gable_material=STONE, rows=2)
    h.door(e, leaf=MILITARY)
    h.pole_at(sx, sy - 4, top, base_z=t.top + 10.0)
    return h


@building(C.FORTRESS)
def fortress():
    """Castle: walls with battlements, a keep with a blue roof, two corner towers (one carries the pennants, the
    other the border flag)."""
    h = House(C.DOOR[C.FORTRESS])
    fy = h.door_at[1]
    h.plinth(-58, 40, fy - 66, fy + 22)
    # curtain wall around the yard
    w = h.block(-50, 30, fy - 58, fy, 24, STONE, name='curtain')
    h.battlements(w, STONE)
    h.gate(w, 11.0, 14.0, leaf=MILITARY)
    # keep in the middle back
    k = h.block(-30, 4, fy - 50, fy - 18, 46, STONE, name='keep')
    h.gable(k, 20, MILITARY, axis='x', gable_material=STONE, rows=5)
    for x in (-22.0, -4.0):
        h.window(k, 'front', x, 30.0, w=4.0, h=7.0, arch=True, cross=False)
    h.window(k, 'left', k.cy, 30.0, w=4.0, h=7.0, arch=True, cross=False)
    # tower with the pennants (right front)
    sx, sy = C.TROOPS_FLAG[C.FORTRESS]
    top = 84.0
    px, py = kit.house_point(sx, sy - 4, top)
    t1 = h.tower(px, py, 9.0, 56.0, STONE)
    h.round_battlements(px, py, 9.0, t1.top, STONE, n=9)
    h.cone(px, py, 6.5, t1.top + 2.0, 12.0, MILITARY, over=0.8, tip=None)
    h.pole_at(sx, sy - 4, top, base_z=t1.top + 10.0)
    # tower with the border flag (left back): flag stands on its platform
    bx, by = C.BORDER_FLAG[C.FORTRESS]
    tz = 60.0
    qx, qy = kit.house_point(bx, by, tz)
    t2 = h.tower(qx, qy, 9.0, tz - kit.PLINTH, STONE)
    h.round_battlements(qx, qy, 9.0, t2.top, STONE, n=9)
    h.window(t2, 'left', qy, 34.0, w=3.0, h=6.0, cross=False, arch=True)
    h.window(t1, 'front', px, 36.0, w=3.0, h=6.0, cross=False, arch=True)
    return h


@building(C.CATAPULT)
def catapult():
    """Sling tower: squat stone bastion with a flat platform on which the game draws the catapult (ROM_BOBS
    1776 at CATAPULT_ON_ROOF)."""
    h = House(C.DOOR[C.CATAPULT])
    fy = h.door_at[1]
    cx, cy = kit.house_point(*C.CATAPULT_ON_ROOF, CATAPULT_PLATFORM)
    h.plinth(-28, 24, fy - 46, fy + 4)
    b = h.block(cx - 20, cx + 20, fy - 42, fy, CATAPULT_PLATFORM - kit.PLINTH, STONE)
    h.model.add(M.box(38.0, fy - (fy - 42) - 2.0, 0.8).translate(b.cx, b.cy, b.top), 'oak', 'deck', edge=False)
    h.battlements(b, STONE, h=2.6, size=3.0, gap=4.0, sides=('left', 'back', 'right'))
    h.door(b, leaf=MILITARY)
    h.window(b, 'left', b.cy, 8.0, w=3.0, h=5.0, cross=False, arch=True)
    # a pile of throwing stones on the platform's front corner
    for (dx, dy, dz) in ((-14.0, 14.0, 0.0), (-11.0, 15.5, 0.0), (-12.5, 14.5, 2.4)):
        h.add(M.sphere(1.8, 8, smooth=False).translate(b.cx + dx, fy - 6.0 + dy - 14.0, b.top + dz), 'stone',
              'ammo')
    return h


# Headquarters and harbour -------------------------------------------------------------------------------------------

@building(C.HQ)
def headquarters():
    """Main house: large hall with a stepped gable, a tall tower carrying the pennants (TROOPS_FLAG_HQ_OFFSET),
    gilded knobs; the biggest building."""
    h = House(C.DOOR[C.HQ])
    fy = h.door_at[1]
    h.plinth(-60, 46, fy - 70, fy + 6)
    hall = h.block(-34, 20, fy - 36, fy, 30, 'cream', name='hall')
    h.gable(hall, 22, 'plum', axis='x', gable_material='cream', rows=5)
    h.timber(hall, material=MILITARY, braces=False)
    h.gate(hall, 12.0, 16.0, leaf=MILITARY)
    for x in (-24.0, -12.0, 12.0):
        h.window(hall, 'front', x, 15.0, shutters=MILITARY)
    h.window(hall, 'left', hall.cy, 15.0, shutters=MILITARY)
    wing = h.block(-54, -30, fy - 62, fy - 12, 26, 'cream', name='wing')
    h.gable(wing, 18, 'plum', axis='y', gable_material='cream', rows=4)
    h.timber(wing, material=MILITARY, braces=False)
    h.window(wing, 'left', fy - 48, 12.0, shutters=MILITARY)
    h.window(wing, 'left', fy - 28, 12.0, shutters=MILITARY)
    h.window(wing, 'front', -42.0, 12.0, shutters=MILITARY)
    sx, sy = C.TROOPS_FLAG[C.HQ]
    top = 132.0
    px, py = kit.house_point(sx, sy - 4, top)
    t = h.block(px - 10, px + 10, py - 10, py + 10, 84, STONE, name='tower')
    for z in (40.0, 60.0):
        h.window(t, 'front', px, z, w=4.0, h=7.0, arch=True, cross=False)
        h.window(t, 'left', py, z, w=4.0, h=7.0, arch=True, cross=False)
    h.pyramid(px, py, 10.0, 10.0, t.top, 26.0, 'plum', tip='gold_metal', over=2.5)
    h.pole_at(sx, sy - 4, top, base_z=t.top + 22.0, knob='gold_metal')
    props.barrel(h.model, 26.0, fy - 2.0, r=2.6, h=6.0)
    props.crate(h.model, 27.0, fy - 9.0, 5.0)
    return h


@building(C.HARBOR)
def harbor():
    """Harbour: long warehouse with a lighthouse on the right back; the lantern glows (ROM_Z 500+) and a fire
    basket on its top carries the extra fire (MAP_0_Z 740+ at HARBOR_EXTRA_FIRE)."""
    h = House(C.DOOR[C.HARBOR])
    fy = h.door_at[1]
    h.plinth(-56, 42, fy - 66, fy + 6)
    b = h.block(-48, 12, fy - 34, fy, 28, WALL)
    h.gable(b, 22, LOGISTIC, axis='x', gable_material=WALL, rows=5)
    h.timber(b, material='oak', braces=False)
    h.gate(b, 13.0, 16.0, leaf=LOGISTIC)
    for x in (-38.0, -24.0):
        h.window(b, 'front', x, 13.0, shutters=LOGISTIC)
    h.window(b, 'left', b.cy, 13.0, shutters=LOGISTIC)
    h.emblem(b, 'left', b.cy, b.h + 3.0, _disc_sign('anchor', 3.0))
    lx, ly, lz = LIGHTHOUSE
    t = h.tower(lx, ly, 10.0, lz - 22.0, 'cream')
    for z in (14.0, 38.0, 62.0):
        h.model.add(M.lathe([(10.25, 0.0), (10.25, 8.0)], 16).translate(lx, ly, z), 'red', 'band', edge=False)
    h.window(t, 'left', ly, 28.0, w=3.0, h=5.0, cross=False, arch=True)
    h.window(t, 'front', lx, 52.0, w=3.0, h=5.0, cross=False, arch=True)
    # gallery, lantern room (glass), roof and fire basket
    g = t.top
    h.model.add(M.lathe([(12.5, 0.0), (12.5, 1.6)], 16).translate(lx, ly, g), 'nut', 'gallery')
    h.model.add(M.lathe([(7.0, 0.0), (7.0, 10.0)], 12, smooth=False).translate(lx, ly, g + 1.6), GLASS_LANTERN,
                'lantern')
    for k in range(6):
        a = 2 * math.pi * k / 6
        h.model.add(M.tube((lx + 7.1 * math.cos(a), ly + 7.1 * math.sin(a), g + 1.6),
                           (lx + 7.1 * math.cos(a), ly + 7.1 * math.sin(a), g + 11.6), 0.5, 5), 'black', 'mullion',
                    thin=True)
    h.cone(lx, ly, 8.0, g + 11.6, 7.0, 'red', over=1.0, frame=False)
    h.model.add(M.lathe([(1.0, 0.0), (1.0, 2.0), (3.4, 4.0), (3.6, 4.6)], 12).translate(lx, ly, g + 17.6), 'iron',
                'basket')
    # a bollard and crates at the quay
    props.crate(h.model, 18.0, fy - 2.0, 5.0)
    props.crate(h.model, 18.5, fy - 2.0, 4.0, z=4.2, turn=15)
    props.barrel(h.model, 24.0, fy + 2.0, r=2.4, h=5.5)
    return h


#: Mill: tower centre, top of the walls and hub of the sails (house space)
MILL_CENTER = (-3.0, -6.0)
MILL_TOP = 46.0
MILL_HUB = (-3.0, 7.5, 49.0)
#: Chimney tops (height in house space; the screen position is BUILDING_SMOKE_CONSTS)
CHIMNEY_TOP = {C.BAKERY: 34.0, C.IRONSMELTER: 34.0, C.ARMORY: 38.0, C.MINT: 54.0, C.BREWERY: 50.0}
#: Catapult platform height (the catapult of the game stands on it)
CATAPULT_PLATFORM = 18.0
#: Lighthouse of the harbour: house position of the tower and height of the fire basket rim
GLASS_LANTERN = mat.get('yellow').variant('lantern', lo=0.35, hi=1.0, spec=0.6)


def _lighthouse():
    fx, fy = C.HARBOR_EXTRA_FIRE
    z = 120.0
    x, y = kit.house_point(fx, fy, z)
    return (x, y, z)


LIGHTHOUSE = _lighthouse()
