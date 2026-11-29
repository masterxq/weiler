# SPDX-License-Identifier: GPL-2.0-or-later
"""Work at the buildings (ROM_BOBS): the game draws these images at the building node + offsets[Romans] of the
figures/nof*.cpp (modules/buildings/consts.WORK); the props that the buildings leave out (anvil, press, sawhorse, tub,
trough, the crank handle of the well) belong to the animation (PROGRESS AP10).

Every scene is built in the *house space* of modules/buildings/kit (x along the front, y towards the flag) with the
work point of the game as the origin, and turned into the world like the buildings (kit.TURN), so the figure meets
the features of its building (the counter of the butchery, the bench of the toolshop, the crank of the well, the
mouth of the shaft).
"""

import math

import numpy as np

from freedata import material as mat, mesh as M, puppet as P

from ..buildings import consts as C, kit as B, props
from ..icons import people, wares as W
from . import kit as K
from .kit import arm, pts

J = people
TURN = B.TURN


class Spot:
    """A worker standing at the house space point `at` (relative to the work point), heading `yaw` (house space
    degrees: 0 = +x along the front, 90 = towards the flag)."""

    def __init__(self, at, yaw):
        self.at = np.array([at[0], at[1], 0.0])
        self.yaw = yaw

    def body(self, p):
        """Body space point of a house space point."""
        d = np.asarray(p, dtype=np.float64) - self.at
        a = math.radians(-self.yaw)
        return np.array([d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a), d[2]])

    def house(self, p):
        """House space point of a body space point."""
        a = math.radians(self.yaw)
        return np.array([p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a),
                         p[2]]) + self.at

    def place(self, model):
        return model.turn(self.yaw).translate(*self.at)


def world(scene):
    """House space scene -> world (anchor = work point)."""
    return scene.rotate('z', TURN)


def _tub(foam=True):
    m = M.Model()
    m.add(M.lathe([(3.6, 0.0), (4.0, 4.6), (4.2, 5.0), (3.7, 5.0), (3.4, 0.6)], 14), 'oak', 'tub')
    for z in (1.0, 3.6):
        m.add(M.lathe([(3.75 + 0.07 * z, z), (3.8 + 0.07 * z, z + 0.7)], 14), 'iron', 'hoop', edge=False)
    if foam:
        m.add(M.disc(3.7, 14).translate(0, 0, 4.4), mat.get('cream').variant('foam', lo=0.5, hi=1.0), 'foam',
              edge=False)
    return m


# Fizzmaker: 0-15 (stirring the fizz in a tub in front of the house) ---------------------------------------------------

BREW_SPOT = Spot((-2.0, 4.0), 0.0)
BREW_TUB = pts(5.0, 8.5, 0.0)


def brewer(k):
    w = K.walker(J.BREWER)
    s = BREW_SPOT
    scene = M.Model().extend(_tub().translate(*BREW_TUB))
    a = 2 * math.pi * k / 8.0
    blade = BREW_TUB + (1.6 * math.cos(a), 1.6 * math.sin(a), 2.0)
    top = blade + (-3.0 - 0.5 * math.cos(a), -1.5, 8.5)
    paddle = M.Model()
    paddle.add(M.tube(tuple(blade), tuple(top), 0.5, 6), 'nut', 'paddle', thin=True)
    paddle.add(M.box(0.6, 2.2, 3.0, bevel=0.2).translate(0, 0, -1.6).transform(np.eye(3), tuple(blade)), 'nut',
               'paddle_blade')
    scene.extend(paddle)
    # bubbles rising from the foam
    rng = np.random.default_rng(k)
    scene.extend(K.bits([BREW_TUB + (rng.uniform(-2, 2), rng.uniform(-2, 2), 5.5 + (k % 4) * 0.8 + j)
                         for j in range(2)], 0.45, mat.get('cream').variant('bubble', lo=0.7), 'bubble'))
    pose = P.Pose(lean=6.0, head=8.0, head_yaw=40.0)
    tb = s.body(top)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', tb - (0, 0, 1.0)),
                       arm_l=K.reach(w.look, pose, 'l', tb - (0, 0, 3.0) + (0.5, -0.5, 0)))
    scene.extend(s.place(K.worker(w, pose)))
    return world(scene)


# Weaponsmith: 16-23 (hammering a sabre on the anvil; 21 is the blow) -------------------------------------------------

SMITH_SPOT = Spot((0.0, 5.0), 0.0)
ANVIL = pts(6.5, 5.5, 0.0)
SMITH = ((90.0, 60.0, 0.0), (125.0, 110.0, -2.0), (150.0, 150.0, -4.0), (165.0, 175.0, -6.0),
         (130.0, 80.0, 0.0), (85.0, -15.0, 8.0), (95.0, 15.0, 5.0), (95.0, 45.0, 2.0))


