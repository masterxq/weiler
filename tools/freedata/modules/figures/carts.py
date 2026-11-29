# SPDX-License-Identifier: GPL-2.0-or-later
"""Pack donkeys (MAP_0_Z 2000-2050) and ferry boats (BOAT.LST 0-47).

The game draws the load of a donkey or a boat itself (the donkey load picture 2350 + ware, anchored at its bottom)
at fixed offsets per direction and step (gameData/JobConsts.h WARE_POS_DONKEY, WARE_POS_BOAT). The original keeps to
the right of the road (walking east the load is lower on screen than walking west), so the donkey and the boat are
placed per direction such that their load platform lies exactly under these points:

    donkey  a grey toy donkey on a wheeled board with a pack saddle (two baskets and a plank on top); per step the
            body rocks on the board (along the way and up and down) so the plank follows the load, the wheels turn
    boat    a toy rowing boat (blue hull, player coloured stripe, cream rim) with a porter at the oars; the load lies
            on the stern bench

Both are rendered in all six directions (the offsets are not mirror symmetric). One shadow per axis (2048 + Direction
% 3) serves both directions of the axis and the boats: the union of the donkey's shadows in both directions.
"""

import math

import numpy as np

from freedata import iso, material as mat, mesh as M, puppet as P, render
from freedata.sprite import Sprite

from ..buildings import extras
from . import looks as L

#: JobConsts.h WARE_POS_DONKEY[Direction][step] (Direction order W, NW, NE, E, SE, SW)
WARE_POS_DONKEY = (
    ((0, -13), (0, -12), (0, -12), (1, -13), (2, -13), (2, -12), (2, -12), (1, -13)),
    ((3, -12), (3, -11), (3, -11), (3, -12), (4, -12), (5, -11), (5, -11), (5, -12)),
    ((2, -9), (1, -8), (0, -7), (1, -8), (2, -9), (3, -8), (4, -8), (3, -9)),
    ((-1, -8), (-2, -7), (-3, -7), (-2, -8), (-1, -8), (0, -7), (1, -7), (0, -8)),
    ((-3, -7), (-2, -6), (-1, -6), (-1, -7), (-2, -7), (-3, -6), (-4, -6), (-3, -7)),
    ((-3, -10), (-3, -9), (-3, -9), (-2, -10), (-1, -10), (-1, -10), (-1, -9), (-1, -10)),
)
#: JobConsts.h WARE_POS_BOAT[Direction]
WARE_POS_BOAT = ((11, -4), (11, 0), (-7, -1), (-8, -5), (-7, -7), (6, -7))

DONKEY = extras.DONKEY
BOARD = mat.get('oak').variant('board', lo=0.2)
WICKER = mat.get('straw').variant('wicker', lo=0.15, hi=0.85, grain=0.12, grain_scale=3.0)
HULL = mat.get('blue').variant('hull', lo=0.1, hi=0.9)
LIGHT = iso.LIGHT_SYMMETRIC
#: Load point of the donkey in its own frame (facing +x): the middle of the plank on its back
SADDLE = np.array([-0.6, 0.0, 11.4])
#: Load point of the boat (facing +x): the stern bench; the deck height
CARGO = np.array([-7.5, 0.0, 2.6])


def direction_of(img_dir):
    """Direction (W, NW, NE, E, SE, SW = 0..5) of an ImgDir (E, SE, SW, W, NW, NE = 0..5): gameTypes/Direction."""
    return (img_dir + 3) % 6


def _world(local, img_dir):
    a = math.radians(iso.DIR_YAW[img_dir])
    c, s = math.cos(a), math.sin(a)
    return np.array([c * local[0] - s * local[1], s * local[0] + c * local[1], local[2]])


def _ground_for(screen, z):
    """World (x, y) whose point at height z is drawn at the screen offset."""
    return screen[0], (screen[1] + z * iso.HEIGHT_Z) / iso.GROUND_Y


# Donkey ---------------------------------------------------------------------------------------------------------------


def _wheel(x, y, angle):
    m = M.Model()
    m.add(M.cylinder(1.6, 0.8, 12).rotate('x', 90).translate(x, y + 0.4, 1.6), 'red', 'wheel')
    side = 1.0 if y > 0 else -1.0
    spoke = M.box(0.5, 0.3, 2.6).rotate('y', angle).translate(x, y + side * 0.45, 1.6)
    m.add(spoke, 'cream', 'spoke', edge=False, thin=True, shadow=False)
    return m


