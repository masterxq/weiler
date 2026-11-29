# SPDX-License-Identifier: GPL-2.0-or-later
"""Walking figures: JOBS.BOB, CARRIER.BOB and the walking shadows (MAP_0_Z 900-947).

How the game composes a walking figure (Loader::fillCaches, glArchivItem_Bob::draw): BOB body (fat, direction,
step) shared by all jobs, then the overlay of the bob id linked for (bob id, step, fat, direction), then the shadow
900 + 8 * direction + step. Here:

    JOBS body      the lower piece of the two-piece figure (player coloured skirt, foot ring), per step hopping
                   (moved up by whole pixels), crouching (1 px lower) and rocking to the side
    JOBS overlay   everything else of the job's figure (coat, arms, head, hat, tool, a ware on the head), rendered
                   from the full model with the skirt only hiding what lies behind it (render.sprite keep=...)
    CARRIER body   the complete porter (JOBS body + porter overlay)
    CARRIER overlay  the ware on the porter's head

An overlay is rendered once per swing variant (puppet.WALK: -1, 0, +1) and follows the hop of the body by its anchor
(ny), so the 8 steps share three pictures; identical rows are stored once in the BOB file (each direction block holds
at most 65535 bytes). The y offsets of the links stay 0: the game applies them with different signs in its two
drawing paths (glSmartBitmap: down, glArchivItem_Bob::draw: up).
"""

import os

from freedata import bmpio, iso, mesh as M, palette, puppet as P, render
from freedata.sprite import Sprite

from ..icons import people, wares as W
from . import looks as L

T = palette.TRANSPARENT
WIDTH, NX = 32, 16
LIGHT = iso.LIGHT_SYMMETRIC
SWINGS = (-1, 0, 1)
#: Largest horizontal size (world units) and height of a ware carried on the head
CARRY_SIZE = 11.0
CARRY_HEIGHT = 9.0
CARRY_SCALE_MAX = 0.95
#: Parts that do not count for the height of the head (where a ware rests)
_NOT_HEAD = ('arm_l', 'arm_r', 'hand_l', 'hand_r')


# Models ---------------------------------------------------------------------------------------------------------------


def _src(d):
    return iso.MIRROR.get(d, d)


_CARRIED = {}


def carried(gt):
    """Ware model as carried on the head: turned to the camera as its icon (wares.icon), scaled to the carry size,
    centred on the vertical axis, standing on z = 0 (world orientation)."""
    if gt in _CARRIED:
        return _CARRIED[gt]
    m = W.icon(gt)
    lo, hi = m.bounds()
    ext = max(hi[0] - lo[0], hi[1] - lo[1])
    s = min(CARRY_SCALE_MAX, CARRY_SIZE / ext, CARRY_HEIGHT / max(hi[2] - lo[2], 1e-6))
    m = m.translate(-(lo[0] + hi[0]) / 2.0, -(lo[1] + hi[1]) / 2.0, -lo[2]).scale(s)
    _CARRIED[gt] = m
    return m


_HEAD = {}


def head_height(w, yaw):
    """Height of the top of the head with hat (body space, standing still): where a carried ware rests."""
    key = (repr(w.look), getattr(w.head, '__qualname__', None), yaw)
    if key not in _HEAD:
        _HEAD[key] = _head_height(w, yaw)
    return _HEAD[key]


def _head_height(w, yaw):
    m = P.figure(w.look, P.Pose(head_yaw=yaw))
    if w.head:
        m.extend(w.head(w.look).rotate('z', yaw))
    return max(float(p.mesh.v[:, 2].max()) for p in m.parts if p.name not in _NOT_HEAD and len(p.mesh))


def model(w, swing, d, ware=True):
    """Full model of a walker in a swing variant, turned to the rendered direction d (no hop). ware=False leaves the
    carried ware out, ware='only' gives just the ware (CARRIER overlays)."""
    yaw = P.facing_yaw(d)
    pose = P.walk_pose(swing, P.Pose(arm_l=w.arm_l, arm_r=w.arm_r, head_yaw=yaw), w.free)
    m = M.Model()
    if ware != 'only':
        m = P.figure(w.look, pose)
        if w.plume_rank is not None:
            m = people._bigger_plume(m, w.plume_rank)
        if w.items:
            m.extend(P.posed(w.items(w.look, pose.arm_l, pose.arm_r), pose))
        if w.head:
            m.extend(P.posed(w.head(w.look).rotate('z', yaw), pose))
    if w.carry is not None and ware:
        top = head_height(w, yaw) - 0.3
        ware_body = carried(w.carry).rotate('z', -iso.DIR_YAW[d]).translate(0, 0, top)
        m.extend(P.posed(ware_body, pose))
    return m.turn(iso.DIR_YAW[d])


