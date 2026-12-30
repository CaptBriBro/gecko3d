"""Paving: raised stones on a slab, for squares, roads, curves and crossings.

The stones are faces of the slab itself (one closed skin, no booleans). Their tops are all at
or under the walking surface, so other pieces stand flat on it. Every straight end has the same
socket below, in its middle: any two pieces join with the same butterfly key, in any order.
"""
from __future__ import annotations

import math

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box

from . import noise as N
from .solids import cut, facet_solid, part, ring_solid, single

COLORS = {'cobble': '#8f8a82', 'slabs': '#b5aa97', 'herringbone': '#a8624a', 'flagstone': '#a39c8c', 'fan': '#8d8b8a', 'rings': '#9d968a'}
KEY_COLOR = '#c9b48a'
REAL = {'cobble': 260., 'slabs': 640., 'herringbone': 420., 'flagstone': 720., 'fan': 240., 'rings': 300.}   # stone, mm in the real world
MIN_STONE = 2.2                    # smallest stone worth printing with a 0.4 nozzle
MAX_STONES = 1500                  # on one piece: about 40,000 triangles
ROOM = .2                         # left over the key in its socket, mm
KEY = dict(half=6., waist=1.8, end=3.4, high=1.3, skin=.7)       # butterfly key: half length, half widths, thickness, slab left above


