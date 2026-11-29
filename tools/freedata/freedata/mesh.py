# SPDX-License-Identifier: GPL-2.0-or-later
"""Meshes, primitives and models.

A Mesh is a triangle list with per vertex normals and object coordinates (uvw, used for wood grain). Flat faces simply
have equal normals at their (unshared) vertices, round surfaces interpolate them. All primitives stand on z = 0 and
are centred on the z axis unless noted; units are game pixels (see freedata.iso). Transformations return new meshes:

    m = cylinder(3, 10).rotate('y', 20).translate(4, 0, 0)

A Model is a list of parts (mesh + material + flags) and is what freedata.render draws:

    model = Model()
    model.add(box(24, 18, 14, bevel=1.5), 'plaster')
    model.add(gable(30, 22, 10, overhang=2).translate(0, 0, 14), 'tile')

Primitives: box (optionally bevelled), gable (roof prism), lathe (surface of revolution: the turned wood of the
theme), cylinder, cone, frustum, sphere, ellipsoid, disc, extrude (any simple polygon), plank (thin box between two
points), tube (round bar between two points).
"""

import math
from dataclasses import dataclass, field

import numpy as np

AXES = {'x': 0, 'y': 1, 'z': 2}


def _unit_rows(a):
    n = np.linalg.norm(a, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return a / n


def rotation(axis, degrees):
    """3x3 rotation matrix around a main axis ('x', 'y', 'z') or any axis vector (right handed)."""
    if isinstance(axis, str):
        v = np.zeros(3)
        v[AXES[axis]] = 1.0
    else:
        v = np.asarray(axis, dtype=np.float64)
        v = v / np.linalg.norm(v)
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    x, y, z = v
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


class Mesh:
    """Triangles: v (N, 3) positions, n (N, 3) normals, uvw (N, 3) object coordinates, f (M, 3) vertex indices."""

    def __init__(self, v, f, n, uvw=None):
        self.v = np.asarray(v, dtype=np.float64).reshape(-1, 3)
        self.f = np.asarray(f, dtype=np.int64).reshape(-1, 3)
        self.n = _unit_rows(np.asarray(n, dtype=np.float64).reshape(-1, 3))
        self.uvw = self.v.copy() if uvw is None else np.asarray(uvw, dtype=np.float64).reshape(-1, 3)

    def copy(self):
        return Mesh(self.v.copy(), self.f.copy(), self.n.copy(), self.uvw.copy())

    def __len__(self):
        return len(self.f)

    # Transformations (new meshes) ----------------------------------------------------------------------------------

    def transform(self, matrix, offset=(0.0, 0.0, 0.0)):
        """Apply v' = matrix @ v + offset; normals with the inverse transpose. The object coordinates stay."""
        m = np.asarray(matrix, dtype=np.float64)
        v = self.v @ m.T + np.asarray(offset, dtype=np.float64)
        n = self.n @ np.linalg.inv(m)  # (M^-T n) as rows
        f = self.f
        if np.linalg.det(m) < 0:
            f = f[:, ::-1]
        return Mesh(v, f, n, self.uvw)

    def translate(self, dx=0.0, dy=0.0, dz=0.0):
        # normals and object coordinates stay: no need to check them again
        out = Mesh.__new__(Mesh)
        out.v = self.v + np.array([dx, dy, dz], dtype=np.float64)
        out.f, out.n, out.uvw = self.f, self.n, self.uvw
        return out

    def scale(self, sx, sy=None, sz=None):
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        return self.transform(np.diag([sx, sy, sz]))

    def rotate(self, axis, degrees, pivot=(0.0, 0.0, 0.0)):
        """Rotate around an axis through pivot. Degrees are right handed: rotate('z', 90) turns east (x) to south
        (y), i.e. clockwise on screen."""
        p = np.asarray(pivot, dtype=np.float64)
        r = rotation(axis, degrees)
        if not p.any():
            return self.transform(r)
        return self.translate(*-p).transform(r).translate(*p)

    def mirror_x(self):
        return self.transform(np.diag([-1.0, 1.0, 1.0]))

    def bounds(self):
        return self.v.min(axis=0), self.v.max(axis=0)

    def with_uvw(self, uvw):
        """Same mesh with other object coordinates (e.g. grain along another axis: m.with_uvw(m.uvw[:, [2, 1, 0]]))."""
        return Mesh(self.v, self.f, self.n, uvw)


def merge(meshes):
    """One mesh from several."""
    meshes = [m for m in meshes if len(m)]
    if not meshes:
        return Mesh(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)))
    off = np.cumsum([0] + [len(m.v) for m in meshes[:-1]])
    return Mesh(np.concatenate([m.v for m in meshes]), np.concatenate([m.f + o for m, o in zip(meshes, off)]),
                np.concatenate([m.n for m in meshes]), np.concatenate([m.uvw for m in meshes]))


