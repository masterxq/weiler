# SPDX-License-Identifier: GPL-2.0-or-later
"""Sound synthesis of the free world (AP14): wooden toy sounds made from damped partials and shaped noise.

Building blocks (all return float arrays at the sample rate `sr`, nominal peak about 1):
    strike      struck bar: damped partials (wood, marimba, glockenspiel ratios) plus a short noise transient
    modal       damped partials with explicit ratios, time constants and amplitudes, optional pitch glide
    burst       band limited noise burst with an exponential decay
    swept       noise through a band pass whose centre moves over time (whooshes, swishes, surf)
    grains      random tiny noise clicks (crackle, grain, gravel, sawing teeth)
    bubble      rising sine blip (a bubble, a drop, a plop)
    voice       harmonic source through formants with a pitch curve (animals)
    pluck       plucked string (bow)
Mixing on a Canvas, then finish(): low pass below 5 kHz (and below the Nyquist frequency of the slot's rate), DC
removal, raised cosine fades (first and last sample exactly 0) and the gain to a loudness target with a peak ceiling.

Loudness: K-weighted (BS.1770 shelf and high pass, as a magnitude response), mean square in a sliding 200 ms window,
maximum over the sound, in dB relative to full scale ("dB K200"). Short sounds are measured over 200 ms, which is
about the integration time of the ear for clicks and knocks.

Everything is deterministic: noise comes from numpy generators seeded by the caller.
"""

import numpy as np

#: Peak ceiling of every sound (dBFS)
CEILING_DB = -1.0
#: Window of the loudness measure (seconds)
LOUDNESS_WINDOW = 0.2
#: Highest frequency of the content (Hz); the slot's rate can lower it
LOWPASS_HZ = 4800.0

#: Partial ratios of a free wooden bar (free-free beam)
WOOD = (1.0, 2.756, 5.404, 8.933)
#: Marimba bar (undercut: fundamental, double octave, triple octave and a third)
MARIMBA = (1.0, 3.99, 9.2)
#: Glockenspiel bar (metal, same mode shapes as the free bar)
GLOCK = (1.0, 2.756, 5.404)
#: Small pebble or stone block (inharmonic, close modes)
STONE = (1.0, 1.61, 2.47, 3.53)
#: Hollow wooden shield or drum (circular plate)
PLATE = (1.0, 1.59, 2.14, 2.65)

_NOTES = {'C': -9, 'D': -7, 'E': -5, 'F': -4, 'G': -2, 'A': 0, 'B': 2}


def note(name):
    """Frequency of a note name like 'C5', 'F#4' or 'Bb3' (A4 = 440 Hz)."""
    semis = _NOTES[name[0]]
    rest = name[1:]
    while rest and rest[0] in '#b':
        semis += 1 if rest[0] == '#' else -1
        rest = rest[1:]
    return 440.0 * 2.0 ** ((semis + 12 * (int(rest) - 4)) / 12.0)


def samples(sr, dur):
    return max(1, int(round(dur * sr)))


def timeline(sr, dur):
    return np.arange(samples(sr, dur)) / float(sr)


def nyquist_limit(sr):
    """Highest partial frequency that is synthesized at this rate."""
    return min(LOWPASS_HZ, 0.43 * sr)


# ---------------------------------------------------------------------------------------------------------------------
# Filters (frequency domain, zero padded: no wrap around)


