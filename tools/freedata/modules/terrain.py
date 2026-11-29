# SPDX-License-Identifier: GPL-2.0-or-later
"""Terrain atlases TEX5 (greenland), TEX6 (wasteland) and TEX7 (winter) of Spandorf (tools/freedata/PLAN.md AP8).

A table top landscape of felt, cork and lacquer (PLAN 2.2): meadows are green felt with fine fibers, mountains rounded
grey stones packed side by side (cobbles), the ring around them rocky meadow, snow white wool, desert cork, beaches
pale sand felt, swamps dark felt with puddles; water blue lacquer with wave strokes whose glint runs along them over
the color cycle 240-247, lava a crust with glowing cracks (248-251). The wasteland is the same toy table in cork,
olive felt, slate and a grey blue moor, the winter world in wool, ice and slate stones with snow caps.

Terrains are designed in screen pixels on the lattice of their tile (freedata.terrain), so every tile is seamless on
the map. The tile repeats every 28 px, so the ground stays calm: fine felt grain, low contrast; distinct features
(stones, flowers, wave strokes) are kept small. Tones of the variants of one terrain (meadow 1-3, mountain 1-4) differ
by about one palette step only; edges are soft grainy fringes in the color of the higher terrain (no outline), the
mountain edge only loose rocks (it lies between mountain variants as well as on meadows). Roads: dabbed path, plank
walk (donkey), dashed light line (boat), stone steps (mountain); their colors per landscape in ROAD_STYLE.
"""

import os

import numpy as np

from freedata import bmpio, palette, terrain as T, world
from freedata.manifest import Job

NAME = 'terrain'
PLACEHOLDER = False

ATLASES = ('GFX/TEXTURES/TEX5.LBM', 'GFX/TEXTURES/TEX6.LBM', 'GFX/TEXTURES/TEX7.LBM')
STEP = 1.0 / 15            # one step of a 16 color ramp
LIGHT = np.array([-0.6, -0.8])   # towards the light (upper left on screen), for bevels


def plan(ctx):
    jobs = []
    for archive in ATLASES:
        key = (archive, None)
        if key not in ctx.manifest.required:
            continue
        arch = ctx.manifest.archives[archive]
        jobs.append(Job('terrain_' + os.path.basename(archive).split('.')[0].lower(), [key],
                        {'archive': archive, 'items': arch['items'], 'atlas': ctx.world.get(archive)}))
    return jobs


def run(params, out):
    folder = os.path.join(out, params['archive'])
    atlas = params.get('atlas') or {'terrains': [], 'edges': [], 'roads': []}
    img = build_atlas(atlas)
    bmpio.write_bmp(os.path.join(folder, '0000.bmp'), img)
    lines = ['Palette animations V1']
    for it in params['items']:
        if it['t'] != 'palanim':
            continue
        active = bool(it['active']) and it['rate'] > 0
        lines.append('%d\t%d\t%s\tforwards\t%d\t%d' % (it['i'], it['rate'] if active else 0,
                                                     'active' if active else 'inactive', it['first'], it['last']))
    bmpio.write_file(os.path.join(folder, 'paletteanims.txt'), ('\n'.join(lines) + '\n').encode())


def build_atlas(atlas):
    """The 256x256 atlas of one texture file from its entries of the world description."""
    img = np.zeros((256, 256), np.uint8)       # unused parts transparent
    done = set()
    for t in atlas['terrains']:
        pos = tuple(t['pos'])
        if pos in done:                         # several terrains share a tile: the first one draws it
            continue
        done.add(pos)
        x0, y0, x1, y1 = world.rect(pos)
        recipe = TERRAINS.get(t['name']) or _fallback(t)
        img[y0:y1, x0:x1] = T.render_tile(x1 - x0, y1 - y0, t.get('texType', 'overlapped'), recipe,
                                          _seed(t['name']))
    for e in atlas['edges']:
        x0, y0, x1, y1 = world.rect(e['pos'])
        draw, opts = EDGES.get(e['name'], (felt('sand', 0.5), {}))
        px = T.render_edge(draw, _seed('edge', e['name']), **opts)
        img[y0:y1, x0:x1] = px[:y1 - y0, :x1 - x0]
    style = ROAD_STYLE.get(_landscape(atlas), ROAD_STYLE['greenland'])
    for r in atlas['roads']:
        x0, y0, x1, y1 = world.rect(r['pos'])
        px = T.render_road(ROADS[r['name']](style), _seed('road', r['name']))
        img[y0:y1, x0:x1] = px[:y1 - y0, :x1 - x0]
    return img


