# SPDX-License-Identifier: GPL-2.0-or-later
"""Terrain atlas toolkit (AP8): seamless terrain tiles, terrain edges and roads for the 256x256 LBM atlas.

How the game maps the atlas (src/app/gfx/TerrainLayer.cpp, TerrainDesc::getRSUTriangle/getUSDTriangle):
- Every map triangle shows the same part of its terrain tile. The two triangles of a node (RSU: node, SW, SE and
  USD: node, SE, E; screen size 56 x 28 px) use two triangles of the tile whose affine maps share one linear part. The
  screen -> tile map is therefore one affine map modulo a lattice: a tile looks seamless on the whole map exactly when
  its pixels are a function of the screen position that is periodic on that lattice (node lattice (56, 0), (28, 28)
  plus the offset between the RSU and USD triangle; "overlapped" tiles: 28 x 28 px square lattice).
  TileMap computes the map and the lattice from the tile rectangle and texType, Surface draws periodic noise and
  features on it, so every terrain is designed in screen pixels and sampled at the texel centres.
- Terrain edges (64 x 16) are drawn on a triangle from the border between two triangles (top row of the strip) to
  the centre of the lower priority triangle (bottom centre); only the triangle (0, 0), (64, 0), (32, 16) of the strip
  is visible. Index 0 is transparent in LBM textures.
- Roads (64 x 16) are stretched over a quad: u along the road (one strip per road segment, about 40-60 px), v across
  (rows 0 and 15 are the borders, about 6-8 px apart). Left and right columns meet the next segment.
- Water and lava get their animation from the palette: Loader::extractAnimatedTexture makes one frame per color of
  the cycle; in frame f index first + i shows the color of first + (i + f) mod n (Weiler: 120 ms per frame).

Colors: every surface returns a ramp of the palette and a brightness per sample; a texel takes the ramp most samples
agree on and their mean brightness (no RGB search, as freedata.render). Cycle ramps ('water', 'glow') carry a phase.
"""

import math

import numpy as np

from . import palette

NODE_W, NODE_H = 56, 28
#: Transparent index of LBM textures (libsiedler2 LoadLBM)
LBM_T = palette.BLACK
#: Index of "transparent" in the ramp list of a surface result
CLEAR = 'clear'
CYCLES = ('water', 'glow')
#: Screen vertices of the two triangles of a node (TerrainLayer: RSU v, SW, SE; USD v, SE, E)
RSU_SCREEN = ((0.0, 0.0), (-NODE_W / 2, NODE_H), (NODE_W / 2, NODE_H))
USD_SCREEN = ((0.0, 0.0), (NODE_W / 2, NODE_H), (NODE_W, 0.0))
NODE_LATTICE = np.array([[NODE_W, NODE_W / 2], [0.0, NODE_H]])  # columns (56, 0), (28, 28)


# ---------------------------------------------------------------------------------------------------------------------
# Geometry


def tile_triangles(w, h, tex_type='overlapped'):
    """Tile coordinates (local pixels, centre of pixel i = i + 0.5) of the RSU (tip, left, right) and USD (left, tip,
    right) triangle as TerrainDesc computes them, in the order of the screen vertices RSU_SCREEN / USD_SCREEN."""
    left, top, right, bottom = 0.5, 0.5, w - 0.5, h - 0.5
    mx, my = (left + right) / 2, (top + bottom) / 2
    if tex_type == 'overlapped':
        rsu = ((mx, top), (left, bottom), (right, bottom))
        usd = ((left, top), (mx, bottom), (right, top))
    elif tex_type == 'stacked':
        rsu = ((mx, top), (left, my), (right, my))
        usd = ((left, my), (mx, bottom), (right, my))
    elif tex_type == 'rotated':
        rsu = ((left, my), (right, my), (mx, top))
        usd = ((mx, bottom), (right, my), (left, my))
    else:
        raise ValueError('unknown texType ' + tex_type)
    return rsu, usd


def _affine(src, dst):
    """(A, t) with dst = A @ src + t for three point pairs."""
    s = np.array(src, float)
    d = np.array(dst, float)
    m = np.column_stack([s[1] - s[0], s[2] - s[0]])
    a = np.column_stack([d[1] - d[0], d[2] - d[0]]) @ np.linalg.inv(m)
    return a, d[0] - a @ s[0]


