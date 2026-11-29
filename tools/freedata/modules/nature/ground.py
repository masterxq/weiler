# SPDX-License-Identifier: GPL-2.0-or-later
"""Granite piles and grain fields of Spandorf.

Granite (MAP_0_Z 516 + 6 * type + size, shadows 616 + ...): heaps of toy building blocks, the quarry turns them into
"Bausteine". Size 5 is the full heap, every blow of the stonemason takes the top blocks away (size 0 is the last
block). Type 0 is a heap of square blocks, arches and rods in warm light grey; type 1 rounder, with sandstone
coloured blocks and pebbles. Both are clearly lighter than the mountain ground and keep a dark outline.

Grain (532 + 5 * type + size, shadows 632 + ...): a plot of brown earth with rows of turned grain pegs; size 0 seeds,
1 green shoots, 2 green-yellow, 3 ripe gold (also shown while it withers), 4 harvested stubble (an environment object
after the harvest, nofFarmer.cpp; added in AP10). Type 0 wheat (gold ears in straight rows), type 1 barley (orange
ears, staggered rows).
"""

import math

from freedata import material as mat, mesh as M

GRANITE = mat.get('stone').variant('granite', lo=0.32, hi=1.0, ambient=0.3)
GRANITE_DARK = mat.get('stone').variant('granite_dark', lo=0.18, hi=0.85, ambient=0.3)
SANDSTONE = mat.get('sand').variant('sandstone', lo=0.3, hi=1.0, ambient=0.3)
PEBBLE = mat.get('slate').variant('pebble', lo=0.3, hi=1.0, spec=0.15)

EARTH = mat.get('sand').variant('earth', lo=0.12, hi=0.5, ao=0.0)
FURROW = mat.get('sand').variant('furrow', lo=0.2, hi=0.62, ao=0.0)
SHOOT = mat.get('green').variant('shoot', lo=0.3, hi=1.0)
STALK_GREEN = mat.get('felt').variant('stalk_green', lo=0.35, hi=1.0, spec=0.1)
STALK_RIPE = mat.get('straw').variant('stalk_ripe', lo=0.35, hi=1.0)
EAR_RIPE = mat.get('yellow').variant('ear', lo=0.25, hi=1.0)
EAR_BARLEY = mat.get('orange').variant('ear_barley', lo=0.25, hi=0.95)
EAR_YOUNG = mat.get('green').variant('ear_young', lo=0.45, hi=1.0)


# Granite --------------------------------------------------------------------------------------------------------------


def _arch(w, d, h):
    """A toy arch block: a box with a half round cut out at the bottom (extruded along y)."""
    pts = [(-w / 2, 0.0), (-w / 2, h), (w / 2, h), (w / 2, 0.0), (w * 0.26, 0.0)]
    for k in range(1, 8):
        a = math.pi * k / 8
        pts.append((w * 0.26 * math.cos(a), h * 0.55 * math.sin(a)))
    pts.append((-w * 0.26, 0.0))
    ext = M.extrude(pts, d)  # polygon in (x, y), height along z
    return ext.rotate('x', 90).translate(0, d / 2, 0)


def _block(kind, size, material):
    s = size
    if kind == 'cube':
        return M.box(s, s, s, bevel=0.9)
    if kind == 'brick':
        return M.box(s * 1.8, s * 0.9, s * 0.8, bevel=0.8)
    if kind == 'slab':
        return M.box(s * 1.5, s * 1.2, s * 0.5, bevel=0.6)
    if kind == 'rod':
        return M.cylinder(s * 0.42, s * 1.9, 12).rotate('y', 90).translate(-s * 0.95, 0, s * 0.42)
    if kind == 'pillar':
        return M.cylinder(s * 0.5, s * 1.1, 12)
    if kind == 'arch':
        return _arch(s * 1.6, s * 0.8, s * 0.95)
    if kind == 'roof':
        return M.gable(s * 1.0, s * 1.2, s * 0.7).translate(0, 0, 0)
    if kind == 'pebble':
        return M.ellipsoid(s * 0.75, s * 0.6, s * 0.45, 12)
    raise ValueError(kind)


