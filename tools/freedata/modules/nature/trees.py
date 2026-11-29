# SPDX-License-Identifier: GPL-2.0-or-later
"""Trees of Spandorf: turned toy trees ("Spanbäume", cone stacks) for the nine tree types of the game.

MAP_0_Z 200 + 15 * type + frame and the shadows 350 + ... (role "tree images"):
    frames 0-7    full grown, swaying in the wind (4 positions forth and back)
    frames 8-10   growing (sizes 0-2), the forester's young tree
    frames 11-13  falling to the east, 14 lying
Stump after felling: 531 (shadow 631).

Every type has its own silhouette and colour so that the forester's mix reads at a glance:
    0 pine      umbrella pine: tall bare trunk, two flat turquoise pads on top
    1 birch     cream trunk with black rings, slim egg crown in light green
    2 oak       thick trunk, crown of glossy green balls
    3 palm1     leaning trunk of stacked rings, drooping fronds, coconuts
    4 palm2     short ringed trunk, round crown of spikes (yucca)
    5 pineapple turned golden fruit with a tuft of leaves (map files only, never planted)
    6 cypress   tall narrow spindle with turned rings, dark matte green
    7 cherry    round blossom crown in rose with cream flowers
    8 fir       cone stack ("Kegelstapel"), dark green
Units: world units = game pixels (freedata.iso); everything stands on z = 0 at the anchor (the map node).
"""

import math

import numpy as np

from freedata import material as mat, mesh as M

PINE, BIRCH, OAK, PALM1, PALM2, PINEAPPLE, CYPRESS, CHERRY, FIR = range(9)
NAMES = ('pine', 'birch', 'oak', 'palm1', 'palm2', 'pineapple', 'cypress', 'cherry', 'fir')

# Materials ----------------------------------------------------------------------------------------------------------
_LEAF = mat.get('green')
PINE_PAD = mat.get('teal').variant('pine_pad', lo=0.0, hi=0.85)
BIRCH_LEAF = _LEAF.variant('birch_leaf', lo=0.38, hi=1.0)
OAK_LEAF = _LEAF.variant('oak_leaf', lo=0.08, hi=0.9)
PALM_LEAF = _LEAF.variant('palm_leaf', lo=0.2, hi=0.95)
YUCCA = mat.get('felt').variant('yucca', lo=0.25, hi=1.0, spec=0.12)
CYPRESS_LEAF = mat.get('felt').variant('cypress_leaf', lo=0.0, hi=0.62, spec=0.1)
FIR_LEAF = _LEAF.variant('fir_leaf', lo=0.0, hi=0.62)
BLOSSOM = mat.get('red').variant('blossom', lo=0.5, hi=1.0, spec=0.22)
CHERRY_FRUIT = mat.get('red').variant('cherry_fruit', lo=0.1, hi=0.6)
BARK_LIGHT = mat.get('cream').variant('birch_bark', grain=0.05, grain_scale=0.7)
PALM_TRUNK = mat.get('sand').variant('palm_trunk', lo=0.3, hi=0.95, grain=0.07, grain_scale=0.8)
PINEAPPLE_BODY = mat.get('yellow').variant('pineapple', lo=0.05, hi=0.95)
RED_TRUNK = mat.get('nut').variant('red_trunk', lo=0.2, hi=1.0)


def _crown_sway(crown, sway, pivot_z):
    return crown.rotate('y', sway, (0.0, 0.0, pivot_z))


# Models (full grown, upright; sway in degrees, + = east) ------------------------------------------------------------


def pine(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(4.2, 0.0), (3.1, 1.4), (2.5, 8.0), (2.1, 40.0), (1.8, 58.0)], 10), RED_TRUNK, 'trunk')
    # a branch to the lower pad
    m.add(M.tube((0.0, 0.0, 49.0), (-7.0, 2.0, 57.0), 0.9, 6), RED_TRUNK, 'branch', thin=True)
    crown = M.Model()
    crown.add(M.lathe([(0.0, 0.0), (9.0, 1.0), (11.5, 3.0), (10.5, 5.2), (6.0, 7.2), (0.0, 7.8)], 18)
              .scale(1.0, 0.85, 1.0).translate(-7.0, 2.0, 55.0), PINE_PAD, 'pad_low')
    crown.add(M.lathe([(0.0, 0.0), (11.0, 1.0), (14.0, 3.4), (12.6, 6.0), (7.0, 8.4), (0.0, 9.0)], 18)
              .scale(1.0, 0.9, 1.0).translate(2.5, -1.0, 62.0), PINE_PAD, 'pad_top')
    m.extend(_crown_sway(crown, sway, 45.0))
    return m


