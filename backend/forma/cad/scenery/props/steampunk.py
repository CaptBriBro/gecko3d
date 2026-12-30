"""Steampunk harbour: copper pipes that join, a pipe wall, boiler, chimney, gears that turn, gauge, pier and crane.

The pipe section (round above, 45 degrees below, flat on the bed) lets every pipe print lying down without supports.
"""
from __future__ import annotations

import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ...mechanisms import MechanismKernel
from ..furniture import LED_BODY
from ..shapes import block as brick, cq, peg_tube, revolve, turned
from ..solids import circle, cut, fuse, ring_solid, rod, single
from .registry import PIN_DEEP, check, count, light, mm, pct, pick, piece

COPPER, BRASS, IRON, DARK_IRON, BRICK, WOOD, AMBER, STEAM = '#b87333', '#c9a14a', '#4b5058', '#2f3238', '#8c4a32', '#6e4a2c', '#ffb340', '#e8eef2'
METAL = [('copper', 'Rame'), ('brass', 'Ottone'), ('iron', 'Ferro')]
TONE = dict(copper=COPPER, brass=BRASS, iron=IRON)
metal = lambda default='copper': pick('color', 'Metallo', default, METAL)


# ---------------------------------------------------------------- flat shapes turned into solids
def slab(poly, z0, z1):
    """Prism on a shapely polygon (x, y), holes included."""
    wire = lambda ring: cq.Wire.makePolygon([cq.Vector(x, y, z0) for x, y in list(ring.coords)[:-1]], close=True)
    return cq.Solid.extrudeLinear(wire(poly.exterior), [wire(q) for q in poly.interiors], cq.Vector(0, 0, z1 - z0))


def side(poly, y0, y1):
    """Prism along Y on a shapely polygon (x, z): a front view."""
    return slab(poly, 0, y1 - y0).rotate((0, 0, 0), (1, 0, 0), 90).translate(cq.Vector(0, y1, 0))


def disc(x, y, r, n=32):
    return Polygon([(px, py) for px, py, _ in circle(r, 0, n, (x, y))])


# ---------------------------------------------------------------- pipes
def section(R, drop, n=12):
    """Cross section (across, up) around the axis: round, then 45 degrees down to a flat ``drop`` under the axis."""
    a = [-math.pi / 4 + 1.5 * math.pi * i / n for i in range(n + 1)]
    low = max(.05, math.sqrt(2) * R - drop)
    return [(R * math.cos(t), R * math.sin(t)) for t in a] + [(-low, -drop), (low, -drop)]


def tube(stations, drop, hc):
    """Pipe through ``stations`` (x, y, heading, radius) with its axis ``hc`` above the floor."""
    return ring_solid([[(x - math.sin(h) * u, y + math.cos(h) * u, hc + w) for u, w in section(R, drop)] for x, y, h, R in stations])


def straight(a, b, R, drop, hc):
    h = math.atan2(b[1] - a[1], b[0] - a[0])
    return tube([(a[0], a[1], h, R), (b[0], b[1], h, R)], drop, hc)


def rounded(points, bend, step=15):
    """Stations (x, y, heading) of a path with right-angle corners rounded by ``bend``."""
    head = lambda a, b: math.atan2(b[1] - a[1], b[0] - a[0])
    out = [(*points[0], head(points[0], points[1]))]
    for a, b, c in zip(points, points[1:], points[2:]):
        h0, h1 = head(a, b), head(b, c)
        turn = math.remainder(h1 - h0, 2 * math.pi)
        r = min(bend, .98 * math.dist(a, b) / 2, .98 * math.dist(b, c) / 2)
        t = r * math.tan(abs(turn) / 2)
        start = (b[0] - t * math.cos(h0), b[1] - t * math.sin(h0))
        s = math.copysign(1, turn)
        cx, cy = start[0] - s * r * math.sin(h0), start[1] + s * r * math.cos(h0)
        for i in range(int(90 / step) + 1):
            h = h0 + turn * i / int(90 / step)
            out.append((cx + s * r * math.sin(h), cy - s * r * math.cos(h), h))
    out.append((*points[-1], head(points[-2], points[-1])))
    return out


def path_tube(points, R, drop, hc, bend):
    st = []
    for x, y, h in rounded(points, bend):
        if not st or math.dist(st[-1][:2], (x, y)) > .05:
            st.append((x, y, h, R))
    return tube(st, drop, hc)


def along(x, y, angle, prism):
    """A solid built along +X from the origin, moved to ``(x, y)`` facing ``angle`` degrees."""
    return prism.rotate((0, 0, 0), (0, 0, 1), angle).translate(cq.Vector(x, y, 0))


def pipe_size(D):
    r = D / 2
    return dict(r=r, R=1.38 * r, ft=max(2.4, .3 * r), tw=.45 * r, tl=max(4., .7 * r), arm=1.6 * D)


def flange(s, x, y, angle, bolts=True):
    """Flange whose face is at (x, y) looking towards ``angle``; with the bolt heads on its back."""
    r, R, ft = s['r'], s['R'], s['ft']
    out = [straight((-ft, 0), (0, 0), R, r, r)]
    if bolts:
        q, b = 1.19 * r, max(.7, .15 * r)
        for a in (20, 90, 160):
            u, w = q * math.cos(math.radians(a)), q * math.sin(math.radians(a))
            out.append(cq.Solid.makeCylinder(b, 1.2, cq.Vector(-ft - .9, u, r + w)  , cq.Vector(1, 0, 0)))
    return [along(x, y, angle, o) for o in out]


def tongue_outline(s):
    r, tw = s['r'], s['tw']
    return Polygon([(-tw, 0), (tw, 0), (tw, 1.15 * r), (.45 * tw, 1.15 * r + .55 * tw), (-.45 * tw, 1.15 * r + .55 * tw), (-tw, 1.15 * r)])


def _yz(poly, x0, x1):
    """Prism along X from a (y, z) polygon."""
    return ring_solid([[(x, y, z) for y, z in list(poly.exterior.coords)[:-1]] for x in (x0, x1)])


def socket(s, k, x, y, angle):
    """Hole in the face at (x, y): open underneath, so the tongue of the next pipe slides in."""
    hole = tongue_outline(s).buffer(k.gap, join_style=2)
    hole = unary_union([hole, box(-s['tw'] - k.gap, -1, s['tw'] + k.gap, 1)])
    return along(x, y, angle, _yz(hole, -s['tl'] - .5, .5))


def tongue(s, x, y, angle):
    t = tongue_outline(s)
    L, c = s['tl'], .5
    tip = t.buffer(-c, join_style=2).intersection(box(-99, 0, 99, 99))
    tip = tip if len(tip.exterior.coords) == len(t.exterior.coords) else t
    body = _yz(t, -.6, L - c)
    end = _lead(t, tip, L - c, L)
    return along(x, y, angle, single(fuse(body, [end], 'linguetta'), 'Linguetta'))


def _lead(a, b, x0, x1):
    """Chamfered tip between two outlines with the same corners."""
    A, B = list(a.exterior.coords)[:-1], list(b.exterior.coords)[:-1]
    if len(A) != len(B):
        B = A
    start = lambda P: P[min(range(len(P)), key=lambda i: (P[i][0] + P[i][1] * .01)):] + P[:min(range(len(P)), key=lambda i: (P[i][0] + P[i][1] * .01))]
    return ring_solid([[(x, y, z) for y, z in start(P)] for x, P in ((x0, A), (x1, B))])


def joined_ends(body_parts, ends, s, k, what, bolts=True):
    """Fuses pipes and flanges, then cuts the sockets and adds the tongues. ``ends``: (x, y, angle, male)."""
    adds = list(body_parts)
    for x, y, a, _ in ends:
        adds += flange(s, x, y, a, bolts)
    body = fuse(adds[0], adds[1:], what)
    holes = [socket(s, k, x, y, a) for x, y, a, male in ends if not male]
    body = cut(body, holes, what)
    body = fuse(body, [tongue(s, x, y, a) for x, y, a, male in ends if male], what)
    return single(body, what)


def handwheel(Rw, thick=2.4, spokes=4):
    rim = disc(0, 0, Rw).difference(disc(0, 0, Rw - max(1.6, .2 * Rw)))
    bars = [LineString([(0, 0), ((Rw - .8) * math.cos(a), (Rw - .8) * math.sin(a))]).buffer(max(.8, .1 * Rw), cap_style=2) for a in (2 * math.pi * i / spokes for i in range(spokes))]
    return slab(unary_union([rim, disc(0, 0, max(3.4, .32 * Rw))] + bars), 0, thick)