def donkey_model(step):
    """Toy donkey facing +x (no rocking): board, wheels turned by the step, body, head, pack saddle."""
    m = M.Model()
    m.add(M.box(13.0, 5.4, 0.9, bevel=0.3).translate(0, 0, 1.4), BOARD, 'board')
    for x in (-4.6, 4.6):
        for y in (-3.2, 3.2):
            m.extend(_wheel(x, y, 45.0 * step))
    body = M.Model()
    for x in (-3.6, 3.6):
        for y in (-1.4, 1.4):
            body.add(M.cylinder(0.8, 3.2, 8).translate(x, y, 2.3), DONKEY, 'leg', edge=False)
    body.add(M.sphere(1.0, 14).scale(6.0, 3.0, 3.1).translate(0, 0, 4.6), DONKEY, 'body')
    head = M.Model()
    head.add(M.tube((0, 0, 0), (1.6, 0, 3.4), 1.5, 8), DONKEY, 'neck')
    head.add(M.sphere(1.0, 10).scale(2.7, 1.7, 1.8).rotate('y', 25).translate(2.8, 0, 3.2), DONKEY, 'head')
    head.add(M.sphere(1.0, 8).scale(1.3, 1.5, 1.2).translate(4.9, 0, 2.6), 'cream', 'muzzle')
    for s in (-1.0, 1.0):
        head.add(M.lathe([(0.7, 0.0), (0.5, 1.9), (0.0, 3.6)], 6).rotate('y', -15).rotate('x', s * 22)
                 .translate(1.8, s * 0.8, 5.6), DONKEY, 'ear')
        head.add(P.ball(0.45, 6).translate(3.7, s * 1.25, 4.9), 'black', 'eye', edge=False, thin=True)
    body.extend(head.translate(5.4, 0, 6.2))
    body.add(M.tube((-6.0, 0, 7.2), (-7.3, 0, 4.6), 0.4, 5), DONKEY, 'tail', thin=True)
    # pack saddle: two wicker baskets, a red blanket and a plank on top (the load rests on it)
    for s in (-1.0, 1.0):
        body.add(M.lathe([(1.4, 0.0), (1.7, 2.8), (1.8, 3.1)], 10).scale(1.2, 0.8, 1.0)
                 .translate(-0.6, s * 3.3, 5.6), WICKER, 'basket')
    body.add(M.box(5.0, 6.8, 0.7, bevel=0.2).translate(-0.6, 0, 9.3), 'red', 'blanket')
    body.add(M.box(5.0, 4.6, 1.0, bevel=0.3).translate(-0.6, 0, SADDLE[2] - 1.0), BOARD, 'plank')
    m.extend(body)
    return m, body


def donkey_offset(img_dir):
    """Ground offset of the donkey for a direction: the saddle lies under the mean load point."""
    pos = np.array(WARE_POS_DONKEY[direction_of(img_dir)], dtype=np.float64)
    mean = pos.mean(axis=0)
    s = _world(SADDLE, img_dir)
    gx, gy = _ground_for(mean, SADDLE[2])
    return np.array([gx - s[0], gy - s[1], 0.0])


def donkey(img_dir, step):
    """Model of the donkey in the world for (ImgDir, step): the body moves along the way and up/down so that the
    saddle is drawn exactly at WARE_POS_DONKEY."""
    m, body = donkey_model(step)
    base = m.without(*{p.name for p in body.parts})
    off = donkey_offset(img_dir)
    target = WARE_POS_DONKEY[direction_of(img_dir)][step]
    saddle = _world(SADDLE, img_dir) + off
    h = np.array(iso.heading(img_dir))
    a = (target[0] - saddle[0]) / h[0] if abs(h[0]) > 1e-6 else 0.0
    # vertical: 0.577 (y + a hy) - 0.816 (z + b) = target y
    b = (iso.GROUND_Y * (saddle[1] + a * h[1]) - target[1]) / iso.HEIGHT_Z - saddle[2]
    body_w = body.turn(iso.DIR_YAW[img_dir]).translate(*(off + np.array([a * h[0], a * h[1], b])))
    return base.turn(iso.DIR_YAW[img_dir]).translate(*off).extend(body_w)


def donkey_sprite(img_dir, step):
    return render.sprite(donkey(img_dir, step), light=LIGHT)


def donkey_shadow(axis):
    """Shadow 2048 + axis (Direction % 3): both directions of the axis at rest, united."""
    sprites = []
    for d in range(6):
        if direction_of(d) % 3 == axis:
            sprites.append(render.shadow(donkey(d, 0)))
    return _union(sprites)


def _union(sprites):
    out = sprites[0]
    for s in sprites[1:]:
        out = s.over(out)
    return Sprite(out.pixels, out.nx, out.ny, 'shadow').trimmed()