class Sheet:
    """Outline of one paving, its open ends and its kerbs, all seen from above."""

    def __init__(self, p, ratio, gates=None):
        """``gates``: {side of a square: width of the road that arrives there}."""
        self.p, self.ends, self.kerbs = p, [], []
        self.stone = max(MIN_STONE, p.stone or REAL[p.pattern] * ratio)
        self.kw = max(1.6, p.kerb_width or 170 * ratio) if p.kerb else 0.
        self.kh = max(.8, p.kerb_height or 130 * ratio) if p.kerb else 0.
        w, d = p.width / 2, p.depth / 2
        if p.shape == 'square':
            self.area = box(-w, -d, w, d)
            self.ends = [((w, 0), 0), ((0, d), 90), ((-w, 0), 180), ((0, -d), 270)]
            self.kerbs = _open_kerb(w, d, gates or {})
            if p.kerb:                                                # closed by its kerb: only the gates join
                self.ends = [e for i, e in enumerate(self.ends) if i in (gates or {})]
        elif p.shape == 'round':
            n = max(32, int(math.pi * p.width / 4))
            ring = [(w * math.cos(2 * math.pi * i / n), w * math.sin(2 * math.pi * i / n)) for i in range(n)]
            self.area = Polygon(ring)
            self.kerbs = [(ring, True)]
        elif p.shape == 'road':
            self.area = box(-d, -w, d, w)
            self.ends = [((d, 0), 0), ((-d, 0), 180)]
            self.kerbs = [([(-d, -w), (d, -w)], False), ([(d, w), (-d, w)], False)]
        elif p.shape == 'curve':
            self._curve(w)
        else:
            self._crossing(w, d)
        if p.shape in ('road', 'curve', 'cross', 'tee') and p.kerb and self.kw * 2 > .6 * p.width:
            raise ValueError('Il cordolo è troppo largo per questa strada.')

    def _curve(self, w):
        r, a = self.p.radius, math.radians(self.p.angle)
        if r <= w + 2:
            raise ValueError(f'Curva troppo stretta: il raggio deve superare {w + 2:.0f} mm (metà della strada).')
        n = max(6, int(a * (r + w) / 3))
        th = np.linspace(-math.pi / 2, -math.pi / 2 + a, n + 1)
        arc = lambda q: [(q * math.cos(t), r + q * math.sin(t)) for t in th]
        out, inn = arc(r + w), arc(r - w)
        ring = np.array(out + inn[::-1])
        c = (ring.min(axis=0) + ring.max(axis=0)) / 2                 # centred like every other piece
        mv = lambda L: [(x - c[0], y - c[1]) for x, y in L]
        self.area = Polygon(mv(out + inn[::-1]))
        end = (r * math.cos(th[-1]) - c[0], r + r * math.sin(th[-1]) - c[1])
        self.ends = [((-c[0], -c[1]), 180), (end, self.p.angle)]
        self.kerbs = [(mv(out), False), (mv(inn[::-1]), False)]
        self.centre = (-c[0], r - c[1])

    def _crossing(self, w, d):
        if d <= w + 2:
            raise ValueError(f'Incrocio troppo corto: la lunghezza deve superare {2 * w + 4:.0f} mm.')
        arms = [0, 90, 180, 270] if self.p.shape == 'cross' else [0, 180, 270]
        self.area = shapely.union_all([box(-w, -w, w, w)] + [affinity.rotate(box(0, -w, d, w), a, origin=(0, 0)) for a in arms])
        self.ends = [((d * round(math.cos(math.radians(a))), d * round(math.sin(math.radians(a)))), a) for a in arms]
        corner = [(d, w), (w, w), (w, d)]
        turn = lambda L, a: [tuple(affinity.rotate(Point(q), a, origin=(0, 0)).coords[0]) for q in L]
        if self.p.shape == 'cross':
            self.kerbs = [(turn(corner, a), False) for a in arms]
        else:
            self.kerbs = [([(d, w), (-d, w)], False), (turn(corner, 180), False), (turn(corner, 270), False)]

    # -- stones --------------------------------------------------------------
    def kerb_cells(self):
        """Long stones along the free sides, mitred at the corners."""
        if not self.kw:
            return []
        out, long = [], max(3.2 * self.kw, 1.6 * self.stone)
        for line, closed in self.kerbs:
            P = np.array(line, float)
            Q = _offset(P, self.kw, closed)
            m = len(P) if closed else len(P) - 1
            # short pieces of an arc are taken together
            L = np.linalg.norm(np.roll(P, -1, axis=0) - P, axis=1)[:m]
            step = max(1, int(long / L.mean())) if m > 4 else 1
            for i in range(0, m, step):
                k = min(i + step, m)
                a, b = [P[j % len(P)] for j in range(i, k + 1)], [Q[j % len(P)] for j in range(i, k + 1)]
                n = max(1, round(np.linalg.norm(a[-1] - a[0]) / long)) if step == 1 else 1
                for t in range(n):
                    u, v = t / n, (t + 1) / n
                    if step == 1:
                        c = [a[0] + (a[1] - a[0]) * u, a[0] + (a[1] - a[0]) * v, b[0] + (b[1] - b[0]) * v, b[0] + (b[1] - b[0]) * u]
                    else:
                        c = a + b[::-1]
                    out.append(Polygon(c))
        return out

    def cells(self, area):
        """Stones of the pattern clipped to ``area`` (the walking part)."""
        g, s = N.rng(self.p.seed, 'paving', self.p.pattern), self.stone
        x0, y0, x1, y1 = self.area.bounds
        if self.area.area / (s * s * {'slabs': 1, 'herringbone': .5, 'flagstone': 1}.get(self.p.pattern, .85)) > 12 * MAX_STONES:
            raise ValueError('Pietre troppo piccole per una superficie così grande: ingrandiscile.')
        make = dict(cobble=_cobble, slabs=_slabs, herringbone=_herringbone, flagstone=_flagstone, fan=_fan, rings=_rings)[self.p.pattern]
        centre = getattr(self, 'centre', (0., 0.))
        got = make(g, x0 - s, y0 - s, x1 + s, y1 + s, s, self.p.wear, centre)
        got = [c if c.is_valid else c.buffer(0) for c in got]
        shapely.prepare(area)
        return [c if shapely.contains(area, c) else c.intersection(area) for c in got if shapely.intersects(area, c)]