def _hot_blade():
    m = M.Model()
    m.add(M.box(7.5, 1.4, 0.5, bevel=0.15).translate(3.75, 0, 0), W.STEEL, 'blade')
    m.add(M.box(3.0, 1.45, 0.55, bevel=0.15).translate(6.5, 0, 0), K.GLOW, 'glow', edge=False)
    return m


def smith(k):
    w = K.walker(J.ARMORER)
    s = SMITH_SPOT
    scene = M.Model()
    props.anvil(scene, ANVIL[0], ANVIL[1])
    p, ang, lean = SMITH[k]
    pose = P.Pose(lean=lean, head=10.0, head_yaw=35.0, arm_r=arm(p, -4))
    hr = K.hand(w.look, pose, 'r')
    z = K.swing_dir(ang)
    items = K.orient(W.hammer(), (0.0, 0.0, 1.0), hr, z, -K.normal_dir(ang), 0.8)
    # the left hand holds the sabre on the anvil with the tongs
    blade_at = ANVIL + (-4.5, 0.6, 5.1)
    scene.extend(_hot_blade().rotate('z', 10.0).translate(*blade_at))
    bt = s.body(blade_at)
    pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', bt + (-1.5, 0.0, 1.5)))
    hl = K.hand(w.look, pose, 'l')
    items.extend(K.orient(W.tongs(), (0.0, 0.0, 1.0), hl, bt - hl + (1.0, 0, 0), K.pts(0, 0, 1), 0.45))
    if k in (5, 6):
        hit = s.body(ANVIL + (0.5, 0.6, 5.6))
        t = k - 5
        items.extend(K.bits([hit + (math.cos(a) * (1.5 + 2.5 * t), math.sin(a) * (1.5 + 2.5 * t), 1.0 + 2.0 * t - t)
                             for a in (0.3, 1.6, 2.9, 4.4)], 0.45, K.SPARK, 'spark'))
    scene.extend(s.place(K.worker(w, pose, items)))
    return world(scene)


# Sawyer: 32-39 (sawing a plank on a sawhorse; 35 and 39 end the strokes) -----------------------------------------------

#: The work point lies 2 px left of the flag pole; the sawyer stands 9 px further left so that the pole does not hide
#: him
SAW_SPOT = Spot(B.house_point(-9.0, -3.0), 20.0)


def _sawhorse(plank=True):
    m = M.Model()
    for s in (-1.0, 1.0):
        for t in (-1.0, 1.0):
            m.add(M.tube((s * 3.2, t * 2.0, 0.0), (s * 3.2, 0.0, 5.5), 0.45, 5), 'oak', 'horse_leg', thin=True)
    m.add(M.box(8.0, 1.2, 1.0, bevel=0.2).translate(0, 0, 5.2), 'oak', 'horse')
    if plank:
        m.add(M.box(2.8, 16.0, 1.0, bevel=0.2).translate(0.0, 2.0, 6.2), W.PLANK, 'plank')
    return m


def sawyer(k):
    w = K.walker(J.CARPENTER)
    s = SAW_SPOT
    # body space: the sawhorse stands across in front, the plank runs along the figure's right side
    stroke = (0.0, 1.5, 3.0, 4.0, 3.0, 1.5, 0.0, -0.5)[k]
    depth = 0.15 * k
    pose = P.Pose(lean=8.0 + stroke, head=12.0, head_yaw=30.0)
    horse = _sawhorse().rotate('z', 90.0).translate(7.5, 0.0, 0.0)
    cut = pts(7.5 - 2.0, 3.5, 6.7 - depth)
    grip = cut + (-5.0 - stroke, 0.0, 4.5)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', grip),
                       arm_l=K.reach(w.look, pose, 'l', pts(7.0, -1.5, 7.2)))
    hr = K.hand(w.look, pose, 'r')
    items = M.Model().extend(horse)
    items.extend(K.orient(W.saw(), (0.0, 0.0, 1.0), hr, cut + (2.0, 0, -1.5) - hr, K.pts(0, 0, -1), 0.8))
    if k in (3, 7):
        items.extend(K.bits([cut + (0.5 * j, 0.6, -1.0 - 1.4 * j) for j in range(3)], 0.4, 'birch', 'dust'))
    scene = s.place(K.worker(w, pose, M.Model()))
    scene.extend(s.place(items))
    return world(scene)


# Coiner: 84-91 (turning the screw press; 87 strikes the coin) ---------------------------------------------------------