# Boat -----------------------------------------------------------------------------------------------------------------


def _hull_outline(length, beam):
    half = length / 2.0
    return [(half, 0.0), (half * 0.62, beam * 0.42), (0.0, beam / 2.0), (-half * 0.75, beam * 0.44),
            (-half, beam * 0.3), (-half, -beam * 0.3), (-half * 0.75, -beam * 0.44), (0.0, -beam / 2.0),
            (half * 0.62, -beam * 0.42)]


def _wall(m, outline, z0, z1, material, name, thickness=0.7):
    """Side wall along a closed ground outline from z0 to z1."""
    zc = (z0 + z1) / 2.0
    for a, b in zip(outline, outline[1:] + outline[:1]):
        d = np.array([b[0] - a[0], b[1] - a[1]])
        ln = float(np.linalg.norm(d))
        u = d / ln
        p0 = (a[0] - u[0] * 0.3, a[1] - u[1] * 0.3, zc)
        p1 = (b[0] + u[0] * 0.3, b[1] + u[1] * 0.3, zc)
        m.add(M.plank(p0, p1, z1 - z0, thickness, up=(-u[1], u[0], 0.0)), material, name)


def boat_model(step):
    """Rowing boat facing +x with the ferryman at the oars; step 0-7 is one stroke."""
    m = M.Model()
    L_, B = 24.0, 9.0
    out = _hull_outline(L_, B)
    m.add(M.extrude([(x * 0.86, y * 0.7) for x, y in out], 1.0), HULL, 'keel')
    m.add(M.extrude(out, 1.0).translate(0, 0, 0.8), HULL, 'hull')
    m.add(M.extrude([(x * 0.94, y * 0.9) for x, y in out], 0.2).translate(0, 0, 1.8), 'oak', 'floor', edge=False)
    _wall(m, out, 1.0, 2.6, HULL, 'side')
    _wall(m, out, 2.6, 3.5, 'player', 'stripe')
    for a, b in zip(out, out[1:] + out[:1]):
        m.add(M.tube((a[0], a[1], 3.6), (b[0], b[1], 3.6), 0.45, 6), 'cream', 'rim', edge=False)
    # benches: the stern bench carries the load, the middle one the ferryman
    m.add(M.box(4.0, B * 0.78, 0.7, bevel=0.2).translate(CARGO[0], 0, CARGO[2] - 0.7), BOARD, 'bench')
    m.add(M.box(2.6, B * 0.86, 0.7, bevel=0.2).translate(2.6, 0, 3.0), BOARD, 'bench')
    # ferryman: the porter sitting on the bench, both hands on the oars
    phase = 2 * math.pi * step / 8.0
    sweep = 32.0 * math.cos(phase)        # oar angle in the water plane
    lift = 0.5 + 0.5 * math.sin(phase)    # blade out of the water on the way back
    pitch = 70.0 + 22.0 * math.cos(phase)
    look = L.porter(False).look
    pose = P.Pose(kneel=0.55, arm_l=P.Arm(pitch=pitch, spread=30.0), arm_r=P.Arm(pitch=pitch, spread=30.0),
                  lean=-8.0 * math.cos(phase), head_yaw=0.0)
    man = P.figure(look, pose)
    m.extend(man.translate(2.6, 0, 3.4))
    for s in (-1.0, 1.0):
        lock = np.array([3.6, s * B * 0.46, 4.0])
        a = math.radians(sweep)
        d = np.array([-math.sin(a) * 0.9, s * math.cos(a), -0.35 + 0.45 * lift])
        d /= np.linalg.norm(d)
        inner = lock - d * 3.6
        outer = lock + d * 9.5
        m.add(M.tube(inner, outer, 0.42, 6), 'birch', 'oar', thin=True)
        blade = M.box(3.2, 0.5, 1.6, bevel=0.15)
        bz = outer[2]
        m.add(blade.translate(outer[0], outer[1] + s * 1.0, bz - 0.8), 'red', 'blade')
        m.add(P.ball(0.6, 6).translate(*lock), 'yellow', 'lock', edge=False)
    return m


def boat_offset(img_dir):
    pos = WARE_POS_BOAT[direction_of(img_dir)]
    c = _world(CARGO, img_dir)
    gx, gy = _ground_for(pos, CARGO[2])
    return np.array([gx - c[0], gy - c[1], 0.0])


def boat(img_dir, step):
    return boat_model(step).turn(iso.DIR_YAW[img_dir]).translate(*boat_offset(img_dir))


def boat_sprite(img_dir, step):
    return render.sprite(boat(img_dir, step), light=LIGHT)
