# SPDX-License-Identifier: GPL-2.0-or-later
"""Sound entries of SOUND.LST: mono waves, a minimal XMIDI, the sample rates of RTTR/sound.scs.

convertSounds (RTTR core) writes the rate of sound.scs into the header of every listed wave, so a wave has to be
synthesized at exactly that rate (6000 to 11025 Hz), otherwise it plays at the wrong pitch.
"""

import os
import re
import struct

import numpy as np

DEFAULT_RATE = 11025


def sound_rates(sound_scs):
    """{index: sample rate} of the waves that convertSounds converts (RTTR/sound.scs)."""
    rates = {}
    with open(sound_scs, encoding='utf-8') as f:
        for line in f:
            m = re.match(r'\s*(\d+)\s+(\d+)', line)
            if m:
                rates[int(m.group(1))] = int(m.group(2))
    return rates


def encode_wav(samples, rate):
    """16 bit mono PCM wave of float samples in [-1, 1] (canonical 44 byte header)."""
    pcm = np.clip(np.round(np.asarray(samples, dtype=np.float64) * 32767.0), -32768, 32767).astype('<i2').tobytes()
    fmt = struct.pack('<HHIIHH', 1, 1, rate, rate * 2, 2, 16)
    body = b'WAVE' + b'fmt ' + struct.pack('<I', len(fmt)) + fmt + b'data' + struct.pack('<I', len(pcm)) + pcm
    return b'RIFF' + struct.pack('<I', len(body)) + body


def write_wav(path, samples, rate):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(encode_wav(samples, rate))


def minimal_xmidi():
    """XMIDI with one empty sequence (same structure as makeXMidi in src/tools/datatool/SelfTest.cpp)."""
    evnt = b'EVNT' + struct.pack('>I', 4) + b'\xff\x2f\x00\x00'
    form = b'FORM' + struct.pack('>I', 4 + len(evnt)) + b'XMID' + evnt
    return (b'FORM' + struct.pack('>I', 14) + b'XDIR' + b'INFO' + struct.pack('>I', 2) + struct.pack('<H', 1) +
            b'CAT ' + struct.pack('>I', 4 + len(form)) + b'XMID' + form)


def knock(rate, freq, duration=0.14, level=0.22, ratios=(1.0, 2.76, 5.40), decay=28.0):
    """Short wooden knock: damped partials with wood bar ratios plus a tiny noise transient."""
    n = max(1, int(rate * duration))
    t = np.arange(n) / rate
    out = np.zeros(n)
    for k, r in enumerate(ratios):
        f = freq * r
        if f >= rate / 2.2:
            continue
        out += np.sin(2 * np.pi * f * t) * np.exp(-t * decay * (1 + k)) / (1 + k)
    rng = np.random.default_rng(int(freq * 1000) & 0xFFFFFFFF)
    m = min(n, int(rate * 0.004))
    out[:m] += rng.uniform(-0.3, 0.3, m) * np.linspace(1, 0, m)
    fade = min(n, int(rate * 0.01))
    out[-fade:] *= np.linspace(1, 0, fade)
    peak = np.max(np.abs(out)) or 1.0
    return out / peak * level
