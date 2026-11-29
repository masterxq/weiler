# SPDX-License-Identifier: GPL-2.0-or-later
"""Small props around the buildings: log piles, barrels, crates, sacks, tools, emblems, fences.

All props stand on z = 0 at the origin of house space (see kit.py) and are moved into place by the caller.
"""

import math

from freedata import material as mat, mesh as M


def log_pile(m, x, y, length=16.0, r=1.7, rows=3, material='birch', along='y'):
    """A pyramid of logs; along: axis of the logs."""
    k = 0
    for row in range(rows):
        n = rows - row
        z = r + row * r * 1.72
        for i in range(n):
            off = (i - (n - 1) / 2.0) * 2 * r
            tone = mat.get(material)
            if (k * 7) % 3 == 1:
                tone = tone.variant(lo=max(0.0, tone.lo - 0.08), hi=tone.hi - 0.12)
            k += 1
            if along == 'y':
                a, b = (x + off, y - length / 2.0, z), (x + off, y + length / 2.0, z)
            else:
                a, b = (x - length / 2.0, y + off, z), (x + length / 2.0, y + off, z)
            m.add(M.tube(a, b, r, 8), tone, 'log')
            # cut ends: a light ring at the front end
            end = b if along == 'y' else a
            disc = M.disc(r * 0.8, 8)
            disc = disc.rotate('x', -90) if along == 'y' else disc.rotate('y', -90)
            m.add(disc.translate(end[0], end[1] + (0.05 if along == 'y' else 0.0), end[2]), 'birch', 'log_end',
                  edge=False)


def barrel(m, x, y, r=3.0, h=7.0, material='oak', hoops='iron', lying=False, z=0.0):
    prof = [(r * 0.85, 0.0), (r, h * 0.5), (r * 0.85, h)]
    b = M.lathe(prof, 12)
    hoop_meshes = [M.lathe([(r * 0.9 + 0.25, h * f - 0.4), (r * (0.93 if f in (0.2, 0.8) else 1.0) + 0.25,
                                                              h * f + 0.4)], 12) for f in (0.2, 0.8)]
    if lying:
        b = b.translate(0, 0, -h / 2.0).rotate('x', 90).translate(0, 0, r)
        hoop_meshes = [hm.translate(0, 0, -h / 2.0).rotate('x', 90).translate(0, 0, r) for hm in hoop_meshes]
    m.add(b.translate(x, y, z), material, 'barrel')
    for hm in hoop_meshes:
        m.add(hm.translate(x, y, z), hoops, 'hoop', edge=False)


def crate(m, x, y, s=5.0, material='birch', z=0.0, turn=0.0):
    m.add(M.box(s, s, s * 0.85, bevel=0.4).rotate('z', turn).translate(x, y, z), material, 'crate')
    m.add(M.box(s + 0.2, 0.6, s * 0.85 - 0.6).rotate('z', 45 + turn).translate(x, y, z + 0.3), 'oak', 'crate_slat',
          edge=False)


def sack(m, x, y, r=2.6, material='cream', z=0.0):
    m.add(M.lathe([(r * 0.8, 0.0), (r, r * 0.8), (r * 0.75, r * 1.7), (0.6, r * 2.1), (0.9, r * 2.5)], 10)
          .translate(x, y, z), material, 'sack')


def fence(m, pts, h=4.5, material='birch', post_r=0.6, rails=2):
    """Fence along a polyline of (x, y) house points."""
    for (x, y) in pts:
        m.add(M.tube((x, y, 0.0), (x, y, h + 0.6), post_r, 6), material, 'fence_post', thin=True)
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        for k in range(rails):
            z = h * (0.45 + 0.5 * k / max(1, rails - 1)) if rails > 1 else h * 0.8
            m.add(M.plank((xa, ya, z), (xb, yb, z), 0.9, 0.7), material, 'fence_rail', thin=True)


def emblem_disc(r=4.0, material='cream', rim='oak', depth=0.8):
    """A round sign board facing +y, standing on z = 0 (for on_face)."""
    m = M.Model()
    m.add(M.cylinder(r + 0.7, depth, 16).rotate('x', -90).translate(0, depth, r + 0.7), rim, 'emblem_rim')
    m.add(M.cylinder(r, depth, 16).rotate('x', -90).translate(0, depth + 0.35, r + 0.7), material, 'emblem')
    return m


def hanging_sign(m, x, y, z, board_w=7.0, board_h=5.0, material='cream', arm='nut', along='x'):
    """An arm sticking out of a wall at (x, y, z) towards +y with a board hanging below."""
    m.add(M.tube((x, y - 0.5, z), (x, y + board_w + 2.0, z), 0.5, 6), arm, 'sign_arm', thin=True)
    m.add(M.box(1.0, board_w, board_h, bevel=0.3).translate(x, y + board_w / 2.0 + 1.6, z - board_h - 0.6), material,
          'sign_board')


