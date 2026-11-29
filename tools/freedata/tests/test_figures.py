# SPDX-License-Identifier: GPL-2.0-or-later
"""Walking figures (AP12): every key of the groups figure, carrier, donkey and boat is planned, entry types match the
inventory, runs are byte-identical, the BOB files are complete and fit the format, the walk cycle keeps its anchor,
the donkey's saddle and the boat's stern lie under the load offsets of the game, soldier ranks differ by their
plume, and the figures face the viewer with a face."""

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

from freedata import iso, material, palette, puppet as P  # noqa: E402
from freedata.manifest import Manifest  # noqa: E402
from modules import figures  # noqa: E402
from modules.figures import carts as C, looks as L, walk  # noqa: E402
from modules.icons import people  # noqa: E402

GROUPS = ('figure', 'carrier', 'donkey', 'boat')
T = palette.TRANSPARENT

_MANIFEST = None
_JOBS = None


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
    return figures.plan(ctx)


def run_jobs(jobs):
    files = {}
    with tempfile.TemporaryDirectory() as d:
        for j in jobs:
            figures.run(j.params, d)
        for root, _, names in os.walk(d):
            for n in names:
                p = os.path.join(root, n)
                with open(p, 'rb') as f:
                    files[os.path.relpath(p, d)] = f.read()
    return files


def jobs_bob():
    global _JOBS
    if _JOBS is None:
        with tempfile.TemporaryDirectory() as d:
            _JOBS = walk.jobs_bob(d)
    return _JOBS


def ramp(name):
    m = material.get(name)
    return set(m.ramp)


