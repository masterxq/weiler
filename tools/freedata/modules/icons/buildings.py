# SPDX-License-Identifier: GPL-2.0-or-later
"""Building icons (ROM_ICON.LST, index = BuildingType): miniatures of the real buildings of AP10.

The icon is the finished model of modules/buildings (houses.make(t).placed('model')) without its flat ground parts,
in the camera direction of the map and lit by the same sun, so the build ring shows exactly the house that will
stand there. What the game draws over a building as separate sprites is added to the miniature: the mill sails at
rest, the pennants of the military buildings and the main house (in red: the icons are 'rle', the interface draws
them without player colour), the pigs of the pigsty, the donkey heads of the donkey farm, the lantern fire of the
harbour, and for the sling tower the catapult of ROM_BOBS (modules/buildings/extras.catapult, AP13).
The heaps of the four shafts are drawn larger, they are the only difference between them.
"""

import numpy as np

from freedata import iso, mesh as M

from ..buildings import consts as C, extras, houses, kit
from . import common, people

#: Building types with an icon (ROM_ICON is occupied for these; the main house has none, the interface falls back to
#: its building image)
TYPES = tuple(t for t in C.TYPES if t != C.HQ)
#: Flat parts of the models that only make the icon smaller
GROUND_PARTS = ('plinth', 'ground', 'step', 'sleeper', 'rail')
PENNANT = 'red'
#: Enlargement of the resource heap of the shafts
HEAP_SCALE = 1.8
#: Distinctive features enlarged in the miniature (part names, factor, pivot): several huts share the gabled shape
#: and the roof colour of their group; the feature tells them apart at icon size
FEATURES = {C.WOODCUTTER: [(('log', 'log_end'), 1.5, 'foot')],
            C.QUARRY: [(('block',), 1.8, 'foot')],
            C.SAWMILL: [(('blade', 'hub'), 1.6, 'centre')],
            C.HUNTER: [(('skull', 'antler'), 1.6, 'centre')],
            C.FORESTER: [(('sapling', 'sapling_crown'), 1.3, 'foot')]}
#: Round signs on the walls (symbol of the trade) are enlarged in every miniature
EMBLEM = (('emblem_rim', 'emblem', 'symbol'), 1.5, 'centre')


def _at_screen(model, offset):
    """A sprite model whose anchor the game draws at a screen offset from the building node, moved there."""
    return model.translate(*iso.ground(*offset))


def _scaled_parts(model, names, f, pivot='foot'):
    """Parts with one of `names` scaled by f around the foot point of all of them (x/y centre, lowest z) or, with
    pivot='centre', around their centre (things on a wall)."""
    sel = [p for p in model.parts if p.name in names]
    if not sel:
        return model
    v = np.concatenate([p.mesh.v for p in sel])
    base = (v.min(axis=0) + v.max(axis=0)) / 2
    if pivot == 'foot':
        base[2] = v[:, 2].min()
    out = M.Model()
    for p in model.parts:
        if p.name in names:
            mesh = p.mesh.translate(*(-base)).scale(f).translate(*base)
            out.add(mesh, p.material, p.name, edge=True, shadow=p.shadow, thin=p.thin)
        else:
            out.parts.append(p)
    return out


def model(t):
    """Icon model of a building type (world coordinates of the map camera, anchor = building node)."""
    m = houses.make(t).placed('model').without(*GROUND_PARTS)
    if t == C.MILL:
        m.extend(extras.mill_sails(7))
    if t in C.TROOPS_FLAG:
        pennant = common.recolor(extras.troop_pennant(0), {'player': PENNANT})
        m.extend(_at_screen(pennant, C.TROOPS_FLAG[t]))
    if t == C.PIGFARM:
        # in the pen (the game draws its pigs over the building at PIG_POSITIONS; in the miniature they would stand
        # inside the barn)
        for (x, y, s, turn) in ((-26.0, 22.0, 1.3, 20.0), (-12.0, 30.0, 1.0, 200.0), (-30.0, 34.0, 0.8, 120.0)):
            m.extend(extras.pig(s, 0, 1).turn(turn).translate(x, y, 0.0).rotate('z', kit.TURN))
    if t == C.DONKEYBREEDER:
        for off in C.DONKEYS:
            m.extend(_at_screen(extras.donkey_head(0), off))
        # and a whole donkey in front of the stall row (the heads alone are tiny in the icon)
        fy = 2.0 * C.DOOR[C.DONKEYBREEDER]
        m.extend(people.small_donkey(1.2).turn(200.0).translate(16.0, fy + 30.0, 0.0).rotate('z', kit.TURN))
    if t == C.HARBOR:
        m.extend(extras.harbor_lantern(0))
    if t == C.CATAPULT:
        cx, cy = kit.house_point(*C.CATAPULT_ON_ROOF, houses.CATAPULT_PLATFORM)
        # the catapult of the work animations (ROM_BOBS 1776, AP13), a little bigger
        m.extend(extras.catapult('loaded').scale(1.5).turn(60.0 - kit.TURN).translate(cx, cy, houses.CATAPULT_PLATFORM)
                 .rotate('z', kit.TURN))
    if t in (C.GRANITE_MINE, C.COAL_MINE, C.IRON_MINE, C.GOLD_MINE):
        m = _scaled_parts(m, ('heap',), HEAP_SCALE)
    for names, f, pivot in FEATURES.get(t, []) + [EMBLEM]:
        m = _scaled_parts(m, names, f, pivot)
    return m


def icon(t):
    return common.ui_icon(model(t), common.BUILDING_ICON_SIZE)