PIPE_SHAPES = [('straight', 'Tubo dritto'), ('elbow', 'Gomito a 90°'), ('tee', 'Raccordo a T'), ('cross', 'Croce'), ('valve', 'Valvola con volantino'), ('cap', 'Tappo')]


def pipe_notes(v, k):
    n = ['Si stampano coricati, con il fondo piatto sul piatto: nessun supporto.', 'Tubi dello stesso diametro si uniscono: la linguetta entra nella sede del pezzo accanto, di fianco.']
    return n + (['Il volantino si stampa capovolto, con il perno in alto.'] if v.shape == 'valve' else [])


@piece('pipe', 'Tubo componibile', 'steampunk', 'Dritto, gomito, T, croce, valvola o tappo: si incastrano tra loro',
       [pick('shape', 'Pezzo', 'straight', PIPE_SHAPES), pick('size', 'Diametro', '14', [('10', 'Sottile, 10 mm'), ('14', 'Medio, 14 mm'), ('20', 'Grosso, 20 mm')]),
        mm('length', 'Lunghezza', 60, 30, 200, 5, when={'shape': ['straight', 'valve']}), pick('turn', 'Gira verso', 'left', [('left', 'Sinistra'), ('right', 'Destra')], when={'shape': 'elbow'}),
        pick('end', 'Attacco del tappo', 'female', [('female', 'Con la sede'), ('male', 'Con la linguetta')], when={'shape': 'cap'}),
        pick('finish', 'Finitura', 'bolts', [('bolts', 'Flange con bulloni'), ('rings', 'Con anelli di rinforzo'), ('plain', 'Liscio')]), metal()],
       steps=lambda v, k: ['Accosta i pezzi infilando la linguetta nella sede.'] + (['Infila il volantino nel foro in cima alla valvola: gira.'] if v.shape == 'valve' else []),
       notes=pipe_notes, seeded=False)
def pipe(v, k):
    s = pipe_size(float(v.size))
    r, R, ft, a = s['r'], s['R'], s['ft'], s['arm']
    bolts, color = v.finish == 'bolts', TONE[v.color]
    run = lambda p, q: straight(p, q, r, r, r)
    ring = lambda x, y, ang: along(x, y, ang, tube([(-1.8, 0, 0, r), (-.8, 0, 0, 1.18 * r), (.8, 0, 0, 1.18 * r), (1.8, 0, 0, r)], r, r))
    bodies, extra = [], []
    if v.shape in ('straight', 'valve'):
        L = max(v.length, 2.6 * float(v.size)) if v.shape == 'valve' else v.length
        h = L / 2
        ends = [(-h, 0, 180, False), (h, 0, 0, True)]
        bodies = [run((-h, 0), (h, 0))]
        if v.finish == 'rings' and v.shape == 'straight':
            n = max(1, round(L / 40))
            bodies += [ring(-h + L * (i + 1) / (n + 1), 0, 0) for i in range(n)]
    elif v.shape == 'elbow':
        t = 1 if v.turn == 'left' else -1
        ends = [(-a * .6, -t * a * .4, 180, False), (a * .4, t * a * .6, 90 * t, True)]
        pts = [(-a * .6, -t * a * .4), (a * .4, -t * a * .4), (a * .4, t * a * .6)]
        bodies = [path_tube(pts, r, r, r, .72 * a)]
        if v.finish == 'rings':
            c = (a * .4 - .72 * a, -t * a * .4 + t * .72 * a)
            q = math.radians(-45 * t)
            bodies.append(ring(c[0] + .72 * a * math.cos(q), c[1] + .72 * a * math.sin(q), 45 * t))
    elif v.shape in ('tee', 'cross'):
        ends = [(-a, 0, 180, False), (a, 0, 0, True), (0, a, 90, True)] + ([(0, -a, -90, False)] if v.shape == 'cross' else [])
        bodies = [run((-a, 0), (a, 0)), run((0, -a if v.shape == 'cross' else 0), (0, a)), turned([(1.2 * r, 0), (1.2 * r, 1.7 * r), (.5 * r, 2.3 * r)], 8)]
    else:
        male = v.end == 'male'
        L = max(12., s['tl'] + ft + 3)
        ends = [(-L / 2, 0, 180, male)]
        bodies = [tube([(-L / 2, 0, 0, r), (L / 2 - .4 * r, 0, 0, r), (L / 2 - .15 * r, 0, 0, .92 * r), (L / 2, 0, 0, .76 * r)], r, r)]
        if v.finish == 'rings':
            bodies.append(ring(1., 0, 0))
    tools = []
    if v.shape == 'valve':
        bodies.append(tube([(-1.1 * r - 2, 0, 0, r), (-.5 * r - 1, 0, 0, 1.36 * r), (.5 * r + 1, 0, 0, 1.36 * r), (1.1 * r + 2, 0, 0, r)], r, r))
        sr = max(2., .3 * r)
        top = 2.36 * r + 4
        bodies.append(turned([(sr + 2.4, r), (sr + 2.4, top - 1), (sr + 1.6, top)], 8))
        deep = min(9., top - .8 * r)
        tools.append(ring_solid([circle(sr + k.gap, top - deep, 20, outside=True), circle(sr + k.gap, top + 1, 20, outside=True)]))
        wheel = handwheel(max(7., 1.35 * r))
        stem = peg_tube(sr, -(deep - .4), .3)
        extra.append(k.part('Tubo · volantino', single(fuse(wheel, [stem], 'volantino'), 'Volantino'), '#b5342b', at=(0, 0, top), print_frame=[180, 0, 0]))
    body = joined_ends(bodies, ends, s, k, 'tubo', bolts)
    if tools:
        body = single(cut(body, tools, 'valvola'), 'Valvola')
    return [k.part('Tubo', body, color)] + extra


# ---------------------------------------------------------------- a whole wall (or floor) of pipes
def stud(x, y, z0, z1, Rw, stem):
    """Wheel or dial on a stem that widens at 45 degrees: stands out without supports. Returns the solid and its top."""
    z1 = max(z1, z0 + Rw - stem + 1.)
    return revolve([(0, z0), (stem, z0), (stem, z1 - (Rw - stem) - .2), (Rw, z1 - .2), (Rw, z1 + 1.6), (0, z1 + 1.6)]).translate(cq.Vector(x, y, 0)), z1 + 1.6


def wheel_marks(x, y, z, Rw):
    """Windows engraved between the spokes."""
    hub = max(1.6, .3 * Rw)
    ring = disc(x, y, Rw - 1.3).difference(disc(x, y, hub))
    for a in (0, 90):
        q = math.radians(a)
        ring = ring.difference(LineString([(x - Rw * math.cos(q), y - Rw * math.sin(q)), (x + Rw * math.cos(q), y + Rw * math.sin(q))]).buffer(.7))
    return [slab(p, z - 1., z + 1) for p in getattr(ring, 'geoms', [ring]) if p.area > 1]


def dial_marks(x, y, z, Rw, g):
    """Face of a gauge: ring, ticks and a needle engraved."""
    marks = []
    for i in range(7):
        a = math.radians(-30 + 40 * i)
        marks.append(LineString([(x + (Rw - 2.4) * math.cos(a), y + (Rw - 2.4) * math.sin(a)), (x + (Rw - 1.2) * math.cos(a), y + (Rw - 1.2) * math.sin(a))]).buffer(.3, cap_style=2))
    a = math.radians(30 + 120 * g.random())
    marks.append(unary_union([LineString([(x, y), (x + (Rw - 2.6) * math.cos(a), y + (Rw - 2.6) * math.sin(a))]).buffer(.45), disc(x, y, 1., 10)]))
    return [slab(m, z - .6, z + 1) for m in marks]


@piece('pipework', 'Parete di tubi', 'steampunk', 'Groviglio di tubi di rame con volantini, manometri e serbatoi, mai uguale',
       [pick('layout', 'Messa', 'wall', [('wall', 'Parete in piedi'), ('floor', 'Piastra a terra')]), mm('width', 'Larghezza', 100, 50, 240, 5), mm('height', 'Altezza o profondità', 70, 40, 180, 5),
        count('pipes', 'Quanti tubi', 5, 2, 9), count('wheels', 'Volantini', 2, 0, 5), count('gauges', 'Manometri', 2, 0, 4), check('tank', 'Serbatoio', True), metal()],
       steps=lambda v, k: ['È un pezzo solo: accostane più di uno per fare un muro industriale.'],
       notes=lambda v, k: ['Si stampa coricato sulla schiena, senza supporti.'])
