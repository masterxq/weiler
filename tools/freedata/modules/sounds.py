# SPDX-License-Identifier: GPL-2.0-or-later
"""Sound effects (SOUND.LST, AP14): the toy village heard up close. Wooden knocks, marimba and glockenspiel notes,
felt plops, toy whistles, all synthesized (freedata.sound), no recorded samples.

Every wave entry of SOUND.LST is written at the rate RTTR/sound.scs gives its slot (convertSounds writes that rate
into the header), 16 bit mono. Index 0 is the (unused) XMIDI track, 108 a few samples of silence like the original.

Levels: each sound has a class with an in-game loudness target (dB K200, see freedata.sound) and the volume the core
plays it with (playNOSound default 255, builder and shipwright 100-160, shovel 200, animals and birds 50-70, surf
55 + 2 * water percent). The file is set to target - volume in dB, so that every effect arrives at the mixer with the
loudness of its class. Pitched sounds use C major pentatonic notes (C D E G A), which sit in the keys of the music.

    index  event (roles.json)                     sound
    51     brewer brewing                         paddle knock on the tub, bubbles, slosh
    52     armorer hammer strike                  wooden hammer on a little anvil: knock and a glockenspiel ring (C6)
    53     woodcutter axe hit                     hollow wood tock (E4), crack, a chip landing
    54/55  saw stroke 1/2                         rasping teeth through blade and wood resonances, push up, pull down
    56     pick on stone (stonemason, geologist)  pebble click (A5) with grit and debris
    57     sapling planted                        felt plop, two marimba notes (G5 C6)
    58     iron founder / minter                  press thump (G3), coin ring (E6), soft sizzle
    59     miner pickaxe                          stone click (E5) with tunnel echo
    62     fishing rod cast / pulled out          whoosh, the float plips into the water
    64     farmer scythe                          swish through the stalks, stalk ticks
    65     pig breeder feeding                    bucket knock, grain rattling into the trough
    66     cleaver chop / tamping                 dull block thock (D4)
    68     bread into / out of the oven           wooden peel scraping, set down
    72     hammer, kneeling / bench               small mallet tick (G5) with a nail ping
    74     hunter shot                            bow string twang (G3), arrow whoosh
    76     shovel dig                             crunching soil, felt plop of the blade
    77     windmill sails                         two sail whooshes, toy clapper, creak
    78     hammer, standing                       mallet knock on a beam (G4)
    81     geologist hammer tap                   light stone tap (D6)
    82     well bucket / winch                    winch ratchet, rope creak, splash and bubbles
    84     boat carrier rowing                    oar knock, splash, bubbles
    85     tree falls                             creaking, whoosh, crash with two bounces, leaves settling
    86     pig oink                               two nasal "oink" vowels
    87-91  birds (not played by Weiler yet)       toy whistles: chirps, water warbler, cuckoo, tiu, trill
    93     temple offering (addon, off)           fire whoosh with crackle
    94     sheep bleat                            pulsing "maeh"
    95     duck quack                             two wooden duck call quacks
    96     fire crackle                           crackles and pops over a soft roar
    98-100 surf loops (not played by Weiler yet)  seamless loops of swelling surf, 2 or 3 waves
    101    swords clash (parry)                   sabre clack on the hollow shield, tin boss ring
    103    attack swing                           short whoosh
    104    soldier dies                           toppling clatter, dust puff, falling marimba (E5 C5)
    105    soldier hit                            wooden bonk with falling pitch
    107    geologist cheers                       glockenspiel arpeggio C5 E5 G5 C6
    others never referenced (61, 67, 69, 70, 92, 102, 109-114): soft knocks and notes, 110 a little fanfare, 114 a coo
"""

import os

import numpy as np

from freedata import sound as S, wav
from freedata.manifest import Job

NAME = 'sounds'
PLACEHOLDER = False

ARCHIVE = 'DATA/SOUNDDAT/SOUND.LST'

#: In-game loudness targets (dB K200 after the playback volume of the core)
CLASSES = {
    'work': -24.0,      # frequent work sounds: knocks, saws, hammers
    'event': -23.0,     # rarer, important moments: tree falls, death, cheer
    'soft': -26.0,      # gentle sounds: water, swishes, bubbles, oven
    'ambient': -28.0,   # animals, fire, mill, surf
    'bird': -30.0,      # bird whistles
}

#: Number of jobs (sounds are fast; a few jobs use the cores)
JOBS = 6


def _marimba(sr, f, rng, tau=0.35):
    return S.strike(sr, f, S.MARIMBA, tau=tau, falloff=1.3, hardness=0.3, rng=rng, click=0.12, click_hz=(700, 2500))


