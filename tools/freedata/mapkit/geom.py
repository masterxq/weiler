# SPDX-License-Identifier: GPL-2.0-or-later
"""Node grid of the S2 map format.

Node (x, y): row y, column x; odd rows are shifted right by half a node (MapBase::getNeighbour). The map wraps around
at all borders. Positions are given in "hex units": neighbouring nodes are 1 apart, rows sqrt(3)/2 apart, so circles
in this metric are circles in the game's node distance.

Each node owns two triangles (World::getTerrainsAround): t1 ("RSU", pointing up: the node, its SW and SE neighbour)
and t2 ("USD", pointing down: the node, its SE and E neighbour). The six triangles around a node are
t1(NW), t2(NW), t1(NE), t2(node), t1(node), t2(W).
"""

import math

import numpy as np

ROW = math.sqrt(3) / 2

# Directions in the order of RTTR's Direction enum
W, NW, NE, E, SE, SW = range(6)
DIRECTIONS = (W, NW, NE, E, SE, SW)


class Grid:
    def __init__(self, w, h):
        if w % 2 or h % 2:
            raise ValueError('map size must be even (%dx%d)' % (w, h))
        self.w, self.h = w, h
        y, x = np.mgrid[0:h, 0:w]
        self.x, self.y = x, y
        odd = (y & 1).astype(float)
        # Positions of nodes and triangle centres (hex units)
        self.node = (x + 0.5 * odd, y * ROW)
        self.t1 = (x + 0.5 * odd, (y + 2.0 / 3.0) * ROW)
        self.t2 = (x + 0.5 * odd + 0.5, (y + 1.0 / 3.0) * ROW)
        self.nb = [self._neighbour(d) for d in DIRECTIONS]

    def _neighbour(self, d):
        x, y = self.x, self.y
        even = (y & 1) == 0
        if d == W:
            nx, ny = x - 1, y
        elif d == E:
            nx, ny = x + 1, y
        elif d == NW:
            nx, ny = np.where(even, x - 1, x), y - 1
        elif d == NE:
            nx, ny = np.where(even, x, x + 1), y - 1
        elif d == SW:
            nx, ny = np.where(even, x - 1, x), y + 1
        else:  # SE
            nx, ny = np.where(even, x, x + 1), y + 1
        return ny % self.h, nx % self.w

    def neighbour(self, x, y, d):
        ny, nx = self.nb[d]
        return int(nx[y, x]), int(ny[y, x])

    def shift(self, a, d):
        """Value of the neighbour in direction d for every node."""
        ny, nx = self.nb[d]
        return a[ny, nx]

    def around(self, t1, t2):
        """The six triangle values around every node, shape (6, h, w)."""
        return np.stack([self.shift(t1, NW), self.shift(t2, NW), self.shift(t1, NE), t2, t1, self.shift(t2, W)])

    def dilate(self, mask):
        out = mask.copy()
        for d in DIRECTIONS:
            out |= self.shift(mask, d)
        return out

    def distance(self, sources, limit=None):
        """Node distance (steps over neighbours, wrap-around) to the nearest source node; unreachable = large."""
        big = 10 ** 6
        dist = np.full(sources.shape, big, dtype=np.int32)
        front = sources.copy()
        seen = sources.copy()
        d = 0
        while front.any():
            dist[front] = d
            d += 1
            if limit is not None and d > limit:
                break
            grown = self.dilate(front) & ~seen
            seen |= grown
            front = grown
        return dist

    def point_distance(self, x, y, limit=None):
        src = np.zeros((self.h, self.w), dtype=bool)
        src[y, x] = True
        return self.distance(src, limit)

    def neighbours2(self, x, y):
        """Nodes at distance 2 (12 of them), as in MapBase::getNeighbour2."""
        d1 = self.point_distance(x, y, 2)
        ys, xs = np.nonzero(d1 == 2)
        return list(zip(xs.tolist(), ys.tolist()))


def pos_of(x, y):
    """Position (hex units) of a node."""
    return x + 0.5 * (y & 1), y * ROW


class Symmetry:
    """Symmetry of a map: 'none', 'mirror2x' (left/right), 'mirror2y' (top/bottom), 'mirror4' (both) or 'rotate2'
    (half turn around the centre).

    Fields are evaluated at folded positions (the quarter or half x <= cx, y <= cy; for rotate2 the upper half), so a
    map description only has to describe that part. Mirroring a column keeps the node lattice when 2*cx is an
    integer; mirroring a row keeps it when the axis is a row (even map height: the parity of the rows is kept); the
    half turn is both mirrors.
    """

    def __init__(self, kind, grid):
        self.kind = kind or 'none'
        if self.kind not in ('none', 'mirror2x', 'mirror2y', 'mirror4', 'rotate2'):
            raise ValueError('unknown symmetry %r' % kind)
        self.g = grid
        self.cx = grid.w / 2.0
        self.cy_row = grid.h // 2
        self.cy = self.cy_row * ROW
        self.fx = self.kind in ('mirror2x', 'mirror4')
        self.fy = self.kind in ('mirror2y', 'mirror4')
        self.rot = self.kind == 'rotate2'

    def count(self):
        """Number of mirror images of a general point."""
        return 2 if self.rot else (2 if self.fx else 1) * (2 if self.fy else 1)

    def fold(self, px, py):
        if self.rot:
            # Lower half (and the right half of the middle row) turned onto the upper half
            turn = (py > self.cy + 1e-9) | ((np.abs(py - self.cy) <= 1e-9) & (px > self.cx))
            return np.where(turn, 2 * self.cx - px, px), np.where(turn, 2 * self.cy - py, py)
        if self.fx:
            px = self.cx - np.abs(px - self.cx)
        if self.fy:
            py = self.cy - np.abs(py - self.cy)
        return px, py

    def mirror_x(self, x, y):
        """Node mirrored at the column axis."""
        u = x + 0.5 * (y & 1)
        u2 = 2 * self.cx - u
        return int(round(u2 - 0.5 * (y & 1))) % self.g.w, y

    def mirror_y(self, x, y):
        return x, (2 * self.cy_row - y) % self.g.h

    def images(self, x, y):
        """All mirror images of a node (the node first, no duplicates)."""
        pts = [(x, y)]
        if self.rot:
            pts.append(self.mirror_y(*self.mirror_x(x, y)))
        if self.fx:
            pts.append(self.mirror_x(x, y))
        if self.fy:
            pts += [self.mirror_y(px, py) for px, py in list(pts)]
        out = []
        for p in pts:
            if p not in out:
                out.append(p)
        return out

    def canonical(self):
        """Index map: for every node the smallest flat index of its mirror images (equal random numbers)."""
        g = self.g
        idx = (g.y * g.w + g.x).copy()
        if self.kind == 'none':
            return idx
        out = idx.copy()
        for y in range(g.h):
            for x in range(g.w):
                out[y, x] = min(py * g.w + px for px, py in self.images(x, y))
        return out
