# SPDX-License-Identifier: GPL-2.0-or-later
"""Toy ships (BOOT_Z.LST): a lacquered wooden boat with one mast; standing with the sail furled, sailing with the
sail set; three construction stages on the slipway; crates on deck; the player pennant at the mast top.

The mast stands on the anchor (the ship's node), so the pennant positions of the game (noShip.cpp SHIPS_FLAG_POS,
x -6..5) sit on its top in every direction: standing about 72 px, sailing about 66 px above the water line.
Ships are never mirrored: all six directions are rendered with the sun.
"""

import math

from freedata import iso, material as mat, mesh as M

LENGTH, WIDTH, DEPTH = 60.0, 21.0, 14.0
HULL = mat.get('blue').variant('hull', lo=0.1, hi=0.9, spec=0.3)


def _outline(length, width):
    L, W = length / 2.0, width / 2.0
    pts = [(L, 0.0)]
    for k in range(1, 6):  # rounded bow
        a = math.pi / 2 * k / 6
        pts.append((L - L * 0.42 * (1 - math.cos(a)) - 0.0, W * math.sin(a)))
    pts += [(-L * 0.55, W), (-L * 0.88, W * 0.86), (-L, W * 0.55)]
    full = pts + [(x, -y) for x, y in reversed(pts[1:])]
    # x-axis mirror gives the other side; ensure the stern is flat
    return full


def hull(length=LENGTH, width=WIDTH, depth=DEPTH, planked=1.0, ribs=True, stripe=True):
    """Hull along x (bow east) standing on z = 0. planked 0..1: share of the planking from the keel upwards (the
    construction stages); ribs: the frame of the hull."""
    m = M.Model()
    outline = _outline(length, width)
    m.add(M.plank((-length / 2.0 + 1.0, 0, 0.8), (length / 2.0 + 1.5, 0, 0.8), 2.2, 1.6), 'nut', 'keel')
    if planked > 0:
        layers = 5
        n = max(1, int(round(layers * planked)))
        for k in range(n):
            f0 = k / layers
            s0 = 0.55 + 0.45 * (k + 1) / layers
            z0 = 1.0 + f0 * (depth - 1.0)
            hh = (depth - 1.0) / layers + 0.3
            mat_k = HULL if k < layers - 1 or not stripe else 'cream'
            if k % 2 and k < layers - 1:
                mat_k = HULL.variant(lo=0.05, hi=0.8)
            m.add(M.extrude([(x * s0, y * s0) for x, y in outline], hh).translate(0, 0, z0), mat_k, 'hull',
                  edge=(k == n - 1))
    if ribs and planked < 1.0:
        for x in [length * (-0.4 + 0.8 * k / 8) for k in range(9)]:
            w = width / 2.0 * (1.0 if abs(x) < length * 0.25 else 0.8)
            for s in (-1.0, 1.0):
                m.add(M.tube((x, s * 1.0, 1.0), (x, s * w, depth), 0.6, 5), 'birch', 'rib', thin=True)
        m.add(M.plank((-length * 0.45, width * 0.47, depth), (length * 0.42, width * 0.47, depth), 1.0, 1.0), 'birch',
              'rib')
        m.add(M.plank((-length * 0.45, -width * 0.47, depth), (length * 0.42, -width * 0.47, depth), 1.0, 1.0),
              'birch', 'rib')
    return m


def _deck(m):
    outline = _outline(LENGTH * 0.94, WIDTH * 0.9)
    m.add(M.extrude(outline, 0.6).translate(0, 0, DEPTH + 0.2), 'birch', 'deck', edge=False)
    rim = _outline(LENGTH * 0.985, WIDTH * 0.97)
    for (xa, ya), (xb, yb) in zip(rim, rim[1:] + rim[:1]):
        m.add(M.plank((xa, ya, DEPTH + 1.6), (xb, yb, DEPTH + 1.6), 1.0, 2.6), 'red', 'bulwark')
    # cabin at the stern
    m.add(M.box(12.0, 12.0, 7.0, bevel=0.6).translate(-LENGTH * 0.3, 0, DEPTH), 'cream', 'cabin')
    m.add(M.gable(14.0, 14.0, 4.0, overhang=0.8, thickness=0.8).translate(-LENGTH * 0.3, 0, DEPTH + 7.0), 'red',
          'cabin_roof')
    for s in (-1.0, 1.0):
        m.add(M.cylinder(1.4, 0.6, 10).rotate('x', 90 * s).translate(-LENGTH * 0.3, s * 6.2, DEPTH + 3.6),
              'blue', 'porthole', edge=False)
    # bowsprit
    m.add(M.tube((LENGTH * 0.42, 0, DEPTH + 1.0), (LENGTH * 0.62, 0, DEPTH + 6.0), 0.7, 6), 'nut', 'bowsprit',
          thin=True)