def _glock(sr, f, tau=0.35):
    return S.modal(sr, f, S.GLOCK, (tau, tau * 0.3, tau * 0.12), (1.0, 0.3, 0.08), attack=0.0006)


def _knock(sr, f, rng, tau=0.04, hardness=0.45, click=0.3):
    return S.strike(sr, f, S.WOOD, tau=tau, falloff=1.4, hardness=hardness, rng=rng, click=click, click_hz=(1200, 3800))


# ---------------------------------------------------------------------------------------------------------------------
# Work


def brew(sr, rng):
    dur = 0.95
    c = S.Canvas(sr, dur)
    c.add(_knock(sr, S.note('C4'), rng, tau=0.05, hardness=0.3, click=0.15), gain=0.45)
    slosh = S.swept(sr, rng, dur, lambda t: 380 + 240 * np.sin(2 * np.pi * 1.6 * t) ** 2, q=1.6,
                    envelope=lambda t: S.swell(t, 0.25, 0.62, 0.05))
    c.add(slosh, gain=0.22)
    for at in (0.12, 0.25, 0.33, 0.47, 0.6, 0.71):
        c.add(S.bubble(sr, rng.uniform(330, 560), rise=rng.uniform(1.4, 1.8), tau=rng.uniform(0.02, 0.032)), at=at,
              gain=rng.uniform(0.45, 0.8))
    return c.x


def anvil(sr, rng):
    c = S.Canvas(sr, 0.75)
    c.add(_knock(sr, S.note('G4'), rng, tau=0.03, hardness=0.4, click=0.45), gain=0.55)
    c.add(_glock(sr, S.note('C6'), tau=0.16), gain=0.5)
    c.add(S.modal(sr, S.note('C6') * 1.5, (1.0,), (0.05,), (1.0,)), gain=0.08)
    return c.x


def axe(sr, rng):
    c = S.Canvas(sr, 0.26)
    c.add(S.strike(sr, S.note('E4'), S.WOOD, tau=0.06, falloff=1.4, hardness=0.62, rng=rng, click=0.45,
                   click_hz=(1200, 3500)))
    c.add(S.modal(sr, 140.0, (1.0, 1.52), (0.03, 0.02), (1.0, 0.4)), gain=0.25)
    c.add(_knock(sr, S.note('A5'), rng, tau=0.015, hardness=0.3, click=0.2), at=0.085, gain=0.14)
    return c.x


def _teeth(sr, rng, dur, rate0, rate1):
    """Impulses of saw teeth at a rate gliding from rate0 to rate1, each a short noise grain."""
    t = S.timeline(sr, dur)
    rate = rate0 + (rate1 - rate0) * t / dur
    phase = np.cumsum(rate) / sr
    hits = np.nonzero(np.diff(np.floor(phase)) > 0)[0]
    g = S.samples(sr, 0.004)
    gt = np.arange(g) / sr
    x = np.zeros(len(t))
    for i in hits:
        m = min(g, len(t) - i)
        x[i:i + m] += rng.uniform(0.6, 1.0) * (S.noise(rng, g) * np.exp(-gt / 0.0012))[:m]
    return x


def saw(push):
    def make(sr, rng):
        dur = 0.3
        t = S.timeline(sr, dur)
        rate0, rate1 = (90.0, 135.0) if push else (125.0, 85.0)
        blade = 1150.0 if push else 950.0
        x = _teeth(sr, rng, dur, rate0, rate1)
        x = S.resonate(x, sr, [(blade, 500, 1.0), (blade * 2.05, 900, 0.45), (420, 220, 0.5)], floor=0.04)
        x = S.normalize_peak(x)
        rasp = S.swept(sr, rng, dur, np.full(len(t), blade * 1.2), q=1.5)
        return (x + 0.3 * rasp) * S.swell(t, 0.1, 0.2)
    return make


def _stone(sr, rng, f0, tau, dur, debris=0.25):
    c = S.Canvas(sr, dur)
    c.add(S.strike(sr, f0, S.STONE, tau=tau, falloff=1.0, hardness=0.65, rng=rng, click=0.55, click_hz=(1800, 4500)))
    if debris:
        d = S.grains(sr, rng, 0.12, 45, 1800, 4500, grain=0.0008, level=(0.2, 1.0))
        c.add(d * np.exp(-S.timeline(sr, 0.12) / 0.04), at=0.025, gain=debris)
    return c.x


def stonemason(sr, rng):
    return _stone(sr, rng, S.note('A5'), 0.03, 0.22)


