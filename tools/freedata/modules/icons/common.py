# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the interface symbols: camera facing poses, fitting a model to a pixel size, the light halo.

Interface icons (ware icons MAP_0_Z 2250+, job icons 2300+, building icons ROM_ICON) are only drawn by the Weiler
interface, which fits every icon into its cell (Ui::sprite scales the bitmap to the cell, keeping the aspect ratio).
They are therefore rendered larger than the originals (ICON_SIZE / BUILDING_ICON_SIZE instead of 24 / 32 px): the
phone draws them 2-3x enlarged instead of 4-5x, so outlines and small features stay crisp. The ware stacks and
donkey loads are drawn into the world at their pixel size and keep the sizes of the originals.

Every UI icon gets a 1 px light halo (HALO) around its dark outline: the interface is dark glass (src/app/ui/Theme.h),
a dark outline alone lets dark parts (coal, iron, dark wood) melt into it.
"""

import math

import numpy as np

from freedata import iso, palette, render
from freedata.mesh import Model, Part
from freedata.sprite import Sprite

T = palette.TRANSPARENT

#: Largest side of a ware or job icon (the originals: 24 px)
ICON_SIZE = 40
#: Largest side of a building icon (the originals: 32 px)
BUILDING_ICON_SIZE = 60
#: Index of the light halo around UI icons: a warm mid grey, light enough against the dark interface, dark enough
#: that the icon does not look like a sticker
HALO = palette.indices('ink')[9]
#: Light of the icons: the sun of the world (south west, high), i.e. from the upper left front of the picture
LIGHT = iso.SUN
#: Minimum depth jump (world units) for inner contour lines in icons (render.sprite: 2.5)
EDGE_DEPTH = 0.1
#: Camera elevation in degrees: facing() tilts a model built upright in the picture plane by this much
ELEVATION = math.degrees(iso.ELEVATION)


def facing(model, yaw=0.0, tilt=1.0):
    """A model built in the picture frame (x right, z up, its front towards +y) turned towards the camera: first
    turned by yaw degrees around the vertical axis (positive: the right side comes forward), then tilted back by
    tilt * camera elevation, so that tilt = 1 shows the picture plane square on and tilt = 0 as standing on the
    ground of the map."""
    m = model.rotate('z', yaw) if yaw else model
    return m.rotate('x', ELEVATION * tilt) if tilt else m


def recolor(model, mapping):
    """Copy of a model with materials replaced ({old name: new material}), e.g. the player colour of a pennant."""
    out = Model()
    for p in model.parts:
        mat_name = p.material if isinstance(p.material, str) else p.material.name
        out.parts.append(Part(p.mesh, mapping.get(mat_name, p.material), p.name, p.edge, p.shadow, p.thin))
    return out


def fit(model, size, light=LIGHT, **opts):
    """Sprite of a model scaled so that its larger side is `size` pixels (a probe render, then up to three
    corrections: the outline and the pixel rounding do not scale with the model)."""
    f = 1.0
    best = None
    for _ in range(4):
        sp = render.sprite(model, scale=f, light=light, **opts)
        side = max(sp.width, sp.height)
        if side <= size and (best is None or side > max(best.width, best.height)):
            best = sp
        if side == size or (best is not None and max(best.width, best.height) >= size - 1):
            break
        f *= (size - 2.0) / max(side - 2.0, 1.0)
    while best is None:
        f *= 0.95
        sp = render.sprite(model, scale=f, light=light, **opts)
        if max(sp.width, sp.height) <= size:
            best = sp
    return best


def halo(sprite, index=HALO):
    """A 1 px ring of `index` around the opaque area (4-neighbourhood); the sprite grows by 1 px on every side."""
    p = np.pad(sprite.pixels, 1, constant_values=T)
    m = p != T
    g = np.zeros_like(m)
    g[1:, :] |= m[:-1, :]
    g[:-1, :] |= m[1:, :]
    g[:, 1:] |= m[:, :-1]
    g[:, :-1] |= m[:, 1:]
    out = np.where(m, p, np.where(g, index, T)).astype(np.uint8)
    return Sprite(out, sprite.nx + 1, sprite.ny + 1, sprite.kind)


def centered(sprite):
    """Anchor in the middle of the (trimmed) image, as the originals of the icons and ware stacks have it."""
    s = sprite.trimmed()
    return Sprite(s.pixels, s.width // 2, s.height // 2, s.kind)


def ui_icon(model, size=ICON_SIZE, light=LIGHT, **opts):
    """Interface icon: fitted into size - 2 pixels, light halo, anchor in the middle. Inner contour lines already at
    small depth jumps (EDGE_DEPTH): parts of an icon touch each other more often than parts of a map object."""
    opts.setdefault('edge_depth', EDGE_DEPTH)
    return centered(halo(fit(model, size - 2, light, **opts)))