def lower(fat, swing, d, squash=False):
    """The shared lower piece (JOBS body) in a swing variant, squashed by one pixel when crouching."""
    look = L.walker_look(L.PORTER_COAT, fat=fat)
    m = P.figure(look, P.Pose())
    m = M.Model([p for p in m.parts if p.name in P.LOWER_PARTS])
    if squash:
        top = look.skirt_top * look.height
        m = m.scale(1.0, 1.0, 1.0 - P.px_to_units(1) / top)
    return P.posed(m, P.walk_pose(swing)).turn(iso.DIR_YAW[d])


# Sprites --------------------------------------------------------------------------------------------------------------


def lifted(sp, dy):
    """The sprite moved up by dy pixels (down if negative)."""
    return Sprite(sp.pixels, sp.nx, sp.ny + dy, sp.kind)


def on_canvas(sp, what=''):
    """A BOB image: 32 px wide, anchor x 16, trimmed in height (nothing may be cut)."""
    s = sp.trimmed()
    if s.nx > NX or s.width - s.nx > WIDTH - NX:
        raise ValueError('%s: %dx%d anchor %d does not fit into the 32 px BOB width' % (what, s.width, s.height, s.nx))
    if s.ny < 0 or s.ny > 255 or s.height > 255:
        raise ValueError('%s: anchor y %d / height %d out of range' % (what, s.ny, s.height))
    return s.placed(WIDTH, s.height, NX, s.ny)


class Renderer:
    """Renders the sprites of the walking figures with caches (mirrored directions from the rendered ones)."""

    def __init__(self):
        self._lower = {}
        self._over = {}

    def _rendered(self, cache, key, d, build):
        src = _src(d)
        k = key + (src,)
        if k not in cache:
            cache[k] = build(src)
        sp = cache[k]
        return sp.mirrored() if d != src else sp

    def body(self, fat, d, step):
        """JOBS body of (fat, direction, step), hop applied."""
        st = P.WALK[step]
        sp = self._rendered(self._lower, (fat, st.swing, bool(st.squash)), d,
                            lambda s: render.sprite(lower(fat, st.swing, s, bool(st.squash)), light=LIGHT))
        return lifted(sp, st.hop)

    def overlay(self, key, w, d, step, part='upper'):
        """Overlay of a walker for (direction, step): part 'upper' (everything above the skirt) or 'ware' (only the
        carried ware). key identifies the walker in the cache."""
        st = P.WALK[step]

        def build(s):
            if part == 'ware':
                return render.sprite(model(w, st.swing, s, ware='only'), light=LIGHT)
            m = model(w, st.swing, s)
            keep = {p.name for p in m.parts} - set(P.LOWER_PARTS)
            return render.sprite(m, light=LIGHT, keep=keep)
        sp = self._rendered(self._over, (key, part, st.swing), d, build)
        return lifted(sp, st.hop - st.squash)


def shadow(d, step):
    """Walking shadow (MAP_0_Z 900 + 8 * d + step): the porter hopping, from the (mirrored) model."""
    st = P.WALK[step]
    w = L.porter(False)
    src = _src(d)
    m = model(w, st.swing, src).translate(0, 0, P.px_to_units(st.hop))
    if d != src:
        m = m.mirror_x()
    return render.shadow(m)


# BOB files ------------------------------------------------------------------------------------------------------------