def _landscape(atlas):
    for r in atlas['roads']:
        return r['landscape']
    return 'greenland'


def _seed(*parts):
    h = 7
    for b in '/'.join(parts).encode():
        h = (h * 257 + b) % 1000003
    return h


# ---------------------------------------------------------------------------------------------------------------------
# Building blocks of surfaces: draw(surface, s) -> terrain.Paint


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def felt(ramp, base, fine=0.8, coarse=0.4, fibers=(), flecks=0.0, seed='', mix=(1.3, 3.2)):
    """Felt: fine fiber noise in one ramp (amplitudes in ramp steps); fibers = [(ramp, lum, share)] mixes threads of
    other colors (share of the area) in grains of `mix` (wave lengths, px); flecks = share of light fiber flecks
    (+2 steps)."""
    def draw(surf, s):
        n1 = surf.noise(s, 'fine' + seed, 1.4, 3.6)
        n2 = surf.noise(s, 'coarse' + seed, 3.6, 9.0)
        lum = base + STEP * (fine * n1 + coarse * n2)
        p = T.Paint(s.shape[:-1], ramp, lum)
        if flecks:
            f = surf.noise(s, 'fleck' + seed, 1.2, 2.6)
            p.put(f > _quantile(flecks), ramp, lum + 2 * STEP)
        for i, (r2, l2, share) in enumerate(fibers):
            f = surf.noise(s, 'fiber%d%s' % (i, seed), *mix)
            p.put(f > _quantile(share), r2, l2 + STEP * 0.8 * n1)
        return p
    return draw


def _quantile(share):
    """Threshold of a std-1 noise that is exceeded on about `share` of the area."""
    from statistics import NormalDist
    return NormalDist().inv_cdf(1 - min(max(share, 1e-4), 1 - 1e-4))


def layered(*parts):
    """Apply draw functions in order: the first makes the paint, the others add(surf, s, paint)."""
    def draw(surf, s):
        p = parts[0](surf, s)
        for add in parts[1:]:
            add(surf, s, p)
        return p
    return draw


def dots(n, radius, colors, min_dist=5.0, name='dots', shade=True):
    """Small round dots (flowers, pebbles) at n points per lattice cell; colors = [(ramp, lum)] by point."""
    def add(surf, s, p):
        pts = surf.points(name, n, min_dist)
        if not len(pts):
            return
        idx, d1, _, vec = surf.cells(s, pts)
        r = radius * (0.8 + 0.4 * surf.rng(name, 'r').random(len(pts)))[idx]
        inside = d1 < r
        for i, (ramp, lum) in enumerate(colors):
            sel = inside & (idx % len(colors) == i)
            light = (vec @ LIGHT) / np.maximum(r, 1e-6) if shade else 0.0
            p.put(sel, ramp, lum + 2.2 * STEP * light)
    return add


def relief(surf, s, name, lo, hi, d=0.8, ridged=False):
    """Height field (std about 1) and its shading towards the light (positive = facing the light)."""
    lo = max(lo, surf.min_wave)          # shorter bumps would leave streaks (texels are wider than high)
    hi = max(hi, lo * 1.5)

    def height(q):
        h = surf.noise(q, name, lo, hi)
        return -np.abs(h) * 2 + 1 if ridged else h
    h = height(s)
    lit = (height(s + d * LIGHT) - height(s - d * LIGHT)) / (2 * d) * lo
    return h, lit


def rock(ramp, base, lo=6.0, hi=14.0, relief_steps=1.5, crack=0.07, crack_lum=None, grain=0.35, tone=0.5,
         cap=None, name='rock'):
    """Stone: a ridged height field lit from the upper left (rounded slabs), sparse thin joints in its valleys, a
    tone per slab and fine grain. cap = (ramp, lum, share): snow on the parts facing the light."""
    def draw(surf, s):
        n = surf.noise(s, name, lo, hi)
        h, lit = relief(surf, s, name, lo, hi, d=1.2, ridged=True)
        n1 = surf.noise(s, name + 'grain', 1.3, 3.2)
        t = surf.noise(s, name + 'tone', lo * 1.5, hi * 1.5)
        lum = base + STEP * (relief_steps * np.clip(lit, -1.5, 1.5) + grain * n1 + tone * t)
        p = T.Paint(s.shape[:-1], ramp, lum)
        if cap:
            cramp, clum, share = cap
            top = (h > 0.0) & (lit + 0.3 * n1 > 1.0 - 2.4 * share)
            p.put(top, cramp, clum + STEP * (0.6 * n1 + 0.6 * np.clip(lit, -1, 1)))
        if crack:
            p.put(np.abs(n) < crack * (1 + 0.5 * n1), ramp,
                  (base - 3.5 * STEP if crack_lum is None else crack_lum) + STEP * 0.5 * n1)
        return p
    return draw