def reduce_basis(b):
    """Lagrange-Gauss reduced basis (columns) of a 2D lattice: shortest, nearly orthogonal vectors."""
    u, v = b[:, 0].astype(float), b[:, 1].astype(float)
    if u @ u > v @ v:
        u, v = v, u
    while True:
        k = round((u @ v) / (u @ u))
        v = v - k * u
        if v @ v >= u @ u:
            return np.column_stack([u, v])
        u, v = v, u


class TileMap:
    """Screen <-> tile map of a terrain tile (w x h pixels, texType) and the lattice its content must repeat on."""

    def __init__(self, w, h, tex_type='overlapped'):
        self.w, self.h, self.tex_type = w, h, tex_type
        rsu, usd = tile_triangles(w, h, tex_type)
        self.a, self.t = _affine(RSU_SCREEN, rsu)            # tile = a @ screen + t
        a2, t2 = _affine(USD_SCREEN, usd)
        if not np.allclose(self.a, a2, atol=1e-9):
            raise ValueError('RSU and USD triangles of %s differ in shape' % tex_type)
        self.inv = np.linalg.inv(self.a)
        shift = self.inv @ (t2 - self.t)                     # screen offset between the two triangles of a node
        c = np.linalg.solve(NODE_LATTICE, shift)
        if np.allclose(c, np.round(c), atol=1e-6):
            basis = NODE_LATTICE
        elif np.allclose(2 * c, np.round(2 * c), atol=1e-6):
            # the half shift together with the node lattice: the basis with the smallest cell among short vectors
            cands = [NODE_LATTICE[:, 0] * i / 2 + NODE_LATTICE[:, 1] * j / 2
                     for i in range(-2, 3) for j in range(-2, 3)]
            cands = [v for v in cands if np.any(v) and _in_lattice(v, NODE_LATTICE, shift)]
            cands.sort(key=lambda v: v @ v)
            basis = None
            for i, u in enumerate(cands):
                for v in cands[i + 1:]:
                    d = abs(u[0] * v[1] - u[1] * v[0])
                    if d > 1e-6 and (basis is None or d < abs(np.linalg.det(basis)) - 1e-6):
                        basis = np.column_stack([u, v])
        else:
            raise ValueError('unsupported tile layout %s %dx%d' % (tex_type, w, h))
        self.lattice = reduce_basis(basis)
        self.min_wave = 2 * max(np.hypot(*self.inv[:, 0]), np.hypot(*self.inv[:, 1]))

    def screen(self, tx, ty):
        """Screen positions (arrays) of tile coordinates."""
        p = np.stack([np.asarray(tx, float) - self.t[0], np.asarray(ty, float) - self.t[1]], axis=-1)
        return p @ self.inv.T

    def tile(self, sx, sy):
        p = np.stack([np.asarray(sx, float), np.asarray(sy, float)], axis=-1)
        return p @ self.a.T + self.t

    def samples(self, k=4):
        """Screen positions of k x k samples in every pixel: array (h, w, k*k, 2)."""
        o = (np.arange(k) + 0.5) / k
        oy, ox = np.meshgrid(o, o, indexing='ij')
        ty = np.arange(self.h)[:, None, None] + oy.reshape(1, 1, -1)
        tx = np.arange(self.w)[None, :, None] + ox.reshape(1, 1, -1)
        ty, tx = np.broadcast_arrays(ty, tx)
        return self.screen(tx, ty)


def _in_lattice(v, base, shift):
    for s in (0, 1):
        c = np.linalg.solve(base, v - s * shift)
        if np.allclose(c, np.round(c), atol=1e-6):
            return True
    return False


# ---------------------------------------------------------------------------------------------------------------------
# Periodic surface: noise and features on a lattice