class BobWriter:
    """Collects bodies, overlays (deduplicated by picture and anchor) and links of a BOB folder."""

    def __init__(self, ids):
        self.ids = ids
        self.bodies = {}
        self.overlays = []
        self._index = {}
        self.links = [None] * (ids * 96)

    def body(self, fat, d, step, sp):
        self.bodies[(fat, d, step)] = on_canvas(sp, 'body f%d d%d s%d' % (fat, d, step))

    def overlay(self, sp, what=''):
        c = on_canvas(sp, what)
        key = (c.pixels.tobytes(), c.pixels.shape, c.ny)
        if key not in self._index:
            self._index[key] = len(self.overlays)
            self.overlays.append(c)
        return self._index[key]

    def link(self, bob_id, step, fat, d, overlay):
        self.links[((bob_id * 8 + step) * 2 + int(fat)) * 6 + d] = overlay

    def write(self, folder):
        missing = [i for i, o in enumerate(self.links) if o is None]
        if missing or len(self.bodies) != 96:
            raise ValueError('BOB incomplete: %d bodies, links missing from sprite %s' %
                             (len(self.bodies), missing[:1]))
        for (fat, d, step), sp in sorted(self.bodies.items()):
            bmpio.write_bmp(os.path.join(folder, 'body', 'f%d_d%d_s%d.ny%d.bmp' % (fat, d, step, sp.ny)),
                            sp.pixels)
        for n, sp in enumerate(self.overlays):
            bmpio.write_bmp(os.path.join(folder, 'overlay', '%04d.ny%d.bmp' % (n, sp.ny)), sp.pixels)
        lines = ['%d\t%d' % (i, o) for i, o in enumerate(self.links)]
        bmpio.write_file(os.path.join(folder, 'links.txt'), ('\n'.join(lines) + '\n').encode())

    def block_sizes(self):
        """Bytes of the body block and of the six overlay blocks (rows stored once per block, as the packer does)."""
        def size(sprites):
            rows = set()
            for sp in sprites:
                for r in sp.pixels:
                    rows.add(encode_row(r))
            return sum(len(r) for r in rows)
        first = {}
        for i, o in enumerate(self.links):
            first.setdefault(o, i % 6)
        per_dir = [[] for _ in range(6)]
        for o, d in first.items():
            per_dir[d].append(self.overlays[o])
        return size(self.bodies.values()), [size(s) for s in per_dir]


def encode_row(row):
    """Row of a player bitmap in the BOB/LST encoding (src/tools/datatool/BobWriter.cpp encodePlayerRow)."""
    out = bytearray()
    x, w = 0, len(row)
    while x < w:
        c = int(row[x])
        n = 1
        while x + n < w and n < 63 and row[x + n] == c:
            n += 1
        if c in palette.PLAYER:
            out += bytes((0x80 + n, c - palette.PLAYER[0]))
        elif c == T:
            out.append(n)
        else:
            out += bytes((0xC0 + n, c))
        x += n
    return bytes(out)


def jobs_bob(folder):
    """JOBS.BOB: shared bodies, the overlays of every drawn bob id, links for all 93 ids."""
    r = Renderer()
    bob = BobWriter(L.JOBS_IDS)
    for fat in (False, True):
        for d in range(6):
            for step in range(8):
                bob.body(fat, d, step, r.body(fat, d, step))
    drawn = {}
    for bob_id, fats in L.drawn_ids():
        for fat in fats:
            w = L.walker(bob_id, fat)
            for d in range(6):
                for step in range(8):
                    drawn[(bob_id, fat, d, step)] = bob.overlay(r.overlay((bob_id, fat), w, d, step),
                                                                'jobs id %d d%d' % (bob_id, d))
        if len(fats) == 1:
            # the other fatness is never drawn for this id: link it to the same pictures
            for d in range(6):
                for step in range(8):
                    drawn[(bob_id, not fats[0], d, step)] = drawn[(bob_id, fats[0], d, step)]
    for bob_id in range(L.JOBS_IDS):
        src = L.link_source(bob_id)
        for fat in (False, True):
            for d in range(6):
                for step in range(8):
                    bob.link(bob_id, step, fat, d, drawn[(src, fat, d, step)])
    bob.write(folder)
    return bob


def carrier_bob(folder):
    """CARRIER.BOB: the whole porter as body, the ware on his head as overlay (bob id = GoodType)."""
    r = Renderer()
    bob = BobWriter(L.CARRIER_IDS)
    for fat in (False, True):
        porter = L.porter(fat)
        for d in range(6):
            for step in range(8):
                body = r.overlay(('porter', fat), porter, d, step).over(r.body(fat, d, step))
                bob.body(fat, d, step, body)
    for gt in range(L.CARRIER_IDS):
        for fat in (False, True):
            w = L.Walker(L.porter(fat).look, carry=gt, fat=fat)
            # the fat porter's head is as high as the thin one's: the same pictures
            key = ('ware', gt, fat if head_height(w, 0.0) != head_height(L.porter(False), 0.0) else False)
            for d in range(6):
                for step in range(8):
                    o = bob.overlay(r.overlay(key, w, d, step, part='ware'), 'ware %d d%d' % (gt, d))
                    bob.link(gt, step, fat, d, o)
    bob.write(folder)
    return bob