#: The work point of the game lies behind the right gable, where the roof covers the figure on screen: the coiner and
#: his press stand in front of the right corner of the house instead (same anchor)
MINT_WORK = B.house_point(*C.WORK[C.MINT])
PRESS_SPOT = Spot((20.0 - MINT_WORK[0], 34.0 - MINT_WORK[1]), 0.0)
PRESS_AT = PRESS_SPOT.at + pts(6.0, 4.0, 0.0)


def _press(angle, drop):
    """Screw press: base block, two posts, a cross beam, the screw with a long bar with weights on both ends."""
    m = M.Model()
    m.add(M.box(7.0, 5.0, 2.2, bevel=0.4), 'oak', 'press_base')
    for s in (-1.0, 1.0):
        m.add(M.box(1.4, 1.4, 11.0, bevel=0.2).translate(0, s * 2.6, 2.0), 'nut', 'press_post')
    m.add(M.box(2.0, 7.0, 1.6, bevel=0.3).translate(0, 0, 12.6), 'nut', 'press_beam')
    m.add(M.tube((0, 0, 4.0 - drop), (0, 0, 15.5 - drop), 0.6, 8), 'iron', 'screw')
    m.add(M.cylinder(1.4, 1.0, 10).translate(0, 0, 3.4 - drop), 'gold_metal', 'die')
    a = math.radians(angle)
    d = np.array([math.cos(a), math.sin(a), 0.0]) * 7.0
    c = np.array([0.0, 0.0, 15.0 - drop])
    m.add(M.tube(tuple(c - d), tuple(c + d), 0.45, 6), 'iron', 'press_bar', thin=True)
    for e in (c - d, c + d):
        m.add(P.ball(1.3, 10).translate(*e), 'red', 'press_ball')
    m.add(M.cylinder(1.1, 0.5, 12).translate(0, 0, 2.2), 'gold_metal', 'coin')
    return m


def coiner(k):
    w = K.walker(J.MINTER)
    s = PRESS_SPOT
    angle = (-60.0, -40.0, -15.0, 5.0, 10.0, -5.0, -30.0, -55.0)[k]
    drop = (0.0, 0.3, 0.6, 1.0, 1.0, 0.6, 0.3, 0.0)[k]
    press = _press(angle + 90.0, drop)
    scene = M.Model().extend(press.translate(*PRESS_AT))
    a = math.radians(angle + 90.0)
    end = PRESS_AT + (-math.cos(a) * 7.0, -math.sin(a) * 7.0, 15.0 - drop)
    if k in (4, 5):
        scene.extend(K.bits([PRESS_AT + (2.5 + 1.0 * (k - 4), 2.5, 2.6)], 0.9, 'gold_metal', 'coin_out'))
    pose = P.Pose(lean=4.0, head_yaw=30.0)
    eb = s.body(end)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', eb + (0, 0.6, -0.8)),
                       arm_l=K.reach(w.look, pose, 'l', eb + (0, -0.6, -0.8)))
    scene.extend(s.place(K.worker(w, pose)))
    return world(scene)


# Hauer: 92-99 in the shaft mouth (Romans), 1799-1802 (other nations, smaller loop) --------------------------------------

#: The work point of the game lies 5.5 units behind the front of the portal and right of the mouth centre; the hauer
#: works inside the mouth (house x = 0 relative to the portal)
MINE_WORK = B.house_point(*C.WORK[C.COAL_MINE])
MINE_FRONT = 16.0 - MINE_WORK[1]          # portal front (fy = 16) relative to the work point
#: The hauer stands just inside the mouth (deeper inside the lintel would hide him) and is smaller than outside: the
#: mouth is 11.5 units high (houses._mine)
MINE_SPOT = Spot((-MINE_WORK[0] + 0.3, MINE_FRONT - 2.0), 270.0)
MINE_SCALE = 0.72
DIG_MINE = ((100.0, 120.0, -4.0), (140.0, 160.0, -7.0), (165.0, 185.0, -9.0), (120.0, 70.0, 2.0),
            (85.0, -5.0, 10.0), (80.0, -15.0, 12.0), (95.0, 25.0, 6.0), (100.0, 80.0, 0.0))


def _portal_mask():
    """The front of the portal around the mouth (house space, relative to the work point): hides the hauer except
    where he is seen through the mouth (rendered as an occluder only)."""
    m = M.Model()
    y = MINE_FRONT
    x0 = -MINE_WORK[0]
    for (xa, xb) in ((x0 - 12.0, x0 - 4.4), (x0 + 4.4, x0 + 12.0)):
        m.add(M.box(xb - xa, 1.2, 16.0).translate((xa + xb) / 2.0, y + 0.6, 0.0), 'nut', 'mask')
    m.add(M.box(9.0, 1.2, 5.0).translate(x0, y + 0.6, 11.2), 'nut', 'mask')
    return m


