# SPDX-License-Identifier: GPL-2.0-or-later
"""Placeholders for every required entry that no other module draws (tools/freedata/PLAN.md AP3).

Simple shapes in the size of the visible box of the inventory, colored by role group (trees green cones, buildings
blocks with a roof, figures cones with a head, icons framed squares, ...), a band of player color in player bitmaps,
ellipses as shadows, a terrain atlas with one color per terrain kind (water and lava on their color cycles), short
knocks as sounds and a minimal XMIDI. Everything is deterministic (the variation comes from the index).

Only the box is filled, never the whole canvas: a full 320x200 player canvas is too large for the format, and the
packer cuts the transparent border anyway.
"""

import os
import re
import zlib

import numpy as np

from freedata import bmpio, palette, wav, world
from freedata.manifest import Job

NAME = 'placeholder'
PLACEHOLDER = True

INK = palette.shade('ink', 0.0)
T = palette.TRANSPARENT
#: Transparent index of LBM textures: libsiedler2 (LoadLBM) makes index 0 transparent in S2 LBMs, not 254
LBM_T = palette.BLACK

# group -> (shape, main range, accent range)
STYLE = {
    'tree': ('tree', 'felt', 'oak'),
    'stone': ('blob', 'stone', 'stone'),
    'field': ('field', 'gold', 'felt'),
    'animal': ('animal', 'nut', 'skin'),
    'deco': ('blob', 'sand', 'paint'),
    'fire': ('flame', 'orange', 'roof'),
    'sign': ('sign', 'paint', 'oak'),
    'building': ('house', 'birch', 'roof'),
    'flag': ('flag', 'player', 'oak'),
    'ship': ('boat', 'nut', 'birch'),
    'boat': ('boat', 'nut', 'birch'),
    'bldanim': ('blob', 'stone', 'roof'),
    'icon': ('icon', 'birch', 'roof'),
    'ware': ('icon', 'gold', 'paint'),
    'job': ('icon', 'blue', 'skin'),
    'figure': ('figure', 'blue', 'skin'),
    'work': ('figure', 'oak', 'skin'),
    'fight': ('figure', 'roof', 'skin'),
    'carrier': ('figure', 'blue', 'skin'),
    'donkey': ('animal', 'stone', 'nut'),
    'ui': ('portrait', 'birch', 'skin'),
    'unused': ('checker', 'ink', 'ink'),
    None: ('blob', 'paint', 'ink'),
}

# Ranges that can carry a varying hue (icons of wares and jobs, objects without a group)
HUES = ['roof', 'orange', 'gold', 'felt', 'leaf', 'blue', 'nut', 'stone', 'sand', 'birch']


def _slug(text):
    return re.sub(r'[^A-Za-z0-9]+', '_', text).strip('_')


# ---------------------------------------------------------------------------------------------------------------------
# Plan


def plan(ctx):
    jobs = []
    by_chunk = {}
    for key in ctx.unclaimed:
        archive, index = key
        if index is None:
            arch = ctx.manifest.archives[archive]
            if arch.get('kind') == 'bob':
                params = {'archive': archive, 'bodies': arch['bodies'], 'links': arch['links'],
                          'carrier': archive.endswith('CARRIER.BOB')}
            else:
                params = {'archive': archive, 'items': arch['items'], 'atlas': ctx.world.get(archive)}
            jobs.append(Job(_slug(archive), [key], params))
            continue
        role = ctx.manifest.roles.find(archive, index)
        # One job per role: claiming some entries later only reruns the jobs of the roles concerned
        chunk = (archive, role['from'] if role else -1)
        by_chunk.setdefault(chunk, []).append((key, role))
    for (archive, first), entries in sorted(by_chunk.items()):
        items = []
        for (arch, index), role in entries:
            it = dict(ctx.manifest.items(arch)[index])
            it['group'] = role['group'] if role else None
            if it['t'] == 'sound':
                it['rate'] = ctx.sound_rates.get(index, wav.DEFAULT_RATE)
            items.append(it)
        name = '%s_%s' % (_slug(archive), first if first >= 0 else 'misc')
        jobs.append(Job(name, [k for k, _ in entries], {'archive': archive, 'items': items}))
    return jobs


