# SPDX-License-Identifier: GPL-2.0-or-later
"""Everything around the buildings: road flags, boundary stones, construction site signs, chimney smoke, mill sails,
harbour fires, pigs and donkeys of the farms, catapult stones, the flags of military buildings and the HQ tent.

Models stand on z = 0 with the anchor at the origin (world space, freedata.iso), unless they belong to a building
(mill sails, harbour lantern): those are built in house space and turned with kit.TURN like the building.
"""

import math

from freedata import iso, material as mat, mesh as M, palette

from . import houses, kit

FLAG_POLE = 'nut'
CLOTH = 'player'
FLAME_RED = mat.get('orange').variant('flame_red', lo=0.25, hi=0.75, ambient=0.55, diffuse=0.4, ao=0.0, spec=0.2)
FLAME = mat.get('orange').variant('flame', lo=0.5, hi=0.95, ambient=0.6, diffuse=0.35, ao=0.0, spec=0.2)
FLAME_CORE = mat.get('yellow').variant('flame_core', lo=0.6, hi=1.0, ambient=0.7, diffuse=0.3, ao=0.0)
PIG = mat.get('skin').variant('pig', lo=0.25, hi=1.0, spec=0.25)
DONKEY = mat.get('slate').variant('donkey', lo=0.3, hi=1.0, spec=0.2)
SMOKE = mat.get('stone')


def _cloth(width, height, frame, frames=8, strips=6, amp=1.0, material=CLOTH, taper=0.0, z_top=0.0, x0=0.0):
    """A waving cloth hanging from x0 (the pole) to +x, top edge at z_top: vertical strips displaced along y."""
    m = M.Model()
    dw = width / strips
    for k in range(strips):
        x = x0 + dw * (k + 0.5)
        f = (k + 0.5) / strips
        y = amp * f * math.sin(2 * math.pi * frame / frames - 1.3 * k)
        z_drop = 0.6 * f * math.sin(2 * math.pi * frame / frames - 1.3 * k + 1.0)
        h = height * (1.0 - taper * f)
        m.add(M.box(dw + 0.15, 0.6, h).translate(x, y, z_top - h - z_drop - (height - h) * 0.5), material,
              'cloth', edge=False)
    return m


# Road flags (ROM_Z 100 + 20 * type + frame, shadows + 10) ---------------------------------------------------------

def road_flag(kind, frame):
    """kind 0 normal, 1 large (donkey roads), 2 water."""
    m = M.Model()
    top = 40.0 if kind != 1 else 42.0
    base = 0.0
    if kind == 2:
        # floating barrel as base
        m.add(M.lathe([(2.6, 0.0), (3.2, 1.6), (2.8, 3.2)], 12), 'red', 'buoy')
        m.add(M.lathe([(3.25, 1.2), (3.25, 2.0)], 12), 'cream', 'buoy_band', edge=False)
        base = 3.0
    else:
        m.add(M.lathe([(1.6, 0.0), (1.2, 0.8), (0.0, 1.0)], 8), 'stone', 'foot', shadow=False)
    m.add(M.tube((0, 0, base), (0, 0, top), 0.55, 6), FLAG_POLE, 'pole', thin=True)
    m.add(M.sphere(1.0, 8).translate(0, 0, top - 0.4), 'yellow' if kind != 1 else 'gold_metal', 'knob')
    w, hgt = (9.0, 7.0) if kind != 1 else (11.0, 8.5)
    m.extend(_cloth(w, hgt, frame, amp=1.1, z_top=top - 1.5, x0=0.3, taper=0.25))
    if kind == 1:
        m.extend(_cloth(w, 1.4, frame, amp=1.1, z_top=top - 1.5 - hgt + 0.9, x0=0.3, taper=0.0,
                        material='cream').translate(0, 0.3, 0))
    return m.turn(-20.0)


# Boundary stone (ROM_Z 0/1) ---------------------------------------------------------------------------------------

