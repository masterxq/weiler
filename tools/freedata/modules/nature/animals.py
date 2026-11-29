# SPDX-License-Identifier: GPL-2.0-or-later
"""Wild animals of Spandorf: wooden pull-along toys ("Rolltiere") on a little board with four wheels.

MAP_0_Z (gameData/AnimalConsts.h, role group "animal"): walking frames walking_id + steps * imgDir + frame
(imgDir 0 E, 1 SE, 2 SW, 3 W, 4 NW, 5 NE), a dead image (the toy tipped over on its side) and shadows (per direction
or one for all, as the game reads them). Models face east; render.directions() renders E, SE, NE and mirrors the
others (light from the front, iso.LIGHT_SYMMETRIC). The anchor is the ground point under the middle of the toy and
stays there in every frame and direction: the walking cycle only rocks the toy and turns its wheels.

    polar bear   bulky cream bear on wheels (winter maps)
    rabbits      hopping toys without a board: white (cream) and grey, long ears, cotton tail
    fox          orange with a big bushy tail with a white tip, pointed ears and snout, on wheels
    stag         dark brown on wheels, tall neck and big light antlers
    roe deer     light brown, slimmer, no antlers, big ears, white rump
    duck         yellow bath duck with an orange bill, floating (no wheels)
    sheep        a cloud of cream wool balls with a black head, on wheels
"""

import math

from freedata import material as mat, mesh as M

BOARD = mat.get('birch').variant('board', lo=0.3, hi=0.95)
WHEEL = mat.get('red').variant('wheel', lo=0.05, hi=0.8)
HUB = mat.get('cream')

FUR_POLAR = mat.get('cream').variant('fur_polar', lo=0.0, hi=1.0, spec=0.15)
FUR_WHITE = mat.get('cream').variant('fur_white', lo=0.1, hi=1.0, spec=0.18)
FUR_GREY = mat.get('stone').variant('fur_grey', lo=0.35, hi=0.95, spec=0.18)
FUR_FOX = mat.get('orange').variant('fur_fox', lo=0.2, hi=0.85)
FUR_STAG = mat.get('nut').variant('fur_stag', lo=0.3, hi=1.0, spec=0.25)
FUR_DEER = mat.get('oak').variant('fur_deer', lo=0.35, hi=1.0, spec=0.25)
ANTLER = mat.get('birch').variant('antler', lo=0.45, hi=1.0)
DUCK = mat.get('yellow').variant('duck', lo=0.2, hi=1.0)
BILL = mat.get('orange').variant('bill', lo=0.3, hi=0.9)
WOOL = mat.get('cream').variant('wool', lo=0.05, hi=1.0, spec=0.05, ambient=0.3)
BLACK = 'black'


def _wheel(x, y, r, w, spin):
    """Wheel with its axis along y at (x, y), standing on the ground; spin turns the hub dot (degrees)."""
    m = M.Model()
    m.add(M.cylinder(r, w, 12).translate(0, 0, -w / 2).rotate('x', 90).translate(x, y, r), WHEEL, 'wheel',
          edge=False)
    a = math.radians(spin)
    s = 1.0 if y > 0 else -1.0
    hx, hz = x + 0.45 * r * math.cos(a), r + 0.45 * r * math.sin(a)
    m.add(M.sphere(0.32 * r, 6).translate(0, 0, -0.32 * r).translate(hx, y + s * (w / 2 + 0.05), hz), HUB, 'hub',
          edge=False, thin=True, shadow=False)
    return m


def _cart(length, width, wheel_r, spin):
    """Board on four wheels; returns (model, height of the board top)."""
    m = M.Model()
    for x in (-length * 0.36, length * 0.36):
        for y in (-width / 2 - 0.4, width / 2 + 0.4):
            m.extend(_wheel(x, y, wheel_r, 0.8, spin + (90.0 if x > 0 else 0.0)))
    top = wheel_r * 1.15 + 0.8
    m.add(M.box(length, width, 0.8, bevel=0.25).translate(0, 0, wheel_r * 1.15), BOARD, 'board')
    return m, top


def _legs(m, material, xs, ys, z0, z1, r):
    for x in xs:
        for y in ys:
            m.add(M.cylinder(r, z1 - z0, 8).translate(x, y, z0), material, 'leg', edge=False)


