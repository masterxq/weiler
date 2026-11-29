# SPDX-License-Identifier: GPL-2.0-or-later
"""Job icons (MAP_0_Z 2300 + Job): a turned peg figure (freedata.puppet) with the mark of its trade.

Every job is the same figure (body, ball head, arms) with its own coat, hat and the tool or ware of the trade in its
hands, so the set reads as one family; the tools are the ware models of wares.py (the Zange of the toolmaker is the
ware "Zange"). Soldiers differ only in the colour of the helmet plume (PLAN 2.5: recruit green, guard blue, veteran
red, captain silver, marshal gold); the plume grows with the rank. The pack donkey is the only job without figure.

The sash, the player colour of the figures on the map, is a fixed colour here: the icons are 'rle' bitmaps (the
interface draws them without player colour).
"""

import numpy as np

from freedata import material as mat, mesh as M, puppet as P

from ..buildings import extras
from . import wares as W
from .common import facing

# Job (gameTypes/JobTypes.h)
(HELPER, WOODCUTTER, FISHER, FORESTER, CARPENTER, STONEMASON, HUNTER, FARMER, MILLER, BAKER, BUTCHER, MINER, BREWER,
 PIGBREEDER, DONKEYBREEDER, IRONFOUNDER, MINTER, METALWORKER, ARMORER, BUILDER, PLANER, PRIVATE, PRIVATE_FC, SERGEANT,
 OFFICER, GENERAL, GEOLOGIST, SHIPWRIGHT, SCOUT, PACKDONKEY) = range(30)
#: Number of jobs with an icon in MAP_0_Z (BoatCarrier 30 has none; the interface skips it)
COUNT = 30
SOLDIERS = (PRIVATE, PRIVATE_FC, SERGEANT, OFFICER, GENERAL)
#: Plume colour per soldier rank (PLAN 2.5)
PLUMES = ('green', 'blue', 'red', mat.get('iron').variant('silver', lo=0.6, hi=1.0, spec=0.7), 'gold_metal')

#: Yaw of the figures: facing the viewer, turned a little to the right (the right hand comes to the screen left)
YAW = 75.0
SKIN = 'skin'


def _look(coat, hat='none', hat_material='red', sash='cream', **kw):
    return P.Look(coat=coat, hat=hat, hat_material=hat_material, sash=sash, **kw)


_head_top = P.head_top


#: An item model held in a hand (moved to freedata.puppet in AP12)
place = P.hold


def figure(look, arm_r=None, arm_l=None, items=(), extra=None):
    pose = P.Pose(arm_r=arm_r or P.Arm(), arm_l=arm_l or P.Arm())
    m = P.figure(look, pose)
    for it in items:
        m.extend(it)
    if extra is not None:
        m.extend(extra)
    return m


# Hats and small things that puppet.py does not have ---------------------------------------------------------------

def toque(look):
    """Tall white baker's hat."""
    z = _head_top(look) - 1.6
    m = M.Model()
    r = look.head_r
    m.add(M.lathe([(r * 0.95, 0.0), (r * 0.95, 1.6), (r * 1.25, 3.2), (r * 1.35, 5.2), (r * 1.0, 6.4), (0.0, 6.8)],
                  14), mat.get('plaster').variant('toque', lo=0.4), 'toque')
    return m.translate(0, 0, z)


def miner_lamp(look):
    z = _head_top(look) - 1.6
    m = M.Model()
    m.add(M.cylinder(1.0, 1.0, 10).rotate('y', 90).translate(look.head_r * 0.95, 0, z), 'yellow', 'lamp_case')
    m.add(M.disc(0.75, 10).rotate('y', 90).translate(look.head_r * 0.95 + 1.02, 0, z + 1.0),
          mat.get('cream').variant('lamp', lo=0.6, ambient=0.8), 'lamp', edge=False)
    return m


def feather(look, material='red'):
    z = _head_top(look)
    m = M.Model()
    m.add(M.sphere(1.0, 8).scale(0.5, 0.5, 2.6).rotate('x', -30).translate(-1.0, -look.head_r * 0.7, z - 1.2),
          material, 'feather')
    return m


def epaulettes(look, material):
    m = M.Model()
    for s in (-1.0, 1.0):
        sh = P.shoulder(look, 'r' if s > 0 else 'l')
        m.add(M.sphere(1.1, 8).scale(1.0, 1.0, 0.6).translate(sh[0], sh[1] * 0.9, sh[2] + 0.4), material, 'epaulette')
    return m


