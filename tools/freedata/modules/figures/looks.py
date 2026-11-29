# SPDX-License-Identifier: GPL-2.0-or-later
"""Who walks: the look of every walking figure of JOBS.BOB (bob id -> Walker) and of the porters.

A walking figure is a two-piece peg figure (freedata.puppet): the lower piece ('skirt') is lacquered in the player
colour and shared by every job (the BOB body), the upper piece is the coat of the job with arms, head, hat and the
tool (the BOB overlay). Coats, hats and tools are those of the job icons (modules/icons/people.py), so a figure on the
road is the figure of its icon. A tool arm holds its tool steadily, the other (free) arms swing.

Workers bringing their product home (bob ids 54-92, getCarryID of the nof*.cpp) and porters (CARRIER.BOB) balance
the ware on top of the head: the ware is always in full view above the figure, whatever the direction (the arms of a
peg figure do not reach over its big head, so both swing). The ware is the model of the ware icon lying as it lies
at the flags (wares.ground).
"""

from dataclasses import dataclass, field, replace

from freedata import material as mat, mesh as M, puppet as P

from ..icons import people, wares as W

# bob ids of JOBS.BOB (roles.json: JOB_SPRITE_CONSTS, getCarryID)
HELPER = 0
SOLDIERS = (30, 31, 32, 33, 34)
SCOUT = 35
#: Nation specific ids: Vikings 36-41, Japanese 42-47, Africans 48-53 link to the Roman ones (30-35)
NATION_COPIES = {i: 30 + (i - 30) % 6 for i in range(36, 54)}
#: Ids that no code reads: they link to the porter
UNUSED = (1, 2, 19, 21, 27, 28, 29, 55, 72, 77)
#: Number of bob ids of JOBS.BOB
JOBS_IDS = 93
#: Number of bob ids of CARRIER.BOB (= GoodType 0..33)
CARRIER_IDS = 34

#: The coat of a porter and its fat colleague
PORTER_COAT = 'yellow'
PORTER_CAP = 'blue'
#: Hair colours, given out to the jobs in turn
HAIRS = ('nut', 'oak', 'black', 'straw', 'nut', 'oak')


@dataclass
class Walker:
    look: P.Look
    arm_l: P.Arm = field(default_factory=P.Arm)
    arm_r: P.Arm = field(default_factory=P.Arm)
    free: tuple = ('l', 'r')          # arms that swing
    items: object = None              # fn(look, arm_l, arm_r) -> Model in body space (things held in the hands)
    head: object = None               # fn(look) -> Model in body space that sits on the head (turns with it)
    carry: int = None                 # GoodType balanced on the head
    fat: bool = False
    plume_rank: int = None            # soldiers: the plume grows with the rank


def walker_look(coat, hat='none', hat_material='red', fat=False, hair='nut', belt='cream', **kw):
    """Two-piece figure: player coloured skirt with a dark foot ring, coat above a belt."""
    return P.Look(coat=coat, hat=hat, hat_material=hat_material, fat=fat, hair=hair, skirt='player', belt=belt,
                  foot='nut', sash=None, **kw)


# Arm poses
HANG = P.Arm(pitch=8.0, spread=10.0)
TOOL = P.Arm(pitch=40.0, spread=28.0)         # a tool held upright beside the body
FRONT = P.Arm(pitch=70.0, spread=4.0)         # both hands in front (carrying in the arms)
EYE = P.Arm(pitch=110.0, spread=10.0)         # spyglass at the eye


def _memo(item):
    """The model of an item builder, built once (models are never changed in place)."""
    cache = []

    def get():
        if not cache:
            cache.append(item())
        return cache[0]
    return get


def _hold(item, side, grip, roll=0.0, scale=1.0):
    """items function: a picture frame model held in one hand."""
    item = _memo(item)

    def build(look, arm_l, arm_r):
        return P.hold(item(), look, arm_r if side == 'r' else arm_l, side, grip, roll, scale)
    return build


def _both(*fns):
    def build(look, arm_l, arm_r):
        m = M.Model()
        for f in fns:
            m.extend(f(look, arm_l, arm_r))
        return m
    return build


def _in_front(item, offset, scale=1.0, turn=0.0):
    """items function: a model carried in both arms in front of the body (offset in body space)."""
    item = _memo(item)

    def build(look, arm_l, arm_r):
        m = item()
        if turn:
            m = m.rotate('z', turn)
        if scale != 1.0:
            m = m.scale(scale)
        return m.translate(*offset)
    return build