def boundary_stone():
    m = M.Model()
    m.add(M.lathe([(2.6, 0.0), (2.4, 1.0), (1.9, 1.6), (1.8, 6.0), (2.2, 6.6), (2.2, 7.6)], 10),
          mat.get('stone').variant('boundary', lo=0.45, hi=1.0), 'stone')
    m.add(M.lathe([(2.3, 0.0), (2.0, 1.4), (0.0, 3.2)], 10).translate(0, 0, 7.4), CLOTH, 'cap')
    return m


# Construction site (ROM_Z 450/451 planning sign, 455/456 foundation stone) ----------------------------------------

def planning_sign():
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 15.0), 0.7, 6), 'oak', 'post', thin=True)
    board = M.box(13.0, 1.0, 9.0, bevel=0.3).translate(0, 0.9, 8.0)
    m.add(board, 'cream', 'board')
    # a little house drawn on the plan
    m.add(M.box(5.0, 0.5, 3.0).translate(0, 1.6, 10.0), 'blue', 'plan', edge=False)
    m.add(M.gable(0.5, 6.4, 2.6).rotate('z', 90).rotate('z', 90).translate(0, 1.6, 13.0), 'red', 'plan_roof',
          edge=False)
    m.add(M.plank((-4.0, 0, 0.0), (-4.0, 0, 3.4), 1.0, 1.0), 'oak', 'peg')
    m.add(M.plank((4.5, 3.0, 0.0), (4.5, 3.0, 3.0), 1.0, 1.0), 'oak', 'peg')
    return m.turn(-30.0)


def foundation_stone():
    m = M.Model()
    m.add(M.box(9.0, 7.0, 4.2, bevel=0.6).rotate('z', -30).translate(-3.0, 0.0, 0.0), 'stone', 'cornerstone')
    m.add(M.box(4.0, 0.5, 2.2).rotate('z', -30).translate(-1.6, 3.2, 1.0), 'yellow', 'plate', edge=False)
    for (x, y) in ((-14.0, -4.0), (10.0, -9.0), (12.0, 6.0)):
        m.add(M.plank((x, y, 0.0), (x, y, 4.0), 1.0, 1.0), 'oak', 'peg')
    m.add(M.tube((-14.0, -4.0, 3.4), (10.0, -9.0, 3.4), 0.2, 4), 'red', 'string', thin=True)
    m.add(M.tube((10.0, -9.0, 3.4), (12.0, 6.0, 3.4), 0.2, 4), 'red', 'string', thin=True)
    return m


# Chimney smoke (MAP_0_Z 700 + 8 * (type - 1) + frame; shadow items) -------------------------------------------------

#: per type: (puffs per cycle, rise height, end radius, drift to the right)
SMOKE_TYPES = {1: (3, 20.0, 3.4, 3.0), 2: (3, 26.0, 3.6, 4.0), 3: (4, 30.0, 3.8, 4.0), 4: (4, 48.0, 6.0, 6.0)}


def smoke(t, frame):
    """Puffs rising from the chimney top (the anchor) and fading. Type 1 frame 0 (index 700) is also the shadow of
    geologist signs (noSign.cpp): it shows only the youngest, smallest puff close to the anchor."""
    n, rise, r_end, drift = SMOKE_TYPES[t]
    m = M.Model()
    for j in range(n):
        u = (frame / 8.0 + j) / n          # 0 at the chimney .. 1 at the top
        if t == 1 and frame == 0 and j > 0:
            continue
        r = 1.2 + (r_end - 1.2) * min(1.0, u * 1.6)
        if u > 0.8:
            r *= 1.0 - (u - 0.8) * 2.5
        z = rise * u / iso.HEIGHT_Z
        x = drift * u * u + (1.5 if t == 1 and frame == 0 else 0.0)
        m.add(M.sphere(max(r, 0.8), 10).translate(x, 0.0, z), SMOKE, 'puff%d' % j)
        if r > 2.4:
            m.add(M.sphere(r * 0.6, 8).translate(x + r * 0.6, 0.0, z + r * 0.5), SMOKE, 'puff%db' % j)
    return m