def hauer(k, nation_shift=(0.0, 0.0)):
    w = K.walker(J.MINER)
    s = MINE_SPOT
    p, ang, lean = DIG_MINE[k]
    pose = P.Pose(lean=lean, arm_r=arm(p, -10), arm_l=arm(p, 10))
    hr = K.hand(w.look, pose, 'r')
    z = K.swing_dir(ang)
    items = K.orient(W.pickaxe(), (0.0, 0.0, 1.0), hr, z, -K.normal_dir(ang), 0.8)
    pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', hr + z * 2.0))
    if k in (5, 6):
        items.extend(K.bits([pts(9.0 + 0.8 * j, (j - 1) * 1.5, 2.0 + (k - 5) * 1.5 + 0.6 * j) for j in range(3)],
                            0.6, K.CHIP, 'chip'))
    scene = s.place(K.worker(w, pose, items).scale(MINE_SCALE))
    shown = K.names(scene)
    scene.extend(_portal_mask())
    m = world(scene)
    if nation_shift != (0.0, 0.0):
        m = m.translate(*np.array(nation_shift + (0.0,)))
    return K.sprite(m, keep=shown)


# Smelter: 100-107 (pouring molten iron from the crucible into a mould) -------------------------------------------------

FOUND_SPOT = Spot((2.0, 4.0), 185.0)


def _mould(fill):
    m = M.Model()
    m.add(M.box(7.0, 4.0, 1.8, bevel=0.3), 'stone', 'mould')
    m.add(M.box(5.6, 2.6, 0.4).translate(0, 0, 1.5), 'black', 'mould_hole', edge=False)
    if fill:
        m.add(M.box(5.6 * fill, 2.6, 0.45).translate(-2.8 + 2.8 * fill, 0, 1.6), K.GLOW, 'iron_hot', edge=False)
    return m


def founder(k):
    w = K.walker(J.IRONFOUNDER)
    s = FOUND_SPOT
    tilt = (0.0, 25.0, 55.0, 80.0, 85.0, 80.0, 45.0, 10.0)[k]
    lift = (0.0, 1.5, 2.0, 2.0, 2.0, 2.0, 1.5, 0.5)[k]
    mould = pts(9.0, 0.0, 0.0)
    fill = (0.0, 0.0, 0.0, 0.3, 0.6, 0.9, 1.0, 1.0)[k]
    items = M.Model().extend(_mould(fill).translate(*mould))
    cru = W.crucible().scale(0.55)
    pivot = pts(5.5, 0.0, 6.0 + lift)
    items.extend(cru.translate(0, 0, -3.0).rotate('y', tilt).translate(*pivot))
    pose = P.Pose(lean=6.0, head=10.0, head_yaw=-10.0)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', pivot + (-2.5, 2.2, 0.5)),
                       arm_l=K.reach(w.look, pose, 'l', pivot + (-2.5, -2.2, 0.5)))
    if 3 <= k <= 5:
        a = pivot + (3.2, 0.0, 0.2)
        b = mould + (0.0, 0.0, 1.8)
        items.add(M.tube(tuple(a), tuple(b), 0.55, 6), K.GLOW, 'stream', edge=False, thin=True)
        items.extend(K.bits([b + (math.cos(t) * 2.0, math.sin(t) * 1.2, 1.5) for t in (0.4, 2.5, 4.4)], 0.4,
                            K.SPARK, 'spark'))
    return world(s.place(K.worker(w, pose, items)))


# Butcher: 160-165 (behind the counter of the butchery, chopping; 165 the blow) ----------------------------------------

BUTCHER_WORK = B.house_point(*C.WORK[C.SLAUGHTERHOUSE])
COUNTER = (pts(18.0, 24.0 - 7.0, 0.0) - pts(BUTCHER_WORK[0], BUTCHER_WORK[1], 0.0))   # counter centre (houses.py)
BUTCHER_SPOT = Spot((COUNTER[0], COUNTER[1] - 7.5), 90.0)
CHOP = ((100.0, 80.0), (135.0, 125.0), (160.0, 160.0), (120.0, 90.0), (85.0, 20.0), (70.0, -10.0))


