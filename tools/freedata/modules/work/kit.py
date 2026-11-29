# SPDX-License-Identifier: GPL-2.0-or-later
"""The rig of the work animations: the walking figures of AP12 (modules/figures/looks.py) posed at work.

Body space (freedata.puppet): the figure faces +x, its right hand is on +y, z is up, the origin is the foot point.
A work frame is built in body space, turned to its heading and moved to its place relative to the anchor of the image
(world units, see freedata.iso), then rendered with the light of the mirrored figures (iso.LIGHT_SYMMETRIC), so a
worker looks like his walking self.

Tools are posed tool first: forward kinematics of an arm (Arm.pitch/spread) gives the hand, the tool sits in the hand
along a direction in the swing plane (orient), and the other hand is put on the tool by inverse kinematics (reach).
"""

import math
from dataclasses import replace

import numpy as np

from freedata import iso, material as mat, mesh as M, puppet as P, render

from ..figures import looks as L
from ..icons import people

LIGHT = iso.LIGHT_SYMMETRIC


# Who works ----------------------------------------------------------------------------------------------------------

def walker(job):
    """The walker (look, head items) of a job, as on the road."""
    return L.job_walker(job)


def porter():
    return L.porter(False)


# Poses --------------------------------------------------------------------------------------------------------------

def arm(pitch=8.0, out=10.0):
    """Arm swung `out` degrees away from the body (puppet: spread turns raised arms inwards, so its sign flips
    above the horizontal)."""
    return P.Arm(pitch=pitch, spread=out if pitch <= 90.0 else -out)


def body_look(look, pose):
    """The look the figure is built with (kneeling shortens the body)."""
    if pose.kneel:
        return replace(look, height=look.height * (1.0 - 0.5 * pose.kneel))
    return look


def hand(look, pose, side):
    """Centre of a hand in body space (before the lean of the pose)."""
    lk = body_look(look, pose)
    return P.hand_frame(lk, pose.arm_r if side == 'r' else pose.arm_l, side)[1]


def shoulder(look, pose, side):
    return P.shoulder(body_look(look, pose), side)


def reach(look, pose, side, target):
    """Arm (pitch, spread) whose hand points at `target` (body space, before the lean); a target out of reach is
    pointed at."""
    s = 1.0 if side == 'r' else -1.0
    d = np.asarray(target, dtype=np.float64) - shoulder(look, pose, side)
    n = float(np.linalg.norm(d))
    if n < 1e-9:
        return P.Arm()
    dx, dy, dz = d / n
    # direction of the arm: (sin p, cos p sin(s*spread), -cos p cos(s*spread)), see puppet.hand_frame
    p = math.degrees(math.asin(max(-1.0, min(1.0, dx))))
    if dz > 0.0:
        p = 180.0 - p
    cp = math.cos(math.radians(p))
    if abs(cp) < 1e-6:
        phi = 0.0
    else:
        phi = math.degrees(math.atan2(dy / cp, -dz / cp))
    return P.Arm(pitch=p, spread=s * phi)


def with_arms(pose, **arms):
    return replace(pose, **arms)


# Placing things -----------------------------------------------------------------------------------------------------

def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def orient(item, grip, at, zdir, xdir, scale=1.0):
    """Place a model built in a picture frame (x right, z up; the wares of modules/icons): its point `grip` goes to
    `at`, its z axis along `zdir` and its x axis as close to `xdir` as possible."""
    z = _unit(zdir)
    x = np.asarray(xdir, dtype=np.float64)
    x = _unit(x - (x @ z) * z)
    y = np.cross(z, x)
    rot = np.stack([x, y, z], axis=1)
    m = item.translate(-grip[0], -grip[1], -grip[2])
    if scale != 1.0:
        m = m.scale(scale)
    return m.transform(rot, tuple(np.asarray(at, dtype=np.float64)))


def swing_dir(angle, yaw=0.0):
    """Unit vector in the swing plane: angle 0 = straight forward (+x), 90 = up, 180 = back, -90 = down; yaw turns
    the plane to the figure's right (+)."""
    a = math.radians(angle)
    v = np.array([math.cos(a), 0.0, math.sin(a)])
    if yaw:
        b = math.radians(yaw)
        v = np.array([v[0] * math.cos(b), v[0] * math.sin(b), v[2]])
    return v


