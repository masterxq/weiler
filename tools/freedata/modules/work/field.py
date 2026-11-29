# SPDX-License-Identifier: GPL-2.0-or-later
"""Work out in the field (ROM_BOBS): feller, stonemason, gardener, farmer, angler, hunter, prospector, leveller,
builder and boatwright. These figures stand on the node they work at (the tree, the granite, the field, the shore,
the building site); the images keep the frame counts and orders of figures/nof*.cpp.
"""

import math

import numpy as np

from freedata import iso, material as mat, mesh as M, puppet as P

from ..icons import people, wares as W
from ..figures import walk
from . import kit as K
from .kit import arm, pts

J = people


# Shared tools ---------------------------------------------------------------------------------------------------------

def _swing_tool(w, pose, tool, grip, angle, scale=1.0, yaw=0.0, blade=1.0, left_along=2.4, two=True):
    """Tool in the right hand (forward kinematics of pose.arm_r) at `angle` in the swing plane; the left hand grips
    the handle `left_along` units further up (inverse kinematics). blade=+1 turns the picture's -x side (the blade of
    an axe, the face of a hammer) along the swing, -1 against it. Returns (pose, items)."""
    hr = K.hand(w.look, pose, 'r')
    z = K.swing_dir(angle, yaw)
    x = -blade * K.normal_dir(angle, yaw)
    item = K.orient(tool, grip, hr, z, x, scale)
    if two:
        pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr + z * left_along * scale))
    return pose, item


# Feller: 24-31 ------------------------------------------------------------------------------------------------------

#: (arm pitch, axe angle, lean) per frame; 27 is the blow (sound at (nowId - 10) % 8 == 3), 24 is also held while the
#: tree falls
FELL = ((55.0, 35.0, 0.0), (125.0, 125.0, -3.0), (165.0, 170.0, -6.0), (95.0, -2.0, 10.0),
        (88.0, -6.0, 9.0), (70.0, 15.0, 5.0), (55.0, 32.0, 2.0), (50.0, 38.0, 0.0))
#: The tree stands 9 px east of the image anchor (nofWoodcutter draws at the tree node - (9, 0))
TREE_X = 9.0


def feller(k):
    w = K.walker(J.WOODCUTTER)
    p, ang, lean = FELL[k]
    pose = P.Pose(lean=lean, head_yaw=30.0, arm_r=arm(p, -10), arm_l=arm(p, 10))
    pose, items = _swing_tool(w, pose, W.axe(), (0.0, 0.0, 1.0), ang, 1.05)
    if k in (3, 4, 5):
        # chips flying off the trunk
        t = k - 3
        chips = [(TREE_X - 2.5 - 2.0 * t, 1.5 + 1.2 * t, 7.0 + 2.6 * t - 0.8 * t * t),
                 (TREE_X - 2.0 - 1.0 * t, -1.0 - 1.4 * t, 8.0 + 3.2 * t - 1.0 * t * t),
                 (TREE_X - 3.0 - 2.6 * t, 0.4, 6.0 + 1.8 * t - 0.9 * t * t)]
        items.extend(K.bits(chips[:2 + (t > 0)], 0.65, 'birch', 'chip'))
    return K.placed(K.worker(w, pose, items), 0.0)


# Stonemason: 40-47 --------------------------------------------------------------------------------------------------

#: The mason stands in front of the granite heap (world point) and hits it facing MASON_YAW
MASON_AT = (-9.0, 21.0)
MASON_YAW = 320.0
#: (arm pitch, hammer angle, lean); 45 is the blow (sound at nowId % 8 == 5)
HEW = ((70.0, 40.0, 0.0), (120.0, 110.0, -2.0), (160.0, 160.0, -5.0), (175.0, 185.0, -7.0),
       (130.0, 60.0, 4.0), (88.0, -10.0, 12.0), (80.0, 5.0, 8.0), (72.0, 30.0, 3.0))


def mason(k):
    w = K.walker(J.STONEMASON)
    p, ang, lean = HEW[k]
    pose = P.Pose(lean=lean, head_yaw=K.face_yaw(MASON_YAW, 35.0), arm_r=arm(p, -8), arm_l=arm(p, 8))
    pose, items = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), ang, 0.95)
    if k >= 5:
        t = k - 5
        rng = np.random.default_rng(40 + k)
        hit = pts(9.0, 0.5, 5.5)
        chips = []
        for j in range(6):
            a = math.radians(-160 + 55 * j + rng.uniform(-10, 10))
            r = 3.0 + 4.5 * t + rng.uniform(0, 1.5)
            chips.append(hit + (math.cos(a) * r * 0.6 - 1.0, math.sin(a) * r, 2.0 + 3.0 * t - 1.6 * t * t))
        items.extend(K.bits(chips, 0.7 if t < 2 else 0.6, K.CHIP, 'chip'))
    return K.placed(K.worker(w, pose, items), MASON_YAW, MASON_AT)


# Keyframes ------------------------------------------------------------------------------------------------------------