def wool(ramp_hi, lum_hi, ramp_lo, lum_lo, lo=5.0, hi=12.0, shadow=0.9, name='wool'):
    """Wool: soft bumps, light on the upper left, falling into a cool shade (other ramp) on their lower right."""
    def draw(surf, s):
        h, lit = relief(surf, s, name, lo, hi)
        n1 = surf.noise(s, name + 'fiber', 1.2, 2.8)
        p = T.Paint(s.shape[:-1], ramp_hi, lum_hi + STEP * (0.8 * np.clip(lit, -1.5, 1.5) + 0.4 * n1))
        shade = -lit
        p.put(shade > shadow, ramp_lo, lum_lo + STEP * (0.4 * n1 - 0.5 * np.clip(shade - shadow, 0, 2)))
        return p
    return draw


def mottle(ramp, lum, share, lo=2.0, hi=6.0, name='mottle'):
    """Soft patches of another ramp at about the same brightness (tundra, moss)."""
    def add(surf, s, p):
        f = surf.noise(s, name, lo, hi)
        n1 = surf.noise(s, name + 'fine', 1.2, 2.6)
        p.put(f + 0.3 * n1 > _quantile(share), ramp, lum + STEP * 0.6 * n1)
    return add


def cork(base, ramp='sand', pore=('nut', 0.32), pores=0.08, name='cork'):
    """Cork: fine granules (an embossed fine height field) with dark pores."""
    def draw(surf, s):
        h, lit = relief(surf, s, name, 1.4, 3.4, d=0.6)
        n2 = surf.noise(s, name + 'tone', 3.0, 8.0)
        lum = base + STEP * (1.3 * np.clip(lit, -1.5, 1.5) + 0.6 * h + 0.5 * n2)
        p = T.Paint(s.shape[:-1], ramp, lum)
        pr, pl = pore
        f = surf.noise(s, name + 'pore', 1.2, 2.4)
        p.put(f > _quantile(pores), pr, pl)
        return p
    return draw


def boulders(n, radius, ramp, base, min_dist=11.0, flat=0.72, name='boulders'):
    """Rounded rocks lying on the felt: lit from the upper left, a dark lower right rim and a contact shadow."""
    def add(surf, s, p):
        pts = surf.points(name, n, min_dist)
        if not len(pts):
            return
        rng = surf.rng(name, 'size')
        rad = radius * rng.uniform(0.65, 1.15, len(pts))
        tone = rng.normal(0, 1, len(pts))
        n1 = surf.noise(s, name + 'grain', 1.3, 3.0)
        # contact shadows first (offset away from the light), then the rocks
        for i, c in enumerate(pts):
            d = surf.wrap(s - c - (0.45 * rad[i], 0.5 * rad[i] * flat))
            e = np.sqrt(d[..., 0] ** 2 + (d[..., 1] / flat) ** 2)
            p.put(e < rad[i] * 1.05, p.ramps[0], base - 5 * STEP + STEP * 0.4 * n1)
        for i, c in enumerate(pts):
            d = surf.wrap(s - c)
            e = np.sqrt(d[..., 0] ** 2 + (d[..., 1] / flat) ** 2) / rad[i]
            nrm = d / np.maximum(np.sqrt((d ** 2).sum(-1)), 1e-6)[..., None]
            light = (nrm @ LIGHT) * np.clip(e, 0, 1) ** 0.8
            lum = base + STEP * (0.8 * tone[i] + 3.2 * light - 1.5 * _smooth(e, 0.75, 1.0) + 0.5 * n1)
            p.put(e < 1.0, ramp, lum)
    return add


def puddles(ramp, lum, share, name='puddle'):
    """Dark puddles (swamp, moor)."""
    def add(surf, s, p):
        f = surf.noise(s, name, 3.0, 8.0)
        n1 = surf.noise(s, name + 'fine', 1.2, 2.6)
        p.put(f + 0.25 * n1 > _quantile(share), ramp, lum + STEP * 0.5 * n1)
    return add