def anvil(m, x, y, z=0.0):
    m.add(M.lathe([(2.4, 0.0), (1.9, 1.0), (1.4, 3.4)], 10).translate(x, y, z), 'oak', 'anvil_block')
    m.add(M.box(5.2, 2.2, 1.6, bevel=0.3).translate(x, y, z + 3.4), 'iron', 'anvil')
    m.add(M.lathe([(1.0, 0.0), (0.0, 2.0)], 8).rotate('y', 90).translate(x + 2.5, y, z + 4.2), 'iron', 'anvil_horn')


def tool(kind, length=8.0):
    """A tool lying along +z with the handle at the origin: 'axe', 'pick', 'hammer', 'saw', 'shovel'."""
    m = M.Model()
    m.add(M.tube((0, 0, 0), (0, 0, length), 0.45, 6), 'nut' if kind != 'saw' else 'oak', 'handle', thin=True)
    if kind == 'axe':
        m.add(M.box(0.8, 3.0, 2.2, bevel=0.2).translate(0, 1.2, length - 2.2), 'iron', 'head')
    elif kind == 'pick':
        m.add(M.plank((0, -3.0, length - 0.6), (0, 3.0, length - 0.6), 1.0, 1.0), 'iron', 'head')
    elif kind == 'hammer':
        m.add(M.box(1.6, 3.6, 1.8, bevel=0.3).translate(0, 0, length - 1.8), 'iron', 'head')
    elif kind == 'shovel':
        m.add(M.box(2.6, 0.5, 3.4, bevel=0.2).translate(0, 0, length - 0.5), 'iron', 'head')
    return m


def ladder(m, p0, p1, width=3.0, material='birch'):
    """Ladder between two points (rails across the x axis of house space)."""
    import numpy as np
    a = np.array(p0, dtype=float)
    b = np.array(p1, dtype=float)
    side = np.array([width / 2.0, 0.0, 0.0])
    m.add(M.tube(tuple(a - side), tuple(b - side), 0.45, 6), material, 'ladder', thin=True)
    m.add(M.tube(tuple(a + side), tuple(b + side), 0.45, 6), material, 'ladder', thin=True)
    n = max(2, int(np.linalg.norm(b - a) / 3.0))
    for k in range(1, n):
        p = a + (b - a) * k / n
        m.add(M.tube(tuple(p - side), tuple(p + side), 0.35, 5), material, 'rung', thin=True)


def wheel(r=4.0, width=1.2, material='oak', hub='iron', spokes=6):
    """Spoked wheel in the x-z plane (axis along y), centre at the origin."""
    m = M.Model()
    m.add(M.lathe([(r - 0.9, -width / 2), (r, -width / 2), (r, width / 2), (r - 0.9, width / 2), (r - 0.9, -width / 2)],
                  18, caps=False).rotate('x', 90), material, 'rim')
    for k in range(spokes):
        a = math.pi * k / spokes
        m.add(M.tube((-r * math.cos(a), 0, -r * math.sin(a)), (r * math.cos(a), 0, r * math.sin(a)), 0.35, 5),
              material, 'spoke', thin=True)
    m.add(M.cylinder(0.9, width + 0.6, 8).translate(0, 0, -(width + 0.6) / 2).rotate('x', 90), hub, 'hub')
    return m


def ore_cart(m, x, y, load, turn=0.0):
    """Mine cart with its load ('granite', 'coal', 'iron', 'gold'), long side along x."""
    c = M.Model()
    c.add(M.box(8.0, 5.4, 3.6, bevel=0.5).translate(0, 0, 1.6), 'iron', 'cart')
    for sx in (-2.6, 2.6):
        for sy in (-2.9, 2.9):
            c.add(M.cylinder(1.3, 0.7, 10).rotate('x', 90).translate(sx, sy + (0.35 if sy > 0 else -0.35), 1.3),
                  'black', 'cart_wheel')
    for k, (px, py, r) in enumerate(((-1.8, -1.0, 1.5), (1.5, -0.8, 1.6), (0.0, 1.0, 1.7), (-2.4, 1.2, 1.2),
                                     (2.4, 1.3, 1.3), (0.2, -0.2, 1.4))):
        z = 4.2 + (0.9 if k == 5 else 0.0)
        if load == 'granite':
            c.add(M.box(2.4 * r / 1.5, 2.2 * r / 1.5, 1.8 * r / 1.5, bevel=0.3).rotate('z', 20 * k).translate(px, py,
                                                                                                          z - 1.0),
                  'stone', 'load')
        else:
            mat_name = {'coal': 'black', 'iron': mat.get('orange').variant('ore', lo=0.0, hi=0.55),
                        'gold': 'gold_metal'}[load]
            c.add(M.sphere(r, 8, smooth=False).scale(1.0, 1.0, 0.8).translate(px, py, z - r * 0.9), mat_name, 'load')
    m.extend(c.rotate('z', turn).translate(x, y, 0))