def keyed(keys, t):
    """Linear interpolation of keyframes {time: tuple of numbers} at time t."""
    ts = sorted(keys)
    if t <= ts[0]:
        return keys[ts[0]]
    for a, b in zip(ts, ts[1:]):
        if a <= t <= b:
            f = (t - a) / float(b - a)
            return tuple(x + (y - x) * f for x, y in zip(keys[a], keys[b]))
    return keys[ts[-1]]


# Gardener: 48-83 (36 frames played once: dig a hole, plant the sapling) --------------------------------------------

GARDEN_AT = (-9.0, 5.0)       # the hole (the new tree) is the node itself, the gardener stands beside it
GARDEN_YAW = 20.0
#: keyframes: (arm pitch, spade angle, lean, kneel, spade depth)
DIG = {0: (40.0, 95.0, 0.0, 0.0, 0.0), 4: (60.0, 100.0, 4.0, 0.0, 0.0), 7: (50.0, 102.0, 6.0, 0.0, 2.2),
       9: (35.0, 75.0, -2.0, 0.0, 1.5), 11: (60.0, 50.0, 2.0, 0.0, -1.0), 13: (85.0, 30.0, 4.0, 0.0, -3.0),
       15: (60.0, 95.0, 2.0, 0.0, 0.0), 18: (50.0, 102.0, 6.0, 0.0, 2.2), 20: (35.0, 75.0, -2.0, 0.0, 1.5),
       22: (60.0, 50.0, 2.0, 0.0, -1.0), 23: (40.0, 95.0, 0.0, 0.0, 0.0)}


def _to_body(world, at, yaw):
    """Body space (x, y) of a world point for a figure standing at `at` heading `yaw`."""
    dx, dy = world[0] - at[0], world[1] - at[1]
    a = math.radians(-yaw)
    return (dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a))


def _hole(m, heap):
    """The planting hole at the node with the dug out soil beside it."""
    m.add(M.disc(2.4, 12).scale(1.0, 0.8, 1.0).translate(0.0, 0.0, 0.05), K.SOIL.variant('hole', lo=0.1, hi=0.45), 'hole',
          edge=False, shadow=False)
    if heap > 0:
        m.add(M.sphere(1.0, 10).scale(2.2, 1.8, 1.2 * heap).translate(2.5, 4.5, 0.0), K.SOIL, 'heap')


def gardener(k):
    w = K.walker(J.FORESTER)
    items = M.Model()
    scene = M.Model()
    spade = W.shovel()
    hole_body = K.pts(*_to_body((0.0, 0.0), GARDEN_AT, GARDEN_YAW), 0.0)
    heap = 0.0 if k < 8 else (0.6 if k < 19 else 1.0)
    if k <= 23:
        p, ang, lean, kneel, depth = keyed(DIG, k)
        pose = P.Pose(lean=lean, head_yaw=25.0, arm_r=arm(p, -12), arm_l=arm(p + 25, 8))
        hr = K.hand(w.look, pose, 'r')
        z = K.swing_dir(-ang)                       # the blade points down from the grip
        tool = K.orient(spade, (0.0, 0.0, 8.0), hr, -z, K.pts(0, 1, 0), 0.8)
        tool = tool.translate(0, 0, -depth * 0.3)
        items.extend(tool)
        pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr - z * 5.0))
        if k in (12, 13, 21, 22):
            items.extend(K.bits([hr - z * 9.0 + (0, 1.0 * j, 1.0 + j) for j in range(3)], 0.8, K.SOIL, 'soil'))
        sap_at = K.pts(3.0, 7.0, 0.0)
        items.extend(people.sapling().scale(0.8).translate(*sap_at))
    else:
        # kneel, take the sapling, set it into the hole, press the soil, stand up (35: done)
        t = k - 24
        kneel = (0.0, 0.3, 0.6, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0.6, 0.3, 0.0)[t]
        lean = (4.0, 10.0, 16.0, 18.0, 18.0, 16.0, 20.0, 22.0, 20.0, 14.0, 8.0, 2.0)[t]
        pose = P.Pose(lean=lean, kneel=kneel, head=12.0 if 2 <= t <= 9 else 0.0, head_yaw=25.0)
        hole = hole_body
        if t <= 4:
            sap = K.pts(3.0, 7.0, 0.0) if t < 3 else hole + (-1.0, -1.0, 2.5 - 0.6 * t)
        else:
            sap = hole + (0.0, 0.0, -1.2)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', sap + (0, 1.2, 4.5 if t >= 3 else 6.0)),
                           arm_l=K.reach(w.look, pose, 'l', sap + (0, -1.2, 4.5 if t >= 3 else 6.0)))
        if 6 <= t <= 8:      # pressing the soil around the stem
            press = (2.4, 1.0, 2.4)[t - 6]
            pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', hole + (-1.5, 2.5, press)),
                               arm_l=K.reach(w.look, pose, 'l', hole + (-1.5, -2.5, press)))
        sapling = people.sapling().without('pot') if t >= 4 else people.sapling()
        items.extend(sapling.scale(0.8).translate(*sap))
        lean_spade = K.orient(spade, (0.0, 0.0, 1.5), K.pts(-2.0, 6.0, 0.0), K.pts(-0.1, 0.25, 1.0), K.pts(1, 0, 0),
                              0.8)
        items.extend(lean_spade)
        heap = max(0.3, 1.0 - 0.2 * max(0, t - 5)) if t < 10 else 0.3
    _hole(scene, heap)
    m = K.placed(K.worker(w, pose, items), GARDEN_YAW, GARDEN_AT)
    m.extend(scene)
    return m