def miner(sr, rng):
    x = _stone(sr, rng, S.note('E5'), 0.035, 0.2, debris=0.2)
    x = x + 0.5 * S.strike(sr, 180.0, S.WOOD, tau=0.04, hardness=0.3, rng=rng, click=0.0, dur=len(x) / sr)
    return S.echo(x, sr, [(0.11, 0.32), (0.22, 0.15), (0.33, 0.06)], cutoff=1800)


def geologist_tap(sr, rng):
    return _stone(sr, rng, S.note('D6'), 0.018, 0.14, debris=0.0)


def sapling(sr, rng):
    c = S.Canvas(sr, 0.75)
    c.add(S.modal(sr, 230.0, (1.0, 2.1), (0.035, 0.015), (1.0, 0.3), glide=(0.6, 0.03)), gain=0.8)
    c.add(S.burst(sr, rng, 0.05, 200, 1200, decay=0.012), gain=0.3)
    c.add(_marimba(sr, S.note('G5'), rng, tau=0.15), at=0.06, gain=0.42)
    c.add(_marimba(sr, S.note('C6'), rng, tau=0.15), at=0.15, gain=0.34)
    return c.x


def founder(sr, rng):
    dur = 1.7
    c = S.Canvas(sr, dur)
    c.add(S.strike(sr, S.note('G3'), S.WOOD, tau=0.09, falloff=1.4, hardness=0.45, rng=rng, click=0.3,
                   click_hz=(800, 2500)), gain=0.9)
    c.add(_glock(sr, S.note('E6'), tau=0.28), at=0.1, gain=0.3)
    c.add(_glock(sr, S.note('G6'), tau=0.2), at=0.16, gain=0.14)
    sz = S.grains(sr, rng, 1.35, 900, 1200, 3200, grain=0.0007, level=(0.2, 1.0))
    t = S.timeline(sr, 1.35)
    c.add(S.normalize_peak(sz) * S.attack_release(t, 0.06, 0.35) * (0.75 + 0.25 * np.sin(2 * np.pi * 7 * t)),
          at=0.18, gain=0.12)
    return c.x


def fishing(sr, rng):
    c = S.Canvas(sr, 0.62)
    c.add(S.swept(sr, rng, 0.26, lambda t: 500 + 1500 * t / 0.26, q=2.5,
                  envelope=lambda t: S.swell(t, 0.12, 0.14)), gain=0.55)
    c.add(S.bubble(sr, 850, rise=1.7, tau=0.03), at=0.3, gain=0.7)
    c.add(S.burst(sr, rng, 0.12, 600, 3000, decay=0.03), at=0.3, gain=0.18)
    c.add(S.bubble(sr, 1100, rise=1.5, tau=0.02), at=0.39, gain=0.35)
    return c.x


def scythe(sr, rng):
    c = S.Canvas(sr, 0.32)
    c.add(S.swept(sr, rng, 0.28, lambda t: 1400 + 1000 * np.sin(np.pi * t / 0.28), q=2.0,
                  envelope=lambda t: S.swell(t, 0.07, 0.21)), gain=0.7)
    st = S.grains(sr, rng, 0.12, 70, 1500, 3800, grain=0.0007, level=(0.3, 1.0))
    c.add(st * S.swell(S.timeline(sr, 0.12), 0.02, 0.1), at=0.07, gain=0.3)
    return c.x


def feeding(sr, rng):
    c = S.Canvas(sr, 0.68)
    c.add(_knock(sr, S.note('C4'), rng, tau=0.05, hardness=0.4, click=0.2), gain=0.6)
    t = S.timeline(sr, 0.5)
    pour = S.grains(sr, rng, 0.5, 260, 1200, 4000, grain=0.0009, level=(0.2, 1.0))
    c.add(pour * S.swell(t, 0.05, 0.38, 0.05), at=0.06, gain=0.45)
    c.add(S.swept(sr, rng, 0.5, np.full(len(t), 420.0), q=1.5, envelope=lambda tt: S.swell(tt, 0.1, 0.35)),
          at=0.08, gain=0.18)
    return c.x


def cleaver(sr, rng):
    c = S.Canvas(sr, 0.17)
    c.add(S.strike(sr, S.note('D4'), S.WOOD, tau=0.035, falloff=1.8, hardness=0.6, rng=rng, click=0.5,
                   click_hz=(800, 2500)))
    c.add(S.burst(sr, rng, 0.05, 250, 1200, decay=0.012), gain=0.45)
    return c.x


