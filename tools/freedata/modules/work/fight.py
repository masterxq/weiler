# SPDX-License-Identifier: GPL-2.0-or-later
"""Fights (ROM_BOBS, group fight): toy soldiers of the five ranks attacking, defending, hit and falling.

noFighting draws both fighters at the fight node: the left fighter (dir 0) faces right, the right fighter (dir 1)
faces left; before the fight they walk 12 px apart, so the images show the left fighter standing at x = -12 and the
right one at x = +12 (mirrored images of the left fighter). The frame orders are the Roman tables of
gameData/MilitaryConsts.cpp FIGHT_ANIMATIONS (frames shared between sequences are drawn for their first use);
the other nations are copies (roles.json, table "fights"). The blow of the attacker lands on frame HIT_MOMENT (4,
the marshal 6); the defender blocks with the shield (variant 0, sound at frame 5), ducks (1) or hops back (2);
defending[0][0] is also the standing pose. Hit: the soldier flashes white (895-902). Dying (903-914, drawn 12 px
to the side, nation and rank independent): the toy soldier topples over and vanishes in a puff of dust.
"""

import math


import numpy as np

from freedata import material as mat, mesh as M, puppet as P

from ..figures import looks as L
from ..icons import people, wares as W
from . import kit as K
from .kit import arm

#: Feet of the left fighter (world x); the right fighter is its mirror image
STAND_X = -12.0
HIT_MOMENT = (4, 4, 4, 4, 6)

# Roman frame tables (gameData/MilitaryConsts.cpp), [rank][dir]
ATTACK = [[[364 + 8 * (5 * d + r) + k for k in range(8)] for d in range(2)] for r in range(5)]
DEFEND = [
    [[[670, 671, 672, 673, 674, 675, 676, 676], [677, 678, 679, 680, 681, 675, 682, 683],
      [684, 685, 686, 687, 688, 689, 690, 690]],
     [[784, 785, 786, 787, 788, 789, 790, 790], [791, 792, 793, 794, 795, 789, 796, 797],
      [795, 796, 797, 798, 799, 800, 801, 802]]],
    [[[691, 692, 693, 694, 695, 696, 697, 697], [698, 699, 700, 701, 702, 696, 703, 704],
      [705, 706, 707, 708, 709, 710, 711, 705]],
     [[805, 806, 807, 808, 809, 810, 811, 805], [812, 813, 814, 815, 816, 810, 817, 818],
      [819, 820, 821, 822, 823, 824, 825, 819]]],
    [[list(range(712, 720)), list(range(720, 728)), list(range(728, 736))],
     [list(range(826, 834)), list(range(834, 842)), [842, 843, 844, 845, 846, 847, 840, 841]]],
    [[list(range(736, 744)), list(range(744, 752)), list(range(752, 760))],
     [list(range(850, 858)), list(range(858, 866)), [864, 865, 866, 867, 868, 869, 870, 864]]],
    [[list(range(760, 768)), list(range(768, 776)), list(range(776, 784))],
     [list(range(871, 879)), list(range(879, 887)), list(range(887, 895))]],
]
#: HIT_SOLDIERS[Romans][rank] + dir (the marshal uses the veteran's frames)
HIT = {895 + 2 * r + d: (r, d) for r in range(4) for d in range(2)}
DYING = range(903, 915)

FLASH = mat.get('plaster').variant('flash', lo=0.55, hi=1.0, ambient=0.6, spec=0.3)


def _table():
    """{index: (kind, rank, dir, variant, step)} for the first use of every Roman fight frame."""
    out = {}
    for r in range(5):
        for d in range(2):
            for k, i in enumerate(ATTACK[r][d]):
                out.setdefault(i, ('attack', r, d, 0, k))
            for v in range(3):
                for k, i in enumerate(DEFEND[r][d][v]):
                    out.setdefault(i, ('defend', r, d, v, k))
    for i, (r, d) in HIT.items():
        out[i] = ('hit', r, d, 0, 0)
    for k, i in enumerate(DYING):
        out[i] = ('die', 2, 0, 0, k)
    return out


TABLE = _table()
INDICES = sorted(TABLE)


# Poses ----------------------------------------------------------------------------------------------------------------

def _sabre(wrist):
    """The sabre in hand space: grip in the hand, blade bent `wrist` degrees up from the arm (forward when the arm
    hangs forward, back when the arm is raised)."""
    return W.sword().translate(0.0, 0.0, -1.8).rotate('y', -wrist).scale(0.95)


def _shield(look, pose):
    """The shield on the left arm, turned half towards the viewer (a shield facing straight ahead is edge on in the
    side view of a fighter)."""
    h = K.hand(look, pose, 'l')
    n = np.array([1.0, 0.9, 0.0])
    x = np.array([n[1], -n[0], 0.0])
    return K.orient(W.shield(), (0.0, 0.0, 6.5), h + (1.0, 0.6, 0.0), (0.0, 0.0, 1.0), x, 0.75)


#: Guard: sabre raised in front, shield before the body
GUARD = dict(sword=(60.0, 70.0), shield=(55.0, 25.0), lean=0.0, step=0.0, bob=0, squash=1.0, kneel=0.0)