# Farmer: sowing 132-139, harvesting 140-147 --------------------------------------------------------------------------

def _seed_bag():
    m = M.Model()
    m.add(M.sphere(1.0, 10).scale(2.2, 1.6, 2.4), 'straw', 'bag')
    m.add(M.tube((0, 0, 2.0), (0, 0, 2.8), 1.0, 8, r1=0.6), 'straw', 'bag_neck')
    return m


def sower(k):
    w = K.walker(J.FARMER)
    ph = k / 8.0
    swing = math.sin(2 * math.pi * ph)
    out = 25.0 + 30.0 * swing
    p = 55.0 + 25.0 * math.cos(2 * math.pi * ph)
    pose = P.Pose(lean=3.0, head_yaw=30.0, tilt=-3.0 * swing, arm_r=arm(p, out), arm_l=arm(40.0, -20.0))
    items = M.Model()
    bag_at = K.hand(w.look, pose, 'l') + (1.2, 0.8, -1.0)
    items.extend(_seed_bag().translate(*bag_at))
    hr = K.hand(w.look, pose, 'r')
    rng = np.random.default_rng(132 + k)
    if swing > -0.2:
        f = (swing + 0.2) / 1.2
        seeds = [hr + (1.5 + (2.0 + 1.2 * f) * j, (j - 1.5) * (1.0 + 1.5 * f) + rng.uniform(-0.4, 0.4),
                       -0.6 * j - 0.25 * j * j * (1.0 - f)) for j in range(4)]
        items.extend(K.bits([s for s in seeds if s[2] > 0.4], 0.45, K.SEED, 'seed'))
    return K.placed(K.worker(w, pose, items), 20.0)


#: harvest: the scythe sweeps low from the right to the left; (yaw of the swing plane, arm pitch); 143 the cut
REAP = ((60.0, 40.0), (75.0, 45.0), (50.0, 38.0), (5.0, 32.0), (-40.0, 30.0), (-55.0, 34.0), (-20.0, 40.0),
        (25.0, 42.0))


def reaper(k):
    w = K.walker(J.FARMER)
    yaw, p = REAP[k]
    pose = P.Pose(lean=6.0, head_yaw=25.0, tilt=-yaw * 0.08, arm_r=arm(p, 15), arm_l=arm(p + 10, -10))
    hr = K.hand(w.look, pose, 'r')
    # the snath points down and forward, its blade lies flat near the ground
    z = K.swing_dir(-25.0, yaw)
    side = np.cross(z, [0.0, 0.0, 1.0])
    item = K.orient(W.scythe(), (0.5, 0.0, 4.6), hr, -z, side, 1.0)
    pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr - z * 5.0))
    items = M.Model().extend(item)
    if k in (3, 4):
        rng = np.random.default_rng(140 + k)
        items.extend(K.bits([(6.0 + rng.uniform(0, 4), rng.uniform(-6, 6), 1.0 + rng.uniform(0, 3))
                             for _ in range(4)], 0.5, 'straw', 'straw'))
    return K.placed(K.worker(w, pose, items), 20.0)


# Angler: casting 108-131 / 1566-1589, waiting 1590-1637, catch 1638-1685 ----------------------------------------------

ROD_LEN = 17.0
LINE = mat.get('black').variant('fishing_line', lo=0.3, hi=0.6)
FLOAT_DIST = 24.0


def _rod(length=ROD_LEN):
    m = M.Model()
    m.add(M.tube((0, 0, -1.0), (0, 0, length), 0.5, 8, r1=0.22), mat.get('straw').variant('bamboo', lo=0.35), 'rod',
          thin=True)
    m.add(M.tube((0, 0, -1.2), (0, 0, 2.0), 0.8, 8), 'nut', 'grip')
    m.add(M.cylinder(1.2, 0.8, 10).rotate('x', 90).translate(0.0, 1.2, 2.6), 'red', 'reel')
    return m


def _float(at):
    m = M.Model()
    m.add(M.sphere(1.0, 8).scale(1.0, 1.0, 0.75).translate(at[0], at[1], at[2]), 'red', 'float', thin=True)
    m.add(M.sphere(0.9, 8).scale(1.0, 1.0, 0.7).translate(at[0], at[1], at[2] + 0.9), 'cream', 'float_top', thin=True)
    return m


def _line(a, b, sag=0.0, n=4):
    m = M.Model()
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    prev = a
    for j in range(1, n + 1):
        t = j / n
        p = a + (b - a) * t - np.array([0, 0, sag * 4 * t * (1 - t)])
        m.add(M.tube(tuple(prev), tuple(p), 0.13, 4), LINE, 'line', thin=True, edge=False, shadow=False)
        prev = p
    return m