def oven(sr, rng):
    c = S.Canvas(sr, 0.7)
    t = S.timeline(sr, 0.38)
    rough = np.abs(S.band(S.noise(rng, len(t)), sr, 20, 60))
    rough /= np.max(rough) or 1.0
    scrape = S.swept(sr, rng, 0.38, lambda tt: 900 + 300 * tt / 0.38, q=1.8,
                     envelope=lambda tt: S.swell(tt, 0.08, 0.25, 0.05))
    c.add(scrape * (0.6 + 0.4 * rough), gain=0.45)
    c.add(_knock(sr, S.note('D4'), rng, tau=0.06, hardness=0.35, click=0.2), at=0.4, gain=0.55)
    return c.x


def bench_hammer(sr, rng):
    c = S.Canvas(sr, 0.14)
    c.add(S.strike(sr, S.note('G5'), S.WOOD, tau=0.032, falloff=1.4, hardness=0.5, rng=rng, click=0.4,
                   click_hz=(1800, 4200)))
    c.add(S.modal(sr, S.note('D7'), (1.0,), (0.035,), (1.0,)), gain=0.1)
    return c.x


def beam_hammer(sr, rng):
    c = S.Canvas(sr, 0.18)
    c.add(S.strike(sr, S.note('G4'), S.WOOD, tau=0.045, falloff=1.4, hardness=0.45, rng=rng, click=0.35,
                   click_hz=(1000, 2500)))
    c.add(S.modal(sr, 130.0, (1.0, 1.5), (0.03, 0.02), (1.0, 0.4)), gain=0.35)
    return c.x


def bow(sr, rng):
    c = S.Canvas(sr, 0.72)
    c.add(S.pluck(sr, S.note('G3'), 0.72, bright=0.7, tau=0.22, bend=0.04), gain=0.8)
    c.add(_knock(sr, S.note('C5'), rng, tau=0.02, hardness=0.3, click=0.2), gain=0.2)
    c.add(S.swept(sr, rng, 0.18, lambda t: 2100 - 1300 * t / 0.18, q=3.0,
                  envelope=lambda t: S.swell(t, 0.03, 0.15)), at=0.02, gain=0.3)
    return c.x


def shovel(sr, rng):
    c = S.Canvas(sr, 0.3)
    t = S.timeline(sr, 0.22)
    crunch = S.grains(sr, rng, 0.22, 500, 300, 2200, grain=0.0012, level=(0.2, 1.0))
    c.add(crunch * S.swell(t, 0.012, 0.2), gain=0.55)
    c.add(S.burst(sr, rng, 0.16, 100, 700, decay=0.04), gain=0.45)
    c.add(S.modal(sr, 160.0, (1.0, 2.3), (0.03, 0.015), (1.0, 0.5), glide=(0.7, 0.03)), gain=0.4)
    return c.x


def windmill(sr, rng):
    dur = 1.32
    c = S.Canvas(sr, dur)
    for at in (0.0, 0.64):
        c.add(S.swept(sr, rng, 0.64, lambda t: 350 + 450 * np.sin(np.pi * t / 0.64), q=1.4,
                      envelope=lambda t: np.sin(np.pi * t / 0.64) ** 2), at=at, gain=0.5)
    for k in range(6):
        f = S.note('D5') if k % 2 else S.note('C5')
        c.add(_knock(sr, f, rng, tau=0.014, hardness=0.4, click=0.3), at=0.1 + 0.2 * k, gain=0.32)
    t = S.timeline(sr, 0.4)
    creak = S.resonate(S.grains(sr, rng, 0.4, 35, 200, 2500, grain=0.001), sr, [(520, 80, 1.0), (1150, 150, 0.4)])
    c.add(S.normalize_peak(creak) * S.swell(t, 0.12, 0.25), at=0.5, gain=0.25)
    return c.x


def well(sr, rng):
    c = S.Canvas(sr, 0.75)
    for k, g in enumerate((0.6, 0.55, 0.5)):
        c.add(_knock(sr, S.note('E5'), rng, tau=0.012, hardness=0.5, click=0.5), at=0.085 * k, gain=g)
    t = S.timeline(sr, 0.3)
    creak = S.resonate(S.grains(sr, rng, 0.3, 60, 200, 2500, grain=0.001), sr, [(700, 120, 1.0)])
    c.add(S.normalize_peak(creak) * S.swell(t, 0.08, 0.2), gain=0.18)
    c.add(S.swept(sr, rng, 0.35, lambda tt: 500 - 150 * tt / 0.35, q=1.5,
                  envelope=lambda tt: S.swell(tt, 0.05, 0.3)), at=0.25, gain=0.3)
    for at, f, tau, g in ((0.3, 700, 0.03, 0.6), (0.42, 950, 0.022, 0.45), (0.5, 600, 0.035, 0.35)):
        c.add(S.bubble(sr, f, rise=1.6, tau=tau), at=at, gain=g)
    return c.x