def as_shadow(sprite):
    from freedata.sprite import Sprite
    px = sprite.pixels.copy()
    px[px != palette.TRANSPARENT] = palette.SHADOW
    return Sprite(px, sprite.nx, sprite.ny, 'shadow')


# Mill sails (ROM_Z 250 + 5 * (42 + f), shadow + 1) ----------------------------------------------------------------

def mill_sails(frame):
    """Four lattice sails turning around the hub of the mill (house space, turned like the building)."""
    hx, hy, hz = houses.MILL_HUB
    angle = frame * 90.0 / 8.0
    m = M.Model()
    arm = 30.0
    for k in range(4):
        a = angle + 90.0 * k
        s = M.Model()
        s.add(M.plank((0, 0, 0), (arm, 0, 0), 1.3, 1.3), 'nut', 'spar')
        # lattice: frame of the sail on one side of the spar
        s.add(M.box(arm - 8.0, 0.5, 7.0).translate(8.0 + (arm - 8.0) / 2.0, 0.4, 0.0), 'cream', 'sail', edge=True)
        for q in range(1, 5):
            s.add(M.box(0.7, 0.6, 7.2).translate(8.0 + (arm - 8.0) * q / 5.0, 0.9, 0.0), 'nut', 'lattice',
                  edge=False)
        s.add(M.box(arm - 8.0, 0.6, 0.7).translate(8.0 + (arm - 8.0) / 2.0, 0.9, 3.1), 'nut', 'lattice', edge=False)
        s.add(M.box(arm - 8.0, 0.6, 0.7).translate(8.0 + (arm - 8.0) / 2.0, 0.9, 7.0 - 0.7), 'nut', 'lattice',
              edge=False)
        m.extend(s.rotate('y', -a).translate(hx, hy, hz))
    m.add(M.cylinder(2.4, 2.6, 12).rotate('x', -90).translate(hx, hy, hz), 'red', 'hub')
    m.add(M.sphere(1.3, 8).translate(hx, hy + 2.6, hz - 1.3), 'yellow', 'hub_knob')
    return m.rotate('z', kit.TURN)


# Harbour fires ----------------------------------------------------------------------------------------------------

def _flame(h, r, lean):
    prof = [(0.0, 0.0), (r * 0.8, h * 0.1), (r, h * 0.28), (r * 0.72, h * 0.55), (r * 0.3, h * 0.8), (0.0, h)]
    return M.lathe(prof, 10).rotate('y', lean)


