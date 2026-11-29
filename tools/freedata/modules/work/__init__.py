# SPDX-License-Identifier: GPL-2.0-or-later
"""Work and fight animations (AP13): ROM_BOBS.LST, role groups work and fight.

    kit.py     the rig: walking figures of AP12 at work (forward/inverse kinematics of the arms, tools in the hands)
    field.py   feller, stonemason, gardener, farmer, angler, hunter, leveller, builder, boatwright, prospector
    crafts.py  the workers at their buildings (offsets[Romans] of figures/nof*.cpp): fizzmaker, weaponsmith, sawyer,
               coiner, hauer, smelter, swineherd, butcher, miller, baker, toolmaker, donkey herd, well
    fight.py   soldiers of the five ranks: attacking, defending, hit, dying (other nations: copy rule "fights")
    catapult   the catapult on the sling tower (modules/buildings/extras.catapult), 1775-1798

Every image is a whole scene (ROM_BOBS has no body/overlay split): figure, tool and the props of the work. The jobs
are cut per animation so that the build runs on all cores and a change recomputes only its part.
"""

import os

from freedata import iso, render
from freedata.manifest import Job

from ..buildings import extras
from . import crafts, field, fight

NAME = 'work'
PLACEHOLDER = False
#: Modules whose models this one uses (their code is part of the job hashes, see build.py)
USES = ['figures', 'icons', 'buildings', 'nature']

ROM_BOBS = 'DATA/CBOB/ROM_BOBS.LST'

#: Catapult (nofCatapultMan, nobUsual): 1775 + ImgDir empty (1776 = rest pose), 1781 + ImgDir loaded, 1787 / 1793 +
#: ImgDir after the shot (arm at the stop, swinging back)
CATAPULT = {1775: 'rest', 1781: 'loaded', 1787: 'shot', 1793: 'bounce'}
CATAPULT_SCALE = 1.25


def catapult_sprite(index):
    first = max(b for b in CATAPULT if b <= index)
    d = index - first
    m = extras.catapult(CATAPULT[first]).scale(CATAPULT_SCALE).turn(iso.DIR_YAW[d])
    return render.sprite(m)       # stands on the building: lit by the sun like it, never mirrored


def _groups():
    """[(job name, indices)]: one job per animation."""
    g = []

    def add(name, idx):
        g.append((name, sorted(idx)))
    f = set(field.INDICES)
    for name, lo, hi in (('feller', 24, 31), ('mason', 40, 47), ('gardener', 48, 83), ('sower', 132, 139),
                         ('reaper', 140, 147), ('angler_cast', 108, 131), ('hunter_east', 219, 231),
                         ('gutting', 232, 252), ('leveller', 253, 278), ('builder', 279, 290),
                         ('wright', 299, 313), ('prospector', 314, 329), ('builder_left', 353, 356),
                         ('cheer', 357, 363), ('angler_cast2', 1566, 1589), ('angler_wait', 1590, 1637),
                         ('angler_catch', 1638, 1685), ('hunter', 1686, 1725)):
        add(name, [i for i in range(lo, hi + 1) if i in f])
    c = set(crafts.INDICES)
    for name, lo, hi in (('brewer', 0, 15), ('smith', 16, 23), ('sawyer', 32, 39), ('coiner', 84, 91),
                         ('hauer', 92, 99), ('founder', 100, 107), ('swineherd', 148, 159), ('butcher', 160, 165),
                         ('miller', 166, 181), ('baker', 182, 189), ('toolmaker', 190, 212), ('donkeyherd', 291, 298),
                         ('well', 330, 352), ('hauer_nations', 1799, 1802)):
        add(name, [i for i in range(lo, hi + 1) if i in c])
    for r in range(5):
        idx = {i for i, (kind, rank, *_rest) in fight.TABLE.items() if kind in ('attack', 'defend') and rank == r}
        add('fight_%d' % r, idx)
    add('fight_hit', [i for i, v in fight.TABLE.items() if v[0] in ('hit', 'die')])
    add('catapult', range(1775, 1799))
    return g


def plan(ctx):
    req = ctx.manifest.required
    jobs = []
    seen = set()
    for name, idx in _groups():
        keys = [(ROM_BOBS, i) for i in idx if (ROM_BOBS, i) in req]
        dup = seen & set(keys)
        if dup:
            raise ValueError('work: %s claimed twice' % sorted(dup))
        seen |= set(keys)
        if keys:
            types = {str(i): req[k]['t'] for k in keys for i in (k[1],)}
            jobs.append(Job('work_' + name, keys, {'indices': [k[1] for k in keys], 'types': types}))
    return jobs


def sprite(index):
    """The image of a ROM_BOBS index drawn by this module."""
    if 1775 <= index <= 1798:
        return catapult_sprite(index)
    if index in fight.TABLE:
        return fight.sprite(index)
    if index in crafts.INDICES:
        return crafts.sprite(index)
    return field.sprite(index)


def run(params, out):
    folder = os.path.join(out, ROM_BOBS)
    for i in params['indices']:
        sprite(i).write(folder, i, params['types'][str(i)])
