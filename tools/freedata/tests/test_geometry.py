# SPDX-License-Identifier: GPL-2.0-or-later
import math
import unittest

import numpy as np

from tests import REPO  # noqa: F401
from freedata import iso, mesh as M, raster


class IsoTest(unittest.TestCase):
    def test_node_grid_is_regular(self):
        # the six neighbours lie on a regular hexagon on the ground (equilateral triangle lattice)
        for d in range(6):
            x, y, _ = iso.neighbor(d)
            self.assertAlmostEqual(math.hypot(x, y), iso.TR_W, places=6)
            sx, sy, _ = iso.project([iso.neighbor(d)])[0]
            self.assertAlmostEqual(sx, iso.NEIGHBOR_SCREEN[d][0], places=6)
            self.assertAlmostEqual(sy, iso.NEIGHBOR_SCREEN[d][1], places=6)
            hx, hy = iso.heading(d)
            self.assertAlmostEqual(hx, x / iso.TR_W, places=6)
            self.assertAlmostEqual(hy, y / iso.TR_W, places=6)

    def test_camera(self):
        self.assertAlmostEqual(iso.GROUND_Y ** 2 + iso.HEIGHT_Z ** 2, 1.0)
        # a point 10 px above the ground is drawn 10 * HEIGHT_Z px higher
        p = iso.project([(0, 0, 10.0)])[0]
        self.assertAlmostEqual(p[1], -10 * iso.HEIGHT_Z)
        # closer to the viewer = larger depth
        self.assertGreater(iso.project([(0, 5, 0)])[0][2], iso.project([(0, 0, 0)])[0][2])

    def test_shadow_matches_sun(self):
        # shadow of a point h px above the anchor: screen offset SHADOW_SHEAR * h, to the right and back
        h = 50.0
        s = iso.project_shadow([(0, 0, h / iso.HEIGHT_Z)])[0]
        self.assertAlmostEqual(s[0], iso.SHADOW_SHEAR[0] * h)
        self.assertAlmostEqual(s[1], iso.SHADOW_SHEAR[1] * h)
        self.assertGreater(s[0], 0)
        self.assertLess(s[1], 0)
        # the same point found by following the sun ray down to z = 0
        p = np.array([0, 0, h / iso.HEIGHT_Z])
        g = p - np.array(iso.SUN) * (p[2] / iso.SUN[2])
        gs = iso.project([g])[0]
        self.assertAlmostEqual(gs[0], s[0], places=6)
        self.assertAlmostEqual(gs[1], s[1], places=6)
        self.assertAlmostEqual(np.linalg.norm(iso.SUN), 1.0)
        self.assertAlmostEqual(iso.LIGHT_SYMMETRIC[0], 0.0)

    def test_mirror_rules(self):
        self.assertEqual(iso.MIRROR, {iso.W: iso.E, iso.SW: iso.SE, iso.NW: iso.NE})
        for d, src in iso.MIRROR.items():
            a, b = iso.heading(d), iso.heading(src)
            self.assertAlmostEqual(a[0], -b[0])
            self.assertAlmostEqual(a[1], b[1])

    def test_door_point(self):
        x, y, z = iso.door_point(12)
        p = iso.project([(x, y, z)])[0]
        self.assertAlmostEqual(p[0], 12)
        self.assertAlmostEqual(p[1], 12)


def _outward(mesh):
    c = mesh.v.mean(axis=0)
    tri = mesh.v[mesh.f].mean(axis=1)
    n = mesh.n[mesh.f].mean(axis=1)
    return np.einsum('ij,ij->i', tri - c, n)


