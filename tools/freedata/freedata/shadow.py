# SPDX-License-Identifier: GPL-2.0-or-later
"""Shadows: the silhouette of a model projected onto flat ground along the sun (freedata.iso.SHADOW_SHEAR).

The game draws every opaque pixel of a shadow bitmap as black at 25 % and only where the object itself is not drawn
(glSmartBitmap composes the shadow under the image), so a shadow is binary and may contain the ground under the object:
it is the whole projected silhouette. Parts with shadow=False (e.g. a flat base plate lying on the ground) cast none.
"""

import math

import numpy as np

from . import iso, palette, raster
from .sprite import Sprite

T = palette.TRANSPARENT


def shadow(model, scale=1.0, ss=4, threshold=0.5):
    """Shadow sprite (kind 'shadow') of a model; anchor = world origin, like the image of the model."""
    verts, tris = [], []
    base = 0
    for p in model.parts:
        if not p.shadow or not len(p.mesh):
            continue
        verts.append(p.mesh.v * scale)
        tris.append(p.mesh.f + base)
        base += len(p.mesh.v)
    if not verts:
        return Sprite(np.full((1, 1), T, np.uint8), 0, 0, 'shadow')
    v = np.concatenate(verts)
    f = np.concatenate(tris)
    xy = iso.project_shadow(v)
    x0 = int(math.floor(xy[:, 0].min())) - 1
    y0 = int(math.floor(xy[:, 1].min())) - 1
    x1 = int(math.ceil(xy[:, 0].max())) + 1
    y1 = int(math.ceil(xy[:, 1].max())) + 1
    w, h = x1 - x0, y1 - y0
    cov = raster.coverage((xy - [x0, y0]) * ss, f, w * ss, h * ss)
    frac = raster.block_sum(cov.astype(np.int32), ss) / float(ss * ss)
    px = np.where(frac >= threshold, palette.SHADOW, T).astype(np.uint8)
    return Sprite(px, -x0, -y0, 'shadow').trimmed()
