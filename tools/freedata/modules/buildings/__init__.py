# SPDX-License-Identifier: GPL-2.0-or-later
"""Buildings, flags, boundary stones and ships (AP10): role groups building, flag, ship and bldanim.

    kit.py      house space, House (finished model + construction frame + open door), walls, roofs, towers, details
    houses.py   the 32 buildings of ROM_Z (250 + 5 * type + k: building, shadow, frame, frame shadow, door)
    props.py    small props (logs, barrels, crates, fences, tools, wheels, carts)
    extras.py   road flags, boundary stone, construction site, chimney smoke, mill sails, harbour fires, pigs,
                donkeys, catapult stone, military flags, HQ tent
    ships.py    BOOT_Z: ships in six directions (standing / sailing), construction stages, wares, pennant
    consts.py   the Roman values of the game the graphics have to match (doors, smoke, flags, work positions)

Only the Roman layout is drawn; VIK/AFR/JAP and the winter files are copies (roles.json), except the winter-only
entries of WROM_Z (mine doors 304/309/314/319, catapult frame shadow 333), which are drawn here.
"""

import os

from freedata import iso, render
from freedata.manifest import Job

from . import consts as C, extras, houses, ships

NAME = 'buildings'
PLACEHOLDER = False

ROM_Z = 'DATA/MBOB/ROM_Z.LST'
WROM_Z = 'DATA/MBOB/WROM_Z.LST'
MAP = 'DATA/MAP_0_Z.LST'
BOOT = 'DATA/BOOT_Z.LST'
MIS0 = 'DATA/MIS0BOBS.LST'

#: Winter-only entries: building type -> WROM_Z indices
WINTER = {C.GRANITE_MINE: [304], C.COAL_MINE: [309], C.IRON_MINE: [314], C.GOLD_MINE: [319], C.CATAPULT: [333]}


def plan(ctx):
    req = ctx.manifest.required
    jobs = []

    def job(name, entries, **params):
        keys = [(a, i) for a, i in entries if (a, i) in req]
        if not keys:
            return
        params['entries'] = [[a, i, req[(a, i)]['t']] for a, i in keys]
        jobs.append(Job(name, keys, dict(params, kind=name.split('_')[0])))

    for t in C.TYPES:
        entries = [(ROM_Z, 250 + 5 * t + k) for k in range(5)] + [(WROM_Z, i) for i in WINTER.get(t, [])]
        job('bld_%d' % t, entries, type=t)
    job('tent', [(MIS0, 6), (MIS0, 7)])
    job('flags', [(ROM_Z, 100 + 20 * k + f + s) for k in range(3) for f in range(8) for s in (0, 10)])
    job('site', [(ROM_Z, i) for i in (0, 1, 450, 451, 455, 456)])
    job('sails', [(ROM_Z, 250 + 5 * (42 + f) + k) for f in range(8) for k in (0, 1)])
    job('fire', [(ROM_Z, 500 + 5 * f) for f in range(8)] + [(MAP, 740 + f) for f in range(8)])
    job('smoke', [(MAP, i) for i in range(700, 732)])
    job('pigs', [(MAP, i) for i in range(2100, 2161)])
    job('donkeys', [(MAP, i) for i in range(2180, 2188)])
    job('military', [(MAP, i) for i in range(3100, 3106)] + [(MAP, i) for i in range(3150, 3170)])
    job('ship_standing', [(BOOT, 2 * d + k) for d in range(6) for k in (0, 1)], sailing=False)
    job('ship_sailing', [(BOOT, 12 + 2 * d + k) for d in range(6) for k in (0, 1)], sailing=True)
    job('shipsite', [(BOOT, i) for i in range(24, 30)])
    job('shipwares', [(BOOT, 30 + d) for d in range(6)] + [(BOOT, 40 + f) for f in range(6)])
    return jobs


class _Out:
    def __init__(self, params, out):
        self.out = out
        self.types = {(a, i): t for a, i, t in params['entries']}

    def wants(self, archive, index):
        return (archive, index) in self.types

    def put(self, archive, index, sprite):
        if self.wants(archive, index):
            sprite.write(os.path.join(self.out, archive), index, self.types[(archive, index)])

    def image(self, archive, index, model, **opts):
        if self.wants(archive, index):
            self.put(archive, index, render.sprite(model, **opts))

    def shadow(self, archive, index, model):
        if self.wants(archive, index):
            self.put(archive, index, render.shadow(model))