def _attack(rank, k):
    """Pose of attack frame k: the blow lands on HIT_MOMENT[rank] (the marshal feints first)."""
    if rank == 4:
        # the marshal: a feint and a big blow (hit at 6)
        keys = ((60, 70, 0, 0), (100, 80, -2, 0), (150, 60, -4, 0), (110, 40, 2, 1), (170, 70, -6, 2),
                (140, 50, 0, 3), (80, 0, 12, 4), (65, 40, 4, 1))
    elif rank in (2, 3):
        # thrust: draw back, lunge (hit at 4)
        keys = ((60, 70, 0, 0), (40, 60, -4, -1), (25, 70, -6, -1), (70, 80, 4, 2), (90, 90, 14, 4),
                (85, 85, 10, 3), (70, 75, 4, 1), (60, 70, 0, 0))
    else:
        # overhead chop (hit at 4)
        keys = ((60, 70, 0, 0), (110, 60, -2, 0), (160, 50, -5, 0), (170, 70, -6, 1), (85, 0, 12, 3),
                (60, -10, 8, 2), (60, 30, 3, 1), (60, 70, 0, 0))
    p, wr, lean, step = keys[k]
    shield = (70.0, 10.0) if rank == 1 and k in (3, 4) else GUARD['shield']
    return dict(GUARD, sword=(float(p), float(wr)), shield=shield, lean=float(lean), step=float(step))


def _defend(rank, v, k):
    if v == 0:      # shield block, the blow lands at 5
        sh = ((55, 25), (75, 15), (95, 5), (110, 0), (115, 0), (105, 0), (80, 10), (55, 25))[k]
        lean = (0, -1, -2, -3, -3, -7, -3, 0)[k]
        sw = (60, 70) if rank < 2 else ((60, 70), (70, 60), (80, 50), (90, 40), (95, 40), (90, 30), (70, 60),
                                        (60, 70))[k]
        return dict(GUARD, shield=sh, sword=sw, lean=float(lean), step=-1.0 if k == 5 else 0.0)
    if v == 1:      # duck under the blow
        kn = (0.0, 0.15, 0.35, 0.5, 0.55, 0.5, 0.3, 0.1)[k]
        return dict(GUARD, kneel=kn, lean=8.0 * kn / 0.55, shield=(90.0 - 30 * kn, 10.0), sword=(40.0, 80.0))
    # hop back
    bob = (0, 0, 3, 4, 2, 0, 0, 0)[k]
    step = (0.0, 0.0, -1.5, -3.0, -4.0, -4.0, -2.0, -0.5)[k]
    sq = (1.0, 0.92, 1.0, 1.0, 1.0, 0.92, 1.0, 1.0)[k]
    return dict(GUARD, bob=bob, step=step, squash=sq, lean=-4.0 if bob else 0.0, shield=(70.0, 15.0))


def soldier_model(rank, spec, flash=False, plume=True):
    w = L.soldier(rank)
    look = w.look if plume else K.replace_look(w.look, plume=None)
    sw_p, wrist = spec['sword']
    sh_p, sh_out = spec['shield']
    pose = P.Pose(lean=spec['lean'], kneel=spec['kneel'], squash=spec['squash'], head_yaw=35.0,
                  bob=P.px_to_units(spec['bob']), arm_r=arm(sw_p, -8), arm_l=arm(sh_p, -sh_out))
    items = _shield(look, pose)
    if rank >= 3:
        items.extend(people.epaulettes(K.body_look(look, pose), people.PLUMES[rank]))
    m = K.worker(w, pose, items, look=look, hand_items={'r': _sabre(wrist)},
                 plume_rank=rank if plume else None)
    if flash:
        m = K.recolor(m, lambda material: material if material == 'player' else FLASH)
    return m.translate(STAND_X + spec['step'], 0.0, 0.0)


def _dying(k):
    """The toy soldier topples over to the front (0-4), lies (5-6) and vanishes in a puff of dust (7-11)."""
    w = L.soldier(2)
    look = K.replace_look(w.look, plume=None)
    pose = P.Pose(arm_r=arm(20.0, 15.0), arm_l=arm(20.0, 15.0))
    m = K.worker(w, pose, look=look, plume_rank=None)
    fall = (8.0, 25.0, 50.0, 75.0, 90.0, 88.0, 90.0, 90.0, 90.0, 90.0, 90.0, 90.0)[k]
    r = 3.8
    # topple over the edge of the foot to the side (east on screen)
    m = m.translate(-r, 0, 0).rotate('y', fall).translate(r, 0, 0)
    out = M.Model()
    if k < 9:
        shrink = 1.0 if k < 7 else (0.75, 0.45)[k - 7]
        out.extend(m.scale(shrink, shrink, shrink))
    if k >= 6:
        t = (k - 6) / 5.0
        size = math.sin(math.pi * min(1.0, 0.25 + t)) * (1.0 - 0.5 * t)
        for j in range(7):
            a = 2 * math.pi * j / 7 + 0.4
            rr = 3.0 + 5.0 * t
            out.add(P.ball(1.4 + 2.4 * size, 8).translate(7.0 + rr * math.cos(a), rr * math.sin(a) * 0.7,
                                                           2.0 + 4.0 * t + 1.5 * (j % 2)), K.DUST, 'dust', edge=False)
    return out


def sprite(index):
    kind, r, d, v, k = TABLE[index]
    if kind == 'die':
        return K.sprite(_dying(k))
    if kind == 'attack':
        spec = _attack(r, k)
    elif kind == 'defend':
        spec = _defend(r, v, k)
    else:
        spec = dict(GUARD, lean=-6.0, step=-1.0)
    sp = K.sprite(soldier_model(r, spec, flash=kind == 'hit'))
    return sp.mirrored() if d == 1 else sp


