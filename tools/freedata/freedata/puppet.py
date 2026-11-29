# SPDX-License-Identifier: GPL-2.0-or-later
"""Turned peg figures ("Kegelfiguren"): the people of Spandorf (framework of AP7, completed in AP12).

A figure is a lacquered cone body with a ball head, two short arms with ball hands, a player coloured sash and an
optional hat. It has no legs: walking is hopping and rocking (PLAN 2.1). Built facing east (+x); turn it with
Model.turn(iso.DIR_YAW[d]) or render all directions with render.directions(), which mirrors W/SW/NW.

    look = Look(coat='orange', hat='cap', hat_material='red')
    pose = Pose(arm_r=Arm(pitch=150), lean=8)
    model = figure(look, pose, items={'r': hammer()})
    img = render.sprite(model.turn(iso.DIR_YAW[iso.SE]), light=iso.LIGHT_SYMMETRIC)

Joints (all angles in degrees):
    Pose.bob, squash     hop height (world units) and vertical squash of the body (1 = none)
    Pose.lean, tilt      body leans forward (+) / to the right (+) around the foot point
    Pose.head            head nods forward (+); Pose.head_yaw turns it to the figure's right (+, towards the camera
                         for a figure walking east)
    Arm.pitch            0 = hanging, 90 = pointing forward, 180 = up; Arm.spread swings it outwards
    Pose.kneel           0..1 shortens the body (kneeling, sitting)

Items are models in hand space: the hand is the origin, +z points along the arm away from the shoulder, +x lies in
the swing plane (forward when the arm points up, backward when it hangs), +y to the side. A tool handle along +z with
the head at its end therefore points the way the arm points (hammer()). hold() puts a model built in a *picture
frame* (x right, z up, front +y; the wares of modules/icons) into a hand instead. Sizes (world units, scale 1): body
11, head radius 3.4, a figure with hat stands about 20 px high on screen; work frames of the original are 18-22 px
(inventory), walking bodies 12-16 px plus overlays.

Two-piece figures (AP12): with Look.skirt the body is turned from two pieces, the lower one ('skirt', e.g. the player
colour) and the upper one ('body', the coat), with an optional belt ring over the seam. The walking figures of the
game are drawn as a BOB body shared by all jobs plus a job overlay; LOWER_PARTS are the parts of the shared body,
everything else belongs to the overlay (render.sprite(..., keep=...) renders one of both from the full model).

Face (Look.face): two painted eyes, rosy cheeks and a small smile on the front of the head ball, hair (Look.hair) at
the back; Pose.head_yaw turns the face towards the camera. The walk cycle of the game (8 animation steps, one hop per
4 steps, arms swinging in turn) is WALK; walk_pose() gives the Pose of a step.
"""

import math
from dataclasses import dataclass, field, replace

import numpy as np

from . import iso, material as mat, mesh as M


@dataclass
class Look:
    coat: str = 'blue'          # material of the body (the upper piece if skirt is set)
    sash: str = 'player'        # band around the body: the player colour (None: no sash)
    skin: str = 'skin'
    hat: str = 'none'           # 'none', 'cap', 'cone', 'brim', 'helmet'
    hat_material: str = 'red'
    plume: str = None           # material of a helmet plume (soldier ranks)
    fat: bool = False           # the fat variant of the game (JOBS.BOB body f1)
    eyes: bool = True           # two painted dots (visible when the figure faces the viewer)
    face: bool = True           # with eyes: rosy cheeks and a smile
    hair: str = None            # material of the hair at the back of the head (None: bald, e.g. under a helmet)
    skirt: str = None           # material of the lower body piece (two-piece figure), None: one piece
    skirt_top: float = 0.5      # height of the seam as a share of the body height
    belt: str = None            # material of a ring over the seam (two-piece figure)
    foot: str = None            # material of the foot ring (None: part of the lowest piece)
    height: float = 11.0        # body height
    head_r: float = 3.4
    segments: int = 14


@dataclass
class Arm:
    pitch: float = 8.0
    spread: float = 10.0


@dataclass
class Pose:
    bob: float = 0.0
    squash: float = 1.0
    lean: float = 0.0
    tilt: float = 0.0
    head: float = 0.0
    head_yaw: float = 0.0
    kneel: float = 0.0
    arm_l: Arm = field(default_factory=Arm)
    arm_r: Arm = field(default_factory=Arm)