# ---------------------------------------------------------------------------------------------------------------------
# Run


def run(params, out):
    archive = params['archive']
    folder = os.path.join(out, archive)
    if 'bodies' in params:
        _bob(params, folder)
    elif archive.upper().endswith('.LBM'):
        _atlas(params, folder)
    else:
        for it in params['items']:
            _entry(it, folder)


def _rng(*parts):
    return np.random.default_rng(zlib.crc32(repr(parts).encode()))


def _entry(it, folder):
    i, t = it['i'], it['t']
    if t == 'sound':
        if it.get('st') == 'wave':
            # Pitch from the index so that different events sound different
            freq = 220.0 * 2 ** (((i * 5) % 24) / 12.0)
            wav.write_wav(os.path.join(folder, '%04d.wav' % i), wav.knock(it['rate'], freq), it['rate'])
        else:
            bmpio.write_file(os.path.join(folder, '%04d.xmi' % i), wav.minimal_xmidi())
    elif t == 'font':
        _font(it, folder)
    elif t in ('rle', 'player', 'shadow', 'bitmap'):
        px = _bitmap(it)
        bmpio.write_entry(folder, i, t, px, it['nx'], it['ny'])
    else:
        raise ValueError('placeholder: no placeholder for type %s (%s %d)' % (t, folder, i))


def _bitmap(it):
    w, h, nx, ny = it['w'], it['h'], it['nx'], it['ny']
    t, group, i = it['t'], it.get('group'), it['i']
    px = bmpio.canvas(w, h)
    bx, by, bw, bh = it.get('box', [-nx, -ny, w, h])
    x0, y0 = max(0, nx + bx), max(0, ny + by)
    x1, y1 = min(w, nx + bx + bw), min(h, ny + by + bh)
    if x1 <= x0 or y1 <= y0:
        px[min(ny, h - 1) if 0 <= ny else 0, min(max(nx, 0), w - 1)] = palette.SHADOW if t == 'shadow' else INK
        return px
    region = px[y0:y1, x0:x1]
    if t == 'shadow':
        mask = _ellipse(region.shape)
        if not mask.any():
            mask[:] = True
        region[mask] = palette.SHADOW
        return px
    if t == 'bitmap':
        region[:] = palette.indices('cream')[0]  # uncompressed bitmaps keep 254: no transparency at all
    shape, main, accent = STYLE.get(group, STYLE[None])
    if group in ('ware', 'job', None, 'deco'):
        main = HUES[(i * 3) % len(HUES)]
    _draw(region, shape, main, accent, i, player=(t == 'player'))
    return px


# Shapes ---------------------------------------------------------------------------------------------------------------


def _uv(shape):
    h, w = shape
    v, u = np.mgrid[0:h, 0:w].astype(np.float64)
    return (u + 0.5) / w, (v + 0.5) / h


def _ellipse(shape, cu=0.5, cv=0.5, ru=0.5, rv=0.5):
    u, v = _uv(shape)
    return ((u - cu) / ru) ** 2 + ((v - cv) / rv) ** 2 <= 1.0


def _fill(region, mask, rng_name, v_shade=True, base=0.55):
    """Fill with a range, lighter at the top."""
    if not mask.any():
        return
    if v_shade:
        _, v = _uv(region.shape)
        t = np.clip(base + 0.3 - 0.45 * v, 0, 1)
    else:
        t = np.full(region.shape, base)
    idx = np.array(palette.indices(rng_name)) if rng_name != 'player' else np.array(palette.PLAYER[::-1])
    sel = np.minimum((t * len(idx)).astype(int), len(idx) - 1)
    region[mask] = idx[sel][mask]


