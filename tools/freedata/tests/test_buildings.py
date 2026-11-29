# SPDX-License-Identifier: GPL-2.0-or-later
"""Buildings module (AP10): every key of its groups is planned, entry types match the inventory, runs are
byte-identical, and the graphics match the Roman values of the game (doors, chimneys, pennant poles, ship masts)."""

import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(ROOT, '..', '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from freedata import iso, render  # noqa: E402
from freedata.manifest import Manifest  # noqa: E402
from modules import buildings  # noqa: E402
from modules.buildings import consts as C, houses, kit, ships  # noqa: E402

GROUPS = ('building', 'flag', 'ship', 'bldanim')

_MANIFEST = None


def manifest():
    global _MANIFEST
    if _MANIFEST is None:
        ref = os.path.join(REPO, 'data', 'free', 'reference')
        _MANIFEST = Manifest(os.path.join(ref, 'inventory.json'), os.path.join(ref, 'roles.json'))
    return _MANIFEST


class Ctx:
    pass


def plan():
    ctx = Ctx()
    ctx.manifest = manifest()
    return buildings.plan(ctx)


def run_jobs(jobs):
    files = {}
    with tempfile.TemporaryDirectory() as d:
        for j in jobs:
            buildings.run(j.params, d)
        for root, _, names in os.walk(d):
            for n in names:
                p = os.path.join(root, n)
                with open(p, 'rb') as f:
                    files[os.path.relpath(p, d)] = f.read()
    return files


def screen(v):
    p = iso.project(v)
    return p[:, 0], p[:, 1]


def part_vertices(model, name):
    vs = [p.mesh.v for p in model.parts if p.name == name]
    return np.concatenate(vs) if vs else None


class BuildingsTest(unittest.TestCase):

    def test_plan_covers_groups(self):
        man = manifest()
        planned = {k for j in plan() for k in j.keys}
        wanted = {k for k in man.required if man.group(k) in GROUPS}
        self.assertEqual(sorted(wanted - planned), [])
        self.assertEqual(sorted(k for k in planned if man.group(k) not in GROUPS), [])

    def test_entries(self):
        man = manifest()
        jobs = [j for j in plan() if j.name in ('bld_17', 'bld_31', 'bld_10', 'flags', 'smoke', 'ship_sailing',
                                                 'military')]
        files = run_jobs(jobs)
        self.assertEqual(len(files), sum(len(j.keys) for j in jobs))
        for rel in files:
            archive, name = os.path.split(rel)
            index, kind = int(name.split('.')[0]), name.split('.')[1]
            self.assertEqual(kind, man.items(archive)[index]['t'], rel)
        again = run_jobs([j for j in jobs if j.name in ('bld_17', 'flags')])
        for rel, data in again.items():
            self.assertEqual(data, files[rel], rel)

    def test_doors_on_the_door_point(self):
        """The open door ends at the door point (d, d) where the game lets the figures vanish."""
        for t in C.TYPES:
            h = houses.make(t)
            d = C.DOOR[t]
            x, y = screen(part_vertices(h.placed('door'), 'opening'))
            self.assertLessEqual(abs(y.max() - d), 2.0, t)
            self.assertLessEqual(abs((x.min() + x.max()) / 2.0 - d), 2.0, t)

    def test_chimneys_and_poles(self):
        """Chimney tops at BUILDING_SMOKE_CONSTS, pennant poles at TROOPS_FLAG_OFFSET."""
        for t, (_, (sx, sy)) in C.SMOKE.items():
            m = houses.make(t).placed('model')
            v = part_vertices(m, 'chimney_cap')
            if v is None:
                v = part_vertices(m, 'furnace_rim')
            x, y = screen(v)
            top = y.min()
            self.assertLessEqual(abs((x.min() + x.max()) / 2.0 - sx), 1.5, t)
            self.assertLessEqual(abs(top - sy), 3.0, t)
        for t, (sx, sy) in C.TROOPS_FLAG.items():
            m = houses.make(t).placed('model')
            x, y = screen(part_vertices(m, 'pole'))
            self.assertLessEqual(abs((x.min() + x.max()) / 2.0 - sx), 1.5, t)
            self.assertLessEqual(abs(y.min() - (sy - 4)), 2.0, t)

    def test_ship_masts(self):
        """The pennant of noShip (SHIPS_FLAG_POS) hangs at the mast top in every direction."""
        for sailing in (False, True):
            for d in range(6):
                m = ships.ship(sailing, d).turn(iso.DIR_YAW[d])
                x, y = screen(part_vertices(m, 'mast'))
                fx, fy = ships.FLAG_POS[1 if sailing else 0][(d + 3) % 6]
                self.assertLessEqual(abs((x.min() + x.max()) / 2.0 - fx), 1.5, (sailing, d))
                self.assertLessEqual(abs(y.min() - fy), 2.5, (sailing, d))

    def test_sizes(self):
        """Huts, houses and castles are clearly different in size."""
        widths = {'hut': [], 'house': [], 'castle': []}
        for t in C.TYPES:
            size = C.SIZE[t]
            if size in widths:
                widths[size].append(render.sprite(houses.make(t).placed('model')).width)
        mean = {k: sum(v) / len(v) for k, v in widths.items()}
        self.assertLess(mean['hut'] * 1.15, mean['house'])
        self.assertLess(mean['house'] * 1.25, mean['castle'])


if __name__ == '__main__':
    unittest.main()
