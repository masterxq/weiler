# SPDX-License-Identifier: GPL-2.0-or-later
"""Map description (data/free/maps/*.json) -> layers of one map.

A description has global settings and a list of features; it yields one or more maps ("maps": campaign map, free
play variant), which differ in their headquarters only. The format is documented in data/free/maps/README.md.

Pipeline (all fields are evaluated at folded positions when the map is mirror symmetric, so random numbers and
shapes repeat exactly in every mirrored part):
 1. land field L (land > 0) and mountain field M (mountain > 0) at the triangle centres from the shapes
 2. terrain per triangle: water, mountain (variants, snow on high peaks), meadow (variants by noise), patches;
    a ring of mountain meadow around mountains, beach terrain at the coast
 3. harbor places searched near the requested points (rules of MapLoader/BQCalculator/World)
 4. altitude: base + low hills, coast ramp, mountains with ridges; flat plateaus at headquarters and harbors; slopes
    limited to 3 per step (mines, figures)
 5. objects (stone piles, trees), resources (mountain deposits as clusters, water, fish), animals
 6. decoration: environment objects without function (bushes, flowers, mushrooms, pebbles, reeds) by surroundings;
    drawn last, so the random numbers of steps 1-5 (and the maps of earlier versions) stay the same
"""

import math

import numpy as np

from . import geom, s2
from .geom import Grid, Symmetry, DIRECTIONS
from .noise import Noise

MAX_TITLE = 19


class MapError(Exception):
    pass


def _xy(feature, key='at'):
    x, y = feature[key]
    return geom.pos_of(int(x), int(y))


class Shape:
    """Shape of a feature: blob ("at", "radius" [rx, ry] or r, "angle") or band ("path" [[x, y], ...], "width").
    value(pos) is 1 in the centre (on the path), 0 at the edge, negative outside; "noise" bends the edge."""

    def __init__(self, f, noise, channel):
        self.f = f
        self.noise = noise
        self.channel = channel
        self.amp = float(f.get('noise', 0.2))
        self.scale = float(f.get('noise_scale', 9.0))
        if 'path' in f:
            self.path = [geom.pos_of(int(x), int(y)) for x, y in f['path']]
            self.width = float(f.get('width', 3))
            self.center = self.path[0]
            self.extent = self.width
        else:
            self.path = None
            self.center = _xy(f)
            r = f.get('radius', 5)
            self.rx, self.ry = (float(r), float(r)) if not isinstance(r, list) else (float(r[0]), float(r[1]))
            a = math.radians(float(f.get('angle', 0)))
            self.ca, self.sa = math.cos(a), math.sin(a)
            self.extent = max(self.rx, self.ry)

    def raw(self, pos):
        px, py = pos
        if self.path is None:
            dx = px - self.center[0]
            dy = py - self.center[1]
            u = (dx * self.ca + dy * self.sa) / self.rx
            v = (-dx * self.sa + dy * self.ca) / self.ry
            return 1.0 - np.sqrt(u * u + v * v)
        best = None
        for (ax, ay), (bx, by) in zip(self.path, self.path[1:] or self.path):
            vx, vy = bx - ax, by - ay
            ll = vx * vx + vy * vy
            t = np.clip(((px - ax) * vx + (py - ay) * vy) / ll, 0, 1) if ll > 0 else 0.0
            d = np.hypot(px - (ax + t * vx), py - (ay + t * vy))
            best = d if best is None else np.minimum(best, d)
        return 1.0 - best / self.width

    def value(self, pos):
        s = self.raw(pos)
        if self.amp:
            # fbm has a standard deviation of about 0.26: amp 0.2 moves the edge by about 13 % of the radius
            s = s + self.amp * 2.5 * self.noise.fbm(pos, self.scale, self.channel)
        return s