def _open_kerb(w, d, gates):
    """Border of a rectangle, open where the roads arrive (0 = +X, then counter-clockwise)."""
    corners = [(w, -d), (w, d), (-w, d), (-w, -d)]                    # side i goes from corner i to corner i + 1
    if not gates:
        return [(corners, True)]
    line, out = [], []
    first = min(gates)
    for k in range(first, first + 5):
        i = k % 4
        a, b = np.array(corners[i]), np.array(corners[(i + 1) % 4])
        m, u = (a + b) / 2, (b - a) / np.linalg.norm(b - a)
        if i in gates:
            g = gates[i] / 2
            if g > np.linalg.norm(b - a) / 2 - 2:
                raise ValueError('La strada è più larga del lato della piazza.')
            if k > first:
                out.append((line + [tuple(m - u * g)], False))
            line = [tuple(m + u * g)]
        line.append(tuple(b))
    return out


def _offset(P, w, closed):
    """Line moved to its left by ``w`` with mitred corners (outlines run counter-clockwise)."""
    n = len(P)
    d = np.roll(P, -1, axis=0) - P
    d = d / np.linalg.norm(d, axis=1)[:, None]
    nv = np.column_stack([-d[:, 1], d[:, 0]])
    out = []
    for i in range(n):
        a, b = nv[i - 1], nv[i]
        if not closed and i == 0:
            a = b
        if not closed and i == n - 1:
            b = a
        m = a + b
        out.append(P[i] + m * w / (1 + a @ b))
    return np.array(out)


def _cobble(g, x0, y0, x1, y1, s, wear, c):
    out, y, k = [], y0, 0
    while y < y1:
        h = s * (.9 + .2 * g.random())
        x = x0 - s * g.random()
        while x < x1:
            w = s * (.8 + .55 * g.random())
            j = lambda: g.uniform(-.06, .06) * s * (.4 + wear)
            r = .2 * min(w, h)
            out.append(Polygon([(x + r, y + j() * .5), (x + w - r, y), (x + w, y + r), (x + w, y + h - r), (x + w - r, y + h), (x + r, y + h + min(j(), 0)), (x, y + h - r), (x, y + r)]).buffer(0))
            x += w
        y += h
        k += 1
    return out


def _slabs(g, x0, y0, x1, y1, s, wear, c):
    # a joint runs through the centre: the four sides of a tile are alike
    i0, i1, j0, j1 = math.floor(x0 / s), math.ceil(x1 / s), math.floor(y0 / s), math.ceil(y1 / s)
    return [box(i * s, j * s, (i + 1) * s, (j + 1) * s) for i in range(i0, i1) for j in range(j0, j1)]


