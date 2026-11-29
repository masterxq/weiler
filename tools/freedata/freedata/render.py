# SPDX-License-Identifier: GPL-2.0-or-later
"""Render models to sprites: the public entry point of the toolkit.

    from freedata import mesh, render, iso
    model = mesh.Model().add(mesh.box(20, 16, 12, bevel=1), 'plaster').add(..., 'tile')
    img = render.sprite(model)                  # Sprite 'rle' (or 'player' if the model uses the player material)
    shd = render.shadow(model)                  # Sprite 'shadow'
    img.write(folder, 335); shd.write(folder, 336)

Pipeline of sprite(): project (freedata.iso) -> rasterise at ss x ss samples per pixel with z-buffer
(freedata.raster) -> shade every sample (freedata.material: light, gloss, wood grain, contact darkening) -> per output
pixel take the part that covers most samples and the mean brightness of its samples -> index of the material ramp
(no dithering, no colour search) -> inner contour lines and outer outline (freedata.outline) -> trim.

Options of sprite():
    scale      size factor (1 = game pixels); render the same model at several sizes (growth, icons)
    light      unit vector to the light: iso.SUN (default, matches the shadows) or iso.LIGHT_SYMMETRIC for sprites
               whose other directions are mirrored
    ss         supersampling per axis (4)
    outline    outer outline (True)
    inner      inner contour lines (True); edge_depth = minimum depth jump in world units
    threshold  share of samples a pixel needs to be drawn (0.5); parts with thin=True need only 2 samples
    keep       None, or the names of the parts to output: the other parts only hide what lies behind them (z-buffer)
               and are left transparent. Split sprites drawn over each other by the game (BOB body + overlay of a
               walking figure) are rendered from one model this way, so the overlay is hidden where the body is in
               front. Contour lines of kept parts in front of hidden ones stay; the outer outline is not drawn onto
               hidden parts.

directions() renders a model builder for the six directions of the game, mirroring W/SW/NW from E/SE/NE.
"""

import math
import time

import numpy as np

from . import iso, material as mat, outline as contour, palette, raster, shadow as shadow_mod
from .sprite import Sprite

T = palette.TRANSPARENT

#: Accumulated render statistics (sprites, seconds) of this process; see timing()
_STATS = {'sprites': 0, 'seconds': 0.0, 'shadows': 0, 'shadow_seconds': 0.0}


def timing():
    """Copy of the render statistics of this process (count and time of sprite() and shadow() calls)."""
    return dict(_STATS)


def _gather(model, scale):
    parts = [p for p in model.parts if len(p.mesh)]
    if not parts:
        raise ValueError('render: empty model')
    v = np.concatenate([p.mesh.v for p in parts])
    n = np.concatenate([p.mesh.n for p in parts])
    uvw = np.concatenate([p.mesh.uvw for p in parts])
    off = np.cumsum([0] + [len(p.mesh.v) for p in parts[:-1]])
    f = np.concatenate([p.mesh.f + o for p, o in zip(parts, off)])
    fpart = np.concatenate([np.full(len(p.mesh), k, np.int64) for k, p in enumerate(parts)])
    return parts, v, v * scale, n, uvw, f, fpart


