# SPDX-License-Identifier: GPL-2.0-or-later
"""Approximate building quality and resources around the headquarters of a map (from its layers).

The building quality follows world/BQCalculator.h (terrain, altitude, trees, granite, the headquarters and its flag;
no roads, no territory borders). The exact numbers in the game: weiler-headless --map-report.
"""

import numpy as np

from . import geom, s2
from .geom import Grid, DIRECTIONS

NOTHING, FLAG, MINE, HUT, HOUSE, CASTLE, HARBOR = range(7)
BQ_NAMES = ['nothing', 'flag', 'mine', 'hut', 'house', 'castle', 'harbor']

_BQ_CODE = {s2.CASTLE: 3, s2.MINE: 2, s2.FLAG: 1, s2.NOTHING: 0, s2.DANGER: -1}


def terrain_bq(t):
    out = np.zeros(t.shape, dtype=np.int32)
    tt = t & s2.TERRAIN_MASK
    for name, (tid, _, bq, _) in s2.TERRAINS.items():
        out[tt == tid] = _BQ_CODE[bq]
    return out


def building_quality(g, layers, hqs):
    """BQ per node (codes above), as an untouched map with the headquarters placed."""
    z = layers['z']
    a = g.around(terrain_bq(layers['t1']), terrain_bq(layers['t2']))
    danger = (a == -1).any(axis=0)
    castle = (a == 3).all(axis=0)
    mine = (a == 2).all(axis=0)
    some = (a > 0).any(axis=0)
    bq = np.full(z.shape, NOTHING)
    bq[some] = FLAG
    bq[mine] = MINE
    bq[castle] = CASTLE
    bq[danger] = NOTHING
    # Altitude
    se = g.shift(z, geom.SE)
    c = bq == CASTLE
    steep1 = np.zeros(z.shape, dtype=bool)
    for d in DIRECTIONS:
        steep1 |= np.abs(g.shift(z, d) - z) > 3
    steep2 = np.zeros(z.shape, dtype=bool)
    ring2 = _ring2(g)
    for ny, nx in ring2:
        steep2 |= np.abs(z[ny, nx] - z) > 2
    bq[c & ((se > z + 1) | steep1)] = FLAG
    bq[c & ~((se > z + 1) | steep1) & steep2] = HUT
    bq[(bq == MINE) & (se > z + 3)] = FLAG
    # Objects: blocking node, granite -> flags around, trees -> huts around, castles need free extension nodes
    ot = layers['objtype']
    tree = np.isin(ot, [0xC4, 0xC5, 0xC6])
    granite = np.isin(ot, list(s2.OT_GRANITE))
    building = np.zeros(z.shape, dtype=bool)
    flag = np.zeros(z.shape, dtype=bool)
    for x, y in hqs:
        building[y, x] = True
        fx, fy = g.neighbour(x, y, geom.SE)
        flag[fy, fx] = True
    blocked = tree | granite | building | flag
    bq[blocked] = NOTHING
    nb_granite = np.zeros(z.shape, dtype=bool)
    nb_tree = np.zeros(z.shape, dtype=bool)
    nb_flag = np.zeros(z.shape, dtype=bool)
    for d in DIRECTIONS:
        nb_granite |= g.shift(granite, d)
        nb_tree |= g.shift(tree, d)
        nb_flag |= g.shift(flag, d)
    # Flag East or SW -> nothing
    bq[(g.shift(flag, geom.E) | g.shift(flag, geom.SW)) & (bq > FLAG)] = NOTHING
    bq[nb_granite & (bq > FLAG)] = FLAG
    bq[nb_tree & (bq > HUT)] = HUT
    ext = np.zeros(z.shape, dtype=bool)
    for d in (geom.W, geom.NW, geom.NE):
        ext |= g.shift(blocked, d)
    bq[(bq == CASTLE) & ext] = HOUSE
    nb2_building = np.zeros(z.shape, dtype=bool)
    for ny, nx in ring2:
        nb2_building |= building[ny, nx]
    bq[(bq == CASTLE) & nb2_building] = HOUSE
    # Flags next to flags are impossible
    bq[(bq == FLAG) & nb_flag] = NOTHING
    # The building's flag (SE) must be possible
    flag_ok = (a > 0).any(axis=0) & ~danger & ~blocked & ~nb_flag
    sef = g.shift(flag_ok, geom.SE) | g.shift(flag, geom.SE)
    bq[(bq > FLAG) & ~sef & ~nb_flag] = FLAG
    bq[(bq > FLAG) & ~sef & nb_flag] = NOTHING
    harbor = (layers['t1'] & s2.HARBOR_MASK) != 0
    bq[harbor & (bq == CASTLE)] = HARBOR
    return bq