def rowing(sr, rng):
    c = S.Canvas(sr, 0.62)
    c.add(_knock(sr, S.note('A4'), rng, tau=0.03, hardness=0.4, click=0.3), gain=0.4)
    c.add(S.swept(sr, rng, 0.42, lambda t: 1400 - 700 * t / 0.42, q=1.2,
                  envelope=lambda t: S.attack_release(t, 0.012, 0.1)), at=0.06, gain=0.6)
    for at, f, g in ((0.12, 520, 0.45), (0.2, 760, 0.35), (0.3, 600, 0.3)):
        c.add(S.bubble(sr, f, rise=1.6, tau=0.028), at=at, gain=g)
    return c.x


def tree_falls(sr, rng):
    dur = 1.6
    c = S.Canvas(sr, dur)
    # 1. creaking: stick-slip clicks getting faster
    times, at, gap = [], 0.0, 0.05
    while at < 0.5:
        times.append(at)
        at += gap
        gap = max(0.016, gap * 0.9)
    g = S.samples(sr, 0.006)
    clicks = np.zeros(S.samples(sr, 0.56))
    for k, a in enumerate(times):
        i = S.samples(sr, a)
        m = min(g, len(clicks) - i)
        clicks[i:i + m] += (0.4 + 0.6 * k / len(times)) * (S.noise(rng, g) * np.exp(-np.arange(g) / sr / 0.0015))[:m]
    creak = S.resonate(clicks, sr, [(620, 110, 1.0), (1500, 250, 0.45)])
    c.add(S.normalize_peak(creak), gain=0.45)
    # 2. falling: whoosh down, leaves
    c.add(S.swept(sr, rng, 0.38, lambda t: 1200 - 850 * t / 0.38, q=1.5,
                  envelope=lambda t: S.swell(t, 0.3, 0.08)), at=0.45, gain=0.35)
    # 3. crash with bounces and settling leaves
    crash = 0.8
    c.add(S.strike(sr, S.note('G3'), S.WOOD, tau=0.12, falloff=1.3, hardness=0.65, rng=rng, click=0.5,
                   click_hz=(600, 2500)), at=crash, gain=1.0)
    c.add(S.modal(sr, 90.0, (1.0, 1.6), (0.08, 0.04), (1.0, 0.4)), at=crash, gain=0.4)
    c.add(S.burst(sr, rng, 0.2, 400, 2500, decay=0.06), at=crash, gain=0.45)
    c.add(S.strike(sr, S.note('G3') * 1.05, S.WOOD, tau=0.08, hardness=0.5, rng=rng, click=0.3), at=crash + 0.15,
          gain=0.35)
    c.add(S.strike(sr, S.note('G3') * 1.08, S.WOOD, tau=0.06, hardness=0.5, rng=rng, click=0.3), at=crash + 0.25,
          gain=0.15)
    t = S.timeline(sr, 0.5)
    leaves = S.grains(sr, rng, 0.5, 300, 1500, 4000, grain=0.0007, level=(0.2, 1.0))
    c.add(leaves * S.attack_release(t, 0.02, 0.12), at=crash + 0.02, gain=0.1)
    return c.x


# ---------------------------------------------------------------------------------------------------------------------
# Animals


def pig(sr, rng):
    c = S.Canvas(sr, 0.5)
    for at, length, fa, fb in ((0.0, 0.17, 175.0, 140.0), (0.24, 0.15, 195.0, 150.0)):
        formants = [(lambda t, L=length: 520 - 200 * t / L, 220, 1.0),
                    (lambda t, L=length: 950 + 1150 * (t / L) ** 1.5, 300, 0.7),
                    (2700, 500, 0.2)]
        v = S.voice(sr, length, lambda t, L=length, a=fa, b=fb: a + (b - a) * t / L, formants, tilt=-6.0,
                    envelope=lambda t, L=length: S.swell(t, 0.02, L - 0.06, 0.04), rng=rng, jitter=0.04)
        c.add(v, at=at)
    return c.x


def sheep(sr, rng):
    dur = 0.85
    t = S.timeline(sr, dur)
    f0 = lambda tt: 300.0 * (1.0 + 0.035 * np.sin(2 * np.pi * 5.5 * tt)) * (1.0 - 0.06 * tt / dur)
    formants = [(lambda tt: 250 + 450 * np.clip(tt / 0.08, 0, 1), 160, 1.0),
                (lambda tt: 1100 + 600 * np.clip(tt / 0.08, 0, 1), 260, 0.65),
                (2450, 350, 0.25)]
    v = S.voice(sr, dur, f0, formants, tilt=-5.0, rng=rng, jitter=0.02)
    pulse = 0.55 + 0.45 * np.cos(np.pi * 21.0 * t) ** 2   # the bleat pulses about 21 times a second
    return v * pulse * S.swell(t, 0.06, 0.6, 0.15)