def _fish(at, swing):
    return W.fish().scale(0.55).rotate('y', 90).rotate('x', swing).translate(at[0], at[1], at[2] - 3.0)


def angler(phase, k):
    """Body space model of the angler (facing +x): phase 'cast' (k 0..7: rod back, throw, float flies out),
    'wait' (float bobbing), 'catch' (rod up, the fish comes out of the water to the angler)."""
    w = K.walker(J.FISHER)
    water = K.pts(FLOAT_DIST, 0.0, 0.0)
    if phase == 'cast':
        ang = (150.0, 120.0, 75.0, 40.0, 30.0, 24.0, 20.0, 18.0)[k]
        p = (160.0, 140.0, 100.0, 75.0, 68.0, 64.0, 62.0, 60.0)[k]
        lean = (-4.0, -2.0, 6.0, 8.0, 6.0, 4.0, 3.0, 3.0)[k]
    elif phase == 'wait':
        ang, p, lean = 18.0 + (1.0 if k % 4 < 2 else 0.0), 60.0, 3.0
    else:
        ang = (30.0, 50.0, 70.0, 85.0, 95.0, 100.0, 95.0, 80.0)[k]
        p = (70.0, 90.0, 110.0, 125.0, 135.0, 140.0, 135.0, 120.0)[k]
        lean = (2.0, 0.0, -3.0, -5.0, -6.0, -6.0, -4.0, -2.0)[k]
    pose = P.Pose(lean=lean, head_yaw=30.0, arm_r=arm(p, -6), arm_l=arm(p - 15, 8))
    hr = K.hand(w.look, pose, 'r')
    z = K.swing_dir(ang)
    items = M.Model().extend(K.orient(_rod(), (0.0, 0.0, 0.0), hr, z, K.pts(0, 0, 1), 1.0))
    pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr + z * 2.4))
    tip = hr + z * ROD_LEN
    if phase == 'cast':
        if k < 3:
            fl = tip + (0, 0, -3.0)
        else:
            t = (k - 3) / 4.0
            fl = tip + (water - tip) * t + np.array([0, 0, 8.0 * t * (1 - t)])
        items.extend(_line(tip, fl, 0.0 if k < 3 else 1.0)).extend(_float(fl))
    elif phase == 'wait':
        bob = (0.0, 0.3, 0.0, -0.4, -0.6, -0.2, 0.2, 0.0)[k]
        fl = water + (0.0, 0.0, bob)
        items.extend(_line(tip, fl, 2.0)).extend(_float(fl))
    else:
        t = k / 7.0
        fish = water + (K.pts(9.0, 2.5, 9.0) - water) * min(1.0, t * 1.2) + np.array([0, 0, 10.0 * t * (1 - t)])
        if k == 0:
            fish = water + (0, 0, 2.0)
        items.extend(_line(tip, fish + (0, 0, 1.0), 0.2)).extend(_fish(fish, 25.0 * math.sin(k)))
        if k == 0:
            items.extend(K.bits([water + (dx, dy, 0.5) for dx, dy in ((-1.5, 1), (1.5, -1), (0.5, 2))], 0.5,
                                mat.get('glass').variant('splash', lo=0.5, hi=1.0), 'splash'))
    return K.worker(w, pose, items)


def angler_sprite(phase, k, d):
    """Sprite of the angler fishing towards ImgDir d (W, SW, NW mirrored)."""
    src = iso.MIRROR.get(d, d)
    sp = K.sprite(angler(phase, k).turn(iso.DIR_YAW[src]))
    return sp.mirrored() if d != src else sp


# Hunter: shooting 219-231 (east, 13 frames), 1686-1725 (other directions, 8 frames), eviscerating 232-252 -------------

def _bow(draw):
    """Bow in body space at the left hand (the origin), limbs up and down, bellied forward (+x); draw = how far the
    string is pulled back (world units). Returns (model, nock point)."""
    m = M.Model()
    pts_ = []
    for j in range(9):
        a = math.radians(-60 + 15 * j)
        pts_.append((1.0 + 7.5 * (math.cos(a) - 1.0) * 0.55 - 0.8 * draw * 0.08 * abs(math.sin(a)), 0.0,
                     7.5 * math.sin(a)))
    for a, b in zip(pts_, pts_[1:]):
        m.add(M.tube(a, b, 0.55, 6), 'red', 'bow', thin=True)
    m.add(M.tube((0.6, 0, -1.0), (0.6, 0, 1.0), 0.8, 6), 'yellow', 'bow_grip')
    top, bot = np.array(pts_[-1]), np.array(pts_[0])
    nock = np.array([min(top[0], bot[0]) - draw, 0.0, 0.0])
    for a, b in ((top, nock), (nock, bot)):
        m.add(M.tube(tuple(a), tuple(b), 0.13, 4), 'cream', 'string', thin=True, edge=False)
    return m, nock