def water(base_ramp='blue', base=0.52, strokes=5, length=1.0, swell=0.35, radius=(5.0, 8.0), name='water'):
    """Blue lacquer with wave strokes ("⌒") on the color cycle: a glint runs along every stroke."""
    def draw(surf, s):
        n1 = surf.noise(s, name + 'fine', 2.0, 5.0)
        # gentle swell: one wave per lattice row, bent by noise
        band = np.cos(2 * np.pi * surf.wave(s, (1, -1)) + 1.5 * surf.noise(s, name + 'swell', 6.0, 14.0))
        p = T.Paint(s.shape[:-1], base_ramp, base + STEP * (swell * band + 0.35 * n1))
        if strokes:
            pts = surf.points(name, strokes, 11.0)
            rng = surf.rng(name, 'strokes')
            rad = rng.uniform(*radius, len(pts))
            span = np.radians(rng.uniform(50, 75, len(pts))) * length
            off = rng.random(len(pts))
            for i, c in enumerate(pts):
                d = surf.wrap(s - (c + (0, rad[i])))                 # arc centre below the crest
                dist = np.sqrt((d ** 2).sum(-1))
                ang = np.arctan2(d[..., 0], -d[..., 1])              # 0 = straight up
                on = (np.abs(dist - rad[i]) < 0.9) & (np.abs(ang) < span[i])
                # the glint runs from left to right: phase falls along the stroke (frame f shows phase i + f)
                phase = (off[i] - 0.5 * (ang / span[i] + 1) * 0.9) % 1.0
                p.put(on, 'water', phase)
        return p
    return draw


def lava(crust=('nut', 0.2), n=7, crack=1.5, name='lava'):
    """Dark crust plates with glowing cracks (color cycle 248-251)."""
    def draw(surf, s):
        pts = surf.points(name, n, 9.0)
        idx, d1, d2, vec = surf.cells(s, pts)
        n1 = surf.noise(s, name + 'grain', 1.2, 3.0)
        n2 = surf.noise(s, name + 'flow', 4.0, 12.0)
        light = (vec / np.maximum(d1, 1e-6)[..., None]) @ LIGHT
        ramp, lum = crust
        p = T.Paint(s.shape[:-1], ramp, lum + STEP * (0.8 * n1 + 1.5 * light * _smooth(d1, 1, 5)))
        hot = (d2 - d1) < crack + 0.6 * n1
        phase = (0.5 * n2 + surf.wave(s, (1, 0))) % 1.0
        p.put(hot, 'glow', phase)
        return p
    return draw


def embers(n=6, name='embers'):
    """Ash with glowing embers and bits of charcoal (wasteland lava field)."""
    def add(surf, s, p):
        pts = surf.points(name, n, 6.0)
        idx, d1, _, vec = surf.cells(s, pts)
        r = (1.0 + 0.8 * surf.rng(name, 'r').random(len(pts)))[idx]
        ph = surf.rng(name, 'ph').random(len(pts))[idx]
        p.put(d1 < r + 0.9, 'ink', 0.08)
        p.put(d1 < r, 'glow', (ph + 0.1 * d1) % 1.0)
    return add


def floes(ramp_hi, lum_hi, share, lo=3.0, hi=8.0, name='floes'):
    """Ice floes on water: irregular light patches with a lit upper left rim."""
    def add(surf, s, p):
        h, lit = relief(surf, s, name, lo, hi)
        n1 = surf.noise(s, name + 'grain', 1.2, 3.0)
        on = h + 0.15 * n1 > _quantile(share)
        p.put(on, ramp_hi, lum_hi + STEP * (1.2 * np.clip(lit, -1.5, 1.5) + 0.4 * n1))
    return add


def cracks(ramp, lum, width=0.45, n=5, name='cracks'):
    """Thin crack lines (ice): borders of large cells."""
    def add(surf, s, p):
        pts = surf.points(name, n, 9.0)
        _, d1, d2, _ = surf.cells(s, pts)
        n1 = surf.noise(s, name + 'w', 2.0, 5.0)
        p.put((d2 - d1) < width * (1 + 0.6 * n1), ramp, lum)
    return add


def shine(ramp, lum, share=0.12, name='shine'):
    """Diagonal shine streaks (ice, glass)."""
    def add(surf, s, p):
        f = np.cos(2 * np.pi * surf.wave(s, (2, 1)) + 1.2 * surf.noise(s, name, 3.0, 8.0))
        p.put(f > np.cos(np.pi * share), ramp, lum)
    return add


# ---------------------------------------------------------------------------------------------------------------------
# Terrains


MEADOW = 0.59
GREEN_FLOWERS = [('cream', 1.0), ('plum', 1.0), ('gold', 0.82), ('roof', 0.86), ('cream', 1.0), ('teal', 1.0)]
DRY_FLOWERS = [('gold', 0.7), ('orange', 0.6), ('birch', 0.85), ('plum', 0.66)]
WINTER_FLOWERS = [('plum', 1.0), ('sky', 0.6), ('roof', 0.8)]