def pipework(v, k):
    g = k.rng('pipework')
    W, H, T = v.width, v.height, 3.
    w, h = W / 2, H / 2
    adds = [slab(box(-w, -h, w, h).buffer(-2).buffer(2), 0, T)]
    top = T - .2
    lanes = []
    for i in range(v.pipes):
        R = 2.2 + 2.6 * g.random() * min(1., H / 80)
        hc = top + R
        m = 1.45 * R + 1
        lo, hi = -h + m, h - m
        y0 = lo + (hi - lo) * ((i + .2 + .6 * g.random()) / v.pipes)
        y1 = lo + (hi - lo) * g.random()
        x0, x1 = -w + 2, w - 2
        xm = x0 + 3 * R + (x1 - x0 - 6 * R) * g.random()
        if abs(y1 - y0) < 4.5 * R:
            y1 = y0
        vertical = i % 3 == 2
        if vertical:
            xv = -w + m + (W - 2 * m) * g.random()
            pts = [(xv, -h + 2), (xv, h - 2)]
        else:
            pts = [(x0, y0), (x1, y0)] if y1 == y0 else [(x0, y0), (xm, y0), (xm, y1), (x1, y1)]
        adds.append(path_tube(pts, R, R, hc, 2.3 * R))
        s = dict(r=R, R=1.38 * R, ft=2.)
        for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            a = math.atan2(p[1] - q[1], p[0] - q[0])
            adds.append(straight((p[0] - 2 * math.cos(a), p[1] - 2 * math.sin(a)), p, 1.38 * R, R, hc))
            adds.append(straight((p[0] - 6 * math.cos(a), p[1] - 6 * math.sin(a)), (p[0] - 4.6 * math.cos(a), p[1] - 4.6 * math.sin(a)), 1.25 * R, R, hc))
        # straight stretches where something can sit
        for p, q in zip(pts, pts[1:]):
            if math.dist(p, q) > 8 * R:
                lanes.append((p, q, R, hc))
    taken = []

    def spot(Rw):
        for _ in range(60):
            p, q, R, hc = lanes[int(g.random() * len(lanes))]
            t = .12 + .76 * g.random()
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            if abs(x) < w - Rw - .5 and abs(y) < h - Rw - .5 and all(math.hypot(x - a, y - b) > Rw + c + 1 for a, b, c in taken):
                taken.append((x, y, Rw))
                return x, y, R, hc
        return None
    cuts = []
    if v.tank and W > 60 and H > 45:
        R = min(13., .17 * H)
        L = min(.45 * W, 46.)
        x, y = -w + 6 + (W - L - 12) * g.random() + L / 2, (h - R - 4) * (2 * g.random() - 1) * .6
        hc = top + R * .8
        st = [(x - L / 2, y, 0, .75 * R), (x - L / 2 + .3 * R, y, 0, R), (x + L / 2 - .3 * R, y, 0, R), (x + L / 2, y, 0, .75 * R)]
        adds.append(tube(st, R * .8, hc))
        for t in (-.28, .28):
            adds.append(tube([(x + t * L - 2, y, 0, R), (x + t * L - .8, y, 0, R + 1.1), (x + t * L + .8, y, 0, R + 1.1), (x + t * L + 2, y, 0, R)], R * .8, hc))
        taken.append((x, y, L / 2))
    if lanes:
        for i in range(v.wheels):
            Rw = 6 + 3 * g.random()
            got = spot(Rw)
            if got:
                x, y, R, hc = got
                solid, z = stud(x, y, hc, hc + R + 2.5, Rw, 2.2)
                adds.append(solid)
                cuts += wheel_marks(x, y, z, Rw)
        for i in range(v.gauges):
            Rw = 5.5 + 2 * g.random()
            got = spot(Rw)
            if got:
                x, y, R, hc = got
                solid, z = stud(x, y, hc, hc + R + 1.5, Rw, 2.6)
                adds.append(solid)
                cuts += dial_marks(x, y, z, Rw, g)
    body = fuse(adds[0], adds[1:], 'parete di tubi')
    body = cut(body, cuts, 'incisioni')
    if v.layout == 'floor':
        return [k.part('Parete di tubi', single(body, 'Parete di tubi'), TONE[v.color], pins=[(-w + 7, -h + 7), (w - 7, h - 7)])]
    # stand it up: relief towards -Y, with a ledge to stay upright
    body = body.rotate((0, 0, 0), (1, 0, 0), 90).translate(cq.Vector(0, 5., h))
    ledge = brick(-w + 2, w - 2, -7., 4., 0., 7.)
    body = single(fuse(body, [ledge], 'parete di tubi'), 'Parete di tubi')
    return [k.part('Parete di tubi', body, TONE[v.color], print_frame=[-90, 0, 0], pins=[(-w + 10, -2.5), (w - 10, -2.5)])]


# ---------------------------------------------------------------- boiler
def capsule(R, L, bands):
    """Profile of a riveted tank from z = -L/2 to L/2 with shallow domed ends."""
    d = .38 * R
    out = [(0, -L / 2), (.55 * R, -L / 2 + .06 * d), (.85 * R, -L / 2 + .4 * d), (R, -L / 2 + d)]
    for z in bands:
        out += [(R, z - 2.2), (R + 1.2, z - 1), (R + 1.2, z + 1), (R, z + 2.2)]
    out += [(R, L / 2 - d), (.85 * R, L / 2 - .4 * d), (.55 * R, L / 2 - .06 * d), (0, L / 2)]
    return revolve(out)


def rivet(at, direction):
    d = cq.Vector(*direction).normalized()
    a = (cq.Vector(0, 0, 1) if abs(d.z) < .9 else cq.Vector(1, 0, 0)).cross(d).normalized()
    b, o = d.cross(a), cq.Vector(*at)
    ring = lambda r, h: [(o + d * h + a * (r * math.cos(t)) + b * (r * math.sin(t))).toTuple() for t in (.23 + math.pi * i / 3 for i in range(6))]
    return ring_solid([ring(.83, -.57), ring(.47, .77)])


def boiler_sizes(v):
    R = v.diameter / 2
    rw = min(.45 * R, 11.)
    return R, rw


@piece('boiler', 'Caldaia', 'steampunk', 'Serbatoio rivettato con manometro e oblò da illuminare',
       [pick('shape', 'Forma', 'vertical', [('vertical', 'In piedi'), ('horizontal', 'Coricata')]), mm('diameter', 'Diametro', 40, 26, 90), mm('height', 'Altezza o lunghezza', 62, 36, 180),
        count('bands', 'Fasce con rivetti', 2, 0, 4), check('window', 'Oblò con vetro', True), check('gauge', 'Manometro', True), check('pipes', 'Tubi ai lati', True), light('5'), metal()],
       steps=lambda v, k: ([('Infila il vetro nell’oblò, da davanti.')] if v.window else []) + (['Spingi il LED da sotto nel foro: i fili escono dalla scanalatura sul retro.'] if v.window and v.led != '0' else []) + (['La caldaia è pronta.'] if not v.window else []),
       notes=lambda v, k: ['Si stampa in piedi senza supporti.'] + (['Il vetro in materiale trasparente color ambra, coricato.'] if v.window else []) + (['La luce c’è solo se c’è l’oblò.'] if v.led != '0' and not v.window else []))
