# SPDX-License-Identifier: GPL-2.0-or-later
"""Interface symbols (AP11): every key of the groups icon, ware and job is planned, entry types match the inventory,
runs are byte-identical, icons stay within their size, similar wares differ clearly, and the soldier ranks differ by
the colour of their plume."""

import itertools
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

from freedata import material, palette  # noqa: E402
from freedata.manifest import Manifest  # noqa: E402
from modules import icons  # noqa: E402
from modules.icons import buildings as B, common, people, wares as W  # noqa: E402

GROUPS = ('icon', 'ware', 'job')
T = palette.TRANSPARENT

_MANIFEST = None
_ICONS = {}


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
    return icons.plan(ctx)


def run_jobs(jobs):
    files = {}
    with tempfile.TemporaryDirectory() as d:
        for j in jobs:
            icons.run(j.params, d)
        for root, _, names in os.walk(d):
            for n in names:
                p = os.path.join(root, n)
                with open(p, 'rb') as f:
                    files[os.path.relpath(p, d)] = f.read()
    return files


def ware_icon(gt):
    if gt not in _ICONS:
        _ICONS[gt] = common.ui_icon(W.icon(gt))
    return _ICONS[gt]


def thumb(sprite, n=16):
    """Colour thumbnail as the interface shows it: fitted into an n x n cell on a dark ground."""
    from PIL import Image
    pal = np.array(palette.PAL5, np.uint8)
    rgba = np.dstack([pal[sprite.pixels], np.where(sprite.pixels != T, 255, 0).astype(np.uint8)])
    im = Image.fromarray(rgba, 'RGBA')
    f = n / max(im.width, im.height)
    im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.BILINEAR)
    cell = Image.new('RGBA', (n, n), (0x1D, 0x1A, 0x16, 255))
    cell.alpha_composite(im, ((n - im.width) // 2, (n - im.height) // 2))
    return np.asarray(cell.convert('RGB'), dtype=np.float64)


def difference(a, b):
    """Mean colour distance of two icons as thumbnails (0 = equal, ~441 = black against white everywhere)."""
    return float(np.linalg.norm(thumb(a) - thumb(b), axis=2).mean())


class IconsTest(unittest.TestCase):

    def test_plan_covers_groups(self):
        man = manifest()
        planned = {k for j in plan() for k in j.keys}
        wanted = {k for k in man.required if man.group(k) in GROUPS}
        self.assertEqual(sorted(wanted - planned), [])
        self.assertEqual(sorted(k for k in planned if man.group(k) not in GROUPS), [])

    def test_entries(self):
        man = manifest()
        jobs = [j for j in plan() if j.name in ('wares_0', 'wares_30', 'jobs_18', 'buildings_1')]
        files = run_jobs(jobs)
        self.assertEqual(len(files), sum(len(j.keys) for j in jobs))
        for rel in files:
            archive, name = os.path.split(rel)
            index, kind = int(name.split('.')[0]), name.split('.')[1]
            self.assertEqual(kind, man.items(archive)[index]['t'], rel)
        again = run_jobs([j for j in jobs if j.name in ('wares_0', 'jobs_18')])
        for rel, data in again.items():
            self.assertEqual(data, files[rel], rel)

    def test_sizes(self):
        """Interface icons fill their size (larger side), map sprites stay near the originals."""
        for gt in (W.BEER, W.WOOD, W.COAL, W.ROD):
            sp = ware_icon(gt)
            self.assertLessEqual(max(sp.width, sp.height), common.ICON_SIZE)
            self.assertGreaterEqual(max(sp.width, sp.height), common.ICON_SIZE - 3)
        sp = common.ui_icon(people.icon(people.MINER))
        self.assertLessEqual(max(sp.width, sp.height), common.ICON_SIZE)
        sp = B.icon(17)
        self.assertLessEqual(max(sp.width, sp.height), common.BUILDING_ICON_SIZE)
        st = icons.stack(W.BOARDS, [-8, -5, 16, 11])
        self.assertLessEqual(max(st.width, st.height), icons.STACK_RANGE[1])
        ld = icons.donkey_load(W.BOARDS, [-3, -8, 10, 8])
        self.assertEqual(ld.ny, ld.height)

    def test_halo(self):
        """Every interface icon is surrounded by the light halo (contrast on the dark interface)."""
        for sp in (ware_icon(W.COAL), common.ui_icon(people.icon(people.PRIVATE))):
            p = sp.pixels
            edge = []
            for y in range(sp.height):
                xs = np.nonzero(p[y] != T)[0]
                if len(xs):
                    edge += [p[y, xs[0]], p[y, xs[-1]]]
            self.assertGreater(np.mean(np.array(edge) == common.HALO), 0.9)

    def test_similar_wares_differ(self):
        """Tools among each other and the similar raw materials differ clearly as small thumbnails."""
        tools = [W.TONGS, W.HAMMER, W.AXE, W.SAW, W.PICKAXE, W.SHOVEL, W.CRUCIBLE, W.ROD, W.SCYTHE, W.CLEAVER,
                 W.ROLLINGPIN, W.BOW]
        groups = [tools, [W.IRONORE, W.COAL, W.GOLD, W.STONES, W.IRON], [W.FLOUR, W.GRAIN, W.BREAD],
                  [W.WATER, W.BUCKET], [W.MEAT, W.HAM, W.FISH], [W.COINS, W.GOLD], [W.WOOD, W.BOARDS]]
        for g in groups:
            for a, b in itertools.combinations(g, 2):
                self.assertGreater(difference(ware_icon(a), ware_icon(b)), 20.0, (a, b))
        # all native wares pairwise, the four shields excepted (one ware for the interface)
        all_wares = [gt for gt in range(W.COUNT) if gt not in W.SHIELDS[1:]]
        for a, b in itertools.combinations(all_wares, 2):
            self.assertGreater(difference(ware_icon(a), ware_icon(b)), 12.0, (a, b))

    def test_soldier_plumes(self):
        """Each rank shows clearly more pixels of its plume colour than every other rank."""
        imgs = [common.ui_icon(people.icon(j)).pixels for j in people.SOLDIERS]
        for k, plume in enumerate(people.PLUMES):
            ramp = list(material.get(plume).ramp)
            counts = [int(np.isin(img, ramp).sum()) for img in imgs]
            for j, c in enumerate(counts):
                if j != k:
                    self.assertGreater(counts[k], c + 8, (k, counts))

    def test_jobs_differ(self):
        imgs = {j: common.ui_icon(people.icon(j)) for j in range(people.COUNT)}
        for a, b in itertools.combinations(range(people.COUNT), 2):
            self.assertGreater(difference(imgs[a], imgs[b]), 6.0, (a, b))


if __name__ == '__main__':
    unittest.main()
