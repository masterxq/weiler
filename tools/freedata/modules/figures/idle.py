# SPDX-License-Identifier: GPL-2.0-or-later
"""Porters passing the time (ROM_BOBS 1726-1773): little scenes of a porter waiting at his road.

nofCarrier::draw plays these frames in fixed orders (ANIMATIONS, 3 GF per frame) while a porter waits for a ware; the
game draws the walking shadow of step 0 under them. Own scenes of the toy world (the indices only keep the frame
counts and orders of the game):

    fat porter    1726-1730 stretching (played up and down), 1731-1737 eating an apple, 1738-1744 juggling three
                  balls and a bow, 1766-1769 patting the belly (starts and ends with 1726)
    thin porter   1745-1751 bouncing a ball (1750 throws it high), 1752-1758 waving (also played as yawning),
                  1759-1765 reading a little book, 1770-1773 playing the whistle (starts and ends with 1752)

The porter faces the viewer, turned a little to the right like the job icons.
"""

import math

from freedata import iso, mesh as M, puppet as P, render

from . import looks as L

YAW = 75.0
LIGHT = iso.LIGHT_SYMMETRIC
FIRST, LAST = 1726, 1773


def _ball(r, material):
    return M.Model().add(P.ball(r, 10), material, 'ball')


def apple():
    m = _ball(1.15, 'red')
    m.add(M.tube((0, 0, 1.0), (0.2, 0, 1.7), 0.18, 4), 'nut', 'stalk', thin=True)
    m.add(P.ball(0.45, 6).scale(1.4, 0.6, 0.6).translate(0.6, 0, 1.6), 'green', 'leaf', edge=False)
    return m


def book(open_):
    m = M.Model()
    if open_:
        for s in (-1.0, 1.0):
            m.add(M.box(0.5, 2.6, 3.4, bevel=0.1).rotate('x', s * 35).translate(0, s * 1.0, -1.7), 'blue', 'cover')
            m.add(M.box(0.7, 2.3, 3.0, bevel=0.1).rotate('x', s * 35).translate(0.25, s * 0.95, -1.5), 'cream',
                  'pages', edge=False)
    else:
        m.add(M.box(1.2, 2.6, 3.4, bevel=0.2).translate(0, 0, -1.7), 'blue', 'cover')
    return m


def note():
    m = M.Model()
    m.add(P.ball(0.6, 6).scale(1.2, 1.0, 0.9), 'black', 'note', thin=True, shadow=False)
    m.add(M.tube((0.55, 0, 0), (0.55, 0, 2.2), 0.18, 4), 'black', 'note_stem', thin=True, shadow=False)
    m.add(M.tube((0.55, 0, 2.2), (1.3, 0, 1.6), 0.18, 4), 'black', 'note_flag', thin=True, shadow=False)
    return m


def _hand(look, arm, side):
    return P.hand_frame(look, arm, side)[1]


def _mid(a, b):
    return (a + b) / 2.0


def arm(pitch=8.0, out=10.0):
    """Arm swung `out` degrees away from the body (Arm.spread turns raised arms inwards, so its sign flips above
    the horizontal)."""
    return P.Arm(pitch=pitch, spread=out if pitch <= 90.0 else -out)


