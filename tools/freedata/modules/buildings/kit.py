# SPDX-License-Identifier: GPL-2.0-or-later
"""Building kit: toy block houses, their construction frames and open doors.

Every building is built in *house space* and turned by TURN = -30 degrees into the world (freedata.iso), so that its
front faces the flag (south east) like every other building (one camera direction for the whole set):

    house space   x along the front (right), y towards the front (the flag), z up; origin = the building node
    flag          (0, 56) = iso.neighbor(SE) turned back; the six neighbours lie on the hexagon (0, +-56), (+-48.5, +-28)
    door          (0, 2 * DOOR_CONSTS[Romans][type]): the game lets figures vanish at screen (d, d), which lies on the
                  line node -> flag, i.e. on the y axis of house space at distance 2 d (Hut.door() puts it there)

Only the front (+y) and the left side (-x) face the camera; details belong there.

A House collects three models at once:
    model   the finished building (walls, roofs, windows, doors, props)
    frame   the construction stage (skeleton): a stick frame derived from the same blocks, roofs and towers, so the
            building that the game reveals from the bottom up over it has the same outline
    door    the open door (dark opening and the opened leaf), drawn by the game over the building while figures pass

Parts are added through the helpers below (block, gable, pyramid, tower, cone, window, door, chimney, ...); props
(barrels, crates, signs) go to the model only via House.add / House.extend.
"""

import math

import numpy as np

from freedata import iso, material as mat, mesh as M

#: Turn of every building: house space -> world (the front +y faces the flag in the south east)
TURN = -30.0
#: Height of the base plate
PLINTH = 1.4
#: Thickness of the sticks of the construction frame
STICK = 1.7
FRAME = mat.get('birch').variant('frame', lo=0.25, hi=1.0)

GLASS = mat.get('blue').variant('pane', lo=0.0, hi=0.32, spec=0.5)
OPENING = mat.get('black').variant('opening', lo=0.0, hi=0.5, spec=0.0)


def house_point(sx, sy, z=0.0):
    """House space point (x, y) of a point at height z that the game draws at the screen offset (sx, sy)."""
    wy = (sy + z * iso.HEIGHT_Z) / iso.GROUND_Y
    a = math.radians(-TURN)
    return (sx * math.cos(a) - wy * math.sin(a), sx * math.sin(a) + wy * math.cos(a))


def screen_point(x, y, z=0.0):
    """Screen offset of a house space point (inverse of house_point)."""
    a = math.radians(TURN)
    wx, wy = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
    return (wx, wy * iso.GROUND_Y - z * iso.HEIGHT_Z)


