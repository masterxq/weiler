# SPDX-License-Identifier: GPL-2.0-or-later
"""Vectorised triangle rasteriser with z-buffer (numpy only).

Instead of a Python loop over pixels or triangles, every (triangle, pixel) pair on the triangle's scanline spans is
generated at once, tested with barycentric coordinates and resolved per pixel by depth (largest depth = closest, see
freedata.iso). Large models are processed in chunks of pairs so the memory stays bounded. Pixel centres are at
(i + 0.5, j + 0.5); a pixel belongs to a triangle if its centre is inside or on an edge (no cracks between triangles
that share an edge, the z-buffer decides).

    tri, bary, depth = rasterize(xy, z, faces, width, height)
    mask = coverage(xy, faces, width, height)       # silhouettes (shadows): no depth

The results are deterministic (stable sorts, no threading).
"""

import numpy as np

#: (triangle, pixel) pairs per chunk
CHUNK = 1 << 20
_EPS = 1e-9


def _setup(xy, tris, width, height):
    """Per triangle: bounding box in pixels and the coefficients of the barycentric coordinates."""
    p = xy[tris]  # (M, 3, 2)
    x0, y0 = p[:, 0, 0], p[:, 0, 1]
    x1, y1 = p[:, 1, 0], p[:, 1, 1]
    x2, y2 = p[:, 2, 0], p[:, 2, 1]
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    ok = np.abs(area) > _EPS
    bx0 = np.clip(np.ceil(p[:, :, 0].min(axis=1) - 0.5), 0, width).astype(np.int64)
    bx1 = np.clip(np.floor(p[:, :, 0].max(axis=1) - 0.5), -1, width - 1).astype(np.int64)
    by0 = np.clip(np.ceil(p[:, :, 1].min(axis=1) - 0.5), 0, height).astype(np.int64)
    by1 = np.clip(np.floor(p[:, :, 1].max(axis=1) - 0.5), -1, height - 1).astype(np.int64)
    bw = np.where(ok, np.maximum(bx1 - bx0 + 1, 0), 0)
    bh = np.where(ok, np.maximum(by1 - by0 + 1, 0), 0)
    inv = np.where(ok, 1.0 / np.where(ok, area, 1.0), 0.0)
    # w0 = (a0 * px + b0 * py + c0) * inv, same for w1; w2 = 1 - w0 - w1
    a0, b0, c0 = (y1 - y2), (x2 - x1), (x1 * y2 - x2 * y1)
    a1, b1, c1 = (y2 - y0), (x0 - x2), (x2 * y0 - x0 * y2)
    coef = np.stack([a0 * inv, b0 * inv, c0 * inv, a1 * inv, b1 * inv, c1 * inv], axis=1)
    return bx0, by0, bw, bh, coef


