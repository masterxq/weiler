# SPDX-License-Identifier: GPL-2.0-or-later
"""Sound effects (AP14): the plan claims every entry of SOUND.LST once, waves are 16 bit mono at the rate of
RTTR/sound.scs with the fmt chunk right after the RIFF header, runs are byte-identical, and every sound keeps the
rules of tools/freedata/soundreport.py: peak at most -1 dBFS, first and last sample 0, a decayed tail, loudness on
its class target, no shrill spectrum; the surf loops repeat without a seam."""

import os
import struct
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(ROOT, '..', '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from freedata import sound as S, wav  # noqa: E402
from freedata.manifest import Manifest  # noqa: E402
from modules import sounds as M  # noqa: E402
import soundreport as R  # noqa: E402

RATES = wav.sound_rates(os.path.join(REPO, 'third_party', 'rttr', 'data', 'RTTR', 'sound.scs'))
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
    ctx.sound_rates = RATES
    return M.plan(ctx)


_SYNTH = {}


def synth(i):
    if i not in _SYNTH:
        _SYNTH[i] = M.synthesize(i, RATES.get(i, wav.DEFAULT_RATE))
    return _SYNTH[i]


class PlanTest(unittest.TestCase):
    def test_keys(self):
        """Every SOUND.LST entry of the inventory once, nothing else; every wave slot has a sound."""
        req = manifest().required
        want = sorted(k for k in req if k[0] == M.ARCHIVE and k[1] is not None)
        got = sorted(k for job in plan() for k in job.keys)
        self.assertEqual(got, want)
        waves = [i for _, i in want if req[(M.ARCHIVE, i)].get('st') == 'wave']
        self.assertEqual(sorted(waves), sorted(i for i in M.SOUNDS))
        for i in RATES:
            self.assertIn(i, M.SOUNDS)

    def test_sound_group_covered(self):
        """All indices of the role group 'sound' are drawn by this module."""
        group = [i for r in manifest().roles.in_group('sound') for i in range(r['from'], r['to'] + 1)]
        self.assertTrue(group)
        for i in group:
            self.assertIn(i, M.SOUNDS)
            self.assertIsNotNone(M.SOUNDS[i][1])


class FileTest(unittest.TestCase):
    def test_files_identical_and_valid(self):
        """Two runs write identical files; waves are canonical 16 bit mono at the slot's rate."""
        jobs = plan()
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for job in jobs:
                M.run(job.params, a)
                M.run(job.params, b)
            folder = os.path.join(a, M.ARCHIVE)
            names = sorted(os.listdir(folder))
            self.assertEqual(names, sorted(os.listdir(os.path.join(b, M.ARCHIVE))))
            for name in names:
                with open(os.path.join(folder, name), 'rb') as f:
                    data = f.read()
                with open(os.path.join(b, M.ARCHIVE, name), 'rb') as f:
                    self.assertEqual(data, f.read(), name)
                i = int(name.split('.')[0])
                if name.endswith('.xmi'):
                    self.assertEqual(i, 0)
                    continue
                self.assertEqual(data[:4], b'RIFF')
                self.assertEqual(data[8:16], b'WAVEfmt ')
                tag, ch, rate, _, align, bits = struct.unpack('<HHIIHH', data[20:36])
                self.assertEqual((tag, ch, align, bits), (1, 1, 2, 16), name)
                self.assertEqual(rate, RATES.get(i, wav.DEFAULT_RATE), name)
                self.assertEqual(data[36:40], b'data')


class LevelTest(unittest.TestCase):
    def test_rules(self):
        """Peak, clicks, tail, loudness target, spectrum of every sound (the rules of soundreport.py)."""
        for i in sorted(M.SOUNDS):
            if M.SOUNDS[i][1] is None:
                continue
            x, _, shortfall = synth(i)
            rate = RATES.get(i, wav.DEFAULT_RATE)
            loop = i in M.LOOPS
            m = S.metrics(x, rate, loop=loop)
            with self.subTest(index=i):
                self.assertLessEqual(m['peak_db'], S.CEILING_DB + 0.01)
                self.assertLessEqual(abs(m['loud_db'] - M.target(i)), R.TARGET_TOLERANCE)
                self.assertEqual(shortfall, 0.0)
                self.assertLess(abs(m['dc']), 1e-3)
                self.assertLessEqual(m['high'], R.HIGH_MAX)
                if M.SOUNDS[i][1] != 'bird':
                    self.assertLessEqual(m['centroid'], R.CENTROID_MAX)
                if loop:
                    self.assertLessEqual(m['seam'], 1.0)
                else:
                    self.assertEqual(x[0], 0.0)
                    self.assertEqual(x[-1], 0.0)
                    self.assertLessEqual(m['tail_db'], R.TAIL_MAX_DB)

    def test_frequent_sounds_short(self):
        """Sounds repeated within a second (axe, stone, hammers, saw, cleaver, scythe, shovel, hit) fade out
        within 0.4 s, so that fast game speeds do not smear them."""
        for i in (53, 54, 55, 56, 64, 66, 72, 76, 78, 81, 103, 105):
            x, _, _ = synth(i)
            self.assertLessEqual(S.metrics(x, RATES.get(i, wav.DEFAULT_RATE))['audible'], 0.4, i)

    def test_in_game_levels_even(self):
        """Work and event sounds arrive at the mixer within 1.5 dB of each other (volume of the core included)."""
        game = []
        for i, (_, cls, vol) in M.SOUNDS.items():
            if cls in ('work', 'event'):
                x, _, _ = synth(i)
                game.append(S.loudness(x, RATES.get(i, wav.DEFAULT_RATE)) + 20 * np.log10(vol / 255.0))
        self.assertLessEqual(max(game) - min(game), 1.5)

    def test_events_differ(self):
        """Sounds of different events are not near copies of each other (spectrum and length features)."""
        used = [i for i in M.SOUNDS if M.SOUNDS[i][1] in ('work', 'event', 'soft', 'ambient') and i < 108
                and i not in (61, 67, 69, 70, 92, 93, 102) and i not in M.LOOPS]
        feats = {i: R._features(synth(i)[0], RATES.get(i, wav.DEFAULT_RATE)) for i in used}
        for a in used:
            for b in used:
                if a < b and (a, b) != (54, 55):
                    self.assertGreater(np.linalg.norm(feats[a] - feats[b]), 1.5, (a, b))

    def test_loop_wraps(self):
        """The surf loops are periodic: the step from the last to the first sample is an ordinary step."""
        for i in M.LOOPS:
            x, _, _ = synth(i)
            steps = np.abs(np.diff(x))
            self.assertLessEqual(abs(x[-1] - x[0]), np.percentile(steps, 99))


class ReportTest(unittest.TestCase):
    def test_hash_matches_audio(self):
        """soundreport's FNV-1a equals the hash Audio.cpp writes into the event list (reference values)."""
        self.assertEqual(R.fnv1a(b''), 0x811C9DC5)
        self.assertEqual(R.fnv1a(b'a'), 0xE40C292C)

    def test_read_wav(self):
        x = np.sin(np.arange(100) / 5.0) * 0.5
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 't.wav')
            wav.write_wav(p, x, 9000)
            y, rate, pcm = R.read_wav(p)
        self.assertEqual(rate, 9000)
        self.assertEqual(y.shape, (100, 1))
        self.assertLess(np.max(np.abs(y[:, 0] - x)), 1e-4)
        self.assertEqual(len(pcm), 200)


if __name__ == '__main__':
    unittest.main()
