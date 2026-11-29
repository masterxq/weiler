# SPDX-License-Identifier: GPL-2.0-or-later
import unittest

from tests import REPO  # noqa: F401  (sets sys.path)
from freedata import material, palette


class PaletteTest(unittest.TestCase):
    def test_rules(self):
        pal = palette.PAL5
        self.assertEqual(len(pal), 256)
        self.assertEqual(len(set(pal)), 256)
        self.assertEqual(pal[0], (0, 0, 0))
        self.assertEqual(pal[253], (255, 255, 255))
        self.assertEqual(pal[254], (255, 0, 143))
        self.assertEqual(palette.PLAYER, (128, 129, 130, 131))
        self.assertEqual(len(palette.act_bytes()), 768)

    def test_ranges(self):
        # the ranges of PLAN 2.3 (AP3 subdivision) stay where they are
        r = palette.RANGES
        self.assertEqual(r['player'], (128, 131))
        self.assertEqual(r['water'], (240, 247))
        self.assertEqual(r['glow'], (248, 251))
        self.assertEqual((r['blue'][0], r['sky'][1]), (96, 127))
        self.assertEqual((r['stone'][0], r['slate'][1]), (160, 191))
        self.assertEqual(palette.indices('paint'), list(range(200, 208)))
        for name in ('ink', 'birch', 'oak', 'nut', 'felt', 'leaf', 'blue', 'sky', 'roof', 'orange', 'stone',
                     'slate', 'skin', 'plum', 'teal', 'gold', 'sand'):
            lum = [palette.luma(palette.PAL5[i]) for i in palette.indices(name)]
            self.assertEqual(lum, sorted(lum), name)
        palette.check()

    def test_player_layer_is_distinct(self):
        # the player color must not be found by a lookup of any other color (unique colors)
        for i in palette.PLAYER:
            self.assertNotIn(palette.PAL5[i], [palette.PAL5[k] for k in range(256) if k != i])

    def test_opaque_set(self):
        for i in list(palette.PLAYER) + list(range(240, 252)) + [palette.TRANSPARENT]:
            self.assertNotIn(i, palette.OPAQUE)

    def test_materials(self):
        for name, m in material.MATERIALS.items():
            self.assertTrue(m.ramp, name)
            self.assertNotIn(palette.TRANSPARENT, m.ramp, name)
            self.assertIn(m.outline, palette.OPAQUE, name)
            lum = [palette.luma(palette.PAL5[i]) for i in m.ramp]
            if not m.is_player:
                self.assertEqual(lum, sorted(lum), name)
                self.assertFalse(set(m.ramp) & set(palette.PLAYER), name)
        self.assertTrue(material.get('player').is_player)
        self.assertEqual(set(material.get('player').ramp), set(palette.PLAYER))
        v = material.get('oak').variant(lo=0.2)
        self.assertEqual(v.lo, 0.2)
        with self.assertRaises(KeyError):
            material.get('no such material')


if __name__ == '__main__':
    unittest.main()
