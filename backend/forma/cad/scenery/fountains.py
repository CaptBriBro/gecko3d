"""Fountains: basin with a real hollow, column on a peg, optional water, pump tube and LED seat."""
from __future__ import annotations

import math

import cadquery as cq

from ..castle.services import LED_BODY
from .shapes import END, LEAD, block, joined, peg_tube, revolve, turned
from .solids import common, cut, part, ring_solid, rod, single

STONE, WATER = '#b9ae9a', '#6fb7d6'
WALL, SKIN = 1.6, .8               # least wall of the basin; floor left over an LED, mm


class FountainSizes:
    def __init__(self, f, ratio, c):
        self.f, self.c = f, c
        self.R = max(12., (f.width or (3000 if f.style != 'wall' else 1500) * ratio) / 2)
        self.led = 0 if f.led == 'none' else int(f.led)
        self.led_d = LED_BODY[self.led][0] + 2 * c if self.led else 0.
        self.tube = f.tube + 2 * c if f.tube else 0.
        self.wall = max(WALL, .1 * self.R)
        under = max(self.tube, 2.6 if self.led else 0.)                          # way out under the basin
        self.floor = max(2., 60 * ratio, under + 1.4 if under else 0., SKIN + 5.2 if self.led else 0.)
        self.under = under
        self.rim = self.floor + max(5., 420 * ratio, .2 * self.R)
        self.level = self.rim - max(1.2, .18 * (self.rim - self.floor))           # water
        self.ledge = .8
        self.peg = max(2.4, .11 * self.R, self.tube / 2 + 1.2)                    # radius of the foot of the column
        self.boss_r, self.boss_h = self.peg + c + WALL, max(3.2, 1.2 * self.peg)
        if self.boss_r + c + 3 > self.R - self.wall - self.ledge:
            raise ValueError(f'Fontana troppo piccola per questo tubo: allargala ad almeno {math.ceil(2 * (self.boss_r + c + 3 + self.wall + self.ledge))} mm o usa un tubo più sottile.')
        self.reach = self.R * (1 / math.cos(math.pi / f.sides) if f.sides else 1) + .8
        self.column = max(1700 * ratio, 1.15 * self.R) * (.7 + .15 * f.tiers) if f.style == 'tiered' else max(1150 * ratio, .8 * self.R)
        self.height = self.floor + self.column if f.style != 'wall' else max(1900 * ratio, 1.7 * self.R, self.rim + 9 + self.tube)


def fountain(f, ratio, c, bed=None):
    s = FountainSizes(f, ratio, c)
    if f.style == 'wall':
        return _wall_fountain(s, c)
    out = _free_fountain(s, c)
    n = pieces(s, bed)
    return _split(out, s, c, n) if n > 1 else out


def pieces(s, bed):
    """1, or 2 / 4 slices when the basin is larger than the print bed."""
    if not bed or s.f.style == 'wall' or 2 * s.reach <= min(bed):
        return 1
    return 2 if 2 * s.reach <= max(bed) else 4


def _split(parts, s, c, n):
    """Basin and water cut through the middle; loose dowels hold the walls of the basin."""
    far, r, deep = 2 * s.reach, 1.5, 6.
    halves = [(-far, 0., -far, far), (0., far, -far, far)] if n == 2 else [(-far, 0., -far, 0.), (0., far, -far, 0.), (0., far, 0., far), (-far, 0., 0., far)]
    inner, outer = s.R - s.wall, .95 * s.R                                     # solid wall over the ledge, on the flats
    mid, z = (inner + outer) / 2, s.floor + (s.level - s.floor) * .5
    seams = [(0, 1), (0, -1)] + ([(1, 0), (-1, 0)] if n == 4 else [])
    pins = [(mid * x, mid * y, 'x' if not x else 'y') for x, y in seams] if outer - inner + s.ledge >= 2 * (r + c + .8) else []

    def bar(q, radius, half):
        a, b = [q[0], q[1], z], [q[0], q[1], z]
        i = 'xy'.index(q[2])
        a[i], b[i] = a[i] - half, b[i] + half
        return rod(radius, a, b)
    out = []
    for p in parts:
        if p['mechanical_role'] == 'scenery_fountain' and 'vasca' in p['name'] or p['mechanical_role'] == 'scenery_water':
            body = p['_shape']
            if 'vasca' in p['name'] and pins:
                body = cut(body, [bar(q, r + c, deep + END) for q in pins], 'spine della vasca')
            for i, h in enumerate(halves):
                out.append(part(f'{p["name"]} · {i + 1}', single(common(body, block(*h, -5, 400), 'spicchio della vasca'), 'spicchio della vasca'), p['color'], p['mechanical_role']))
        else:
            out.append(p)
    pin = peg_tube(r, -deep, deep)
    for q in pins:
        p = part('Spina', pin, '#c9b48a', 'scenery_pin', (q[0], q[1], z))
        p['rotation'] = [0, math.pi / 2, 0] if q[2] == 'x' else [math.pi / 2, 0, 0]
        p['assembly_pose']['rotation'] = list(p['rotation'])
        out.append(p)
    return out