ARM_LEN = 4.4
ARM_R = 0.95
HAND_R = 1.25
#: Height of the foot ring (world units)
FOOT_H = 0.9
#: Parts of the lower body piece (the BOB body of the game, shared by every job)
LOWER_PARTS = ('skirt', 'foot')
#: Cheeks (a light rose lacquer, no gloss)
CHEEK = mat.get('red').variant('cheek', lo=0.62, hi=0.74, spec=0.0, ambient=0.6, diffuse=0.3)
#: The smile (dark red brown)
MOUTH = mat.get('red').variant('mouth', lo=0.1, hi=0.45, spec=0.0)


def body_profile(look):
    """Profile (r, z) of the turned body: wide foot, waist, shoulders, neck. The fat variant is wider with a round
    belly."""
    h = look.height
    if look.fat:
        return [(4.7, 0.0), (4.9, 0.8), (4.7, 2.4), (4.6, 0.45 * h), (3.9, 0.66 * h), (3.0, 0.83 * h),
                (2.2, 0.94 * h), (1.3, h)]
    return [(3.9, 0.0), (4.1, 0.8), (3.7, 2.4), (2.9, 0.62 * h), (2.45, 0.82 * h), (2.1, 0.94 * h), (1.3, h)]


def _radius_at(profile, z):
    for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
        if z0 <= z <= z1:
            return r0 + (r1 - r0) * (z - z0) / max(z1 - z0, 1e-9)
    return profile[-1][0]


def _cut(profile, z0, z1):
    """The piece of a profile between the heights z0 and z1 (interpolated ends)."""
    out = [(_radius_at(profile, z0), z0)]
    out += [(r, z) for r, z in profile if z0 < z < z1]
    out.append((_radius_at(profile, z1), z1))
    return out


def shoulder(look, side):
    """Shoulder position in body space (before the pose's lean); side 'l' (north, -y) or 'r' (south, +y)."""
    prof = body_profile(look)
    z = 0.8 * look.height
    r = _radius_at(prof, z) + ARM_R * 0.6
    return np.array([0.0, r if side == 'r' else -r, z])


def hand_frame(look, arm, side):
    """(rotation 3x3, position) of the hand in body space: items are attached with item.transform(rot, pos)."""
    s = 1.0 if side == 'r' else -1.0
    rot = M.rotation('x', s * arm.spread) @ M.rotation('y', 180.0 - arm.pitch)
    # direction of the arm: down (0, 0, -1) turned by pitch around y towards +x, then spread outwards
    pos = shoulder(look, side) + rot @ np.array([0.0, 0.0, ARM_LEN])
    return rot, pos


def hold(item, look, arm, side, grip=(0.0, 0.0, 0.0), roll=0.0, scale=1.0):
    """A model built in a picture frame (x right, z up, front +y; the wares of modules/icons) held in a hand: its
    grip point sits at the hand, its picture plane faces forward (+x of the figure), rolled by `roll` degrees in that
    plane (positive: the top leans to the figure's left). Returns the model in body space (add it to the figure)."""
    _, hand = hand_frame(look, arm, side)
    m = item.translate(-grip[0], -grip[1], -grip[2])
    if scale != 1.0:
        m = m.scale(scale)
    m = m.rotate('y', roll)
    # picture frame -> body: x (right) -> -y (the figure's right is +y, which the camera sees on the left), front +y
    # -> +x
    m = m.rotate('z', -90.0)
    return m.translate(*hand)


def head_top(look):
    """Height of the top of the head ball (hats sit there)."""
    return look.height - 0.4 + 2 * look.head_r


def ball(r, segments=10):
    """Sphere of radius r centred at the origin (mesh.sphere stands on z = 0)."""
    return M.sphere(r, segments).translate(0, 0, -r)


def _face(look):
    """Eyes, cheeks and smile on the front (+x) of the head ball (centre at the origin)."""
    r = look.head_r
    m = M.Model()
    if not look.eyes:
        return m

    def on_ball(y, z, lift=0.0):
        return (math.sqrt(max(r * r - y * y - z * z, 0.0)) + lift, y, z)

    for s in (-1.0, 1.0):
        eye = ball(0.55, 6).scale(0.8, 1.0, 1.25).translate(*on_ball(s * 0.34 * r, 0.33 * r, -0.12))
        m.add(eye, 'black', 'eye', edge=False, thin=True, shadow=False)
    if look.face:
        for s in (-1.0, 1.0):
            cheek = ball(0.6, 6).scale(0.5, 1.0, 0.8).translate(*on_ball(s * 0.52 * r, 0.12 * r, -0.05))
            m.add(cheek, CHEEK, 'cheek', edge=False, thin=True, shadow=False)
        pts = []
        for k in range(5):
            t = -1.0 + 0.5 * k
            y, z = 0.3 * r * t, 0.06 * r - 0.16 * r * (1.0 - t * t)
            pts.append(on_ball(y, z, -0.1))
        for a, b in zip(pts, pts[1:]):
            m.add(M.tube(a, b, 0.26, 5), MOUTH, 'mouth', edge=False, thin=True, shadow=False)
    return m


