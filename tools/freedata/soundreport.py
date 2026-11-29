#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Objective check of the free sound effects (AP14) and of an audio mix of the test mode.

    soundreport.py table [--src build/freedata/src] [--markdown] [--check]
        Every wave of SOUND.LST in the source tree: event, rate, length, audible length, peak, loudness (dB K200,
        freedata.sound) against the target of its class, in-game loudness (after the playback volume of the core),
        spectral centroid, energy share above 3 kHz, loss on a phone speaker (high pass at 500 Hz), attack time,
        click detector (first and last sample, level of the last 20 ms, loop seam) and the most similar other sound.
        --check: exit 1 if a rule is broken (peak above the ceiling, a click, a cut tail, loudness off target,
        centroid above 3 kHz or more than 10 % above 3 kHz).

    soundreport.py mix <mix.wav> [--src build/freedata/src] [--check]
        A mix written by `weiler --script ...` with WEILER_AUDIO_WAV=<mix.wav> and its event list <mix.wav>.events:
        peak, clipped samples, samples in the soft limiter (above 0.8), loudness distribution of the mix, the events
        per sound with their share of the effect energy, the loudest effect relative to the median of the effects.
        --check: exit 1 if a sample is clipped (|s| >= 1), the peak reaches 0 dBFS, no effect was heard, a sound in
        the event list is unknown, or one sound holds more than half of the effect energy.