#: noShip.cpp SHIPS_FLAG_POS [standing, sailing][Direction W, NW, NE, E, SE, SW]: top left of the pennant
FLAG_POS = (((-3, -77), (-6, -71), (-3, -71), (-1, -71), (5, -63), (-1, -70)),
            ((3, -70), (0, -64), (3, -64), (-1, -70), (5, -63), (5, -63)))


def mast_spot(sailing, d):
    """(position of the mast along the keel, mast top height) for ImgDir d, so that the pennant the game draws at
    SHIPS_FLAG_POS hangs at the mast top."""
    fx, fy = FLAG_POS[1 if sailing else 0][(d + 3) % 6]
    yaw = math.radians(iso.DIR_YAW[d])
    c, s = math.cos(yaw), math.sin(yaw)
    along = max(-12.0, min(12.0, (fx - 0.6) / c))
    top = (-(fy + 1.0) + along * s * iso.GROUND_Y) / iso.HEIGHT_Z
    return along, top


def ship(sailing, d=iso.E):
    """Finished ship along +x (bow east), to be turned to ImgDir d; the mast stands at mast_spot(sailing, d)."""
    m = hull()
    _deck(m)
    mx, top = mast_spot(sailing, d)
    m.add(M.tube((mx, 0, DEPTH), (mx, 0, top), 1.1, 8, r1=0.7), 'nut', 'mast')
    m.add(M.sphere(1.2, 8).translate(mx, 0, top - 0.4), 'yellow', 'mast_knob')
    boom_z = DEPTH + 9.0
    if sailing:
        # gaff sail behind the mast (fore and aft: it reads in every direction of the hex grid), cream with a red
        # band, bellied a little to the side
        sail_h = top - 6.0 - boom_z
        rows = 7
        for k in range(rows):
            z = boom_z + sail_h * k / rows
            f = k / rows
            length = 30.0 * (1.0 - 0.55 * f)
            belly = 2.2 * math.sin(math.pi * (k + 0.5) / rows)
            band = 'red' if k in (2, 3) else 'cream'
            m.add(M.box(length, 0.8, sail_h / rows + 0.25).translate(mx - 1.2 - length / 2.0, belly, z), band,
                  'sail', edge=False)
        m.add(M.tube((mx - 1.0, 0, boom_z - 0.4), (mx - 31.0, 0, boom_z - 0.4), 0.6, 6), 'nut', 'boom', thin=True)
    else:
        # sail furled on the boom
        m.add(M.tube((mx - 1.0, 0, boom_z), (mx - 30.0, 0, boom_z), 0.6, 6), 'nut', 'boom', thin=True)
        m.add(M.tube((mx - 2.0, 0, boom_z + 1.4), (mx - 28.0, 0, boom_z + 1.2), 1.6, 8, r1=1.1), 'cream', 'furled')
    # jib stay from the mast top to the bowsprit
    m.add(M.tube((mx, 0, top - 4.0), (LENGTH * 0.6, 0, DEPTH + 5.5), 0.22, 4), 'cream', 'stay', thin=True,
          edge=False)
    return m


def wares():
    """Crates and sacks on deck (BOOT_Z 30+), along +x like the ship."""
    m = M.Model()
    for (x, y, s, z, c) in ((12.0, -3.0, 5.0, 0.0, 'birch'), (12.0, 3.2, 4.6, 0.0, 'oak'), (18.0, 0.0, 4.8, 0.0,
                                                                                            'birch'),
                            (13.0, 0.0, 4.2, 4.2, 'oak'), (-10.0, 2.5, 4.4, 0.0, 'birch')):
        m.add(M.box(s, s, s * 0.85, bevel=0.4).translate(x, y, DEPTH + 0.8 + z), c, 'crate')
    m.add(M.lathe([(2.0, 0.0), (2.4, 1.8), (1.8, 3.6), (0.5, 4.4)], 10).translate(-10.0, -3.0, DEPTH + 0.8),
          'cream', 'sack')
    return m


def stage(k):
    """Construction stage on the slipway: 0 keel, ribs and cradles; 1 the planked hull; 2 deck, cabin and mast
    (the standing ship, facing east)."""
    m = M.Model()
    if k == 0:
        m = hull(planked=0.0)
        for x in (-20.0, 0.0, 20.0):
            m.add(M.box(3.0, WIDTH + 6.0, 3.0, bevel=0.3).translate(x, 0, -0.5), 'oak', 'cradle')
        for x in (-28.0, 28.0):
            for s in (-1.0, 1.0):
                m.add(M.tube((x, s * (WIDTH / 2.0 + 4.0), 0.0), (x * 0.9, s * (WIDTH / 2.0 - 1.0), DEPTH + 3.0),
                             0.6, 5), 'birch', 'prop', thin=True)
    elif k == 1:
        m = hull(planked=1.0, ribs=False)
        m.add(M.extrude(_outline(LENGTH * 0.94, WIDTH * 0.9), 0.6).translate(0, 0, DEPTH + 0.2), 'birch', 'deck',
              edge=False)
    else:
        m = ship(False, iso.E)
        m.parts = [p for p in m.parts if p.name not in ('keel', 'hull')]
    return m