#: Blocks of the two heaps, bottom to top: (kind, size, x, y, z, yaw, material). The pile of size n shows the first
#: COUNT[n] blocks, so the stonemason takes the blocks from the top.
HEAPS = (
    [  # type 0: square blocks, arches, rods
        ('brick', 11, -16, 6, 0, 8, GRANITE), ('cube', 11, 4, 9, 0, -12, GRANITE),
        ('slab', 11, 20, 2, 0, 22, GRANITE_DARK), ('arch', 11, -6, -6, 0, -4, GRANITE),
        ('cube', 10, -24, -6, 0, 30, GRANITE_DARK), ('brick', 10, 14, -10, 0, -30, GRANITE),
        ('rod', 9, -14, 2, 9.4, 14, GRANITE_DARK), ('cube', 10, 6, 4, 10.0, 18, GRANITE),
        ('pillar', 9, 22, -6, 0, 0, GRANITE), ('slab', 10, -4, -8, 10.6, -14, GRANITE),
        ('cube', 9, -20, -10, 9.6, 6, GRANITE), ('brick', 9, 12, -6, 7.6, 40, GRANITE_DARK),
        ('arch', 10, 0, -1, 15.4, 10, GRANITE), ('cube', 8, -12, -4, 15.8, -20, GRANITE),
        ('roof', 9, 4, -4, 20.8, -10, GRANITE_DARK), ('cube', 7, 14, -10, 16.0, 25, GRANITE),
        ('pillar', 6, -6, -8, 21.4, 0, GRANITE), ('cube', 7, 2, -4, 27.2, 15, GRANITE),
    ],
    [  # type 1: sandstone blocks and pebbles, rounder outline
        ('pebble', 14, -18, 6, 0, 10, PEBBLE), ('cube', 11, 0, 10, 0, 20, SANDSTONE),
        ('slab', 12, 20, 4, 0, -16, GRANITE), ('pebble', 13, -26, -8, 0, 40, GRANITE),
        ('brick', 11, -4, -6, 0, -8, SANDSTONE), ('pebble', 12, 24, -10, 0, 0, PEBBLE),
        ('cube', 10, 10, -12, 0, 35, GRANITE), ('arch', 11, -16, 0, 9.6, 20, SANDSTONE),
        ('pebble', 11, 10, 4, 6.0, 0, GRANITE), ('cube', 10, 2, -4, 10.6, -25, SANDSTONE),
        ('pebble', 10, 24, -6, 7.4, 50, PEBBLE), ('rod', 9, -22, -10, 9.4, 60, GRANITE),
        ('cube', 9, -10, -6, 15.6, 12, GRANITE), ('pebble', 10, 12, -8, 14.0, 20, SANDSTONE),
        ('slab', 9, 0, -2, 21.0, 30, GRANITE), ('pebble', 8, -14, -10, 21.2, 0, PEBBLE),
        ('cube', 8, 4, -4, 25.4, -10, SANDSTONE), ('pebble', 7, -4, -6, 31.0, 0, GRANITE),
    ],
)
#: Number of blocks and overall size per size 0-5: the heap gets lower and narrower as it is quarried
COUNT = (3, 5, 8, 11, 14, 18)
SIZE_SCALE = (0.6, 0.76, 0.9, 1.0, 1.0, 1.0)
#: Overall size per type (the second heap is a little larger, as in the role sizes)
HEAP_SCALE = (1.18, 1.25)


def granite(heap_type, size):
    m = M.Model()
    for k, (kind, s, x, y, z, yaw, material) in enumerate(HEAPS[heap_type][:COUNT[size]]):
        b = _block(kind, s, material).rotate('z', yaw).translate(x, y, z)
        m.add(b, material, 'block%d' % k)
    return m.scale(HEAP_SCALE[heap_type] * SIZE_SCALE[size])


# Grain ----------------------------------------------------------------------------------------------------------------

#: Half size of the plot: a diamond around the node (screen +-34 x +-12 px)
PLOT_X = 33.0
PLOT_Y = 20.0


def _inside(x, y, margin=0.0):
    return abs(x) / (PLOT_X - margin) + abs(y) / (PLOT_Y - margin * 0.6) <= 1.0


def _plot():
    pts = [(PLOT_X, 0.0), (0.0, PLOT_Y), (-PLOT_X, 0.0), (0.0, -PLOT_Y)]
    m = M.Model()
    m.add(M.extrude(pts, 0.8), EARTH, 'earth', shadow=False, edge=False)
    return m


def grain(field_type, size):
    m = _plot()
    rows = 7
    for r in range(rows):
        y = -PLOT_Y + (r + 0.5) * 2 * PLOT_Y / rows
        half = PLOT_X * (1.0 - abs(y) / PLOT_Y) - 2.0
        if half <= 1.0:
            continue
        m.add(M.tube((-half, y, 0.8), (half, y, 0.8), 0.9, 6), FURROW, 'furrow%d' % r, shadow=False, edge=False)
        step = 5.0
        n = int(2 * half // step)
        off = (step / 2.0 if field_type == 1 and r % 2 else 0.0)
        for j in range(n + 1):
            x = -n * step / 2.0 + j * step + off
            if not _inside(x, y, 2.5):
                continue
            wob = ((r * 7 + j * 3) % 5 - 2) * 0.25
            _plant(m, field_type, size, x, y, wob, r * 31 + j)
    return m


def _plant(m, field_type, size, x, y, wob, k):
    if size == 0:  # seeds: a small green dot on the furrow
        m.add(M.sphere(0.9, 6).translate(x, y, 0.9), SHOOT, 'seed', shadow=False, edge=False)
        return
    if size == 4:  # harvested (AP10): short cut stubble
        m.add(M.tube((x, y, 0.8), (x + 0.3 * wob, y, 2.6 + 0.4 * wob), 0.6, 5), STALK_RIPE, 'stubble', thin=True,
              edge=False)
        return
    h = (3.6, 7.2, 10.0)[size - 1] + wob
    lean = 6.0 * math.sin(k * 1.7)
    stalk_mat = STALK_GREEN if size < 3 else STALK_RIPE
    top = (x + h * math.sin(math.radians(lean)) * 0.5, y, h)
    m.add(M.tube((x, y, 0.8), top, 0.55, 5), stalk_mat, 'stalk', thin=True, edge=False)
    if size == 1:
        m.add(M.ellipsoid(1.0, 1.0, 1.4, 6).translate(top[0], top[1], h - 1.0), SHOOT, 'shoot', edge=False)
        return
    ear = EAR_YOUNG if size == 2 else (EAR_RIPE if field_type == 0 else EAR_BARLEY)
    if field_type == 0:
        m.add(M.ellipsoid(1.25, 1.25, 2.6, 8).translate(top[0], top[1], h - 1.2), ear, 'ear', edge=False)
    else:
        m.add(M.ellipsoid(1.1, 1.1, 2.0, 8).rotate('y', 25.0).translate(top[0] + 0.8, top[1], h - 1.4), ear, 'ear',
              edge=False)