def sapling():
    m = M.Model()
    m.add(M.lathe([(1.6, 0.0), (2.2, 2.6), (2.4, 3.0)], 12), 'orange', 'pot')
    m.add(M.disc(2.2, 12).translate(0, 0, 2.7), mat.get('nut').variant('soil', lo=0.1, hi=0.5), 'soil', edge=False)
    m.add(M.tube((0, 0, 2.6), (0, 0, 6.0), 0.35, 6), 'oak', 'stem', thin=True)
    m.add(M.sphere(2.4, 10).translate(0, 0, 5.0), 'green', 'crown')
    return m


def crate():
    m = M.Model()
    m.add(M.box(6.4, 5.0, 4.6, bevel=0.5), mat.get('birch').variant('crate', lo=0.2), 'crate')
    for x in (-1.6, 1.6):
        m.add(M.box(0.8, 5.2, 4.8).translate(x, 0, -0.1), 'oak', 'slat', edge=False)
    return m


def geo_sign():
    """The geologist's sign post (the signs of AP9: post, board, coloured knob)."""
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 13.0), 0.45, 6), 'oak', 'post', thin=True)
    m.add(M.box(6.0, 0.8, 3.8, bevel=0.3).translate(0, 0.5, 8.4), 'cream', 'board')
    m.add(M.sphere(1.3, 10).translate(0, 1.2, 9.0), 'red', 'knob')
    return m


def telescope():
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 4.0), 0.9, 10), 'yellow', 'tube')
    m.add(M.tube((0, 0, 4.0), (0, 0, 7.6), 1.2, 10), 'nut', 'tube2')
    m.add(M.tube((0, 0, 7.6), (0, 0, 8.4), 1.35, 10), 'yellow', 'ring')
    return m


def plank():
    m = M.Model()
    m.add(M.box(1.2, 2.0, 14.0, bevel=0.2), W.PLANK, 'plank')
    return m


def small_donkey(scale=1.0):
    """Toy donkey (grey, on a board with wheels) with two packs: the pack donkey."""
    m = M.Model()
    body = extras.DONKEY
    m.add(M.box(13.0, 5.0, 0.9, bevel=0.3).translate(0, 0, 1.6), mat.get('oak').variant('board', lo=0.2), 'board')
    for x in (-4.6, 4.6):
        for y in (-2.9, 2.9):
            m.add(M.cylinder(1.5, 0.8, 10).rotate('x', 90).translate(x, y + (0.4 if y > 0 else -0.4), 1.5), 'red',
                  'wheel')
    for x in (-3.6, 3.6):
        for y in (-1.4, 1.4):
            m.add(M.cylinder(0.75, 3.0, 8).translate(x, y, 2.5), body, 'leg', edge=False)
    m.add(M.sphere(1.0, 12).scale(6.0, 3.0, 3.0).translate(0, 0, 4.4), body, 'body')
    head = M.Model()
    head.add(M.tube((0, 0, 0), (1.6, 0, 3.4), 1.5, 8), body, 'neck')
    head.add(M.sphere(1.0, 10).scale(2.6, 1.6, 1.7).rotate('y', 25).translate(2.8, 0, 3.2), body, 'head')
    head.add(M.sphere(1.0, 8).scale(1.3, 1.4, 1.2).translate(4.8, 0, 2.6), 'cream', 'muzzle')
    for s in (-1.0, 1.0):
        head.add(M.lathe([(0.7, 0.0), (0.5, 1.8), (0.0, 3.4)], 6).rotate('y', -15).rotate('x', s * 20)
                 .translate(1.8, s * 0.8, 5.6), body, 'ear')
        head.add(M.sphere(0.35, 5).translate(3.6, s * 1.2, 4.6), 'black', 'eye', edge=False, thin=True)
    m.extend(head.translate(5.4, 0, 6.0))
    m.add(M.tube((-6.0, 0, 7.0), (-7.4, 0, 4.4), 0.35, 5), body, 'tail', thin=True)
    # packs on both sides
    for s in (-1.0, 1.0):
        m.add(M.box(4.6, 2.0, 3.8, bevel=0.5).translate(-0.6, s * 3.6, 4.6), 'red' if s > 0 else 'yellow', 'pack')
    m.add(M.box(5.0, 7.0, 0.8, bevel=0.2).translate(-0.6, 0, 7.6), 'cream', 'blanket', edge=False)
    return m.scale(scale) if scale != 1.0 else m


# The jobs -----------------------------------------------------------------------------------------------------------