def _smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Generator:
    def __init__(self, spec, variant):
        self.spec = spec
        self.variant = variant
        size = int(spec['size'])
        self.g = Grid(size, size)
        self.sym = Symmetry(spec.get('symmetry'), self.g)
        self.seed = int(spec.get('seed', 1))
        self.noise = Noise(self.seed)
        self.t = spec.get('terrain', {})
        g = self.g
        self.pn = self.sym.fold(*g.node)
        self.p1 = self.sym.fold(*g.t1)
        self.p2 = self.sym.fold(*g.t2)
        canon = self.sym.canonical()
        self._rng = np.random.default_rng(self.seed + 7919)
        self._canon = canon
        self.features = []
        for i, f in enumerate(spec.get('features', [])):
            # "only": [map ids] restricts a feature to some of the maps of the description
            if 'only' in f and variant['id'] not in f['only']:
                continue
            self.features.append((f, Shape(f, self.noise, 8 + i)))
        self.hqs = self._hq_positions()
        self.log = []

    # -- helpers --------------------------------------------------------------------------------------------------

    def rand(self):
        """One uniform random number per node, equal for mirror images."""
        r = self._rng.random(self.g.w * self.g.h)
        return r[self._canon]

    def of_type(self, *types):
        return [(f, sh) for f, sh in self.features if f['type'] in types]

    def _hq_positions(self):
        hqs = [tuple(map(int, p)) for p in self.variant['hqs']]
        if self.variant.get('mirror_hqs'):
            out = []
            for x, y in hqs:
                for p in self.sym.images(x, y):
                    if p not in out:
                        out.append(p)
            hqs = out
        if not 1 <= len(hqs) <= 7:
            raise MapError('%s: 1-7 headquarters needed, got %d' % (self.variant['id'], len(hqs)))
        return hqs

    # -- 1./2. land, mountains, terrain ---------------------------------------------------------------------------

    def fields(self, pos, raw=None):
        land = np.full(pos[0].shape, -1.0)
        mountain = np.full(pos[0].shape, -1.0)
        mshapes = []
        for f, sh in self.features:
            t = f['type']
            if t == 'land':
                land = np.maximum(land, sh.value(pos))
            elif t == 'water':
                land = np.minimum(land, -sh.value(pos))
            elif t == 'mountain':
                v = sh.value(pos)
                mountain = np.maximum(mountain, v)
                mshapes.append(v)
        if raw is not None:
            # Open sea along the map border: the map wraps around, land must not touch the opposite side
            border = float(self.t.get('border', 3))
            px, py = raw
            edge = np.minimum(np.minimum(px, self.g.w - px), np.minimum(py, self.g.h * geom.ROW - py) / geom.ROW)
            land = np.where(edge < border, np.minimum(land, -1.0), land)
        return land, mountain, mshapes

    def terrain(self):
        g, n = self.g, self.noise
        tri = []
        for pos, raw in ((self.p1, g.t1), (self.p2, g.t2)):
            land, mountain, mvals = self.fields(pos, raw)
            water = land <= 0
            mount = (mountain > 0) & ~water
            # Meadow variants in patches
            a = n.fbm(pos, 7.0, 1)
            b = n.fbm(pos, 5.0, 2)
            c = n.fbm(pos, 11.0, 3)
            t = np.full(water.shape, s2.tid('meadow2'))
            t[a < -0.18] = s2.tid('meadow1')
            t[a > 0.22] = s2.tid('meadow3')
            t[b > float(self.t.get('flowers', 0.42))] = s2.tid('flowers')
            dry = float(self.t.get('dry', 0.62))
            t[c > dry] = s2.tid('savannah')
            patched = np.zeros(water.shape, dtype=bool)
            for f, sh in self.of_type('patch'):
                inside = (sh.value(pos) > 0) & ~mount & ~water
                t[inside] = s2.tid(f['terrain'])
                patched |= inside
            # Mountains: variants, snow on the highest parts of mountains that ask for it
            m = n.fbm(pos, 4.0, 4)
            mt = np.full(water.shape, s2.tid('mountain1'))
            mt[m > 0.1] = s2.tid('mountain2')
            mt[m < -0.25] = s2.tid('mountain3')
            mt[(m > -0.05) & (m < 0.0)] = s2.tid('mountain4')
            t[mount] = mt[mount]
            for (f, _), v in zip(self.of_type('mountain'), mvals):
                if 'snow' in f:
                    t[mount & (v > float(f['snow']))] = s2.tid('snow')
            t[water] = s2.tid('water')
            tri.append((t, patched))
        (t1, p1), (t2, p2) = tri
        # Rings: beach at the coast, mountain meadow at the foot of mountains (corners: t1 node/SW/SE, t2 node/SE/E)
        is_water = lambda a: np.isin(a, s2.WATER_IDS)
        is_mount = lambda a: np.isin(a, s2.MINE_IDS + s2.DANGER_IDS)
        touch_w = g.around(is_water(t1), is_water(t2)).any(axis=0)
        touch_m = g.around(is_mount(t1), is_mount(t2)).any(axis=0)

        def corners(a, which):
            if which == 1:
                return a | g.shift(a, geom.SW) | g.shift(a, geom.SE)
            return a | g.shift(a, geom.SE) | g.shift(a, geom.E)

        beach = self.t.get('beach', 'steppe')
        for which, t, patched in ((1, t1, p1), (2, t2, p2)):
            plain = ~is_water(t) & ~is_mount(t)
            if beach:
                t[plain & ~patched & corners(touch_w, which)] = s2.tid(beach)
            t[plain & corners(touch_m, which)] = s2.tid('mountainmeadow')
        self.t1, self.t2 = t1, t2

    def around(self, ids):
        return self.g.around(np.isin(self.t1, ids), np.isin(self.t2, ids))

    def masks(self):
        a_castle = self.around(s2.CASTLE_IDS)
        self.buildable = a_castle.all(axis=0)              # all six triangles buildable
        self.mineable = self.around(s2.MINE_IDS).all(axis=0)
        aw = self.around(s2.WATER_IDS)
        self.water_pt = aw.all(axis=0)                     # World::isWaterPoint (and sea point: only water here)
        self.touch_water = aw.any(axis=0)
        self.touch_mount = self.around(s2.MINE_IDS + s2.DANGER_IDS).any(axis=0)
        walk = s2.CASTLE_IDS + s2.MINE_IDS + s2.FLAG_IDS
        self.walkable = self.around(walk).any(axis=0) & ~self.around(s2.DANGER_IDS).any(axis=0)
        self.land_plain = self.around(s2.CASTLE_IDS + s2.FLAG_IDS).all(axis=0)

    # -- 3. seas and harbors ---------------------------------------------------------------------------------------

    def seas(self):
        """Label connected sea points; returns label array (0 = none) and sizes."""
        g = self.g
        label = np.zeros((g.h, g.w), dtype=np.int32)
        sizes = [0]
        todo = self.water_pt.copy()
        while todo.any():
            ys, xs = np.nonzero(todo)
            seed = np.zeros_like(todo)
            seed[ys[0], xs[0]] = True
            comp = seed
            while True:
                grown = g.dilate(comp) & self.water_pt
                if (grown == comp).all():
                    break
                comp = grown
            sizes.append(int(comp.sum()))
            label[comp] = len(sizes) - 1
            todo &= ~comp
        return label, sizes

    def harbors(self):
        g = self.g
        self.harbor_pts = []
        feats = self.of_type('harbor')
        if not feats:
            return
        label, sizes = self.seas()
        # Coastal point: not a water point, a neighbour is a sea point of a sea with more than 20 points
        big_sea = np.zeros_like(self.water_pt)
        for i, sz in enumerate(sizes):
            if i and sz > 20:
                big_sea |= label == i
        coastal = np.zeros_like(big_sea)
        for d in DIRECTIONS:
            coastal |= g.shift(big_sea, d)
        coastal &= ~self.water_pt
        ok = self.buildable.copy()
        harbor_coast = np.zeros_like(ok)
        for d in DIRECTIONS:
            if d != geom.NW:   # MapLoader skips the NW neighbour
                harbor_coast |= g.shift(coastal, d)
        ok &= harbor_coast
        # The flag (SE) needs a usable terrain around
        ok &= g.shift(self.walkable, geom.SE)
        hq_dist = g.distance(self._hq_mask(), 7)
        ok &= hq_dist > 6
        for f, _ in feats:
            fx, fy = map(int, f['at'])
            for (tx, ty) in self.sym.images(fx, fy):
                dist = g.point_distance(tx, ty, int(f.get('radius', 6)))
                cand = ok & (dist <= int(f.get('radius', 6)))
                for hx, hy in self.harbor_pts:
                    cand &= g.point_distance(hx, hy, 5) > 4
                if not cand.any():
                    raise MapError('%s: no harbor place within %s of (%d,%d) (%s)'
                                   % (self.variant['id'], f.get('radius', 6), tx, ty, f.get('name', '')))
                # Closest to the requested point, then deeper inland (more room for the harbor)
                score = dist.astype(float) * 10 - self.dist_water_cache()
                score[~cand] = np.inf
                y, x = np.unravel_index(int(np.argmin(score)), score.shape)
                self.harbor_pts.append((int(x), int(y)))
                self.log.append('harbor %s at (%d,%d)' % (f.get('name', ''), x, y))

    def dist_water_cache(self):
        if not hasattr(self, '_dw'):
            self._dw = self.g.distance(self.touch_water, 12).astype(float)
        return self._dw

    def _hq_mask(self):
        m = np.zeros((self.g.h, self.g.w), dtype=bool)
        for x, y in self.hqs:
            m[y, x] = True
        return m

    def check_hqs(self):
        """Headquarters need buildable land within 2 nodes and no water within 3 (room for the first buildings)."""
        g = self.g
        # Nodes that would be fine: all nodes within 2 buildable, no water within 3
        bad = ~self.buildable
        good = ~g.distance(bad, 3).__le__(2) & (g.distance(self.touch_water, 4) > 3)
        for i, (x, y) in enumerate(self.hqs):
            if good[y, x]:
                continue
            d = g.point_distance(x, y, 12)
            d = np.where(good, d, 10 ** 6)
            hint = ''
            if d.min() < 10 ** 6:
                ny, nx = np.unravel_index(int(np.argmin(d)), d.shape)
                hint = ', nearest good place (%d,%d)' % (nx, ny)
            raise MapError('%s: headquarters %d at (%d,%d) needs buildable land within 2 nodes and no water within 3%s'
                           % (self.variant['id'], i, x, y, hint))

    # -- 4. altitude ------------------------------------------------------------------------------------------------

    def altitude(self):
        g, n = self.g, self.noise
        base = float(self.t.get('base', 12))
        wl = float(self.t.get('water_level', 8))
        hills = float(self.t.get('hills', 3.0))
        h = base + hills * n.fbm(self.pn, float(self.t.get('hill_scale', 15.0)), 5, octaves=3)
        # Mountains: rise over the outer half of the shape, ridges on top
        hm = np.zeros_like(h)
        for i, (f, sh) in enumerate(self.of_type('mountain')):
            v = sh.value(self.pn)
            height = float(f.get('height', 20))
            ridge = 1.0 - np.abs(n.fbm(self.pn, float(f.get('ridge_scale', 6.0)), 20 + i, octaves=3))
            m = height * _smooth(v / 0.45) * (0.7 + 0.45 * ridge)
            hm = np.maximum(hm, np.where(v > -0.1, m, 0))
        h = h + hm
        # Coast: down to the water level near the water
        dw = g.distance(self.touch_water, 8).astype(float)
        ramp = float(self.t.get('coast_ramp', 3.0))
        k = np.clip(dw / ramp, 0, 1)
        h = (wl + 1) + (h - wl - 1) * k
        h[self.water_pt] = wl
        # Plateaus at headquarters and harbors
        for pts, flat, blend in ((self.hqs, 2, 6), (self.harbor_pts, 2, 4)):
            for x, y in pts:
                d = g.point_distance(x, y, blend).astype(float)
                target = round(float(h[y, x]))
                w = np.clip((d - flat) / (blend - flat), 0, 1)
                w[d > blend] = 1
                inner = d <= blend
                h[inner] = target + (h[inner] - target) * w[inner]
        h = np.rint(h)
        # Slopes: at most 3 per step (lower the higher node)
        for _ in range(64):
            lo = h.copy()
            for d in DIRECTIONS:
                lo = np.minimum(lo, g.shift(h, d))
            nh = np.minimum(h, lo + 3)
            if (nh == h).all():
                break
            h = nh
        self.z = np.clip(h, 0, 250).astype(np.int32)

    # -- 5. objects, resources, animals ----------------------------------------------------------------------------

    def objects(self):
        g, n = self.g, self.noise
        h, w = g.h, g.w
        self.objtype = np.zeros((h, w), dtype=np.int32)
        self.objinfo = np.zeros((h, w), dtype=np.int32)
        hq_d = g.distance(self._hq_mask(), 8)
        free = np.ones((h, w), dtype=bool)
        free &= hq_d > int(self.t.get('hq_clear', 4))
        hb = np.zeros((h, w), dtype=bool)
        for x, y in self.harbor_pts:
            hb[y, x] = True
        free &= g.distance(hb, 4) > 3
        for f, sh in self.of_type('clear'):
            free &= sh.value(self.pn) <= 0
        place = free & self.buildable
        # Stone piles: density field; a pile with four or more piles around is left out (passages stay open)
        dens = np.zeros((h, w))
        size_lo = np.ones((h, w))
        size_hi = np.ones((h, w)) * 6
        for f, sh in self.of_type('stones'):
            v = sh.value(self.pn)
            d = float(f.get('density', 0.7)) * _smooth(v / 0.3)
            take = d > dens
            dens = np.maximum(dens, d)
            lo, hi = f.get('size', [2, 6])
            size_lo[take] = lo
            size_hi[take] = hi
        r = self.rand()
        cand = place & (r < dens)
        around = sum(g.shift(cand, d).astype(np.int32) for d in DIRECTIONS)
        stones = cand & (around < 4)
        rs = self.rand()
        size = np.clip(np.floor(size_lo + rs * (size_hi - size_lo + 1)), 1, 6).astype(np.int32)
        kind = np.where(self.rand() < 0.5, s2.OT_GRANITE[0], s2.OT_GRANITE[1])
        self.objtype[stones] = kind[stones]
        self.objinfo[stones] = size[stones]
        # Trees: forests (density field, species per forest) plus scattered trees on open land
        tr = self.spec.get('trees', {})
        scatter = float(tr.get('scatter', 0.025))
        dens = scatter * np.clip(1.0 + 1.2 * n.fbm(self.pn, 6.0, 6), 0, 2)
        species = np.zeros((h, w), dtype=np.int32)
        default_mix = tr.get('species', {'oak': 3, 'birch': 2, 'pine': 2, 'cherry': 1})
        mixes = [default_mix]
        for f, sh in self.of_type('forest'):
            v = sh.value(self.pn)
            d = float(f.get('density', 0.7)) * _smooth(v / 0.25) * (0.85 + 0.3 * n.fbm(self.pn, 3.0, 7))
            d = np.minimum(d, 0.95)
            take = d > dens
            dens = np.maximum(dens, d)
            mixes.append(f.get('species', default_mix))
            species[take] = len(mixes) - 1
        # Firs on the mountain meadow
        mm = self.around([s2.tid('mountainmeadow')]).any(axis=0) & self.buildable
        dens[mm] = np.maximum(dens[mm], float(tr.get('mountain', 0.12)))
        firs = mm & (species == 0)
        trees = place & ~stones & (self.rand() < dens)
        rt = self.rand()
        rk = (self.rand() * 8).astype(np.int32)
        for mi, mix in enumerate(mixes):
            names = sorted(mix)
            weights = np.array([float(mix[k]) for k in names])
            cum = np.cumsum(weights / weights.sum())
            sel = trees & (species == mi)
            idx = np.searchsorted(cum, rt, side='right').clip(0, len(names) - 1)
            for j, name in enumerate(names):
                m = sel & (idx == j)
                tt = s2.TREES[name]
                self.objtype[m] = s2.TREE_CODES[tt][0]
                self.objinfo[m] = s2.TREE_CODES[tt][1] + rk[m]
        fm = trees & firs & (rt < 0.7)
        self.objtype[fm] = s2.TREE_CODES[8][0]
        self.objinfo[fm] = s2.TREE_CODES[8][1] + rk[fm]
        self.trees = trees
        self.stones = stones

    def resources(self):
        g = self.g
        h, w = g.h, g.w
        res = np.zeros((h, w), dtype=np.int32)
        mountains = self.of_type('mountain')
        if mountains:
            vals = np.stack([sh.value(self.pn) for _, sh in mountains])
            owner = np.argmax(vals, axis=0)
            r_empty = self.rand()
            r_amt = self.rand()
            for i, (f, sh) in enumerate(mountains):
                mine = self.mineable & (owner == i)
                share = f.get('resources', {'coal': 4, 'iron': 3, 'granite': 2, 'gold': 1})
                types = [t for t in sorted(share) if float(share[t]) > 0]
                if not mine.any() or not types:
                    continue
                rng = np.random.default_rng(self.seed * 31 + i)
                images = self.sym.count()
                area = mine.sum() / max(1, images)
                k = max(2 * len(types), int(round(area / float(f.get('cluster', 12)))))
                # Cluster centres in the (folded) shape, types in proportion to the shares
                seeds = []
                cx, cy = sh.center
                ext = sh.extent * 1.2 + 2
                tries = 0
                while len(seeds) < k and tries < 20000:
                    tries += 1
                    p = (np.array([cx + rng.uniform(-ext, ext)]), np.array([cy + rng.uniform(-ext, ext)]))
                    p = self.sym.fold(*p)
                    if sh.value(p)[0] > 0.05:
                        seeds.append((float(p[0][0]), float(p[1][0])))
                px, py = self.pn
                dist = np.stack([np.hypot(px - sx, py - sy) for sx, sy in seeds])
                near = np.argmin(dist, axis=0)
                dmin = np.min(dist, axis=0)
                # Types to the clusters so that the deposit areas follow the shares: the largest clusters first, each
                # to the type that misses most of its share
                total = sum(float(share[t]) for t in types)
                cells = [int((mine & (near == j)).sum()) for j in range(len(seeds))]
                target = {t: float(share[t]) / total * sum(cells) for t in types}
                got = {t: 0.0 for t in types}
                order = [None] * len(seeds)
                for j in sorted(range(len(seeds)), key=lambda j: (-cells[j], j)):
                    t = max(types, key=lambda t: (target[t] - got[t], -types.index(t)))
                    order[j] = t
                    got[t] += cells[j]
                rich = float(f.get('richness', 1.0))
                for j, t in enumerate(order):
                    m = mine & (near == j) & (r_empty >= float(f.get('empty', 0.08)))
                    amt = np.clip(np.rint((7.5 - dmin / 1.6) * rich - r_amt * 1.5), 2, 7).astype(np.int32)
                    res[m] = s2.R_MINE[t] + amt[m]
            for k, (f, sh) in enumerate(self.of_type('deposit')):
                m = self.mineable & (sh.value(self.pn) > 0)
                lo, hi = f.get('amount', [4, 7])
                # Own random numbers: adding a deposit changes nothing else of the map
                r = np.random.default_rng(self.seed * 97 + k).random(self.g.w * self.g.h)[self._canon]
                amt = np.clip(np.rint(lo + r * (hi - lo)), 1, 7).astype(np.int32)
                res[m] = s2.R_MINE[f['resource']] + amt[m]
        # Fish in the water near the coast; ground water under the plain land
        land_d = g.distance(~self.water_pt, 10)
        fish = self.water_pt & (land_d <= int(self.t.get('fish_range', 4)))
        res[fish] = s2.R_FISH
        plain = self.around(s2.CASTLE_IDS + s2.FLAG_IDS).all(axis=0) & ~self.touch_mount
        res[(res == 0) & plain] = s2.R_WATER
        self.res = res

    def animals(self):
        g = self.g
        h, w = g.h, g.w
        an = np.zeros((h, w), dtype=np.int32)
        cfg = self.spec.get('animals', {})
        dens = np.full((h, w), float(cfg.get('density', 0.01)))
        mixes = [cfg.get('species', {'rabbit': 3, 'deer': 3, 'stag': 2, 'fox': 1, 'sheep': 1})]
        which = np.zeros((h, w), dtype=np.int32)
        for f, sh in self.of_type('animals'):
            inside = sh.value(self.pn) > 0
            dens[inside] = float(f.get('density', 0.04))
            mixes.append(f.get('species', mixes[0]))
            which[inside] = len(mixes) - 1
        hq_d = g.distance(self._hq_mask(), 6)
        ok = self.land_plain & (hq_d > 5) & (self.objtype == 0)
        r = self.rand()
        rs = self.rand()
        put = ok & (r < dens)
        for mi, mix in enumerate(mixes):
            names = sorted(mix)
            weights = np.array([float(mix[k]) for k in names])
            cum = np.cumsum(weights / weights.sum())
            idx = np.searchsorted(cum, rs, side='right').clip(0, len(names) - 1)
            for j, name in enumerate(names):
                m = put & (which == mi) & (idx == j)
                an[m] = s2.ANIMALS[name]
        land_d = g.distance(~self.water_pt, 6)
        ducks = self.water_pt & (land_d <= 3) & (self.rand() < float(cfg.get('ducks', 0.015)))
        an[ducks] = s2.ANIMALS['duck']
        self.animal = an

    def decoration(self):
        """Environment objects (0xC8, s2.DECO) on free land: kind by surroundings, density from "deco"."""
        cfg = self.spec.get('deco', {})
        dens = float(cfg.get('density', 0.06))
        if dens <= 0:
            return
        g = self.g
        h, w = g.h, g.w
        hq_d = g.distance(self._hq_mask(), 4)
        hb = np.zeros((h, w), dtype=bool)
        for x, y in self.harbor_pts:
            hb[y, x] = True
        ok = (self.objtype == 0) & (hq_d > 2) & (g.distance(hb, 3) > 2) & self.land_plain
        near_tree = g.distance(self.trees, 3) <= 2
        near_water = g.distance(self.water_pt, 2) <= 1
        dry = self.around(s2.ids(lambda v: v[3] <= 30)).any(axis=0)
        rocky = self.around([s2.tid('mountainmeadow')] + s2.MINE_IDS).any(axis=0)
        zone = np.zeros((h, w), dtype=np.int32)  # 0 meadow, 1 forest edge, 2 dry, 3 rocky, 4 shore
        zone[near_tree] = 1
        zone[dry] = 2
        zone[rocky] = 3
        zone[near_water] = 4
        boost = np.array([1.0, 1.6, 0.8, 1.2, 1.4])[zone]
        r = self.rand()
        rk = self.rand()
        put = ok & (r < dens * boost)
        for z, mix in enumerate(s2.DECO_ZONES):
            names = sorted(mix)
            weights = np.array([float(mix[k]) for k in names])
            cum = np.cumsum(weights / weights.sum())
            idx = np.searchsorted(cum, rk, side='right').clip(0, len(names) - 1)
            for j, name in enumerate(names):
                m = put & (zone == z) & (idx == j)
                self.objtype[m] = s2.OT_DECO
                self.objinfo[m] = s2.DECO[name]
        self.deco = put

    # -- all ------------------------------------------------------------------------------------------------------

    def run(self):
        self.terrain()
        self.masks()
        self.check_hqs()
        self.harbors()
        self.altitude()
        self.objects()
        self.resources()
        self.animals()
        self.decoration()
        t1 = self.t1.copy()
        for x, y in self.harbor_pts:
            t1[y, x] |= s2.HARBOR_MASK
        title = self.variant['title']
        if len(title.encode('latin-1')) > MAX_TITLE:
            raise MapError('%s: title longer than %d characters' % (self.variant['id'], MAX_TITLE))
        meta = {
            'title': title,
            'author': self.spec.get('author', 'Weiler'),
            'width': self.g.w,
            'height': self.g.h,
            'gfxset': int(self.spec.get('gfxset', 0)),
            'players': len(self.hqs),
            'hqs': [list(p) for p in self.hqs],
            'harbors': [list(p) for p in self.harbor_pts],
            'labels': [[f['name']] + list(map(int, f['at'] if 'at' in f else f['path'][0]))
                       for f, _ in self.features if 'name' in f],
            'spec': self.spec.get('id', ''),
            'map': self.variant['id'],
        }
        layers = {'z': self.z, 't1': t1, 't2': self.t2, 'objtype': self.objtype, 'objinfo': self.objinfo,
                  'res': self.res, 'animal': self.animal}
        return meta, layers


def generate(spec, variant):
    return Generator(spec, variant).run()
