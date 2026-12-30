"""A whole square: paving, fountain in the middle, benches around it, lamps, trees and roads.

Only the places are decided here (no solids): every piece has a footprint and no two footprints
touch, so the scene can be checked and drawn before building anything.
"""
from __future__ import annotations

import math

from shapely import affinity
from shapely.geometry import Point, box

from ...domain.scenery import Tree
from . import noise as N
from .fountains import FountainSizes
from .furniture import BenchSizes, LampSizes
from .solids import part
from .trees import Sizes, grown
from .wood import vary, wood_of

AIR = 1.5                          # least room between two pieces, mm
WALK = 900.                        # free way around the fountain, mm in the real world
ROAD = 2600.                       # width of a road, mm in the real world


class Spot:
    def __init__(self, kind, spec, x, y, turn, area):
        self.kind, self.spec, self.x, self.y, self.turn, self.area = kind, spec, x, y, turn, area


class Layout:
    """Where everything stands; ``side`` = width of the plaza."""

    def __init__(self, c, ratio, gap):
        v = c.village
        self.v, self.ratio, self.square = v, ratio, v.plaza == 'square'
        self.notes, self.spots, self.limit = [], [], v.size / 2 if v.size else 0.
        self.kerb = max(1.6, c.paving.kerb_width or 170 * ratio) if v.kerb else 0.
        self.road = min(max(20., round(ROAD * ratio)), .6 * v.size) if v.size else max(20., round(ROAD * ratio))
        self.sides = [0, 180, 90, 270][:v.roads]
        self.lanes = [affinity.rotate(box(0, -self.road / 2 - .5, 4000, self.road / 2 + .5), a, origin=(0, 0)) for a in self.sides]
        self.fountain = c.fountain.model_copy(update=dict(style='round')) if c.fountain.style == 'wall' else c.fountain
        self.lamp = c.lamp.model_copy(update=dict(style='single')) if c.lamp.style == 'wall' else c.lamp
        clear = WALK * ratio
        core = 0.
        if v.fountain:
            core = FountainSizes(self.fountain, ratio, gap).reach
            self.spots.append(Spot('fountain', self.fountain, 0., 0., 0., Point(0, 0).buffer(core)))
        b, l = BenchSizes(c.bench, ratio), LampSizes(self.lamp, ratio, gap)
        ring = core + clear + b.depth / 2
        first = 45. if len(self.sides) else 90. if v.benches % 2 else 45. if v.benches == 4 and self.square else 0.
        got = self._ring('bench', [c.bench] * v.benches, ring, first, lambda s: box(-b.width / 2, -b.depth / 2, b.width / 2, b.depth / 2), True)
        ring = max(ring, got or 0.)
        self._ring('lamp', [self.lamp] * v.lamps, ring if v.benches else core + clear + l.reach, first + 180. / max(v.benches, 1), lambda s: Point(0, 0).buffer(l.reach if self.lamp.style == 'double' else max(l.base_r, l.lantern * 1.45)))
        shapes = [self._tree(c.tree, v.seed, i) for i in range(3)]
        g = N.rng(v.seed, 'village')
        trees = [shapes[int(g.integers(0, 3))] for _ in range(v.trees)]
        far = max((Sizes(t).reach for t in trees), default=0.)
        self._ring('tree', trees, core + clear + far, 45., lambda t: Point(0, 0).buffer(max(Sizes(t).reach, Sizes(t).disc)))
        self.half = self.limit or math.ceil(self._extent() + self.kerb + max(2., 250 * ratio))
        if v.roads and self.half < self.road / 2 + self.kerb + 1:
            self.half = math.ceil(self.road / 2 + self.kerb + 1)
        if 2 * self.half > 900:
            raise ValueError('La piazza supererebbe 900 mm: riduci la scala o il numero di pezzi.')
        if self.limit and self._extent() > self.limit - self.kerb + 1e-6:
            raise ValueError(f'La fontana non ci sta in questa piazza: serve una larghezza di almeno {math.ceil(2 * (self._extent() + self.kerb + 1))} mm, oppure lascia la misura automatica.')

    @staticmethod
    def _tree(t, seed, i):
        new = Tree(**{**t.model_dump(), 'stand': 'disc', 'seed': (t.seed + seed * 7 + i) % 1000000, 'height': round(t.height * (1, .88, 1.1)[i], 1)}) if t.height * .88 >= 12 else t
        return new.model_copy(update=dict(custom=True, wood=vary(wood_of(new), N.rng(new.seed, 'village tree', i), t.variation))) if i and grown(new) else new

    def _extent(self):
        """Half width needed by what has been placed."""
        if self.square:
            return max((max(abs(q) for q in s.area.bounds) for s in self.spots), default=20.)
        return max((max(math.hypot(x, y) for x, y in s.area.exterior.coords) for s in self.spots), default=20.)

    def _ring(self, kind, specs, r, first, shape, facing=False):
        """All the pieces of one kind at equal angles, on the smallest ring where they touch nothing."""
        n = len(specs)
        while n:
            most = (self.limit - self.kerb) * (1.42 if self.square else 1.) if self.limit else r + 700
            q = r
            while q <= most:
                for k in range(0, 24):
                    phase = first + (k + 1) // 2 * (-1) ** k * 360. / n / 24
                    made = [self._spot(kind, specs[i], q, phase + 360. * i / n, shape, facing) for i in range(n)]
                    if self._free(made):
                        self.spots += made
                        if n < len(specs):
                            what = {'bench': 'panchine', 'lamp': 'lampioni', 'tree': 'alberi'}[kind]
                            self.notes.append(f'Ci stanno {n} {what} su {len(specs)}: allarga la piazza o lascia la misura automatica.')
                        return q
                q += 2.
            n -= 1
        if specs:
            what = {'bench': 'le panchine', 'lamp': 'i lampioni', 'tree': 'gli alberi'}[kind]
            self.notes.append(f'Non c’è posto per {what}: allarga la piazza o lascia la misura automatica.')
        return None

    def _spot(self, kind, spec, r, angle, shape, facing):
        a = math.radians(angle)
        x, y = r * math.cos(a), r * math.sin(a)
        turn = angle - 90. if facing else angle
        return Spot(kind, spec, x, y, turn, affinity.translate(affinity.rotate(shape(spec), turn, origin=(0, 0)), x, y))

    def _free(self, made):
        inside = None
        if self.limit:
            h = self.limit - self.kerb - .5
            inside = box(-h, -h, h, h) if self.square else Point(0, 0).buffer(h, quad_segs=32)
        for i, s in enumerate(made):
            if inside is not None and not inside.contains(s.area):
                return False
            if any(l.intersects(s.area) for l in self.lanes) or any(s.area.distance(o.area) < AIR for o in self.spots + made[:i]):
                return False
        return True