class Surface:
    """Periodic functions of the screen position on a lattice (columns of `lattice`), deterministic per seed."""

    GRID = 128

    def __init__(self, lattice, seed, min_wave=0.0):
        self.lattice = np.asarray(lattice, float)
        #: Shortest wave length the pixels can show (twice the largest screen step of a texel): shorter noise would
        #: be averaged away along one axis only and leave streaks
        self.min_wave = min_wave
        self.inv = np.linalg.inv(self.lattice)
        self.seed = seed
        self._fields = {}

    def rng(self, *parts):
        key = '/'.join(str(p) for p in (self.seed,) + parts).encode()
        h = 0
        for b in key:
            h = (h * 131 + b) % (2 ** 61 - 1)
        return np.random.default_rng(h)

    def frac(self, s):
        """Lattice coordinates of screen positions s (..., 2), modulo 1."""
        c = s @ self.inv.T
        return c - np.floor(c)

    def wrap(self, d):
        """Shortest periodic image of displacement vectors d (..., 2)."""
        c = d @ self.inv.T
        c = c - np.round(c)
        best = c @ self.lattice.T
        bn = (best ** 2).sum(-1)
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if i or j:
                    cand = (c + (i, j)) @ self.lattice.T
                    cn = (cand ** 2).sum(-1)
                    sel = cn < bn
                    best = np.where(sel[..., None], cand, best)
                    bn = np.where(sel, cn, bn)
        return best

    def wave(self, s, k):
        """cos phase 0..1 of the plane wave with (dual lattice) integer index k = (m, n): periodic."""
        c = s @ self.inv.T
        return (c[..., 0] * k[0] + c[..., 1] * k[1]) % 1.0

    def dual(self, m):
        """Screen wave vector (cycles per px) of the integer index m."""
        return self.inv.T @ np.asarray(m, float)

    def noise(self, s, name, lo, hi, power=1.0):
        """Band limited periodic noise (std 1) with wave lengths between lo and hi screen px."""
        key = (name, lo, hi, power)
        if key not in self._fields:
            n = self.GRID
            m = np.fft.fftfreq(n, 1.0 / n)
            m1, m2 = np.meshgrid(m, m, indexing='ij')
            k = np.stack([m1, m2], -1) @ self.inv          # screen wave vectors (cycles per px)
            f = np.sqrt((k ** 2).sum(-1))
            fl, fh = 1.0 / hi, 1.0 / lo
            band = np.clip((f - fl * 0.8) / (fl * 0.4 + 1e-9), 0, 1) * np.clip((fh * 1.2 - f) / (fh * 0.4), 0, 1)
            amp = band * np.where(f > 0, f, 1.0) ** -power
            rng = self.rng('noise', name, lo, hi)
            spec = amp * (rng.normal(size=f.shape) + 1j * rng.normal(size=f.shape))
            g = np.real(np.fft.ifft2(spec))
            sd = g.std()
            self._fields[key] = g / sd if sd > 0 else g
        g = self._fields[key]
        n = g.shape[0]
        c = self.frac(s) * n
        i0 = np.floor(c).astype(int)
        fr = c - i0
        i0 %= n
        i1 = (i0 + 1) % n
        a = g[i0[..., 0], i0[..., 1]] * (1 - fr[..., 1]) + g[i0[..., 0], i1[..., 1]] * fr[..., 1]
        b = g[i1[..., 0], i0[..., 1]] * (1 - fr[..., 1]) + g[i1[..., 0], i1[..., 1]] * fr[..., 1]
        return a * (1 - fr[..., 0]) + b * fr[..., 0]

    def points(self, name, n, min_dist=0.0):
        """n random points in one lattice cell (screen positions), at least min_dist apart (periodically)."""
        rng = self.rng('points', name, n)
        pts = []
        tries = 0
        while len(pts) < n and tries < n * 400:
            tries += 1
            p = self.lattice @ rng.random(2)
            if all(np.hypot(*self.wrap(p - q)) >= min_dist for q in pts):
                pts.append(p)
        return np.array(pts).reshape(-1, 2)

    def cells(self, s, pts, flat=1.0):
        """Voronoi cells of periodic points: (index of the nearest point, distance d1, second distance d2, vector from
        the nearest point to s). flat < 1 squeezes the cells vertically (distances use y / flat)."""
        best = np.full(s.shape[:-1], np.inf)
        second = np.full(s.shape[:-1], np.inf)
        idx = np.zeros(s.shape[:-1], int)
        vec = np.zeros(s.shape)
        for i, p in enumerate(pts):
            d = self.wrap(s - p)
            dist = np.sqrt(d[..., 0] ** 2 + (d[..., 1] / flat) ** 2)
            closer = dist < best
            second = np.where(closer, best, np.minimum(second, dist))
            idx = np.where(closer, i, idx)
            vec = np.where(closer[..., None], d, vec)
            best = np.where(closer, dist, best)
        return idx, best, second, vec


# ---------------------------------------------------------------------------------------------------------------------
# Result of a surface: ramp and brightness (or phase) per sample