def duck(sr, rng):
    c = S.Canvas(sr, 0.48)
    for at, f in ((0.0, 330.0), (0.21, 300.0)):
        length = 0.15
        v = S.voice(sr, length, lambda t, a=f: a * (1.0 - 0.2 * t / length),
                    [(900, 300, 1.0), (1700, 350, 0.9), (2600, 400, 0.35)], tilt=-3.0,
                    envelope=lambda t: S.swell(t, 0.015, 0.11, 0.025), rng=rng, jitter=0.02)
        c.add(v, at=at)
    return c.x


def fire(sr, rng):
    dur = 1.3
    t = S.timeline(sr, dur)
    c = S.Canvas(sr, dur)
    body = S.swell(t, 0.15, 0.75, 0.4)
    roar = S.band(S.brown(rng, len(t), sr, corner=80.0), sr, 60, 500)
    c.add(S.normalize_peak(roar) * (0.6 + 0.4 * np.sin(2 * np.pi * 1.3 * t) ** 2) * body, gain=0.3)
    crackle = S.grains(sr, rng, dur, 28, 900, 3500, grain=0.0012, level=(0.1, 1.0))
    c.add(crackle * body, gain=0.6)
    for at in sorted(rng.uniform(0.1, 0.9, 3)):
        c.add(S.burst(sr, rng, 0.03, 600, 2500, decay=0.005), at=at, gain=0.6)
    return c.x


def temple(sr, rng):
    dur = 0.8
    t = S.timeline(sr, dur)
    c = S.Canvas(sr, dur)
    c.add(S.swept(sr, rng, dur, lambda tt: 300 + 600 * tt / dur, q=1.3, envelope=lambda tt: S.swell(tt, 0.2, 0.55)),
          gain=0.6)
    c.add(S.grains(sr, rng, dur, 20, 900, 3000, grain=0.001, level=(0.1, 1.0)) * S.swell(t, 0.1, 0.6), gain=0.4)
    return c.x


# ---------------------------------------------------------------------------------------------------------------------
# Birds (toy whistles)


def _whistle(sr, f, dur, vib=0.0, vib_hz=6.0, breath=0.06, rng=None):
    t = S.timeline(sr, dur)
    ff = f * (1.0 + vib * np.sin(2 * np.pi * vib_hz * t))
    ph = 2 * np.pi * np.cumsum(ff) / sr
    x = np.sin(ph) + 0.12 * np.sin(2 * ph)
    if rng is not None and breath:
        x += breath * S.band(S.noise(rng, len(t)), sr, f * 0.8, f * 1.25)
    return x * S.swell(t, min(0.03, dur * 0.3), dur - min(0.03, dur * 0.3))


def bird(variant):
    def make(sr, rng):
        c = S.Canvas(sr, 0.7)
        if variant == 0:      # two rising chirps
            for at in (0.0, 0.12):
                c.add(S.chirp(sr, 2000, 3000, 0.07, curve=0.7), at=at)
        elif variant == 1:    # water warbler
            c.add(_whistle(sr, 2300, 0.4, vib=0.1, vib_hz=22.0, rng=rng))
        elif variant == 2:    # cuckoo whistle E6 C6
            c.add(_whistle(sr, S.note('E6'), 0.17, rng=rng))
            c.add(_whistle(sr, S.note('C6'), 0.24, rng=rng), at=0.22, gain=0.9)
        elif variant == 3:    # tiu tiu tiu
            for k in range(3):
                c.add(S.chirp(sr, 3000, 2000, 0.08, curve=1.5), at=0.13 * k, gain=1.0 - 0.2 * k)
        else:                 # trill
            for k in range(7):
                c.add(_whistle(sr, 2600 if k % 2 == 0 else 2900, 0.045), at=0.055 * k, gain=0.9)
        return c.x
    return make


# ---------------------------------------------------------------------------------------------------------------------
# Surf loops


def surf(waves, phase):
    def make(sr, rng):
        dur = {2: 4.4, 3: 5.2}[waves]
        n = S.samples(sr, dur)
        low = S.periodic_noise(rng, n, sr, lambda f: 1.0 / np.maximum(f, 60.0) / np.sqrt(1.0 + (f / 700.0) ** 4))
        hiss = S.periodic_noise(rng, n, sr, lambda f: 1.0 / np.sqrt(1.0 + (600.0 / np.maximum(f, 1.0)) ** 4)
                                / np.sqrt(1.0 + (f / 2500.0) ** 4))
        t = np.arange(n) / float(sr)
        u = 0.5 - 0.5 * np.cos(2 * np.pi * waves * t / dur + phase)
        roll = u ** 1.5
        crest = u ** 4
        return low * (0.35 + 0.65 * roll) + 0.45 * hiss * crest
    return make