def _flat(faces):
    """Unshared vertices with face normals (faces as lists of vertex positions, fanned into triangles)."""
    verts, normals, tris = [], [], []
    for poly in faces:
        p = np.asarray(poly, dtype=np.float64)
        nrm = np.zeros(3)
        for i in range(len(p)):  # Newell's method
            a, b = p[i], p[(i + 1) % len(p)]
            nrm += np.array([(a[1] - b[1]) * (a[2] + b[2]), (a[2] - b[2]) * (a[0] + b[0]),
                             (a[0] - b[0]) * (a[1] + b[1])])
        base = len(verts)
        verts.extend(p)
        normals.extend([nrm] * len(p))
        for i in range(1, len(p) - 1):
            tris.append((base, base + i, base + i + 1))
    return Mesh(np.array(verts), np.array(tris), np.array(normals))


def _outward(faces, center):
    """Orient polygons of a convex solid so that their normals point away from center."""
    out = []
    c = np.asarray(center, dtype=np.float64)
    for poly in faces:
        p = np.asarray(poly, dtype=np.float64)
        n = np.cross(p[1] - p[0], p[2] - p[0])
        if np.linalg.norm(n) < 1e-12 and len(p) > 3:
            n = np.cross(p[2] - p[0], p[3] - p[0])
        out.append(poly if np.dot(n, p.mean(axis=0) - c) >= 0 else poly[::-1])
    return out


# Primitives ---------------------------------------------------------------------------------------------------------


def box(sx, sy, sz, bevel=0.0):
    """Box of sx * sy * sz, centred on the z axis, standing on z = 0. bevel > 0 cuts all edges at 45 degrees (the
    toy block look: edges catch the light)."""
    hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
    b = min(bevel, hx * 0.9, hy * 0.9, hz * 0.9)
    signs = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    if b <= 0:
        corner = {s: (s[0] * hx, s[1] * hy, s[2] * hz) for s in signs}
        faces = []
        for axis in range(3):
            for side in (-1, 1):
                cs = [s for s in signs if s[axis] == side]
                # order around the face
                o = [a for a in range(3) if a != axis]
                cs.sort(key=lambda s: math.atan2(s[o[1]], s[o[0]]))
                faces.append([corner[s] for s in cs])
    else:
        def vtx(s, axis):
            p = [s[0] * (hx - b), s[1] * (hy - b), s[2] * (hz - b)]
            p[axis] = s[axis] * (hx, hy, hz)[axis]
            return tuple(p)
        faces = []
        for axis in range(3):  # main faces
            for side in (-1, 1):
                cs = [s for s in signs if s[axis] == side]
                o = [a for a in range(3) if a != axis]
                cs.sort(key=lambda s: math.atan2(s[o[1]], s[o[0]]))
                faces.append([vtx(s, axis) for s in cs])
        for a1, a2 in ((0, 1), (0, 2), (1, 2)):  # edge chamfers
            other = 3 - a1 - a2
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    cs = [s for s in signs if s[a1] == s1 and s[a2] == s2]
                    cs.sort(key=lambda s: s[other])
                    faces.append([vtx(cs[0], a1), vtx(cs[1], a1), vtx(cs[1], a2), vtx(cs[0], a2)])
        for s in signs:  # corners
            faces.append([vtx(s, 0), vtx(s, 1), vtx(s, 2)])
    faces = _outward(faces, (0.0, 0.0, 0.0))
    return _flat(faces).translate(0, 0, hz)