def run(params, out):
    o = _Out(params, out)
    kind = params['kind']
    if kind == 'bld':
        _building(o, params['type'])
    elif kind == 'tent':
        m = extras.hq_tent()
        o.image(MIS0, 6, m)
        o.shadow(MIS0, 7, m)
    elif kind == 'flags':
        for k in range(3):
            for f in range(8):
                m = extras.road_flag(k, f)
                o.image(ROM_Z, 100 + 20 * k + f, m)
                o.shadow(ROM_Z, 110 + 20 * k + f, m)
    elif kind == 'site':
        m = extras.boundary_stone()
        o.image(ROM_Z, 0, m)
        o.shadow(ROM_Z, 1, m)
        m = extras.planning_sign()
        o.image(ROM_Z, 450, m)
        o.shadow(ROM_Z, 451, m)
        m = extras.foundation_stone()
        o.image(ROM_Z, 455, m)
        o.shadow(ROM_Z, 456, m)
    elif kind == 'sails':
        for f in range(8):
            m = extras.mill_sails(f)
            o.image(ROM_Z, 250 + 5 * (42 + f), m)
            o.shadow(ROM_Z, 251 + 5 * (42 + f), m)
    elif kind == 'fire':
        for f in range(8):
            o.image(ROM_Z, 500 + 5 * f, extras.harbor_lantern(f), outline=False)
            o.image(MAP, 740 + f, extras.flames(f, scale=1.0, n=3))
    elif kind == 'smoke':
        for t in range(1, 5):
            for f in range(8):
                i = 700 + 8 * (t - 1) + f
                if o.wants(MAP, i):
                    o.put(MAP, i, extras.as_shadow(render.sprite(extras.smoke(t, f), outline=False, inner=False)))
    elif kind == 'pigs':
        for f in range(12):
            o.image(MAP, 2100 + f, extras.pig(1.0, f, 0))
            for a in range(4):
                o.image(MAP, 2112 + 12 * a + f, extras.pig(0.55, f, a).turn(180.0 if a % 2 else 0.0))
        o.shadow(MAP, 2160, extras.pig(0.75, 0, 1))
    elif kind == 'donkeys':
        for f in range(8):
            o.image(MAP, 2180 + f, extras.donkey_head(f), light=iso.LIGHT_SYMMETRIC)
    elif kind == 'military':
        m = extras.stone_flying()
        o.image(MAP, 3100, m)
        o.shadow(MAP, 3101, m)
        for f in range(4):
            o.image(MAP, 3102 + f, extras.stone_impact(f))
        for d in range(3):
            for f in range(4):
                o.image(MAP, 3150 + 4 * d + f, extras.border_flag(d, f))
        for f in range(8):
            o.image(MAP, 3162 + f, extras.troop_pennant(f))
    elif kind == 'ship':
        base = 12 if params['sailing'] else 0
        for d in range(6):
            md = ships.ship(params['sailing'], d).turn(iso.DIR_YAW[d])
            o.image(BOOT, base + 2 * d, md)
            o.shadow(BOOT, base + 2 * d + 1, md)
    elif kind == 'shipsite':
        for k in range(3):
            m = ships.stage(k)
            o.image(BOOT, 24 + 2 * k, m)
            o.shadow(BOOT, 25 + 2 * k, m)
    elif kind == 'shipwares':
        w = ships.wares()
        for d in range(6):
            o.image(BOOT, 30 + d, w.turn(iso.DIR_YAW[d]))
        for f in range(6):
            o.image(BOOT, 40 + f, extras.troop_pennant(f * 8 // 6).scale(1.1))
    else:
        raise ValueError(kind)


def _building(o, t):
    h = houses.make(t)
    model = h.placed('model')
    first = 250 + 5 * t
    o.image(ROM_Z, first, model)
    o.shadow(ROM_Z, first + 1, model)
    if o.wants(ROM_Z, first + 2) or o.wants(ROM_Z, first + 3) or o.wants(WROM_Z, first + 3):
        frame = h.placed('frame')
        o.image(ROM_Z, first + 2, frame)
        o.shadow(ROM_Z, first + 3, frame)
        o.shadow(WROM_Z, first + 3, frame)
    if h.door_model.parts:
        door = h.placed('door')
        o.image(ROM_Z, first + 4, door, outline=False, inner=False)
        o.image(WROM_Z, first + 4, door, outline=False, inner=False)