def butcher(k):
    w = K.walker(J.BUTCHER)
    s = BUTCHER_SPOT
    p, ang = CHOP[k]
    pose = P.Pose(lean=4.0, head=8.0, arm_r=arm(p, -12), arm_l=arm(60.0, -15))
    hr = K.hand(w.look, pose, 'r')
    z = K.swing_dir(ang)
    items = K.orient(W.cleaver(), (0.0, 0.0, 1.0), hr, z, K.normal_dir(ang), 0.6)
    scene = s.place(K.worker(w, pose, items))
    top = COUNTER + (0.0, -1.0, 5.0)
    board = M.Model().add(M.box(5.0, 3.6, 0.6, bevel=0.2).translate(*(top + (0, -1.0, 0))), 'birch', 'board')
    board.add(M.sphere(1.0, 10).scale(1.8, 1.2, 0.9).translate(*(top + (0.5, -1.0, 0.8))), W.MEAT_M, 'meat')
    if k == 5:
        board.extend(K.bits([top + (dx, -1.0, 1.8) for dx in (-1.5, 2.0)], 0.4, W.MEAT_M, 'bit'))
    scene.extend(board)
    shown = K.names(scene)
    scene.add(M.box(6.4, 10.4, 5.2).translate(*COUNTER), 'birch', 'mask')
    return K.sprite(world(scene), keep=shown)


# Sleepy miller: 166-173 sitting down (at (23, 8)), 174-181 sleeping (at (20, 8)) ---------------------------------------

#: nofMiller draws the sitting images at (23, 8), the sleeping ones at (20, 8)
SLEEP_SHIFT = 3.0
MILLER_SPOT = Spot((0.0, 1.0), 90.0)


def _z_letter(size):
    poly = [(-1.0, 1.0), (1.0, 1.0), (1.0, 0.6), (-0.35, -0.6), (1.0, -0.6), (1.0, -1.0), (-1.0, -1.0), (-1.0, -0.6),
            (0.35, 0.6), (-1.0, 0.6)]
    m = M.Model().add(M.extrude([(x * size, y * size) for x, y in poly], 0.5 * size).rotate('x', 90),
                      'blue', 'zzz', thin=True, shadow=False)
    return m


def miller(k, sleeping):
    w = K.walker(J.MILLER)
    s = MILLER_SPOT
    items = M.Model()
    scene = M.Model()
    props.sack(scene, s.at[0] - 0.5, s.at[1] - 4.5, r=2.8)
    if not sleeping:
        t = k / 7.0
        pose = P.Pose(kneel=0.75 * t, lean=-12.0 * t + 4.0 * (1 - t), head=-6.0 * t,
                      arm_r=arm(20.0 + 20.0 * t, 20.0), arm_l=arm(20.0 + 20.0 * t, 20.0))
    else:
        nod = (0.0, 4.0, 8.0, 10.0, 10.0, 6.0, 2.0, 0.0)[k]
        pose = P.Pose(kneel=0.75, lean=-12.0, head=nod + 4.0, arm_r=arm(40.0, 20.0), arm_l=arm(40.0, 20.0))
    scene.extend(s.place(K.worker(w, pose)))
    m = world(scene)
    if sleeping:
        # letters rising from the head, facing the camera (world space)
        a = math.radians(TURN)
        hx, hy = s.at[0], s.at[1]
        head = np.array([hx * math.cos(a) - hy * math.sin(a), hx * math.sin(a) + hy * math.cos(a)])
        for j in range(2):
            ph = ((k + 4 * j) % 8) / 8.0
            m.extend(_z_letter(1.4 + 0.8 * ph).translate(head[0] + 2.0 + 6.0 * ph, head[1] - 1.0,
                                                         17.0 + 13.0 * ph + 1.5 * math.sin(ph * 6.0)))
        # the game draws the sleeping images 3 px further left than the sitting ones: keep the miller in place
        m = m.translate(SLEEP_SHIFT, 0.0, 0.0)
    return m


# Baker: 182-189 (pushing the bread into the dome oven with the peel; 189 waiting) ---------------------------------------

BAKE_WORK = B.house_point(*C.WORK[C.BAKERY])
OVEN_MOUTH = pts(-17.0, 18.0 - 22.0 + 8.6, 4.5) - pts(BAKE_WORK[0], BAKE_WORK[1], 0.0)
BAKE_SPOT = Spot((0.0, 1.0), math.degrees(math.atan2(OVEN_MOUTH[1] - 1.0, OVEN_MOUTH[0])))


def _peel(bread):
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 13.0), 0.4, 6), 'birch', 'peel_handle', thin=True)
    m.add(M.box(3.6, 0.5, 4.0, bevel=0.2).translate(0, 0, 12.8), 'birch', 'peel')
    if bread:
        m.add(M.sphere(1.0, 10).scale(1.6, 1.0, 1.3).translate(0.0, 1.1, 14.6), W.CRUST, 'bread')
    return m