def _basin_cuts(s):
    """Tube through the floor, way out below, LED seats closed by a thin floor."""
    cuts = []
    if s.tube:
        cuts.append(cq.Solid.makeCylinder(s.tube / 2, s.floor + 40, cq.Vector(0, 0, -1)))
    if s.under:
        cuts.append(block(-s.under / 2, s.under / 2, -s.reach - 2, 0, -1, s.under))
    if s.led:
        x = (s.boss_r + s.R - s.wall) / 2
        cuts.append(block(-x, x, -1.3, 1.3, -1, 2.6))
        cuts += [cq.Solid.makeCylinder(s.led_d / 2, s.floor - SKIN + 1, cq.Vector(g * x, 0, -1)) for g in (-1, 1)]
    return cuts


def _hollow(s, sides):
    """Inside of the basin, with the ledge that carries the water; the walls open a little upwards."""
    r, z = s.R - s.wall, s.level - 1.2 - .1                               # the water lies on the ledge
    return turned([(r - s.ledge - .1 * (z - s.floor), s.floor), (r - s.ledge, z), (r, z), (r, s.rim + 1)], sides)


def _free_fountain(s, c):
    f, n, R, w = s.f, s.f.sides, s.R, s.wall
    lip, z = min(.8, .4 * w), s.rim
    outer = turned([(R + .6, 0), (R + .6, .22 * z), (R - .05 * R, .3 * z), (R - .05 * R, z - 2.2 * lip - .05 * R), (R + lip, z - lip), (R + lip, z - .4), (R + lip - .4, z)], n)
    boss = revolve([(0, s.floor - .5), (s.boss_r, s.floor - .5), (s.boss_r, s.floor + s.boss_h - .4), (s.boss_r - .4, s.floor + s.boss_h), (0, s.floor + s.boss_h)])
    hole = s.peg + c
    top = s.floor + s.boss_h
    seat = revolve([(0, s.floor), (hole, s.floor), (hole, top - LEAD), (hole + LEAD, top), (hole + LEAD, top + 1), (0, top + 1)])
    body = joined(outer, (), [_hollow(s, n)], 'vasca')
    body = joined(body, [boss], [seat] + _basin_cuts(s), 'vasca')
    out = [part('Fontana · vasca', body, STONE, 'scenery_fountain')]
    out.append(part('Fontana · colonna', _column(s), STONE, 'scenery_fountain', (0, 0, s.floor + END)))
    if f.water:
        zt = s.level
        # around the column, or around its base when that is taller than the water
        hole = max(s.boss_r, _foot(s)) + c
        ring = turned([(R - w - c, zt - 1.2), (R - w - c, zt)], n)
        out.append(part('Fontana · acqua', joined(ring, (), [cq.Solid.makeCylinder(hole, 9, cq.Vector(0, 0, zt - 5))], 'acqua'), WATER, 'scenery_water'))
    return out


def _foot(s):
    return s.peg + 1.4


def _column(s):
    """Turned column on its peg; bowls and mouldings never overhang more than 45 degrees."""
    H, r, d = s.height - s.floor - END, s.peg, s.boss_h - END
    foot, neck = _foot(s), max(.62 * s.peg, s.tube / 2 + 1.1)
    # stands on the rim of the socket: a short 45 degree flare over the peg
    p = [(r - LEAD, 0), (r, LEAD), (r, d), (foot, d + (foot - r)), (foot, d + (foot - r) + 1.), (neck, d + (foot - r) + 1. + .8 * (foot - neck))]
    z0 = p[-1][1]
    bowls = s.f.tiers if s.f.style == 'tiered' else 1
    big = (.62 if s.f.style == 'tiered' else .34) * s.R
    # every bowl needs its own height at 45 degrees; what is left is shared between the bowls
    k = 1.
    while True:
        sizes = [neck + max(2.2, (big - neck) * k * (1 - .3 * i)) for i in range(bowls)]
        room = H - z0 - 2.6 * neck - sum(rb - neck + 1.6 for rb in sizes)
        if room >= 0 or k < .3:
            break
        k -= .05
    if room < 0:
        raise ValueError('Fontana troppo bassa per questi piani: riduci i piani o allargala.')
    for rb in sizes:
        zu = p[-1][1] + .6 + room / bowls * .8
        zt = zu + (rb - neck) + 1.                                                # 45 degrees under the bowl
        p += [(neck, zu), (rb, zt - 1.), (rb, zt)]
        ri = rb - max(1., .1 * rb)
        deep = min(.42 * (rb - neck), ri - neck - .3)
        nn = max(neck * .9, s.tube / 2 + 1.)
        p += [(ri, zt), (max(ri - 1.6 * deep, nn + .2), zt - deep), (nn, zt - deep), (nn, zt)]
        neck = nn
    top = max(p[-1][1] + 1.6 * neck, H - neck)
    p += [(neck, top - .4 * neck), (1.3 * neck, top), (1.3 * neck, top + .5 * neck), (.75 * neck, top + 1.1 * neck)]
    body = revolve([(0, 0)] + p + [(0, p[-1][1])])
    return joined(body, (), [cq.Solid.makeCylinder(s.tube / 2, p[-1][1] + 4, cq.Vector(0, 0, -2))] if s.tube else [], 'colonna')