def _herringbone(g, x0, y0, x1, y1, s, wear, c):
    w, out = s / 2, []
    n = int(max(x1 - x0, y1 - y0) / w) + 6
    for i in range(-n, n):
        for j in range(-n // 2 - 2, n // 2 + 2):
            ox, oy = (i + 2 * j) * w, (i - 2 * j) * w                     # one L of two bricks per step
            for q in (box(ox, oy, ox + 2 * w, oy + w), box(ox - w, oy, ox, oy + 2 * w)):
                out.append(q)
    out = [affinity.rotate(q, 45, origin=(0, 0)) for q in out]
    return [q for q in out if q.bounds[2] > x0 and q.bounds[0] < x1 and q.bounds[3] > y0 and q.bounds[1] < y1]


def _flagstone(g, x0, y0, x1, y1, s, wear, c):
    from scipy.spatial import Voronoi
    nx, ny = int((x1 - x0) / s) + 3, int((y1 - y0) / s) + 3
    P = np.array([(x0 + (i + .5 * (j % 2) + .72 * (g.random() - .5)) * s, y0 + (j + .72 * (g.random() - .5)) * s) for i in range(-1, nx) for j in range(-1, ny)])
    v, out = Voronoi(P), []
    for r in v.point_region:
        reg = v.regions[r]
        if reg and -1 not in reg:
            q = Polygon(v.vertices[reg])
            if q.is_valid and q.area < 6 * s * s:
                out.append(q)
    return out


def _rings(g, x0, y0, x1, y1, s, wear, c):
    """Rings of stones around the centre."""
    cx, cy = c
    far = max(math.hypot(x - cx, y - cy) for x in (x0, x1) for y in (y0, y1))
    near = shapely.distance(Point(cx, cy), box(x0, y0, x1, y1))
    out, r, k = ([Point(cx, cy).buffer(.62 * s, quad_segs=2)] if near < s else []), .62 * s, 0
    while r < far:
        n, a0 = max(6, round(2 * math.pi * (r + s / 2) / (1.15 * s))), g.random() * 6.28
        if r + s > near:
            out += _ring(cx, cy, r, r + s, n, a0)
        r, k = r + s, k + 1
    return out


def _ring(cx, cy, r0, r1, n, a0, a1=None):
    span = (a1 - a0) if a1 is not None else 2 * math.pi
    pt = lambda r, a: (cx + r * math.cos(a), cy + r * math.sin(a))
    return [Polygon([pt(r0, a0 + span * i / n), pt(r1, a0 + span * i / n), pt(r1, a0 + span * (i + .5) / n), pt(r1, a0 + span * (i + 1) / n), pt(r0, a0 + span * (i + 1) / n)]).buffer(0)
            for i in range(n)]


def _fan(g, x0, y0, x1, y1, s, wear, c):
    """Fish-scale fans: arcs of small stones in overlapping circles."""
    R, out = 5 * s, []
    for j in range(math.floor(y0 / R) - 1, math.ceil(y1 / R) + 2):
        for i in range(math.floor(x0 / (2 * R)) - 1, math.ceil(x1 / (2 * R)) + 2):
            cx, cy = (2 * i + j % 2) * R, j * R
            over = shapely.union_all([Point(cx + a * R, cy + b * R).buffer(R, quad_segs=16) for a, b in ((-1, -1), (1, -1), (0, -2))])
            for k in range(5):
                q = _ring(cx, cy, max(k * s, .05), (k + 1) * s, max(3, round(2 * math.pi * (k + .5) / 1.1)), .4 * k)
                out += [e for e in shapely.difference(np.array(q), over) if not e.is_empty]
    return out


# ---------------------------------------------------------------- solids
def _simple(c, joint, least):
    """Printable outline of a stone: inside its joints, counter-clockwise; None when too small."""
    c = c.buffer(-joint / 2, join_style='mitre')
    if c.geom_type != 'Polygon':
        c = max(getattr(c, 'geoms', [c]), key=lambda q: q.area, default=c)
    if c.is_empty or c.geom_type != 'Polygon' or c.interiors:
        return None
    c = c.simplify(.06)
    if c.area < least or c.buffer(-.4).is_empty:                       # thinner than two lines of plastic
        return None
    q = np.array(c.exterior.coords)[:-1]
    keep = np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1) > .05
    q = q[keep]
    if len(q) < 3 or not shapely.contains(Polygon(q), Polygon(q).centroid):
        return None
    return q if Polygon(q).exterior.is_ccw else q[::-1]


def slab(area, stones, thickness, relief):
    """Plate with its raised stones: ``stones`` = (outline, height of the top)."""
    ring = np.array(shapely.geometry.polygon.orient(area).exterior.coords)[:-1]
    top, n = thickness - relief, len(ring)
    V = [(x, y, 0.) for x, y in ring] + [(x, y, top) for x, y in ring]
    faces = [list(range(n))[::-1]] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    holes = []
    for q, z in stones:
        c, o, m = np.array(Polygon(q).centroid.coords[0]), len(V), len(q)
        size = math.sqrt(Polygon(q).area)
        b = min(.35 * (z - top), .1 * size)                             # small bevel
        k = 1 - 2 * b / size
        V += [(x, y, top) for x, y in q] + [(x, y, z - b) for x, y in q] + [(*(c + (e - c) * k), z) for e in q]
        a, d, e = ([o + r * m + i for i in range(m)] for r in range(3))
        holes.append(a[::-1])
        for lo, hi in ((a, d), (d, e)):
            faces += [[lo[i], lo[(i + 1) % m], hi[(i + 1) % m], hi[i]] for i in range(m)]
        faces.append(e)
    faces.append((list(range(n, 2 * n)), holes) if holes else list(range(n, 2 * n)))
    return facet_solid(V, faces)