def baker(k):
    w = K.walker(J.BAKER)
    s = BAKE_SPOT
    mouth = s.body(OVEN_MOUTH)
    if k == 7:          # 189: waiting with the peel upright
        pose = P.Pose(head_yaw=40.0)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', pts(3.0, 2.5, 8.0)), arm_l=arm(15.0, 10.0))
        hr = K.hand(w.look, pose, 'r')
        items = K.orient(_peel(False), (0, 0, 6.0), hr, pts(0.1, 0, 1), pts(1, 0, 0))
    else:
        push = (0.0, 0.2, 0.45, 0.7, 0.9, 1.0, 0.7, 0.3)[k]
        bread = k <= 5
        reach_x = 3.0 + 3.0 * push
        pose = P.Pose(lean=4.0 + 8.0 * push, head=6.0, head_yaw=20.0)
        target = pts(reach_x, 1.0, 7.0)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', target),
                           arm_l=K.reach(w.look, pose, 'l', target + (2.5, -1.8, 0.0)))
        hr = K.hand(w.look, pose, 'r')
        tip = pts(mouth[0] * (0.45 + 0.55 * push), mouth[1] * (0.45 + 0.55 * push), mouth[2] + 0.5)
        items = K.orient(_peel(bread), (0, 0, 0.0), hr - (1.0, 0, 0), tip - hr, pts(0, 0, 1))
    return world(s.place(K.worker(w, pose, items)))


# Toolmaker: 190-212 (at the bench of the toolshop: hammering, sawing, looking at the new tool) --------------------------

BENCH_WORK = B.house_point(*C.WORK[C.METALWORKS])
BENCH_TOP = pts(17.0, 28.0 - 4.0, 5.0) - pts(BENCH_WORK[0], BENCH_WORK[1], 0.0)   # bench centre top (houses.py)
#: at the left end of the bench (at its right end the flag pole of the building would hide him)
TOOL_SPOT = Spot((BENCH_TOP[0] - 7.0, BENCH_TOP[1] + 0.5), 0.0)


def toolmaker(k):
    w = K.walker(J.METALWORKER)
    s = TOOL_SPOT
    work = BENCH_TOP + (-2.0, 0.0, 0.0)
    scene = M.Model()
    vice = M.Model().add(M.box(2.0, 1.6, 2.0, bevel=0.3), 'iron', 'vice').translate(*(work + (-1.0, 0.4, 0.0)))
    scene.extend(vice)
    wb = s.body(work)
    items = M.Model()
    if k < 9:           # hammering: 193 and 197 are blows
        c = k % 4
        p, ang = ((150.0, 140.0), (120.0, 90.0), (95.0, 20.0), (90.0, 0.0))[(k + 1) % 4 if k < 8 else 0]
        pose = P.Pose(lean=6.0, head=10.0, head_yaw=30.0, arm_r=arm(p, -8))
        hr = K.hand(w.look, pose, 'r')
        z = K.swing_dir(ang)
        items.extend(K.orient(W.hammer(), (0.0, 0.0, 1.0), hr, z, -K.normal_dir(ang), 0.7))
        pose = K.with_arms(pose, arm_l=K.reach(w.look, pose, 'l', wb + (-1.0, -2.0, 1.5)))
        scene.extend(M.Model().add(M.box(3.0, 1.2, 0.6), K.GLOW if c == 2 else W.STEEL, 'piece')
                     .translate(*(work + (0.0, 0.0, 2.0))))
        if c == 2:
            items.extend(K.bits([wb + (math.cos(a) * 2.0, math.sin(a) * 2.0, 3.0) for a in (0.5, 2.0, 3.6, 5.0)],
                                0.4, K.SPARK, 'spark'))
    elif k < 21:        # sawing: strokes end at 199 and 207
        c = k - 9
        stroke = (0.0, 1.2, 2.4, 3.2, 2.4, 1.2)[c % 6]
        pose = P.Pose(lean=8.0, head=12.0, head_yaw=25.0)
        cut = wb + (0.0, 0.5, 2.4)
        grip = cut + (-4.5 - stroke, 1.0, 3.5)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', grip),
                           arm_l=K.reach(w.look, pose, 'l', wb + (0.5, -2.0, 2.4)))
        hr = K.hand(w.look, pose, 'r')
        items.extend(K.orient(W.saw(), (0.0, 0.0, 1.0), hr, cut + (2.0, 0, -0.8) - hr, pts(0, 0, -1), 0.65))
        scene.extend(M.Model().add(M.box(1.0, 1.0, 5.0), 'iron', 'bar').translate(*(work + (0.0, 0.4, 2.0))))
        if c in (0, 8):
            items.extend(K.bits([cut + (0.6 * j, 0.4, -1.0 - j) for j in range(2)], 0.4, 'slate', 'dust'))
    else:               # 211-212: holding up the new tool, looking at it
        up = (0.6, 1.0)[k - 21]
        pose = P.Pose(head=-6.0 * up, head_yaw=30.0)
        at = pts(4.0, 1.0, 9.0 + 3.0 * up)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', at))
        items.extend(K.orient(W.axe(), (0.0, 0.0, 1.0), K.hand(w.look, pose, 'r'), pts(0.4, 0, 1), pts(-1, 0, 0),
                              0.7))
    scene.extend(s.place(K.worker(w, pose, items)))
    return world(scene)