def frame(index):
    """Model of one idle frame (body space turned to the viewer)."""
    k = index
    fat = k <= 1744 or 1766 <= k <= 1769
    look = L.porter(fat).look
    A = arm
    pose = P.Pose()
    items = M.Model()
    hz = look.height - 0.4
    head_c = hz + look.head_r
    if k == 1726 or k == 1752:
        pass
    elif 1727 <= k <= 1730:                                   # stretching
        t = (k - 1726) / 4.0
        a = A(10 + 160 * t, 12 + 25 * t)
        pose = P.Pose(arm_l=a, arm_r=a, head=-10 * t, squash=1.0 + 0.05 * t)
    elif 1731 <= k <= 1737:                                   # eating an apple
        arms = {1731: A(10, -5), 1732: A(45, 0), 1733: A(90, -12), 1734: A(130, -22), 1735: A(130, -22),
                1736: A(125, -22), 1737: A(130, -22)}
        ar = arms[k]
        pose = P.Pose(arm_r=ar, head={1735: 8, 1736: -3, 1737: 6}.get(k, 0))
        items.extend(apple().translate(*(_hand(look, ar, 'r') + (0.6, 0, 1.2))))
    elif 1738 <= k <= 1744:                                   # juggling
        if k <= 1740:
            ph = (k - 1738) / 3.0
            up = [A(60 + 40 * math.sin(2 * math.pi * (ph + o)), 25) for o in (0.0, 0.5)]
            pose = P.Pose(arm_l=up[0], arm_r=up[1], head=-8)
            for j, mat_ in enumerate(('red', 'yellow', 'blue')):
                a = 2 * math.pi * (ph + j / 3.0)
                items.add(P.ball(0.95, 8).translate(4.5, 4.2 * math.cos(a), head_c + 3.6 + 3.0 * math.sin(a)),
                          mat_, 'ball')
        else:
            n = k - 1741
            pose = {0: P.Pose(arm_l=A(140, 25), arm_r=A(140, 25), head=-10),
                    1: P.Pose(arm_l=A(100, 20), arm_r=A(120, 20), head=-5),
                    2: P.Pose(arm_l=A(75, 0), arm_r=A(75, 0)),
                    3: P.Pose(arm_l=A(60, 0), arm_r=A(60, 0), lean=18, head=15)}[n]
            balls = {0: [(4.0, -1.5, 22.0), (4.0, 1.5, 24.0), (4.0, 0.0, 26.5)],
                     1: [(4.0, 0.0, 20.0)],
                     2: [], 3: []}[n]
            for j, (x, y, z) in enumerate(balls):
                items.add(P.ball(0.95, 8).translate(x, y, z), ('red', 'yellow', 'blue')[j], 'ball')
            if n >= 1:
                hands = _mid(_hand(look, pose.arm_l, 'l'), _hand(look, pose.arm_r, 'r'))
                for j, mat_ in enumerate(('red', 'yellow', 'blue')[:3 if n >= 2 else 2]):
                    items.add(P.ball(0.95, 8).translate(hands[0] + 1.0, hands[1] + (j - 1) * 1.6, hands[2] + 0.6),
                              mat_, 'ball')
    elif 1766 <= k <= 1769:                                   # patting the belly
        ar = {1766: A(35, -15), 1767: A(55, -32), 1768: A(68, -24), 1769: A(52, -34)}[k]
        pose = P.Pose(arm_r=ar, arm_l=A(20, -10) if k >= 1767 else A(), head={1768: 6, 1769: -4}.get(k, 0))
    elif 1745 <= k <= 1751:                                   # bouncing a ball
        ar = {1745: A(75, 5), 1746: A(60, 5), 1747: A(55, 5), 1748: A(60, 5), 1749: A(75, 5), 1750: A(160, 15),
              1751: A(110, 10)}[k]
        pose = P.Pose(arm_r=ar, head={1750: -14, 1751: -8}.get(k, 4))
        hand = _hand(look, ar, 'r')
        z = {1745: hand[2] - 1.6, 1746: 4.0, 1747: 1.2, 1748: 4.0, 1749: hand[2] - 1.6, 1750: 30.0,
             1751: hand[2] + 1.8}[k]
        sq = 0.7 if k == 1747 else 1.0
        ball = M.Model().add(P.ball(1.5, 12).scale(1.0, 1.0, sq), 'red', 'ball')
        ball.add(M.lathe([(1.56, -0.4), (1.6, 0.0), (1.56, 0.4)], 12, caps=False).scale(1.0, 1.0, sq), 'cream',
                 'stripe', edge=False)
        items.extend(ball.translate(hand[0] + 0.8, hand[1], max(z, 1.5 * sq)))
    elif 1753 <= k <= 1758:                                   # waving
        sp = {1753: 20, 1754: 10, 1755: 45, 1756: 10, 1757: 45, 1758: 25}[k]
        pose = P.Pose(arm_r=A(120 if k == 1753 else 165, sp), head=-6, tilt=-4)
    elif 1759 <= k <= 1765:                                   # reading
        both = {1759: A(), 1760: A(40, 0), 1761: A(70, -8), 1762: A(70, -8), 1763: A(70, -8), 1764: A(70, -8),
                1765: A(70, -8)}[k]
        pose = P.Pose(arm_l=both, arm_r=A(95, 0) if k == 1764 else both,
                      head={1763: 14, 1764: 10, 1765: 16}.get(k, 0), head_yaw=-12 if k == 1765 else 0)
        if k >= 1761:
            pos = _mid(_hand(look, both, 'l'), _hand(look, both, 'r')) + (1.4, 0, 1.6)
            items.extend(book(k >= 1762).rotate('y', -35).translate(*pos))
    elif 1770 <= k <= 1773:                                   # whistle
        a = A(100, -18) if k >= 1771 else A(70, -8)
        pose = P.Pose(arm_l=a, arm_r=a, head={1772: -6, 1773: 2}.get(k, 0))
        if k >= 1771:
            mouth = (look.head_r * 0.9, 0.0, head_c - 0.3 * look.head_r)
            items.add(M.tube(mouth, (mouth[0] + 4.2, 0.0, mouth[2] - 2.6), 0.42, 6), 'birch', 'whistle', thin=True)
        if k == 1772:
            items.extend(note().translate(3.0, 3.5, head_c + 4.0))
        if k == 1773:
            items.extend(note().translate(2.4, -3.0, head_c + 5.8))
    else:
        raise ValueError(index)
    m = P.figure(look, pose)
    m.extend(P.posed(items, pose))
    return m.turn(YAW)


def sprite(index):
    return render.sprite(frame(index), light=LIGHT)