def _arrow(tail, head):
    m = M.Model()
    tail = np.asarray(tail, dtype=float)
    head = np.asarray(head, dtype=float)
    d = (head - tail) / np.linalg.norm(head - tail)
    m.add(M.tube(tuple(tail), tuple(head), 0.25, 5), W.HANDLE, 'arrow', thin=True)
    m.add(M.tube(tuple(head), tuple(head + d * 1.6), 0.6, 5, r1=0.05), W.STEEL, 'arrow_tip', thin=True)
    m.add(M.tube(tuple(tail), tuple(tail + d * 1.8), 0.55, 4, r1=0.3), 'red', 'fletch', thin=True)
    return m


def shooter(k, n):
    """Body space model of the hunter shooting, frame k of n (13 for east, 8 otherwise); the last frame lets go."""
    w = K.walker(J.HUNTER)
    t = k / (n - 1.0)
    # phases: take an arrow (0..0.2), nock (..0.35), draw (..0.75), aim, release (last frame)
    draw = 0.0 if t < 0.35 else min(1.0, (t - 0.35) / 0.4) * 6.0
    release = k == n - 1
    if release:
        draw = 0.0
    pose = P.Pose(lean=-2.0 if draw > 3 else 0.0, head_yaw=10.0)
    bow_hand = K.pts(7.0, -0.8, 9.0) if t >= 0.2 else K.pts(4.0, -2.5, 6.5)
    pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', bow_hand))
    hl = K.hand(w.look, pose, 'l')
    bow, nock = _bow(draw)
    items = M.Model().extend(bow.translate(*hl))
    nock_w = hl + nock
    if t < 0.2:
        right = K.pts(-1.5, 2.5, 14.0)                      # reaching for an arrow behind the shoulder
        arrow_tail = right + (0.5, 0, -1.0)
        arrow_head = right + (-2.0, 0.5, 8.0)
    elif release:
        right = nock_w + (-5.0, 1.5, 1.5)                    # hand flies back open
        arrow_tail = hl + (14.0, 0.0, 0.5)
        arrow_head = arrow_tail + (10.0, 0, 0.2)
    else:
        right = nock_w + (0.0, 0.6, 0.0)
        arrow_tail = nock_w
        arrow_head = hl + (3.5, 0.0, 0.0)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', right))
    items.extend(_arrow(arrow_tail, arrow_head))
    # quiver on the back
    items.add(M.tube((-3.2, -1.0, 4.0), (-4.6, -0.6, 11.0), 1.2, 8), mat.get('nut').variant(lo=0.2), 'quiver')
    return K.worker(w, pose, items)


def hunter_sprite(k, n, d):
    src = iso.MIRROR.get(d, d)
    sp = K.sprite(shooter(k, n).turn(iso.DIR_YAW[src]))
    return sp.mirrored() if d != src else sp


GUT_AT = (-9.0, 3.0)


def gutting(k):
    """232-235 kneeling down at the animal, 236-243 cutting, 244-252 standing up and putting the meat on the head
    (the hunter carries it home on the head, JOBS bob id 89)."""
    w = K.walker(J.HUNTER)
    items = M.Model()
    knife = W.cleaver()
    meat = walk.carried(W.MEAT)
    if k < 4:
        pose = P.Pose(kneel=0.175 * (k + 1), lean=4.0 * (k + 1), head=4.0 * k)
        pose = K.with_arms(pose, arm_r=arm(40.0 + 10 * k, 5), arm_l=arm(30.0 + 8 * k, 10))
        hr = K.hand(w.look, pose, 'r')
        items.extend(K.orient(knife, (0, 0, 1.0), hr, K.swing_dir(20.0), K.pts(0, 0, -1), 0.5))
    elif k < 12:
        c = k - 4
        lift = (3.0, 1.0, -0.5, 0.5, 3.0, 1.0, -0.5, 0.5)[c]
        pose = P.Pose(kneel=0.7, lean=16.0, head=14.0, head_yaw=10.0)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', K.pts(7.0, 1.5, 2.5 + lift)),
                           arm_l=K.reach(w.look, pose, 'l', K.pts(7.5, -2.0, 1.8)))
        hr = K.hand(w.look, pose, 'r')
        items.extend(K.orient(knife, (0, 0, 1.0), hr, K.swing_dir(-50.0 + 10 * lift), K.pts(0, 0, -1), 0.5))
    else:
        c = k - 12
        kneel = max(0.0, 0.7 - 0.25 * c)
        lean = max(0.0, 16.0 - 6.0 * c)
        pose = P.Pose(kneel=kneel, lean=lean)
        lk = K.body_look(w.look, pose)
        top = P.head_top(lk)
        if c < 4:
            at = K.pts(5.5, 0.0, 3.0 + 2.0 * c)
        else:
            f = (c - 4) / 4.0
            at = K.pts(5.5 - 5.0 * f, 0.0, 9.0 + (top + 1.0 - 9.0) * f)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', at + (0, 1.8, 0.5)),
                           arm_l=K.reach(w.look, pose, 'l', at + (0, -1.8, 0.5)))
        items.extend(meat.translate(*(at - (0, 0, 0.6))))
    return K.placed(K.worker(w, pose, items), 0.0, GUT_AT)