def key_ring(grow, z):
    """Butterfly outline along X with every side moved out by exactly ``grow``."""
    m = (KEY['end'] - KEY['waist']) / KEY['half']
    h, a = KEY['half'] + grow, KEY['waist'] + grow * math.hypot(1, m)
    b = a + m * h
    return [(x, y, z) for x, y in ((-h, -b), (0, -a), (h, -b), (h, b), (0, a), (-h, b))]


def key_shape():
    """The key: its upper edges are bevelled, so it finds its way into the socket."""
    z = KEY['high']
    return ring_solid([key_ring(0., 0.), key_ring(0., z - .35), key_ring(-.35, z)])


def key_socket(gap):
    """What is taken away below the paving for half a key on each side of the joint."""
    return ring_solid([key_ring(gap, -1.), key_ring(gap, KEY['high'] + ROOM)])


def _placed(shape, x, y, angle):
    import cadquery as cq
    return shape.moved(cq.Location(cq.Vector(x, y, 0), cq.Vector(0, 0, 1), angle))


def _tiles(area, bed):
    x0, y0, x1, y1 = area.bounds
    if not bed:
        return [area], [], []
    nx, ny = (max(1, math.ceil((b - a) / (s - 2) - 1e-9)) for a, b, s in ((x0, x1, bed[0]), (y0, y1, bed[1])))
    if nx * ny > 36:
        raise ValueError('Troppe tessere: al massimo 36. Riduci la pavimentazione o usa un piatto più grande.')
    X, Y = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)], [y0 + (y1 - y0) * i / ny for i in range(ny + 1)]
    out = []
    for i in range(nx):
        for j in range(ny):
            q = area.intersection(box(X[i], Y[j], X[i + 1], Y[j + 1]))
            out += [k for k in getattr(q, 'geoms', [q]) if k.geom_type == 'Polygon' and k.area > 20]
    return out, X[1:-1], Y[1:-1]


def _seam_keys(area, X, Y, tiles):
    """Keys across the seams between tiles: one in the middle, two on long ones."""
    out = []
    x0, y0, x1, y1 = area.bounds
    for vertical, vals in ((True, X), (False, Y)):
        for v in vals:
            line = LineString([(v, y0 - 1), (v, y1 + 1)] if vertical else [(x0 - 1, v), (x1 + 1, v)])
            for t in tiles:
                s = line.intersection(t.boundary)
                for q in getattr(s, 'geoms', [s]):
                    if q.geom_type != 'LineString' or q.length < 3 * KEY['end'] + 6:
                        continue
                    b = t.bounds
                    if (b[2] if vertical else b[3]) - v > 1e-6:          # seen once, from the tile before the seam
                        continue
                    for f in ((.5,) if q.length < 70 else (.22, .78)):
                        p = q.interpolate(f, normalized=True)
                        out.append((p.x, p.y, 0. if vertical else 90.))
    return out


def check(p):
    need = KEY['high'] + ROOM + KEY['skin'] + p.relief
    if p.keys and p.thickness < need - 1e-9:
        raise ValueError(f'Pavimento troppo sottile per gli incastri: serve uno spessore di almeno {need:.1f} mm, oppure togli gli incastri.')


