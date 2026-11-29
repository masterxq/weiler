# SPDX-License-Identifier: GPL-2.0-or-later
import os
import tempfile
import unittest

import numpy as np

from tests import REPO
from freedata import iso, mesh as M, palette, puppet as P, render
from freedata.sprite import Sprite

T = palette.TRANSPARENT


def _block():
    return M.Model().add(M.box(20, 20, 10, bevel=1), 'oak', 'block')


class SpriteTest(unittest.TestCase):
    def test_trim_mirror_place(self):
        px = np.full((5, 7), T, np.uint8)
        px[1:3, 2:4] = 40
        s = Sprite(px, 3, 4)
        t = s.trimmed()
        self.assertEqual((t.width, t.height, t.nx, t.ny), (2, 2, 1, 3))
        self.assertEqual(s.box(), t.box())
        m = t.mirrored()
        self.assertEqual(m.box(), [-1, -3, 2, 2])  # mirrored at the anchor
        self.assertEqual(m.mirrored().box(), t.box())
        p = t.placed(32, 10, 16, 8)
        self.assertEqual(p.box(), t.box())
        top = Sprite(np.full((1, 1), 130, np.uint8), 0, 0, 'player')
        o = top.over(t)
        self.assertEqual(o.kind, 'player')
        self.assertEqual(o.pixels[o.ny, o.nx], 130)

    def test_write(self):
        s = Sprite(np.full((3, 2), 40, np.uint8), 1, 2)
        with tempfile.TemporaryDirectory() as d:
            path = s.write(d, 12)
            self.assertEqual(os.path.basename(path), '0012.rle.nx1.ny2.bmp')
            import sheet
            back = sheet.load_entries(d)[12]
            self.assertTrue(np.array_equal(back.pixels, s.pixels))