def _pairs(sel, bx0, by0, bw, bh, coef, xy=None, tris=None):
    """Candidate pixels of the triangles `sel`: (triangle index, px, py, w0, w1, w2) of the pixels inside.

    Candidates are generated per scanline from the exact span of the triangle on that row (plus a tiny margin), so a
    long thin diagonal triangle costs its area, not its bounding box; the barycentric test then decides exactly."""
    rows = bh[sel]
    nrows = int(rows.sum())
    if nrows == 0:
        return None
    rt = np.repeat(sel, rows)
    rstart = np.repeat(np.cumsum(rows) - rows, rows)
    py_r = by0[rt] + (np.arange(nrows, dtype=np.int64) - rstart)
    cy = py_r + 0.5
    p = xy[tris[rt]]  # (R, 3, 2)
    xmin = np.full(nrows, np.inf)
    xmax = np.full(nrows, -np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        xa, ya, xb, yb = p[:, i, 0], p[:, i, 1], p[:, j, 0], p[:, j, 1]
        dy = yb - ya
        hit = ((ya - cy) * (yb - cy) <= 0) & (dy != 0)
        x = xa + (cy - ya) * np.where(hit, (xb - xa) / np.where(dy != 0, dy, 1.0), 0.0)
        xmin = np.where(hit, np.minimum(xmin, x), xmin)
        xmax = np.where(hit, np.maximum(xmax, x), xmax)
        flat = (dy == 0) & (np.abs(ya - cy) < 1e-9)  # horizontal edge exactly on the row
        xmin = np.where(flat, np.minimum(xmin, np.minimum(xa, xb)), xmin)
        xmax = np.where(flat, np.maximum(xmax, np.maximum(xa, xb)), xmax)
    ok = np.isfinite(xmin)
    x0 = np.where(ok, np.ceil(np.where(ok, xmin, 0) - 0.5 - 1e-6), 0).astype(np.int64)
    x1 = np.where(ok, np.floor(np.where(ok, xmax, 0) - 0.5 + 1e-6), -1).astype(np.int64)
    x0 = np.maximum(x0, bx0[rt])
    x1 = np.minimum(x1, bx0[rt] + bw[rt] - 1)
    counts = np.maximum(x1 - x0 + 1, 0)
    total = int(counts.sum())
    if total == 0:
        return None
    t = np.repeat(rt, counts)
    start = np.repeat(np.cumsum(counts) - counts, counts)
    px = np.repeat(x0, counts) + (np.arange(total, dtype=np.int64) - start)
    py = np.repeat(py_r, counts)
    cx = px + 0.5
    cy = py + 0.5
    c = coef[t]
    w0 = c[:, 0] * cx + c[:, 1] * cy + c[:, 2]
    w1 = c[:, 3] * cx + c[:, 4] * cy + c[:, 5]
    w2 = 1.0 - w0 - w1
    inside = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
    return t[inside], px[inside], py[inside], w0[inside], w1[inside], w2[inside]


def _chunks(order_counts):
    """Split triangle indices into consecutive chunks of at most CHUNK pairs (a big triangle gets its own chunk)."""
    idx, counts = order_counts
    cum = np.cumsum(counts)
    out, start = [], 0
    while start < len(idx):
        base = cum[start - 1] if start else 0
        end = int(np.searchsorted(cum, base + CHUNK, side='right'))
        end = max(end, start + 1)
        out.append(idx[start:end])
        start = end
    return out


def rasterize(xy, depth, tris, width, height):
    """Closest triangle per pixel.

    xy (N, 2) vertex positions in pixels, depth (N,) larger = closer, tris (M, 3) vertex indices.
    Returns tri (H, W) int64 (-1 = empty), bary (H, W, 3) barycentric weights, z (H, W) depth (-inf = empty).
    """
    xy = np.asarray(xy, dtype=np.float64)
    depth = np.asarray(depth, dtype=np.float64)
    tris = np.asarray(tris, dtype=np.int64).reshape(-1, 3)
    n = width * height
    zbuf = np.full(n, -np.inf)
    tbuf = np.full(n, -1, dtype=np.int64)
    wbuf = np.zeros((n, 3))
    if len(tris) == 0 or n == 0:
        return tbuf.reshape(height, width), wbuf.reshape(height, width, 3), zbuf.reshape(height, width)
    bx0, by0, bw, bh, coef = _setup(xy, tris, width, height)
    live = np.nonzero(bw * bh)[0]
    tz = depth[tris]
    for sel in _chunks((live, (bw * bh)[live])):
        r = _pairs(sel, bx0, by0, bw, bh, coef, xy, tris)
        if r is None or len(r[0]) == 0:
            continue
        t, px, py, w0, w1, w2 = r
        z = w0 * tz[t, 0] + w1 * tz[t, 1] + w2 * tz[t, 2]
        pid = py * width + px
        # closest candidate per pixel (ties: lower triangle index, deterministic)
        order = np.lexsort((t, -z, pid))
        pid_o = pid[order]
        first = np.ones(len(order), dtype=bool)
        first[1:] = pid_o[1:] != pid_o[:-1]
        win = order[first]
        pw = pid[win]
        better = z[win] > zbuf[pw]
        win, pw = win[better], pw[better]
        zbuf[pw] = z[win]
        tbuf[pw] = t[win]
        wbuf[pw, 0] = w0[win]
        wbuf[pw, 1] = w1[win]
        wbuf[pw, 2] = w2[win]
    return tbuf.reshape(height, width), wbuf.reshape(height, width, 3), zbuf.reshape(height, width)


def coverage(xy, tris, width, height):
    """Pixels covered by any triangle (bool (H, W))."""
    xy = np.asarray(xy, dtype=np.float64)
    tris = np.asarray(tris, dtype=np.int64).reshape(-1, 3)
    out = np.zeros(width * height, dtype=bool)
    if len(tris) == 0 or width * height == 0:
        return out.reshape(height, width)
    bx0, by0, bw, bh, coef = _setup(xy, tris, width, height)
    live = np.nonzero(bw * bh)[0]
    for sel in _chunks((live, (bw * bh)[live])):
        r = _pairs(sel, bx0, by0, bw, bh, coef, xy, tris)
        if r is not None:
            out[r[2] * width + r[1]] = True
    return out.reshape(height, width)


def block_sum(a, s):
    """Sum over s x s blocks of the first two axes (shape must be divisible by s)."""
    h, w = a.shape[:2]
    return a.reshape(h // s, s, w // s, s, *a.shape[2:]).sum(axis=(1, 3))


# Procedural patterns -------------------------------------------------------------------------------------------------


def _hash3(ix, iy, iz):
    """Deterministic pseudo random values in [0, 1) for integer lattice points (vectorised)."""
    h = (ix.astype(np.int64) * 73856093) ^ (iy.astype(np.int64) * 19349663) ^ (iz.astype(np.int64) * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFF).astype(np.float64) / 65536.0


def value_noise(p, scale=1.0):
    """Smooth value noise in [0, 1) at (N, 3) points."""
    q = np.asarray(p, dtype=np.float64) * scale
    i = np.floor(q)
    f = q - i
    u = f * f * (3 - 2 * f)
    i = i.astype(np.int64)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wgt = ((u[:, 0] if dx else 1 - u[:, 0]) * (u[:, 1] if dy else 1 - u[:, 1])
                       * (u[:, 2] if dz else 1 - u[:, 2]))
                out = out + wgt * _hash3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return out


def grain(uvw, scale=1.0):
    """Wood grain in [-1, 1]: rings along the object's z axis, distorted by noise (annual rings of turned wood)."""
    uvw = np.asarray(uvw, dtype=np.float64)
    r = np.sqrt(uvw[:, 0] ** 2 + uvw[:, 1] ** 2)
    warp = value_noise(uvw * np.array([0.6, 0.6, 0.15]), 1.0) * 2.5
    return np.sin((r * 1.7 + warp) * scale * 2.2 + uvw[:, 2] * 0.12)