def flames(frame, scale=1.0, n=3):
    """A small fire: n lacquered flames flickering in 8 frames, standing on the origin."""
    m = M.Model()
    for k in range(n):
        t = 2 * math.pi * frame / 8.0 + k * 2.1
        x = (k - (n - 1) / 2.0) * 2.2 * scale
        h = (9.0 + 3.0 * math.sin(t) + 1.5 * math.sin(2 * t + k)) * scale * (1.15 if k == n // 2 else 0.85)
        r = (2.4 + 0.3 * math.sin(t + 1.0)) * scale
        lean = 10.0 * math.sin(t * 0.5 + k)
        m.add(_flame(h, r, lean).translate(x, 0, 0), FLAME_RED, 'flame%d' % k, edge=False)
        m.add(_flame(h * 0.65, r * 0.65, lean).translate(x, r * 0.4, 0.3), FLAME, 'inner%d' % k, edge=False)
        m.add(_flame(h * 0.35, r * 0.35, lean).translate(x, r * 0.7, 0.5), FLAME_CORE, 'core%d' % k, edge=False)
    return m


def harbor_lantern(frame):
    """Flame in the lantern room of the lighthouse (ROM_Z 500 + 5 f, drawn at the building anchor)."""
    lx, ly, lz = houses.LIGHTHOUSE
    g = lz - 22.0 + kit.PLINTH
    m = flames(frame, scale=1.25, n=3)
    return m.translate(lx, ly + 3.0, g + 2.0).rotate('z', kit.TURN)


# Farm animals -----------------------------------------------------------------------------------------------------

def pig(scale, frame, anim=0):
    """Toy pig facing west (screen left), standing on the origin. anim 0 eat, 1 trot, 2 sniff, 3 wag; 12 frames."""
    t = 2 * math.pi * frame / 12.0
    m = M.Model()
    bob = 0.0
    nod = 0.0
    turn = 0.0
    if anim == 0:
        nod = 18.0 * max(0.0, math.sin(t))
    elif anim == 1:
        bob = 0.5 * abs(math.sin(t * 2))
    elif anim == 2:
        turn = 25.0 * math.sin(t)
    body = M.ellipsoid(4.6, 3.0, 3.0, 12).translate(0, 0, 1.6 + bob)
    m.add(body, PIG, 'body')
    head = M.Model()
    head.add(M.sphere(2.2, 10), PIG, 'head')
    head.add(M.cylinder(1.0, 1.0, 8).rotate('y', -90).translate(-1.8, 0, 1.6), PIG.variant(lo=0.15, hi=0.8),
             'snout')
    for s in (-1.0, 1.0):
        head.add(M.lathe([(0.8, 0.0), (0.0, 1.6)], 4, smooth=False).rotate('x', s * 25).translate(0.2, s * 1.2, 3.4),
                 PIG, 'ear')
    head = head.rotate('y', -nod, pivot=(1.0, 0, 1.0)).rotate('z', turn, pivot=(1.0, 0, 0))
    m.extend(head.translate(-4.6, 0, 2.6 + bob))
    for (x, y) in ((-2.6, -1.6), (-2.6, 1.6), (2.6, -1.6), (2.6, 1.6)):
        m.add(M.cylinder(0.8, 1.8, 6).translate(x, y, 0.0), PIG.variant(lo=0.15, hi=0.7), 'leg')
    wag = 30.0 * math.sin(t * 3) if anim == 3 else 0.0
    m.add(M.tube((4.4, 0, 4.0 + bob), (5.6, 0.0, 5.0 + bob), 0.4, 5).rotate('z', wag, pivot=(4.4, 0, 0)), PIG,
          'tail', thin=True)
    return m.scale(scale)


def donkey_head(frame):
    """Toy donkey head looking out of the stall (MAP_0_Z 2180 + f): nods and moves its ears."""
    t = 2 * math.pi * frame / 8.0
    m = M.Model()
    nod = 10.0 * math.sin(t)
    h = M.Model()
    h.add(M.ellipsoid(1.8, 1.9, 2.6, 10), DONKEY, 'head')
    h.add(M.ellipsoid(1.4, 1.5, 1.4, 8).translate(0, 1.3, 0.2), 'cream', 'muzzle')
    for s in (-1.0, 1.0):
        ear = M.lathe([(0.7, 0.0), (0.5, 1.6), (0.0, 3.0)], 6).rotate('x', -10).rotate('y', s * (18 + 8 *
                                                                                          math.sin(t + s)))
        h.add(ear.translate(s * 1.0, -0.4, 4.4), DONKEY, 'ear')
        h.add(M.sphere(0.35, 5).translate(s * 0.8, 1.6, 3.4), 'black', 'eye', edge=False, thin=True)
    m.add(M.tube((0, -1.0, 0.0), (0, -0.4, 3.0), 1.6, 8), DONKEY, 'neck')
    m.extend(h.rotate('x', nod, pivot=(0, 0, 2.0)).translate(0, 0, 2.6))
    return m


# Military flags ---------------------------------------------------------------------------------------------------

BORDER_COLORS = ('cream', 'yellow', 'red')   # far, middle, near (FrontierDistance)


def border_flag(dist, frame):
    """Frontier distance flag: a small pole with a white, yellow or red flag (MAP_0_Z 3150 + 4 d + f)."""
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 25.0), 0.45, 6), FLAG_POLE, 'pole', thin=True)
    m.add(M.sphere(0.8, 6).translate(0, 0, 24.6), 'yellow', 'knob')
    m.extend(_cloth(9.0, 6.5, frame, frames=4, strips=5, amp=0.9, material=BORDER_COLORS[dist], z_top=24.0,
                    x0=0.2))
    if dist == 2:
        m.extend(_cloth(9.0, 1.4, frame, frames=4, strips=5, amp=0.9, material='cream', z_top=21.0, x0=0.2)
                 .translate(0, 0.3, 0))
    return m.turn(-20.0)


