"""Benches and street lamps. Every joint is a peg in a socket with the chosen clearance on each side."""
from __future__ import annotations

import math

import cadquery as cq

from ..castle.services import LED_BODY
from .shapes import END, LEAD, beam, beveled, block, flat_ring, joined, peg_tube, revolve
from .solids import part, ring_solid, rod

WOOD, IRON, STONE, GLASS = '#a9763f', '#2f3a3d', '#b3a996', '#ffe9a8'
WALL = 1.2                         # least plastic around a socket or a channel, mm
SCREW = 2.                         # wall lamp: M2 screws


# ---------------------------------------------------------------- benches
class BenchSizes:
    def __init__(self, b, ratio):
        self.style = b.style
        self.length = max(18., b.length or 1550 * ratio)
        self.depth = max(8., 460 * ratio)
        self.slat = max(1.2, 42 * ratio)                       # thickness of the slats
        self.batten = max(2.8, 60 * ratio)                     # beams under the seat, that hold the sockets
        self.top = max(self.batten + self.slat + 4.2, 450 * ratio)
        self.back = max(self.top + 7., 830 * ratio)
        self.leg = max(2.2, 60 * ratio)                        # thickness of a leg along the bench
        self.width, self.height = self.length, self.back if b.style == 'slats' else self.top


def bench(b, ratio, c):
    """Seat (one piece) and two supports whose tongues enter the beams under it."""
    s = BenchSizes(b, ratio)
    return _stone_bench(s, c) if b.style == 'stone' else _slat_bench(s, c)


def _slat_bench(s, c):
    L, D, under = s.length / 2, s.depth, s.top - s.slat
    low = under - s.batten
    rib = s.leg + 2 * c + 2 * WALL                                 # wide enough for the socket and its walls
    backed = s.style == 'slats'
    n = max(3, round(D / (3.1 * s.slat)))
    gap = max(.8, .55 * s.slat)
    w = (D - (n - 1) * gap) / n
    adds = [block(-L, L, -D / 2 + i * (w + gap), -D / 2 + i * (w + gap) + w, under - .3, s.top) for i in range(n)]
    lean = math.tan(math.radians(9))
    y0, up = D / 2 - max(1.6, s.slat * 1.4), s.back
    ribs = []
    for x0 in (-L, L - rib):
        if backed:
            y1 = y0 + (up - under) * lean
            t = max(1.6, s.slat * 1.4)
            ribs.append(beam([(-D / 2, low), (D / 2, low), (D / 2 + .01, under), (y1 + t, up), (y1, up), (y0, under), (-D / 2, under)], x0, x0 + rib))
        else:
            ribs.append(block(x0, x0 + rib, -D / 2, D / 2, low, under))
    if backed:                                                     # slats of the back, in front of their ribs
        m = max(2, round((up - s.top) / (3.4 * s.slat)))
        first = s.top + 1.4 * gap
        h = (up - first - (m - 1) * gap) / m
        for i in range(m):
            z0, z1 = first + i * (h + gap), first + i * (h + gap) + h
            f = lambda z: y0 + (z - under) * lean
            adds.append(beam([(f(z0) - s.slat, z0), (f(z0) + .3, z0), (f(z1) + .3, z1), (f(z1) - s.slat, z1)], -L, L))
    # sockets: two in each beam, blind, open below
    tongue, half = min(D * .2, 9.), D / 2
    deep = s.batten - .8
    ys = (-half + 1.3 + c + tongue / 2, half - 1.3 - c - tongue / 2)
    holes = [block(x0 + rib / 2 - s.leg / 2 - c, x0 + rib / 2 + s.leg / 2 + c, y - tongue / 2 - c, y + tongue / 2 + c, low - 1, low + deep) for x0 in (-L, L - rib) for y in ys]
    seat = joined(ribs[0], ribs[1:] + adds, holes, 'seduta della panchina')
    x = L - rib / 2
    out = [part('Panchina · seduta', seat, WOOD, 'scenery_bench', print_frame=[0, 90, 0])]
    support = _support(s, ys, tongue, low, deep - END)
    for sx in (-x, x):
        out.append(part('Panchina · fianco', support, IRON, 'scenery_bench', (sx, 0, 0), print_frame=[0, 90, 0]))
    return out