# ---------------------------------------------------------------------------------------------------------------------
# Fight


def parry(sr, rng):
    c = S.Canvas(sr, 0.42)
    c.add(S.strike(sr, S.note('D5'), S.WOOD, tau=0.025, falloff=1.4, hardness=0.55, rng=rng, click=0.5,
                   click_hz=(1500, 4000)), gain=0.7)
    c.add(S.strike(sr, S.note('A3'), S.PLATE, tau=0.09, falloff=0.8, hardness=0.6, rng=rng, click=0.0), gain=0.6)
    c.add(S.modal(sr, S.note('E7'), (1.0, 1.47), (0.11, 0.05), (1.0, 0.3)), gain=0.1)
    return c.x


def swing(sr, rng):
    return S.swept(sr, rng, 0.24, lambda t: 650 + 800 * np.sin(np.pi * t / 0.24) ** 2, q=2.2,
                   envelope=lambda t: S.swell(t, 0.1, 0.13))


def dies(sr, rng):
    c = S.Canvas(sr, 1.3)
    for at, g, f in ((0.0, 0.9, 'A4'), (0.13, 0.6, 'E4'), (0.22, 0.45, 'A4'), (0.28, 0.3, 'E4'), (0.32, 0.2, 'A4')):
        c.add(_knock(sr, S.note(f), rng, tau=0.03, hardness=0.45, click=0.35), at=at, gain=g)
    c.add(S.swept(sr, rng, 0.3, lambda t: 900 - 500 * t / 0.3, q=1.0,
                  envelope=lambda t: S.attack_release(t, 0.015, 0.08)), at=0.34, gain=0.45)
    c.add(_marimba(sr, S.note('E5'), rng, tau=0.18), at=0.42, gain=0.32)
    c.add(_marimba(sr, S.note('C5'), rng, tau=0.18), at=0.58, gain=0.3)
    return c.x


def hit(sr, rng):
    c = S.Canvas(sr, 0.26)
    c.add(S.strike(sr, S.note('D5'), S.WOOD, tau=0.05, falloff=1.5, hardness=0.5, rng=rng, click=0.35,
                   click_hz=(900, 3000), glide=(0.78, 0.04)))
    c.add(S.burst(sr, rng, 0.06, 150, 800, decay=0.015), gain=0.4)
    return c.x


def cheer(sr, rng):
    c = S.Canvas(sr, 1.4)
    for at, n, g in ((0.0, 'C5', 0.5), (0.08, 'E5', 0.5), (0.16, 'G5', 0.55), (0.26, 'C6', 0.7)):
        c.add(_glock(sr, S.note(n), tau=0.26), at=at, gain=g)
        c.add(S.burst(sr, rng, 0.008, 1500, 3500, decay=0.0015), at=at, gain=0.06)
    return c.x


# ---------------------------------------------------------------------------------------------------------------------
# Never referenced by the game (kept pleasant in case a later version plays them)


def soft_note(name, tau=0.18, dur=0.8):
    def make(sr, rng):
        c = S.Canvas(sr, dur)
        c.add(_marimba(sr, S.note(name), rng, tau=tau))
        return c.x
    return make


def tick(name, dur=0.08):
    def make(sr, rng):
        c = S.Canvas(sr, dur)
        c.add(_knock(sr, S.note(name), rng, tau=0.012, hardness=0.4, click=0.3))
        return c.x
    return make


def fanfare(sr, rng):
    c = S.Canvas(sr, 1.4)
    for at, n, g in ((0.0, 'G5', 0.5), (0.1, 'C6', 0.5), (0.2, 'E6', 0.5), (0.32, 'G6', 0.6)):
        c.add(_glock(sr, S.note(n), tau=0.26), at=at, gain=g)
    return c.x


def coo(sr, rng):
    c = S.Canvas(sr, 0.6)
    for at in (0.0, 0.3):
        t = S.timeline(sr, 0.26)
        f = 400 + 60 * np.sin(np.pi * t / 0.26)
        x = np.sin(2 * np.pi * np.cumsum(f) / sr) * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * t)) * S.swell(t, 0.05, 0.2)
        c.add(x, at=at)
    return c.x


def silence(sr, rng):
    return np.zeros(32)


