# SPDX-License-Identifier: GPL-2.0-or-later
"""Contours (PLAN 2.2): a 1 px dark line around the silhouette and inner lines where one part stands in front of
another. The line takes the outline index of the material it borders (the ink darkened per material), so a red roof
gets a dark red line and a green crown a dark green one; this keeps tiny sprites readable at phone zoom without the
hard black look of a cartoon.

All functions work on output pixels (after supersampling) and return new arrays.
"""

import numpy as np

from . import palette

T = palette.TRANSPARENT

# 4-neighbourhood: (dy, dx); the order decides which neighbour colours an outer line pixel (bottom first: the line
# under an object takes the colour of what stands on it)
_NEIGHBORS = ((-1, 0), (0, 1), (0, -1), (1, 0))


def _shift(a, dy, dx, fill):
    """out[y, x] = a[y + dy, x + dx] (fill outside)."""
    out = np.full_like(a, fill)
    h, w = a.shape[:2]
    ys = slice(max(0, -dy), min(h, h - dy))
    xs = slice(max(0, -dx), min(w, w - dx))
    ys2 = slice(max(0, dy), min(h, h + dy))
    xs2 = slice(max(0, dx), min(w, w + dx))
    out[ys, xs] = a[ys2, xs2]
    return out


def outer(pixels, outline_of):
    """Add a line around every opaque area. outline_of (H, W) holds the outline index of each opaque pixel."""
    mask = pixels != T
    out = pixels.copy()
    todo = ~mask
    for dy, dx in _NEIGHBORS:
        nb_mask = _shift(mask, dy, dx, False)
        nb_line = _shift(outline_of, dy, dx, T)
        hit = todo & nb_mask
        out[hit] = nb_line[hit]
        todo &= ~hit
    return out


def inner(pixels, part, depth, outline_of, edge_parts, min_depth):
    """Darken pixels that lie behind a neighbouring pixel of another part by more than min_depth (world units after
    scaling): the line is drawn on the far side, so the shape in front keeps its full size. Only parts with
    edge_parts[part] take part."""
    mask = pixels != T
    out = pixels.copy()
    edge_ok = edge_parts[np.maximum(part, 0)] & mask
    hit = np.zeros(mask.shape, dtype=bool)
    for dy, dx in _NEIGHBORS:
        nb_part = _shift(part, dy, dx, -1)
        nb_depth = _shift(depth, dy, dx, -np.inf)
        nb_edge = _shift(edge_ok, dy, dx, False)
        hit |= edge_ok & nb_edge & (nb_part != part) & (nb_depth > depth + min_depth)
    out[hit] = outline_of[hit]
    return out
