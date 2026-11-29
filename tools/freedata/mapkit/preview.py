# SPDX-License-Identifier: GPL-2.0-or-later
"""PNG preview of a map from its layers: left the landscape (terrain shaded by the relief, trees, stone piles,
deposits, fish, animals, headquarters, harbors, named places), right the approximate building quality."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import analyze, s2
from .geom import Grid, ROW

COLORS = {
    'savannah': (176, 172, 92), 'mountain1': (128, 118, 108), 'snow': (240, 242, 248), 'swamp': (78, 96, 66),
    'desert1': (214, 196, 142), 'water': (58, 108, 168), 'desert2': (200, 180, 128), 'meadow1': (92, 146, 66),
    'meadow2': (106, 160, 72), 'meadow3': (84, 136, 60), 'mountain2': (118, 110, 104), 'mountain3': (140, 128, 112),
    'mountain4': (110, 104, 100), 'steppe': (186, 176, 116), 'flowers': (124, 168, 88),
    'mountainmeadow': (122, 138, 92),
}
BQ_COLORS = {analyze.FLAG: (205, 205, 200), analyze.MINE: (120, 120, 130), analyze.HUT: (236, 200, 60),
             analyze.HOUSE: (150, 204, 70), analyze.CASTLE: (40, 150, 50), analyze.HARBOR: (40, 90, 230)}
PLAYER = [(220, 40, 40), (40, 80, 230), (240, 200, 0), (30, 170, 70), (200, 60, 200), (0, 190, 200), (240, 140, 0)]
RES = {'coal': (25, 25, 25), 'iron': (190, 90, 50), 'gold': (250, 210, 30), 'granite': (235, 235, 235)}


def _font(size):
    for name in ('DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def render(meta, layers, path, scale=8):
    w, h = meta['width'], meta['height']
    g = Grid(w, h)
    sx, sy = float(scale), scale * ROW
    margin = 8
    head = 34
    pw = int((w + 1) * sx) + 2 * margin
    ph = int((h + 1) * sy) + 2 * margin
    img = Image.new('RGB', (pw * 2, ph + head + 50), (30, 30, 34))
    dr = ImageDraw.Draw(img)
    z = layers['z'].astype(float)
    t1 = layers['t1'] & s2.TERRAIN_MASK
    t2 = layers['t2'] & s2.TERRAIN_MASK

    def pos(x, y, ox=0):
        return (ox + margin + (x + 0.5 * (y & 1)) * sx, head + margin + y * sy)

    def tri(ox, dim=1.0):
        for y in range(h):
            for x in range(w):
                u = x + 0.5 * (y & 1)
                p0 = (ox + margin + u * sx, head + margin + y * sy)
                psw = (p0[0] - 0.5 * sx, p0[1] + sy)
                pse = (p0[0] + 0.5 * sx, p0[1] + sy)
                pe = (p0[0] + sx, p0[1])
                ex, ey = g.neighbour(x, y, 3)
                swx, swy = g.neighbour(x, y, 5)
                sex, sey = g.neighbour(x, y, 4)
                for tid, poly, west, east, north, south in (
                        (t1[y, x], (p0, psw, pse), z[swy, swx], z[sey, sex], z[y, x], (z[swy, swx] + z[sey, sex]) / 2),
                        (t2[y, x], (p0, pse, pe), z[y, x], z[ey, ex], (z[y, x] + z[ey, ex]) / 2, z[sey, sex])):
                    name = s2.BY_ID.get(int(tid), 'water')
                    c = COLORS.get(name, (255, 0, 255))
                    shade = np.clip(1.0 + 0.06 * ((east - west) + (south - north)), 0.65, 1.35) * dim
                    if name == 'water':
                        shade = dim
                    dr.polygon(poly, fill=tuple(int(min(255, v * shade)) for v in c))

    tri(0)
    tri(pw, 0.55)
    ot, oi, res, an = layers['objtype'], layers['objinfo'], layers['res'], layers['animal']
    for y in range(h):
        for x in range(w):
            px, py = pos(x, y)
            r = res[y, x]
            for t, code in s2.R_MINE.items():
                if code < r < code + 8:
                    a = 0.6 + 0.2 * (r - code) / 7.0
                    dr.rectangle((px - a, py - a, px + a, py + a), fill=RES[t])
            if r == s2.R_FISH and (x + y) % 2 == 0:
                dr.point((px, py), fill=(150, 200, 240))
            o = ot[y, x]
            if o in (0xC4, 0xC5, 0xC6):
                dr.ellipse((px - 2, py - 3, px + 2, py + 1), fill=(24, 78, 30), outline=(14, 50, 18))
            elif o in (s2.OT_DECO, 0xC9):
                dr.point((px + 1, py), fill=(170, 210, 120))
            elif o in s2.OT_GRANITE:
                k = 1 + oi[y, x] / 3.0
                dr.polygon(((px, py - k), (px + k, py), (px, py + k), (px - k, py)), fill=(200, 200, 205),
                           outline=(90, 90, 95))
            if an[y, x]:
                dr.point((px, py + 1), fill=(120, 60, 20) if an[y, x] != s2.ANIMALS['duck'] else (250, 250, 250))
    bq, = (analyze.building_quality(g, layers, [tuple(p) for p in meta['hqs']]),)
    for y in range(h):
        for x in range(w):
            q = int(bq[y, x])
            if q in BQ_COLORS:
                px, py = pos(x, y, pw)
                k = 1.0 if q == analyze.FLAG else 2.2
                dr.rectangle((px - k, py - k, px + k, py + k), fill=BQ_COLORS[q])
    font = _font(14)
    small = _font(11)
    for ox in (0, pw):
        for i, (x, y) in enumerate(meta['hqs']):
            px, py = pos(x, y, ox)
            c = PLAYER[i % len(PLAYER)]
            dr.rectangle((px - 5, py - 5, px + 5, py + 5), fill=c, outline=(0, 0, 0))
            dr.text((px + 7, py - 8), 'P%d' % i, fill=(255, 255, 255), font=font, stroke_width=2,
                    stroke_fill=(0, 0, 0))
        for x, y in meta.get('harbors', []):
            px, py = pos(x, y, ox)
            dr.ellipse((px - 5, py - 5, px + 5, py + 5), outline=(255, 255, 255), width=2)
            dr.line((px, py - 4, px, py + 4), fill=(255, 255, 255), width=1)
    for name, x, y in meta.get('labels', []):
        px, py = pos(x, y)
        dr.text((px, py), name, fill=(255, 255, 255), font=small, anchor='mm', stroke_width=2, stroke_fill=(0, 0, 0))
    title = '%s  %dx%d, %d players  (%s)' % (meta['title'], w, h, meta['players'], meta.get('map', ''))
    dr.text((margin, 8), title, fill=(255, 255, 255), font=font)
    dr.text((pw + margin, 8), 'building quality (approx.)', fill=(255, 255, 255), font=font)
    ly = head + ph + 6
    x0 = margin
    for label, c in (('coal', RES['coal']), ('iron', RES['iron']), ('gold', RES['gold']), ('granite', RES['granite']),
                     ('tree', (24, 78, 30)), ('stones', (200, 200, 205)), ('fish', (150, 200, 240)),
                     ('animal', (120, 60, 20)), ('harbor: ring', (255, 255, 255))):
        dr.rectangle((x0, ly + 3, x0 + 9, ly + 12), fill=c, outline=(0, 0, 0))
        dr.text((x0 + 13, ly), label, fill=(230, 230, 230), font=small)
        x0 += 22 + int(dr.textlength(label, font=small))
    x0 = margin
    ly += 20
    dr.text((x0, ly), 'building quality:', fill=(230, 230, 230), font=small)
    x0 += 8 + int(dr.textlength('building quality:', font=small))
    for label, q in (('castle', analyze.CASTLE), ('house', analyze.HOUSE), ('hut', analyze.HUT),
                     ('mine', analyze.MINE), ('harbor', analyze.HARBOR), ('flag', analyze.FLAG)):
        dr.rectangle((x0, ly + 3, x0 + 9, ly + 12), fill=BQ_COLORS[q], outline=(0, 0, 0))
        dr.text((x0 + 13, ly), label, fill=(230, 230, 230), font=small)
        x0 += 22 + int(dr.textlength(label, font=small))
    img.save(path)