def sprite(model, scale=1.0, light=iso.SUN, ss=4, outline=True, inner=True, edge_depth=2.5, threshold=0.5,
           keep=None):
    """Render a model (freedata.mesh.Model) to a Sprite; anchor = world origin."""
    t0 = time.perf_counter()
    parts, v_world, v, n, uvw, f, fpart = _gather(model, scale)
    mats = [mat.get(p.material) for p in parts]
    proj = iso.project(v)
    x0 = int(math.floor(proj[:, 0].min())) - 2
    y0 = int(math.floor(proj[:, 1].min())) - 2
    x1 = int(math.ceil(proj[:, 0].max())) + 2
    y1 = int(math.ceil(proj[:, 1].max())) + 2
    w, h = x1 - x0, y1 - y0
    xy = (proj[:, :2] - [x0, y0]) * ss
    tri, bary, zbuf = raster.rasterize(xy, proj[:, 2], f, w * ss, h * ss)

    # Shade the covered samples
    cov = tri >= 0
    ti = tri[cov]
    b = bary[cov]
    fv = f[ti]
    nrm = np.einsum('ij,ijk->ik', b, n[fv])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    view = np.array(iso.VIEW)
    nrm[nrm @ view < 0] *= -1  # open surfaces seen from behind
    L = np.asarray(light, dtype=np.float64)
    H = (L + view) / np.linalg.norm(L + view)
    pos = np.einsum('ij,ijk->ik', b, v_world[fv])
    obj = np.einsum('ij,ijk->ik', b, uvw[fv])
    part = fpart[ti]
    lam = np.clip((nrm @ L + 0.15) / 1.15, 0.0, 1.0)
    hemi = 0.8 + 0.2 * nrm[:, 2]
    spec_dot = np.clip(nrm @ H, 0.0, 1.0)
    contact = np.exp(-np.maximum(pos[:, 2], 0.0) / 3.0)
    t = np.zeros(len(ti))
    for k, m in enumerate(mats):
        sel = part == k
        if not sel.any():
            continue
        tk = m.ambient * hemi[sel] + m.diffuse * lam[sel] - m.ao * contact[sel]
        if m.spec:
            tk = tk + m.spec * spec_dot[sel] ** m.shininess
        if m.grain:
            tk = tk + m.grain * raster.grain(obj[sel], m.grain_scale)
        t[sel] = tk
    t = np.clip(t, 0.0, 1.0)

    # Down to output pixels: dominant part per pixel, mean brightness of its samples
    P = len(parts)
    ys, xs = np.nonzero(cov)
    block = (ys // ss) * w + xs // ss
    key = block * P + part
    counts = np.bincount(key, minlength=w * h * P).reshape(w * h, P)
    tsum = np.bincount(key, weights=t, minlength=w * h * P).reshape(w * h, P)
    thin = np.array([p.thin for p in parts])
    weight = np.where(thin, 4.0, 1.0)
    dom = np.argmax(counts * weight, axis=1)
    total = counts.sum(axis=1)
    thin_cnt = counts[:, thin].sum(axis=1) if thin.any() else np.zeros(w * h, np.int64)
    opaque = (total >= threshold * ss * ss) | (thin_cnt >= 2)
    dom_cnt = counts[np.arange(w * h), dom]
    tmean = np.where(dom_cnt > 0, tsum[np.arange(w * h), dom] / np.maximum(dom_cnt, 1), 0.0)

    px = np.full(w * h, T, dtype=np.uint8)
    line = np.full(w * h, T, dtype=np.uint8)
    for k, m in enumerate(mats):
        sel = opaque & (dom == k)
        if not sel.any():
            continue
        ramp = np.array(m.ramp, dtype=np.uint8)
        pos_r = m.lo + (m.hi - m.lo) * tmean[sel]
        px[sel] = ramp[np.clip((pos_r * len(ramp)).astype(np.int64), 0, len(ramp) - 1)]
        line[sel] = m.outline
    px = px.reshape(h, w)
    line = line.reshape(h, w)
    part_px = np.where(opaque, dom, -1).reshape(h, w)
    depth_px = np.where(px != T, zbuf.reshape(h, ss, w, ss).max(axis=(1, 3)), -np.inf)  # scaled world units

    if inner:
        edges = np.array([p.edge for p in parts] + [False])
        lined = contour.inner(px, part_px, depth_px, line, edges, edge_depth * scale)
    else:
        lined = px
    if keep is not None:
        kept_part = np.array([p.name in keep for p in parts] + [False])
        kept = kept_part[part_px] & (px != T)
        hidden = (px != T) & ~kept
        # inner lines drawn onto a hidden part next to a kept part in front of it belong to the kept part's edge
        near_kept = np.zeros_like(kept)
        for dy, dx in contour._NEIGHBORS:
            near_kept |= contour._shift(kept, dy, dx, False)
        kept |= hidden & (lined != px) & near_kept
        px = np.where(kept, lined, T).astype(np.uint8)
        if outline:
            out = contour.outer(px, np.where(kept, line, T).astype(np.uint8))
            px = np.where(hidden & (px == T), px, out).astype(np.uint8)
    else:
        px = lined
        if outline:
            px = contour.outer(px, line)
    kind = 'player' if np.isin(px, palette.PLAYER).any() else 'rle'
    out = Sprite(px, -x0, -y0, kind).trimmed()
    _STATS['sprites'] += 1
    _STATS['seconds'] += time.perf_counter() - t0
    return out


def shadow(model, scale=1.0, ss=4, threshold=0.5):
    """Shadow sprite of a model (see freedata.shadow)."""
    t0 = time.perf_counter()
    out = shadow_mod.shadow(model, scale, ss, threshold)
    _STATS['shadows'] += 1
    _STATS['shadow_seconds'] += time.perf_counter() - t0
    return out


def directions(build, light=iso.LIGHT_SYMMETRIC, with_shadow=False, **opts):
    """Sprites for the six directions (ImgDir order E, SE, SW, W, NW, NE). build(direction) returns the model for a
    rendered direction (E, SE, NE), e.g. lambda d: figure.turn(iso.DIR_YAW[d]); W, SW, NW are mirrored images.
    With with_shadow, returns (images, shadows); shadows are rendered from the mirrored model (they always fall to
    the north east)."""
    imgs, shds = [None] * 6, [None] * 6
    for d in iso.RENDERED:
        m = build(d)
        imgs[d] = sprite(m, light=light, **opts)
        if with_shadow:
            shds[d] = shadow(m, opts.get('scale', 1.0))
    for d, src in iso.MIRROR.items():
        imgs[d] = imgs[src].mirrored()
        if with_shadow:
            shds[d] = shadow(build(src).mirror_x(), opts.get('scale', 1.0))
    return (imgs, shds) if with_shadow else imgs