_meadow2 = felt('felt', MEADOW, flecks=0.05)
_pasture2 = felt('sand', 0.36, fine=0.8, coarse=0.5, fibers=[('felt', 0.34, 0.4), ('nut', 0.62, 0.06)],
                 mix=(2.6, 6.5))
_snow = wool('ink', 0.93, 'sky', 0.8)
_tundra = wool('ink', 0.88, 'sky', 0.78, name='tundra')


def cobbles(ramp, base, n=7, min_dist=8.0, flat=0.75, tone=0.7, cap=None, name='cobbles'):
    """Rounded stones packed side by side (flattened by the view): lit on their upper left, shaded on their lower
    right, dark joints. cap = (ramp, lum, share): snow on the upper part of every stone."""
    def draw(surf, s):
        pts = surf.points(name, n, min_dist)
        idx, d1, d2, vec = surf.cells(s, pts, flat)
        frac = 2 * d1 / np.maximum(d1 + d2, 1e-6)                  # 0 centre .. 1 joint
        nrm = vec / np.maximum(np.sqrt((vec ** 2).sum(-1)), 1e-6)[..., None]
        light = (nrm @ LIGHT) * np.clip(frac, 0, 1) ** 1.3
        t = surf.rng(name, 'tone').normal(0, 1, len(pts))[idx]
        n1 = surf.noise(s, name + 'grain', 1.3, 3.2)
        lum = base + STEP * (tone * t + 2.6 * light - 1.2 * _smooth(frac, 0.7, 1.0) + 0.45 * n1)
        p = T.Paint(s.shape[:-1], ramp, lum)
        if cap:
            cramp, clum, share = cap
            p.put((-nrm[..., 1] * frac > 1 - 2 * share + 0.15 * n1) & (frac < 0.92), cramp,
                  clum + STEP * (0.5 * n1 + 1.0 * light))
        p.put(d2 - d1 < 0.55 * (1 + 0.3 * n1), ramp, base - 4 * STEP + STEP * 0.4 * n1)
        return p
    return draw


def _mountain(ramp, base, name, cap=None, n=7, min_dist=8.0):
    return cobbles(ramp, base, n, min_dist, cap=cap, name=name)