# ---------------------------------------------------------------------------------------------------------------------
# Table: index -> (synth, class, playback volume of the core)

SOUNDS = {
    51: (brew, 'soft', 255),
    52: (anvil, 'work', 255),
    53: (axe, 'work', 255),
    54: (saw(True), 'work', 255),
    55: (saw(False), 'work', 255),
    56: (stonemason, 'work', 255),
    57: (sapling, 'soft', 255),
    58: (founder, 'work', 255),
    59: (miner, 'work', 255),
    61: (soft_note('C5'), 'soft', 255),
    62: (fishing, 'soft', 255),
    64: (scythe, 'soft', 255),
    65: (feeding, 'soft', 255),
    66: (cleaver, 'work', 228),       # butcher 255, planer 200
    67: (soft_note('E5', tau=0.22, dur=1.0), 'soft', 255),
    68: (oven, 'soft', 255),
    69: (tick('A5', 0.07), 'soft', 255),
    70: (tick('D5', 0.2), 'soft', 255),
    72: (bench_hammer, 'work', 125),  # builder/shipwright 100-160, metalworker 100
    74: (bow, 'work', 255),
    76: (shovel, 'work', 200),
    77: (windmill, 'ambient', 255),
    78: (beam_hammer, 'work', 130),   # builder/shipwright 100-160
    81: (geologist_tap, 'soft', 255),
    82: (well, 'work', 255),
    84: (rowing, 'soft', 255),
    85: (tree_falls, 'event', 255),
    86: (pig, 'ambient', 255),
    87: (bird(0), 'bird', 60),
    88: (bird(1), 'bird', 60),
    89: (bird(2), 'bird', 60),
    90: (bird(3), 'bird', 60),
    91: (bird(4), 'bird', 60),
    92: (bird(0), 'bird', 60),
    93: (temple, 'ambient', 255),
    94: (sheep, 'ambient', 60),
    95: (duck, 'ambient', 60),
    96: (fire, 'ambient', 255),
    98: (surf(2, 0.0), 'ambient', 115),   # 55 + 2 * water percent, 30 % water
    99: (surf(3, 1.0), 'ambient', 115),
    100: (surf(2, 2.2), 'ambient', 115),
    101: (parry, 'work', 255),
    102: (tick('E5', 0.08), 'soft', 255),
    103: (swing, 'soft', 255),
    104: (dies, 'event', 255),
    105: (hit, 'work', 255),
    107: (cheer, 'event', 255),
    108: (silence, None, 255),
    109: (tick('A5', 0.1), 'soft', 255),
    110: (fanfare, 'event', 255),
    111: (tick('G5', 0.08), 'soft', 255),
    112: (tick('C6', 0.07), 'soft', 255),
    113: (soft_note('C4', tau=0.16, dur=0.75), 'soft', 255),
    114: (coo, 'soft', 255),
}

#: Surf loops: no fades, seamless
LOOPS = (98, 99, 100)


def target(index):
    """File loudness target (dB K200) of a sound: its class target minus the playback volume in dB."""
    _, cls, vol = SOUNDS[index]
    return CLASSES[cls] - 20.0 * np.log10(vol / 255.0)


def synthesize(index, rate):
    """(samples, gain dB, shortfall dB) of one sound at its slot's rate."""
    fn, cls, _ = SOUNDS[index]
    raw = fn(rate, np.random.default_rng(1000 + index))
    if cls is None:
        return raw, 0.0, 0.0
    return S.finish(raw, rate, target(index), loop=index in LOOPS)


def plan(ctx):
    req = ctx.manifest.required
    keys = sorted(k for k in req if k[0] == ARCHIVE and k[1] is not None)
    entries = []
    for _, i in keys:
        it = req[(ARCHIVE, i)]
        if it.get('st') == 'wave' and i not in SOUNDS:
            raise ValueError('sounds: no sound for SOUND.LST %d' % i)
        entries.append([i, it.get('st'), ctx.sound_rates.get(i, wav.DEFAULT_RATE)])
    return [Job('sounds_%d' % k, keys[k::JOBS], {'entries': entries[k::JOBS]}) for k in range(JOBS) if keys[k::JOBS]]


def run(params, out):
    folder = os.path.join(out, ARCHIVE)
    os.makedirs(folder, exist_ok=True)
    for index, st, rate in params['entries']:
        if st == 'wave':
            x, _, _ = synthesize(index, rate)
            wav.write_wav(os.path.join(folder, '%04d.wav' % index), x, rate)
        else:
            with open(os.path.join(folder, '%04d.xmi' % index), 'wb') as f:
                f.write(wav.minimal_xmidi())