def birch(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(3.0, 0.0), (2.4, 1.2), (1.9, 6.0), (1.6, 44.0)], 12), BARK_LIGHT, 'trunk')
    for z, h in ((6.5, 1.1), (13.0, 0.9), (19.0, 1.2), (26.0, 0.8), (32.0, 1.0)):  # black bark rings
        r = 1.9 - (z / 44.0) * 0.3 + 0.18
        m.add(M.lathe([(r, z), (r, z + h)], 12), 'black', 'ring', edge=False)
    crown = M.Model()
    crown.add(M.lathe([(0.0, 0.0), (5.5, 2.0), (8.6, 8.0), (9.4, 16.0), (8.0, 24.0), (4.6, 30.0), (0.0, 33.0)], 18),
              BIRCH_LEAF, 'crown')
    m.extend(_crown_sway(crown.translate(0, 0, 32.0), sway * 1.3, 32.0))
    return m


def oak(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(5.0, 0.0), (3.8, 1.6), (3.1, 6.0), (2.8, 16.0), (3.6, 21.0)], 12), 'oak', 'trunk')
    crown = M.Model()
    for k, (x, y, z, r) in enumerate(((0.0, 0.0, 36.0, 15.0), (-11.5, 4.0, 29.0, 9.5), (11.0, -3.0, 31.0, 10.0),
                                      (-4.0, -6.0, 48.0, 9.5), (6.5, 6.0, 45.0, 8.5), (-2.0, 9.0, 27.0, 8.0))):
        tone = OAK_LEAF if k % 2 == 0 else OAK_LEAF.variant(lo=0.02, hi=0.82)
        crown.add(M.sphere(r, 18).translate(x, y, z - r), tone, 'crown%d' % k)
    m.extend(_crown_sway(crown, sway, 20.0))
    return m


def _frond(length, droop, width=2.6):
    """A palm frond along +x: a flattened, bent leaf (two ellipsoid halves)."""
    f = M.Model()
    a = M.ellipsoid(length * 0.32, width, 0.7, 12).translate(length * 0.3, 0, -0.7).rotate('y', -droop * 0.25)
    b = M.ellipsoid(length * 0.32, width * 0.75, 0.6, 12).translate(length * 0.66, 0, -0.6 - length * 0.12)
    f.add(a.rotate('y', 0.0), PALM_LEAF, 'frond')
    f.add(b.rotate('y', droop * 0.5, (length * 0.45, 0, 0)), PALM_LEAF.variant(lo=0.12, hi=0.85), 'frond_tip')
    return f


def palm1(sway=0.0):
    m = M.Model()
    # leaning trunk of stacked rings: centres along a bent line
    pts = []
    for k in range(9):
        t = k / 8.0
        pts.append((-1.0 + 7.0 * t * t, 0.0, 44.0 * t))
    for k in range(8):
        (x0, y0, z0), (x1, y1, z1) = pts[k], pts[k + 1]
        r0 = 3.1 - 0.12 * k
        m.add(M.tube((x0, y0, z0), (x1, y1, z1 + 0.6), r0, 10, r1=r0 * 0.78), PALM_TRUNK if k % 2 == 0
              else PALM_TRUNK.variant(lo=0.2, hi=0.8), 'seg%d' % k)
    top = pts[-1]
    crown = M.Model()
    for k in range(7):
        yaw = k * 360.0 / 7.0 + 10.0
        fr = _frond(19.0, 34.0 + 8.0 * (k % 2)).rotate('y', -12.0).rotate('z', yaw)
        crown.extend(fr.translate(top[0], top[1], top[2] + 1.0))
    for (dx, dy) in ((1.6, 1.8), (-1.2, 1.9), (0.4, -1.9)):
        crown.add(M.sphere(1.7, 10).translate(top[0] + dx, top[1] + dy, top[2] - 3.4), 'nut', 'coconut')
    crown.add(M.sphere(2.4, 10).translate(top[0], top[1], top[2] - 1.0), PALM_LEAF, 'heart')
    m.extend(_crown_sway(crown, sway * 1.2, top[2] - 6.0))
    return m