TERRAINS = {
    # Greenland (TEX5)
    'gl_meadow1': felt('felt', MEADOW - 0.7 * STEP, fibers=[('leaf', 0.5, 0.06)], seed='m1'),
    'gl_meadow2': _meadow2,
    'gl_meadow3': felt('felt', MEADOW + 0.4 * STEP, fibers=[('gold', 0.62, 0.07)], seed='m3'),
    'gl_meadowFlowers': layered(_meadow2, dots(5, 1.05, GREEN_FLOWERS, name='flowers', shade=False)),
    'gl_savannah': felt('felt', 0.47, fibers=[('sand', 0.5, 0.35)], seed='sav', mix=(2.4, 6.0)),
    'gl_steppe': felt('sand', 0.7, fine=0.9, coarse=0.4, fibers=[('gold', 0.66, 0.08), ('felt', 0.62, 0.04)],
                      seed='st'),
    'gl_desert1': cork(0.56),
    'gl_swamp': layered(felt('felt', 0.36, fibers=[('leaf', 0.42, 0.1)], seed='sw'),
                        puddles('slate', 0.3, 0.3)),
    'gl_mountain1': _mountain('stone', 0.51, 'm1'),
    'gl_mountain2': _mountain('stone', 0.5, 'm2', n=8, min_dist=7.5),
    'gl_mountain3': _mountain('stone', 0.49, 'm3', n=6, min_dist=8.5),
    'gl_mountain4': _mountain('stone', 0.47, 'm4'),
    # The ring around mountains: rocky meadow, half way between meadow and the stones of the mountain
    'gl_mountainMeadow': layered(felt('felt', 0.54, fibers=[('stone', 0.55, 0.05)], seed='mm'),
                                 mottle('stone', 0.52, 0.3, 3.0, 7.0, 'mmstone'),
                                 boulders(3, 2.2, 'stone', 0.56, min_dist=9.0, name='mmrocks')),
    'gl_snow': _snow,
    'gl_water': water(),
    'gl_lava': lava(),
    'gl_lava2': lava(name='lava2'),
    'gl_lava3': lava(name='lava3'),
    'gl_lava4': lava(name='lava4'),
    # Wasteland (TEX6): cork, ash and slate
    'wl_pasture1': felt('sand', 0.34, fine=0.8, coarse=0.5, fibers=[('felt', 0.35, 0.5), ('nut', 0.6, 0.06)],
                        seed='p1', mix=(2.6, 6.5)),
    'wl_pasture2': _pasture2,
    'wl_pasture3': felt('sand', 0.39, fine=0.8, coarse=0.5, fibers=[('felt', 0.36, 0.32), ('nut', 0.62, 0.06)],
                        seed='p3', mix=(2.6, 6.5)),
    'wl_flowerPasture': layered(_pasture2, dots(4, 1.05, DRY_FLOWERS, name='dryflowers', shade=False)),
    'wl_dSteppe': felt('sand', 0.3, fibers=[('stone', 0.36, 0.4)], seed='ds', mix=(2.6, 6.5)),
    'wl_lSteppe': felt('sand', 0.58, fibers=[('gold', 0.5, 0.1), ('nut', 0.66, 0.08)], seed='ls'),
    'wl_wasteland1': cork(0.46, pores=0.12, name='wcork'),
    'wl_mountain1': _mountain('slate', 0.45, 'wm1'),
    'wl_mountain2': _mountain('slate', 0.44, 'wm2', n=8, min_dist=7.5),
    'wl_mountain3': _mountain('slate', 0.43, 'wm3', n=6, min_dist=8.5),
    'wl_mountain4': _mountain('slate', 0.42, 'wm4'),
    'wl_alpPasture': layered(felt('sand', 0.4, fibers=[('felt', 0.38, 0.4)], seed='ap', mix=(2.6, 6.5)),
                             mottle('slate', 0.45, 0.3, 3.0, 7.0, 'apstone'),
                             boulders(3, 2.2, 'slate', 0.5, min_dist=9.0, name='wpebbles')),
    'wl_lavaManyStone': rock('ink', 0.22, 2.4, 6.0, relief_steps=3.0, crack=0.2, crack_lum=0.02, name='coal'),
    'wl_lavaFewStone': layered(felt('stone', 0.3, fibers=[('ink', 0.25, 0.2)], seed='ash'), embers()),
    'wl_moor': layered(water('slate', 0.4, strokes=4, length=0.8, swell=0.4, name='moor'),
                       puddles('felt', 0.3, 0.16, name='peat')),
    'wl_lava': lava(crust=('ink', 0.18), name='wlava'),
    'wl_lava2': lava(crust=('ink', 0.18), name='wlava2'),
    'wl_lava3': lava(crust=('ink', 0.18), name='wlava3'),
    'wl_lava4': lava(crust=('ink', 0.18), name='wlava4'),
    # Winter (TEX7): wool, ice and slate
    'ww_tundra1': layered(_tundra, mottle('sand', 0.86, 0.3, name='t1')),
    'ww_tundra2': layered(_tundra, mottle('felt', 0.86, 0.3, name='t2')),
    'ww_tundra3': layered(_tundra, mottle('sky', 0.86, 0.35, name='t3')),
    'ww_tundra4': layered(_tundra, mottle('felt', 0.8, 0.4, name='t4')),
    'ww_taiga': layered(wool('ink', 0.84, 'sky', 0.72, name='taiga'), mottle('felt', 0.6, 0.18, 1.4, 3.5, 'needles')),
    'ww_tundraFlower': layered(_tundra, mottle('felt', 0.86, 0.3, name='t2'),
                               dots(6, 1.1, WINTER_FLOWERS, name='wflowers', shade=False)),
    'ww_snow': wool('ink', 0.95, 'sky', 0.82, name='snow'),
    'ww_mountain1': _mountain('slate', 0.48, 'wwm1', cap=('ink', 0.9, 0.3)),
    'ww_mountain2': _mountain('slate', 0.47, 'wwm2', n=8, min_dist=7.5, cap=('ink', 0.9, 0.3)),
    'ww_mountain3': _mountain('slate', 0.46, 'wwm3', n=6, min_dist=8.5, cap=('ink', 0.9, 0.25)),
    'ww_mountain4': _mountain('slate', 0.45, 'wwm4', cap=('ink', 0.9, 0.25)),
    'ww_ice1': layered(felt('sky', 0.72, fine=0.5, coarse=0.6, seed='ice'),
                       shine('sky', 0.92), cracks('sky', 0.55)),
    'ww_iceFloe': layered(felt('blue', 0.4, fine=0.4, coarse=0.3, seed='floe'), floes('sky', 0.82, 0.6)),
    'ww_iceFloes': layered(felt('blue', 0.44, fine=0.4, coarse=0.4, seed='floes'), floes('sky', 0.86, 0.3)),
    'ww_water': water(base=0.46, name='wwater'),
    'ww_lava': lava(name='wwlava'),
    'ww_lava2': lava(name='wwlava2'),
    'ww_lava3': lava(name='wwlava3'),
    'ww_lava4': lava(name='wwlava4'),
}


