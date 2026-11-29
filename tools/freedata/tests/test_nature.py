# SPDX-License-Identifier: GPL-2.0-or-later
"""Nature module (AP9): every key of its groups is planned, entry types match the inventory, runs are byte-identical,
animals keep their anchor in every frame and direction."""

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
from modules import nature  # noqa: E402
from modules.nature import animals  # noqa: E402

GROUPS = ('tree', 'stone', 'field', 'animal', 'deco', 'fire', 'sign')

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
    return nature.plan(ctx)


def run_jobs(jobs):
    files = {}
    with tempfile.TemporaryDirectory() as d:
        for j in jobs:
            nature.run(j.params, d)
        for root, _, names in os.walk(d):
            for n in names:
                p = os.path.join(root, n)
                with open(p, 'rb') as f:
                    files[os.path.relpath(p, d)] = f.read()
    return files


class NatureTest(unittest.TestCase):

    def test_plan_covers_groups(self):
        man = manifest()
        planned = {k for j in plan() for k in j.keys}
        wanted = {k for k in man.required if man.group(k) in GROUPS}
        self.assertEqual(sorted(wanted - planned), [])
        self.assertEqual(sorted(k for k in planned if man.group(k) not in GROUPS), [])

    def test_entries(self):
        man = manifest()
        jobs = plan()
        files = run_jobs(jobs)
        self.assertEqual(len(files), sum(len(j.keys) for j in jobs))
        for rel in files:
            archive, name = os.path.split(rel)
            index, kind = int(name.split('.')[0]), name.split('.')[1]
            self.assertEqual(kind, man.items(archive)[index]['t'], rel)
        again = run_jobs([j for j in jobs if j.name in ('tree_fir', 'animal_fox', 'fire_small', 'signs')])
        for rel, data in again.items():
            self.assertEqual(data, files[rel], rel)

    def test_animals_keep_anchor(self):
        """Walking frames of the rolling toys: the bottom (wheels on the ground) and the horizontal middle of the
        image move by at most 1 px between frames, and W/SW/NW mirror E/SE/NE about the anchor."""
        for sp in ('fox', 'stag', 'roe_deer', 'sheep', 'polar_bear'):
            fr = animals.frames(sp)
            for d in iso.RENDERED:
                boxes = [render.sprite(b().turn(iso.DIR_YAW[d]), light=iso.LIGHT_SYMMETRIC).box() for b in fr]
                bottoms = [b[1] + b[3] for b in boxes]
                mids = [b[0] + b[2] / 2.0 for b in boxes]
                self.assertLessEqual(max(bottoms) - min(bottoms), 1, (sp, d, bottoms))
                self.assertLessEqual(max(mids) - min(mids), 1.5, (sp, d, mids))
            imgs = render.directions(lambda d: fr[0]().turn(iso.DIR_YAW[d]))
            for d, src in iso.MIRROR.items():
                a, b = imgs[d].box(), imgs[src].box()
                self.assertEqual(a[0], -(b[0] + b[2]), (sp, d))
                self.assertEqual(a[1:], b[1:], (sp, d))

    def test_signs_distinct(self):
        """Every geologist sign has its own picture (kind and amount)."""
        from modules.nature import objects
        seen = {}
        for kind in ('iron', 'gold', 'coal', 'granite', 'water', 'nothing'):
            for amount in range(3 if kind not in ('water', 'nothing') else 1):
                px = render.sprite(objects.sign(kind, amount)).pixels
                key = (px.shape, px.tobytes())
                self.assertNotIn(key, seen, (kind, amount, seen.get(key)))
                seen[key] = (kind, amount)

    def test_trees_distinct_silhouettes(self):
        """The nine tree types differ in size or outline (the forester's mix reads at a glance)."""
        from modules.nature import trees
        masks = [render.sprite(trees.frame_model(t, 0)).mask for t in range(9)]
        for a in range(9):
            for b in range(a + 1, 9):
                h = max(masks[a].shape[0], masks[b].shape[0])
                w = max(masks[a].shape[1], masks[b].shape[1])
                pa = np.zeros((h, w), bool)
                pb = np.zeros((h, w), bool)
                pa[h - masks[a].shape[0]:, :masks[a].shape[1]] = masks[a]
                pb[h - masks[b].shape[0]:, :masks[b].shape[1]] = masks[b]
                iou = (pa & pb).sum() / float((pa | pb).sum())
                self.assertLess(iou, 0.8, (trees.NAMES[a], trees.NAMES[b], iou))


if __name__ == '__main__':
    unittest.main()
