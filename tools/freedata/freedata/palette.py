# SPDX-License-Identifier: GPL-2.0-or-later
"""PAL5 of the free game world "Spandorf": the final colors (AP7), ranges as in tools/freedata/PLAN.md 2.3.

Every bitmap of the free data set is encoded with this palette (8 bit, no color lookup in the game). Rules (checked by
check() at import and by weiler-datatool check): no color twice (the lookup of libsiedler2 takes the first match),
0 = black, 253 = white (libsiedler2 decodes shadows with the index of white), 254 = (255, 0, 143) transparent,
128-131 player color (light -> dark), 240-247 water cycle, 248-251 glow/gate cycle.

Every range is a ramp from dark to light (the player range from light to dark, as the game expects). The ramps shift
their hue on the way: shadows lean to violet/blue, lights to warm yellow, as in hand made pixel art. Graphics pick
colors through freedata.material (a material = a ramp or part of one), never by searching RGB values.

Sub ranges (AP7): blue 96-127 = 'blue' (lacquer) + 'sky' (light cool blue: glass, ice, foam, metal shine); stone
160-191 = 'stone' (warm granite grey) + 'slate' (cool blue grey: slate roofs, iron); 200-207 ('paint') = 'plum' +
'teal' (two short lacquer ramps for accents).
"""

TRANSPARENT = 254
WHITE = 253
BLACK = 0
#: Player color layer, light to dark (a player bitmap turns these indices into the player color)
PLAYER = (128, 129, 130, 131)
#: Index of the shadow pixels in shadow bitmaps (any opaque index works, the game draws them black at 25 %)
SHADOW = 1
#: Ink of outlines (PLAN 2.2: #2A1E16)
INK_RGB = (0x2A, 0x1E, 0x16)

# Ranges (inclusive). Ramps are ordered dark -> light unless noted.
RANGES = {
    'black': (0, 0),
    'ink': (1, 15),         # warm ink -> warm greys -> off white (outlines, iron, whitewash)
    'birch': (16, 31),      # light wood
    'oak': (32, 47),        # mid wood
    'nut': (48, 63),        # dark wood
    'felt': (64, 79),       # green felt (ground, moss)
    'leaf': (80, 95),       # green lacquer (tree crowns, paint)
    'blue': (96, 111),      # blue lacquer
    'sky': (112, 127),      # light cool blue
    'player': (128, 131),   # light -> dark
    'roof': (132, 145),     # red lacquer, roof tiles
    'orange': (146, 159),   # orange, terracotta, fire
    'stone': (160, 175),    # warm granite grey
    'slate': (176, 191),    # cool blue grey
    'skin': (192, 199),
    'plum': (200, 203),     # violet lacquer
    'teal': (204, 207),     # turquoise lacquer
    'gold': (208, 223),     # mustard, straw, gold
    'sand': (224, 239),     # sand, cork, earth
    'water': (240, 247),    # color cycle (palette animation), one wave
    'glow': (248, 251),     # color cycle of lava and gate
    'free': (252, 252),
    'white': (253, 253),
    'transparent': (254, 254),
    'cream': (255, 255),
}
#: Unions of sub ranges (older names; indices() and shade() work on them too)
UNIONS = {'paint': ('plum', 'teal')}


def _hex(c):
    c = c.lstrip('#')
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _lerp(a, b, t):
    return tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))


def _ramp(n, *stops):
    """n colors along the given color stops (equally spaced)."""
    stops = [_hex(s) if isinstance(s, str) else s for s in stops]
    out = []
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        seg = min(int(t * (len(stops) - 1)), len(stops) - 2)
        local = t * (len(stops) - 1) - seg
        out.append(_lerp(stops[seg], stops[seg + 1], local))
    return out