def _hair(look):
    r = look.head_r
    m = M.Model()
    if look.hair:
        cap = ball(r * 1.06, look.segments).scale(0.9, 1.0, 0.88).translate(-0.3 * r, 0, 0.14 * r)
        m.add(cap, look.hair, 'hair')
    return m


def figure(look=None, pose=None, items=None):
    """Model of a peg figure facing east. items: {'l'|'r': Model in hand space}."""
    look = look or Look()
    pose = pose or Pose()
    if pose.kneel:
        # kneeling/sitting: a shorter body (the ground hides nothing, so the figure must not sink into it)
        look = replace(look, height=look.height * (1.0 - 0.5 * pose.kneel))
    seg = look.segments
    m = M.Model()
    prof = body_profile(look)
    h = look.height
    z_foot = FOOT_H if look.foot else 0.0
    if look.foot:
        m.add(M.lathe(_cut(prof, 0.0, z_foot), seg), look.foot, 'foot')
    if look.skirt:
        zs = look.skirt_top * h
        m.add(M.lathe(_cut(prof, z_foot, zs), seg), look.skirt, 'skirt')
        m.add(M.lathe(_cut(prof, zs, h), seg), look.coat, 'body')
        if look.belt:
            belt = [(_radius_at(prof, zs - 0.55) + 0.3, zs - 0.55), (_radius_at(prof, zs) + 0.42, zs),
                    (_radius_at(prof, zs + 0.55) + 0.3, zs + 0.55)]
            m.add(M.lathe(belt, seg, caps=False), look.belt, 'belt')
    else:
        m.add(M.lathe(_cut(prof, z_foot, h) if look.foot else prof, seg), look.coat, 'body')
    if look.sash:
        # sash: a ring slightly outside the body around the waist (player colour)
        z0, z1 = 0.48 * h, 0.66 * h
        sash = [(_radius_at(prof, z0) + 0.35, z0), (_radius_at(prof, (z0 + z1) / 2) + 0.45, (z0 + z1) / 2),
                (_radius_at(prof, z1) + 0.35, z1)]
        m.add(M.lathe(sash, seg, caps=False), look.sash, 'sash')
    # head: ball with face and hair, hat on top; nodding and turning around the head's centre
    hz = h - 0.4  # bottom of the head ball
    hc = hz + look.head_r
    head = M.Model().add(ball(look.head_r, seg), look.skin, 'head')
    head.extend(_face(look))
    head.extend(_hair(look))
    hat = _hat(look)
    if hat is not None:
        head.extend(hat.translate(0, 0, look.head_r))
    head = head.translate(0, 0, hc)
    if pose.head_yaw:
        head = head.rotate('z', pose.head_yaw, (0, 0, hc))
    if pose.head:
        head = head.rotate('y', pose.head, (0, 0, hz))
    m.extend(head)
    # arms and hands
    for side, arm in (('l', pose.arm_l), ('r', pose.arm_r)):
        rot, hand = hand_frame(look, arm, side)
        sh = shoulder(look, side)
        m.add(M.tube(sh, hand, ARM_R, 8), look.coat, 'arm_' + side)
        m.add(M.sphere(HAND_R, 10).translate(0, 0, -HAND_R).transform(np.eye(3), hand), look.skin, 'hand_' + side)
        if items and side in items:
            m.extend(items[side].transform(rot, hand))
    return posed(m, pose)


def posed(m, pose):
    """Apply the whole-figure part of a pose (squash, lean, tilt, hop) to a model built in body space; use it for
    things added to a figure() model afterwards (e.g. items held with hold() in a posed figure)."""
    if pose.squash != 1.0:
        m = m.scale(1.0 / math.sqrt(pose.squash), 1.0 / math.sqrt(pose.squash), pose.squash)
    if pose.lean:
        m = m.rotate('y', pose.lean)
    if pose.tilt:
        m = m.rotate('x', -pose.tilt)
    if pose.bob:
        m = m.translate(0, 0, pose.bob)
    return m