def _support(s, ys, tongue, low, high):
    """Flat frame with two feet; it prints lying down, so the tongues are strong."""
    h, half, k = s.leg / 2, s.depth / 2, min(LEAD, .3 * high)
    bar = max(1.4, .3 * low)
    body = block(-h, h, -half, half, low - bar, low)
    adds = []
    for y in ys:
        a, b = y - tongue / 2, y + tongue / 2
        adds.append(beam([(a, low - .3), (b, low - .3), (b, low + high - k), (b - k, low + high), (a + k, low + high), (a, low + high - k)], -h, h))
    foot = max(2., .16 * s.depth)
    for g in (-1, 1):
        p = [(g * half, 0), (g * (half - foot), 0), (g * (half - 1.3 * foot), low - bar + .2), (g * half, low - bar + .2)]
        adds.append(beam(p if g < 0 else p[::-1], -h, h))
    return joined(body, adds, what='fianco della panchina')


def _stone_bench(s, c):
    L, D = s.length / 2, s.depth
    slab = max(3.2, .3 * s.top)
    low, r = s.top - slab, min(2.4, .16 * D)
    x, deep = L * .62, slab - 1.
    seat = joined(beveled(-L, L, -D / 2, D / 2, low, s.top, min(.5, .12 * slab)), (),
                  [cq.Solid.makeCylinder(r + c, deep + 1, cq.Vector(sx, 0, low - 1)) for sx in (-x, x)], 'seduta della panchina')
    w = max(2 * r + 1.6, .17 * s.length)
    foot = joined(beveled(-w / 2, w / 2, -.42 * D, .42 * D, 0, low, .25), [peg_tube(r, low - 1, low + deep - END)], what='piede della panchina')
    return [part('Panchina · seduta', seat, STONE, 'scenery_bench', print_frame=[180, 0, 0])] + [
        part('Panchina · piede', foot, STONE, 'scenery_bench', (sx, 0, 0)) for sx in (-x, x)]


# ---------------------------------------------------------------- lamps
class LampSizes:
    def __init__(self, l, ratio, c):
        self.style, self.led, self.c = l.style, 0 if l.led == 'none' else int(l.led), c
        n = 2 if l.style == 'double' else 1
        self.bore = {0: 0., 3: 2.2, 5: 2.6}[self.led] + (.8 if n == 2 and self.led else 0)       # wires of each LED
        body = LED_BODY[self.led] if self.led else (0., 0., 0.)
        self.led_hole, self.rim, self.led_long = body[0] + 2 * c if self.led else 0., body[2], body[1]
        # the rim of the LED passes through the socket of the head, the post then holds it in place
        self.r = max(42 * ratio, 1.5, self.bore / 2 + 1.1, (self.rim + .4) / 2 - c if self.led else 0.)
        self.socket = max(4., 1.7 * self.r)
        self.boss = self.r + c + WALL
        self.lantern = max(l.lantern / 2, 150 * ratio, self.boss + 1., self.led_hole / 2 + 2.6)  # to the flats, at the bottom of the glass
        self.high = max(420 * ratio, 2.1 * self.lantern, self.led_long + 2.4 if self.led else 0.)
        self.flare = 1.18                                                                          # the glass opens upwards
        self.cup = self.lantern + c + 1.                                                           # outer flats of the cup
        self.neck = self.socket + (1.6 if self.led else .8)                                       # from the foot of the head to its floor
        self.rise = max(self.cup - self.boss, 0.)                                                 # 45 degrees under the cup
        self.floor = max(self.neck + 1.2, self.rise + 1.)                                         # floor of the lantern from the foot of the head
        self.grip = 1.5                                                                            # glass in cup and in roof
        self.roof = max(1.2 * self.lantern, 230 * ratio)
        self.head = self.floor + self.high + self.roof + 1.
        self.base_r, self.base_h = max(170 * ratio, 2.6 * self.r, 5.), max(3.4 if self.bore else 1.6, 90 * ratio)
        self.arm = max(480 * ratio, self.cup * self.flare + 2.) if l.style != 'single' else 0.
        least = self.head + 2 * self.socket + self.base_h + 6 + (self.arm + 2 * self.socket if n == 2 else 0)
        self.height = max(l.height or 3100 * ratio, least)
        self.short = bool(l.height and l.height < least - .05)
        self.least = least
        if l.style == 'wall':
            self.arm = max(l.height or 700 * ratio, self.cup * self.flare + 3.)
        self.reach = max(self.base_r, self.arm + self.lantern * 1.45 if l.style == 'double' else self.lantern * 1.45)