# Species models (facing east, standing; pose = (rock degrees, wheel spin degrees, head nod)) ----------------------


def polar_bear(rock=0.0, spin=0.0, nod=0.0):
    m, top = _cart(15.0, 6.4, 1.5, spin)
    body = M.Model()
    _legs(body, FUR_POLAR, (-5.0, 4.8), (-2.0, 2.0), top, top + 2.6, 1.6)
    body.add(M.ellipsoid(8.6, 4.2, 4.0, 16).translate(0, 0, top + 1.6), FUR_POLAR, 'body')
    head = M.Model()
    head.add(M.sphere(2.9, 12).translate(8.6, 0, top + 4.8), FUR_POLAR, 'head')
    head.add(M.ellipsoid(1.8, 1.4, 1.2, 10).translate(11.0, 0, top + 6.0), FUR_POLAR, 'snout')
    head.add(M.sphere(0.65, 6).translate(12.6, 0, top + 6.6), BLACK, 'nose', thin=True, edge=False)
    for s in (-1.0, 1.0):
        head.add(M.sphere(0.9, 6).translate(7.8, s * 1.9, top + 9.6), FUR_POLAR, 'ear', edge=False)
    body.extend(head.rotate('y', nod, (7.0, 0, top + 5.0)))
    body.add(M.sphere(1.1, 6).translate(-8.4, 0, top + 4.6), FUR_POLAR, 'tail', edge=False)
    m.extend(body.rotate('y', rock, (0, 0, top)))
    return m


def rabbit(fur, hop=0.0, stretch=0.0, ears=0.0):
    """Hopping toy rabbit: hop lifts it, stretch makes it longer in the air, ears tilts the ears back."""
    m = M.Model()
    z = hop
    m.add(M.ellipsoid(3.4 + stretch, 2.2, 2.4, 12).translate(0, 0, z), fur, 'body')
    m.add(M.sphere(1.8, 10).translate(3.2 + stretch, 0, z + 2.4), fur, 'head')
    for s in (-1.0, 1.0):
        ear = M.ellipsoid(0.55, 0.45, 2.3, 8).rotate('y', -18.0 - ears).translate(2.6 + stretch, s * 0.8, z + 5.2)
        m.add(ear, fur, 'ear', thin=True)
    m.add(M.sphere(0.95, 6).translate(-3.4 - stretch * 0.6, 0, z + 1.8), 'cream', 'tail', edge=False)
    m.add(M.sphere(0.4, 6).translate(4.95 + stretch, 0, z + 3.3), BLACK, 'nose', thin=True, edge=False)
    return m


def fox(rock=0.0, spin=0.0, wag=0.0):
    m, top = _cart(12.0, 4.6, 1.3, spin)
    body = M.Model()
    _legs(body, FUR_FOX.variant(lo=0.1, hi=0.6), (-4.0, 4.0), (-1.3, 1.3), top, top + 2.6, 0.9)
    body.add(M.ellipsoid(6.4, 2.5, 2.6, 14).translate(0, 0, top + 2.0), FUR_FOX, 'body')
    body.add(M.sphere(2.3, 12).translate(6.6, 0, top + 4.2), FUR_FOX, 'head')
    body.add(M.lathe([(1.3, 0.0), (0.0, 3.4)], 8).rotate('y', 90).translate(8.2, 0, top + 5.2), 'cream', 'snout')
    body.add(M.sphere(0.45, 6).translate(11.5, 0, top + 5.2), BLACK, 'nose', thin=True, edge=False)
    for s in (-1.0, 1.0):
        body.add(M.lathe([(0.9, 0.0), (0.0, 2.4)], 6).rotate('y', -10).translate(6.0, s * 1.2, top + 7.6),
                 FUR_FOX.variant(lo=0.05, hi=0.6), 'ear', edge=False)
    tail = M.Model()
    tail.add(M.ellipsoid(4.6, 1.9, 1.9, 12).rotate('y', 32.0).translate(-8.4, 0, top + 3.4), FUR_FOX, 'tail')
    tail.add(M.sphere(1.5, 8).translate(-12.2, 0, top + 4.6), 'cream', 'tailtip')
    body.extend(tail.rotate('z', wag, (-5.0, 0, 0)))
    m.extend(body.rotate('y', rock, (0, 0, top)))
    return m