def normal_dir(angle, yaw=0.0):
    """Unit vector in the swing plane perpendicular to swing_dir(angle), pointing forward-down along the swing."""
    return swing_dir(angle - 90.0, yaw)


def pts(*p):
    return np.array(p, dtype=np.float64)


# Building a frame ---------------------------------------------------------------------------------------------------

def worker(w, pose, items=None, plume_rank=None, look=None, hand_items=None):
    """Model of a worker (walker w of modules/figures/looks.py) in body space: figure, things in the hands (items,
    body space before the pose; hand_items: {'l'|'r': model in hand space}, turning with the arm) and on the head."""
    look = look or w.look
    m = P.figure(look, pose, items=hand_items)
    rank = plume_rank if plume_rank is not None else w.plume_rank
    if rank is not None:
        m = people._bigger_plume(m, rank)
    if items is not None and items.parts:
        m.extend(P.posed(items, pose))
    if w.head:
        hm = w.head(body_look(look, pose))
        if pose.head_yaw:
            hz = body_look(look, pose).height - 0.4 + look.head_r
            hm = hm.rotate('z', pose.head_yaw, (0, 0, hz))
        m.extend(P.posed(hm, pose))
    return m


def placed(model, yaw, at=(0.0, 0.0), screen=None):
    """A body space model turned to the heading `yaw` and moved to the world point `at` (x, y) or to the ground
    point drawn at the screen offset `screen`."""
    m = model.turn(yaw)
    if screen is not None:
        at = iso.ground(*screen)[:2]
    if at[0] or at[1]:
        m = m.translate(at[0], at[1], 0.0)
    return m


#: Parts drawn without the dark outline (fishing lines, bow strings, seeds): 1 px wide
FINE = ('line', 'string', 'seed')


def sprite(model, keep=None):
    """Render a scene (world space, anchor at the origin) like the walking figures; FINE parts are drawn without
    outline below the rest."""
    fine = M.Model([p for p in model.parts if p.name in FINE])
    rest = M.Model([p for p in model.parts if p.name not in FINE])
    sp = render.sprite(rest, light=LIGHT, keep=keep)
    if fine.parts:
        sp = sp.over(render.sprite(fine, light=LIGHT, outline=False, inner=False))
    return sp


def names(model):
    return {p.name for p in model.parts}


def face_yaw(yaw, limit=40.0):
    """Head turn of a figure heading `yaw` that turns its face towards the camera (at most `limit` degrees)."""
    want = (90.0 - yaw + 180.0) % 360.0 - 180.0
    if abs(want) > 100.0:
        return 0.0
    return max(-limit, min(limit, want))


# Materials and small props ------------------------------------------------------------------------------------------

CHIP = mat.get('stone').variant('chip', lo=0.45, hi=1.0)
SOIL = mat.get('nut').variant('soil', lo=0.12, hi=0.55, grain=0.0)
SEED = mat.get('yellow').variant('seed', lo=0.35, hi=0.9)
SPARK = mat.get('yellow').variant('spark', lo=0.7, hi=1.0, ambient=0.85, diffuse=0.2, ao=0.0, spec=0.0)
GLOW = mat.get('orange').variant('work_glow', lo=0.55, hi=1.0, ambient=0.8, diffuse=0.25, ao=0.0, spec=0.2)
DUST = mat.get('sand').variant('dust', lo=0.55, hi=1.0, ambient=0.6, diffuse=0.3, ao=0.0)
LEAF = mat.get('green')


def bits(points, r, material, name='bit', segments=6):
    """Small balls (chips, seeds, sparks, soil) at the given points."""
    m = M.Model()
    for p in points:
        m.add(P.ball(r, segments).translate(*p), material, name, edge=False, thin=True, shadow=False)
    return m


def recolor(model, mapping):
    """The model with materials replaced (mapping material -> material; a callable maps every material)."""
    out = M.Model()
    for p in model.parts:
        m = mapping(p.material) if callable(mapping) else mapping.get(p.material, p.material)
        out.add(p.mesh, m, p.name, edge=p.edge, shadow=p.shadow, thin=p.thin)
    return out


def replace_look(look, **kw):
    return replace(look, **kw)