def _wall_fountain(s, c):
    """Half basin with a slot at the back: the tongue of the wall panel drops into it."""
    R, z, w = s.R, s.rim, s.wall
    t = max(3., .16 * R, s.tube + 2.4 if s.tube else 0)                    # panel
    back = t + 2 * c + 2 * WALL                                                # block that holds the slot
    n = s.f.sides or 40
    ring = lambda r, h: [(r * math.cos(a), min(r * math.sin(a), 0.), h) for a in [math.pi + math.pi * i / n for i in range(n + 1)]]
    lip = .7
    outer = ring_solid([ring(R + .5, 0), ring(R + .5, .2 * z), ring(.95 * R, .28 * z), ring(.95 * R, z - .05 * R - 2 * lip), ring(R + lip, z - lip), ring(R + lip, z)])
    rear = block(-R - lip, R + lip, -.05, back, 0, z)
    ri, zl = R - w, s.level - 1.3
    shift = lambda P, dy: [(x, y + dy, h) for x, y, h in P]
    hollow = [ring_solid([shift(ring(ri - s.ledge, s.floor), -s.ledge), shift(ring(ri - s.ledge, zl + .1), -s.ledge)]), ring_solid([ring(ri, zl), ring(ri, z + 1)])]
    slot, half = max(4., .5 * z), .8 * R
    depth = z - slot
    ys = WALL
    cuts = hollow + [block(-half - c, half + c, ys, ys + t + 2 * c, depth, z + 1)]
    if s.led:
        cuts += [cq.Solid.makeCylinder(s.led_d / 2, s.floor - SKIN + 1, cq.Vector(0, -.5 * R, -1)), block(-1.3, 1.3, -.5 * R, back + 2, -1, 2.6)]
    basin = joined(outer, [rear], cuts, 'vasca a muro')
    # panel: arched slab, spout with its hole, tongue below
    H, m = s.height, 14
    spring = H - half
    face = [(-half, depth + END + LEAD), (-half + LEAD, depth + END), (half - LEAD, depth + END), (half, depth + END + LEAD), (half, max(spring, z + 2))]
    hs = max(spring, z + 2)
    face += [(half * math.cos(a), hs + (H - hs) * math.sin(a)) for a in [math.pi * i / m for i in range(1, m)]] + [(-half, hs)]
    y0, y1 = ys + c, ys + c + t
    panel = ring_solid([[(x, y, h) for x, h in face] for y in (y1, y0)])
    zs = z + max(4., .3 * (H - z))
    rs = max(1.8, .13 * R, s.tube / 2 + 1.1)
    spout = ring_solid([[(rs * k * math.cos(a), y, zs + rs * k * math.sin(a)) for a in [2 * math.pi * i / 16 for i in range(16)]] for y, k in ((y0 + .5, 1.6), (y0 - .8, 1.6), (y0 - .8 - .5 * rs, 1.1), (y0 - .8 - 1.3 * rs, 1.))])
    holes = [rod(s.tube / 2, (0, y1 + 1, zs), (0, y0 - 4 * rs, zs))] if s.tube else [rod(.55 * rs, (0, y0 - .3, zs), (0, y0 - 4 * rs, zs))]
    out = [part('Fontana · vasca', basin, STONE, 'scenery_fountain'), part('Fontana · parete', joined(panel, [spout], holes, 'parete della fontana'), STONE, 'scenery_fountain', print_frame=[90, 0, 0])]
    if s.f.water:
        q = ring(ri - c, 0)
        out.append(part('Fontana · acqua', ring_solid([[(x, y - c, h) for x, y, _ in q] for h in (s.level - 1.2, s.level)]), WATER, 'scenery_water'))
    return out