class Paint:
    """Ramp names and brightness per sample; later layers paint over earlier ones where their mask is set."""

    def __init__(self, shape, ramp, lum):
        self.ramps = [ramp]
        self.code = np.zeros(shape, np.int16)
        self.lum = np.broadcast_to(np.asarray(lum, float), shape).copy()

    def _code(self, ramp):
        if ramp not in self.ramps:
            self.ramps.append(ramp)
        return self.ramps.index(ramp)

    def put(self, mask, ramp, lum):
        mask = np.asarray(mask, bool)
        lum = np.broadcast_to(np.asarray(lum, float), self.code.shape)
        self.code[mask] = self._code(ramp)
        self.lum[mask] = lum[mask]
        return self

    def clear(self, mask):
        return self.put(mask, CLEAR, 0.0)

    def resolve(self, axis=-1):
        """Palette indices: per pixel the ramp of most samples (along axis) and their mean brightness / phase."""
        code = np.moveaxis(self.code, axis, -1)
        lum = np.moveaxis(self.lum, axis, -1)
        counts = np.stack([(code == i).sum(-1) for i in range(len(self.ramps))], -1)
        win = counts.argmax(-1)
        out = np.zeros(win.shape, np.uint8)
        for i, ramp in enumerate(self.ramps):
            sel = win == i
            if not sel.any():
                continue
            mine = code == i
            if ramp == CLEAR:
                out[sel] = LBM_T
                continue
            idx = np.array(palette.indices(ramp))
            n = len(idx)
            if ramp in CYCLES:
                ang = 2 * np.pi * lum
                cs = np.where(mine, np.cos(ang), 0).sum(-1)
                sn = np.where(mine, np.sin(ang), 0).sum(-1)
                ph = (np.arctan2(sn, cs) / (2 * np.pi)) % 1.0
                v = np.floor(ph * n + 0.5).astype(int) % n
            else:
                m = np.where(mine, lum, 0).sum(-1) / np.maximum(mine.sum(-1), 1)
                v = np.clip(np.floor(np.clip(m, 0, 1) * (n - 1) + 0.5), 0, n - 1).astype(int)
            out[sel] = idx[v[sel]]
        return out


def render_tile(w, h, tex_type, draw, seed, k=4):
    """Pixels (h, w) of a seamless terrain tile: draw(surface, s) -> Paint for screen positions s (..., 2)."""
    tm = TileMap(w, h, tex_type)
    surf = Surface(tm.lattice, seed, min_wave=tm.min_wave)
    s = tm.samples(k)
    paint = draw(surf, s)
    px = paint.resolve()
    if (px == LBM_T).any():
        raise ValueError('terrain tiles must not use index 0 (transparent in LBM)')
    return px


# ---------------------------------------------------------------------------------------------------------------------
# Edges and roads


EDGE_W, EDGE_H = 64, 16
#: Approximate screen px per texel of edge strips (mean of the horizontal and the two slanted borders)
EDGE_SCALE = (0.75, 0.72)


def edge_samples(k=4, offset=(0.0, 0.0)):
    """Strip coordinates (u 0..1 along the border, v in texels from the border) and pseudo screen positions of k x k
    samples per texel: (u, v, s) with shapes (16, 64, k*k) and (..., 2)."""
    o = (np.arange(k) + 0.5) / k
    oy, ox = np.meshgrid(o, o, indexing='ij')
    y = np.arange(EDGE_H)[:, None, None] + oy.reshape(1, 1, -1)
    x = np.arange(EDGE_W)[None, :, None] + ox.reshape(1, 1, -1)
    y, x = np.broadcast_arrays(y, x)
    s = np.stack([x * EDGE_SCALE[0] + offset[0], y * EDGE_SCALE[1] + offset[1]], -1)
    return x / EDGE_W, y, s


def edge_visible(u, v):
    """Part of the strip the game shows (triangle (0, 0), (64, 0), (32, 16))."""
    return np.abs(2 * u - 1) <= 1 - v / EDGE_H + 1.0 / EDGE_H


def render_edge(draw, seed, depth=0.6, ragged=1.2, bumps=0.25, scatter=None, k=4):
    """Pixels (16, 64) of a terrain edge: the surface of draw(surface, s) along the border, reaching `depth` (share of
    the way to the centre of the neighbour triangle) in a soft wavy line; `ragged` texels of grain at its rim (fibers,
    sand); scatter(surface, s, u, v) -> mask of extra bits beyond the rim (pebbles, tufts)."""
    lattice = np.array([[48.0, 0.0], [0.0, 48.0]])
    surf = Surface(lattice, seed, min_wave=2 * max(EDGE_SCALE))
    u, v, s = edge_samples(k)
    paint = draw(surf, s)
    rng_u = np.linspace(0, 1, 9)
    wob = surf.rng('wobble').normal(0, 1, rng_u.shape)
    wob[0] = wob[-1] = 0
    wobble = np.interp(u, rng_u, wob)
    prof = EDGE_H * depth * np.sin(np.pi * u) ** 0.7 * (1 + bumps * wobble)
    grain = surf.noise(s, 'edge-grain', 0.9, 2.4)
    inside = v + ragged * grain < prof
    if depth > 0:
        inside |= v < 1.0
    if scatter is not None:
        inside |= scatter(surf, s, u, v)
    paint.clear(~inside | ~edge_visible(u, v))
    return paint.resolve()


