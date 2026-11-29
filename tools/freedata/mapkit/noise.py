# SPDX-License-Identifier: GPL-2.0-or-later
"""Seeded value noise (smooth interpolation of a random lattice), summed over octaves. Values about -1..1."""

import numpy as np


class Noise:
    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        self.table = rng.random((256, 256))
        # Offsets per channel, so features with their own channel get uncorrelated noise
        self.offsets = rng.random((64, 2)) * 256.0

    def value(self, x, y):
        xi = np.floor(x)
        yi = np.floor(y)
        fx = x - xi
        fy = y - yi
        xi = xi.astype(np.int64) & 255
        yi = yi.astype(np.int64) & 255
        x1 = (xi + 1) & 255
        y1 = (yi + 1) & 255
        sx = fx * fx * (3 - 2 * fx)
        sy = fy * fy * (3 - 2 * fy)
        t = self.table
        a = t[yi, xi] + (t[yi, x1] - t[yi, xi]) * sx
        b = t[y1, xi] + (t[y1, x1] - t[y1, xi]) * sx
        return (a + (b - a) * sy) * 2.0 - 1.0

    def fbm(self, pos, scale, channel=0, octaves=4, gain=0.5):
        """Fractal noise at positions pos=(x, y) (hex units); scale = size of the largest blobs."""
        x, y = pos
        ox, oy = self.offsets[channel % len(self.offsets)]
        total = np.zeros(np.shape(x))
        amp, norm, f = 1.0, 0.0, 1.0 / max(scale, 1e-6)
        for o in range(octaves):
            total += amp * self.value(x * f + ox + 17.3 * o, y * f + oy + 31.7 * o)
            norm += amp
            amp *= gain
            f *= 2.0
        return total / norm
