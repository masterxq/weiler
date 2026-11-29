# SPDX-License-Identifier: GPL-2.0-or-later
import os
import tempfile
import unittest

import numpy as np

from tests import REPO
from freedata import palette, terrain as T, world
from modules import terrain as module

WORLD = os.path.join(REPO, 'third_party', 'rttr', 'data', 'RTTR', 'gamedata', 'world')


def _atlases():
    return world.parse_world(WORLD)


class GeometryTest(unittest.TestCase):
    def test_lattices(self):
        # overlapped tiles repeat on a 28 x 28 px square (half a node), the others on the node lattice
        for w, h, tt, area in ((32, 31, 'overlapped', 784), (30, 30, 'overlapped', 784), (37, 31, 'overlapped', 784),
                               (53, 54, 'rotated', 1568), (31, 33, 'stacked', 1568)):
            tm = T.TileMap(w, h, tt)
            self.assertAlmostEqual(abs(np.linalg.det(tm.lattice)), area, places=6, msg=(w, h, tt))
            # the screen -> tile map is the inverse of the tile -> screen map
            p = tm.screen(np.array([3.5, 10.0]), np.array([7.0, 2.5]))
            q = tm.tile(p[:, 0], p[:, 1])
            np.testing.assert_allclose(q, [[3.5, 7.0], [10.0, 2.5]], atol=1e-9)

    def test_surface_is_periodic(self):
        surf = T.Surface(T.TileMap(32, 31).lattice, 5)
        s = np.random.default_rng(1).uniform(0, 28, (50, 2))
        for shift in ((28, 0), (0, 28), (-28, 56)):
            np.testing.assert_allclose(surf.noise(s, 'a', 2.0, 6.0), surf.noise(s + shift, 'a', 2.0, 6.0), atol=1e-9)
        pts = surf.points('p', 6, 5.0)
        a = surf.cells(s, pts)
        b = surf.cells(s + (28, 28), pts)
        np.testing.assert_array_equal(a[0], b[0])
        np.testing.assert_allclose(a[1], b[1], atol=1e-9)

    def test_seamless_noise_tile(self):
        def draw(surf, s):
            return T.Paint(s.shape[:-1], 'felt', 0.5 + 0.12 * surf.noise(s, 'n', 2.0, 5.0))
        for w, h, tt in ((32, 31, 'overlapped'), (53, 54, 'rotated'), (31, 33, 'stacked')):
            px = T.render_tile(w, h, tt, draw, 3)
            self.assertLess(T.seam_error(px, tt), 0.6, (w, h, tt))
        # a random tile has visible seams
        rng = np.random.default_rng(2)
        px = rng.choice(palette.indices('felt'), (31, 32)).astype(np.uint8)
        self.assertGreater(T.seam_error(px, 'overlapped'), 0.6)


class AtlasTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = _atlases()
        cls.images = {k: module.build_atlas(v) for k, v in cls.atlas.items()}

    def test_every_texture_file(self):
        self.assertEqual(sorted(self.images), sorted(module.ATLASES))

    def test_terrains(self):
        for name, atlas in self.atlas.items():
            img = self.images[name]
            drawn = set()
            for t in atlas['terrains']:
                if tuple(t['pos']) in drawn:        # several terrains share a tile, the first one draws it
                    continue
                drawn.add(tuple(t['pos']))
                self.assertIn(t['name'], module.TERRAINS, 'no recipe for %s' % t['name'])
                x0, y0, x1, y1 = world.rect(t['pos'])
                px = img[y0:y1, x0:x1]
                self.assertFalse((px == T.LBM_T).any(), t['name'])            # index 0 is transparent in LBMs
                self.assertLess(T.seam_error(px, t['texType']), 0.8, t['name'])
                anim = set(range(240, 248)) if t['palAnimIdx'] == 10 else \
                    set(range(248, 252)) if t['palAnimIdx'] in (7, 11) else set()
                used = set(np.unique(px).tolist())
                if anim:
                    self.assertTrue(used & anim, '%s: no pixel on its color cycle' % t['name'])
                if t['kind'] not in ('water', 'lava'):
                    self.assertFalse(used & set(range(240, 252)), t['name'])
                self.assertFalse(used & set(palette.PLAYER), t['name'])
                self.assertNotIn(palette.TRANSPARENT, used, t['name'])

    def test_edges_and_roads(self):
        for name, atlas in self.atlas.items():
            img = self.images[name]
            for e in atlas['edges'] + atlas['roads']:
                self.assertTrue(e['name'] in module.EDGES or e['name'] in module.ROADS, e['name'])
                x0, y0, x1, y1 = world.rect(e['pos'])
                px = img[y0:y1, x0:x1]
                self.assertEqual(px.shape, (16, 64))
                opaque = px != T.LBM_T
                self.assertTrue(opaque.any() and not opaque.all(), e['name'])
                self.assertFalse(set(np.unique(px).tolist()) & (set(range(240, 252)) | {palette.TRANSPARENT}))
            for r in atlas['roads']:
                x0, y0, x1, y1 = world.rect(r['pos'])
                px = img[y0:y1, x0:x1]
                # the ends of a road strip meet the next segment, the borders across are see-through
                self.assertLessEqual(np.sum((px[:, 0] == T.LBM_T) != (px[:, -1] == T.LBM_T)), 3, r['name'])
                self.assertTrue((px[0] == T.LBM_T).all() or (px[:2] == T.LBM_T).mean() > 0.6, r['name'])
            for e in atlas['edges']:
                x0, y0, x1, y1 = world.rect(e['pos'])
                px = img[y0:y1, x0:x1]
                u = (np.arange(64) + 0.5) / 64
                v = np.arange(16)[:, None] + 0.5
                hidden = ~T.edge_visible(u[None, :], v)
                self.assertTrue((px[hidden] == T.LBM_T).all(), e['name'])

    def test_deterministic(self):
        for name, atlas in self.atlas.items():
            np.testing.assert_array_equal(module.build_atlas(atlas), self.images[name])

    def test_run_writes_atlas_and_cycles(self):
        name = 'GFX/TEXTURES/TEX6.LBM'
        items = [{'i': 0, 't': 'bitmap'},
                 {'i': 7, 't': 'palanim', 'first': 248, 'last': 251, 'rate': 1227, 'active': 1},
                 {'i': 10, 't': 'palanim', 'first': 240, 'last': 247, 'rate': 1995, 'active': 1},
                 {'i': 11, 't': 'palanim', 'first': 176, 'last': 191, 'rate': 0, 'active': 0}]
        with tempfile.TemporaryDirectory() as d:
            module.run({'archive': name, 'items': items, 'atlas': self.atlas[name]}, d)
            folder = os.path.join(d, name)
            self.assertEqual(sorted(os.listdir(folder)), ['0000.bmp', 'paletteanims.txt'])
            with open(os.path.join(folder, 'paletteanims.txt')) as f:
                lines = f.read().splitlines()
            self.assertEqual(lines[1:], ['7\t1227\tactive\tforwards\t248\t251', '10\t1995\tactive\tforwards\t240\t247',
                                         '11\t0\tinactive\tforwards\t176\t191'])


class WaterTest(unittest.TestCase):
    def test_water_glints_move(self):
        atlas = _atlases()['GFX/TEXTURES/TEX5.LBM']
        img = module.build_atlas(atlas)
        t = next(t for t in atlas['terrains'] if t['name'] == 'gl_water')
        x0, y0, x1, y1 = world.rect(t['pos'])
        px = img[y0:y1, x0:x1]
        frames = [T.to_rgb(px, f) for f in range(8)]
        # the frames differ (the glint moves) but the static lacquer stays
        self.assertTrue(all(np.abs(frames[0] - frames[f]).sum() > 0 for f in range(1, 8)))
        static = (px < 240) | (px > 247)
        self.assertGreater(static.mean(), 0.7)
        np.testing.assert_array_equal(frames[0][static], frames[3][static])


if __name__ == '__main__':
    unittest.main()