# Swineherd: 148-159 (pouring feed over the fence of the pen, played once; 153 the pour) --------------------------------

PIG_SPOT = Spot((0.0, 0.0), 180.0)


def swineherd(k):
    w = K.walker(J.PIGBREEDER)
    s = PIG_SPOT
    tilt = (0.0, 10.0, 30.0, 55.0, 80.0, 100.0, 105.0, 100.0, 80.0, 50.0, 20.0, 0.0)[k]
    lift = (0.0, 1.0, 2.5, 3.5, 4.0, 4.0, 4.0, 4.0, 3.5, 2.5, 1.0, 0.0)[k]
    pivot = pts(5.5, 0.0, 6.0 + lift)
    bucket = W.bucket().scale(0.55)
    items = M.Model().extend(bucket.rotate('y', tilt).translate(*pivot))
    items.extend(M.Model().add(M.box(10.0, 2.6, 2.0, bevel=0.3), 'oak', 'trough').rotate('z', 90.0)
                 .translate(10.0, 0.0, 0.0))
    pose = P.Pose(lean=4.0 + 0.08 * tilt, head=10.0, head_yaw=-20.0)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', pivot + (-1.0, 2.0, 2.5)),
                       arm_l=K.reach(w.look, pose, 'l', pivot + (1.5, -2.0, -1.0)))
    if 4 <= k <= 8:
        f = (k - 4) / 4.0
        items.extend(K.bits([pivot + (3.0 + 1.5 * j, (j - 1) * 0.8, -1.5 - 2.5 * j * (0.5 + f)) for j in range(4)],
                            0.6, mat.get('straw').variant('feed', lo=0.3, hi=0.8), 'feed'))
    if k >= 6:
        items.add(M.box(6.0, 1.6, 0.5).rotate('z', 90.0).translate(10.0, 0.0, 1.8),
                  mat.get('straw').variant('feed', lo=0.3, hi=0.8), 'feed_in', edge=False)
    return world(s.place(K.worker(w, pose, items)))


# Donkey herd: 291-298 (holding hay up to the stall row, played once) ---------------------------------------------------

def _fork():
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 11.0), 0.4, 6), 'oak', 'fork_handle', thin=True)
    m.add(M.tube((-1.4, 0, 11.0), (1.4, 0, 11.0), 0.3, 5), 'iron', 'fork', thin=True)
    for x in (-1.4, 0.0, 1.4):
        m.add(M.tube((x, 0, 11.0), (x, 0, 14.0), 0.25, 5), 'iron', 'fork', thin=True)
    return m


def donkey_herd(k):
    w = K.walker(J.DONKEYBREEDER)
    lift = (0.0, 0.3, 0.7, 1.0, 1.0, 1.0, 0.6, 0.2)[k]
    pose = P.Pose(lean=-4.0 * lift, head=-8.0 * lift, head_yaw=20.0)
    grip = pts(3.0, 1.5, 7.0 + 3.0 * lift)
    pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', grip),
                       arm_l=K.reach(w.look, pose, 'l', grip + (1.0, -3.0, 2.0)))
    hr = K.hand(w.look, pose, 'r')
    d = K.swing_dir(15.0 + 55.0 * lift)
    items = K.orient(_fork(), (0, 0, 1.0), hr, d, pts(0, 1, 0), 0.9)
    tip = hr + d * 13.5
    hay = mat.get('straw')
    if k < 6:
        items.add(M.sphere(1.0, 10).scale(2.6, 2.2, 1.8).translate(*(tip + (0, 0, 0.8))), hay, 'hay')
    else:
        items.extend(K.bits([tip + (0.5 * j, 0.3, 1.0 - 1.5 * j) for j in range(3)], 0.7, hay, 'hay'))
    yaw = 270.0 + 20.0
    return K.placed(K.worker(w, pose, items), yaw)


# Well: 330-352 (cranking the bucket up; 346-352 letting it down) -------------------------------------------------------