def job_model(job):
    """Model of a job icon (figure facing east; icon() turns it to the viewer). Tools are held out to the side so
    that they stand free of the body; carried things are held in front, beside the body."""
    up = P.Arm(pitch=45.0, spread=45.0)           # holding a tool upright beside the body
    up_l = P.Arm(pitch=45.0, spread=45.0)
    raised = P.Arm(pitch=125.0, spread=30.0)      # tool raised over the head
    low = P.Arm(pitch=15.0, spread=16.0)          # hanging a little forward
    both = P.Arm(pitch=70.0, spread=4.0)          # both hands forward (carrying)
    side = (3.6, 5.0)                             # where carried things are held: in front, to the right
    if job == HELPER:
        lk = _look('yellow', 'cap', 'blue')
        box = crate().scale(1.2).rotate('z', 90)
        return figure(lk, both, both, extra=box.translate(side[0], side[1] - 1.2, 3.6))
    if job == WOODCUTTER:
        lk = _look('red', 'cap', 'green')
        return figure(lk, up, low, [place(W.axe(), lk, up, 'r', (0, 0, 3.0), roll=-15.0, scale=1.1)])
    if job == FISHER:
        lk = _look('blue', 'brim', 'yellow')
        return figure(lk, up, low, [place(W.rod(), lk, up, 'r', (-4.4, 0, 1.0), roll=5.0, scale=1.1)])
    if job == FORESTER:
        lk = _look('oak', 'brim', 'straw')
        return figure(lk, both, both, extra=sapling().scale(1.3).translate(side[0], side[1] - 1.0, 3.4))
    if job == CARPENTER:
        lk = _look('orange', 'cap', 'yellow')
        return figure(lk, up, low, [place(W.saw(), lk, up, 'r', (0, 0, 1.6), roll=-35.0, scale=1.1)])
    if job == STONEMASON:
        lk = _look('teal', 'cap', 'slate')
        block = M.Model().add(M.box(6.0, 6.0, 5.6, bevel=0.6), W.BLOCK, 'block')
        return figure(lk, both, up_l, [place(W.hammer(), lk, up_l, 'l', (0, 0, 2.6), roll=15.0, scale=0.9)],
                      extra=block.translate(side[0], side[1], 4.0))
    if job == HUNTER:
        lk = _look('moss', 'brim', 'nut')
        return figure(lk, up, low, [place(W.bow(), lk, up, 'r', (-6.5, 0, 7.0), roll=-5.0, scale=1.3)],
                      extra=feather(lk))
    if job == FARMER:
        lk = _look('blue', 'brim', 'straw')
        return figure(lk, up, low, [place(W.scythe(), lk, up, 'r', (0.5, 0, 5.0), roll=-5.0, scale=1.1)])
    if job == MILLER:
        lk = _look('blue', 'cap', 'plaster')
        return figure(lk, both, both, extra=W.flour().without('heap').translate(side[0], side[1], 2.0))
    if job == BAKER:
        lk = _look('cream')
        return figure(lk, both, both, extra=M.Model().extend(toque(lk)).extend(
            W.bread().scale(0.8).rotate('z', 90).translate(side[0], side[1] - 1.0, 6.4)))
    if job == BUTCHER:
        lk = _look(mat.get('red').variant('apron', lo=0.15, hi=0.9), 'cap', 'plaster')
        return figure(lk, raised, low, [place(W.cleaver(), lk, raised, 'r', (0, 0, 2.0), roll=10.0, scale=1.1)])
    if job == MINER:
        lk = _look('orange', 'helmet', 'yellow')
        return figure(lk, up, low, [place(W.pickaxe(), lk, up, 'r', (0, 0, 2.6), roll=-10.0, scale=1.1)],
                      extra=miner_lamp(lk))
    if job == BREWER:
        lk = _look('cream', 'cap', 'red')
        return figure(lk, up, low, [place(W.beer(), lk, up, 'r', (0, 0, 3.0), scale=1.1)])
    if job == PIGBREEDER:
        lk = _look('green', 'brim', 'oak')
        pig = extras.pig(1.15, 0, 1).rotate('z', 90).translate(3.0, 6.2, 0.0)
        return figure(lk, low, low, extra=pig)
    if job == DONKEYBREEDER:
        lk = _look('oak', 'brim', 'green')
        don = small_donkey(0.75).rotate('z', 90).translate(3.0, 7.4, 0.0)
        return figure(lk, low, low, extra=don)
    if job == IRONFOUNDER:
        lk = _look('slate', 'cap', 'black')
        return figure(lk, both, both, extra=W.crucible().scale(0.9).translate(side[0], side[1] - 1.0, 3.6))
    if job == MINTER:
        lk = _look('plum', 'cone', 'yellow')
        coin = M.Model().add(M.cylinder(4.2, 1.0, 18).rotate('y', 90).translate(0, 0, 4.2), W.COIN_M, 'coin')
        coin.add(M.cylinder(3.0, 1.2, 18).rotate('y', 90).translate(0.05, 0, 4.2), W.COIN_M.variant(lo=0.5),
                 'relief', edge=False)
        return figure(lk, both, both, extra=coin.translate(side[0], side[1] - 1.0, 4.0))
    if job == METALWORKER:
        lk = _look('blue', 'cap', 'yellow')
        return figure(lk, up, up_l, [place(W.tongs(), lk, up, 'r', (0, 0, 2.6), roll=-10.0, scale=1.0),
                                     place(W.hammer(), lk, up_l, 'l', (0, 0, 2.6), roll=10.0, scale=0.9)])
    if job == ARMORER:
        lk = _look(mat.get('nut').variant('leather', lo=0.3, hi=1.0), 'cap', 'red')
        return figure(lk, up, raised, [place(W.sword(), lk, up, 'r', (0, 0, 1.8), roll=-10.0, scale=1.1),
                                       place(W.hammer(), lk, raised, 'l', (0, 0, 2.6), roll=-20.0, scale=0.9)])
    if job == BUILDER:
        lk = _look('orange', 'cap', 'red')
        return figure(lk, raised, both, [place(W.hammer(), lk, raised, 'r', (0, 0, 2.6), roll=20.0, scale=1.0),
                                         place(plank(), lk, both, 'l', (0, 0, 7.0), roll=-60.0)])
    if job == PLANER:
        lk = _look('yellow', 'cap', 'green')
        return figure(lk, up, low, [place(W.shovel(), lk, up, 'r', (0, 0, 9.0), roll=-5.0, scale=1.1)])
    if job in SOLDIERS:
        rank = SOLDIERS.index(job)
        lk = _look('blue', 'helmet', mat.get('black').variant('helmet', spec=0.6), sash='red',
                   plume=PLUMES[rank])
        extra = M.Model()
        if rank >= 3:
            extra.extend(epaulettes(lk, PLUMES[rank]))
        m = figure(lk, up, up_l, [place(W.sword(), lk, up, 'r', (0, 0, 1.8), roll=-10.0, scale=1.0),
                                  place(W.shield(), lk, up_l, 'l', (0, 0, 6.0), scale=0.8)], extra=extra)
        return _bigger_plume(m, rank)
    if job == GEOLOGIST:
        lk = _look('sand', 'brim', 'oak')
        return figure(lk, up, low, [place(geo_sign(), lk, up, 'r', (0, 0, 4.0), roll=-5.0, scale=1.1)])
    if job == SHIPWRIGHT:
        lk = _look('blue', 'cap', 'red')
        return figure(lk, both, both, extra=W.boat().scale(0.85).rotate('z', 90).translate(side[0], side[1], 3.0))
    if job == SCOUT:
        lk = _look('green', 'cone', 'green')
        a = P.Arm(pitch=110.0, spread=10.0)
        z = lk.height - 0.4 + lk.head_r * 1.15
        # the spyglass at the eye, pointing forward to the figure's right (to the screen left) and a little up
        tel = telescope().scale(1.25).rotate('y', 75).rotate('z', 55).translate(1.4, 1.2, z)
        return figure(lk, a, low, extra=tel)
    if job == PACKDONKEY:
        return small_donkey()
    raise ValueError(job)


def _bigger_plume(m, rank):
    """Scale the plume of a soldier up with the rank (1.75 .. 2.23) around its base."""
    out = M.Model()
    f = 1.75 + 0.12 * rank
    for p in m.parts:
        if p.name == 'plume':
            v = p.mesh.v
            base = np.array([v[:, 0].mean(), v[:, 1].mean(), v[:, 2].min()])
            mesh = p.mesh.translate(*(-base)).scale(f, f, f).translate(*base)
            out.add(mesh, p.material, p.name, edge=p.edge, shadow=p.shadow, thin=p.thin)
        else:
            out.parts.append(p)
    return out


def icon(job):
    """The job turned to the viewer (pack donkey: from the side, head to the right)."""
    m = job_model(job)
    if job == PACKDONKEY:
        return facing(m, yaw=-20.0, tilt=0.25)
    return facing(m.turn(YAW), tilt=0.2)