class RenderTest(unittest.TestCase):
    def test_anchor_and_size(self):
        img = render.sprite(_block(), outline=False, inner=False)
        x, y, w, h = img.box()
        # a 20 x 20 x 10 block on the anchor: 20 px wide, centred, from the top of its far edge to its near edge
        self.assertEqual(w, 20)
        self.assertEqual(x, -10)
        top = -(10 * iso.GROUND_Y + 10 * iso.HEIGHT_Z)
        self.assertLessEqual(abs(y - top), 1.0)
        self.assertLessEqual(abs(y + h - 10 * iso.GROUND_Y), 1.0)
        self.assertEqual(img.kind, 'rle')
        moved = render.sprite(_block().translate(28, 0, 0), outline=False, inner=False)
        self.assertEqual(moved.box()[0], x + 28)

    def test_outline_and_scale(self):
        plain = render.sprite(_block(), outline=False)
        lined = render.sprite(_block())
        self.assertEqual(lined.box()[2], plain.box()[2] + 2)
        half = render.sprite(_block(), scale=0.5, outline=False, inner=False)
        self.assertEqual(half.box()[2], 10)

    def test_indices_from_materials(self):
        m = _block().add(M.sphere(4, 12).translate(0, 0, 10), 'player', 'ball')
        img = render.sprite(m)
        self.assertEqual(img.kind, 'player')
        used = set(np.unique(img.pixels)) - {T}
        from freedata import material
        allowed = set(material.get('oak').ramp) | set(palette.PLAYER) | {material.get('oak').outline,
                                                                        material.get('player').outline}
        self.assertTrue(used <= allowed, used - allowed)
        self.assertTrue(used & set(palette.PLAYER))
        self.assertFalse(np.isin(render.sprite(_block()).pixels, palette.PLAYER).any())

    def test_light_side(self):
        # the face towards the sun (south west, left) is lighter than the face away from it (south east, right)
        img = render.sprite(M.Model().add(M.box(30, 30, 30), 'stone', 'b').turn(45), outline=False, inner=False)
        lum = np.array([palette.luma(c) for c in palette.PAL5])
        row = img.pixels[img.ny - 5]
        xs = np.nonzero(row != T)[0]
        self.assertGreater(lum[row[xs[2]]], lum[row[xs[-3]]])

    def test_deterministic(self):
        m = P.figure(P.Look(hat='cap'), P.walk_poses()[1], items={'r': P.hammer()})
        a = render.sprite(m, light=iso.LIGHT_SYMMETRIC)
        b = render.sprite(m, light=iso.LIGHT_SYMMETRIC)
        self.assertTrue(np.array_equal(a.pixels, b.pixels))
        self.assertEqual((a.nx, a.ny), (b.nx, b.ny))

    def test_mirror_rule(self):
        # a model that is symmetric to its mirror image renders like the mirrored image (symmetric light)
        m = M.Model().add(M.box(14, 10, 12, bevel=1).translate(5, 0, 0), 'blue', 'b')
        a = render.sprite(m.mirror_x(), light=iso.LIGHT_SYMMETRIC)
        b = render.sprite(m, light=iso.LIGHT_SYMMETRIC).mirrored()
        self.assertEqual(a.box(), b.box())
        self.assertGreaterEqual((a.pixels == b.pixels).mean(), 0.97)

    def test_shadow(self):
        pole = M.Model().add(M.cylinder(1, 40), 'oak', 'pole')
        s = render.shadow(pole)
        self.assertEqual(s.kind, 'shadow')
        x, y, w, h = s.box()
        top = 40 * iso.HEIGHT_Z
        self.assertAlmostEqual(x + w, iso.SHADOW_SHEAR[0] * top + 1, delta=2)
        self.assertAlmostEqual(y, iso.SHADOW_SHEAR[1] * top - 1, delta=2)
        self.assertTrue(set(np.unique(s.pixels)) <= {palette.SHADOW, T})
        flat = M.Model().add(M.box(10, 10, 1), 'stone', 'plate', shadow=False)
        self.assertIsNone(render.shadow(flat).box())

    def test_thin_parts_stay(self):
        stick = M.tube((0, 0, 0), (0, 0, 20), 0.2, 6)
        self.assertIsNone(render.sprite(M.Model().add(stick, 'nut', 's'), outline=False).box())
        self.assertIsNotNone(render.sprite(M.Model().add(stick, 'nut', 's', thin=True), outline=False).box())


class PuppetTest(unittest.TestCase):
    def test_figure(self):
        look = P.Look(coat='blue', hat='cap', hat_material='yellow')
        imgs, shds = render.directions(lambda d: P.figure(look, P.Pose()).turn(iso.DIR_YAW[d]), with_shadow=True)
        self.assertEqual(len(imgs), 6)
        for d in range(6):
            self.assertEqual(imgs[d].kind, 'player')
            h = imgs[d].box()[3]
            self.assertTrue(14 <= h <= 28, h)  # PLAN: figures 12-28 px
            self.assertGreater(shds[d].box()[0] + shds[d].box()[2], 0)  # shadow to the right
        for d, src in iso.MIRROR.items():
            self.assertTrue(np.array_equal(imgs[d].pixels, imgs[src].pixels[:, ::-1]))
        self.assertEqual(len(P.walk_poses()), 8)
        fat = render.sprite(P.figure(P.Look(fat=True)))
        thin = render.sprite(P.figure(P.Look()))
        self.assertGreater(fat.box()[2], thin.box()[2])

    def test_hand_frame(self):
        look = P.Look()
        _, down = P.hand_frame(look, P.Arm(pitch=0, spread=0), 'r')
        _, up = P.hand_frame(look, P.Arm(pitch=180, spread=0), 'r')
        _, fwd = P.hand_frame(look, P.Arm(pitch=90, spread=0), 'r')
        self.assertLess(down[2], up[2])
        self.assertGreater(fwd[0], 3)
        _, out = P.hand_frame(look, P.Arm(pitch=0, spread=40), 'r')
        self.assertGreater(out[1], down[1])  # spread moves the right hand outwards (+y)


if __name__ == '__main__':
    unittest.main()