def lamp(l, ratio, c):
    s = LampSizes(l, ratio, c)
    if l.style == 'wall':
        return _wall_lamp(s, c)
    foot = part('Lampione · base', _lamp_base(s, c), IRON, 'scenery_lamp')
    z0 = s.base_h + .6                                                 # the post stands on the floor of its socket
    if l.style == 'single':
        z1 = s.height - s.head
        out = [foot, part('Lampione · palo', _post(s, z0, z1 + s.socket - END), IRON, 'scenery_lamp')]
        return out + _lantern(s, c, 0., 0., z1)
    up = s.arm - .5 * s.boss                                           # the arms climb at 45 degrees
    z2 = s.height - s.head                                             # foot of the two heads
    z1 = z2 - up - 2 * s.r - s.socket                                # foot of the cross piece
    out = [foot, part('Lampione · palo', _post(s, z0, z1 + s.socket - END), IRON, 'scenery_lamp'),
           part('Lampione · bracci', _arms(s, c, up), IRON, 'scenery_lamp', (0, 0, z1))]
    for g in (-1, 1):
        out += _lantern(s, c, g * s.arm, 0., z2)
    return out


def _lamp_base(s, c):
    """Stepped foot with the socket of the post and a way out for the wires."""
    R, h, d = s.base_r, s.base_h, s.socket
    top = h + .6 + d
    b = min(s.boss + .4, R)
    body = revolve([(0, 0), (R, 0), (R, h * .6), (R - .5, h * .6 + .5), (max(b, .72 * R), h + .2), (b, h + min(1.2, .3 * d)), (b, top - .4), (b - .4, top), (0, top)])
    cuts = [_socket(s.r + c, h + .6, top)]
    if s.bore:
        cuts += [cq.Solid.makeCylinder(s.bore / 2, h + 2, cq.Vector(0, 0, -.5)), block(-s.bore / 2, s.bore / 2, 0, R + 1, -1, s.bore)]
    return joined(body, (), cuts, 'base del lampione')


def _socket(r, z0, z1):
    """Round hole opened at ``z1`` with a guiding chamfer."""
    k = min(LEAD, .8)
    return revolve([(0, z0), (r, z0), (r, z1 - k), (r + k, z1), (r + k, z1 + 1), (0, z1 + 1)])


def _post(s, z0, z1):
    """Plain tube: both ends are its pegs. Two rings where they do not enter a socket."""
    r, k = s.r, .16 * s.r + .25
    free0, free1 = z0 + s.socket + 1., z1 - s.socket - 1.
    ring = lambda z: [(r, z - 2 * k), (r + k, z - k), (r + k, z), (r, z + k)]
    out = [(r - LEAD, z0), (r, z0 + LEAD)]
    if free1 - free0 > 14 * k:
        for f in (.18, .3, .94):
            out += ring(free0 + f * (free1 - free0))
    out += [(r, z1 - LEAD), (r - LEAD, z1)]
    a = s.bore / 2
    return revolve([(a, z0)] + out + [(a, z1)])


def _arms(s, c, up):
    """Two arms at 45 degrees with upright ends, over the socket of the post."""
    r, d = s.r, s.socket
    z = d + 1.2 * r                                                      # where the arms start
    body = revolve([(0, 0), (s.boss, 0), (s.boss, d + .6), (s.boss * .7, d + 2 * r), (r * .8, z + .45 * up), (.4 * r, z + .55 * up), (0, z + .62 * up)])
    tip = z + up
    adds, cuts = [], [revolve([(0, -1), (r + c + LEAD, -1), (r + c + LEAD, 0), (r + c, LEAD), (r + c, d), (0, d)])]
    for g in (-1, 1):
        adds.append(rod(r, (0, 0, z - s.arm + up), (g * s.arm, 0, tip)))
        adds.append(cq.Solid.makeSphere(r, angleDegrees1=-90, angleDegrees2=90).translate(cq.Vector(g * s.arm, 0, tip)))
        adds.append(peg_tube(r, tip, tip + .8 * r + d - END).translate(cq.Vector(g * s.arm, 0, 0)))
        if s.bore:
            b = s.bore / 2
            cuts += [rod(b, (0, 0, z - s.arm + up), (g * s.arm, 0, tip)), cq.Solid.makeSphere(b, angleDegrees1=-90, angleDegrees2=90).translate(cq.Vector(g * s.arm, 0, tip)),
                     cq.Solid.makeCylinder(b, d + r + 1, cq.Vector(g * s.arm, 0, tip))]
    if s.bore:
        cuts.append(cq.Solid.makeCylinder(s.bore / 2, z + .1 - d, cq.Vector(0, 0, d - .1)))
    return joined(body, adds, cuts, 'bracci del lampione')


