# SPDX-License-Identifier: GPL-2.0-or-later
"""Camera, light and shadow of the free game world: one fixed orthographic view that matches the map of the game.

World coordinates (units = screen pixels of the game at zoom 1):
    x  east  (screen right)
    y  south (towards the viewer, screen down)
    z  up
The origin (0, 0, 0) is the anchor of a sprite: the map node an object stands on (nx/ny of the bitmap).

**Projection.** The game draws map nodes TR_W = 56 px apart in a row and rows TR_H = 28 px apart, odd rows shifted by
half a node (gameData/MapConsts.h). The six neighbours of a node therefore lie at screen offsets (+-56, 0) and
(+-28, +-28). With GROUND_Y = TR_H / (TR_W * sqrt(3) / 2) = 0.577 these are exactly the corners of a regular hexagon
on the ground plane: the node grid is an equilateral triangle lattice and the camera looks down at
ELEVATION = asin(GROUND_Y) = 35.3 degrees. Heights are drawn at HEIGHT_Z = cos(ELEVATION) = 0.816 px per unit.
(HEIGHT_FACTOR = 5 is the screen offset per terrain height step; sprites never need it.)

    screen x = x
    screen y = y * GROUND_Y - z * HEIGHT_Z
    depth    = y * HEIGHT_Z + z * GROUND_Y        (larger = closer to the viewer)

**Shadow.** Derived from the structure inventory of the original (data/free/reference/inventory.json, boxes only):
a full grown tree (MAP_0_Z 200-207, box y -69..3) throws its shadow (350-357) to x -4..44, y -33..2; buildings
(ROM_Z 250+5t vs. 251+5t) and walking figures (bodies 12-16 px vs. shadows 900-947, x up to +11, y up to -8) agree:
shadows fall to the right and to the back (north east). A point drawn h px above its ground point throws its shadow
to the ground point + SHADOW_SHEAR * h = (+0.62 h, -0.46 h) on screen. In world terms the sun stands in the south
west at about 50 degrees elevation (SUN).

**Light.** Shading of objects that are never mirrored (buildings, trees, map objects) uses SUN, so lit faces and the
shadow agree. Sprites whose directions are produced by mirroring (figures, animals, PLAN 1.4: render E, SE, NE and
mirror W, SW, NW) use LIGHT_SYMMETRIC (from the front and above), so a mirrored image is lit the same way.

**Directions** (ImgDir of the game): 0 E, 1 SE, 2 SW, 3 W, 4 NW, 5 NE. DIR_YAW is the heading on the ground
(degrees, 0 = east, 90 = south). MIRROR maps a direction that is drawn by mirroring to the rendered source.
"""

import math

import numpy as np

TR_W = 56
TR_H = 28
HEIGHT_FACTOR = 5

GROUND_Y = TR_H / (TR_W * math.sqrt(3.0) / 2.0)
ELEVATION = math.asin(GROUND_Y)
HEIGHT_Z = math.cos(ELEVATION)

#: Unit vector from the scene towards the camera
VIEW = (0.0, HEIGHT_Z, GROUND_Y)

#: Screen offset of a shadow per screen pixel of height (see module doc)
SHADOW_SHEAR = (0.62, -0.46)


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def _sun():
    # ground displacement of the shadow of a point 1 unit high, then the opposite direction plus up
    gx = SHADOW_SHEAR[0] * HEIGHT_Z
    gy = SHADOW_SHEAR[1] * HEIGHT_Z / GROUND_Y
    return tuple(_unit((-gx, -gy, 1.0)))


#: Unit vector towards the sun (south west, about 50 degrees high); consistent with SHADOW_SHEAR
SUN = _sun()
#: Light for mirrored sprites: same height as the sun, from straight in front
LIGHT_SYMMETRIC = tuple(_unit((0.0, math.hypot(SUN[0], SUN[1]), SUN[2])))

# Directions
E, SE, SW, W, NW, NE = range(6)
DIR_NAMES = ('E', 'SE', 'SW', 'W', 'NW', 'NE')
DIR_YAW = (0.0, 60.0, 120.0, 180.0, 240.0, 300.0)
#: Directions drawn by mirroring -> rendered source direction
MIRROR = {W: E, SW: SE, NW: NE}
#: Directions that are rendered (the others are mirrored)
RENDERED = (E, SE, NE)

#: Screen offsets of the six neighbour nodes (ImgDir order); the flag of a building is at SE
NEIGHBOR_SCREEN = ((TR_W, 0), (TR_W // 2, TR_H), (-TR_W // 2, TR_H), (-TR_W, 0), (-TR_W // 2, -TR_H),
                   (TR_W // 2, -TR_H))


def ground(sx, sy):
    """World point (x, y, 0) on the ground that is drawn at the screen offset (sx, sy) from the anchor."""
    return (float(sx), float(sy) / GROUND_Y, 0.0)


def neighbor(direction):
    """World position of a neighbour node (on flat ground), e.g. neighbor(SE) = the flag of a building."""
    return ground(*NEIGHBOR_SCREEN[direction])


def heading(direction):
    """Unit vector (x, y) on the ground of an ImgDir direction."""
    a = math.radians(DIR_YAW[direction])
    return (math.cos(a), math.sin(a))


def project(points):
    """(N, 3) world points -> (N, 3) array of screen x, screen y, depth (see module doc)."""
    p = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    out = np.empty_like(p)
    out[:, 0] = p[:, 0]
    out[:, 1] = p[:, 1] * GROUND_Y - p[:, 2] * HEIGHT_Z
    out[:, 2] = p[:, 1] * HEIGHT_Z + p[:, 2] * GROUND_Y
    return out


def project_shadow(points):
    """(N, 3) world points -> (N, 2) screen positions of their shadows on flat ground (z = 0)."""
    p = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    h = np.maximum(p[:, 2], 0.0) * HEIGHT_Z
    out = np.empty((p.shape[0], 2))
    out[:, 0] = p[:, 0] + SHADOW_SHEAR[0] * h
    out[:, 1] = p[:, 1] * GROUND_Y + SHADOW_SHEAR[1] * h
    return out


def door_point(door_y):
    """World point of the door of a building whose figures vanish at screen y = door_y (DOOR_CONSTS of the game):
    the game puts the door on the line from the building node to its flag (SE neighbour), so x = y on screen."""
    return ground(door_y, door_y)