def pavings(c, L):
    """Settings of the plaza and of the roads: [(name, paving, position, turn, gates, ends that bring a key)]."""
    v, w = c.village, 2 * L.half
    base = dict(pattern=v.pattern, kerb=v.kerb, seed=v.seed)
    plaza = c.paving.model_copy(update=dict(base, shape=v.plaza, width=w, depth=w))
    out = [('Piazza', plaza, (0., 0.), 0., {a // 90: L.road for a in L.sides}, [a // 90 for a in L.sides])]
    long = max(40., round(3500 * L.ratio))
    for a in L.sides:
        road = c.paving.model_copy(update=dict(base, pattern='cobble' if v.pattern in ('rings', 'fan') else v.pattern, shape='road', width=L.road, depth=long, seed=v.seed + a))
        t, d = math.radians(a), L.half + long / 2
        out.append(('Strada', road, (d * math.cos(t), d * math.sin(t)), float(a), None, []))
    return out


def holes(L, ratio, gap):
    """Ways down through the plaza for wires and tubes, hidden by the piece that stands on them."""
    out = []
    for s in L.spots:
        if s.kind == 'lamp' and s.spec.led != 'none':
            out.append((s.x, s.y, LampSizes(s.spec, ratio, gap).bore / 2 + .6))
        elif s.kind == 'fountain':
            f = FountainSizes(s.spec, ratio, gap)
            if f.under:
                out.append((s.x, s.y, max(f.under, 3.) / 2 + .3))
    return out


def top(s, ratio, gap):
    """Height of what stands in a spot."""
    if s.kind == 'fountain':
        return FountainSizes(s.spec, ratio, gap).height
    if s.kind == 'lamp':
        return LampSizes(s.spec, ratio, gap).height
    return BenchSizes(s.spec, ratio).height if s.kind == 'bench' else s.spec.height


def build(c, ratio, fits, gap, bed):
    from . import fountains, furniture, paving, trees
    L = Layout(c, ratio, gap)
    ground = holes(L, ratio, gap)
    out, joins = [], 0
    for name, p, at, turn, gates, bring in pavings(c, L):
        got, n = paving.build(p, ratio, fits, bed, ground if name == 'Piazza' else (), name, at, turn, gates, bring)
        out, joins = out + got, joins + n
    z, made = c.paving.thickness, {}
    for s in L.spots:
        if s.kind == 'tree':
            t = Sizes(s.spec)
            out += trees.build(s.spec, fits, (s.x, s.y, z + (0. if t.low else t.disc_h)), s.turn)
            continue
        if s.kind not in made:
            made[s.kind] = {'bench': lambda: furniture.bench(s.spec, ratio, gap), 'lamp': lambda: furniture.lamp(s.spec, ratio, gap),
                            'fountain': lambda: fountains.fountain(s.spec, ratio, gap, bed)}[s.kind]()
        copies = []
        for p in made[s.kind]:
            copies.append(part(p['name'], p['_shape'], p['color'], p['mechanical_role'], p['position'], p.get('print_frame')))
            copies[-1]['rotation'] = list(p['rotation'])
        out += paving.moved(copies, (s.x, s.y, z), s.turn)
    return out, L