def gable(length, width, height, overhang=0.0, thickness=0.0):
    """Gable roof along x: a prism with a ridge of `length` (+ 2 * overhang) at `height` over a base of `width`
    (+ 2 * overhang, the eaves drop accordingly). thickness > 0 gives the roof boards a visible edge."""
    L = length / 2.0 + overhang
    w = width / 2.0 + overhang
    drop = overhang * height / (width / 2.0) if width > 0 else 0.0
    z0 = -drop
    if thickness <= 0:
        tri = [(-w, z0), (w, z0), (0.0, height)]
        return _prism_x(tri, L)
    t = thickness
    prof = [(-w, z0), (w, z0), (w, z0 + t), (0.0, height + t), (-w, z0 + t)]
    return _prism_x(prof, L)


def _prism_x(profile_yz, half_length):
    """Prism along x from a convex profile in the (y, z) plane."""
    p = list(profile_yz)
    faces = [[(-half_length, y, z) for y, z in p], [(half_length, y, z) for y, z in p]]
    for i in range(len(p)):
        (y0, z0), (y1, z1) = p[i], p[(i + 1) % len(p)]
        faces.append([(-half_length, y0, z0), (half_length, y0, z0), (half_length, y1, z1), (-half_length, y1, z1)])
    cy = sum(y for y, _ in p) / len(p)
    cz = sum(z for _, z in p) / len(p)
    return _flat(_outward(faces, (0.0, cy, cz)))


#: Built lathe meshes (meshes are never changed in place, so equal calls share one); figures turn the same few
#: profiles thousands of times
_LATHE_CACHE = {}
_LATHE_CACHE_MAX = 8192


def lathe(profile, segments=16, smooth=True, crease=55.0, caps=True, phase=0.0):
    """Surface of revolution around the z axis from a profile [(r, z), ...] (bottom to top): the turned wood of the
    theme (bodies of figures, tree crowns, posts, barrels). Profile normals are averaged at a vertex unless the profile
    bends more than `crease` degrees there (sharp rim). smooth=False gives facets around the axis. Open ends with r > 0
    get flat caps if caps is True."""
    prof = [(float(r), float(z)) for r, z in profile]
    key = (tuple(prof), segments, smooth, crease, caps, phase)
    hit = _LATHE_CACHE.get(key)
    if hit is not None:
        return hit
    mesh = _lathe(prof, segments, smooth, crease, caps, phase)
    if len(_LATHE_CACHE) < _LATHE_CACHE_MAX:
        _LATHE_CACHE[key] = mesh
    return mesh


def _lathe(prof, segments, smooth, crease, caps, phase):
    segs = []  # (p0, p1, n0, n1) in the (r, z) plane
    seg_n = []
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        d = np.array([r1 - r0, z1 - z0])
        ln = np.linalg.norm(d)
        seg_n.append(np.array([d[1], -d[0]]) / ln if ln > 0 else np.array([1.0, 0.0]))
    for k, ((r0, z0), (r1, z1)) in enumerate(zip(prof, prof[1:])):
        n0 = n1 = seg_n[k]
        if k > 0 and _angle(seg_n[k - 1], seg_n[k]) < crease:
            n0 = _unit2(seg_n[k - 1] + seg_n[k])
        if k + 1 < len(seg_n) and _angle(seg_n[k], seg_n[k + 1]) < crease:
            n1 = _unit2(seg_n[k] + seg_n[k + 1])
        segs.append(((r0, z0), (r1, z1), n0, n1))
    ang = np.radians(phase) + np.arange(segments) * 2 * np.pi / segments
    ca, sa = np.cos(ang), np.sin(ang)
    verts, norms, tris = [], [], []
    for (r0, z0), (r1, z1), n0, n1 in segs:
        base = len(verts)
        for (r, z), nn in (((r0, z0), n0), ((r1, z1), n1)):
            for j in range(segments):
                verts.append((r * ca[j], r * sa[j], z))
                norms.append((nn[0] * ca[j], nn[0] * sa[j], nn[1]))
        for j in range(segments):
            j2 = (j + 1) % segments
            a, b, c, d = base + j, base + j2, base + segments + j2, base + segments + j
            if r0 > 1e-9:
                tris.append((a, b, c))
            if r1 > 1e-9:
                tris.append((a, c, d))
    mesh = Mesh(np.array(verts), np.array(tris), np.array(norms))
    if not smooth:
        mesh = facet(mesh)
    parts = [mesh]
    if caps:
        for (r, z), up in ((prof[0], -1.0), (prof[-1], 1.0)):
            if r > 1e-9:
                parts.append(disc(r, segments, phase=phase, down=(up < 0)).translate(0, 0, z))
    return merge(parts)


