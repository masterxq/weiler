# SPDX-License-Identifier: GPL-2.0-or-later
"""Interface symbols (AP11): role groups icon, ware and job.

    common.py     camera facing poses, fitting to a pixel size, the light halo of the interface icons
    wares.py      one toy model per ware: icon (MAP_0_Z 2250 + ware), stack (2200 + ware), donkey load (2350 + ware)
    people.py     job icons (2300 + job): a peg figure with the mark of its trade, soldier ranks by plume colour
    buildings.py  building icons (ROM_ICON.LST): miniatures of the buildings of modules/buildings

The interface icons are larger than the originals (common.ICON_SIZE, BUILDING_ICON_SIZE; roles.json marks them
"box": "free"), stacks and donkey loads have the sizes of the originals (they are drawn into the map). The icons of the
other nations (VIK/AFR/JAP_ICON) and MAP_1/2_Z are copies (roles.json).
"""

import os

from freedata import iso
from freedata.manifest import Job
from freedata.sprite import Sprite

from . import buildings as B, common, people, wares as W

NAME = 'icons'
PLACEHOLDER = False
#: Modules whose models this one uses (their code is part of the job hashes, see build.py)
USES = ['buildings']

MAP = 'DATA/MAP_0_Z.LST'
ICON = 'DATA/MBOB/ROM_ICON.LST'
STACK, WARE_ICON, JOB_ICON, DONKEY = 2200, 2250, 2300, 2350

#: Size limits of the map sprites: (minimum, maximum) of the larger side relative to the original's box
STACK_RANGE = (11, 20)
DONKEY_RANGE = (7, 11)


def plan(ctx):
    req = ctx.manifest.required
    jobs = []

    def job(name, keys, **params):
        keys = [k for k in keys if k in req]
        if not keys:
            return
        params['entries'] = [[a, i, req[(a, i)]['t'], req[(a, i)].get('box')] for a, i in keys]
        jobs.append(Job(name, keys, dict(params, kind=name.split('_')[0])))

    per = 5
    for g in range(0, W.COUNT, per):
        gts = list(range(g, min(W.COUNT, g + per)))
        job('wares_%d' % g, [(MAP, base + gt) for gt in gts for base in (STACK, WARE_ICON, DONKEY)], wares=gts)
    per = 6
    for g in range(0, people.COUNT, per):
        js = list(range(g, min(people.COUNT, g + per)))
        job('jobs_%d' % g, [(MAP, JOB_ICON + j) for j in js], jobs=js)
    types = list(B.TYPES)
    for g in range(4):
        ts = types[g::4]
        job('buildings_%d' % g, [(ICON, t) for t in ts], types=ts)
    return jobs


class _Out:
    def __init__(self, params, out):
        self.out = out
        self.entries = {(a, i): (t, box) for a, i, t, box in params['entries']}

    def wants(self, archive, index):
        return (archive, index) in self.entries

    def box(self, archive, index):
        return self.entries[(archive, index)][1]

    def put(self, archive, index, sprite):
        if self.wants(archive, index):
            sprite.write(os.path.join(self.out, archive), index, self.entries[(archive, index)][0])


def _target(box, lo_hi):
    """Larger side of a map sprite: the original's larger side, clamped to a readable range."""
    lo, hi = lo_hi
    return max(lo, min(hi, max(box[2], box[3]) if box else hi))


def stack(gt, box):
    """Ware stack on the map (2200 + ware): the ware as it lies on the ground, game camera and sun, anchor in the
    middle (as the originals)."""
    return common.centered(common.fit(W.ground(gt), _target(box, STACK_RANGE), iso.SUN))


def donkey_load(gt, box):
    """Load of a donkey or boat (2350 + ware): small, anchored at the bottom like the originals (the anchor sits at
    the same relative x as in the original's box)."""
    sp = common.fit(W.ground(gt), _target(box, DONKEY_RANGE), iso.SUN).trimmed()
    rel = (-box[0] / float(box[2])) if box and box[2] else 0.5
    return Sprite(sp.pixels, int(round(rel * sp.width)), sp.height, sp.kind)


def run(params, out):
    o = _Out(params, out)
    kind = params['kind']
    if kind == 'wares':
        for gt in params['wares']:
            if o.wants(MAP, WARE_ICON + gt):
                o.put(MAP, WARE_ICON + gt, common.ui_icon(W.icon(gt)))
            if o.wants(MAP, STACK + gt):
                o.put(MAP, STACK + gt, stack(gt, o.box(MAP, STACK + gt)))
            if o.wants(MAP, DONKEY + gt):
                o.put(MAP, DONKEY + gt, donkey_load(gt, o.box(MAP, DONKEY + gt)))
    elif kind == 'jobs':
        for j in params['jobs']:
            if o.wants(MAP, JOB_ICON + j):
                o.put(MAP, JOB_ICON + j, common.ui_icon(people.icon(j)))
    elif kind == 'buildings':
        for t in params['types']:
            if o.wants(ICON, t):
                o.put(ICON, t, B.icon(t))
    else:
        raise ValueError(kind)