def _deer_body(fur, length, top, antlers, nod):
    body = M.Model()
    _legs(body, fur, (-length * 0.33, length * 0.33), (-1.2, 1.2), top, top + 5.0, 0.8)
    body.add(M.ellipsoid(length * 0.5, 2.6, 2.8, 14).translate(0, 0, top + 3.8), fur, 'body')
    body.add(M.sphere(1.3, 8).translate(-length * 0.5, 0, top + 6.6), 'cream', 'rump', edge=False)
    neck_base = (length * 0.38, 0, top + 7.0)
    head_c = (length * 0.62, 0, top + 12.4)
    head = M.Model()
    head.add(M.tube(neck_base, head_c, 1.4, 8, r1=1.1), fur, 'neck')
    head.add(M.ellipsoid(2.4, 1.5, 1.5, 10).rotate('y', 25.0).translate(head_c[0] + 1.0, 0, head_c[2] - 1.4), fur,
             'head')
    head.add(M.sphere(0.5, 6).translate(head_c[0] + 3.2, 0, head_c[2] - 1.4), BLACK, 'nose', thin=True,
             edge=False)
    for s in (-1.0, 1.0):
        head.add(M.ellipsoid(0.5, 1.6, 0.9, 6).translate(head_c[0] - 0.6, s * 2.0, head_c[2] + 0.6), fur, 'ear',
                 edge=False)
        if antlers:
            base = (head_c[0] - 0.2, s * 0.9, head_c[2] + 1.2)
            tip = (head_c[0] - 2.4, s * 3.4, head_c[2] + 8.6)
            head.add(M.tube(base, tip, 0.55, 6, r1=0.4), ANTLER, 'antler', thin=True)
            for t, (dx, dy, dz) in ((0.35, (2.2, 0.6, 2.0)), (0.62, (-1.6, 1.2, 2.4)), (0.82, (1.4, 1.0, 2.4))):
                p = tuple(base[k] + t * (tip[k] - base[k]) for k in range(3))
                q = (p[0] + dx, p[1] + s * dy, p[2] + dz)
                head.add(M.tube(p, q, 0.42, 6, r1=0.3), ANTLER, 'tine', thin=True)
    body.extend(head.rotate('y', nod, neck_base))
    return body


def stag(rock=0.0, spin=0.0, nod=0.0):
    m, top = _cart(13.0, 4.6, 1.4, spin)
    m.extend(_deer_body(FUR_STAG, 12.0, top, True, nod).rotate('y', rock, (0, 0, top)))
    return m


def roe_deer(rock=0.0, spin=0.0, nod=0.0):
    m, top = _cart(11.0, 4.0, 1.3, spin)
    m.extend(_deer_body(FUR_DEER, 10.0, top, False, nod).scale(0.92).rotate('y', rock, (0, 0, top)))
    return m


def duck(bob=0.0):
    m = M.Model()
    m.add(M.lathe([(0.0, 0.0), (2.6, 0.3), (3.0, 1.4), (2.4, 2.8), (0.0, 3.0)], 12).scale(1.45, 1.0, 1.0)
          .translate(0, 0, bob), DUCK, 'body')
    m.add(M.lathe([(0.0, 0.0), (1.4, 1.2), (0.0, 1.8)], 8).rotate('y', -60).translate(-4.0, 0, 1.6 + bob), DUCK,
          'tail', edge=False)
    m.add(M.sphere(1.8, 10).translate(2.6, 0, 2.6 + bob), DUCK, 'head')
    m.add(M.ellipsoid(1.4, 0.8, 0.45, 8).translate(4.6, 0, 3.7 + bob), BILL, 'bill', edge=False)
    for s in (-1.0, 1.0):
        m.add(M.sphere(0.35, 6).translate(3.6, s * 1.1, 4.8 + bob), BLACK, 'eye', thin=True, edge=False,
              shadow=False)
    return m


