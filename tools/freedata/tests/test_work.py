# SPDX-License-Identifier: GPL-2.0-or-later
"""Work and fight animations (AP13): every own key of the groups work and fight is planned (the other nations'
fight frames are copies), entry types match the inventory, runs are byte-identical, figures keep their anchor over
an animation, the mirrored fighters and anglers are exact mirror images, fight frames stand at the fight sides, the
miller stays in place between sitting down and sleeping."""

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

from freedata import palette  # noqa: E402
from freedata.manifest import Manifest  # noqa: E402
from modules import work  # noqa: E402
from modules.work import crafts, field, fight  # noqa: E402

ROM_BOBS = work.ROM_BOBS
T = palette.TRANSPARENT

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
    return work.plan(ctx)


def foot(sp):
    """(x, y) of the centre of the lowest row of the player coloured skirt, relative to the anchor."""
    ys, xs = np.nonzero(np.isin(sp.pixels, palette.PLAYER))
    y = ys.max()
    row = xs[ys == y]
    return (row.min() + row.max()) / 2.0 - sp.nx, y - sp.ny


class PlanTest(unittest.TestCase):
    def test_keys(self):
        """The plan claims exactly the Roman (own) keys of work and fight; nothing else and no key twice."""
        roles = manifest().roles
        keys = [k for j in plan() for k in j.keys]
        self.assertEqual(len(keys), len(set(keys)))
        groups = {roles.find(*k)['group'] for k in keys}
        self.assertEqual(groups, {'work', 'fight'})
        want = set()
        for k in manifest().required:
            if k[0] == ROM_BOBS and k[1] is not None and roles.find(*k)['group'] in ('work', 'fight'):
                want.add(k)
        own = {k for k in want if k[1] in set(fight.TABLE) or roles.find(*k)['group'] == 'work'}
        self.assertEqual(set(keys), own)
        # the fight frames of the other nations are copies of these (roles.json table "fights")
        self.assertEqual(len([k for k in keys if roles.find(*k)['group'] == 'fight']), 321)

    def test_runs(self):
        """Byte-identical runs with the entry types of the inventory (a sample of jobs)."""
        jobs = [j for j in plan() if j.name in ('work_feller', 'work_butcher', 'work_fight_hit', 'work_catapult')]
        outs = []
        for _ in range(2):
            files = {}
            with tempfile.TemporaryDirectory() as d:
                for j in jobs:
                    work.run(j.params, d)
                for root, _, names in os.walk(d):
                    for n in names:
                        p = os.path.join(root, n)
                        with open(p, 'rb') as f:
                            files[os.path.relpath(p, d)] = f.read()
            outs.append(files)
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(len(outs[0]), sum(len(j.keys) for j in jobs))
        items = manifest().items(ROM_BOBS)
        for rel in outs[0]:
            index, kind = int(os.path.basename(rel).split('.')[0]), os.path.basename(rel).split('.')[1]
            self.assertEqual(kind, items[index]['t'], rel)


class AnchorTest(unittest.TestCase):
    def test_feet_stay(self):
        """Within an animation the figure's foot stays on its place (hops and sitting aside)."""
        for lo, hi, tol in ((24, 31, 1.5), (32, 39, 2.0), (40, 47, 1.5), (16, 23, 2.0), (140, 147, 2.0),
                            (1590, 1597, 1.0), (330, 337, 1.5), (190, 212, 2.0), (279, 282, 2.0)):
            pts = [foot(work.sprite(i)) for i in range(lo, hi + 1)]
            xs = [p[0] for p in pts]
            self.assertLessEqual(max(xs) - min(xs), tol * 2, (lo, hi, xs))

    def test_miller_stays(self):
        """nofMiller draws sitting at (23, 8) and sleeping at (20, 8): the images make up for it."""
        sit = foot(work.sprite(173))
        sleep = foot(work.sprite(174))
        self.assertAlmostEqual(sit[0] + 23, sleep[0] + 20, delta=1.5)

    def test_fight_sides(self):
        """The left fighter stands left of the node, the right one is its mirror image."""
        for r in range(5):
            a = work.sprite(fight.DEFEND[r][0][0][0])
            b = work.sprite(fight.DEFEND[r][1][0][0])
            self.assertLess(foot(a)[0], -6)
            self.assertGreater(foot(b)[0], 6)
            self.assertTrue(np.array_equal(a.pixels[:, ::-1], b.pixels))

    def test_angler_mirror(self):
        """Angler W/SW/NW are mirrored E/SE/NE images (cast: 108 E <-> 1566 W)."""
        self.assertTrue(np.array_equal(work.sprite(108).pixels[:, ::-1], work.sprite(1566).pixels))
        self.assertTrue(np.array_equal(work.sprite(1590).pixels[:, ::-1], work.sprite(1614).pixels))


class ContentTest(unittest.TestCase):
    def test_ranks_differ(self):
        """The attack frames of the five ranks differ (plume colour)."""
        imgs = [work.sprite(fight.ATTACK[r][0][0]) for r in range(5)]
        for a in range(5):
            for b in range(a + 1, 5):
                pa, pb = imgs[a].pixels, imgs[b].pixels
                self.assertFalse(pa.shape == pb.shape and np.array_equal(pa, pb), (a, b))

    def test_catapult_turns(self):
        """Six different directions, no player colour (the game draws it without)."""
        imgs = [work.sprite(1775 + d) for d in range(6)]
        for a in range(6):
            self.assertFalse(imgs[a].has_player())
            for b in range(a + 1, 6):
                self.assertFalse(imgs[a].pixels.shape == imgs[b].pixels.shape
                                 and np.array_equal(imgs[a].pixels, imgs[b].pixels))

    def test_indices(self):
        self.assertEqual(len(set(field.INDICES) & set(crafts.INDICES)), 0)


if __name__ == '__main__':
    unittest.main()