class FiguresTest(unittest.TestCase):

    def test_plan_covers_groups(self):
        man = manifest()
        planned = {k for j in plan() for k in j.keys}
        wanted = {k for k in man.required if k[1] is not None and man.group(k) in GROUPS}
        self.assertEqual(sorted(wanted - planned), [])
        for archive in ('DATA/BOBS/JOBS.BOB', 'DATA/BOBS/CARRIER.BOB'):
            self.assertIn((archive, None), planned)

    def test_entries_deterministic(self):
        man = manifest()
        jobs = [j for j in plan() if j.name in ('shadows', 'donkey', 'boat', 'idle')]
        files = run_jobs(jobs)
        self.assertEqual(len(files), sum(len(j.keys) for j in jobs))
        for rel in files:
            archive, name = os.path.split(rel)
            index, kind = int(name.split('.')[0]), name.split('.')[1]
            self.assertEqual(kind, man.items(archive)[index]['t'], rel)
        again = run_jobs([j for j in jobs if j.name in ('donkey', 'idle')])
        for rel, data in again.items():
            self.assertEqual(data, files[rel], rel)

    def test_bob_files(self):
        bob = jobs_bob()
        self.assertEqual(len(bob.bodies), 96)
        self.assertEqual(len(bob.links), L.JOBS_IDS * 96)
        self.assertTrue(all(o is not None for o in bob.links))
        body, blocks = bob.block_sizes()
        self.assertLess(body, 65535)
        for b in blocks:
            self.assertLess(b, 60000)  # some room for later changes
        for sp in list(bob.bodies.values()) + bob.overlays:
            self.assertEqual(sp.width, 32)
            self.assertEqual(sp.nx, 16)
            self.assertTrue(0 < sp.ny < 256 and sp.height < 256)
        # every drawn bob id has its own pictures; nation copies and unused ids link to drawn ones
        own = {}
        for bob_id in range(L.JOBS_IDS):
            own[bob_id] = bob.links[(bob_id * 8 + 2) * 12 + 1]   # step 2, thin, SE
        drawn = [i for i, fats in L.drawn_ids() if False in fats]
        self.assertEqual(len({own[i] for i in drawn}), len(drawn))
        self.assertEqual(own[36], own[30])
        self.assertEqual(own[19], own[0])

    def test_carrier_bob(self):
        with tempfile.TemporaryDirectory() as d:
            bob = walk.carrier_bob(d)
            names = os.listdir(os.path.join(d, 'body'))
        self.assertEqual(len(names), 96)
        self.assertEqual(len(bob.links), L.CARRIER_IDS * 96)
        body, blocks = bob.block_sizes()
        self.assertLess(max([body] + blocks), 60000)

    def test_walk_anchor(self):
        """The foot stays on the anchor: the lowest row of the body rises with the hop (the rocking may lower one
        edge of the foot by a pixel), its middle does not wander."""
        r = walk.Renderer()
        for fat in (False, True):
            for d in range(6):
                x, y, w, h = r.body(fat, d, 2).box()
                rest = y + h
                self.assertTrue(1 <= rest <= 4, (fat, d, rest))   # the foot ring around the anchor, plus outline
                mids = []
                for step in range(8):
                    x, y, w, h = r.body(fat, d, step).box()
                    self.assertLessEqual(abs((y + h) - (rest - P.WALK[step].hop)), 1, (fat, d, step))
                    mids.append(x + w / 2.0)
                self.assertLessEqual(max(mids) - min(mids), 1.5, (fat, d))
        for d, src in iso.MIRROR.items():
            a, b = r.body(False, d, 2), r.body(False, src, 2)
            self.assertTrue(np.array_equal(a.pixels, b.pixels[:, ::-1]))

    def test_soldier_ranks(self):
        """Every rank shows clearly more pixels of its plume colour than the other ranks."""
        r = walk.Renderer()
        sprites = [r.overlay((30 + k, False), L.walker(30 + k), iso.SE, 2) for k in range(5)]
        plumes = [ramp(people.PLUMES[k]) if isinstance(people.PLUMES[k], str) else set(people.PLUMES[k].ramp)
                  for k in range(5)]
        for k in range(5):
            own = np.isin(sprites[k].pixels, list(plumes[k])).sum()
            self.assertGreaterEqual(own, 6, k)
            for j in range(5):
                if j != k:
                    other = np.isin(sprites[j].pixels, list(plumes[k] - plumes[j])).sum()
                    self.assertGreater(own, other + 4, (k, j))

    def test_player_colour_and_face(self):
        r = walk.Renderer()
        body = r.body(False, iso.SE, 2)
        self.assertGreater(np.isin(body.pixels, palette.PLAYER).mean(), 0.3)
        over = r.overlay((0, False), L.walker(0), iso.SE, 2)
        eyes = np.isin(over.pixels, list(ramp('black'))).sum()
        mouth = np.isin(over.pixels, list(set(P.MOUTH.ramp))).sum()
        self.assertGreaterEqual(eyes, 2)
        self.assertGreaterEqual(mouth, 1)

    def test_donkey_and_boat_loads(self):
        """The load point of the donkey's saddle and of the boat's stern is drawn at the offsets of the game."""
        for d in range(6):
            dd = C.direction_of(d)
            for step in range(8):
                # the top of the plank (the saddle) as moved by donkey()
                world = C.donkey(d, step)
                plank = [p for p in world.parts if p.name == 'plank'][0]
                top = plank.mesh.v[plank.mesh.v[:, 2] > plank.mesh.v[:, 2].max() - 1e-6].mean(axis=0)
                pr = iso.project(top)[0]
                tx, ty = C.WARE_POS_DONKEY[dd][step]
                self.assertAlmostEqual(pr[0], tx, delta=0.6)
                self.assertAlmostEqual(pr[1], ty, delta=0.6)
            boat = C.boat(d, 0)
            bench = [p for p in boat.parts if p.name == 'bench'][0]
            top = bench.mesh.v[bench.mesh.v[:, 2] > bench.mesh.v[:, 2].max() - 1e-6].mean(axis=0)
            pr = iso.project(top)[0]
            tx, ty = C.WARE_POS_BOAT[dd]
            self.assertAlmostEqual(pr[0], tx, delta=0.8)
            self.assertAlmostEqual(pr[1], ty, delta=0.8)


if __name__ == '__main__':
    unittest.main()