def _outline(region, mask):
    """1 px ink outline around the mask (inside)."""
    if region.shape[0] < 3 or region.shape[1] < 3:
        return
    inner = mask.copy()
    inner[1:, :] &= mask[:-1, :]
    inner[:-1, :] &= mask[1:, :]
    inner[:, 1:] &= mask[:, :-1]
    inner[:, :-1] &= mask[:, 1:]
    inner[0, :] = inner[-1, :] = False
    inner[:, 0] = inner[:, -1] = False
    region[mask & ~inner] = INK


def _player_band(region, mask, v0=0.45, v1=0.62):
    u, v = _uv(region.shape)
    band = mask & (v >= v0) & (v < v1)
    if not band.any():
        band = mask & (v >= 0.3)
    region[band & (u < 0.4)] = palette.PLAYER[0]
    region[band & (u >= 0.4) & (u < 0.7)] = palette.PLAYER[1]
    region[band & (u >= 0.7)] = palette.PLAYER[2]


def _draw(region, shape, main, accent, i, player):
    u, v = _uv(region.shape)
    phase = (i % 8) / 8.0
    all_mask = np.zeros(region.shape, bool)
    if shape == 'tree':
        sway = (abs(phase - 0.5) - 0.25) * 0.12
        trunk = (np.abs(u - 0.5) < 0.09) & (v > 0.7)
        crown = (v < 0.82) & (np.abs(u - 0.5 - sway * (1 - v)) <= 0.46 * (v / 0.82) + 0.04)
        _fill(region, trunk, accent, base=0.35)
        _fill(region, crown, main)
        all_mask = trunk | crown
    elif shape == 'house':
        walls = (v >= 0.42) & (u >= 0.08) & (u <= 0.92)
        roof = (v < 0.5) & (np.abs(u - 0.5) <= 0.5 * (v / 0.5))
        door = (v >= 0.7) & (np.abs(u - 0.5) < 0.1)
        _fill(region, walls, main)
        _fill(region, roof, accent, base=0.5)
        all_mask = walls | roof
        _outline(region, all_mask)
        region[door] = palette.shade('nut', 0.2)
        if player:
            flag = (u > 0.78) & (v < 0.25)
            region[flag] = palette.PLAYER[1]
        return
    elif shape == 'figure':
        tool_u = 0.5 + 0.38 * np.cos(phase * 2 * np.pi)
        body = (v >= 0.3) & (np.abs(u - 0.5) <= 0.12 + 0.26 * (v - 0.3) / 0.7)
        head = _ellipse(region.shape, 0.5, 0.17, 0.2, 0.15)
        tool = (np.abs(u - tool_u) < 0.08) & (v > 0.25) & (v < 0.6)
        _fill(region, body, main)
        _fill(region, head, accent, v_shade=False, base=0.7)
        _fill(region, tool & ~body, 'stone', v_shade=False, base=0.35)
        all_mask = body | head | (tool & ~body)
        if player:
            _player_band(region, body, 0.5, 0.68)
        _outline(region, all_mask)
        return
    elif shape == 'animal':
        body = _ellipse(region.shape, 0.5, 0.6, 0.42, 0.3)
        head = _ellipse(region.shape, 0.2 + 0.6 * (i % 2), 0.32, 0.18, 0.18)
        legs = (v > 0.8) & ((np.abs(u - 0.3) < 0.06) | (np.abs(u - 0.7) < 0.06))
        _fill(region, body | legs, main)
        _fill(region, head, accent, v_shade=False, base=0.5)
        all_mask = body | head | legs
    elif shape == 'field':
        mask = _ellipse(region.shape, 0.5, 0.55, 0.5, 0.45)
        _fill(region, mask, main)
        stripes = mask & ((np.floor(u * 8 + v * 4) % 2) == 0)
        _fill(region, stripes, accent, base=0.45)
        all_mask = mask
    elif shape == 'flame':
        flick = 0.06 * np.sin(phase * 2 * np.pi)
        mask = (np.abs(u - 0.5 - flick * (1 - v)) <= 0.45 * v ** 0.7) & (v > 0.05)
        _fill(region, mask, main, base=0.75)
        inner = (np.abs(u - 0.5) <= 0.2 * v) & (v > 0.4)
        _fill(region, inner & mask, 'gold', v_shade=False, base=0.85)
        all_mask = mask
    elif shape == 'sign':
        post = (np.abs(u - 0.5) < 0.1) & (v > 0.4)
        plate = (v < 0.5) & (u > 0.1) & (u < 0.9)
        _fill(region, post, accent, base=0.35)
        region[plate] = palette.indices('paint')[i % 8]
        all_mask = post | plate
    elif shape == 'flag':
        pole = (u < 0.22) & (u >= 0.08)
        cloth = (u >= 0.22) & (v < 0.5 + 0.08 * np.sin((u + phase) * 2 * np.pi))
        _fill(region, pole, accent, base=0.35)
        region[cloth] = palette.PLAYER[1] if player else palette.indices('paint')[i % 8]
        region[cloth & (v < 0.18)] = palette.PLAYER[0] if player else palette.indices('paint')[(i + 1) % 8]
        all_mask = pole | cloth
    elif shape == 'boat':
        hull = (v >= 0.55) & (np.abs(u - 0.5) <= 0.5 - 0.3 * (v - 0.55) / 0.45)
        mast = (np.abs(u - 0.5) < 0.05) & (v < 0.6)
        sail = (v < 0.5) & (v > 0.08) & (u > 0.53) & (u < 0.53 + 0.35 * (v / 0.5))
        _fill(region, hull, main)
        _fill(region, mast, main, base=0.3)
        _fill(region, sail, accent, v_shade=False, base=0.9)
        all_mask = hull | mast | sail
        if player:
            _player_band(region, hull, 0.6, 0.75)
    elif shape == 'icon':
        frame = np.ones(region.shape, bool)
        _fill(region, frame, main, base=0.45)
        sym = _ellipse(region.shape, 0.5, 0.5, 0.3, 0.3)
        _fill(region, sym, accent if accent != 'paint' else 'cream', v_shade=False, base=0.7)
        region[sym & (np.abs(u - 0.5) < 0.08)] = palette.indices('paint')[i % 8]
        all_mask = frame
    elif shape == 'portrait':
        body = (v >= 0.55) & (np.abs(u - 0.5) <= 0.15 + 0.3 * (v - 0.55) / 0.45)
        head = _ellipse(region.shape, 0.5, 0.38, 0.17, 0.13)
        hat = (v < 0.3) & (v > 0.12) & (np.abs(u - 0.5) < 0.2 * (v - 0.1) / 0.2)
        _fill(region, body, HUES[i % len(HUES)])
        _fill(region, head, accent, v_shade=False, base=0.6)
        region[hat] = palette.indices('paint')[i % 8]
        all_mask = body | head | hat
        _outline(region, all_mask)
        if player:
            _player_band(region, body)
        return
    elif shape == 'checker':
        mask = np.ones(region.shape, bool)
        h, w = region.shape
        yy, xx = np.mgrid[0:h, 0:w]
        region[mask] = np.where(((xx // 4 + yy // 4) % 2) == 0, palette.shade('ink', 0.45),
                                palette.shade('ink', 0.65))[mask]
        all_mask = mask
    else:  # blob
        mask = _ellipse(region.shape, 0.5, 0.55, 0.48, 0.44)
        if not mask.any():
            mask = np.ones(region.shape, bool)
        _fill(region, mask, main)
        hi = _ellipse(region.shape, 0.4, 0.4, 0.12, 0.1) & mask
        _fill(region, hi, accent, v_shade=False, base=0.8)
        all_mask = mask
    if player:
        _player_band(region, all_mask)
    _outline(region, all_mask)


def _font(it, folder):
    i, dx, dy = it['i'], it['dx'], it['dy']
    glyph_dir = os.path.join(folder, '%04d.dx%d.dy%d.fon' % (i, dx, dy))
    w, h = max(1, dx - 2), max(1, dy - 2)
    for code in range(32, 32 + it['glyphs']):
        px = bmpio.canvas(w, h)
        if code != 32:
            px[1:-1, :] = INK
            px[2:-2, 1:-1] = palette.shade('ink', 0.9)
        bmpio.write_bmp(os.path.join(glyph_dir, '%d.player.bmp' % code), px)


# Terrain atlas ------------------------------------------------------------------------------------------------------


def _terrain_range(t):
    """(range, base) of a terrain by kind and name."""
    name, kind = t['name'].lower(), t['kind']
    if kind == 'water':
        return 'water', None
    if kind == 'lava':
        return 'glow', None
    if kind == 'snow' or 'snow' in name or 'ice' in name:
        return 'ink', 0.92
    if kind == 'mountain':
        if 'meadow' in name:
            return 'leaf', 0.4
        return 'stone', 0.45 + 0.08 * (int(re.sub(r'\D', '', name) or 1) % 4)
    if 'desert' in name or 'steppe' in name:
        return 'sand', 0.65
    if 'savannah' in name or 'wasteland' in name:
        return 'gold', 0.5
    if 'swamp' in name or 'tundra' in name or 'taiga' in name:
        return 'felt', 0.2
    if 'flower' in name:
        return 'leaf', 0.55
    return 'felt', 0.4 + 0.07 * (int(re.sub(r'\D', '', name) or 1) % 4)


def _noisy(shape, rng_name, base, rng, spread=0.12):
    t = np.clip(base + rng.normal(0, spread / 2, shape), 0, 1)
    idx = np.array(palette.indices(rng_name))
    return idx[np.minimum((t * len(idx)).astype(int), len(idx) - 1)]


def _atlas(params, folder):
    img = np.full((256, 256), palette.shade('sand', 0.5), dtype=np.uint8)
    atlas = params.get('atlas') or {'terrains': [], 'edges': [], 'roads': []}
    archive = params['archive']
    # Background: neutral noise so that unused parts are not empty
    img[:] = _noisy(img.shape, 'sand', 0.45, _rng(archive, 'bg'))
    colors = {}
    for t in atlas['terrains']:
        x0, y0, x1, y1 = world.rect(t['pos'])
        rng = _rng(archive, t['name'])
        rname, base = _terrain_range(t)
        h, w = y1 - y0, x1 - x0
        if rname in ('water', 'glow'):
            # Diagonal bands over the cycle indices: the palette animation moves them like waves
            yy, xx = np.mgrid[0:h, 0:w]
            idx = palette.indices(rname)
            phase = (xx + 2 * yy + rng.integers(0, 2, (h, w))) // 3
            img[y0:y1, x0:x1] = np.array(idx)[phase % len(idx)]
        else:
            img[y0:y1, x0:x1] = _noisy((h, w), rname, base, rng)
        colors.setdefault(t['edgeType'], (rname, base))
    for e in atlas['edges']:
        x0, y0, x1, y1 = world.rect(e['pos'])
        rname, base = colors.get(e['name'], ('sand', 0.5))
        h, w = y1 - y0, x1 - x0
        rng = _rng(archive, 'edge', e['name'])
        if rname in ('water', 'glow'):
            strip = np.full((h, w), palette.indices(rname)[2], dtype=np.uint8)
        else:
            strip = _noisy((h, w), rname, base, rng).astype(np.uint8)
        yy, xx = np.mgrid[0:h, 0:w]
        # Opaque along the border (top), ragged towards the tip (bottom)
        limit = h * 0.45 + h * 0.2 * np.sin(xx * 0.7) + rng.integers(-1, 2, (h, w))
        strip[yy > limit] = LBM_T
        img[y0:y1, x0:x1] = strip
    road_style = {'normal': ('sand', 0.75), 'upgraded': ('oak', 0.55), 'boat': ('blue', 0.6),
                  'mountain': ('stone', 0.6)}
    for r in atlas['roads']:
        x0, y0, x1, y1 = world.rect(r['pos'])
        rname, base = road_style.get(r['name'], ('sand', 0.6))
        h, w = y1 - y0, x1 - x0
        strip = _noisy((h, w), rname, base, _rng(archive, 'road', r['name']), 0.18).astype(np.uint8)
        yy, xx = np.mgrid[0:h, 0:w]
        if r['name'] == 'boat':
            strip[(xx // 6) % 2 == 1] = LBM_T
        strip[(yy < 3) | (yy >= h - 3)] = LBM_T
        if r['name'] == 'mountain':
            strip[(xx % 8 == 0) & (yy >= 3) & (yy < h - 3)] = palette.shade('stone', 0.2)
        img[y0:y1, x0:x1] = strip
    bmpio.write_bmp(os.path.join(folder, '0000.bmp'), img)
    lines = ['Palette animations V1']
    for it in params['items']:
        if it['t'] != 'palanim':
            continue
        active = bool(it['active']) and it['rate'] > 0
        lines.append('%d\t%d\t%s\tforwards\t%d\t%d' % (it['i'], it['rate'] if active else 0,
                                                     'active' if active else 'inactive', it['first'], it['last']))
    bmpio.write_file(os.path.join(folder, 'paletteanims.txt'), ('\n'.join(lines) + '\n').encode())


# BOB ----------------------------------------------------------------------------------------------------------------

OVERLAY_H, OVERLAY_NY = 10, 18
CARRIER_H, CARRIER_NY = 15, 23


def _bob(params, folder):
    carrier = params['carrier']
    for n, b in enumerate(params['bodies']):
        fat, d, s = n // 48, n // 8 % 6, n % 8
        h, ny = max(b['h'], 2), b['ny']
        px = bmpio.canvas(32, h)
        top = max(0, ny - 11)
        region = px[top:min(h, ny + 1), :]
        rh, rw = region.shape
        u, v = _uv(region.shape)
        half = (4.5 if fat else 3.5) / 32
        hop = 0.02 * (s % 2)
        body = (np.abs(u - 0.5) <= 1.5 / 32 + half * v) & (v > hop)
        _fill(region, body, 'blue' if not carrier else 'oak')
        _player_band(region, body, 0.35, 0.6)
        # Facing side: a light stripe (E, SE, NE right; W, SW, NW left)
        side = 1 if d in (0, 1, 5) else -1
        region[body & (np.abs(u - 0.5 - side * half * 0.6) < 1.0 / 32) & (v > 0.6)] = palette.shade('cream', 0)
        _outline(region, body)
        bmpio.write_bmp(os.path.join(folder, 'body', 'f%d_d%d_s%d.ny%d.bmp' % (fat, d, s, ny)), px)
    ids = params['links'] // 96
    h, ny = (CARRIER_H, CARRIER_NY) if carrier else (OVERLAY_H, OVERLAY_NY)
    for bob_id in range(ids):
        for d in range(6):
            px = bmpio.canvas(32, h)
            head_top = h - OVERLAY_H
            head = px[head_top + 2:h, 11:21]
            m = _ellipse(head.shape)
            _fill(head, m, 'skin', v_shade=False, base=0.7)
            _outline(head, m)
            hat_range = HUES[bob_id % len(HUES)]
            hat = px[head_top:head_top + 4, 10:22]
            hat[:] = palette.shade(hat_range, 0.35 + 0.15 * ((bob_id // len(HUES)) % 4))
            hat[0, :] = INK
            side = 1 if d in (0, 1, 5) else -1
            px[head_top + 5, 16 + side * 3] = INK  # eye towards the walking direction
            if carrier:
                ware = px[0:head_top, 12:20]
                ware[:] = palette.shade(HUES[(bob_id * 3) % len(HUES)], 0.55)
                _outline(ware, np.ones(ware.shape, bool))
            bmpio.write_bmp(os.path.join(folder, 'overlay', '%04d.ny%d.bmp' % (bob_id * 6 + d, ny)), px)
    lines = []
    for sprite in range(params['links']):
        d, fat, step, bob_id = sprite % 6, (sprite // 6) % 2, (sprite // 12) % 8, sprite // 96
        offset = -1 if step % 4 in (1, 2) else 0
        lines.append('%d\t%d\t%d' % (sprite, bob_id * 6 + d, offset))
    bmpio.write_file(os.path.join(folder, 'links.txt'), ('\n'.join(lines) + '\n').encode())