def _ring2(g):
    """Index arrays of the 12 nodes at distance 2 (MapBase::getNeighbour2; the order does not matter)."""
    res = []
    for d1 in DIRECTIONS:
        ny1, nx1 = g.nb[d1]
        for d2 in DIRECTIONS:
            ny2, nx2 = g.nb[d2]
            ny, nx = ny2[ny1, nx1], nx2[ny1, nx1]
            same = lambda a, b: (ny == a).all() and (nx == b).all()
            if same(g.y, g.x) or any(same(*g.nb[d]) for d in DIRECTIONS) or any(same(a, b) for a, b in res):
                continue
            res.append((ny, nx))
    assert len(res) == 12
    return res


def report(meta, layers, radius=10, mine_radius=22):
    """Lines describing the resources around every headquarters."""
    g = Grid(meta['width'], meta['height'])
    hqs = [tuple(p) for p in meta['hqs']]
    bq = building_quality(g, layers, hqs)
    ot, oi, res, an = layers['objtype'], layers['objinfo'], layers['res'], layers['animal']
    lines = []
    rows = []
    for i, (x, y) in enumerate(hqs):
        d = g.point_distance(x, y, mine_radius + 1)
        terr = d <= 8
        near = d <= radius
        far = d <= mine_radius
        cnt = {n: int(((bq == k) & terr).sum()) for k, n in enumerate(BQ_NAMES)}
        trees = int((np.isin(ot, [0xC4, 0xC5, 0xC6]) & near).sum())
        gm = np.isin(ot, list(s2.OT_GRANITE)) & (d <= radius + 4)
        piles, granite = int(gm.sum()), int(oi[gm].sum())
        mine = {}
        for t, code in s2.R_MINE.items():
            m = (res > code) & (res < code + 8) & far
            mine[t] = int((res[m] - code).sum())
        fish = int(((res == s2.R_FISH) & (d <= radius + 6)).sum())
        animals = int(((an > 0) & (an != s2.ANIMALS['duck']) & (d <= radius + 6)).sum())
        mnt = np.nonzero(((res >= 0x41) & (res < 0x60)).ravel())[0]
        first_mine = int(d.ravel()[mnt].min()) if len(mnt) else -1
        row = dict(castle=cnt['castle'], house=cnt['house'], hut=cnt['hut'], mine=cnt['mine'], trees=trees,
                   piles=piles, stone=granite, fish=fish, animals=animals, first_mine=first_mine, **mine)
        rows.append(row)
        lines.append('  P%d (%d,%d): territory sites castle %d house %d hut %d mine %d | trees(r%d) %d | stones %d '
                     'piles (%d) | mountain(r%d) coal %d iron %d gold %d granite %d (nearest %d) | fish %d | animals %d'
                     % (i, x, y, cnt['castle'], cnt['house'], cnt['hut'], cnt['mine'], radius, trees, piles,
                        granite, mine_radius, mine['coal'], mine['iron'], mine['gold'], mine['granite'],
                        first_mine, fish, animals))
    # Whole map
    tot = {t: int(((res > c) & (res < c + 8)).sum()) for t, c in s2.R_MINE.items()}
    lines.append('  total: trees %d, stone piles %d, decoration %d, mountain nodes with coal %d iron %d gold %d '
                 'granite %d, fish %d, animals %d, harbors %d'
                 % (int(np.isin(ot, [0xC4, 0xC5, 0xC6]).sum()), int(np.isin(ot, list(s2.OT_GRANITE)).sum()),
                    int(np.isin(ot, [s2.OT_DECO, 0xC9]).sum()),
                    tot['coal'], tot['iron'], tot['gold'], tot['granite'], int((res == s2.R_FISH).sum()),
                    int((an > 0).sum()), len(meta.get('harbors', []))))
    return lines, rows, bq
