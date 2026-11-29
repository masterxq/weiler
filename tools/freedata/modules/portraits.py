# SPDX-License-Identifier: GPL-2.0-or-later
"""Mission pictures (IO.DAT, role group ui): the figure the mission sheet shows next to a Lua MissionStatement.

    234 swordsman (default of every MissionStatement)   a marshal with his sabre raised
    235 reader                                          the porter reading his little book (idle frame 1762)
    236 rider                                           a porter on a toy rocking horse
    239-250 avatars 1-12                                villagers of twelve trades as they walk the roads

The pictures are the toy figures of the map at a large scale (AP12/AP13 models), turned to the viewer, with the light
halo of the interface icons (modules/icons/common.ui_icon), sized to the box of the original entry.
"""

import os

from freedata import iso, material as mat, mesh as M, puppet as P
from freedata.manifest import Job

from .figures import idle, looks as L, walk
from .icons import common, people
from .work import fight, kit as K

NAME = 'portraits'
PLACEHOLDER = False
USES = ['figures', 'icons', 'work', 'buildings', 'nature']

IO = 'DATA/IO/IO.DAT'
AVATARS = (people.WOODCUTTER, people.FISHER, people.FORESTER, people.CARPENTER, people.STONEMASON, people.HUNTER,
           people.FARMER, people.BAKER, people.MINER, people.ARMORER, people.BUILDER, people.GEOLOGIST)
INDICES = [234, 235, 236] + list(range(239, 251))


def plan(ctx):
    req = ctx.manifest.required
    keys = [(IO, i) for i in INDICES if (IO, i) in req]
    if not keys:
        return []
    entries = [[i, req[(IO, i)]['t'], req[(IO, i)]['w'], req[(IO, i)]['h']] for _, i in keys]
    return [Job('portraits_%d' % k, keys[k::3], {'entries': entries[k::3]}) for k in range(3) if keys[k::3]]


def _rocking_horse():
    m = M.Model()
    body = mat.get('cream').variant('horse', lo=0.3, hi=1.0)
    m.add(M.ellipsoid(6.0, 2.6, 2.8, 14).translate(0, 0, 7.5), body, 'horse')
    m.add(M.tube((4.5, 0, 8.5), (7.0, 0, 13.0), 1.6, 10), body, 'horse_neck')
    m.add(M.ellipsoid(2.6, 1.5, 1.6, 10).rotate('y', 25).translate(8.2, 0, 13.6), body, 'horse_head')
    m.add(M.ellipsoid(2.6, 0.6, 1.6, 8).translate(5.6, 0, 13.0), 'red', 'mane')
    m.add(M.tube((-6.0, 0, 8.0), (-8.5, 0, 5.0), 0.8, 6), 'red', 'tail')
    for x in (-3.5, 3.5):
        for y in (-1.6, 1.6):
            m.add(M.tube((x, y, 6.0), (x * 1.25, y * 1.4, 1.6), 0.7, 6), body, 'horse_leg')
    for y in (-2.4, 2.4):
        pts = [(-9.0 + 2.25 * j, y, 0.4 + 0.035 * (-9.0 + 2.25 * j) ** 2) for j in range(9)]
        for a, b in zip(pts, pts[1:]):
            m.add(M.tube(a, b, 0.7, 6), 'red', 'rocker')
    m.add(M.ellipsoid(2.6, 2.8, 0.7, 10).translate(-0.5, 0, 10.1), 'red', 'saddle')
    return m


def model(index):
    """The picture model (world space before turning to the viewer)."""
    if index == 234:
        spec = dict(fight.GUARD, sword=(115.0, 20.0), shield=(50.0, 20.0))
        return fight.soldier_model(4, spec).translate(-fight.STAND_X, 0, 0).turn(40.0)
    if index == 235:
        return idle.frame(1762)
    if index == 236:
        w = L.porter(False)
        pose = P.Pose(kneel=0.55, lean=6.0, head_yaw=20.0, arm_r=K.arm(70.0, 10.0), arm_l=K.arm(70.0, 10.0))
        rider = K.worker(w, pose).translate(-0.5, 0.0, 9.2)
        horse = _rocking_horse().rotate('y', -6.0)
        return horse.extend(rider).turn(60.0)
    job = AVATARS[index - 239]
    return walk.model(L.job_walker(job), 0, iso.SE)


def picture(index, w, h):
    sp = common.ui_icon(model(index), size=max(w, h))
    while sp.width > w or sp.height > h:
        sp = common.ui_icon(model(index), size=max(sp.width, sp.height) - 2)
    return sp


def run(params, out):
    folder = os.path.join(out, IO)
    for i, t, w, h in params['entries']:
        picture(i, w, h).write(folder, i, t)