WELL_WORK = B.house_point(*C.WORK[C.WELL])
#: crank axle of the well (houses.well: wheel at (cx + 6.6, cy, 10), cx, cy = work - (5, 6))
CRANK = pts(1.6 + 0.8, -6.0, 10.0)
CRANK_R = 2.4
WELL_SPOT = Spot((CRANK[0] + 5.2, CRANK[1] + 1.0), 185.0)


def _handle(angle):
    a = math.radians(angle)
    knob = CRANK + (0.0, CRANK_R * math.cos(a), CRANK_R * math.sin(a))
    m = M.Model()
    m.add(M.tube(tuple(CRANK), tuple(knob), 0.4, 5), 'iron', 'crank_arm', thin=True)
    m.add(M.tube(tuple(knob), tuple(knob + (2.2, 0, 0)), 0.55, 6), 'cream', 'crank_knob')
    return m, knob + (2.4, 0, 0)


def wellguy(k, kind):
    w = K.porter()
    s = WELL_SPOT
    if kind == 'down':          # the crank spins by itself, the porter steps back and watches
        angle = 90.0 - 70.0 * k
        handle, knob = _handle(angle)
        pose = P.Pose(head=12.0, head_yaw=30.0, arm_r=arm(25.0, 15.0), arm_l=arm(25.0, 15.0))
    else:
        angle = 90.0 + 45.0 * k
        handle, knob = _handle(angle)
        pose = P.Pose(lean=6.0 if kind == 'up' else 3.0, head=6.0, head_yaw=30.0)
        kb = s.body(knob)
        pose = K.with_arms(pose, arm_r=K.reach(w.look, pose, 'r', kb + (0, 0.6, 0)),
                           arm_l=K.reach(w.look, pose, 'l', kb + (0, -0.6, 0)))
    scene = M.Model().extend(handle)
    scene.extend(s.place(K.worker(w, pose)))
    return world(scene)


# Registry -------------------------------------------------------------------------------------------------------------

def sprite(index):
    i = index
    if i < 16:
        return K.sprite(brewer(i))
    if i < 24:
        return K.sprite(smith(i - 16))
    if 32 <= i < 40:
        return K.sprite(sawyer(i - 32))
    if 84 <= i < 92:
        return K.sprite(coiner(i - 84))
    if 92 <= i < 100:
        return hauer(i - 92)
    if 1799 <= i <= 1802:
        # other nations draw the hauer at their offsets (about (7, 2) instead of (9, 4)) into the Roman shaft copy
        return hauer(2 * (i - 1799), (2.0, 2.0))
    if 100 <= i < 108:
        return K.sprite(founder(i - 100))
    if 148 <= i < 160:
        return K.sprite(swineherd(i - 148))
    if 160 <= i < 166:
        return butcher(i - 160)
    if 166 <= i < 174:
        return K.sprite(miller(i - 166, False))
    if 174 <= i < 182:
        return K.sprite(miller(i - 174, True))
    if 182 <= i < 190:
        return K.sprite(baker(i - 182))
    if 190 <= i < 213:
        return K.sprite(toolmaker(i - 190))
    if 291 <= i < 299:
        return K.sprite(donkey_herd(i - 291))
    if 330 <= i < 338:
        return K.sprite(wellguy(i - 330, 'crank'))
    if 338 <= i < 346:
        return K.sprite(wellguy(i - 338, 'up'))
    if 346 <= i < 353:
        return K.sprite(wellguy(i - 346, 'down'))
    raise ValueError(index)


INDICES = (list(range(0, 24)) + list(range(32, 40)) + list(range(84, 108)) + list(range(148, 213))
           + list(range(291, 299)) + list(range(330, 353)) + list(range(1799, 1803)))
#: (building type, screen offset of the image at the building node) per first index, for previews and tests
PLACES = {0: (C.BREWERY, (10, 17)), 16: (C.ARMORY, (-14, 16)), 32: (C.SAWMILL, (30, 8)), 84: (C.MINT, (22, -12)),
          92: (C.COAL_MINE, (9, 4)), 100: (C.IRONSMELTER, (-19, 8)), 148: (C.PIGFARM, (10, 2)),
          160: (C.SLAUGHTERHOUSE, (21, -1)), 166: (C.MILL, (23, 8)), 174: (C.MILL, (20, 8)), 182: (C.BAKERY, (-5, 9)),
          190: (C.METALWORKS, (32, 6)), 291: (C.DONKEYBREEDER, (16, -3)), 330: (C.WELL, (-20, 13)),
          1799: (C.COAL_MINE, (7, 2))}


def place(index):
    return PLACES[max(b for b in PLACES if b <= index)]