Only numpy; reads the generated source tree, never the original data.
"""

import argparse
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from freedata import sound as S  # noqa: E402
from modules import sounds as M  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, '..', '..'))
ARCHIVE = M.ARCHIVE
#: Default bus volumes of Weiler (Audio.h) and the effect trim of Audio::mix: gain of a sound played with volume 255
EFFECT_BUS = 0.8 ** 2 * 0.7
UI_BUS = 0.6 ** 2

# Rules of the table check
TAIL_MAX_DB = -30.0
CENTROID_MAX = 3000.0
HIGH_MAX = 0.10
TARGET_TOLERANCE = 0.5


def read_wav(path):
    """(float samples (frames x channels), rate, raw bytes of the data chunk) of a 16 bit PCM wave."""
    with open(path, 'rb') as f:
        data = f.read()
    if data[:4] != b'RIFF' or data[8:12] != b'WAVE':
        raise ValueError('%s: not a wave file' % path)
    pos, fmt, pcm = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack('<I', data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b'fmt ':
            fmt = struct.unpack('<HHIIHH', body[:16])
        elif cid == b'data':
            pcm = body
        pos += 8 + size + (size & 1)
    if fmt is None or pcm is None or fmt[0] != 1 or fmt[5] != 16:
        raise ValueError('%s: not 16 bit PCM' % path)
    channels, rate = fmt[1], fmt[2]
    x = np.frombuffer(pcm[:len(pcm) // (2 * channels) * 2 * channels], dtype='<i2').astype(np.float64) / 32768.0
    return x.reshape(-1, channels), rate, pcm


def fnv1a(data):
    """Same hash as Audio.cpp (tag of a sound in the event list)."""
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def roles():
    with open(os.path.join(REPO, 'data', 'free', 'reference', 'roles.json'), encoding='utf-8') as f:
        rs = json.load(f)['roles']
    return {i: r['role'] for r in rs if r['archive'] == ARCHIVE for i in range(r['from'], r['to'] + 1)}


def load_sounds(src):
    """{index: (mono samples, rate, pcm bytes)} of the generated waves."""
    folder = os.path.join(src, ARCHIVE)
    out = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith('.wav'):
            x, rate, pcm = read_wav(os.path.join(folder, name))
            out[int(name.split('.')[0])] = (x[:, 0], rate, pcm)
    return out


def _features(x, sr):
    """Log energy in 16 bands (150-4800 Hz, log spaced) plus the log audible length: for the similarity column."""
    spec = np.abs(np.fft.rfft(x, 1 << 15)) ** 2
    f = np.fft.rfftfreq(1 << 15, 1.0 / sr)
    edges = np.geomspace(150, 4800, 17)
    bands = np.array([spec[(f >= a) & (f < b)].sum() for a, b in zip(edges, edges[1:])]) + 1e-12
    v = 10 * np.log10(bands / bands.sum())
    m = S.metrics(x, sr)
    return np.concatenate([v / 10.0, [2.0 * np.log2(max(m['audible'], 0.02) / 0.2)]])


def table(args):
    snd = load_sounds(args.src)
    names = roles()
    rows, feats = [], {}
    for i, (x, sr, _) in snd.items():
        if M.SOUNDS[i][1] is None:
            continue
        loop = i in M.LOOPS
        m = S.metrics(x, sr, loop=loop)
        phone = S.loudness(S.band(x, sr, 500.0, None, order=2), sr) - m['loud_db']
        vol = M.SOUNDS[i][2]
        game = m['loud_db'] + 20 * np.log10(vol / 255.0)
        feats[i] = _features(x, sr)
        rows.append((i, sr, m, phone, vol, game))
    problems = []
    lines = []
    head = ('idx', 'event', 'Hz', 'len s', 'aud s', 'peak', 'K200', 'target', 'game', 'centr', '>3k%', 'phone',
            'att ms', 'first', 'last', 'tail', 'seam', 'nearest')
    for i, sr, m, phone, vol, game in rows:
        others = [(np.linalg.norm(feats[i] - feats[j]), j) for j in feats if j != i and M.SOUNDS[j][0] is not
                  M.SOUNDS[i][0]]
        d, j = min(others)
        target = M.target(i)
        bad = []
        if m['peak_db'] > S.CEILING_DB + 0.01:
            bad.append('peak')
        if not (i in M.LOOPS) and (m['first_db'] > -90 or m['last_db'] > -90):
            bad.append('click')
        if not (i in M.LOOPS) and m['tail_db'] > TAIL_MAX_DB:
            bad.append('tail')
        if i in M.LOOPS and m['seam'] > 1.0:
            bad.append('seam')
        if abs(m['loud_db'] - target) > TARGET_TOLERANCE:
            bad.append('level')
        if m['centroid'] > CENTROID_MAX and M.SOUNDS[i][1] != 'bird':
            bad.append('centroid')
        if m['high'] > HIGH_MAX:
            bad.append('high')
        if abs(m['dc']) > 1e-3:
            bad.append('dc')
        if bad:
            problems.append((i, bad))
        fmt = lambda v: '-inf' if v < -150 else '%.0f' % v  # noqa: E731
        lines.append((str(i), names.get(i, '?')[:34], str(sr), '%.2f' % m['dur'], '%.2f' % m['audible'],
                      '%.1f' % m['peak_db'], '%.1f' % m['loud_db'], '%.1f' % target, '%.1f' % game,
                      '%.0f' % m['centroid'], '%.1f' % (100 * m['high']), '%.0f' % phone, '%.1f' % m['attack_ms'],
                      fmt(m['first_db']), fmt(m['last_db']), fmt(m['tail_db']),
                      '%.2f' % m['seam'] if 'seam' in m else '', '%d (%.1f)' % (j, d)))
    if args.markdown:
        print('| ' + ' | '.join(head) + ' |')
        print('|' + '---|' * len(head))
        for ln in lines:
            print('| ' + ' | '.join(ln) + ' |')
    else:
        widths = [max(len(r[k]) for r in [head] + lines) for k in range(len(head))]
        for r in [head] + lines:
            print('  '.join(c.ljust(w) if k == 1 else c.rjust(w) for k, (c, w) in enumerate(zip(r, widths))))
    games = [g for i, _, _, _, _, g in rows if M.SOUNDS[i][1] in ('work', 'event')]
    print('sounds: %d; in-game loudness of work/event sounds %.1f .. %.1f dB K200; problems: %d' %
          (len(rows), min(games), max(games), len(problems)))
    for i, bad in problems:
        print('  %d: %s' % (i, ', '.join(bad)))
    return 1 if (args.check and problems) else 0


def mix(args):
    x, rate, _ = read_wav(args.wav)
    snd = load_sounds(args.src)
    names = roles()
    tags = {fnv1a(pcm): i for i, (_, _, pcm) in snd.items()}
    events = []
    with open(args.wav + '.events', encoding='utf-8') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            t, kind, what, vol = line.rstrip('\n').split('\t')
            events.append((float(t), kind, what, float(vol)))
    peak = np.max(np.abs(x))
    clipped = int(np.sum(np.abs(x) >= 32767.0 / 32768.0))
    limiter = int(np.sum(np.abs(x) > 0.8))
    mono = x.mean(axis=1)
    w = int(0.2 * rate)
    n = len(mono) // w
    y = S._fft_filter(mono, rate, S.k_weight)
    ms = 10 * np.log10(np.mean(y[:n * w].reshape(n, w) ** 2, axis=1) + 1e-20)
    print('mix: %.1f s, %d Hz, peak %.1f dBFS, clipped samples %d, samples in the limiter (> 0.8) %d' %
          (len(x) / rate, rate, 20 * np.log10(max(peak, 1e-10)), clipped, limiter))
    print('mix loudness (dB K200 of 200 ms blocks): median %.1f, 90 %% %.1f, max %.1f' %
          (np.percentile(ms, 50), np.percentile(ms, 90), ms.max()))
    unknown = sorted({e[2] for e in events if e[1] == 'effect' and int(e[2], 16) not in tags})
    per = {}
    energy = {}
    loud = {}
    for t, kind, what, vol in events:
        if kind != 'effect' or int(what, 16) not in tags:
            continue
        i = tags[int(what, 16)]
        s, sr, _ = snd[i]
        g = vol / 255.0 * EFFECT_BUS
        per[i] = per.get(i, 0) + 1
        energy[i] = energy.get(i, 0.0) + float(np.sum(s * s)) / sr * g * g
        loud[i] = max(loud.get(i, -200.0), S.loudness(s, sr) + 20 * np.log10(g))
    ui = {}
    for t, kind, what, vol in events:
        if kind == 'ui':
            ui[what] = ui.get(what, 0) + 1
    total = sum(energy.values()) or 1.0
    med = float(np.median(list(loud.values()))) if loud else 0.0
    print('effects: %d events of %d sounds, interface sounds: %s' %
          (sum(per.values()), len(per), ', '.join('%s %d' % kv for kv in sorted(ui.items()))))
    print('  idx  events  share  K200 in mix  event')
    for i in sorted(per, key=lambda k: -energy[k]):
        print('  %3d  %6d  %4.1f%%  %6.1f       %s' % (i, per[i], 100 * energy[i] / total, loud[i], names.get(i, '?')))
    top = max(energy, key=energy.get) if energy else None
    print('loudest effect in the mix: %.1f dB above the median effect (%.1f dB K200)' %
          ((max(loud.values()) - med) if loud else 0.0, med))
    problems = []
    if clipped or peak >= 1.0:
        problems.append('clipping')
    if not per:
        problems.append('no effect heard')
    if unknown:
        problems.append('unknown sounds %s' % ', '.join(unknown))
    if top is not None and energy[top] / total > 0.5 and len(per) > 2:
        problems.append('sound %d holds %.0f %% of the effect energy' % (top, 100 * energy[top] / total))
    print('problems: %s' % ('; '.join(problems) if problems else 'none'))
    return 1 if (args.check and problems) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('table')
    t.add_argument('--src', default=os.path.join(REPO, 'build', 'freedata', 'src'))
    t.add_argument('--markdown', action='store_true')
    t.add_argument('--check', action='store_true')
    m = sub.add_parser('mix')
    m.add_argument('wav')
    m.add_argument('--src', default=os.path.join(REPO, 'build', 'freedata', 'src'))
    m.add_argument('--check', action='store_true')
    args = ap.parse_args()
    return table(args) if args.cmd == 'table' else mix(args)


if __name__ == '__main__':
    sys.exit(main())