def _fallback(t):
    kind = t['kind']
    if kind == 'water':
        return water()
    if kind == 'lava':
        return lava()
    if kind == 'snow':
        return _snow
    if kind == 'mountain':
        return rock('stone', 0.5)
    return _meadow2


# ---------------------------------------------------------------------------------------------------------------------
# Edges: the surface of the higher terrain, a soft grainy fringe; options for terrain.render_edge


def pebbles(n=5, radius=1.1, beyond=4.0, name='edgepebbles'):
    """Scatter of small stones just beyond the fringe (scree)."""
    def scatter(surf, s, u, v):
        pts = surf.points(name, n * 4, 4.0)
        _, d1, _, _ = surf.cells(s, pts)
        prof = T.EDGE_H * 0.6 * np.sin(np.pi * u) ** 0.7
        return (d1 < radius) & (v < prof + beyond)
    return scatter


RUBBLE_N, RUBBLE_R = 26, 1.9


def rubble(ramp, base, name='rubble'):
    """Edge of mountains: no fill, only loose rocks that thin out away from the border (between the variants of a
    mountain they read as scree, on meadows as stones at the foot of the mountain)."""
    draw = layered(felt(ramp, base - 3 * STEP, seed=name),
                   boulders(RUBBLE_N, RUBBLE_R, ramp, base + STEP, min_dist=3.6, flat=0.85, name=name))

    def scatter(surf, s, u, v):
        pts = surf.points(name, RUBBLE_N, 3.6)
        rad = RUBBLE_R * surf.rng(name, 'size').uniform(0.65, 1.15, len(pts))
        idx, d1, _, _ = surf.cells(s, pts)
        keep = surf.rng(name, 'keep').random(len(pts))
        c = pts[idx]
        vv = c[..., 1] / T.EDGE_SCALE[1]                       # row of the rock centre
        uu = c[..., 0] / (T.EDGE_W * T.EDGE_SCALE[0])
        reach = T.EDGE_H * 0.55 * np.sin(np.pi * np.clip(uu, 0, 1)) ** 0.7
        return (d1 < rad[idx] * 1.1) & (vv < reach * (1.15 - keep[idx] * 0.5))
    return draw, {'depth': 0.0, 'ragged': 0.0, 'scatter': scatter}


EDGES = {
    'gl_meadow': (felt('felt', MEADOW, flecks=0.05, seed='em'), {'depth': 0.62, 'ragged': 1.6}),
    'gl_desert': (felt('sand', 0.66, fibers=[('gold', 0.64, 0.08)], seed='ed'), {'depth': 0.6, 'ragged': 1.4}),
    'gl_mountain': rubble('stone', 0.5, 'em'),
    'gl_snow': (wool('ink', 0.93, 'sky', 0.8, name='es'), {'depth': 0.72, 'ragged': 1.4, 'bumps': 0.35}),
    'gl_water': (water(strokes=0, swell=0.0, name='ew'), {'depth': 0.55, 'ragged': 0.5, 'bumps': 0.15}),
    'wl_wasteland': (cork(0.48, name='ewc'), {'depth': 0.6, 'ragged': 1.4}),
    'wl_mountain': (felt('sand', 0.36, fibers=[('felt', 0.34, 0.4)], seed='ewm', mix=(2.0, 5.0)),
                    {'depth': 0.58, 'ragged': 1.5, 'scatter': pebbles(4, 1.0, name='ewp')}),
    'wl_stone': (rock('ink', 0.26, crack=0.0, name='ews'),
                 {'depth': 0.5, 'ragged': 0.8, 'scatter': pebbles(name='ewsp')}),
    'wl_moor': (felt('slate', 0.38, fine=0.5, coarse=0.4, seed='ewmo'), {'depth': 0.55, 'ragged': 1.2}),
    'ww_snow': (wool('ink', 0.95, 'sky', 0.82, name='wes'), {'depth': 0.66, 'ragged': 1.4, 'bumps': 0.35}),
    'ww_tundra': (wool('ink', 0.88, 'sky', 0.78, name='wet'), {'depth': 0.6, 'ragged': 1.5}),
    'ww_mountain': rubble('slate', 0.47, 'wem'),
    'ww_ice': (layered(felt('sky', 0.72, fine=0.5, coarse=0.6, seed='wei'), shine('sky', 0.92)),
               {'depth': 0.55, 'ragged': 0.6}),
    'ww_water': (felt('blue', 0.46, fine=0.4, coarse=0.3, seed='wew'), {'depth': 0.5, 'ragged': 0.5}),
}