def _hat(look):
    """The hat, its base at the centre height of the head (origin = centre of the head ball)."""
    kind = look.hat
    hm = look.hat_material
    r = look.head_r
    seg = look.segments
    if kind == 'none':
        return None
    h = M.Model()
    if kind == 'cap':
        h.add(M.lathe([(r * 0.9, -r * 0.45), (r * 0.86, -r * 0.15), (r * 0.6, r * 0.12), (0.0, r * 0.2)], seg),
              hm, 'hat')
        h.add(M.box(2.2, r * 1.2, 0.45).translate(r * 0.85, 0, -r * 0.45), hm, 'peak')  # peak to the front
    elif kind == 'cone':
        h.add(M.lathe([(r * 1.06, -r * 0.6), (r * 0.6, r * 0.5), (0.0, r * 1.3)], seg), hm, 'hat')
    elif kind == 'brim':
        h.add(M.lathe([(r * 1.6, -1.0), (r * 1.6, -0.6), (r * 0.75, -0.4), (r * 0.65, 1.4), (0.0, 1.6)], seg),
              hm, 'hat')
    elif kind == 'helmet':
        h.add(M.lathe([(r * 1.1, -r * 0.85), (r * 1.08, -r * 0.3), (r * 0.7, r * 0.2), (0.0, r * 0.35)], seg), hm,
              'hat')
        if look.plume:
            h.add(M.ellipsoid(0.9, 2.6, 1.6, 10).translate(0, 0, 0.6), look.plume, 'plume')
    else:
        raise ValueError('unknown hat ' + kind)
    return h.translate(0, 0, r)


def walk_poses(steps=8):
    """Hop cycle of `steps` frames (4 distinct poses repeated, PLAN 1.4): up, rocking forward, arms swinging."""
    out = []
    for k in range(steps):
        ph = (k % 4) / 4.0
        up = math.sin(math.pi * ph)
        swing = 22.0 * math.sin(2 * math.pi * ph)
        out.append(Pose(bob=1.6 * up, squash=1.0 - 0.07 * (1 - up) + 0.03 * up, lean=4.0 + 4.0 * up,
                        arm_l=Arm(pitch=12 + swing), arm_r=Arm(pitch=12 - swing)))
    return out


# The walk cycle of the game ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Step:
    """One of the 8 animation steps of a walking figure: hop height and squash in whole screen pixels (so a rigid
    upper part can follow the body by moving its anchor), and the swing variant (-1, 0, +1): arms swing and the body
    rocks to one side in turn."""
    hop: int
    squash: int
    swing: int


#: The 8 steps of noFigure::calcWalkAnimationFrame. One hop per 4 steps (16 steps per road segment: 4 hops). Step 2
#: is the standing pose (the game shows it for waiting figures), so the hop starts there: 2 rest, 3 crouch, 0 top,
#: 1 coming down.
WALK = (Step(2, 0, 1), Step(1, 0, 1), Step(0, 0, 0), Step(0, 1, 0),
        Step(2, 0, -1), Step(1, 0, -1), Step(0, 0, 0), Step(0, 1, 0))
#: Arm swing (degrees) and sideways rocking (degrees) of the swing variants
SWING_ARM = 24.0
SWING_TILT = 5.0


def px_to_units(px):
    """World height of a vertical screen distance (pixels)."""
    return px / iso.HEIGHT_Z


def walk_pose(swing, base=None, free=('l', 'r'), hop=0):
    """Pose of a swing variant (Step.swing): the free arms swing in turn (left forward for +1), the body rocks to the
    side; base gives the arms that hold something (not in free). hop lifts the figure by whole pixels."""
    base = base or Pose()
    arm_l, arm_r = base.arm_l, base.arm_r
    if 'l' in free:
        arm_l = Arm(pitch=arm_l.pitch + SWING_ARM * swing, spread=arm_l.spread)
    if 'r' in free:
        arm_r = Arm(pitch=arm_r.pitch - SWING_ARM * swing, spread=arm_r.spread)
    return replace(base, arm_l=arm_l, arm_r=arm_r, tilt=base.tilt + SWING_TILT * swing,
                   bob=base.bob + px_to_units(hop))


def facing_yaw(direction, limit=55.0):
    """Head turn (Pose.head_yaw) that turns the face of a figure walking in `direction` (ImgDir) towards the camera,
    at most `limit` degrees (walking away: no turn)."""
    want = 90.0 - iso.DIR_YAW[direction]
    want = (want + 180.0) % 360.0 - 180.0
    if abs(want) > 90.0:
        return 0.0
    return max(-limit, min(limit, want))


# Simple tools -------------------------------------------------------------------------------------------------------


def hammer(scale=1.0):
    """Hammer in hand space: handle along +z, iron head at the end."""
    t = M.Model()
    t.add(M.tube((0, 0, -1.0), (0, 0, 5.4), 0.45, 6), 'nut', 'handle', thin=True)
    t.add(M.box(3.6, 1.6, 1.7, bevel=0.3).translate(0, 0, 4.6), 'iron', 'tool')
    return t.scale(scale) if scale != 1.0 else t
