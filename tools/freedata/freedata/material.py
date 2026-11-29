# SPDX-License-Identifier: GPL-2.0-or-later
"""Materials: how a surface turns light into palette indices.

A material is a ramp of palette indices (dark -> light) plus shading parameters. The renderer computes a brightness
t (0..1) per sample from the light, maps it to the part [lo, hi] of the ramp and averages t over the samples of an
output pixel; the result is an index of the ramp. No RGB search ever happens per pixel, so colors stay clean and two
runs give identical bytes.

    t = ambient + diffuse * max(n.L, 0) + spec * max(n.H, 0) ** shininess + grain * pattern - ao * contact
    index = ramp[round(lo + (hi - lo) * clamp(t) ... )]

Style rules (binding for AP8 ff., see PROGRESS.md AP7):
- Wood is never flat: 'grain' > 0 on every wooden material (stripes along the object's own z axis).
- Lacquer (painted toy parts, crowns, heads) is glossy: spec 0.25-0.45; felt, stone, plaster are matte (spec 0).
- The player color is a material ('player'); it is the only way to get indices 128-131 into a sprite.
- Every material has its own outline index: the ramp color darkened towards the ink #2A1E16 (PLAN 2.2).

Use the predefined materials by name (MATERIALS), or derive variants with Material.variant(...).
"""

from dataclasses import dataclass, replace

from . import palette


@dataclass(frozen=True)
class Material:
    name: str
    ramp: tuple             # palette indices, dark -> light
    lo: float = 0.0         # part of the ramp that is used (0..1)
    hi: float = 1.0
    ambient: float = 0.25   # brightness of faces turned away from the light
    diffuse: float = 0.45
    spec: float = 0.0       # glossy highlight (lacquer)
    shininess: float = 18.0
    grain: float = 0.0      # wood grain strength (brightness stripes)
    grain_scale: float = 1.0  # stripes per world unit (along the object's z axis)
    outline: int = None     # index of the outline; None = derived from the ramp
    ao: float = 0.18        # darkening near the ground (contact shadow)

    def __post_init__(self):
        if self.outline is None:
            object.__setattr__(self, 'outline', _outline_of(self.ramp, self.lo, self.hi))

    @property
    def is_player(self):
        return any(i in palette.PLAYER for i in self.ramp)

    def variant(self, name=None, **kw):
        """Copy with other parameters, e.g. MATERIALS['oak'].variant(lo=0.2, hi=0.7); the outline is derived again
        unless given."""
        kw.setdefault('outline', None)
        return replace(self, name=name or self.name, **kw)


def _outline_of(ramp, lo, hi):
    """The ramp color in the middle of [lo, hi], mixed with the ink and snapped to the palette."""
    if any(i in palette.PLAYER for i in ramp):
        return palette.shade('ink', 0.0)
    mid = ramp[min(len(ramp) - 1, int(round((lo + 0.55 * (hi - lo)) * (len(ramp) - 1))))]
    c = palette.PAL5[mid]
    ink = palette.INK_RGB
    mix = tuple(round(ink[k] * 0.72 + c[k] * 0.28) for k in range(3))
    return palette.nearest(mix)


def ramp(*names):
    """Concatenated ranges as one ramp, e.g. ramp('ink', 'cream'); must stay ordered dark -> light."""
    out = []
    for n in names:
        out += palette.indices(n) if n in palette.RANGES or n in palette.UNIONS else [n]
    return tuple(out)


def _plaster():
    # warm greys of the ink range, cream and white: whitewashed walls
    idx = palette.indices('ink')[5:] + [255, palette.WHITE]
    return tuple(sorted(idx, key=lambda i: palette.luma(palette.PAL5[i])))


def _build():
    m = {}

    def add(name, rng, **kw):
        m[name] = Material(name, tuple(rng) if not isinstance(rng, str) else tuple(palette.indices(rng)), **kw)
    # Wood
    add('birch', 'birch', grain=0.07, grain_scale=0.9)
    add('oak', 'oak', grain=0.08, grain_scale=0.8)
    add('nut', 'nut', grain=0.08, grain_scale=0.8)
    add('beam', 'oak', lo=0.08, hi=0.85, grain=0.09, grain_scale=0.6)
    # Lacquer (painted toy parts)
    add('red', 'roof', spec=0.32, lo=0.05)
    add('orange', 'orange', spec=0.30)
    add('yellow', 'gold', spec=0.30, lo=0.15)
    add('green', 'leaf', spec=0.30)
    add('blue', 'blue', spec=0.32)
    add('plum', 'plum', spec=0.30)
    add('teal', 'teal', spec=0.30)
    add('cream', sorted(ramp('birch')[8:] + (255,), key=lambda i: palette.luma(palette.PAL5[i])), spec=0.2)
    add('black', ramp('ink')[:6], spec=0.4, outline=palette.BLACK)
    # Matte surfaces
    add('felt', 'felt', ambient=0.28)
    add('moss', 'felt', lo=0.15, hi=0.85)
    add('plaster', _plaster(), ambient=0.34, diffuse=0.52, lo=0.08)
    add('stone', 'stone', grain=0.0)
    add('slate', 'slate', spec=0.08)
    add('sand', 'sand')
    add('straw', 'gold', lo=0.25, hi=1.0, grain=0.06, grain_scale=2.0)
    add('tile', 'roof', lo=0.0, hi=0.9, spec=0.05)
    add('skin', 'skin', spec=0.18, ambient=0.32, diffuse=0.5)
    # Metal
    add('iron', 'slate', spec=0.55, shininess=30, lo=0.0, hi=0.9)
    add('gold_metal', 'gold', spec=0.6, shininess=30)
    add('glass', 'sky', spec=0.5, ambient=0.35, lo=0.15)
    # Player color (4 shades): the game paints the owner's color here
    add('player', palette.PLAYER[::-1], spec=0.2, ambient=0.3, diffuse=0.5)
    return m


#: Predefined materials by name
MATERIALS = _build()


def get(material):
    """A Material from a name or a Material."""
    if isinstance(material, Material):
        return material
    try:
        return MATERIALS[material]
    except KeyError:
        raise KeyError('unknown material %r (known: %s)' % (material, ', '.join(sorted(MATERIALS))))