def _fft_filter(x, sr, mag):
    n = len(x)
    pad = 1 << int(np.ceil(np.log2(n + max(1024, n // 2))))
    spec = np.fft.rfft(x, pad)
    f = np.fft.rfftfreq(pad, 1.0 / sr)
    return np.fft.irfft(spec * mag(f), pad)[:n]


def band(x, sr, lo=None, hi=None, order=2):
    """Butterworth-like band pass magnitude (zero phase); lo/hi None for a pure high or low pass."""
    def mag(f):
        m = np.ones_like(f)
        if lo:
            with np.errstate(divide='ignore'):
                m = m / np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
        if hi:
            m = m / np.sqrt(1.0 + (f / hi) ** (2 * order))
        return m
    return _fft_filter(x, sr, mag)


def resonate(x, sr, peaks, floor=0.0):
    """Sum of resonances [(centre Hz, bandwidth Hz, gain)] applied to x (zero phase)."""
    def mag(f):
        m = np.full_like(f, floor)
        for fc, bw, g in peaks:
            m = m + g / (1.0 + ((f - fc) / (0.5 * bw)) ** 2)
        return m
    return _fft_filter(x, sr, mag)


def lowpass(x, sr, cutoff, taps=63):
    """Linear phase FIR low pass (Blackman windowed sinc)."""
    fc = min(cutoff, 0.45 * sr) / sr
    k = np.arange(taps) - (taps - 1) / 2.0
    h = 2 * fc * np.sinc(2 * fc * k) * np.blackman(taps)
    h /= h.sum()
    return np.convolve(x, h, mode='same')


def k_weight(f):
    """Magnitude of the K weighting (BS.1770 pre filter: +4 dB shelf above ~1.5 kHz, high pass at ~38 Hz)."""
    f2 = f * f
    shelf = 10.0 ** (4.0 / 20.0 * f2 / (f2 + 1500.0 ** 2))
    hp = f2 / np.sqrt(f2 * f2 + 38.0 ** 4)
    return shelf * hp


# ---------------------------------------------------------------------------------------------------------------------
# Envelopes


def attack_release(t, attack, decay):
    """Raised cosine attack, then an exponential decay with time constant `decay`."""
    a = np.ones_like(t)
    if attack > 0:
        m = t < attack
        a[m] = 0.5 - 0.5 * np.cos(np.pi * t[m] / attack)
    return a * np.exp(-np.maximum(t - attack, 0.0) / decay)


def swell(t, rise, fall, hold=0.0):
    """sin^2 rise, hold, sin^2 fall (zero at both ends)."""
    e = np.zeros_like(t)
    r = t < rise
    e[r] = np.sin(0.5 * np.pi * t[r] / rise) ** 2
    h = (t >= rise) & (t < rise + hold)
    e[h] = 1.0
    d = (t >= rise + hold) & (t < rise + hold + fall)
    e[d] = np.cos(0.5 * np.pi * (t[d] - rise - hold) / fall) ** 2
    return e


# ---------------------------------------------------------------------------------------------------------------------
# Sources


def modal(sr, f0, ratios, taus, amps, dur=None, glide=None, attack=0.0008, phases=None):
    """Damped partials f0*ratio with time constants `taus` (s) and amplitudes; partials above the rate's limit are
    dropped. glide = (end ratio, time constant): the pitch falls (or rises) exponentially from f0 to f0*end."""
    if dur is None:
        dur = min(3.0, 7.0 * max(taus))
    t = timeline(sr, dur)
    if glide:
        end, tc = glide
        curve = end + (1.0 - end) * np.exp(-t / tc)
    else:
        curve = np.ones_like(t)
    base = 2 * np.pi * np.cumsum(f0 * curve) / sr
    out = np.zeros_like(t)
    lim = nyquist_limit(sr)
    for k, (r, tau, a) in enumerate(zip(ratios, taus, amps)):
        if f0 * r * curve.max() >= lim or a == 0:
            continue
        ph = phases[k] if phases else 0.0
        out += a * np.sin(base * r + ph) * np.exp(-t / tau)
    if attack > 0:
        n = min(len(t), samples(sr, attack))
        out[:n] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)
    return out


def strike(sr, f0, ratios=WOOD, tau=0.06, falloff=1.6, hardness=0.45, rng=None, click=0.25, click_hz=(1500, 4000),
           glide=None, dur=None, taus=None, amps=None):
    """Struck bar: partial k decays with tau / ratio**falloff (wood: high falloff, metal: low falloff); `hardness`
    (0..1) sets how strong the upper partials are; `click` adds a few milliseconds of band limited noise."""
    taus = taus or [tau / r ** falloff for r in ratios]
    amps = amps or [hardness ** k / (1.0 + 0.15 * k) for k in range(len(ratios))]
    out = modal(sr, f0, ratios, taus, amps, dur=dur, glide=glide)
    if click > 0 and rng is not None:
        b = burst(sr, rng, 0.012, click_hz[0], click_hz[1], decay=0.0025)
        n = min(len(out), len(b))
        out[:n] += click * b[:n] * np.max(np.abs(out)) / (np.max(np.abs(b)) or 1.0)
    return out


def noise(rng, n):
    return rng.standard_normal(n)


def brown(rng, n, sr, corner=60.0):
    """Red (1/f^2) noise above `corner` Hz, unit RMS."""
    x = _fft_filter(noise(rng, n), sr, lambda f: 1.0 / np.maximum(f, corner))
    return x / (np.sqrt(np.mean(x * x)) or 1.0)


def burst(sr, rng, dur, lo, hi, decay=0.01, attack=0.0005):
    """Noise burst between lo and hi Hz with an exponential decay."""
    t = timeline(sr, dur)
    x = band(noise(rng, len(t)), sr, lo, min(hi, nyquist_limit(sr)))
    x /= np.max(np.abs(x)) or 1.0
    return x * attack_release(t, attack, decay)


def swept(sr, rng, dur, centre, q=3.0, envelope=None, frame=256):
    """Noise through a band pass whose centre frequency follows centre(t) (array or callable), overlap add of short
    Hann frames; `envelope` (array or callable of t) shapes the amplitude."""
    t = timeline(sr, dur)
    n = len(t)
    fc = centre(t) if callable(centre) else np.asarray(centre)
    hop = frame // 4
    src = noise(rng, n + 2 * frame)
    out = np.zeros(n + 2 * frame)
    win = np.hanning(frame + 1)[:-1]
    f = np.fft.rfftfreq(frame, 1.0 / sr)
    lim = nyquist_limit(sr)
    for start in range(0, n + frame, hop):
        c = fc[min(n - 1, max(0, start - frame // 2))]
        c = min(c, lim)
        bw = c / q
        mag = 1.0 / (1.0 + ((f - c) / (0.5 * bw)) ** 2)
        seg = np.fft.irfft(np.fft.rfft(src[start:start + frame] * win) * mag, frame)
        out[start:start + frame] += seg * win
    out = out[frame // 2:frame // 2 + n]
    out /= np.max(np.abs(out)) or 1.0
    if envelope is not None:
        out *= envelope(t) if callable(envelope) else envelope
    return out


def grains(sr, rng, dur, rate, lo, hi, grain=0.0015, level=None, density=None):
    """Poisson clicks: `rate` per second (density(t) scales it), each a tiny noise grain between lo and hi Hz with
    a random level (`level` = (min, max) linear)."""
    t = timeline(sr, dur)
    n = len(t)
    out = np.zeros(n)
    expected = rate * dur
    count = rng.poisson(expected) if expected > 0 else 0
    times = np.sort(rng.uniform(0, dur, count))
    if density is not None:
        keep = rng.uniform(0, 1, count) < np.clip(density(times), 0, 1)
        times = times[keep]
    lo_lvl, hi_lvl = level or (0.3, 1.0)
    g = samples(sr, grain * 6)
    gt = np.arange(g) / sr
    for at in times:
        i = int(at * sr)
        m = min(g, n - i)
        if m <= 0:
            continue
        shape = noise(rng, g) * np.exp(-gt / grain)
        out[i:i + m] += rng.uniform(lo_lvl, hi_lvl) * shape[:m]
    out = band(out, sr, lo, min(hi, nyquist_limit(sr)))
    return out / (np.max(np.abs(out)) or 1.0)


def bubble(sr, f0, rise=1.6, tau=0.025, dur=None):
    """A bubble or a drop: sine rising from f0 to about f0*rise, decaying with tau."""
    dur = dur or 5 * tau
    t = timeline(sr, dur)
    f = f0 * (1.0 + (rise - 1.0) * (1.0 - np.exp(-t / (1.5 * tau))))
    return np.sin(2 * np.pi * np.cumsum(f) / sr) * attack_release(t, 0.002, tau)


def chirp(sr, f_start, f_end, dur, shape=None, curve=1.0):
    """Sine gliding from f_start to f_end (curve > 1: change late), amplitude shape(t) or sin^2 bell."""
    t = timeline(sr, dur)
    u = (t / dur) ** curve
    f = f_start + (f_end - f_start) * u
    s = np.sin(2 * np.pi * np.cumsum(f) / sr)
    env = shape(t) if shape else np.sin(np.pi * t / dur) ** 2
    return s * env


def voice(sr, dur, f0, formants, tilt=-9.0, envelope=None, rng=None, jitter=0.0, harmonics=60):
    """Harmonic source with pitch f0(t) (callable or array) through formants [(centre Hz, bandwidth Hz, gain)], a
    centre may be a callable of t (gliding vowel); `tilt` dB per octave source slope; `jitter` relative random pitch
    wobble (rough voices)."""
    t = timeline(sr, dur)
    f = f0(t) if callable(f0) else np.asarray(f0, dtype=float)
    if jitter and rng is not None:
        wob = band(noise(rng, len(t)), sr, None, 30.0)
        wob /= np.max(np.abs(wob)) or 1.0
        f = f * (1.0 + jitter * wob)
    phase = 2 * np.pi * np.cumsum(f) / sr
    lim = nyquist_limit(sr)
    out = np.zeros_like(t)
    centres = [(fc(t) if callable(fc) else fc, bw, g) for fc, bw, g in formants]
    for k in range(1, harmonics + 1):
        fk = k * f
        if fk.min() >= lim:
            break
        a = (k ** (tilt / 6.02))
        resp = np.zeros_like(t)
        for fc, bw, g in centres:
            resp += g / (1.0 + ((fk - fc) / (0.5 * bw)) ** 2)
        a = a * resp * (fk < lim)
        out += a * np.sin(k * phase)
    out /= np.max(np.abs(out)) or 1.0
    if envelope is not None:
        out *= envelope(t) if callable(envelope) else envelope
    return out


def pluck(sr, f0, dur, bright=0.6, tau=0.35, bend=0.0):
    """Plucked string: harmonics 1/k^(1-bright) with faster decay for higher harmonics; `bend` > 0 lets the pitch
    settle from f0*(1+bend) (string release)."""
    k = np.arange(1, 25)
    ratios = list(k.astype(float))
    taus = list(tau / k ** 0.7)
    amps = list(1.0 / k ** (1.6 - bright) * np.abs(np.sin(np.pi * k * 0.18)))
    glide = (1.0 / (1.0 + bend), 0.02) if bend else None
    f_start = f0 * (1.0 + bend)
    return modal(sr, f_start, ratios, taus, amps, dur=dur, glide=glide, attack=0.0005)


def echo(x, sr, taps, cutoff=None):
    """Add delayed copies [(delay s, gain)] (each low passed at `cutoff`), keeps the length plus the last delay."""
    last = max(d for d, _ in taps)
    out = np.concatenate([x, np.zeros(samples(sr, last))])
    src = band(x, sr, None, cutoff) if cutoff else x
    for d, g in taps:
        i = samples(sr, d)
        out[i:i + len(src)] += g * src
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Mixing and finishing


class Canvas:
    """Mono mix buffer of a fixed length."""

    def __init__(self, sr, dur):
        self.sr = sr
        self.x = np.zeros(samples(sr, dur))

    def add(self, sig, at=0.0, gain=1.0):
        i = int(round(at * self.sr))
        n = min(len(sig), len(self.x) - i)
        if n > 0:
            self.x[i:i + n] += gain * np.asarray(sig[:n])
        return self


def normalize_peak(x):
    return x / (np.max(np.abs(x)) or 1.0)


def _fades(x, sr, fade_in, fade_out):
    y = x.copy()
    n_in = max(2, samples(sr, fade_in))
    n_out = max(2, samples(sr, fade_out))
    y[:n_in] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n_in) / n_in)
    y[-n_out:] *= 0.5 + 0.5 * np.cos(np.pi * (np.arange(n_out) + 1) / n_out)
    y[0] = 0.0
    y[-1] = 0.0
    return y


def finish(x, sr, target_db, ceiling_db=CEILING_DB, fade_in=0.001, fade_out=0.015, loop=False):
    """Low pass, DC removal, fades (not for loops), gain to the loudness target limited by the peak ceiling.
    Returns (samples, gain_db, shortfall_db): shortfall > 0 when the ceiling kept the sound below its target."""
    y = lowpass(np.asarray(x, dtype=float), sr, nyquist_limit(sr) * 1.05) if not loop else np.asarray(x, float)
    if not loop:
        y = band(y, sr, 30.0, None, order=2)
        y = _fades(y, sr, fade_in, fade_out)
    level = loudness(y, sr)
    gain_db = target_db - level
    peak = np.max(np.abs(y)) or 1.0
    max_gain_db = ceiling_db - 20 * np.log10(peak)
    shortfall = max(0.0, gain_db - max_gain_db)
    gain_db = min(gain_db, max_gain_db)
    return y * 10.0 ** (gain_db / 20.0), gain_db, shortfall


def periodic_noise(rng, n, sr, mag):
    """Noise of exactly n samples that repeats without a seam (random phases, magnitude mag(f)), unit RMS."""
    f = np.fft.rfftfreq(n, 1.0 / sr)
    spec = mag(f) * np.exp(2j * np.pi * rng.uniform(0, 1, len(f)))
    spec[0] = 0.0
    spec[f >= nyquist_limit(sr)] = 0.0
    x = np.fft.irfft(spec, n)
    return x / (np.sqrt(np.mean(x * x)) or 1.0)


# ---------------------------------------------------------------------------------------------------------------------
# Measurements


def loudness(x, sr, window=LOUDNESS_WINDOW):
    """dB K200: maximum K-weighted mean square in a sliding window (dB re full scale; a full scale sine reads -3)."""
    x = np.asarray(x, dtype=float)
    w = samples(sr, window)
    y = _fft_filter(np.concatenate([x, np.zeros(w)]), sr, k_weight)
    c = np.concatenate([[0.0], np.cumsum(y * y)])
    ms = (c[w:] - c[:-w]) / w if len(c) > w else np.array([c[-1] / w])
    return 10 * np.log10(max(np.max(ms), 1e-20))


def centroid(x, sr):
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    return float((spec * f).sum() / (spec.sum() or 1.0))


def high_share(x, sr, above=3000.0):
    """Share of the energy above `above` Hz."""
    spec = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sr)
    return float(spec[f > above].sum() / (spec.sum() or 1.0))


def _db(v):
    return 20 * np.log10(max(v, 1e-10))


def metrics(x, sr, loop=False):
    """Objective numbers of one sound: peak, RMS, loudness (dB K200), length, spectral centroid, energy share above
    3 kHz, audible length (until the last 20 ms block within 30 dB of the loudest), attack time (to half the peak),
    clicks: |first|, |last| sample re peak, level of the last 20 ms re the
    loudest 20 ms (a sound that was cut instead of decaying reads high), for loops the seam jump re the 99th
    percentile of the sample steps (<= 1: no click)."""
    x = np.asarray(x, dtype=float)
    peak = np.max(np.abs(x)) or 1e-10
    w = max(1, samples(sr, 0.02))
    frames = len(x) // w
    if frames >= 2:
        rms20 = np.sqrt(np.mean(x[:frames * w].reshape(frames, w) ** 2, axis=1))
        tail = _db(np.sqrt(np.mean(x[-w:] ** 2))) - _db(rms20.max())
    else:
        tail = 0.0
    half = np.nonzero(np.abs(x) >= 0.5 * peak)[0]
    if frames >= 1:
        rms20 = np.sqrt(np.mean(x[:frames * w].reshape(frames, w) ** 2, axis=1))
        loud = np.nonzero(rms20 >= rms20.max() * 10 ** (-30 / 20.0))[0]
        audible = (loud[-1] + 1) * w / float(sr)
    else:
        audible = len(x) / float(sr)
    m = dict(
        peak_db=_db(peak),
        rms_db=_db(np.sqrt(np.mean(x * x))),
        loud_db=loudness(x, sr),
        dur=len(x) / float(sr),
        audible=audible,
        centroid=centroid(x, sr),
        high=high_share(x, sr),
        attack_ms=1000.0 * (half[0] / sr if len(half) else 0.0),
        first_db=_db(abs(x[0])) - _db(peak),
        last_db=_db(abs(x[-1])) - _db(peak),
        tail_db=tail,
        dc=float(np.mean(x)),
    )
    if loop:
        steps = np.abs(np.diff(np.concatenate([x, x[:1]])))
        m['seam'] = float(abs(x[-1] - x[0]) / (np.percentile(steps, 99) or 1e-10))
    return m