def palm2(sway=0.0):
    m = M.Model()
    for k in range(6):
        z0 = 3.6 * k
        r = 3.6 - 0.14 * k
        m.add(M.lathe([(r * 0.82, z0), (r, z0 + 1.4), (r * 0.86, z0 + 3.6)], 10), PALM_TRUNK if k % 2
              else PALM_TRUNK.variant(lo=0.18, hi=0.78), 'ring%d' % k)
    zt = 21.0
    crown = M.Model()
    crown.add(M.sphere(5.0, 14).translate(0, 0, zt - 1.0), YUCCA.variant(lo=0.1, hi=0.7), 'core')
    k = 0
    for ring, (pitch, n, ln) in enumerate(((78.0, 9, 15.0), (45.0, 8, 16.0), (12.0, 6, 13.0))):
        for j in range(n):
            yaw = j * 360.0 / n + ring * 17.0
            spike = M.lathe([(1.3, 0.0), (1.0, ln * 0.6), (0.0, ln)], 6)
            spike = spike.rotate('y', pitch).rotate('z', yaw).translate(0, 0, zt + 4.0)
            crown.add(spike, YUCCA if k % 3 else YUCCA.variant(lo=0.15, hi=0.85), 'spike%d' % k)
            k += 1
    m.extend(_crown_sway(crown, sway, zt))
    return m


def pineapple(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(0.0, 0.0), (6.0, 0.6), (9.2, 5.0), (10.2, 11.0), (9.4, 17.0), (6.6, 22.0), (3.0, 24.4),
                   (0.0, 24.8)], 16), PINEAPPLE_BODY, 'fruit')
    for k in range(5):  # turned grooves: darker bands
        z = 3.5 + 4.0 * k
        r = (8.4, 10.0, 10.25, 9.4, 7.6)[k] + 0.2
        m.add(M.lathe([(r, z), (r, z + 0.9)], 16), mat.get('orange').variant(lo=0.2, hi=0.6), 'groove',
              edge=False)
    crown = M.Model()
    for j in range(7):
        yaw = j * 360.0 / 7.0
        leaf = M.lathe([(1.5, 0.0), (1.1, 5.0), (0.0, 11.0)], 6).rotate('y', 24.0).rotate('z', yaw)
        crown.add(leaf.translate(0, 0, 23.0), PALM_LEAF, 'leaf%d' % j)
    crown.add(M.lathe([(1.4, 0.0), (1.0, 6.0), (0.0, 13.0)], 6).translate(0, 0, 23.0), PALM_LEAF, 'leaf_top')
    m.extend(_crown_sway(crown, sway * 0.8, 22.0))
    return m


def cypress(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(2.6, 0.0), (1.9, 1.2), (1.6, 9.0)], 10), 'nut', 'trunk')
    prof = [(0.0, 6.0), (4.0, 7.0)]
    # spindle with turned rings: radius bulges along the height
    for k in range(9):
        z = 9.0 + 6.2 * k
        t = z / 66.0
        base = 7.6 * math.sin(math.pi * min(1.0, 0.18 + t * 0.95)) + 1.0
        prof += [(base * 0.86, z), (base, z + 3.6)]
    prof += [(2.2, 67.0), (0.0, 72.0)]
    crown = M.Model().add(M.lathe(prof, 16), CYPRESS_LEAF, 'crown')
    m.extend(_crown_sway(crown, sway * 0.6, 8.0))
    return m


def cherry(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(3.6, 0.0), (2.7, 1.4), (2.3, 8.0), (2.1, 16.0)], 12), RED_TRUNK, 'trunk')
    m.add(M.tube((0.0, 0.0, 12.0), (5.0, 1.0, 18.0), 1.0, 6), RED_TRUNK, 'branch_e', thin=True)
    m.add(M.tube((0.0, 0.0, 13.0), (-5.0, -1.0, 19.0), 1.0, 6), RED_TRUNK, 'branch_w', thin=True)
    crown = M.Model()
    crown.add(M.ellipsoid(15.5, 14.0, 12.5, 20).translate(0, 0, 15.0), BLOSSOM, 'crown')
    # cream blossoms and a few dark red cherries on the surface (deterministic positions)
    k = 0
    for ring, (el, n) in enumerate(((10.0, 9), (38.0, 7), (66.0, 4))):
        for j in range(n):
            az = math.radians(j * 360.0 / n + ring * 23.0)
            e = math.radians(el)
            x = 15.6 * math.cos(e) * math.cos(az)
            y = 14.1 * math.cos(e) * math.sin(az)
            z = 15.0 + 12.5 + 12.6 * math.sin(e)
            r = 1.5 if k % 3 else 1.3
            crown.add(M.sphere(r, 8).translate(x, y, z - r), 'cream' if k % 3 else CHERRY_FRUIT, 'dot%d' % k,
                      edge=False)
            k += 1
    m.extend(_crown_sway(crown, sway, 15.0))
    return m