def oar():
    """Paddle of the boatwright (picture frame: handle along +z)."""
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 9.5), 0.5, 6), W.HANDLE, 'shaft', thin=True)
    m.add(M.box(2.6, 0.7, 5.0, bevel=0.3).translate(0, 0, 9.0), 'blue', 'blade')
    m.add(M.tube((0, 0, -0.6), (0, 0, 0.4), 0.8, 8), 'red', 'grip')
    return m


def crook():
    """Shepherd's crook of the donkey herd (picture frame)."""
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, 13.0), 0.5, 6), 'oak', 'staff', thin=True)
    pts = [(0.0, 13.0), (0.3, 14.4), (1.4, 15.2), (2.6, 14.8), (3.0, 13.6)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        m.add(M.tube((x0, 0, z0), (x1, 0, z1), 0.5, 6), 'oak', 'hook', thin=True)
    return m


def piglet():
    """A piglet carried in the arms (body space: facing the figure's right)."""
    from ..buildings import extras
    return extras.pig(0.62, 0, 1).rotate('z', 90)


def _coin():
    coin = M.Model().add(M.cylinder(3.2, 0.9, 18).rotate('y', 90).translate(0, 0, 3.2), W.COIN_M, 'coin')
    coin.add(M.cylinder(2.3, 1.1, 18).rotate('y', 90).translate(0.05, 0, 3.2), W.COIN_M.variant(lo=0.5), 'relief',
             edge=False)
    return coin


def _scout_items(look, arm_l, arm_r):
    z = look.height - 0.4 + look.head_r * 1.15
    return people.telescope().scale(1.15).rotate('y', 75).rotate('z', 55).translate(1.4, 1.2, z)


def soldier(rank):
    """Soldier of a rank (0 recruit .. 4 marshal): blue coat, black helmet, the plume colour of the rank (growing with
    the rank), sabre and shield; epaulettes in the plume colour from captain on."""
    lk = walker_look('blue', 'helmet', mat.get('black').variant('helmet', spec=0.6), belt='red', hair=None,
                     plume=people.PLUMES[rank])
    fns = [_hold(W.sword, 'r', (0, 0, 1.8), roll=-10.0, scale=1.0), _hold(W.shield, 'l', (0, 0, 6.0), scale=0.8)]
    if rank >= 3:
        fns.append(lambda look, arm_l, arm_r: people.epaulettes(look, people.PLUMES[rank]))
    return Walker(lk, P.Arm(pitch=55.0, spread=22.0), TOOL, (), _both(*fns), plume_rank=rank)


def job_walker(job):
    """Walker of a job (gameTypes/JobTypes.h numbers as in modules/icons/people.py)."""
    J = people
    hair = HAIRS[job % len(HAIRS)]
    if job == J.HELPER:
        return Walker(walker_look(PORTER_COAT, 'cap', PORTER_CAP, hair=hair))
    if job == J.WOODCUTTER:
        return Walker(walker_look('red', 'cap', 'green', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.axe, 'r', (0, 0, 3.0), roll=-15.0, scale=1.1))
    if job == J.FISHER:
        return Walker(walker_look('blue', 'brim', 'yellow', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.rod, 'r', (-4.4, 0, 1.0), roll=5.0, scale=1.1))
    if job == J.FORESTER:
        return Walker(walker_look('oak', 'brim', 'straw', hair=hair), FRONT, FRONT, (),
                      items=_in_front(people.sapling, (5.0, 0.0, 3.8), 1.2))
    if job == J.CARPENTER:
        return Walker(walker_look('orange', 'cap', 'yellow', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.saw, 'r', (0, 0, 1.6), roll=-35.0, scale=1.1))
    if job == J.STONEMASON:
        return Walker(walker_look('teal', 'cap', 'slate', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.hammer, 'r', (0, 0, 2.6), roll=-15.0, scale=1.0))
    if job == J.HUNTER:
        return Walker(walker_look('moss', 'brim', 'nut', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.bow, 'r', (-6.5, 0, 7.0), roll=-5.0, scale=1.2), head=people.feather)
    if job == J.FARMER:
        return Walker(walker_look('blue', 'brim', 'straw', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.scythe, 'r', (0.5, 0, 5.0), roll=10.0, scale=1.0))
    if job == J.MILLER:
        return Walker(walker_look('blue', 'cap', 'plaster', fat=True, hair=hair), FRONT, FRONT, (),
                      items=_in_front(lambda: W.flour().without('heap'), (5.4, 0.0, 2.6), 0.85, 90.0), fat=True)
    if job == J.BAKER:
        return Walker(walker_look('cream', fat=True, hair=hair), FRONT, FRONT, (),
                      items=_in_front(W.bread, (5.6, 0.0, 6.4), 0.8, 90.0), head=people.toque, fat=True)
    if job == J.BUTCHER:
        return Walker(walker_look(mat.get('red').variant('apron', lo=0.15, hi=0.9), 'cap', 'plaster', hair=hair),
                      arm_r=TOOL, free=('l',), items=_hold(W.cleaver, 'r', (0, 0, 2.0), roll=-10.0, scale=1.1))
    if job == J.MINER:
        return Walker(walker_look('orange', 'helmet', 'yellow', hair=None), arm_r=TOOL, free=('l',),
                      items=_hold(W.pickaxe, 'r', (0, 0, 2.6), roll=-10.0, scale=1.1), head=people.miner_lamp)
    if job == J.BREWER:
        return Walker(walker_look('cream', 'cap', 'red', fat=True, hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.beer, 'r', (0, 0, 3.0), scale=1.0), fat=True)
    if job == J.PIGBREEDER:
        return Walker(walker_look('green', 'brim', 'oak', hair=hair), FRONT, FRONT, (),
                      items=_in_front(piglet, (5.0, 0.0, 4.2)))
    if job == J.DONKEYBREEDER:
        return Walker(walker_look('oak', 'brim', 'green', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(crook, 'r', (0, 0, 4.0), roll=-5.0, scale=1.0))
    if job == J.IRONFOUNDER:
        return Walker(walker_look('slate', 'cap', 'black', hair=hair), FRONT, FRONT, (),
                      items=_in_front(W.crucible, (5.4, 0.0, 3.4), 0.8))
    if job == J.MINTER:
        return Walker(walker_look('plum', 'cone', 'yellow', hair=hair), FRONT, FRONT, (),
                      items=_in_front(_coin, (4.8, 0.0, 3.4)))
    if job == J.METALWORKER:
        return Walker(walker_look('blue', 'cap', 'yellow', hair=hair), TOOL, TOOL, (),
                      items=_both(_hold(W.tongs, 'r', (0, 0, 2.6), roll=-10.0, scale=0.95),
                                  _hold(W.hammer, 'l', (0, 0, 2.6), roll=10.0, scale=0.85)))
    if job == J.ARMORER:
        return Walker(walker_look(mat.get('nut').variant('leather', lo=0.3, hi=1.0), 'cap', 'red', fat=True,
                                  hair=hair), TOOL, TOOL, (),
                      items=_both(_hold(W.sword, 'r', (0, 0, 1.8), roll=-10.0, scale=1.0),
                                  _hold(W.hammer, 'l', (0, 0, 2.6), roll=10.0, scale=0.85)), fat=True)
    if job == J.BUILDER:
        return Walker(walker_look('orange', 'cap', 'red', hair=hair), TOOL, TOOL, (),
                      items=_both(_hold(W.hammer, 'r', (0, 0, 2.6), roll=-10.0, scale=0.95),
                                  _hold(people.plank, 'l', (0, 0, 7.0), roll=-12.0)))
    if job == J.PLANER:
        return Walker(walker_look('yellow', 'cap', 'green', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(W.shovel, 'r', (0, 0, 9.0), roll=-5.0, scale=1.05))
    if job in J.SOLDIERS:
        return soldier(J.SOLDIERS.index(job))
    if job == J.GEOLOGIST:
        return Walker(walker_look('sand', 'brim', 'oak', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(people.geo_sign, 'r', (0, 0, 4.0), roll=-5.0, scale=1.0))
    if job == J.SHIPWRIGHT:
        return Walker(walker_look('blue', 'cap', 'red', hair=hair), arm_r=TOOL, free=('l',),
                      items=_hold(oar, 'r', (0, 0, 3.0), roll=-8.0, scale=1.0))
    if job == J.SCOUT:
        return Walker(walker_look('green', 'cone', 'green', hair=hair), arm_r=EYE, free=('l',), items=_scout_items)
    raise ValueError(job)


def carrying(job, ware, fat=None):
    """A worker of `job` bringing `ware` home: his look, both arms swinging, the ware on the head."""
    base = job_walker(job)
    look = base.look if fat is None else replace(base.look, fat=fat)
    return Walker(look, head=base.head, carry=ware, fat=look.fat, plume_rank=base.plume_rank)


#: bob id -> job of JOB_SPRITE_CONSTS (Romans; soldiers and scout)
JOB_IDS = {
    3: people.BREWER, 4: people.ARMORER, 5: people.WOODCUTTER, 6: people.CARPENTER, 7: people.STONEMASON,
    8: people.FORESTER, 9: people.MINTER, 10: people.MINER, 11: people.IRONFOUNDER, 12: people.FISHER,
    13: people.FARMER, 14: people.PIGBREEDER, 15: people.BUTCHER, 16: people.MILLER, 17: people.BAKER,
    18: people.METALWORKER, 20: people.HUNTER, 22: people.PLANER, 23: people.BUILDER, 24: people.DONKEYBREEDER,
    25: people.SHIPWRIGHT, 26: people.GEOLOGIST, 30: people.PRIVATE, 31: people.PRIVATE_FC, 32: people.SERGEANT,
    33: people.OFFICER, 34: people.GENERAL, 35: people.SCOUT,
}
#: bob id -> (job, carried ware) of getCarryID
CARRY_IDS = {
    54: (people.BREWER, W.BEER), 56: (people.ARMORER, W.SWORD), 57: (people.ARMORER, W.SHIELD_ROMANS),
    58: (people.ARMORER, W.SHIELD_JAPANESE), 59: (people.ARMORER, W.SHIELD_VIKINGS),
    60: (people.ARMORER, W.SHIELD_AFRICANS), 61: (people.WOODCUTTER, W.WOOD), 62: (people.CARPENTER, W.BOARDS),
    63: (people.STONEMASON, W.STONES), 64: (people.MINTER, W.COINS), 65: (people.MINER, W.GOLD),
    66: (people.MINER, W.IRONORE), 67: (people.MINER, W.COAL), 68: (people.MINER, W.STONES),
    69: (people.IRONFOUNDER, W.IRON), 70: (people.FISHER, W.FISH), 71: (people.FARMER, W.GRAIN),
    73: (people.PIGBREEDER, W.HAM), 74: (people.BUTCHER, W.MEAT), 75: (people.MILLER, W.FLOUR),
    76: (people.BAKER, W.BREAD), 78: (people.METALWORKER, W.TONGS), 79: (people.METALWORKER, W.HAMMER),
    80: (people.METALWORKER, W.AXE), 81: (people.METALWORKER, W.PICKAXE), 82: (people.METALWORKER, W.SHOVEL),
    83: (people.METALWORKER, W.CRUCIBLE), 84: (people.METALWORKER, W.ROD), 85: (people.METALWORKER, W.SCYTHE),
    86: (people.METALWORKER, W.BOW), 87: (people.METALWORKER, W.CLEAVER), 88: (people.METALWORKER, W.ROLLINGPIN),
    89: (people.HUNTER, W.MEAT), 90: (people.SHIPWRIGHT, W.BOAT), 91: (people.METALWORKER, W.SAW),
    92: (people.SHIPWRIGHT, W.BOARDS),
}


def walker(bob_id, fat=False):
    """Walker of a JOBS.BOB bob id that is drawn (not a link to another id)."""
    if bob_id == HELPER:
        w = job_walker(people.HELPER)
        return replace(w, look=replace(w.look, fat=fat), fat=fat)
    if bob_id in JOB_IDS:
        return job_walker(JOB_IDS[bob_id])
    if bob_id in CARRY_IDS:
        job, ware = CARRY_IDS[bob_id]
        return carrying(job, ware)
    raise ValueError('bob id %d is not drawn' % bob_id)


def drawn_ids():
    """bob ids with own overlays: [(bob id, fat variants)]."""
    out = [(HELPER, (False, True))]
    for i in sorted(list(JOB_IDS) + list(CARRY_IDS)):
        out.append((i, (walker(i).fat,)))
    return out


def link_source(bob_id):
    """The drawn bob id whose overlays a bob id uses."""
    if bob_id in NATION_COPIES:
        return NATION_COPIES[bob_id]
    if bob_id in UNUSED or bob_id >= JOBS_IDS:
        return HELPER
    return bob_id


def porter(fat):
    """The porter of CARRIER.BOB (the ware is added by the caller)."""
    return walker(HELPER, fat)