class MeshTest(unittest.TestCase):
    def test_box(self):
        for bevel in (0.0, 1.0):
            b = M.box(10, 6, 4, bevel=bevel)
            lo, hi = b.bounds()
            np.testing.assert_allclose(lo, [-5, -3, 0])
            np.testing.assert_allclose(hi, [5, 3, 4])
            self.assertTrue((_outward(b) > 0).all())
        self.assertEqual(len(M.box(1, 1, 1)), 12)
        self.assertEqual(len(M.box(2, 2, 2, bevel=0.2)), 6 * 2 + 12 * 2 + 8)

    def test_round(self):
        s = M.sphere(3, 16)
        lo, hi = s.bounds()
        self.assertAlmostEqual(hi[2], 6)
        self.assertAlmostEqual(lo[2], 0)
        self.assertTrue((_outward(s) > 0).all())
        c = M.cylinder(2, 5, 12)
        self.assertTrue((_outward(c) > 0).all())
        cone = M.cone(2, 5)
        self.assertAlmostEqual(cone.bounds()[1][2], 5)
        e = M.extrude([(0, 0), (4, 0), (4, 4), (2, 2), (0, 4)], 3)  # concave
        self.assertEqual(len(e), 2 * 3 + 5 * 2)
        np.testing.assert_allclose(e.bounds()[1], [4, 4, 3])

    def test_transforms(self):
        b = M.box(2, 2, 2).rotate('z', 90).translate(1, 2, 3)
        np.testing.assert_allclose(b.v.mean(axis=0), [1, 2, 4], atol=1e-9)
        r = M.rotation('z', 90) @ np.array([1.0, 0, 0])
        np.testing.assert_allclose(r, [0, 1, 0], atol=1e-12)  # east turns to south (clockwise on screen)
        s = M.sphere(1, 8).scale(2, 1, 1)
        self.assertTrue((_outward(s) > 0).all())
        m = M.box(2, 2, 2).translate(3, 0, 0).mirror_x()
        self.assertAlmostEqual(m.v[:, 0].mean(), -3)
        self.assertTrue((_outward(m) > 0).all())
        t = M.tube((0, 0, 0), (3, 4, 0), 0.5)
        self.assertAlmostEqual(np.linalg.norm(t.v.max(axis=0)[:2] - [3, 4]) < 1.0, True)
        p = M.plank((0, 0, 0), (10, 0, 0), 2, 1)
        np.testing.assert_allclose(p.bounds()[0], [0, -1, -0.5], atol=1e-9)

    def test_model(self):
        m = M.Model().add(M.box(1, 1, 1), 'oak', 'a').add(M.box(1, 1, 1).translate(0, 0, 1), 'red', 'b')
        self.assertEqual(m.triangles(), 24)
        self.assertEqual([p.name for p in m.without('a').parts], ['b'])
        lo, hi = m.turn(60).bounds()
        self.assertAlmostEqual(hi[2], 2)


class RasterTest(unittest.TestCase):
    def test_square_without_cracks(self):
        xy = np.array([[1, 1], [9, 1], [9, 7], [1, 7]], dtype=float)
        f = np.array([[0, 1, 2], [0, 2, 3]])
        tri, bary, z = raster.rasterize(xy, np.zeros(4), f, 12, 10)
        self.assertEqual(int((tri >= 0).sum()), 8 * 6)
        np.testing.assert_allclose(bary.sum(axis=2)[tri >= 0], 1.0)
        cov = raster.coverage(xy, f, 12, 10)
        self.assertTrue(np.array_equal(cov, tri >= 0))

    def test_depth(self):
        xy = np.array([[0, 0], [10, 0], [0, 10], [0, 0], [10, 0], [0, 10]], dtype=float)
        depth = np.array([0, 0, 0, 1, 1, 1], dtype=float)
        f = np.array([[0, 1, 2], [3, 4, 5]])
        tri, _, z = raster.rasterize(xy, depth, f, 10, 10)
        self.assertTrue((tri[tri >= 0] == 1).all())  # the closer one wins
        tri2, _, _ = raster.rasterize(xy, depth, f[::-1], 10, 10)
        self.assertTrue((tri2[tri2 >= 0] == 0).all())

    def test_chunks_equal(self):
        rng = np.random.default_rng(1)
        xy = rng.uniform(0, 64, (300, 2))
        f = rng.integers(0, 300, (100, 3))
        d = rng.uniform(0, 1, 300)
        a = raster.rasterize(xy, d, f, 64, 64)
        old = raster.CHUNK
        try:
            raster.CHUNK = 500
            b = raster.rasterize(xy, d, f, 64, 64)
        finally:
            raster.CHUNK = old
        self.assertTrue(np.array_equal(a[0], b[0]))
        np.testing.assert_allclose(a[1], b[1])

    def test_noise_deterministic(self):
        p = np.array([[0.5, 1.5, 2.5], [10.1, -3.2, 7.7]])
        a = raster.value_noise(p)
        self.assertTrue(np.array_equal(a, raster.value_noise(p)))
        self.assertTrue(((a >= 0) & (a < 1)).all())
        g = raster.grain(p)
        self.assertTrue(((g >= -1) & (g <= 1)).all())


if __name__ == '__main__':
    unittest.main()