def _lantern(s, c, x, y, z):
    """Head, glass and roof standing on a post whose end is ``socket`` inside the head."""
    n, f = 6, s.floor
    g0, g1 = s.lantern, s.lantern * s.flare
    zb = f + s.high                                                      # top of the glass
    # head: socket below, cup above, never flatter than 45 degrees underneath
    r0, zc = s.boss, f - s.rise
    rings = [flat_ring(r0, 0, n), flat_ring(r0, max(zc, .4), n), flat_ring(s.cup, f, n), flat_ring(s.cup, f + s.grip, n)]
    cuts = [revolve([(0, -1), (s.r + c + LEAD, -1), (s.r + c + LEAD, 0), (s.r + c, LEAD), (s.r + c, s.socket), (0, s.socket)]),
            ring_solid([flat_ring(g0 + c, f, n), flat_ring(g0 + c + s.grip * .12, f + s.grip + 1, n)])]
    if s.led:
        room = max(s.r + c, s.rim / 2 + .2)
        cuts += [cq.Solid.makeCylinder(room, s.neck - s.socket + .1, cq.Vector(0, 0, s.socket - .1)), cq.Solid.makeCylinder(s.led_hole / 2, f, cq.Vector(0, 0, s.neck - .1))]
    head = joined(ring_solid(rings), (), cuts, 'testa del lampione')
    # glass: a thin tube that slides into the cup and into the roof
    t = 1.
    k = (g1 - g0) / (s.high - 2 * s.grip)
    line = [(g0, f + .05), (g0, f + s.grip), (g1, zb - s.grip), (g1, zb)]
    glass = joined(ring_solid([flat_ring(r, h, n) for r, h in line]), (),
                   [ring_solid([flat_ring(g0 - t, f - 1, n), flat_ring(g0 - t, f + s.grip + k * .5, n), flat_ring(g1 - t, zb - s.grip + k * .5, n), flat_ring(g1 - t, zb + 1, n)])], 'vetro della lanterna')
    e, zr = g1 + c + 1.4, zb - s.grip
    roof = joined(ring_solid([flat_ring(e, zr, n), flat_ring(e, zr + .7, n), flat_ring(.32 * e, zr + s.grip + .72 * s.roof, n), flat_ring(.16 * e, zr + s.grip + .8 * s.roof, n),
                              flat_ring(.24 * e, zr + s.grip + .88 * s.roof, n), flat_ring(.08 * e, zr + s.grip + s.roof, n)]), (),
                  [ring_solid([flat_ring(g1 + c, zr - 1, n), flat_ring(g1 + c, zb + .05, n)])], 'tetto della lanterna')
    return [part('Lampione · testa', head, IRON, 'scenery_lamp', (x, y, z)), part('Lampione · vetro', glass, GLASS, 'scenery_glass', (x, y, z)),
            part('Lampione · tetto', roof, IRON, 'scenery_lamp', (x, y, z))]


def _wall_lamp(s, c):
    """Bracket with its plate on the wall (y = 0) and the lantern in front of it."""
    r, a, t = s.r, s.arm, max(2.2, 1.1 * s.r)
    w, m = max(s.boss * 1.5, 2 * SCREW + 2.6), SCREW + 2 * c
    h = 2 * r + 2 * m + 9.
    za, up = h * .42, a - t
    plate = ring_solid([[(x, y, z) for x, z in ((-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h))] for y in (0., -t)])
    adds = [rod(r, (0, 0, za - t), (0, -a, za + up)), cq.Solid.makeSphere(r, angleDegrees1=-90, angleDegrees2=90).translate(cq.Vector(0, -a, za + up)),
            peg_tube(r, za + up, za + up + s.socket + .8 * r - END).translate(cq.Vector(0, -a, 0))]
    back = [block(-w, w, 0, 3 * r + 4, -h, 2 * h)]                     # nothing behind the wall
    cuts = back + [rod(m / 2, (0, 1, z), (0, -t - 40, z)) for z in (m / 2 + 1.6, h - m / 2 - 1.6)]
    if s.bore:
        b = s.bore / 2
        cuts += [rod(b, (0, 1, za - t - 1), (0, -a, za + up)), cq.Solid.makeSphere(b, angleDegrees1=-90, angleDegrees2=90).translate(cq.Vector(0, -a, za + up)),
                 cq.Solid.makeCylinder(b, s.socket + r + 2, cq.Vector(0, -a, za + up))]
    # the holes for the screws stop at the front of the plate: they never touch the arm
    arm = joined(plate, adds, cuts, 'braccio a muro')
    return [part('Lampione · braccio a muro', arm, IRON, 'scenery_lamp', print_frame=[90, 0, 0])] + _lantern(s, c, 0., -a, za + up + .8 * r)