# Leveller: 253-278 ----------------------------------------------------------------------------------------------------

#: 253-266 shovel cycle (258: the shovel bites), 267-272 the shovel turned flat, 273-278 patting the ground flat
#: (276 is held, the trample sound plays at 273 and 276)
LEVEL = {0: (60.0, 95.0, 2.0, 0.0), 3: (55.0, 105.0, 6.0, 0.0), 5: (45.0, 110.0, 9.0, 2.0),
         7: (40.0, 80.0, 2.0, 1.0), 9: (65.0, 50.0, -2.0, -1.0), 11: (95.0, 25.0, 0.0, -2.0), 12: (100.0, 20.0, 2.0, -2.0),
         13: (60.0, 95.0, 2.0, 0.0)}
PAT = ((60.0, 95.0, 2.0), (70.0, 60.0, 0.0), (90.0, 40.0, -2.0), (110.0, 20.0, -4.0), (115.0, 15.0, -5.0),
       (80.0, 5.0, 4.0), (85.0, 45.0, 2.0), (100.0, 70.0, -3.0), (130.0, 100.0, -6.0), (75.0, -5.0, 8.0),
       (90.0, 40.0, 3.0), (70.0, 80.0, 1.0))


def leveller(k):
    w = K.walker(J.PLANER)
    spade = W.shovel()
    items = M.Model()
    if k < 14:
        p, ang, lean, depth = keyed(LEVEL, k)
        pose = P.Pose(lean=lean, head_yaw=30.0, arm_r=arm(p, -12), arm_l=arm(p + 20, 8))
        hr = K.hand(w.look, pose, 'r')
        z = K.swing_dir(-ang)
        items.extend(K.orient(spade, (0.0, 0.0, 8.0), hr, -z, K.pts(0, 1, 0), 0.85).translate(0, 0, -0.3 * depth))
        pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr - z * 5.0))
        if 9 <= k <= 12:
            blade = hr - z * 11.0
            items.extend(K.bits([blade + (0.5 * j, -0.6 * j, 0.6 + 0.5 * j) for j in range(3)], 0.85, K.SOIL, 'soil'))
        if k in (11, 12):
            t = k - 10
            items.extend(K.bits([blade + (2.0 * t, -3.0 * t, 2.0 - 0.8 * t * t + 1.0 * j) for j in range(2)], 0.75,
                                K.SOIL, 'soil'))
    else:
        p, ang, lean = PAT[k - 14]
        pose = P.Pose(lean=lean, head_yaw=30.0, arm_r=arm(p, -12), arm_l=arm(p + 15, 8))
        hr = K.hand(w.look, pose, 'r')
        z = K.swing_dir(-ang)
        # the blade turned flat (its face down) to beat the ground
        items.extend(K.orient(spade, (0.0, 0.0, 8.0), hr, -z, K.pts(0, 0, 1) if k >= 19 else K.pts(0, 1, 0), 0.85))
        pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr - z * 5.0))
        if k == 23:
            items.extend(K.bits([hr - z * 12.0 + (1.5 * math.cos(a), 1.5 * math.sin(a), 0.4) for a in (0.5, 2.2, 4.0)],
                                0.6, K.DUST, 'dust'))
    return K.placed(K.worker(w, pose, items), 15.0)


# Builder: 279-290, 353-356 ------------------------------------------------------------------------------------------

#: hammer blow: (arm pitch, hammer angle, lean); frame 2 is the blow (sound at index % 4 == 2)
KNOCK = ((150.0, 130.0, -3.0), (175.0, 175.0, -5.0), (95.0, 10.0, 6.0), (115.0, 70.0, 2.0))


def builder(kind, k):
    """kind: 'right' (stands right of the site door, faces west), 'left' (faces east), 'kneel', 'hands'."""
    w = K.walker(J.BUILDER)
    items = M.Model()
    if kind in ('left', 'right', 'kneel'):
        p, ang, lean = KNOCK[k]
        kneel = 0.65 if kind == 'kneel' else 0.0
        if kind == 'kneel':
            p, ang = p - 30.0, ang - 30.0
        pose = P.Pose(lean=lean, kneel=kneel, head_yaw=25.0 if kind != 'kneel' else 0.0,
                      arm_r=arm(p, -6), arm_l=arm(60.0, 15))
        pose, it = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), ang, 0.85, two=False)
        items.extend(it)
        yaw = {'right': 200.0, 'left': 340.0, 'kneel': 290.0}[kind]
    else:
        lift = (0.0, 1.5, 3.0, 1.5)[k]
        pose = P.Pose(lean=-3.0 + lift * 0.5, head=-8.0)
        a = K.pts(5.0, 3.5, 13.0 + lift)
        b = K.pts(5.0, -3.5, 13.0 + lift)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', a), arm_l=K.reach(w.look, pose, 'l', b))
        board = M.Model().add(M.box(2.2, 16.0, 1.2, bevel=0.2), W.PLANK, 'plank')
        items.extend(board.translate(5.5, 0.0, 13.6 + lift))
        yaw = 285.0
    return K.placed(K.worker(w, pose, items), yaw)