ROAD_W, ROAD_H = 64, 16
#: Approximate screen px per texel of road strips (along, across)
ROAD_SCALE = (0.85, 0.42)


def road_samples(k=4):
    """Strip coordinates (x 0..64 along the road, y 0..16 across) of k x k samples per texel and pseudo screen
    positions (periodic along the road with 64 texels)."""
    o = (np.arange(k) + 0.5) / k
    oy, ox = np.meshgrid(o, o, indexing='ij')
    y = np.arange(ROAD_H)[:, None, None] + oy.reshape(1, 1, -1)
    x = np.arange(ROAD_W)[None, :, None] + ox.reshape(1, 1, -1)
    y, x = np.broadcast_arrays(y, x)
    return x, y, np.stack([x * ROAD_SCALE[0], y * ROAD_SCALE[1]], -1)


def road_surface(seed):
    """Surface periodic along the road (one strip) and across a wide band (no repetition across)."""
    return Surface(np.array([[ROAD_W * ROAD_SCALE[0], 0.0], [0.0, 64.0]]), seed)


def render_road(draw, seed, k=4):
    """Pixels (16, 64) of a road: draw(surface, x, y, s) -> Paint (use Paint.clear for the transparent parts)."""
    surf = road_surface(seed)
    x, y, s = road_samples(k)
    return draw(surf, x, y, s).resolve()


# ---------------------------------------------------------------------------------------------------------------------
# Checks (tests, previews)


def bilinear(px_rgb, tx, ty):
    """Bilinear sample of an (h, w, 3) float image at tile coordinates (OpenGL: texel centres at i + 0.5, clamp)."""
    h, w = px_rgb.shape[:2]
    x = np.clip(np.asarray(tx) - 0.5, 0, w - 1)
    y = np.clip(np.asarray(ty) - 0.5, 0, h - 1)
    x0 = np.minimum(np.floor(x).astype(int), w - 2)
    y0 = np.minimum(np.floor(y).astype(int), h - 2)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    a = px_rgb[y0, x0] * (1 - fx) + px_rgb[y0, x0 + 1] * fx
    b = px_rgb[y0 + 1, x0] * (1 - fx) + px_rgb[y0 + 1, x0 + 1] * fx
    return a * (1 - fy) + b * fy


def seam_error(px, tex_type, frame=0, cycles=None):
    """Mean color difference across the three shared triangle borders of a tile (as the game samples them), relative
    to the mean difference of neighbouring texels: about 1 or less is seamless."""
    rgb = to_rgb(px, frame)
    h, w = px.shape
    rsu, usd = tile_triangles(w, h, tex_type)
    t = np.linspace(0.02, 0.98, 200)[:, None]

    def lerp(p, q):
        p, q = np.array(p), np.array(q)
        return p + (q - p) * t
    # RSU (tip, left, right) <-> USD (left, tip, right): v-SE edge of the node, SE-E edge with the RSU of the east
    # neighbour, SW-SE edge with the USD of the south west neighbour
    pairs = [(lerp(rsu[0], rsu[2]), lerp(usd[0], usd[1])),
             (lerp(usd[1], usd[2]), lerp(rsu[1], rsu[0])),
             (lerp(rsu[1], rsu[2]), lerp(usd[0], usd[2]))]
    err = np.mean([np.abs(bilinear(rgb, a[:, 0], a[:, 1]) - bilinear(rgb, b[:, 0], b[:, 1])).mean() for a, b in pairs])
    ref = (np.abs(np.diff(rgb, axis=0)).mean() + np.abs(np.diff(rgb, axis=1)).mean()) / 2
    return err / max(ref, 1e-6)


def to_rgb(px, frame=0):
    """Float RGB image of palette indices, with the color cycles advanced by `frame` (as the game does)."""
    pal = np.array(palette.PAL5, float)
    lut = np.arange(256)
    for name in CYCLES:
        a, b = palette.RANGES[name]
        n = b - a + 1
        lut[a:b + 1] = a + (np.arange(n) + frame) % n
    return pal[lut[px]]