def build(p, ratio, fits, bed=None, holes=(), name=None, position=(0., 0.), turn=0., gates=None, bring=None):
    """Parts of a paving. ``holes`` = (x, y, radius) through it; ``gates`` = sides of a kerbed square where roads arrive;
    ``bring`` = open ends that come with their key (None: half of them, the neighbour brings the others)."""
    import cadquery as cq
    S = Sheet(p, ratio, gates)
    check(p)
    tiles, X, Y = _tiles(S.area, bed)
    seams = _seam_keys(S.area, X, Y, tiles)
    joins = seams + [(x, y, a) for (x, y), a in S.ends] if p.keys else []
    skirt = [q.buffer(p.joint, quad_segs=6) for q in [Point(x, y).buffer(r) for x, y, r in holes]]
    kerbs = S.kerb_cells()
    walk = S.area.difference(shapely.union_all([k.buffer(1e-6, join_style='mitre') for k in kerbs])) if kerbs else S.area
    cells = S.cells(walk)
    g, out = N.rng(p.seed, 'levels'), []
    level = {id(c): p.thickness - g.random() * p.wear * .45 * p.relief for c in cells}
    socket = key_socket(fits.get('press'))
    for t_i, t in enumerate(tiles):
        inner = t.buffer(-p.joint / 2 + 1e-9, join_style='mitre')
        shapely.prepare(inner)
        stones = []
        for group, high in ((cells, None), (kerbs, p.thickness + S.kh)):
            for c in group:
                if not shapely.intersects(inner, c):
                    continue
                z = high or level[id(c)]
                c = c.intersection(t)
                for h in skirt:
                    c = c.difference(h)
                for q in getattr(c, 'geoms', [c]):
                    q = _simple(q, p.joint, .35 * MIN_STONE ** 2) if q.geom_type == 'Polygon' else None
                    if q is not None:
                        stones.append((q, z))
        if len(stones) > MAX_STONES:
            raise ValueError(f'Troppe pietre in un pezzo ({len(stones)}, massimo {MAX_STONES}): usa pietre più grandi o pezzi più piccoli.')
        s = slab(t, stones, p.thickness, p.relief)
        tools = [cq.Solid.makeCylinder(r, p.thickness + S.kh + 2, cq.Vector(x, y, -1)) for x, y, r in holes if t.intersects(Point(x, y).buffer(r))]
        for x, y, a in joins:
            if t.distance(Point(x, y)) < 1e-6:
                tools.append(_placed(socket, x, y, a))
        label = (name or 'Pavimentazione') + (f' · {t_i + 1}' if len(tiles) > 1 else '')
        out.append(part(label, single(cut(s, tools, 'incastri del pavimento'), 'Pavimentazione'), COLORS[p.pattern], 'scenery_paving'))
        b = t.bounds
        w = .5 ** .5 if p.shape == 'round' and len(tiles) == 1 else 1.
        m, h = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), ((b[2] - b[0]) / 2 * w - S.kw, (b[3] - b[1]) / 2 * w - S.kw)
        if min(h) > 3:
            out[-1]['snap_faces'] = [dict(face='+Z', label=label, inset=0., area=[round(v, 3) for v in (m[0] - h[0], m[0] + h[0], m[1] - h[1], m[1] + h[1])], level=p.thickness)]
        out[-1]['ground'] = True
    key = key_shape()
    ends = range((len(S.ends) + 1) // 2) if bring is None else bring
    for x, y, a in seams * bool(joins) + [(*S.ends[i][0], S.ends[i][1]) for i in ends if joins]:
        k = part('Chiave a farfalla', key, KEY_COLOR, 'scenery_key', (x, y, 0.))
        k['rotation'] = [0, 0, math.radians(a)]
        k['assembly_pose']['rotation'] = list(k['rotation'])
        out.append(k)
    return moved(out, (*position, 0.), turn), len(joins)


def moved(parts, position, turn):
    """The same parts turned around the origin and carried to ``position``."""
    if not (turn or any(position)):
        return parts
    a = math.radians(turn)
    for p in parts:
        x, y, z = p['position']
        p['position'] = [position[0] + x * math.cos(a) - y * math.sin(a), position[1] + x * math.sin(a) + y * math.cos(a), position[2] + z]
        p['rotation'] = [p['rotation'][0], p['rotation'][1], p['rotation'][2] + a]
        p['assembly_pose'] = {'position': list(p['position']), 'rotation': list(p['rotation'])}
    return parts
