# SPDX-License-Identifier: GPL-2.0-or-later
"""Nature and map objects (AP9): trees, granite, grain, wild animals, signs, fire and decoration.

Role groups tree, stone, field, animal, deco, fire and sign of data/free/reference/roles.json (MAP_0_Z.LST without
figures, building animations and icons; MIS0-5BOBS.LST without the HQ tent). The models live in
    trees.py    the nine tree types (wind, growth, falling) and the stump
    ground.py   granite piles (toy building blocks) and grain fields
    animals.py  pull-along toy animals
    objects.py  geologist signs, production stopped sign, fire and smoke, environment objects, gate, skeletons and
                the mission objects
This file only plans the jobs (one per tree type, animal species or object family) and writes the entries with the
entry types of the inventory.
"""

import os

from freedata import iso, palette, render
from freedata.manifest import Job
from freedata.sprite import Sprite

from . import animals, ground, objects, trees

NAME = 'nature'
PLACEHOLDER = False

MAP = 'DATA/MAP_0_Z.LST'
MIS_ARCHIVES = ['DATA/MIS%dBOBS.LST' % k for k in range(6)]
#: Entries of the MIS archives that belong to other groups (HQ tent: AP10; the unused duplicate stays a placeholder)
MIS_SKIP = {('DATA/MIS0BOBS.LST', 6), ('DATA/MIS0BOBS.LST', 7), ('DATA/MIS5BOBS.LST', 6),
            ('DATA/MIS5BOBS.LST', 7)}


def plan(ctx):
    req = ctx.manifest.required
    jobs = []

    def job(name, archive, indices, **params):
        keys = [(archive, i) for i in indices if (archive, i) in req]
        if not keys:
            return
        params['archive'] = archive
        params['types'] = {str(i): req[(archive, i)]['t'] for _, i in keys}
        jobs.append(Job(name, keys, dict(params, kind=name.split('_')[0])))

    for t in range(9):
        idx = list(range(200 + 15 * t, 215 + 15 * t))
        job('tree_%s' % trees.NAMES[t], MAP, idx + [i + 150 for i in idx], tree=t)
    job('stump', MAP, [531, 631])
    for g in range(2):
        idx = list(range(516 + 6 * g, 522 + 6 * g))
        job('granite_%d' % g, MAP, idx + [i + 100 for i in idx], heap=g)
    job('grain', MAP, [532 + 5 * t + s + d for t in range(2) for s in range(5) for d in (0, 100)])
    for sp, (walk, shd, dead, dead_shd, steps) in animals.SPECIES.items():
        idx = list(range(walk, walk + 6 * steps)) + [i for i in (dead, dead_shd) if i]
        if shd:
            idx += [shd] if sp == 'duck' else list(range(shd, shd + 6))
        job('animal_%s' % sp, MAP, idx, species=sp)
    job('signs', MAP, [46] + list(range(680, 699)))
    job('fire_small', MAP, list(range(2500, 2508)) + [2524] + list(range(2530, 2538)), big=0)
    job('fire_big', MAP, list(range(2508, 2516)) + [2525] + list(range(2538, 2546)), big=1)
    env = sorted(objects.ENV)
    job('env', MAP, env + [i + 100 for i in env])
    job('gate', MAP, [560, 561, 660, 661])
    job('skeleton', MAP, [547, 548])
    for archive in MIS_ARCHIVES:
        idx = [i for (a, i) in objects.MIS if a == archive]
        idx = [i for i in idx + [i + 1 for i in idx] if (archive, i) not in MIS_SKIP]
        job('mis_%s' % archive.split('/')[-1][:4].lower(), archive, sorted(idx))
    return jobs


class _Out:
    """Writes entries of one job with the entry types of the inventory (only the planned indices)."""

    def __init__(self, params, out):
        self.folder = os.path.join(out, params['archive'])
        self.types = params['types']

    def wants(self, index):
        return str(index) in self.types

    def put(self, index, sprite):
        if self.wants(index):
            sprite.write(self.folder, index, self.types[str(index)])

    def image(self, index, model, **opts):
        if self.wants(index):
            self.put(index, render.sprite(model, **opts))

    def shadow(self, index, model):
        if self.wants(index):
            self.put(index, render.shadow(model))


def as_shadow(sprite):
    """Every drawn pixel of a sprite as a shadow pixel (smoke drawn by the game as a dark translucent area)."""
    px = sprite.pixels.copy()
    px[px != palette.TRANSPARENT] = palette.SHADOW
    return Sprite(px, sprite.nx, sprite.ny, 'shadow')


def run(params, out):
    o = _Out(params, out)
    kind = params['kind']
    if kind == 'tree':
        t = params['tree']
        for f in range(15):
            i = 200 + 15 * t + f
            if o.wants(i) or o.wants(i + 150):
                m = trees.frame_model(t, f)
                o.image(i, m)
                o.shadow(i + 150, m)
    elif kind == 'stump':
        m = trees.stump()
        o.image(531, m)
        o.shadow(631, m)
    elif kind == 'granite':
        g = params['heap']
        for s in range(6):
            m = ground.granite(g, s)
            o.image(516 + 6 * g + s, m)
            o.shadow(616 + 6 * g + s, m)
    elif kind == 'grain':
        for t in range(2):
            for s in range(5):  # 4 = harvested (stubble, noGrainfield::getHarvestMapLstID)
                m = ground.grain(t, s)
                o.image(532 + 5 * t + s, m)
                o.shadow(632 + 5 * t + s, m)
    elif kind == 'animal':
        _animal(o, params['species'])
    elif kind == 'signs':
        o.image(46, objects.stopped_sign())
        for base, what in objects.SIGN_BASES.items():
            for amount in range(3):
                o.image(base + amount, objects.sign(what, amount))
    elif kind == 'fire':
        big = params['big']
        for f in range(8):
            o.image(2500 + 8 * big + f, objects.fire(big, f))
            if o.wants(2530 + 8 * big + f):
                o.put(2530 + 8 * big + f, as_shadow(render.sprite(objects.smoke(big, f), outline=False,
                                                                  inner=False)))
        o.image(2524 + big, objects.debris(big))
    elif kind == 'env':
        for i in objects.ENV:
            m = objects.env_object(i)
            o.image(i, m)
            o.shadow(i + 100, m)
    elif kind == 'gate':
        for k in range(2):
            m = objects.gate(bool(k))
            o.image(560 + k, m)
            o.shadow(660 + k, m)
    elif kind == 'skeleton':
        o.image(547, objects.skeleton(False))
        o.image(548, objects.skeleton(True))
    elif kind == 'mis':
        for (archive, i), build in objects.MIS.items():
            if archive == params['archive']:
                m = build()
                o.image(i, m)
                o.shadow(i + 1, m)
    else:
        raise ValueError(kind)


def _animal(o, species):
    walk, shd, dead, dead_shd, steps = animals.SPECIES[species]
    for f, build in enumerate(animals.frames(species)):
        want_shadow = f == 0 and shd
        imgs = render.directions(lambda d: build().turn(iso.DIR_YAW[d]), with_shadow=bool(want_shadow))
        if want_shadow:
            imgs, shds = imgs
            if species == 'duck':
                o.put(shd, shds[iso.E])
            else:
                for d in range(6):
                    o.put(shd + d, shds[d])
        for d in range(6):
            o.put(walk + steps * d + f, imgs[d])
    if dead:
        m = animals.dead(species)
        o.image(dead, m, light=iso.LIGHT_SYMMETRIC)
        if dead_shd:
            o.shadow(dead_shd, m)