def boiler(v, k):
    g = k.rng('boiler')
    R, rw = boiler_sizes(v)
    H = v.height
    led = int(v.led) if v.window else 0
    seat = LED_BODY[led] if led else (0., 0., 0.)
    adds, cuts = [], []
    wall = 2.4
    if v.shape == 'vertical':
        base = 5.
        zb = [base + 8 + (H - base - 13) * i / max(1, v.bands - 1) for i in range(v.bands)] if v.bands > 1 else [H - 5.] * v.bands
        prof = [(R + 3, 0), (R + 3, base - 2), (R, base + 1)]
        for z in zb:
            prof += [(R, z - 2.2), (R + 1.2, z - 1), (R + 1.2, z + 1), (R, z + 2.2)]
        top = H + .52 * R
        ch = max(3.4, .2 * R)
        prof += [(R, H + 3), (.86 * R, H + .25 * R + 3), (.55 * R, top + 1), (ch, top + 2), (ch, top + 8), (ch + 1.6, top + 9.6), (ch + 1.6, top + 12), (ch - 1.4, top + 12), (ch - 1.4, top + 6)]
        adds.append(revolve([(0, 0)] + prof + [(0, top + 6)]))
        for z in zb:
            n = int(2 * math.pi * R / max(7., .3 * R))
            for i in range(n):
                a = 2 * math.pi * (i + .5) / n
                adds.append(rivet(((R + 1.2) * math.cos(a), (R + 1.2) * math.sin(a), z), (math.cos(a), math.sin(a), 0)))
        zw = max(base + rw + 8, .45 * H)
        yf = -R
    else:
        L = max(H, 1.3 * v.diameter)
        hc = R + max(7., .2 * R)
        bands = [-L * .32 + L * .64 * i / max(1, v.bands - 1) for i in range(v.bands)] if v.bands > 1 else [-L * .3] * v.bands
        tank = capsule(R, L, bands).rotate((0, 0, 0), (0, 1, 0), 90).translate(cq.Vector(0, 0, hc))
        adds.append(tank)
        adds.append(brick(-L / 2 + .1 * R, L / 2 - .1 * R, -.72 * R, .72 * R, 0, hc - .55 * R))
        for x in (-L * .21, L * .21):
            adds.append(brick(x - 3.5, x + 3.5, -.92 * R, .92 * R, 0, hc - .55 * R))
        for x in bands:
            for i in range(7):
                a = math.radians(11 + 158 * i / 6)
                adds.append(rivet((x, (R + 1.2) * math.cos(a), hc + (R + 1.2) * math.sin(a)), (0, math.cos(a), math.sin(a))))
        dr = max(5., .34 * R)
        z = hc + R
        adds.append(revolve([(0, z - .5 * R), (dr, z - .5 * R), (dr, z + 4), (.8 * dr, z + 4 + .5 * dr), (.3 * dr, z + 4 + .8 * dr), (0, z + 4 + .8 * dr)]).translate(cq.Vector(.22 * L, 0, 0)))
        ch = max(3.2, .17 * R)
        adds.append(revolve([(0, z - .5 * R), (ch, z - .5 * R), (ch, z + 10), (ch + 1.5, z + 11.5), (ch + 1.5, z + 14), (ch - 1.4, z + 14), (ch - 1.4, z + 8), (0, z + 8)]).translate(cq.Vector(-.25 * L, 0, 0)))
        zw = hc - .05 * R
        yf = -R
    face = yf - 2.2                                             # front of the porthole
    e = k.gap
    if v.window:
        adds.append(_boss(rw + 2.8, face, -R * .55, zw))
        deep = 3.4
        cuts.append(cq.Solid.makeCylinder(rw, deep + .2 if not led else -face, cq.Vector(0, face - .1, zw), cq.Vector(0, 1, 0)))
    if led:
        d, long, rim = seat
        if v.shape == 'vertical':
            Rc = R - wall
            zf = max(long + 1.6, zw - rw - 4)
            hi = max(zf + 4, min(H - 2, zw + rw + 6))
            cuts.append(revolve([(0, zf), (Rc, zf), (Rc, hi), (.3, hi + Rc - .3), (0, hi + Rc - .3)]) if hi + Rc < H + .25 * R else revolve([(0, zf), (Rc, zf), (Rc, H - .6 * Rc), (.45 * Rc, H - .05 * Rc), (0, H - .05 * Rc)]))
        else:
            Rc = R - wall - 1.
            zf = hc - Rc
            zf = max(zf, long + 1.6)
            zt = min(R - 2., 1.4 * Rc)                          # pointed ceiling, cut short under the top of the tank
            prof = [(Rc * math.cos(a), Rc * math.sin(a)) for a in (math.radians(-225 + 270 * i / 16) for i in range(17))] + [(Rc * math.sqrt(2) - zt, zt), (zt - Rc * math.sqrt(2), zt)]
            cuts.append(common_box(ring_solid([[(x, y, hc + z) for y, z in prof] for x in (-rw - 3, rw + 3)]), zf))
        cuts += [cq.Solid.makeCylinder(d / 2 + e, zf + 1, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(rim / 2 + e, max(1.5, zf - 1.6) + .5, cq.Vector(0, 0, -.5)),
                 brick(-1.5, 1.5, 0, R + 20, -.5, 2.2)]
    if v.gauge:
        rg = min(.3 * R, 8.)
        ang = 44 if v.shape == 'vertical' else 0
        gx = 0 if v.shape == 'vertical' else (max(max(H, 1.3 * v.diameter) * .24, rw + rg + 2.6) if v.window else 0)
        gz = min(H - rg - 3, zw + .45 * rw + rg) if v.shape == 'vertical' else zw
        y = -R - 2.6
        boss = _boss(rg, y, -R * .6, gz)
        marks = [m.rotate((0, 0, 0), (1, 0, 0), 90).translate(cq.Vector(0, y, gz)) for m in dial_marks(0, 0, 0, rg, g)]
        boss = cut(boss, marks, 'quadrante')
        adds.append(boss.rotate((0, 0, 0), (0, 0, 1), ang).translate(cq.Vector(gx, 0, 0)))
    if v.pipes:
        pr = max(2.2, .12 * R)
        if v.shape == 'vertical':
            for sgn, zt in ((-1, .72 * H), (1, .45 * H)):
                x = sgn * (R + pr + 1.6)
                elbow = cq.Vector(x, 0, zt)
                inner = (sgn * (R - 3), 0, zt + (abs(x) - R + 3))
                adds += [rod(pr, (x, 0, 0), (x, 0, zt)), cq.Solid.makeSphere(pr, elbow, angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360), rod(pr, (x, 0, zt), inner),
                         turned([(pr + 1.6, 0), (pr + 1.6, 1.8), (pr, 3.4)]).translate(cq.Vector(x, 0, 0))]
        else:
            L = max(H, 1.3 * v.diameter)
            y = R + pr + 1
            zt = hc + .2 * R
            for x in (-L * .2, L * .12):
                adds += [rod(pr, (x, y, 0), (x, y, zt)), cq.Solid.makeSphere(pr, cq.Vector(x, y, zt), angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360), rod(pr, (x, y, zt), (x, R * .5, zt + y - R * .5)),
                         turned([(pr + 1.6, 0), (pr + 1.6, 1.8), (pr, 3.4)]).translate(cq.Vector(x, y, 0))]
    body = fuse(adds[0], adds[1:], 'caldaia')
    body = single(cut(body, cuts, 'caldaia'), 'Caldaia')
    pins = [(-max(H, 1.3 * v.diameter) * .36, -.45 * R), (max(H, 1.3 * v.diameter) * .36, .45 * R)] if v.shape == 'horizontal' else [(-.62 * R, .3 * R), (.62 * R, .3 * R)]
    out = [k.part('Caldaia', body, TONE[v.color], pins=pins)]
    if v.window:
        glass = fuse(cq.Solid.makeCylinder(rw + 1.6, 1.4, cq.Vector(0, face - 1.4, zw), cq.Vector(0, 1, 0)), [cq.Solid.makeCylinder(rw - e, 3.2, cq.Vector(0, face - .1, zw), cq.Vector(0, 1, 0))], 'vetro')
        lines = [brick(-rw - 3, rw + 3, face - 2, face - .9, zw - .5, zw + .5), brick(-.5, .5, face - 2, face - .9, zw - rw - 3, zw + rw + 3)]
        out.append(k.part('Caldaia · vetro', single(cut(glass, lines, 'vetro'), 'Vetro'), AMBER, 'scenery_glass', print_frame=[90, 0, 0]))
    return out


def common_box(shape, z0):
    """What of ``shape`` is above ``z0``."""
    b = shape.BoundingBox()
    return single(cut(shape, [brick(b.xmin - 1, b.xmax + 1, b.ymin - 1, b.ymax + 1, b.zmin - 1, z0)]), 'Cavità') if b.zmin < z0 else shape


def _boss(r, y0, y1, z):
    """Round boss looking to the front, with a pointed chin so that it prints upright."""
    prof = [(r * math.cos(a), r * math.sin(a)) for a in (math.radians(-45 + 270 * i / 24) for i in range(25))] + [(0, -r * math.sqrt(2))]
    return ring_solid([[(x, y, z + w) for x, w in prof] for y in (y0, y1)])


# ---------------------------------------------------------------- chimney
def stack(v):
    R = v.diameter / 2
    top = R * (1 - .28 * v.taper)
    return R, top, max(1.6, top - 2.2)


@piece('chimney', 'Ciminiera', 'steampunk', 'Canna con anelli, corona e sbuffo di vapore luminoso',
       [pick('style', 'Stile', 'iron', [('iron', 'Ferro rivettato'), ('brick', 'Mattoni ottagonali'), ('copper', 'Rame liscio')]), mm('height', 'Altezza', 75, 30, 220), mm('diameter', 'Diametro alla base', 24, 14, 60),
        pct('taper', 'Si stringe verso l’alto', .6), count('rings', 'Anelli', 3, 0, 6), pick('crown', 'Cima', 'flare', [('flare', 'Allargata'), ('points', 'A punte'), ('flat', 'Semplice')]), check('steam', 'Sbuffo di vapore', True), light('5')],
       steps=lambda v, k: (['Infila lo sbuffo di vapore nella bocca della ciminiera.'] if v.steam else []) + (['Spingi il LED da sotto: la luce sale nella canna fino al vapore.'] if v.led != '0' else []) + (['La ciminiera è pronta.'] if not v.steam and v.led == '0' else []),
       notes=lambda v, k: ['Si stampa in piedi senza supporti.'] + (['Lo sbuffo in materiale trasparente o bianco, con poco riempimento.'] if v.steam else []))
def chimney(v, k):
    g = k.rng('chimney')
    R, rt, bore = stack(v)
    H = v.height
    at = lambda z: R + (rt - R) * z / H
    sides = 8 if v.style == 'brick' else 0
    base = max(5., .08 * H)
    prof = [(R + 3.5, 0), (R + 3.5, base), (at(base + 3.5), base + 3.5)]
    zs = [base + 3.5 + (H - base - 14) * (i + 1) / (v.rings + 1) for i in range(v.rings)]
    z = base + 4
    marks = []
    for q in zs:
        if q - 2.6 > z:
            marks.append((q, 'ring'))
            z = q + 2.6
    for q, _ in marks:
        prof += [(at(q - 2.4), q - 2.4), (at(q) + 1.4, q - .9), (at(q) + 1.4, q + .9), (at(q + 2.4), q + 2.4)]
    if v.style == 'brick':                                      # courses of bricks, cut with 45 degree faces
        q = base + 8.
        while q < H - 10:
            if all(abs(q - r) > 4.4 for r, _ in marks):
                prof += [(at(q - .6), q - .6), (at(q) - .6, q), (at(q + .6), q + .6)]
            q += 4.5
        prof = prof[:3] + sorted(prof[3:], key=lambda p: p[1])
    rim = rt + (2.6 if v.crown == 'flare' else 1.2)
    prof += [(at(H - 7), H - 7), (rim, H - 7 + (rim - at(H - 7))), (rim, H)]
    body = turned(prof, sides)
    cuts = [ring_solid([circle(bore, 8, 24, outside=True), circle(bore, H + 1, 24, outside=True)])]
    if v.crown == 'points':
        cuts += [brick(-1.6, 1.6, -rim - 3, rim + 3, H - 3, H + 1).rotate((0, 0, 0), (0, 0, 1), a) for a in (0, 45, 90, 135)]
    adds = []
    if v.style == 'iron':
        for q, _ in marks:
            n = max(8, int(2 * math.pi * at(q) / max(6., .35 * R)))
            adds += [rivet(((at(q) + 1.4) * math.cos(a), (at(q) + 1.4) * math.sin(a), q), (math.cos(a), math.sin(a), 0)) for a in (2 * math.pi * i / n for i in range(n))]
    body = fuse(body, adds, 'ciminiera')
    e = k.gap
    led = int(v.led)
    if led:
        d, long, lip = LED_BODY[led]
        zf = long + 1.6
        if zf + 2 > H:
            raise ValueError('Ciminiera troppo bassa per il LED.')
        cuts += [cq.Solid.makeCylinder(d / 2 + e, zf + 1, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(lip / 2 + e, max(1.5, zf - 1.6) + .5, cq.Vector(0, 0, -.5)),
                 brick(-1.5, 1.5, 0, R + 8, -.5, 2.2)]
        cuts.append(revolve([(0, zf), (min(bore, d / 2 + e) - .1, zf), (min(bore, d / 2 + e) - .1, 8.4), (0, 8.4)]) if zf < 8 else cq.Solid.makeCylinder(.6, 1, cq.Vector(0, 0, zf)))
    body = single(cut(body, cuts, 'ciminiera'), 'Ciminiera')
    color = dict(iron=DARK_IRON, brick=BRICK, copper=COPPER)[v.style]
    out = [k.part('Ciminiera', body, color, pins=[(-R * .7, 0), (R * .7, 0)] if R > 9 else [])]
    if v.steam:
        deep = 6.
        rr = bore - e
        rings = [circle(q, z, 24, outside=True) for q, z in ((rr - .5, H - deep), (rr, H - deep + .5), (rr, H + .2))]
        z, r = H + .2, rr
        top = rim * 1.35 + 3
        widths = [.75, 1.0, .82, 1.12, 1.3, 1.05, 1.2, .9, .55, .15]
        drift = (g.random() - .5) * .7, (g.random() - .5) * .7
        cx = cy = 0.
        for i, q in enumerate(widths):
            want = max(1., top * q * (.85 + .3 * g.random()))
            step = max(2.6, abs(want - r) * 1.5)
            z += step
            r = want
            cx, cy = cx + drift[0] * step * .4, cy + drift[1] * step * .4
            ph = g.random()
            rings.append([(cx + r * (1 + .1 * math.cos(3 * a + 6 * ph)) * math.cos(a), cy + r * (1 + .1 * math.cos(3 * a + 6 * ph)) * math.sin(a), z) for a in (2 * math.pi * j / 24 for j in range(24))])
        out.append(k.part('Ciminiera · vapore', ring_solid(rings), STEAM, 'scenery_glass'))
    return out


# ---------------------------------------------------------------- gears
def cog(z, m, phase, x, y, z0, thick, bore, style, spokes, k):
    """Involute gear lying flat, turned by ``phase``; with windows, hub and bore."""
    pts, root = MechanismKernel.involute(z, m, 20, .18 + .6 * k.gap)
    c, s = math.cos(phase), math.sin(phase)
    outline = Polygon([(x + c * px - s * py, y + s * px + c * py) for px, py in pts])
    hub = bore + 2.4
    rim = root - max(1.8, 1.1 * m)
    holes = []
    if style != 'solid' and rim - hub > 3:
        ring = disc(x, y, rim).difference(disc(x, y, hub))
        if style == 'spokes':
            for i in range(spokes):
                a = phase + 2 * math.pi * i / spokes
                ring = ring.difference(LineString([(x, y), (x + root * math.cos(a), y + root * math.sin(a))]).buffer(max(1.1, .75 * m), cap_style=2))
            holes = [p for p in getattr(ring, 'geoms', [ring]) if p.area > 3]
        else:
            q = (rim + hub) / 2
            rr = min((rim - hub) / 2, q * math.sin(math.pi / spokes) - .9)
            holes = [disc(x + q * math.cos(a), y + q * math.sin(a), rr, 20) for a in (phase + 2 * math.pi * (i + .5) / spokes for i in range(spokes)) if rr > 1]
    for h in holes:
        outline = outline.difference(h)
    body = slab(outline, z0, z0 + thick)
    body = fuse(body, [ring_solid([circle(hub, z0 + thick - .4, 24, (x, y)), circle(hub, z0 + thick + 1, 24, (x, y)), circle(hub - .6, z0 + thick + 1.6, 24, (x, y))])], 'mozzo')
    hole = ring_solid([circle(bore, z0 - 1, 24, (x, y), outside=True), circle(bore, z0 + thick + 3, 24, (x, y), outside=True)])
    return single(cut(body, [hole], 'ingranaggio'), 'Ingranaggio'), rim, root


def train(v, k):
    """Teeth, centres and phases of the meshing gears."""
    g = k.rng('gears')
    m = v.module
    Z = [v.teeth] + [int(12 + g.random() * 12) for _ in range(v.count - 1)]
    C, P = [(0., 0.)], [g.random()]
    directions = [math.radians(-10 + 30 * g.random()), math.radians(40 + 30 * g.random()) if g.random() < .5 else math.radians(-60 - 20 * g.random())]
    for i in range(1, v.count):
        th = directions[i - 1]
        d = m * (Z[i - 1] + Z[i]) / 2 + .1 + .4 * k.gap
        C.append((C[-1][0] + d * math.cos(th), C[-1][1] + d * math.sin(th)))
        s1 = ((th - P[i - 1]) * Z[i - 1] / (2 * math.pi)) % 1
        P.append(th + math.pi - (.5 - s1) * 2 * math.pi / Z[i])
    return Z, C, P


@piece('gears', 'Ingranaggi', 'steampunk', 'Ruote dentate che girano e si trascinano, su piastra o in piedi',
       [count('count', 'Quante ruote', 3, 1, 3), count('teeth', 'Denti della prima', 20, 12, 40), mm('module', 'Grandezza dei denti', 2, 1.6, 4, .2), mm('thick', 'Spessore', 5, 3, 12, .5),
        pick('style', 'Ruote', 'spokes', [('spokes', 'A raggi'), ('holes', 'Con i fori'), ('solid', 'Piene')]), count('spokes', 'Raggi o fori', 5, 3, 8, when={'style': ['spokes', 'holes']}),
        pick('pose', 'Messa', 'standing', [('standing', 'In piedi'), ('flat', 'A terra')]), check('crank', 'Manovella', True), metal('brass')],
       steps=lambda v, k: (['Infila la piastra nella fessura del piede.'] if v.pose == 'standing' else []) + ['Metti ogni ruota sul suo perno, con i denti che si incastrano.', 'Spingi un fermo sulla punta di ogni perno: la ruota resta libera di girare.'],
       notes=lambda v, k: ['Ruote e piastra si stampano distese, i fermi capovolti: nessun supporto.'])
def gears(v, k):
    Z, C, P = train(v, k)
    m, t = v.module, v.thick
    xs = [c[0] + s * (m * z / 2 + m) for c, z in zip(C, Z) for s in (-1, 1)]
    ys = [c[1] + s * (m * z / 2 + m) for c, z in zip(C, Z) for s in (-1, 1)]
    mid = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
    C = [(x - mid[0], y - mid[1]) for x, y in C]
    low = min(ys) - mid[1]
    ax, T = 2.6, 4.
    standing = v.pose == 'standing'
    pads = [disc(x, y, max(8., .3 * m * z)) for (x, y), z in zip(C, Z)]
    links = [LineString([a, b]).buffer(7.) for a, b in zip(C, C[1:])]
    plate = unary_union(pads + links)
    foot_y = low - 8
    if standing:
        width = max(30., max(x for x, _ in C) - min(x for x, _ in C) + 24)
        mx = (min(x for x, _ in C) + max(x for x, _ in C)) / 2
        legs = [LineString([(x, y), (x, foot_y)]).buffer(6., cap_style=2) for x, y in C]
        plate = unary_union([plate, box(mx - width / 2, foot_y, mx + width / 2, foot_y + 9)] + legs)
        plate = plate.intersection(box(-999, foot_y, 999, 999))
    else:
        plate = plate.buffer(3)
    adds = [slab(plate, 0, T)]
    z0 = T + .8
    for x, y in C:
        adds.append(ring_solid([circle(ax + 2, T - .3, 24, (x, y)), circle(ax + 2, z0, 24, (x, y))]))
        adds.append(peg_tube(ax, z0 - .4, z0 + t + 1.6 + 3.4).translate(cq.Vector(x, y, 0)))
    base = single(fuse(adds[0], adds[1:], 'piastra'), 'Piastra degli ingranaggi')
    color = TONE[v.color]
    wheels, caps = [], []
    for i, ((x, y), z, ph) in enumerate(zip(C, Z, P)):
        body, rim, root = cog(z, m, ph, x, y, z0, t, ax + k.gap, v.style, v.spokes, k)
        if i == 0 and v.crank:
            q = min(rim - .4, root - 2.6)
            a = ph + (math.pi / v.spokes if v.style == 'solid' else 0)
            if q > ax + 5:
                px, py = x + q * math.cos(a), y + q * math.sin(a)
                body = single(fuse(body, [ring_solid([circle(2.2, z0 + t - .4, 20, (px, py)), circle(2.2, z0 + t + 8, 20, (px, py)), circle(1.4, z0 + t + 9, 20, (px, py))])], 'manovella'), 'Ingranaggio')
        wheels.append(body)
        h = z0 + t + 1.6 + .4
        cap = ring_solid([circle(ax + 1.9, h, 24, (x, y)), circle(ax + 1.9, h + 3.4, 24, (x, y)), circle(ax + 1.1, h + 4.2, 24, (x, y))])
        r = ax + k.fits.get('press')
        cap = cut(cap, [ring_solid([circle(r, h - 1, 24, (x, y), outside=True), circle(r, h + 3, 24, (x, y), outside=True)])], 'fermo')
        caps.append(single(cap, 'Fermo'))
    if not standing:
        names = [('Ingranaggi · piastra', base, DARK_IRON, None)] + [(f'Ingranaggi · ruota {i + 1}', w, color if i % 2 == 0 else COPPER, None) for i, w in enumerate(wheels)] + [(f'Ingranaggi · fermo {i + 1}', c, IRON, [180, 0, 0]) for i, c in enumerate(caps)]
        return [k.part(n, s, c, print_frame=p) for n, s, c, p in names]
    lift = 3. - foot_y
    up = lambda s: s.rotate((0, 0, 0), (1, 0, 0), 90).translate(cq.Vector(0, T / 2, lift))
    mx = (min(x for x, _ in C) + max(x for x, _ in C)) / 2
    foot = brick(mx - width / 2 - 4, mx + width / 2 + 4, -9, 9, 0, 9)
    e = k.gap
    foot = single(cut(foot, [brick(mx - width / 2 - e, mx + width / 2 + e, -T / 2 - e, T / 2 + e, 3, 20)]), 'Piede')
    out = [k.part('Ingranaggi · piede', foot, DARK_IRON, pins=[(mx - width / 2 + 2, -5), (mx + width / 2 - 2, 5)]),
           k.part('Ingranaggi · piastra', up(base), IRON, print_frame=[-90, 0, 0])]
    out += [k.part(f'Ingranaggi · ruota {i + 1}', up(w), color if i % 2 == 0 else COPPER, print_frame=[-90, 0, 0]) for i, w in enumerate(wheels)]
    out += [k.part(f'Ingranaggi · fermo {i + 1}', up(c), BRASS, print_frame=[90, 0, 0]) for i, c in enumerate(caps)]
    return out


# ---------------------------------------------------------------- gauge
@piece('gauge', 'Manometro', 'steampunk', 'Grande quadrante con lancetta che gira, anche illuminato',
       [mm('diameter', 'Diametro', 44, 24, 100), mm('neck', 'Altezza del gambo', 16, 8, 90), pick('frame', 'Cornice', 'bolts', [('bolts', 'Con i bulloni'), ('gear', 'A ingranaggio'), ('plain', 'Liscia')]), light('0'), metal('brass')],
       steps=lambda v, k: ['Metti il quadrante nella sua sede.', 'Infila il perno della lancetta nel quadrante e nel foro dietro: la lancetta gira.'] + (['Spingi il LED da sotto nel gambo.'] if v.led != '0' else []),
       notes=lambda v, k: ['La cassa si stampa coricata sulla schiena; quadrante e lancetta distesi.'] + (['Quadrante in materiale trasparente chiaro.'] if v.led != '0' else []))
def gauge(v, k):
    g = k.rng('gauge')
    R = v.diameter / 2
    led = int(v.led)
    D = 14. if led else 11.
    zc = 6 + v.neck + R
    neck = max(3.5 + .12 * R, 7. if led else 0.)
    outline = [disc(0, zc, R, 48), box(-neck, 4, neck, zc - .6 * R), box(-max(neck + 5, .6 * R), 0, max(neck + 5, .6 * R), 6)]
    if v.frame == 'gear':
        outline += [LineString([(0, zc), ((R + 3) * math.cos(a), zc + (R + 3) * math.sin(a))]).buffer(max(1.6, .08 * R), cap_style=2) for a in (math.radians(22.5 * i) for i in range(16)) if (R + 3) * math.sin(a) + zc > 8]
    body = side(unary_union(outline), -D / 2, D / 2)
    ri = R - max(3., .13 * R)
    e = k.gap
    axis = lambda r, y0, y1: cq.Solid.makeCylinder(r, y1 - y0, cq.Vector(0, y0, zc), cq.Vector(0, 1, 0))
    rec = 3.6
    cuts = [axis(ri, -D / 2 - 1, -D / 2 + rec)]
    pr = 1.6
    cuts.append(axis(pr + e, -D / 2 + rec - .5, -D / 2 + rec + 3.4))
    if led:
        d, long, lip = LED_BODY[led]
        if v.diameter < 30:
            raise ValueError('Manometro: per la luce serve un diametro di almeno 30 mm.')
        cav = ri - 1.6
        ring = axis(cav, -D / 2 + rec - .1, D / 2 - 2.4)
        cuts.append(single(cut(ring, [axis(pr + e + 1.6, -D, D)]), 'Cavità'))
        cuts += [cq.Solid.makeCylinder(d / 2 + e, zc - cav + 2, cq.Vector(0, .6, -.5)), cq.Solid.makeCylinder(lip / 2 + e, max(1.5, min(long, zc - cav - 2)) + .5, cq.Vector(0, .6, -.5))]
    if v.frame == 'bolts':
        bolts = [axis(max(.9, .05 * R), -D / 2 - 1.2, -D / 2 + .4).translate(cq.Vector((R + ri) / 2 * math.cos(a), 0, (R + ri) / 2 * math.sin(a))) for a in (math.radians(45 * i + 22.5) for i in range(8))]
        body = fuse(body, bolts, 'bulloni')
    body = single(cut(body, cuts, 'manometro'), 'Manometro')
    color = TONE[v.color]
    w = max(neck + 5, .6 * R)
    out = [k.part('Manometro', body, color, print_frame=[-90, 0, 0], pins=[(-w + 4.2, .5 if led else 0), (w - 4.2, .5 if led else 0)] if w - 4.2 > (lip / 2 + 3 if led else 2.6) else [])]
    # face: ticks engraved
    rf = ri - e
    face = axis(rf, -D / 2 + rec - 2, -D / 2 + rec)
    marks = [axis(pr + e, -D, D)]
    y = -D / 2 + rec - 2
    for i in range(11):
        a = math.radians(-45 + 27 * i)
        long = .2 if i % 5 == 0 else .12
        tick = LineString([((1 - long) * (rf - 1) * math.cos(a), zc + (1 - long) * (rf - 1) * math.sin(a)), ((rf - 1) * math.cos(a), zc + (rf - 1) * math.sin(a))]).buffer(max(.35, .02 * R), cap_style=2)
        marks.append(side(tick, y - 1, y + .7))
    out.append(k.part('Manometro · quadrante', single(cut(face, marks, 'quadrante'), 'Quadrante'), '#efe6cf', 'scenery_glass' if led else 'scenery_prop', print_frame=[90, 0, 0]))
    a = math.radians(20 + 140 * g.random())
    y1 = -D / 2 + rec - 2
    L = .78 * rf
    w0 = max(1.2, .07 * rf)
    n = (math.cos(a), math.sin(a))
    p = (-n[1], n[0])
    hand = Polygon([(p[0] * w0, zc + p[1] * w0), (-p[0] * w0, zc - p[1] * w0), (n[0] * L - p[0] * .6, zc + n[1] * L - p[1] * .6), (n[0] * L + p[0] * .6, zc + n[1] * L + p[1] * .6)])
    tail = disc(0, zc, max(2.6, .12 * rf), 20)
    needle = side(unary_union([hand, tail]), y1 - 1.4, y1)
    needle = fuse(needle, [axis(pr, y1 - .3, y1 + 4.8)], 'lancetta')
    out.append(k.part('Manometro · lancetta', single(needle, 'Lancetta'), '#b5342b', print_frame=[90, 0, 0]))
    return out


# ---------------------------------------------------------------- pier
def dovetail(x, y, turn=0):
    """Plan outline of the joint sticking out from the edge at (x, y) towards ``turn`` degrees."""
    q = Polygon([(-.6, -3.4), (0, -3.4), (5, -5.4), (5, 5.4), (0, 3.4), (-.6, 3.4)])
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return Polygon([(x + c * px - s * py, y + s * px + c * py) for px, py in list(q.exterior.coords)[:-1]])


@piece('pier', 'Pontile', 'steampunk', 'Moduli su pali che si incastrano a coda di rondine, con bitte',
       [pick('shape', 'Pezzo', 'straight', [('straight', 'Dritto'), ('corner', 'Angolo'), ('end', 'Testata')]), mm('length', 'Lunghezza', 80, 45, 200, 5, when={'shape': ['straight', 'end']}),
        mm('width', 'Larghezza', 45, 30, 120, 5), mm('height', 'Altezza del piano', 24, 14, 70), pick('style', 'Stile', 'wood', [('wood', 'Assi di legno'), ('iron', 'Lamiera rivettata')]),
        count('bollards', 'Bitte sul bordo', 2, 0, 4), check('braces', 'Saette sotto il piano', True)],
       steps=lambda v, k: ['Accosta due moduli e cala la coda di rondine dall’alto nella sede.'] + (['Infila le bitte nei fori del piano.'] if v.bollards else []),
       notes=lambda v, k: ['Il pontile si stampa capovolto, con il piano sul piatto: i pali salgono senza supporti.'])
def pier(v, k):
    g = k.rng('pier')
    W, H = v.width, v.height
    L = W if v.shape == 'corner' else v.length
    l, w, T = L / 2, W / 2, 5.
    iron = v.style == 'iron'
    ends = [(-l, 0, 180, False)] + ([(l, 0, 0, True)] if v.shape == 'straight' else [(0, w, 90, True)] if v.shape == 'corner' else [])
    plan = box(-l, -w, l, w)
    males, holes = [], []
    for x, y, a, male in ends:
        if male:
            males.append(dovetail(x, y, a))
        else:
            holes.append(dovetail(x, y, a + 180).buffer(k.gap, join_style=2))
    for q in holes:
        plan = plan.difference(q)
    plan = unary_union([plan] + males)
    deck = slab(plan, H - T, H)
    cuts = []
    if iron:
        for i in range(int((L - 4) // 8) + 1):
            x = -l + 4 + i * 8
            for y in (-w + 3, w - 3):
                cuts.append(cq.Solid.makeCylinder(.9, 2, cq.Vector(x, y, H - .6)))
        for x in (-L / 6, L / 6):
            cuts.append(brick(x - .35, x + .35, -w - 8, w + 8, H - .7, H + 1))
    else:
        x = -l + 6 + 2 * g.random()
        while x < l - 4:
            cuts.append(brick(x - .45, x + .45, -w - 8, w + 8, H - 1.1, H + 1))
            y = -w + 3 + (W - 6) * g.random()
            cuts.append(cq.Solid.makeCylinder(.7, 2, cq.Vector(x + 2.4, y, H - .6)))
            x += 6 + 2.5 * g.random()
    pr = 4.6
    inset = pr + 1
    xs = [-l + 7.5 + pr, l - inset - (2 if v.shape == 'corner' else 0)]
    n = int((xs[1] - xs[0]) // 55)
    xs = [xs[0] + (xs[1] - xs[0]) * i / (n + 1) for i in range(n + 2)]
    ys = (-w + inset, w - inset - (5 if v.shape == 'corner' else 0))
    adds = []
    for x in xs:
        for y in ys:
            post = turned([(pr, 0), (pr, H - T - 3), (pr + .8, H - T - 2.2), (pr + .8, H - T + .5)], 8 if iron else 0)
            if H > 20 and not iron:
                post = fuse(post, [turned([(pr - .2, H * .3 - 1.4), (pr + .7, H * .3 - .5), (pr + .7, H * .3 + .5), (pr - .2, H * .3 + 1.4)])], 'anello')
            adds.append(post.translate(cq.Vector(x, y, 0)))
    if v.braces:
        reach = min(12., (H - T) * .6, (xs[1] - xs[0]) / 2 - 2)
        if reach > 4:
            for y in ys:
                for i, x in enumerate(xs):
                    for s in ([1] if i == 0 else [-1] if i == len(xs) - 1 else [-1, 1]):
                        x0 = x + s * (pr - 1)
                        adds.append(side(Polygon([(x0, H - T - reach - 2.6), (x0 + s * (reach + 2.6), H - T + .5), (x0 + s * reach, H - T + .5), (x0, H - T - reach)]), y - 1.6, y + 1.6))
    nb = v.bollards
    spots = [(-l + 12 + (L - 24) * (i + .5) / nb, -w + 5.2) for i in range(nb)]
    br = 2.
    for x, y in spots:
        cuts.append(ring_solid([circle(br + k.gap, H - 4.2, 20, (x, y), outside=True), circle(br + k.gap, H + 1, 20, (x, y), outside=True)]))
    body = single(cut(fuse(deck, adds, 'pontile'), cuts, 'pontile'), 'Pontile')
    out = [k.part('Pontile', body, IRON if iron else WOOD, print_frame=[180, 0, 0], pins=[(xs[0], ys[0]), (xs[-1], ys[1])])]
    for x, y in spots:
        head = revolve([(0, 0), (3.6, 0), (3.6, 1.2), (2.4, 2.4), (2.4, 4.6), (3.8, 6), (3.8, 7), (2.8, 8), (0, 8)])
        b = single(fuse(head, [peg_tube(br, -3.8, .3)], 'bitta'), 'Bitta')
        # flat disc under the head stays on the deck
        out.append(k.part('Pontile · bitta', b, DARK_IRON, at=(x, y, H), print_frame=[180, 0, 0]))
    return out


# ---------------------------------------------------------------- harbour crane
def truss(a, b, wa, wb, bar=1.8):
    """Boom seen from the side: two chords and a zig-zag of braces, from ``a`` (wide ``wa``) to ``b`` (wide ``wb``)."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dz)
    u, n = (dx / L, dz / L), (-dz / L, dx / L)
    at = lambda s, t: (a[0] + u[0] * s + n[0] * t, a[1] + u[1] * s + n[1] * t)
    half = lambda s: (wa + (wb - wa) * s / L) / 2
    outline = Polygon([at(0, -half(0)), at(L, -half(L)), at(L, half(L)), at(0, half(0))])
    s, up, windows = bar, True, []
    while s < L - bar:
        step = max(5., half(s) * 2)
        e = min(L - bar, s + step)
        lo, hi = lambda q: -half(q) + bar, lambda q: half(q) - bar
        if hi(e) - lo(e) > 1.5 and e - s > 3:
            windows.append(Polygon([at(s + bar * .5, lo(s)), at(e - bar * .5, lo(e)), at(s + bar * .5, hi(s))]))
            windows.append(Polygon([at(e, hi(e)), at(e, lo(e) + bar * .9), at(s + bar * 1.6, hi(s))]))
        s = e + bar * .4
    for q in windows:
        outline = outline.difference(q.buffer(0))
    return max(getattr(outline, 'geoms', [outline]), key=lambda p: p.area)


@piece('crane', 'Gru del porto', 'steampunk', 'Torre a traliccio e braccio con gancio che gira sul perno',
       [mm('height', 'Altezza della torre', 55, 25, 150), mm('boom', 'Lunghezza del braccio', 75, 40, 180), mm('angle', 'Inclinazione del braccio', 30, 0, 60), mm('cable', 'Cavo con il gancio', 28, 8, 140),
        pick('tower', 'Torre', 'lattice', [('lattice', 'Traliccio'), ('brick', 'Pilastro di mattoni')]), metal('iron')],
       steps=lambda v, k: ['Metti la gru sul perno della torre: gira a mano.'],
       notes=lambda v, k: ['La torre si stampa in piedi; la parte girevole coricata sul fianco, senza supporti.'], seeded=True)
def crane(v, k):
    g = k.rng('crane')
    H = v.height
    b0 = max(13., .2 * H)
    b1 = max(9.5, .62 * b0)
    brickwork = v.tower == 'brick'
    body = turned([(b0 + 3, 0), (b0 + 3, 5), (b0, 8), (b1, H - 3 - (13 - b1 if b1 < 13 else 0)), (13., H - 3), (13., H)] if b1 < 13 else [(b0 + 3, 0), (b0 + 3, 5), (b0, 8), (b1, H - 3), (b1 + 1.5, H - 1.5), (b1 + 1.5, H)], 4)
    at = lambda z: b0 + (b1 - b0) * (z - 8) / max(1, H - 11)
    cuts = []
    if brickwork:
        z = 12.
        while z < H - 6:
            a = at(z)
            ring = box(-a - 3, -a - 3, a + 3, a + 3).difference(box(-a + .7, -a + .7, a - .7, a - .7))
            cuts.append(slab(ring, z - .4, z + .4))
            z += 5
    else:
        z = 10.
        while z < H - 10:
            r = min(at(z + 6), at(z)) - 3.4
            h = min(r, (H - 7 - z) / 2)
            if h < 3:
                break
            diamond = Polygon([(-h, z + h), (0, z), (h, z + h), (0, z + 2 * h)])
            cuts += [side(diamond, -b0 - 8, b0 + 8), side(diamond, -b0 - 8, b0 + 8).rotate((0, 0, 0), (0, 0, 1), 90)]
            z += 2 * h + 2.6
    body = cut(body, cuts, 'traliccio')
    pr, ph = 4., 8.
    body = fuse(body, [ring_solid([circle(12., H - .2, 32), circle(12., H + 1.6, 32), circle(11., H + 2.4, 32)]), peg_tube(pr, H + 2, H + 2.4 + ph)], 'piattaforma')
    tower = single(body, 'Torre')
    out = [k.part('Gru · torre', tower, BRICK if brickwork else DARK_IRON, pins=[(-b0 * .62, -b0 * .62), (b0 * .62, b0 * .62)])]
    # the turning top, seen from the side (x, z) from the platform
    z0 = H + 2.4
    T = 15.
    cab = Polygon([(-13, 0), (10, 0), (10, 13), (6, 19), (-10, 19), (-13, 14)])
    weight = box(-21, 2, -12.5, 13)
    a = math.radians(v.angle)
    foot = (7., 9.)
    tip = (foot[0] + v.boom * math.cos(a), foot[1] + v.boom * math.sin(a))
    boom = truss(foot, tip, 11., 6.)
    mast = Polygon([(-9, 18), (-5, 18), (-3.5, 32), (-6.5, 32)])
    stay = LineString([(-5, 31), tip]).buffer(.9)
    head = disc(tip[0], tip[1], 4.2, 24)
    flat = unary_union([boom, head, mast, stay]).difference(disc(tip[0], tip[1], 1.5, 12))
    cabin = unary_union([cab, weight])
    for x in (-8.5, -1.):
        cabin = cabin.difference(Polygon([(x, 9), (x + 5.5, 9), (x + 5.5, 14), (x + 2.75, 16.4), (x, 14)]))
    y0 = -T / 2
    t = lambda s: s.translate(cq.Vector(0, 0, z0))
    solids = [t(side(cab_part, y0, y0 + T)) for cab_part in getattr(cabin, 'geoms', [cabin])]
    for part_ in getattr(flat, 'geoms', [flat]):
        solids.append(t(side(part_, y0, y0 + 6)))
    cl = min(v.cable, z0 + tip[1] - 12)
    if cl < 8:
        raise ValueError('Gru: braccio troppo basso per il cavo, alza la torre o il braccio.')
    cx = tip[0] + 2.2
    hook = unary_union([box(cx - .9, tip[1] - cl, cx + .9, tip[1]), disc(cx, tip[1] - cl, 2.6, 20),
                        LineString([(cx, tip[1] - cl), (cx, tip[1] - cl - 4), (cx - 2, tip[1] - cl - 7), (cx - 5, tip[1] - cl - 6), (cx - 5.5, tip[1] - cl - 3)]).buffer(1.2)])
    solids.append(t(side(hook, y0, y0 + 3.2)))
    solids += [t(cq.Solid.makeCylinder(2., T + 1.2, cq.Vector(-17, y0, 7), cq.Vector(0, 1, 0)))]
    top = fuse(solids[0], solids[1:], 'gru')
    holes = [ring_solid([circle(pr + k.gap, z0 - 1, 24, outside=True), circle(pr + k.gap, z0 + ph + .6, 24, outside=True)])]
    for dx, dz, rr in ((6, 5, 3.6), (-16.7, 7.5, 0)):
        if rr:
            groove = cq.Solid.makeCylinder(rr, 1.2, cq.Vector(dx, y0 - .2, z0 + dz), cq.Vector(0, 1, 0))
            holes.append(single(cut(groove, [cq.Solid.makeCylinder(rr - 1.1, 2, cq.Vector(dx, y0 - .6, z0 + dz), cq.Vector(0, 1, 0))]), 'Argano'))
    top = single(cut(top, holes, 'gru'), 'Gru')
    out.append(k.part('Gru · braccio', top, TONE[v.color] if v.color != 'iron' else '#8a5a2b', print_frame=[90, 0, 0]))
    return out