def troop_pennant(frame):
    """Player pennant hanging on the right of a pole (MAP_0_Z 3162 + f; anchor = top left at the pole)."""
    return _cloth(10.0, 5.0, frame, frames=8, strips=5, amp=0.9, taper=0.6, z_top=4.0, x0=0.2).turn(-20.0)


# Catapult stone (MAP_0_Z 3100-3105) -------------------------------------------------------------------------------

def stone_flying():
    m = M.Model()
    m.add(M.sphere(2.8, 8, smooth=False).scale(1.0, 0.9, 0.85), 'stone', 'stone')
    return m


#: Arm angles of the catapult (degrees from the throwing direction, in its vertical plane): at rest the cup lies at
#: the back, after the shot the arm stands against the stop bar and swings back a little
CATAPULT_ARM = {'rest': 200.0, 'loaded': 200.0, 'shot': 75.0, 'bounce': 105.0}


def catapult(phase='rest'):
    """Toy catapult on a turntable (ROM_BOBS 1775-1798, the sling tower icon): a red wheeled frame, two posts with
    the axle, a throwing arm with a cup, a stop bar in front; throws towards +x. phase: 'rest', 'loaded', 'shot',
    'bounce'."""
    m = M.Model()
    wood = mat.get('oak').variant('catapult', lo=0.25, hi=1.0)
    m.add(M.cylinder(9.0, 1.0, 18).translate(0, 0, 0.0), mat.get('nut').variant('turntable', lo=0.15, hi=0.7),
          'turntable', shadow=False)
    for s in (-1.0, 1.0):
        m.add(M.box(17.0, 1.6, 1.6, bevel=0.3).translate(0, s * 3.6, 2.4), 'red', 'cat_rail')
        for x in (-6.0, 6.0):
            m.add(M.cylinder(2.0, 1.0, 12).rotate('x', 90).translate(x, s * 4.9, 2.6), 'yellow', 'cat_wheel')
        m.add(M.plank((-3.0, s * 3.6, 3.0), (0.0, s * 3.6, 9.5), 1.4, 1.4), wood, 'cat_post')
        m.add(M.plank((3.0, s * 3.6, 3.0), (0.0, s * 3.6, 9.5), 1.4, 1.4), wood, 'cat_post')
        m.add(M.plank((5.5, s * 3.6, 3.0), (4.0, s * 3.6, 12.5), 1.2, 1.2), wood, 'cat_stop_post')
    for x in (-7.0, 7.0):
        m.add(M.box(1.4, 8.6, 1.2, bevel=0.2).translate(x, 0, 2.6), 'red', 'cat_cross')
    m.add(M.tube((4.0, -4.4, 12.5), (4.0, 4.4, 12.5), 0.6, 8), 'red', 'cat_stop')
    m.add(M.tube((0, -4.6, 9.5), (0, 4.6, 9.5), 0.6, 8), 'iron', 'cat_axle')
    a = math.radians(CATAPULT_ARM[phase])
    d = (math.cos(a), 0.0, math.sin(a))
    end = (12.5 * d[0], 0.0, 9.5 + 12.5 * d[2])
    m.add(M.plank((-2.0 * d[0], 0.0, 9.5 - 2.0 * d[2]), end, 1.6, 1.6), wood, 'cat_arm')
    cup = M.lathe([(0.0, 0.0), (2.2, 0.4), (2.5, 1.8)], 12)
    # the cup opens away from the arm's side that faces the axle (upwards at rest)
    n = (-d[2], 0.0, d[0]) if phase in ('shot', 'bounce') else (d[2] * -1.0, 0.0, -d[0] * -1.0)
    tilt = math.degrees(math.atan2(n[0], n[2]))
    m.add(cup.rotate('y', tilt).translate(*end), 'iron', 'cat_cup')
    if phase == 'loaded':
        m.add(M.sphere(2.0, 8, smooth=False).scale(1.0, 0.9, 0.85).translate(end[0] + 0.6 * n[0], 0.0,
                                                                              end[2] + 1.6), 'stone', 'cat_stone')
    return m