def _build():
    pal = [None] * 256

    def put(name, colors):
        first, last = RANGES[name]
        assert len(colors) == last - first + 1, name
        pal[first:last + 1] = colors
    put('black', [(0, 0, 0)])
    put('ink', _ramp(15, '#1E1416', '#2A1E16', '#5A4A44', '#9A8E84', '#D6CEC2', '#F7F2EA'))
    put('birch', _ramp(16, '#3A2422', '#7E5638', '#C29A68', '#E8C99A', '#FFF2D6'))
    put('oak', _ramp(16, '#2A1618', '#5E3A24', '#94643A', '#B9874F', '#EEC992'))
    put('nut', _ramp(16, '#140C12', '#2E1C1A', '#4C3024', '#6B4A2E', '#B08A62'))
    put('felt', _ramp(16, '#142422', '#264A2C', '#3F7036', '#5E9C4A', '#8EC064', '#CCE6A0'))
    put('leaf', _ramp(16, '#0E2426', '#1C4E30', '#2E7A3A', '#56A048', '#8CC85A', '#E0F49C'))
    put('blue', _ramp(16, '#121834', '#1E3466', '#2A5A9A', '#3D7FB8', '#6CA8DA', '#BFE2FA'))
    put('sky', _ramp(16, '#2A3450', '#4A6688', '#7EA2C0', '#B2D2E6', '#EEF8FC'))
    # Player color: only the index counts for the game (it draws the player's color there); the values are a
    # distinct violet ramp so that previews show where the player color is
    put('player', [_hex(c) for c in ('#F26CE2', '#C440B4', '#922A86', '#5E1858')])
    put('roof', _ramp(14, '#2A0C1C', '#6A1E24', '#A83A2E', '#C8553D', '#E88A62', '#FCC8A4'))
    put('orange', _ramp(14, '#30120E', '#7A3010', '#C2601A', '#E8892A', '#FFC060', '#FFE8B0'))
    put('stone', _ramp(16, '#1A181E', '#3C3A40', '#64605E', '#8E8880', '#BAB2A6', '#ECE6D8'))
    put('slate', _ramp(16, '#10141E', '#262E3C', '#3E4C5C', '#5B6770', '#8A9AA6', '#D2DEE6'))
    put('skin', _ramp(8, '#4A2026', '#8A4A38', '#C47E5E', '#E8A880', '#FFDCC2'))
    put('plum', [_hex(c) for c in ('#2E1638', '#5C2A6C', '#9050A2', '#C890D0')])
    put('teal', [_hex(c) for c in ('#0C3238', '#167064', '#2EA894', '#90E0C8')])
    put('gold', _ramp(16, '#2E1A10', '#6E4614', '#B07E1C', '#E0A93B', '#F6D266', '#FFF4BC'))
    put('sand', _ramp(16, '#261A18', '#5A3E2C', '#94704A', '#C8A470', '#E6CC98', '#FAF0D2'))
    # A glint runs along the wave strokes of the water (AP8): two steps above the lacquer, a bright crest, back
    put('water', [_hex(c) for c in ('#4189C0', '#4D93C8', '#64A6D4', '#8EC4E4',
                                    '#C6E8F8', '#92C6E2', '#68A8D2', '#4A90C6')])
    put('glow', [_hex(c) for c in ('#A01808', '#E04410', '#F88C20', '#FFD050')])
    put('free', [_hex('#8A7E9C')])
    put('white', [(255, 255, 255)])
    put('transparent', [(255, 0, 143)])
    put('cream', [_hex('#F3E9D2')])
    # Unique colors: move duplicates by one step (fixed entries first)
    fixed = (BLACK, WHITE, TRANSPARENT)
    seen = {pal[i] for i in fixed}
    for i in range(256):
        if i in fixed:
            continue
        c = pal[i]
        step = 0
        while c in seen:
            step += 1
            ch, sign = (step - 1) % 3, (1 if ((step - 1) // 3) % 2 == 0 else -1)
            delta = sign * (1 + (step - 1) // 6)
            c = list(pal[i])
            c[ch] = max(0, min(255, c[ch] + delta))
            c = tuple(c)
        pal[i] = c
        seen.add(c)
    return pal


#: The 256 colors (r, g, b)
PAL5 = _build()


def indices(name):
    """Indices of a range (or union of ranges), dark -> light (the player range light -> dark as in the palette)."""
    if name in UNIONS:
        return [i for part in UNIONS[name] for i in indices(part)]
    first, last = RANGES[name]
    return list(range(first, last + 1))


def shade(name, t):
    """Index of the range at brightness t (0 dark .. 1 light); the player range is mapped light .. dark."""
    idx = indices(name)
    if name == 'player':
        idx = idx[::-1]
    t = min(max(t, 0.0), 1.0)
    return idx[min(int(t * len(idx)), len(idx) - 1)]


def luma(rgb):
    """Perceived brightness 0..1 of an (r, g, b) tuple (Rec. 601 weights)."""
    r, g, b = rgb
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


#: Indices a sprite may use as ordinary colors: not transparent, not the player layer, not the color cycles
OPAQUE = tuple(i for i in range(256) if i != TRANSPARENT and i not in PLAYER and not 240 <= i <= 251 and i != 252)


def nearest(rgb, allowed=OPAQUE):
    """Index of the palette color closest to rgb (weighted RGB distance) among `allowed`. For definitions only (e.g.
    the outline color of a material); never used per pixel."""
    best, best_d = None, None
    for i in allowed:
        c = PAL5[i]
        rm = (c[0] + rgb[0]) / 2.0
        d = ((2 + rm / 256) * (c[0] - rgb[0]) ** 2 + 4 * (c[1] - rgb[1]) ** 2
             + (2 + (255 - rm) / 256) * (c[2] - rgb[2]) ** 2)
        if best_d is None or d < best_d:
            best, best_d = i, d
    return best


def act_bytes():
    """The palette as an ACT file (768 bytes RGB)."""
    return bytes(v for c in PAL5 for v in c)


def check():
    """Raise ValueError if a rule of the free data set is broken."""
    if len(PAL5) != 256 or len(set(PAL5)) != 256:
        raise ValueError('PAL5: 256 different colors required')
    if PAL5[TRANSPARENT] != (255, 0, 143):
        raise ValueError('PAL5: index 254 must be (255, 0, 143)')
    if PAL5[WHITE] != (255, 255, 255):
        raise ValueError('PAL5: index 253 must be white')
    if PAL5[BLACK] != (0, 0, 0):
        raise ValueError('PAL5: index 0 must be black')
    covered = sorted(i for name, (a, b) in RANGES.items() for i in range(a, b + 1))
    if covered != list(range(256)):
        raise ValueError('PAL5: the ranges must cover every index exactly once')
    for name in RANGES:
        if name in ('player', 'water', 'glow', 'free', 'white', 'transparent', 'cream', 'black', 'plum', 'teal'):
            continue
        lum = [luma(PAL5[i]) for i in indices(name)]
        if any(b <= a for a, b in zip(lum, lum[1:])):
            raise ValueError('PAL5: ramp %s is not ordered dark -> light' % name)


check()
