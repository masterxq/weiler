#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Contact sheets: sprites of the free world on a felt ground, enlarged, with index labels (visual review).

    sheet.py --src build/freedata/src DATA/MAP_0_Z.LST 230-244 --shadow +150 -o trees.png
    sheet.py --src build/freedata/src DATA/MBOB/ROM_Z.LST 335,337,339 --shadow +1 --grid --zoom 4 -o hut.png
    sheet.py --src build/freedata/src DATA/CBOB/ROM_BOBS.LST 279-290 --player 2 -o builder.png

Reads only the source tree the generators wrote (never the original data). Each cell shows the shadow (black 25 %
under the image, as the game composes it), the image with the player colour applied, a cross at the anchor and
optionally the map grid around it (--grid: the node, its six neighbours and the flag position SE), so anchoring and
size can be judged against the map. A cell label shows the index and the size. As a library:
contact_sheet([(label, sprite, shadow), ...]) returns a PIL image (used by tests and module previews).
"""

import argparse
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from freedata import iso, palette  # noqa: E402
from freedata.sprite import Sprite  # noqa: E402

#: Player colours of the previews (similar to the first colours of the game)
PLAYER_COLORS = [(0x2C, 0x5C, 0xD8), (0xD8, 0x2C, 0x2C), (0xE8, 0xC8, 0x20), (0x30, 0xA8, 0x40),
                 (0xA8, 0x40, 0xC8), (0xF0, 0x80, 0x20), (0x30, 0xC0, 0xC8), (0xF0, 0xF0, 0xF0)]
FELT = (0x5E, 0x9C, 0x4A)


def felt(w, h, seed=7):
    """Green felt background with fibre noise (deterministic)."""
    rng = np.random.default_rng(seed)
    base = np.array(FELT, dtype=np.float64)
    n = rng.normal(0, 1, (h, w))
    k = np.array([0.25, 0.5, 0.25])
    n = np.apply_along_axis(lambda r: np.convolve(r, k, mode='same'), 1, n)
    img = base[None, None, :] * (1 + 0.06 * n[..., None])
    return np.clip(img, 0, 255).astype(np.uint8)


def compose(sprite, shadow=None, player=PLAYER_COLORS[0]):
    """(rgb (h, w, 3) float, alpha (h, w), nx, ny) of image and shadow composed like the game (shadow only where the
    image is transparent)."""
    layers = [s for s in (sprite, shadow) if s is not None]
    x0 = min(-s.nx for s in layers)
    y0 = min(-s.ny for s in layers)
    x1 = max(s.width - s.nx for s in layers)
    y1 = max(s.height - s.ny for s in layers)
    w, h = x1 - x0, y1 - y0
    rgb = np.zeros((h, w, 3))
    alpha = np.zeros((h, w))
    if shadow is not None:
        sh = shadow.placed(w, h, -x0, -y0)
        alpha[sh.mask] = 0x40 / 255.0
    if sprite is not None:
        sp = sprite.placed(w, h, -x0, -y0)
        rgba = sp.rgba(player)
        m = rgba[..., 3] > 0
        rgb[m] = rgba[..., :3][m]
        alpha[m] = 1.0
    return rgb, alpha, -x0, -y0


def _grid(draw, ax, ay, zoom, color=(255, 255, 255, 90)):
    pts = [(0, 0)] + list(iso.NEIGHBOR_SCREEN)
    for k, (dx, dy) in enumerate(pts):
        x, y = ax + dx * zoom, ay + dy * zoom
        r = max(2, zoom)
        fill = (255, 230, 80, 200) if k == 1 + iso.SE else color
        draw.ellipse([x - r, y - r, x + r, y + r], outline=fill)
    for dx, dy in iso.NEIGHBOR_SCREEN:
        draw.line([ax, ay, ax + dx * zoom, ay + dy * zoom], fill=(255, 255, 255, 40))


def contact_sheet(cells, zoom=3, columns=8, grid=False, player=PLAYER_COLORS[0], title=None, min_cell=(48, 48)):
    """PIL image of cells [(label, sprite or None, shadow or None)]."""
    comps = [compose(s, sh, player) if (s or sh) else None for _, s, sh in cells]
    pad = 6
    if grid:
        cw = max([max(c[2], c[0].shape[1] - c[2]) for c in comps if c] + [iso.TR_W + 4]) * 2
        ch_up = max([c[3] for c in comps if c] + [iso.TR_H + 4])
        ch_dn = max([c[0].shape[0] - c[3] for c in comps if c] + [iso.TR_H + 4])
    else:
        cw = max([c[0].shape[1] for c in comps if c] + [min_cell[0]])
        ch_up = max([c[3] for c in comps if c] + [min_cell[1] // 2])
        ch_dn = max([c[0].shape[0] - c[3] for c in comps if c] + [min_cell[1] // 2])
    font = ImageFont.load_default()
    label_h = 14
    cell_w = cw * zoom + 2 * pad
    cell_h = (ch_up + ch_dn) * zoom + 2 * pad + label_h
    cols = max(1, min(columns, len(cells)))
    rows = (len(cells) + cols - 1) // cols
    head = 20 if title else 0
    W, H = cols * cell_w, rows * cell_h + head
    bg = felt(W, H)
    img = Image.fromarray(bg, 'RGB').convert('RGBA')
    draw = ImageDraw.Draw(img, 'RGBA')
    if title:
        draw.rectangle([0, 0, W, head], fill=(30, 24, 20, 255))
        draw.text((6, 4), title, fill=(240, 232, 210, 255), font=font)
    for k, ((label, s, sh), comp) in enumerate(zip(cells, comps)):
        cx = (k % cols) * cell_w
        cy = (k // cols) * cell_h + head
        draw.rectangle([cx, cy, cx + cell_w - 1, cy + cell_h - 1], outline=(0, 0, 0, 50))
        ax = cx + pad + (cw // 2 if grid else 0) * zoom
        ay = cy + pad + ch_up * zoom
        if comp is not None:
            rgb, alpha, nx, ny = comp
            if not grid:
                ax = cx + pad + (cw - rgb.shape[1]) // 2 * zoom + nx * zoom
            if grid:
                _grid(draw, ax, ay, zoom)
            big_rgb = np.repeat(np.repeat(rgb, zoom, 0), zoom, 1)
            big_a = np.repeat(np.repeat(alpha, zoom, 0), zoom, 1)
            ox, oy = ax - nx * zoom, ay - ny * zoom
            region = np.asarray(img, dtype=np.float64)
            hh, ww = big_a.shape
            sub = region[oy:oy + hh, ox:ox + ww, :3]
            a = big_a[..., None]
            sub[:] = sub * (1 - a) + big_rgb * a
            region[oy:oy + hh, ox:ox + ww, :3] = sub
            img = Image.fromarray(region.astype(np.uint8), 'RGBA')
            draw = ImageDraw.Draw(img, 'RGBA')
            draw.line([ax - 3, ay, ax + 3, ay], fill=(255, 255, 255, 160))
            draw.line([ax, ay - 3, ax, ay + 3], fill=(255, 255, 255, 160))
        size = '' if s is None else ' %dx%d' % (s.width, s.height)
        draw.text((cx + 4, cy + cell_h - label_h), '%s%s' % (label, size), fill=(255, 255, 255, 230), font=font)
    return img.convert('RGB')


# Source tree ---------------------------------------------------------------------------------------------------------

_NAME = re.compile(r'^(\d+)\.(rle|player|shadow)(?:\.[^.]*)*?\.nx(-?\d+)\.ny(-?\d+)\.bmp$')


def load_entries(folder):
    """{index: Sprite} of the bitmaps of an archive folder of the source tree."""
    out = {}
    for name in os.listdir(folder):
        m = _NAME.match(name)
        if not m:
            continue
        with Image.open(os.path.join(folder, name)) as im:
            px = np.array(im)
        out[int(m.group(1))] = Sprite(px, int(m.group(3)), int(m.group(4)), m.group(2))
    return out


def parse_indices(text):
    out = []
    for part in text.split(','):
        if '-' in part.strip('-'):
            a, b = part.split('-', 1)
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--src', default=os.path.join(HERE, '..', '..', 'build', 'freedata', 'src'),
                   help='source tree written by build.py')
    p.add_argument('archive', help='archive folder, e.g. DATA/MAP_0_Z.LST')
    p.add_argument('indices', help='e.g. 200-214 or 335,337')
    p.add_argument('--shadow', help='offset of the shadow entry (+150 for trees, +1 for buildings)')
    p.add_argument('--zoom', type=int, default=3)
    p.add_argument('--cols', type=int, default=8)
    p.add_argument('--grid', action='store_true', help='draw the map node, its neighbours and the flag position')
    p.add_argument('--player', type=int, default=0, help='player colour (0-7)')
    p.add_argument('-o', '--out', required=True)
    args = p.parse_args()
    entries = load_entries(os.path.join(args.src, args.archive))
    cells = []
    for i in parse_indices(args.indices):
        sh = entries.get(i + int(args.shadow)) if args.shadow else None
        cells.append((str(i), entries.get(i), sh))
    img = contact_sheet(cells, args.zoom, args.cols, args.grid, PLAYER_COLORS[args.player % 8],
                        title='%s %s' % (args.archive, args.indices))
    img.save(args.out)
    print('sheet: %d cells -> %s' % (len(cells), args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