# ---------------------------------------------------------------------------------------------------------------------
# Roads: draw(surf, x, y, s) -> Paint over a 64 x 16 strip (x along, y across)


#: Per landscape: path ramp, its brightness in the middle and at the rim
ROAD_STYLE = {
    'greenland': {'path': ('sand', 0.76, 0.5), 'plank': ('oak', 0.56), 'boat': ('sky', 0.9, 'blue', 0.25),
                  'step': ('stone', 0.66)},
    'wasteland': {'path': ('birch', 0.8, 0.52), 'plank': ('oak', 0.62), 'boat': ('sky', 0.9, 'blue', 0.25),
                  'step': ('slate', 0.68)},
    'winterworld': {'path': ('sand', 0.5, 0.3), 'plank': ('oak', 0.5), 'boat': ('sky', 0.95, 'blue', 0.22),
                    'step': ('slate', 0.58)},
}


def _across(surf, x, y, inner, outer, name):
    """Masks of the road body (y within the band, ragged) and its rim."""
    n1 = surf.noise(np.stack([x * T.ROAD_SCALE[0], y * 0.0 + 0.5], -1), name + 'side', 2.0, 8.0)
    n2 = surf.noise(np.stack([x * T.ROAD_SCALE[0], y * T.ROAD_SCALE[1]], -1), name + 'grain', 0.9, 2.0)
    c = np.abs(y - T.ROAD_H / 2) + 0.5 * n1 + 0.45 * n2
    return c < inner, c < outer


def road_normal(style):
    ramp, mid, rim = style['path']

    def draw(surf, x, y, s):
        body, edge = _across(surf, x, y, 4.6, 6.2, 'n')
        n1 = surf.noise(s, 'dab', 1.2, 3.0)
        n2 = surf.noise(s, 'dab2', 3.0, 7.0)
        p = T.Paint(x.shape, ramp, mid + STEP * (1.0 * n1 + 0.7 * n2))
        p.put(n1 + 0.5 * n2 > 1.3, ramp, mid + 2 * STEP)            # light dabs
        p.put(~body, ramp, rim + STEP * 0.6 * n1)
        p.clear(~edge)
        return p
    return draw


def road_upgraded(style):
    ramp, mid = style['plank']

    def draw(surf, x, y, s):
        rng = surf.rng('planks')
        width = T.ROAD_W / 8
        k = np.floor(x / width).astype(int) % 8
        tone = rng.normal(0, 1, 8)[k]
        reach = (rng.uniform(5.6, 7.2, 8))[k]                          # plank ends: half length across
        n1 = surf.noise(np.stack([x * 0.25, y * T.ROAD_SCALE[1] * 3], -1), 'grain', 1.0, 2.5)
        p = T.Paint(x.shape, ramp, mid + STEP * (1.2 * tone + 0.7 * n1))
        fx = (x % width) / width
        p.put(fx < 0.16, 'nut', 0.25)                                     # gap between planks
        p.put((fx > 0.16) & (fx < 0.3), ramp, mid + STEP * (2.2 + tone))  # lit plank edge
        p.clear(np.abs(y - T.ROAD_H / 2) > reach)
        return p
    return draw


def road_boat(style):
    light, lum, dark, dlum = style['boat']

    def draw(surf, x, y, s):
        fx = (x % 16) / 16
        dash = (fx > 0.12) & (fx < 0.75)
        c = np.abs(y - T.ROAD_H / 2)
        p = T.Paint(x.shape, light, lum - STEP * 2.5 * (c / 3.0))
        p.put(c > 2.6, dark, dlum)
        p.clear(~dash | (c > 4.2))
        return p
    return draw


def road_mountain(style):
    ramp, mid = style['step']

    def draw(surf, x, y, s):
        width = T.ROAD_W / 6
        fx = (x % width) / width
        k = np.floor(x / width).astype(int)
        tone = surf.rng('steps').normal(0, 1, 7)[k % 7]
        body, edge = _across(surf, x, y, 5.0, 6.4, 'm')
        n1 = surf.noise(s, 'stonegrain', 0.9, 2.2)
        # every step: lit tread falling off towards the next riser, a dark riser line
        p = T.Paint(x.shape, ramp, mid + STEP * (2.0 - 3.5 * fx + 0.8 * tone + 0.6 * n1))
        p.put(fx > 0.86, ramp, mid - 5 * STEP)
        p.put(~body, ramp, mid - 4 * STEP + STEP * n1)
        p.clear(~edge)
        return p
    return draw


ROADS = {'normal': road_normal, 'upgraded': road_upgraded, 'boat': road_boat, 'mountain': road_mountain}