def fir(sway=0.0):
    m = M.Model()
    m.add(M.lathe([(2.8, 0.0), (2.0, 1.2), (1.8, 10.0)], 10), 'nut', 'trunk')
    crown = M.Model()
    # cone stack: four cones, each with a turned lip, getting smaller to the top
    for k, (z, r, h) in enumerate(((7.0, 14.0, 20.0), (20.0, 11.5, 18.0), (32.0, 9.0, 16.0), (43.0, 6.4, 18.0))):
        prof = [(r * 0.55, z), (r, z + 1.2), (r * 0.94, z + 2.6), (r * 0.35, z + h * 0.8), (0.0, z + h)]
        tone = FIR_LEAF if k % 2 == 0 else FIR_LEAF.variant(lo=0.04, hi=0.7)
        crown.add(M.lathe(prof, 16), tone, 'cone%d' % k)
    crown.add(M.sphere(1.6, 8).translate(0, 0, 60.4), 'yellow', 'tip')
    m.extend(_crown_sway(crown, sway * 0.8, 8.0))
    return m


MODELS = (pine, birch, oak, palm1, palm2, pineapple, cypress, cherry, fir)
#: sway amplitude per type (degrees): stiff spindles move less than birches
SWAY = (2.2, 3.0, 2.4, 3.0, 2.0, 1.4, 1.6, 2.4, 1.8)
#: size of each type (full grown)
SIZE = (1.0, 1.06, 1.0, 1.1, 1.3, 1.0, 1.05, 1.12, 1.14)
#: growth sizes (frames 8-10)
GROWTH = (0.2, 0.42, 0.7)
#: falling angles (frames 11-13) and lying (14), degrees to the east
FALL = (24.0, 50.0, 72.0, 86.0)


def flatten_ground(model):
    """Squash everything below the ground onto it: a fallen crown lies flat on the felt instead of floating."""
    def clamp(mesh):
        v = mesh.v.copy()
        v[:, 2] = np.maximum(v[:, 2], 0.0)
        return M.Mesh(v, mesh.f, mesh.n, mesh.uvw)
    return model._map(clamp)


def frame_model(tree_type, frame):
    """Model of a tree type for one frame of the game (0-14)."""
    size = SIZE[tree_type]
    build = MODELS[tree_type]
    if frame < 8:
        k = (0.0, 0.5, 1.0, 0.5, 0.0, -0.5, -1.0, -0.5)[frame]
        a = SWAY[tree_type] * k
        return build(a).rotate('y', a * 0.3).scale(size)
    if frame < 11:
        return build().scale(size * GROWTH[frame - 8])
    return flatten_ground(build().scale(size).rotate('y', FALL[frame - 11]))


def stump():
    """What is left after felling (531): the stump with chips and a short log lying to the east."""
    m = M.Model()
    m.add(M.lathe([(4.6, 0.0), (3.8, 1.0), (3.4, 3.6), (3.5, 4.4)], 12), 'oak', 'stump')
    m.add(M.disc(3.2, 12).translate(0, 0, 4.45), mat.get('birch').variant(lo=0.55, hi=1.0), 'cut', edge=False)
    log = M.tube((10.0, -1.0, 2.2), (30.0, -4.0, 2.2), 2.2, 10)
    m.add(log, 'oak', 'log')
    m.add(M.disc(2.0, 10).rotate('y', 90).rotate('z', -8.5).translate(30.2, -4.0, 2.2),
          mat.get('birch').variant(lo=0.55, hi=1.0), 'log_end', edge=False)
    for k, (x, y) in enumerate(((6.5, 4.0), (4.0, 6.5), (8.5, 1.0), (-5.0, 4.5), (15.0, 3.5))):
        m.add(M.box(2.2, 1.2, 0.6).rotate('z', 37.0 * k).translate(x, y, 0.0), 'birch', 'chip%d' % k,
              shadow=False, edge=False)
    return m