def _angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b))))))


def _unit2(v):
    return v / np.linalg.norm(v)


def facet(mesh):
    """Flat shaded copy (every triangle gets its own vertices and face normal)."""
    v = mesh.v[mesh.f].reshape(-1, 3)
    uvw = mesh.uvw[mesh.f].reshape(-1, 3)
    tri = mesh.v[mesh.f]
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    # keep the orientation of the smooth normals
    avg = mesh.n[mesh.f].sum(axis=1)
    fn[np.einsum('ij,ij->i', fn, avg) < 0] *= -1
    n = np.repeat(fn, 3, axis=0)
    return Mesh(v, np.arange(len(v)).reshape(-1, 3), n, uvw)


def disc(r, segments=16, phase=0.0, down=False):
    """Flat disc of radius r at z = 0 facing up (or down)."""
    ang = np.radians(phase) + np.arange(segments) * 2 * np.pi / segments
    v = np.concatenate([[[0.0, 0.0, 0.0]], np.stack([r * np.cos(ang), r * np.sin(ang), np.zeros(segments)], 1)])
    f = np.array([(0, 1 + j, 1 + (j + 1) % segments) for j in range(segments)])
    n = np.tile([0.0, 0.0, -1.0 if down else 1.0], (len(v), 1))
    return Mesh(v, f, n)


def cylinder(r, h, segments=16, smooth=True):
    return lathe([(r, 0.0), (r, h)], segments, smooth)


def cone(r, h, segments=16, smooth=True):
    return lathe([(r, 0.0), (0.0, h)], segments, smooth)


def frustum(r0, r1, h, segments=16, smooth=True):
    return lathe([(r0, 0.0), (r1, h)], segments, smooth)


def sphere(r, segments=16, rings=None, smooth=True):
    """Sphere of radius r standing on z = 0 (centre at z = r)."""
    rings = rings or max(4, segments // 2)
    prof = [(r * math.sin(math.pi * k / rings), r - r * math.cos(math.pi * k / rings)) for k in range(rings + 1)]
    return lathe(prof, segments, smooth, crease=180.0)


def ellipsoid(rx, ry, rz, segments=16, rings=None):
    """Ellipsoid standing on z = 0."""
    return sphere(1.0, segments, rings).scale(rx, ry, rz)


def extrude(polygon, height, smooth_sides=False):
    """Prism from a simple polygon [(x, y), ...] in the ground plane, from z = 0 to height (caps by ear clipping)."""
    pts = [(float(x), float(y)) for x, y in polygon]
    if _area(pts) < 0:
        pts = pts[::-1]
    tris2 = _ear_clip(pts)
    verts, norms, tris = [], [], []
    for z, nz, flip in ((0.0, -1.0, True), (height, 1.0, False)):
        base = len(verts)
        verts += [(x, y, z) for x, y in pts]
        norms += [(0.0, 0.0, nz)] * len(pts)
        tris += [(base + a, base + c, base + b) if flip else (base + a, base + b, base + c) for a, b, c in tris2]
    sides = []
    for i in range(len(pts)):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % len(pts)]
        sides.append([(x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, height), (x0, y0, height)])
    side_mesh = _flat(sides)
    # the polygon is counter clockwise in (x, y) with y south: outward normal of an edge = (dy, -dx)
    for k in range(len(pts)):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % len(pts)]
        out = np.array([y1 - y0, -(x1 - x0), 0.0])
        if np.dot(side_mesh.n[4 * k], out) < 0:
            side_mesh.n[4 * k:4 * k + 4] *= -1
    return merge([Mesh(np.array(verts), np.array(tris), np.array(norms)), side_mesh])


def _area(pts):
    return 0.5 * sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))