def sheep(rock=0.0, spin=0.0, nod=0.0):
    m, top = _cart(11.0, 4.6, 1.3, spin)
    body = M.Model()
    _legs(body, BLACK, (-3.4, 3.4), (-1.2, 1.2), top, top + 2.6, 0.7)
    k = 0
    for x in (-3.6, 0.0, 3.6):
        for y in (-1.6, 1.6):
            body.add(M.sphere(2.7, 10).translate(x, y, top + 1.9 + 0.3 * (k % 2)), WOOL, 'wool%d' % k)
            k += 1
    for x in (-2.0, 2.0):
        body.add(M.sphere(2.7, 10).translate(x, 0, top + 4.0), WOOL, 'wool_top')
    head = M.Model()
    head.add(M.ellipsoid(2.2, 1.5, 1.6, 10).rotate('y', 20).translate(6.8, 0, top + 4.0), BLACK, 'head')
    for s in (-1.0, 1.0):
        head.add(M.ellipsoid(0.5, 1.2, 0.5, 6).translate(6.0, s * 1.9, top + 6.4), BLACK, 'ear', edge=False)
    body.extend(head.rotate('y', nod, (5.0, 0, top + 4.0)))
    m.extend(body.rotate('y', rock, (0, 0, top)))
    return m


# Animation ------------------------------------------------------------------------------------------------------------

def _rolling(build, steps, rock_amp=3.0, nod_amp=4.0):
    """Frame builders of a rolling toy: it rocks forth and back and nods while the wheels turn."""
    out = []
    for k in range(steps):
        ph = 2 * math.pi * k / steps
        out.append(lambda ph=ph: build(rock_amp * math.sin(ph), math.degrees(ph), nod_amp * math.sin(ph + 1.2)))
    return out


def _hopping(fur, steps):
    out = []
    for k in range(steps):
        ph = k / float(steps)
        up = math.sin(math.pi * ph)
        out.append(lambda up=up: rabbit(fur, hop=2.2 * up, stretch=0.9 * up, ears=12.0 * up))
    return out


#: species key -> (walking_id, shadow_id, dead_id, shadow_dead_id, steps, frame builders)
#: (ids as in ANIMALCONSTS; 0 = none)
SPECIES = {
    'polar_bear': (1600, 0, 1648, 1649, 8),
    'rabbit_white': (1700, 0, 1736, 1737, 6),
    'rabbit_grey': (1740, 0, 1776, 1777, 6),
    'fox': (1800, 1840, 1836, 0, 6),
    'stag': (1850, 1900, 1898, 0, 8),
    'roe_deer': (1910, 1960, 1958, 0, 8),
    'duck': (1970, 1976, 0, 0, 1),
    'sheep': (2060, 0, 2072, 2073, 2),
}


#: size of the toys (the fox would be larger than the other animals of its size class)
SCALE = {'fox': 0.85}


def frames(species):
    """List of model builders (no argument) for the walking frames of a species."""
    s = SCALE.get(species, 1.0)
    if s != 1.0:
        return [lambda b=b: b().scale(s) for b in _frames(species)]
    return _frames(species)


def _frames(species):
    steps = SPECIES[species][4]
    if species == 'polar_bear':
        return _rolling(polar_bear, steps, 2.5, 5.0)
    if species == 'rabbit_white':
        return _hopping(FUR_WHITE, steps)
    if species == 'rabbit_grey':
        return _hopping(FUR_GREY, steps)
    if species == 'fox':
        return [lambda ph=2 * math.pi * k / steps: fox(3.0 * math.sin(ph), math.degrees(ph), 14.0 * math.sin(ph))
                for k in range(steps)]
    if species == 'stag':
        return _rolling(stag, steps, 2.5, 5.0)
    if species == 'roe_deer':
        return _rolling(roe_deer, steps, 3.0, 6.0)
    if species == 'duck':
        return [lambda: duck()]
    if species == 'sheep':
        return [lambda: sheep(2.5, 0.0, -4.0), lambda: sheep(-2.5, 180.0, 4.0)]
    raise KeyError(species)


def standing(species):
    """Model of the standing animal (frame 0), facing east."""
    return frames(species)[0]()


def dead(species):
    """The toy tipped over onto its side (wheels to the north)."""
    m = standing(species).rotate('x', -90.0)
    lo, _ = m.bounds()
    return m.translate(0, 0, -lo[2]).rotate('z', 12.0)