# Boatwright: 299-313 (at the ship site: 299-302 standing hammer, 303-307 kneeling hammer, 308-313 sawing) --------------

WRIGHT_AT = (-4.0, 15.0)        # in front of the hull of the ship site (the hull is 21 units wide, centred)
WRIGHT_YAW = 295.0


def _sawhorse():
    m = M.Model()
    for s in (-1.0, 1.0):
        for t in (-1.0, 1.0):
            m.add(M.tube((s * 3.0, t * 1.8, 0.0), (s * 3.0, 0.0, 5.5), 0.45, 5), 'oak', 'horse_leg', thin=True)
    m.add(M.box(7.6, 1.2, 1.0, bevel=0.2).translate(0, 0, 5.2), 'oak', 'horse')
    return m


def wright(k):
    w = K.walker(J.SHIPWRIGHT)
    items = M.Model()
    if k < 4:                       # 299-302 (300 is the blow)
        p, ang, lean = ((150.0, 130.0, -3.0), (95.0, 10.0, 7.0), (120.0, 80.0, 2.0), (165.0, 160.0, -5.0))[k]
        pose = P.Pose(lean=lean, arm_r=arm(p, -6), arm_l=arm(70.0, 12))
        pose, it = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), ang, 0.85, two=False)
        items.extend(it)
        yaw = WRIGHT_YAW
    elif k < 9:                     # 303-307 (303 and 307 are blows)
        c = k - 4
        p, ang = ((70.0, -20.0), (110.0, 60.0), (135.0, 110.0), (110.0, 60.0), (70.0, -20.0))[c]
        pose = P.Pose(lean=10.0, kneel=0.65, arm_r=arm(p, -6), arm_l=arm(55.0, 12))
        pose, it = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), ang, 0.85, two=False)
        items.extend(it)
        yaw = WRIGHT_YAW
    else:                           # 308-313 sawing a plank on a trestle beside him
        c = k - 9
        stroke = (0.0, 2.0, 4.0, 2.0, 0.0, 2.0)[c]
        pose = P.Pose(lean=8.0 + stroke * 0.5, head=10.0)
        board = M.Model().add(M.box(12.0, 2.6, 0.9, bevel=0.2), W.PLANK, 'plank').translate(5.5, 0.0, 6.2)
        items.extend(_sawhorse().translate(5.5, 0.0, 0.0)).extend(board)
        grip = K.pts(5.0 - stroke, 2.6, 10.0 + stroke * 0.3)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', grip),
                           arm_l=K.reach(w.look, pose, 'l', K.pts(6.5, -2.0, 7.4)))
        hr = K.hand(w.look, pose, 'r')
        tip = K.pts(9.0 - stroke, 2.4, 5.2)
        items.extend(K.orient(W.saw(), (0.0, 0.0, 1.0), hr, tip - hr, K.pts(0, 0, -1), 0.75))
        if c in (2, 5):
            items.extend(K.bits([K.pts(8.5, 2.6 + 0.6 * j, 5.0 - 1.4 * j) for j in range(3)], 0.4, 'birch', 'dust'))
        yaw = 335.0
    return K.placed(K.worker(w, pose, items), yaw, WRIGHT_AT)


# Prospector: digging 324-329, digging with a jump 314-323, cheering 357-363 --------------------------------------------

