# SPDX-License-Identifier: GPL-2.0-or-later
"""Walking figures (AP12): role groups figure, carrier, donkey and boat.

    looks.py   who walks: coat, hat, tool or ware of every bob id (the figures of the job icons, modules/icons)
    walk.py    JOBS.BOB and CARRIER.BOB (shared bodies, overlays, links) and the walking shadows MAP_0_Z 900-947
    carts.py   pack donkeys MAP_0_Z 2000-2050 and ferry boats BOAT.LST 0-47, placed under the load offsets of the
               game
    idle.py    porters passing the time, ROM_BOBS 1726-1773

The people are the turned peg figures of freedata.puppet: a player coloured skirt (the BOB body), coat, arms, ball
head with a friendly face, hat and tool above it (the BOB overlay); walking is a hop per four animation steps with
swinging arms and a little rocking (puppet.WALK).
"""

import os

from freedata.manifest import Job

from . import carts, idle, walk

NAME = 'figures'
PLACEHOLDER = False
#: Modules whose models this one uses (their code is part of the job hashes, see build.py)
USES = ['icons', 'buildings']

MAP = 'DATA/MAP_0_Z.LST'
JOBS = 'DATA/BOBS/JOBS.BOB'
CARRIER = 'DATA/BOBS/CARRIER.BOB'
BOAT = 'DATA/BOBS/BOAT.LST'
ROM_BOBS = 'DATA/CBOB/ROM_BOBS.LST'
SHADOWS = range(900, 948)
DONKEY = range(2000, 2048)
DONKEY_SHADOWS = range(2048, 2051)


def plan(ctx):
    req = ctx.manifest.required
    jobs = []

    def job(name, keys, **params):
        keys = [k for k in keys if k in req]
        if not keys:
            return
        params['types'] = {'%s:%s' % k: req[k]['t'] for k in keys if k[1] is not None}
        jobs.append(Job(name, keys, dict(params, kind=name)))

    job('jobs_bob', [(JOBS, None)])
    job('carrier_bob', [(CARRIER, None)])
    job('shadows', [(MAP, i) for i in SHADOWS])
    job('donkey', [(MAP, i) for i in list(DONKEY) + list(DONKEY_SHADOWS)])
    job('boat', [(BOAT, i) for i in range(48)])
    job('idle', [(ROM_BOBS, i) for i in range(idle.FIRST, idle.LAST + 1)])
    return jobs


def run(params, out):
    kind = params['kind']
    types = params['types']

    def put(archive, index, sprite):
        key = '%s:%d' % (archive, index)
        if key in types:
            sprite.write(os.path.join(out, archive), index, types[key])

    if kind == 'jobs_bob':
        walk.jobs_bob(os.path.join(out, JOBS))
    elif kind == 'carrier_bob':
        walk.carrier_bob(os.path.join(out, CARRIER))
    elif kind == 'shadows':
        for d in range(6):
            for step in range(8):
                put(MAP, 900 + 8 * d + step, walk.shadow(d, step))
    elif kind == 'donkey':
        for d in range(6):
            for step in range(8):
                put(MAP, 2000 + 8 * d + step, carts.donkey_sprite(d, step))
        for axis in range(3):
            put(MAP, 2048 + axis, carts.donkey_shadow(axis))
    elif kind == 'boat':
        for d in range(6):
            for step in range(8):
                put(BOAT, 8 * d + step, carts.boat_sprite(d, step))
    elif kind == 'idle':
        for i in range(idle.FIRST, idle.LAST + 1):
            put(ROM_BOBS, i, idle.sprite(i))
    else:
        raise ValueError(kind)