def _ear_clip(pts):
    idx = list(range(len(pts)))
    out = []

    def inside(p, a, b, c):
        def s(p1, p2, p3):
            return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
        d1, d2, d3 = s(p, a, b), s(p, b, c), s(p, c, a)
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 0:
                continue  # reflex
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def _frame(p0, p1):
    """Rotation that maps the z axis onto the direction p0 -> p1, and the length."""
    d = np.asarray(p1, dtype=np.float64) - np.asarray(p0, dtype=np.float64)
    ln = float(np.linalg.norm(d))
    if ln < 1e-12:
        return np.eye(3), 0.0
    z = d / ln
    axis = np.cross([0.0, 0.0, 1.0], z)
    s = np.linalg.norm(axis)
    if s < 1e-12:
        return (np.eye(3) if z[2] > 0 else np.diag([1.0, -1.0, -1.0])), ln
    return rotation(axis, math.degrees(math.atan2(s, z[2]))), ln


def tube(p0, p1, r, segments=8, r1=None, caps=True):
    """Round bar from p0 to p1 (radius r, or tapering to r1): handles, arms, branches, masts."""
    m, ln = _frame(p0, p1)
    r1 = r if r1 is None else r1
    return lathe([(r, 0.0), (r1, ln)], segments, smooth=True, caps=caps).transform(m, p0)


def plank(p0, p1, width, thickness, up=(0.0, 0.0, 1.0)):
    """Box from p0 to p1 with a cross section width * thickness; `up` sets the direction of the thickness."""
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    d = p1 - p0
    ln = float(np.linalg.norm(d))
    x = d / ln
    u = np.asarray(up, dtype=np.float64)
    y = np.cross(u, x)
    if np.linalg.norm(y) < 1e-9:
        y = np.cross([0.0, 1.0, 0.0], x)
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    m = np.stack([x, y, z], axis=1)
    b = box(ln, width, thickness).translate(0, 0, -thickness / 2.0)
    b = b.with_uvw(b.uvw[:, [1, 2, 0]])  # grain along the plank
    return b.transform(m, (p0 + p1) / 2.0)


# Models -------------------------------------------------------------------------------------------------------------


@dataclass
class Part:
    """A mesh with its material and drawing flags.

    material  name in freedata.material.MATERIALS or a Material
    edge      draw inner contour lines where this part is in front of another one (depth jump)
    shadow    the part casts a shadow
    thin      keep the part visible even if it covers less than half a pixel (handles, ropes, masts)
    """
    mesh: Mesh
    material: object
    name: str = ''
    edge: bool = True
    shadow: bool = True
    thin: bool = False


@dataclass
class Model:
    parts: list = field(default_factory=list)

    def add(self, mesh, material, name='', **flags):
        """Add a part (returns the model, so calls can be chained)."""
        self.parts.append(Part(mesh, material, name, **flags))
        return self

    def extend(self, other):
        self.parts += [Part(p.mesh, p.material, p.name, p.edge, p.shadow, p.thin) for p in other.parts]
        return self

    def _map(self, fn):
        return Model([Part(fn(p.mesh), p.material, p.name, p.edge, p.shadow, p.thin) for p in self.parts])

    def translate(self, dx=0.0, dy=0.0, dz=0.0):
        return self._map(lambda m: m.translate(dx, dy, dz))

    def rotate(self, axis, degrees, pivot=(0.0, 0.0, 0.0)):
        return self._map(lambda m: m.rotate(axis, degrees, pivot))

    def scale(self, sx, sy=None, sz=None):
        return self._map(lambda m: m.scale(sx, sy, sz))

    def transform(self, matrix, offset=(0.0, 0.0, 0.0)):
        return self._map(lambda m: m.transform(matrix, offset))

    def mirror_x(self):
        return self._map(lambda m: m.mirror_x())

    def turn(self, yaw):
        """Turn around the vertical axis so that a model built facing east (+x) faces the heading yaw (degrees,
        0 = east, 60 = south east, ...; see freedata.iso.DIR_YAW)."""
        return self.rotate('z', yaw)

    def without(self, *names):
        return Model([p for p in self.parts if p.name not in names])

    def bounds(self):
        lo = np.min([p.mesh.v.min(axis=0) for p in self.parts if len(p.mesh)], axis=0)
        hi = np.max([p.mesh.v.max(axis=0) for p in self.parts if len(p.mesh)], axis=0)
        return lo, hi

    def triangles(self):
        return sum(len(p.mesh) for p in self.parts)