def prospector(kind, k):
    w = K.walker(J.GEOLOGIST)
    items = M.Model()
    if kind == 'knock':           # kneeling, knocking the ground with the hammer; 328 the blow
        p, ang = ((95.0, 70.0), (130.0, 120.0), (150.0, 150.0), (120.0, 90.0), (60.0, -40.0), (75.0, 10.0))[k]
        pose = P.Pose(kneel=0.65, lean=14.0, head=12.0, head_yaw=25.0, arm_r=arm(p, -6), arm_l=arm(45.0, 10))
        pose, it = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), ang, 0.75, two=False)
        items.extend(it)
        if k == 4:
            items.extend(K.bits([K.pts(8.0 + dx, dy, 0.8) for dx, dy in ((0, 1.5), (1.5, -1.0), (-1.0, -1.5))],
                                0.55, K.CHIP, 'chip'))
    elif kind == 'dig':           # jumping on the spade, levering out a lump and knocking it (322: the knock)
        hop, p, ang, lean, depth = (
            (0.0, 40.0, 95.0, 0.0, 0.0), (0.0, 55.0, 98.0, 2.0, 0.0), (3.0, 60.0, 98.0, 2.0, 0.0),
            (0.0, 50.0, 100.0, 6.0, 2.5), (0.0, 35.0, 70.0, -3.0, 1.5), (0.0, 60.0, 40.0, 0.0, -1.0),
            (0.0, 85.0, 20.0, 4.0, -2.0), (0.0, 80.0, 30.0, 8.0, -2.0), (0.0, 80.0, 30.0, 8.0, -2.0),
            (0.0, 50.0, 90.0, 2.0, 0.0))[k]
        pose = P.Pose(bob=P.px_to_units(hop), lean=lean, head_yaw=25.0, head=10.0 if k >= 6 else 0.0,
                      arm_r=arm(p, -12), arm_l=arm(p + 20, 8))
        hr = K.hand(w.look, pose, 'r')
        z = K.swing_dir(-ang)
        if k < 6 or k == 9:
            items.extend(K.orient(W.shovel(), (0.0, 0.0, 8.0), hr, -z, K.pts(0, 1, 0), 0.8)
                         .translate(0, 0, -0.3 * depth - pose.bob))
            pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr - z * 5.0))
            if k == 5:
                items.extend(K.bits([hr - z * 10.0 + (0, 0, 1.2)], 1.3, K.CHIP, 'lump'))
        else:
            # holding the lump in the left hand, knocking it with the hammer
            lump = K.pts(7.0, -1.0, 8.0)
            pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', lump + (-1.2, 0, -0.5)))
            items.extend(K.bits([lump], 1.3, K.CHIP, 'lump'))
            hp, hang = ((150.0, 140.0), (100.0, 30.0), (120.0, 90.0))[k - 6]
            pose = K.with_arms(pose, arm_r=arm(hp, 10))
            pose, it = _swing_tool(w, pose, W.hammer(), (0.0, 0.0, 1.0), hang, 0.7, two=False)
            items.extend(it)
            items.extend(K.orient(W.shovel(), (0.0, 0.0, 0.0), K.pts(-2.0, 5.0, 0.0), K.pts(0.1, 0.15, 1.0),
                                  K.pts(1, 0, 0), 0.8))
    else:                         # cheer: 357-360 arms go up, 361-363 hopping with joy
        if k < 4:
            pose = P.Pose(head=-6.0 * k, arm_r=arm(30.0 + 40.0 * k, 15 + 8 * k), arm_l=arm(30.0 + 40.0 * k, 15 + 8 * k))
        else:
            hop = (0, 3, 1)[k - 4]
            pose = P.Pose(bob=P.px_to_units(hop), squash=1.0 if hop else 0.94, head=-12.0,
                          arm_r=arm(165.0 - 10 * (hop == 1), 35), arm_l=arm(165.0 - 10 * (hop == 1), 35))
        hl = K.hand(w.look, pose, 'l')
        items.extend(K.orient(W.hammer(), (0.0, 0.0, 1.0), hl, K.pts(0.2, 0, 1), K.pts(1, 0, 0), 0.7))
    yaw = 300.0 if kind != 'cheer' else 80.0
    return K.placed(K.worker(w, pose, items), yaw)


# Registry -------------------------------------------------------------------------------------------------------------

def frames():
    """{index: (function, args)}: world models of single images (field workers that are not mirrored)."""
    out = {}
    for k in range(8):
        out[24 + k] = (feller, (k,))
        out[40 + k] = (mason, (k,))
        out[132 + k] = (sower, (k,))
        out[140 + k] = (reaper, (k,))
    for k in range(36):
        out[48 + k] = (gardener, (k,))
    for k in range(21):
        out[232 + k] = (gutting, (k,))
    for k in range(26):
        out[253 + k] = (leveller, (k,))
    for k in range(4):
        out[279 + k] = (builder, ('right', k))
        out[283 + k] = (builder, ('kneel', k))
        out[287 + k] = (builder, ('hands', k))
        out[353 + k] = (builder, ('left', k))
    for k in range(15):
        out[299 + k] = (wright, (k,))
    for k in range(6):
        out[324 + k] = (prospector, ('knock', k))
    for k in range(10):
        out[314 + k] = (prospector, ('dig', k))
    for k in range(7):
        out[357 + k] = (prospector, ('cheer', k))
    return {i: v for i, v in out.items() if v is not None}


def sprite(index):
    """Sprite of a ROM_BOBS index of this file (also the mirrored angler and hunter frames)."""
    if 108 <= index <= 131 or 1566 <= index <= 1685:
        if index < 132:
            d, k, phase = (iso.E, iso.SE, iso.SW)[(index - 108) // 8], (index - 108) % 8, 'cast'
        elif index < 1590:
            d, k, phase = (iso.W, iso.NW, iso.NE)[(index - 1566) // 8], (index - 1566) % 8, 'cast'
        elif index < 1638:
            d, k, phase = (index - 1590) // 8, (index - 1590) % 8, 'wait'
        else:
            d, k, phase = (index - 1638) // 8, (index - 1638) % 8, 'catch'
        return angler_sprite(phase, k, d)
    if 219 <= index <= 231:
        return hunter_sprite(index - 219, 13, iso.E)
    if 1686 <= index <= 1725:
        d = (iso.SE, iso.SW, iso.W, iso.NW, iso.NE)[(index - 1686) // 8]
        return hunter_sprite((index - 1686) % 8, 8, d)
    fn, args = frames()[index]
    return K.sprite(fn(*args))


#: Indices of this file
INDICES = sorted(set(frames()) | set(range(108, 132)) | set(range(1566, 1686)) | set(range(219, 232))
                 | set(range(1686, 1726)))