def stone_impact(frame):
    """Dust and splinters spreading from the point of impact (4 frames)."""
    m = M.Model()
    s = 0.4 + 0.25 * frame
    for k in range(7):
        a = 2 * math.pi * k / 7 + 0.4
        d = 3.0 + 7.0 * s
        z = max(0.0, 7.0 * s * (1.4 - s)) + (k % 3)
        r = 1.0 + 0.8 * (k % 2)
        m.add(M.sphere(r, 6, smooth=False).translate(d * math.cos(a), d * math.sin(a), z), 'stone', 'splinter%d' % k)
    for k in range(4):
        a = 2 * math.pi * k / 4
        r = 3.0 + 2.5 * s
        m.add(M.sphere(r, 10).scale(1.0, 1.0, 0.7).translate(2.5 * s * math.cos(a), 2.5 * s * math.sin(a),
                                                              2.0 * s), mat.get('sand').variant(lo=0.3, hi=1.0),
              'dust%d' % k, edge=(frame < 3))
    return m


# HQ tent (MIS0BOBS 6/7: the HQ before it is built, e.g. after an expedition) ---------------------------------------

def hq_tent():
    m = M.Model()
    stripes = ('plum', 'cream')
    n = 10
    prof = [(26.0, 0.0), (24.0, 14.0), (8.0, 30.0), (0.0, 34.0)]
    body = M.lathe(prof, 20, smooth=False)
    m.add(body.scale(1.15, 0.85, 1.0), stripes[1], 'tent')
    for k in range(n):
        a = 2 * math.pi * k / n
        m.add(M.tube((26.0 * 1.15 * math.cos(a), 26.0 * 0.85 * math.sin(a), 0.0),
                     (8.0 * 1.15 * math.cos(a), 8.0 * 0.85 * math.sin(a), 30.0), 1.6, 5), stripes[0], 'tent_stripe',
              edge=False)
    m.add(M.tube((0, 0, 30.0), (0, 0, 46.0), 0.6, 6), FLAG_POLE, 'pole', thin=True)
    m.add(M.sphere(1.4, 8).translate(0, 0, 45.6), 'gold_metal', 'knob')
    m.add(M.box(8.0, 1.0, 12.0).translate(0, 26.0 * 0.85 - 0.6, 0.0).rotate('z', 30.0), 'black', 'entrance',
          edge=False)
    # crates and a barrel beside it
    m.add(M.box(6.0, 6.0, 5.0, bevel=0.5).translate(-30.0, 14.0, 0.0), 'birch', 'crate')
    m.add(M.lathe([(2.4, 0.0), (2.8, 3.0), (2.4, 6.0)], 12).translate(-36.0, 8.0, 0.0), 'oak', 'barrel')
    return m