class Block:
    """A wall block (x0..x1, y0..y1, z0..z0+h) of a house; windows and doors attach to its faces."""

    def __init__(self, x0, x1, y0, y1, h, z0=0.0):
        self.x0, self.x1, self.y0, self.y1, self.h, self.z0 = x0, x1, y0, y1, h, z0

    @property
    def top(self):
        return self.z0 + self.h

    @property
    def cx(self):
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self):
        return (self.y0 + self.y1) / 2.0

    def face(self, side):
        """(origin of the face centre at z = 0, outward normal, u axis) for 'front', 'left', 'right', 'back'.
        u runs along the face; for the front it is +x, for the left side +y (towards the front)."""
        if side == 'front':
            return np.array([0.0, self.y1, 0.0]), np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0])
        if side == 'back':
            return np.array([0.0, self.y0, 0.0]), np.array([0.0, -1.0, 0.0]), np.array([1.0, 0.0, 0.0])
        if side == 'left':
            return np.array([self.x0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
        if side == 'right':
            return np.array([self.x1, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0])
        raise ValueError(side)


def on_face(mesh, block, side, at, z, out=0.0):
    """Place a mesh built facing +y (u = x, up = z, outward = +y, standing on its own z = 0) on a block face: centre
    at `at` along the face (house x for front/back, house y for left/right), bottom at height z."""
    origin, normal, u = block.face(side)
    yaw = math.degrees(math.atan2(normal[1], normal[0])) - 90.0
    m = mesh.rotate('z', yaw)
    p = origin + u * at + normal * out
    return m.translate(p[0], p[1], z)


class House:
    """Collects the finished model, the construction frame and the open door of one building (see module doc)."""

    def __init__(self, door_y):
        self.model = M.Model()
        self.frame = M.Model()
        self.door_model = M.Model()
        self.door_y = door_y           # DOOR_CONSTS of the building type (screen y of the door point)
        self.door_at = (0.0, 2.0 * door_y)

    # Raw parts --------------------------------------------------------------------------------------------------

    def add(self, mesh, material, name='', frame=False, **flags):
        self.model.add(mesh, material, name, **flags)
        if frame:
            self.frame.add(mesh, material, name, **flags)
        return self

    def extend(self, model, frame=False):
        self.model.extend(model)
        if frame:
            self.frame.extend(model)
        return self

    def stick(self, p0, p1, w=STICK, material=FRAME, name='stick'):
        """A stick of the construction frame."""
        self.frame.add(M.plank(p0, p1, w, w), material, name)

    def post(self, x, y, z0, z1, w=STICK, material=FRAME):
        self.frame.add(M.box(w, w, z1 - z0, bevel=0.25).translate(x, y, z0), material, 'post')

    # Ground ------------------------------------------------------------------------------------------------------

    def plinth(self, x0, x1, y0, y1, material='stone', h=PLINTH, bevel=0.5, frame=True):
        """Flat base plate (no shadow); also under the construction frame."""
        b = M.box(x1 - x0, y1 - y0, h, bevel=bevel).translate((x0 + x1) / 2.0, (y0 + y1) / 2.0, 0)
        self.add(b, material, 'plinth', frame=frame, shadow=False, edge=False)

    def ground(self, poly, material='sand', h=0.5, frame=True):
        """Flat ground area (yard, path) from a polygon in house space."""
        self.add(M.extrude(poly, h), material, 'ground', frame=frame, shadow=False, edge=False)

    # Walls -------------------------------------------------------------------------------------------------------

    def block(self, x0, x1, y0, y1, h, material, z0=PLINTH, bevel=0.7, posts=12.0, frame=True, name='walls'):
        """Wall block; its frame are corner posts, posts every `posts` units along the walls and sill/top plates."""
        blk = Block(x0, x1, y0, y1, h, z0)
        self.model.add(M.box(x1 - x0, y1 - y0, h, bevel=bevel).translate(blk.cx, blk.cy, z0), material, name)
        if frame:
            self._block_frame(blk, posts)
        return blk

    def _block_frame(self, b, spacing):
        s = STICK / 2.0
        xs = _spread(b.x0 + s, b.x1 - s, spacing)
        ys = _spread(b.y0 + s, b.y1 - s, spacing)
        for x in xs:
            for y in (b.y0 + s, b.y1 - s):
                self.post(x, y, b.z0, b.top)
        for y in ys[1:-1]:
            for x in (b.x0 + s, b.x1 - s):
                self.post(x, y, b.z0, b.top)
        for z in (b.z0 + s, b.top - s):
            for y in (b.y0 + s, b.y1 - s):
                self.stick((b.x0 - 0.6, y, z), (b.x1 + 0.6, y, z))
            for x in (b.x0 + s, b.x1 - s):
                self.stick((x, b.y0 - 0.6, z), (x, b.y1 + 0.6, z))
        # one brace on the visible sides
        self.stick((b.x0 + s, b.y1 - s, b.z0 + s), (b.x0 + s + min(9.0, (b.x1 - b.x0) / 3), b.y1 - s, b.top - s),
                   w=1.3)
        self.stick((b.x0 + s, b.y1 - s - min(9.0, (b.y1 - b.y0) / 3), b.z0 + s), (b.x0 + s, b.y1 - s, b.top - s),
                   w=1.3)

    # Roofs -------------------------------------------------------------------------------------------------------

    def gable(self, blk, rise, material, axis='y', over=2.5, over_end=2.0, thick=1.6, gable_material=None,
              ridge='cream', frame=True, name='roof', rows=4, verge='cream'):
        """Saddle roof on a block: ridge along `axis` ('y' = gable towards the front, 'x' = eaves towards the
        front). Gable triangles in the wall material (gable_material), two lacquered roof boards with overhang and a
        ridge cap."""
        z0 = blk.top
        if axis == 'y':
            half, length, c_across, c_along = (blk.x1 - blk.x0) / 2.0, blk.y1 - blk.y0, blk.cx, blk.cy
        else:
            half, length, c_across, c_along = (blk.y1 - blk.y0) / 2.0, blk.x1 - blk.x0, blk.cy, blk.cx
        if gable_material is not None:
            tri = M.gable(length, 2 * half, rise)  # prism along x
            tri = tri.rotate('z', 90) if axis == 'y' else tri
            self.model.add(_at(tri, axis, c_across, c_along, z0), gable_material, name + '_gable')
        slope = math.atan2(rise, half)
        drop = over * math.tan(slope)
        tone = mat.get(material)
        alt = tone.variant(lo=max(0.0, tone.lo - 0.1), hi=max(tone.lo + 0.3, tone.hi - 0.14))
        rows = max(1, rows)
        for side in (-1.0, 1.0):
            nrm = (side * math.sin(slope), math.cos(slope))
            e = (side * (half + over), z0 - drop)
            r = (0.0, z0 + rise)
            for k in range(rows):
                f0, f1 = k / rows, min(1.0, (k + 1) / rows + 0.08)
                lift = thick / 2.0 + (rows - 1 - k) * 0.35
                a = (e[0] + (r[0] - e[0]) * f0 + nrm[0] * lift, e[1] + (r[1] - e[1]) * f0 + nrm[1] * lift)
                b = (e[0] + (r[0] - e[0]) * f1 + nrm[0] * lift, e[1] + (r[1] - e[1]) * f1 + nrm[1] * lift)
                board = M.plank(_pt(axis, a[0] + c_across, c_along, a[1]), _pt(axis, b[0] + c_across, c_along, b[1]),
                                length + 2 * over_end, thick, up=_pt(axis, nrm[0], 0.0, nrm[1]))
                self.model.add(board, alt if k % 2 else tone, name, edge=(k == 0))
            if verge:
                # bargeboards along both gable edges
                for end in (-1.0, 1.0):
                    t = c_along + end * (length / 2.0 + over_end + 0.2)
                    a = (e[0] + nrm[0] * (thick + 0.5), e[1] + nrm[1] * (thick + 0.5))
                    b = (r[0] + nrm[0] * (thick + 0.5), r[1] + nrm[1] * (thick + 0.5))
                    self.model.add(M.plank(_pt(axis, a[0] + c_across, t, a[1]), _pt(axis, b[0] + c_across, t, b[1]),
                                           0.9, 1.4, up=_pt(axis, nrm[0], 0.0, nrm[1])), verge, name + '_verge')
        if ridge:
            rz = z0 + rise + thick * 0.9
            a = _pt(axis, c_across, c_along - length / 2.0 - over_end - 0.3, rz)
            b = _pt(axis, c_across, c_along + length / 2.0 + over_end + 0.3, rz)
            self.model.add(M.tube(a, b, thick * 0.75, 8), ridge, name + '_ridge')
        if frame:
            s = STICK / 2.0
            for t in _spread(c_along - length / 2.0 + s, c_along + length / 2.0 - s, 9.0):
                for side in (-1.0, 1.0):
                    self.stick(_pt(axis, c_across + side * (half + 1.2), t, z0 - 0.4), _pt(axis, c_across, t, z0 + rise),
                               w=1.5)
            self.stick(_pt(axis, c_across, c_along - length / 2.0 - 1.0, z0 + rise),
                       _pt(axis, c_across, c_along + length / 2.0 + 1.0, z0 + rise))

    def shed(self, blk, rise, material, over=2.0, thick=1.5, frame=True, name='roof'):
        """Lean-to roof: one board from the front (low) up to the back (high)."""
        z0 = blk.top
        depth = blk.y1 - blk.y0
        slope = math.atan2(rise, depth)
        drop = over * math.tan(slope)
        p0 = (blk.cx, blk.y1 + over, z0 - drop + thick / 2.0)
        p1 = (blk.cx, blk.y0 - over * 0.5, z0 + rise + thick / 2.0)
        self.model.add(M.plank(p0, p1, blk.x1 - blk.x0 + 2 * over, thick, up=(0.0, math.sin(slope), math.cos(slope))),
                       material, name)
        if frame:
            for x in _spread(blk.x0 + 1, blk.x1 - 1, 9.0):
                self.stick((x, blk.y1 + 0.5, z0), (x, blk.y0 - 0.5, z0 + rise), w=1.5)

    def pyramid(self, cx, cy, half_x, half_y, z0, rise, material, over=2.0, tip=None, frame=True, name='roof'):
        """Hip (pyramid) roof over a rectangle; tip: material of a turned knob on top."""
        r = math.sqrt(2.0) * 1.0
        pyr = M.lathe([(r, 0.0), (0.0, 1.0)], 4, smooth=False, phase=45.0)
        pyr = pyr.scale((half_x + over) / 1.0, (half_y + over) / 1.0, rise + over * rise / max(half_x, half_y))
        self.model.add(pyr.translate(cx, cy, z0 - over * rise / max(half_x, half_y)), material, name)
        if tip:
            self.model.add(M.sphere(1.6, 10).translate(cx, cy, z0 + rise - 0.6), tip, name + '_tip')
        if frame:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    self.stick((cx + sx * half_x, cy + sy * half_y, z0), (cx, cy, z0 + rise), w=1.5)

    # Round parts -------------------------------------------------------------------------------------------------

    def tower(self, cx, cy, r, h, material, z0=PLINTH, segments=16, frame=True, name='tower', smooth=True):
        """Round tower body (lathe); its frame is a ring of posts with ring beams."""
        self.model.add(M.lathe([(r, 0.0), (r, h)], segments, smooth=smooth).translate(cx, cy, z0), material, name)
        if frame:
            n = max(6, int(2 * math.pi * r / 9.0))
            pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
            for (x, y) in pts:
                self.post(x, y, z0, z0 + h)
            for z in (z0 + STICK / 2.0, z0 + h - STICK / 2.0) + ((z0 + h / 2.0,) if h > 30 else ()):
                for k in range(n):
                    (xa, ya), (xb, yb) = pts[k], pts[(k + 1) % n]
                    self.stick((xa, ya, z), (xb, yb, z), w=1.4)
        return Block(cx - r, cx + r, cy - r, cy + r, h, z0)

    def cone(self, cx, cy, r, z0, rise, material, segments=16, over=2.0, tip=None, frame=True, name='roof',
             smooth=True):
        prof = [(r + over, -over * rise / r), (0.0, rise)]
        self.model.add(M.lathe(prof, segments, smooth=smooth).translate(cx, cy, z0), material, name)
        if tip:
            self.model.add(M.sphere(1.6, 10).translate(cx, cy, z0 + rise - 0.8), tip, name + '_tip')
        if frame:
            for k in range(6):
                a = 2 * math.pi * (k + 0.5) / 6
                self.stick((cx + r * math.cos(a), cy + r * math.sin(a), z0), (cx, cy, z0 + rise), w=1.4)

    def battlements(self, blk, material, h=3.6, size=3.6, gap=3.2, sides=('front', 'left', 'right', 'back'),
                    name='merlon'):
        """Merlons along the top edges of a block."""
        z = blk.top
        for side in sides:
            if side in ('front', 'back'):
                y = blk.y1 - size / 2.0 if side == 'front' else blk.y0 + size / 2.0
                for x in _spread(blk.x0 + size / 2.0, blk.x1 - size / 2.0, size + gap):
                    self.model.add(M.box(size, size, h, bevel=0.4).translate(x, y, z), material, name)
            else:
                x = blk.x0 + size / 2.0 if side == 'left' else blk.x1 - size / 2.0
                for y in _spread(blk.y0 + size / 2.0, blk.y1 - size / 2.0, size + gap):
                    self.model.add(M.box(size, size, h, bevel=0.4).translate(x, y, z), material, name)

    def round_battlements(self, cx, cy, r, z, material, n=8, h=3.4, size=3.4, name='merlon'):
        for k in range(n):
            a = 2 * math.pi * (k + 0.5) / n
            b = M.box(size, size * 0.9, h, bevel=0.4).rotate('z', math.degrees(a))
            self.model.add(b.translate(cx + (r - size * 0.45) * math.cos(a), cy + (r - size * 0.45) * math.sin(a), z),
                           material, name)

    # Wall details ------------------------------------------------------------------------------------------------

    def window(self, blk, side, at, z, w=5.0, h=6.0, frame_mat='cream', shutters=None, cross=True, arch=False):
        """Painted window: frame, dark pane, optional cross bars and shutters (in the group colour)."""
        z += blk.z0
        fr = _panel(w + 1.6, h + 1.6, 0.7, arch)
        self.model.add(on_face(fr, blk, side, at, z - 0.8, 0.0), frame_mat, 'window_frame')
        self.model.add(on_face(_panel(w, h, 0.6, arch), blk, side, at, z, 0.45), GLASS, 'window', edge=False)
        if cross and w >= 4.5:
            self.model.add(on_face(M.box(0.7, 0.5, h), blk, side, at, z, 0.85), frame_mat, 'window_bar', edge=False)
            self.model.add(on_face(M.box(w, 0.5, 0.7).translate(0, 0, h * 0.5 - 0.35), blk, side, at, z, 0.85),
                           frame_mat, 'window_bar', edge=False)
        if shutters:
            for s in (-1.0, 1.0):
                sh = M.box(w * 0.55, 0.6, h + 1.2, bevel=0.2)
                self.model.add(on_face(sh, blk, side, at + s * (w / 2.0 + 0.8 + w * 0.275), z - 0.6, 0.3), shutters,
                               'shutter')

    def timber(self, blk, sides=('front', 'left'), material='nut', w=1.3, rail=0.5, braces=True):
        """Half-timbering (Fachwerk) painted onto block faces: corner posts, a rail and diagonal braces."""
        for side in sides:
            origin, normal, u = blk.face(side)
            span = (blk.x1 - blk.x0) if side in ('front', 'back') else (blk.y1 - blk.y0)
            c = blk.cx if side in ('front', 'back') else blk.cy
            top = blk.h
            for s in (-1.0, 1.0):
                self.model.add(on_face(M.box(w, 0.5, top), blk, side, c + s * (span / 2.0 - w / 2.0), blk.z0, 0.2),
                               material, 'timber', edge=False)
            for z in (rail * top, top - w):
                self.model.add(on_face(M.box(span, 0.5, w), blk, side, c, blk.z0 + z - w / 2.0, 0.2), material,
                               'timber', edge=False)
            if braces:
                ln = math.hypot(span * 0.22, rail * top)
                ang = math.degrees(math.atan2(rail * top, span * 0.22))
                for s in (-1.0, 1.0):
                    br = M.box(ln, 0.5, w).translate(0, 0, -w / 2.0).rotate('y', s * ang)
                    at = c + s * (span / 2.0 - w - span * 0.11)
                    self.model.add(on_face(br, blk, side, at, blk.z0 + rail * top / 2.0, 0.2), material, 'timber',
                                   edge=False)

    def emblem(self, blk, side, at, z, model):
        """A sign or emblem built facing +y (standing on its z = 0) on a block face."""
        for p in model.parts:
            self.model.add(on_face(p.mesh, blk, side, at, blk.z0 + z, 0.3), p.material, p.name, edge=p.edge,
                           thin=p.thin)

    def round_window(self, blk, side, at, z, r=2.4, frame_mat='cream'):
        z += blk.z0
        disc = M.cylinder(r + 0.9, 0.7, 14).rotate('x', -90).translate(0, 0.7, r + 0.9)
        self.model.add(on_face(disc, blk, side, at, z - 0.9), frame_mat, 'window_frame')
        pane = M.cylinder(r, 0.6, 14).rotate('x', -90).translate(0, 0.6, r)
        self.model.add(on_face(pane, blk, side, at, z, 0.45), GLASS, 'window', edge=False)

    def door(self, blk, w=8.0, h=13.0, leaf='nut', frame_mat='cream', arch=True, side='front', at=None, step=True):
        """The entrance on a block face; on the front the door centre is the door point (house x = 0). Also builds
        the open door (self.door_model): the dark opening and the leaf swung outwards."""
        z = blk.z0
        if at is None:
            at = self.door_at[0] if side == 'front' else 0.0
        if side == 'front' and abs(blk.y1 - self.door_at[1]) > 0.01:
            raise ValueError('door: front wall at y %.1f, door point at %.1f' % (blk.y1, self.door_at[1]))
        self.model.add(on_face(_panel(w + 2.4, h + 1.4, 0.8, arch), blk, side, at, z - 0.2), frame_mat, 'door_frame')
        self.model.add(on_face(_panel(w, h, 0.7, arch), blk, side, at, z, 0.5), leaf, 'door', edge=False)
        knob = M.sphere(0.6, 6).translate(w * 0.28, 1.0, h * 0.45)
        self.model.add(on_face(knob, blk, side, at, z, 0.6), 'gold_metal', 'knob', edge=False)
        if step:
            self.model.add(on_face(M.box(w + 3.0, 2.6, z, bevel=0.3), blk, side, at, 0.0, 1.0), 'stone', 'step',
                           shadow=False, edge=False)
        # open door: the dark opening a little in front of the leaf, the leaf turned outwards on its left hinge
        self.door_model.add(on_face(_panel(w, h, 0.4, arch), blk, side, at, z, 1.3), OPENING, 'opening')
        hinge = M.box(w, 0.7, h if not arch else h - w * 0.25, bevel=0.15).translate(w / 2.0, 0.35, 0)
        hinge = hinge.rotate('z', 100.0).translate(-w / 2.0, 0.0, 0.0)
        self.door_model.add(on_face(hinge, blk, side, at, z, 1.2), leaf, 'leaf')

    def gate(self, blk, w, h, leaf='nut', frame_mat='cream', side='front', at=None):
        """A wide double door (barns); open: both leaves swung outwards."""
        z = blk.z0
        if at is None:
            at = self.door_at[0] if side == 'front' else 0.0
        self.model.add(on_face(_panel(w + 2.4, h + 1.4, 0.8, False), blk, side, at, z - 0.2), frame_mat, 'door_frame')
        for s in (-1.0, 1.0):
            self.model.add(on_face(M.box(w / 2.0 - 0.3, 0.7, h).translate(s * w / 4.0, 0.35, 0), blk, side, at, z,
                                   0.5), leaf, 'door', edge=False)
            # diagonal board on each leaf
            self.model.add(on_face(M.box(0.8, 0.4, h * 1.05).rotate('y', s * 28.0).translate(s * w / 4.0, 0.9, h * 0.0),
                                   blk, side, at, z + 0.5, 0.5), frame_mat, 'door_brace', edge=False)
        self.door_model.add(on_face(_panel(w, h, 0.4, False), blk, side, at, z, 1.3), OPENING, 'opening')
        for s in (-1.0, 1.0):
            leaf_m = M.box(w / 2.0, 0.7, h, bevel=0.15).translate(-s * w / 4.0, 0.35, 0).rotate('z', s * 100.0)
            self.door_model.add(on_face(leaf_m.translate(s * w / 2.0, 0, 0), blk, side, at, z, 1.2), leaf, 'leaf')

    def opening(self, blk, side, at, z, w, h, arch=True, door=False):
        """A permanently open dark opening (tunnels, gate arches); door: also the image of the open door."""
        self.model.add(on_face(_panel(w, h, 0.5, arch), blk, side, at, z + blk.z0, 0.3), OPENING, 'opening',
                       edge=False)
        if door:
            self.door_model.add(on_face(_panel(w, h, 0.4, arch), blk, side, at, z + blk.z0, 0.9), OPENING, 'opening')

    def chimney_at(self, sx, sy, top, material='stone', w=4.2, cap='nut', base_z=0.0):
        """Chimney with its top centre at height `top`, drawn at the screen offset (sx, sy)."""
        x, y = house_point(sx, sy, top)
        self.model.add(M.box(w, w, top - base_z, bevel=0.4).translate(x, y, base_z), material, 'chimney')
        self.model.add(M.box(w + 1.4, w + 1.4, 1.3, bevel=0.3).translate(x, y, top - 1.3), cap, 'chimney_cap')
        return (x, y)

    def pole_at(self, sx, sy, top, material='nut', r=0.55, knob='yellow', base_z=0.0, frame=False):
        """Flag pole whose top is drawn at the screen offset (sx, sy) (troop flags: TROOPS_FLAG_OFFSET); returns its
        house position. The game draws up to four pennants from (sx, sy - 3) downwards on its right side."""
        x, y = house_point(sx, sy, top)
        self.add(M.tube((x, y, base_z), (x, y, top + 1.0), r, 6), material, 'pole', thin=True, frame=frame)
        if knob:
            self.model.add(M.sphere(1.0, 8).translate(x, y, top + 0.6), knob, 'pole_knob')
        return (x, y)

    # Output ------------------------------------------------------------------------------------------------------

    def placed(self, which='model'):
        m = {'model': self.model, 'frame': self.frame, 'door': self.door_model}[which]
        return m.rotate('z', TURN)


# Helpers -------------------------------------------------------------------------------------------------------------


def _spread(a, b, spacing):
    """Points from a to b (both included) at most `spacing` apart."""
    n = max(1, int(math.ceil((b - a) / spacing)))
    return [a + (b - a) * k / n for k in range(n + 1)]


def _pt(axis, across, along, z):
    """Point from (across, along, z) coordinates of a roof with its ridge along `axis`."""
    return (across, along, z) if axis == 'y' else (along, across, z)


def _at(mesh, axis, c_across, c_along, z):
    return mesh.translate(c_across, c_along, z) if axis == 'y' else mesh.translate(c_along, c_across, z)


def _panel(w, h, depth, arch=False):
    """A flat panel w * h facing +y (depth along y, from y = 0 outwards), standing on z = 0; arch rounds the top."""
    if not arch:
        return M.box(w, depth, h, bevel=min(0.25, depth * 0.3)).translate(0, depth / 2.0, 0)
    r = w / 2.0
    hs = max(0.0, h - r)
    pts = [(-r, 0.0), (r, 0.0), (r, hs)]
    for k in range(1, 8):
        a = math.pi * k / 8
        pts.append((r * math.cos(a), hs + r * math.sin(a)))
    pts.append((-r, hs))
    # extrude in (x, y) then stand it up: y -> z
    m = M.extrude(pts, depth)
    return m.rotate('x', 90).translate(0, depth, 0)
