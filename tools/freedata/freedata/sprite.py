# SPDX-License-Identifier: GPL-2.0-or-later
"""Sprites: 8 bit images with an anchor, as the game stores them (data/free/reference/FORMAT.md).

pixels is a 2D uint8 array of PAL5 indices (254 transparent), (nx, ny) the anchor: the pixel edge that is drawn at the
map position, i.e. the game draws the image at (x - nx, y - ny). kind is 'rle', 'player' (indices 128-131 are the
player color layer) or 'shadow' (every opaque pixel is shadow).
"""

import numpy as np

from . import bmpio, palette

T = palette.TRANSPARENT


class Sprite:
    def __init__(self, pixels, nx, ny, kind='rle'):
        self.pixels = np.ascontiguousarray(pixels, dtype=np.uint8)
        self.nx = int(nx)
        self.ny = int(ny)
        self.kind = kind

    def __repr__(self):
        return 'Sprite(%s %dx%d anchor %d,%d)' % (self.kind, self.width, self.height, self.nx, self.ny)

    @property
    def width(self):
        return self.pixels.shape[1]

    @property
    def height(self):
        return self.pixels.shape[0]

    @property
    def mask(self):
        return self.pixels != T

    def box(self):
        """Visible box relative to the anchor [x, y, w, h] (as "box" in the inventory); None if empty."""
        ys, xs = np.nonzero(self.mask)
        if len(xs) == 0:
            return None
        return [int(xs.min()) - self.nx, int(ys.min()) - self.ny, int(xs.max() - xs.min() + 1),
                int(ys.max() - ys.min() + 1)]

    def trimmed(self):
        """Without transparent borders (the anchor moves along); an empty sprite becomes 1x1."""
        ys, xs = np.nonzero(self.mask)
        if len(xs) == 0:
            return Sprite(np.full((1, 1), T, np.uint8), 0, 0, self.kind)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        return Sprite(self.pixels[y0:y1, x0:x1], self.nx - x0, self.ny - y0, self.kind)

    def mirrored(self):
        """Mirrored at the vertical line through the anchor (W <-> E, SW <-> SE, NW <-> NE)."""
        return Sprite(self.pixels[:, ::-1], self.width - self.nx, self.ny, self.kind)

    def placed(self, width, height, nx, ny):
        """On a fixed canvas (e.g. BOB images: width 32, nx 16); parts outside are cut."""
        out = np.full((height, width), T, dtype=np.uint8)
        dx, dy = nx - self.nx, ny - self.ny
        sx0, sy0 = max(0, -dx), max(0, -dy)
        sx1, sy1 = min(self.width, width - dx), min(self.height, height - dy)
        if sx1 > sx0 and sy1 > sy0:
            src = self.pixels[sy0:sy1, sx0:sx1]
            dst = out[sy0 + dy:sy1 + dy, sx0 + dx:sx1 + dx]
            dst[src != T] = src[src != T]
        return Sprite(out, nx, ny, self.kind)

    def over(self, other):
        """This sprite drawn over another one (same anchor); the result has the kind of the upper one unless the
        lower one is a player bitmap."""
        x0 = min(-self.nx, -other.nx)
        y0 = min(-self.ny, -other.ny)
        x1 = max(self.width - self.nx, other.width - other.nx)
        y1 = max(self.height - self.ny, other.height - other.ny)
        base = other.placed(x1 - x0, y1 - y0, -x0, -y0).pixels
        top = self.placed(x1 - x0, y1 - y0, -x0, -y0).pixels
        out = np.where(top != T, top, base)
        kind = 'player' if 'player' in (self.kind, other.kind) else self.kind
        return Sprite(out, -x0, -y0, kind)

    def has_player(self):
        return bool(np.isin(self.pixels, palette.PLAYER).any())

    def write(self, archive_dir, index, kind=None):
        """Write as entry `index` into an archive folder of the source tree (trimmed); returns the path."""
        s = self.trimmed()
        return bmpio.write_entry(archive_dir, index, kind or s.kind, s.pixels, s.nx, s.ny)

    def rgba(self, player=(0xD0, 0x30, 0x30), shadow_alpha=0x40):
        """(h, w, 4) uint8 colors for previews; player indices drawn as shades of `player`."""
        pal = np.array(palette.PAL5, dtype=np.float64)
        rgb = pal[self.pixels]
        if self.kind == 'shadow':
            out = np.zeros((self.height, self.width, 4), np.uint8)
            out[..., 3] = np.where(self.mask, shadow_alpha, 0)
            return out
        pc = np.array(player, dtype=np.float64)
        for k, idx in enumerate(palette.PLAYER):
            f = (1.25, 1.0, 0.75, 0.5)[k]
            rgb[self.pixels == idx] = np.clip(pc * f + (40 if k == 0 else 0), 0, 255)
        out = np.zeros((self.height, self.width, 4), np.uint8)
        out[..., :3] = np.round(rgb).astype(np.uint8)
        out[..., 3] = np.where(self.mask, 255, 0)
        return out
