"""Volcano: the cone with its lava streams, lava river tiles, rocks with glowing cracks and smoke."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ...castle.services import LED_BODY
from ..shapes import cq, revolve
from ..solids import cut, fuse, ring_solid, single
from .japan import led_seat
from .registry import check, count, light, mm, pct, pick, piece
from .rock import DARK, block, cells

BASALT, ASH, BROWN = '#35303a', '#55505a', '#4a352f'
LAVA, HOT, SMOKE = '#ff6a12', '#ffb020', '#a7a4a8'
ROCKS = [('basalt', 'Nera'), ('ash', 'Grigio cenere'), ('brown', 'Bruna')]
ROCK_TINT = dict(basalt=BASALT, ash=ASH, brown=BROWN)
tint = lambda: pick('stone', 'Roccia', 'basalt', ROCKS)


def extrude(poly, z0, z1):
    """Prism on a shapely polygon (holes ignored)."""
    P = np.array(poly.exterior.coords)[:-1]
    P = P if poly.exterior.is_ccw else P[::-1]
    return cq.Solid.extrudeLinear(cq.Wire.makePolygon([cq.Vector(float(x), float(y), z0) for x, y in P], close=True), [], cq.Vector(0, 0, z1 - z0))


# ---------------------------------------------------------------- volcano
class Cone:
    """Radius of the mountain at every height and angle: the same law for the rock and for what lies on it."""

    def __init__(self, v, g):
        self.H, self.Rb = v.height, v.width / 2
        self.Rc = v.crater / 2
        self.Rt = self.Rc + max(4.2, .05 * v.width)
        if self.Rt > .7 * self.Rb:
            raise ValueError('Vulcano: il cratere è troppo largo per questa base, riducilo o allarga il vulcano.')
        self.rough = v.rough
        self.waves = [(m, g.random() * 6.28, g.random() * 6.28, (.4 + .6 * g.random())) for m in (3, 5, 7, 11, 14)]

    def r(self, th, z):
        f = min(1., max(0., z / self.H))
        base = self.Rt + (self.Rb - self.Rt) * (1 - f) ** 1.35
        n = sum(a * math.cos(m * th + p + 2.2 * f * math.sin(q)) / (1 + .25 * m) for m, p, q, a in self.waves)
        sharp = 1 - 2 * abs(math.sin(4.5 * th + self.waves[0][1] + 1.3 * f))             # narrow gullies between the ridges
        return base * (1 + self.rough * (.12 * n + .07 * sharp) * (.15 + .85 * (1 - f)))


def _stream_path(cone, th, g, zs):
    wob, ph = .5 + .5 * g.random(), g.random() * 6.28
    return [th + wob * .12 * math.sin(2.6 * z / cone.H * 3.14 + ph) * (1 - .4 * z / cone.H) for z in zs]


def _band(cone, ths, zs, half, inner, outer):
    """Strip down the slope: at every height a section between ``r - inner`` and ``r + outer``; ``half(f)`` = half width."""
    rings = []
    for th, z in zip(ths, zs):
        f = z / cone.H
        r = cone.r(th, z)
        w = half(min(1., max(0., f)))
        e = np.array([math.cos(th), math.sin(th)])
        t = np.array([-e[1], e[0]])
        a, b = e * (r - inner), e * (r + outer)
        rings.append([(*(a - t * w), z), (*(b - t * w), z), (*(b + t * w), z), (*(a + t * w), z)])
    return ring_solid(rings)


@piece('volcano', 'Vulcano', 'volcano', 'Cono cavo con il cratere acceso e le colate di lava trasparente',
       [mm('width', 'Larghezza della base', 130, 60, 280), mm('height', 'Altezza', 85, 30, 220), mm('crater', 'Larghezza del cratere', 36, 14, 110), count('streams', 'Colate di lava', 4, 0, 6),
        pct('rough', 'Creste', .6), check('smoke', 'Pennacchio di fumo', False), tint(), light('5')],
       steps=lambda v, k: (['Spingi il LED nel portaLED, fili nella scanalatura, e infilalo sotto il vulcano.'] if v.led != '0' else []) + (['Appoggia ogni colata nel suo solco: sono numerate in senso antiorario.'] if v.streams else []) + ['Metti il lago di lava nel cratere.'] + (['Infila il fumo nel foro al centro della lava.'] if v.smoke else []),
       notes=lambda v, k: ['Lava in materiale trasparente arancio o rosso; il monte è cavo e si stampa in piedi.', 'Le colate si stampano in piedi, con il bordo (brim) perché sono sottili.']
       + (['⚠ Vulcano molto basso e largo: le colate sono troppo inclinate, stampale coricate con i supporti.'] if v.streams and v.height < .62 * (v.width - v.crater) else []))
def volcano(v, k):
    g = k.rng('volcano')
    cone = Cone(v, g)
    H, Rc, e = cone.H, cone.Rc, k.gap
    led = int(v.led)
    n = 60
    zs = [H * (j / 13) for j in range(14)]
    th = [2 * math.pi * i / n for i in range(n)]
    body = ring_solid([[(cone.r(a, z) * math.cos(a), cone.r(a, z) * math.sin(a), z) for a in th] for z in zs])
    # crater: a pit with a flat floor, flaring at the lip
    deep = max(5., min(.22 * H, .7 * Rc))
    zf = H - deep
    rp = Rc * .78
    pit = revolve([(0, zf), (rp, zf), (rp, zf + .5 * deep), (Rc, H), (Rc + .5, H + 2), (0, H + 2)])
    tools = [pit]
    hole = max(3., min(.4 * rp, 12.))
    # hollow inside: straight wall, then a 50 degree cone up to the hole under the lava
    wall = 4.                                                   # left under the grooves
    around = lambda z: min(cone.r(q, z) for q in np.linspace(0, 6.283, 90)) - wall
    rin = max(hole, min(.62 * cone.Rb, hole + .8 * (zf - 4.)))
    while True:
        zc = max(.8, zf - 3. - (rin - hole) * 1.2)
        rin = min(rin, hole + max(0., zf - 3. - zc) / 1.2)
        if rin <= hole + .1 or all((rin if z <= zc else rin - (rin - hole) * (z - zc) / (zf - 3. - zc)) <= around(z) for z in np.linspace(0, zf - 3., 30)):
            break
        rin = max(hole, rin - .6)
    tools.append(revolve([(0, -1), (rin, -1), (rin, zc), (hole, zf - 3.), (hole, zf + 1), (0, zf + 1)]))
    body = cut(body, tools, 'cratere')
    streams, grooves, windows = [], [], []
    if v.streams:
        w0 = max(3.2, .055 * v.width)
        half = lambda f: w0 / 2 * (.62 + .75 * (1 - f) ** 1.5)
        a0 = -math.pi / 2 + (g.random() - .5) * .5
        thick = 2.4
        sz = [H * j / 11 for j in range(12)]
        for i in range(v.streams):
            a = a0 + 2 * math.pi * i / v.streams + (g.random() - .5) * .35
            path = _stream_path(cone, a, g, sz)
            start = 0. if i % 2 == 0 else H * (.12 + .25 * g.random())
            z_s = [start] + [z for z in sz if z > start + 3]
            p_s = [float(np.interp(z, sz, path)) for z in z_s]
            gz, gp = list(z_s), list(p_s)
            gz[-1], gz_top = H, H + 1.5
            grooves.append(_band(cone, gp + [gp[-1]], (gz if start else [-1.] + gz[1:]) + [gz_top], lambda f: half(f) + e, thick, 30.))
            strip = _band(cone, p_s, z_s, half, thick - e, .7)
            streams.append(strip)
            if led:
                for f in (.22, .5):
                    z = max(start + 6, H * f)
                    if z < zc + (zf - zc) * .6 and z > 5:
                        at = float(np.interp(z, sz, path))
                        d = cq.Vector(math.cos(at), math.sin(at), 0)
                        far = cone.r(at, z) - thick + .5
                        s = 2.
                        ring = lambda q: [tuple(d * q + cq.Vector(-d.y, d.x, 0) * a_ + cq.Vector(0, 0, z + b_)) for a_, b_ in ((s, 0), (0, s * 1.2), (-s, 0), (0, -s))]
                        windows.append(ring_solid([ring(2.), ring(far + 2)]))
        body = cut(body, grooves, 'solchi delle colate')
        if windows:
            body = cut(body, windows, 'finestre per la luce')
    body = single(body, 'Vulcano: il monte (riduci le colate o allarga il vulcano)')
    out = [k.part('Vulcano · monte', body, ROCK_TINT[v.stone])]
    # the streams must not touch the mountain where it bends
    for i, s in enumerate(streams):
        s = cut(s, [body], 'colata')
        s = max(s.Solids(), key=lambda q: q.Volume())
        out.append(k.part(f'Vulcano · colata {i + 1}', s, LAVA, 'scenery_glass'))
    # lake of lava
    rl, th_ = rp - e, max(2.4, .42 * deep)
    lake = revolve([(0, 0), (rl - .5, 0), (rl, .5), (rl, th_ - .4), (rl - .4, th_), (0, th_)])
    bumps = []
    sock = max(2.2, .2 * rp)
    for _ in range(int(5 + rp / 3)):
        a, q = g.random() * 6.28, g.random() ** .5 * rl * .68
        r = min(.24 * rl, 1.2 + 2.2 * g.random())
        if not v.smoke or q > sock + r + .6:
            bumps.append(cq.Solid.makeSphere(r, cq.Vector(q * math.cos(a), q * math.sin(a), th_ - .25 * r), angleDegrees1=0, angleDegrees2=90))
    bumps.append(revolve([(rl * .72, th_ - .3), (rl * .86, th_ + 1.1), (rl - .3, th_ - .3)]))
    lake = fuse(lake, bumps, 'lago di lava')
    if v.smoke:
        lake = cut(lake, [cq.Solid.makeCylinder(sock + e, 30, cq.Vector(0, 0, th_ - min(2., th_ - 1.2)))], 'foro del fumo')
    out.append(k.part('Vulcano · lago di lava', single(lake, 'Lago di lava'), HOT, 'scenery_glass', at=(0, 0, zf)))
    if v.smoke:
        z0 = zf + th_ - min(2., th_ - 1.2)
        out.append(k.part('Vulcano · fumo', _plume(sock, H * .75, max(Rc * 1.5, .2 * v.width), g), SMOKE, at=(0, 0, z0)))
    if led:
        d, long, rim = LED_BODY[led]
        rh = rin - e
        hb = min(6., max(3.6, zc + .2)) if zc > 3.6 else 3.6
        holder = revolve([(0, 0), (rh - .5, 0), (rh, .5), (rh, min(hb, zc + .7) - .2), (rh - .2, min(hb, zc + .7)), (0, min(hb, zc + .7))]) if zc > 2.6 else revolve([(0, 0), (rh * .6, 0), (rh * .6, 3.6), (0, 3.6)])
        top = holder.BoundingBox().zmax
        holder = led_seat(holder, led, top, e)
        out.append(k.part('Vulcano · portaLED', single(holder, 'PortaLED'), DARK))
    return out


def _plume(sock, high, wide, g, n=10, puffs=4):
    """Smoke: rounded puffs one on the other, bigger going up, with 45 degrees under each."""
    step = max(5., high / puffs)
    solids = [cq.Solid.makeCylinder(sock, 3.4, cq.Vector(0, 0, 0))]
    r0, z, x, y, r_prev = sock * 1.3, 1.6, 0., 0., sock
    for i in range(puffs):
        r = min(wide / 2, r0 * (1.25 + .42 * i))
        rz = z
        ph = g.random() * 6.28
        w = [.86 + .26 * g.random() for _ in range(n)]
        neck = min(r_prev * .8, r * .5)
        ring = lambda q, zz: [(x + q * w[j] * math.cos(ph + 2 * math.pi * j / n), y + q * w[j] * math.sin(ph + 2 * math.pi * j / n), zz) for j in range(n)]
        low = rz + (r - neck) * 1.15
        solids.append(ring_solid([ring(neck, rz), ring(r, low), ring(r * .97, low + r * .35), ring(r * .62, low + r * .8), ring(r * .25, low + r)]))
        z = low + r * .55
        x += r * .42 * (1 if i % 2 == 0 else -.4)
        y += r * .12 * (g.random() - .3)
        r_prev = r
    return single(fuse(solids[0], solids[1:], 'fumo'), 'Fumo')


# ---------------------------------------------------------------- lava flow tile
@piece('lavaflow', 'Fiume di lava', 'volcano', 'Tessera con la lava trasparente tra le croste di roccia',
       [mm('width', 'Lunghezza', 110, 40, 300), mm('depth', 'Larghezza', 70, 30, 200), mm('river', 'Larghezza della lava', 20, 6, 80), mm('height', 'Altezza delle croste', 9, 5, 30),
        pick('shape', 'Forma', 'river', [('river', 'Fiume'), ('fork', 'Fiume che si divide'), ('pool', 'Lago')]), pct('wind', 'Curve', .5), tint()],
       steps=lambda v, k: ['Appoggia la lava (la lastra) sul piano.', 'Calza le croste di roccia sopra la lastra, una per volta, lasciando il canale sulla lava.'],
       notes=lambda v, k: ['La lava in materiale trasparente arancio: con LED sotto si accende tutto il canale.', 'Accostando più tessere il fiume continua: le estremità sono a metà lato.'])
def lavaflow(v, k):
    g = k.rng('lavaflow')
    w, d, e = v.width / 2, v.depth / 2, k.gap
    R = min(v.river, v.depth - 16) / 2
    if R < 2.5:
        raise ValueError('Fiume di lava: la tessera è troppo stretta, allargala.')
    amp = v.wind * max(0., d - R - 7)
    ph = g.random() * 6.28
    xs = np.linspace(-w - 8, w + 8, 14)
    line = [(float(x), float(amp * math.sin(math.pi * x / w) * math.cos(ph) + amp * .4 * (g.random() - .5) * (abs(x) < w - 6))) for x in xs]
    shapes = [LineString(line).buffer(R, 8)]
    if v.shape == 'pool':
        rx, ry = min(w * .55, R * 2.4), min(d - 6, R * 2.2)
        shapes.append(Polygon([(rx * (.82 + .18 * g.random()) * math.cos(a), ry * (.82 + .18 * g.random()) * math.sin(a)) for a in np.linspace(0, 6.283, 17)[:-1]]))
    if v.shape == 'fork':
        x0, y0 = line[4]
        s = 1 if y0 <= 0 else -1
        shapes.append(LineString([(x0, y0), ((x0 + w) / 2, y0 + s * (R + .3 * d)), (w + 8, s * (d - R * .7 - 5))]).buffer(R * .65, 8))
    tile = box(-w, -d, w, d)
    river = unary_union(shapes).intersection(box(-w, -d + 4, w, d - 4))
    river = max(getattr(river, 'geoms', [river]), key=lambda q: q.area)
    river = Polygon(river.exterior).simplify(.4)
    base = 1.6
    banks = tile.difference(river.buffer(e, 4))
    banks = [q.simplify(.2) for q in getattr(banks, 'geoms', [banks]) if q.area > 60]
    out = []
    h = v.height
    lava = extrude(tile, 0, base)
    top = min(h - 1.5, base + max(1.6, .35 * h))
    adds = [extrude(river.intersection(tile.buffer(-.05)).simplify(.1), base - .5, top)]
    inside = river.buffer(-2.6)
    for _ in range(int(v.width * R / 45) + 4):
        p = Point((2 * g.random() - 1) * w, (2 * g.random() - 1) * d)
        r = 1 + 1.6 * g.random()
        if inside.buffer(2.6 - r - .4).contains(p):
            adds.append(cq.Solid.makeSphere(r, cq.Vector(p.x, p.y, top - .3 * r), angleDegrees1=0, angleDegrees2=90))
    out.append(k.part('Lava', single(fuse(lava, adds, 'lava'), 'Lava'), LAVA, 'scenery_glass'))
    for i, b in enumerate(banks):
        b = Polygon(b.exterior)
        slab = base + .34 * (h - base)
        room, blocks = b.buffer(-.8), []
        for q in cells(b, min(12., max(7., h * 1.2)), g):
            q = q.intersection(room).convex_hull if q.intersects(room) else None
            if q is None or q.geom_type != 'Polygon' or q.area < 9:
                continue
            for _ in range(3):
                if room.buffer(.3).contains(q):
                    blocks.append(block(q.buffer(-.25, join_style=2) if q.area > 30 else q, slab - .4, base + (h - base) * (.6 + .4 * g.random()), g))
                    break
                q = affinity.scale(q, .8, .8)
        rock = single(fuse(extrude(b.simplify(.1), base, slab), blocks, 'crosta'), 'Crosta')
        out.append(k.part(f'Lava · crosta {i + 1}', rock, ROCK_TINT[v.stone]))
    return out


# ---------------------------------------------------------------- glowing rocks
def _boulder(R, H, g, n=14):
    w = [(.82 + .34 * g.random()) for _ in range(n)]
    ph = g.random() * .4
    zs = [0, .28, .52, .74, .9, 1.]
    shrink = [1., .97, .88, .7, .47, .2]

    def radius(i, f):
        return R * w[i % n] * float(np.interp(f, zs, shrink))
    tilt = [0.] + [.06 * (g.random() - .5) for _ in zs[1:-1]] + [0.]
    rings = [[(radius(i, f) * math.cos(ph + 2 * math.pi * i / n), radius(i, f) * math.sin(ph + 2 * math.pi * i / n), H * (f + tilt[j] * math.sin(3 * i + j))) for i in range(n)] for j, f in enumerate(zs)]

    def surface(a, f):
        t = ((a - ph) / (2 * math.pi) * n) % n
        i = int(t)
        return radius(i, f) * (1 - (t - i)) + radius(i + 1, f) * (t - i)
    return ring_solid(rings), surface


@piece('lavarocks', 'Rocce incandescenti', 'volcano', 'Massi scuri con le crepe che si illuminano',
       [mm('size', 'Larghezza del masso grande', 44, 24, 160), mm('height', 'Altezza', 30, 14, 120), count('count', 'Massi', 3, 1, 6), count('cracks', 'Crepe per masso', 5, 2, 7), mm('crack', 'Larghezza delle crepe', 2.4, 1.6, 6, .2), tint(), light('5')],
       steps=lambda v, k: ['Infila da sotto in ogni masso il suo cuore di lava: le lamelle entrano nelle crepe.'] + (['Il LED entra da sotto nel cuore di lava.'] if v.led != '0' else []),
       notes=lambda v, k: ['Cuori di lava in materiale trasparente arancio o rosso; massi in piedi (le crepe hanno piccoli ponti in cima).'])
def lavarocks(v, k):
    g = k.rng('lavarocks')
    out, placed = [], []
    led = int(v.led)
    e = k.gap
    for m in range(v.count):
        f = 1. if m == 0 else .5 + .24 * g.random()
        R, H = v.size / 2 * f, v.height * f
        if m == 0:
            c = (0., 0.)
        else:
            a = -2.4 + m * 2.0 + g.random() * .5
            for q in range(1, 500):
                c = ((v.size / 2 + R * .6 + q) * math.cos(a), (v.size / 2 + R * .6 + q) * math.sin(a))
                if all(math.hypot(c[0] - x, c[1] - y) > 1.18 * (R + r) + 1 for x, y, r in placed):
                    break
        placed.append((*c, R))
        rock, surface = _boulder(R, H, g)
        core_r = max(.46 * R, LED_BODY[led][2] / 2 + 1.6 if led else 3.)
        if core_r > .72 * R or R < 6:
            raise ValueError('Rocce incandescenti: massi troppo piccoli per il LED, allargali o togli la luce.')
        hc = .62 * H
        dome = revolve([(0, 0), (core_r, 0), (core_r, hc * .45), (core_r * .45, hc), (0, hc)])
        fins, slots = [], []
        a0 = g.random() * 6.28
        for i in range(v.cracks):
            a = a0 + 2 * math.pi * i / v.cracks + .5 * (g.random() - .5) / max(1, v.cracks / 3)
            top = .5 + .28 * g.random()
            fs = [0, .28, top]
            d = np.array([math.cos(a), math.sin(a)])
            t = np.array([-d[1], d[0]])

            def blade(half, extra, fs=fs, z_add=0., low=0., back=0.):
                rings = []
                for q, fz in enumerate(fs):
                    p, far = d * (core_r * .5 - back), d * (surface(a, fz) + extra)
                    z = H * fz + (z_add if q == len(fs) - 1 else 0.) - (low if q == 0 else 0.)
                    rings.append([(*(p - t * half), z), (*(far - t * half), z), (*(far + t * half), z), (*(p + t * half), z)])
                return ring_solid(rings)
            fins.append(blade(v.crack / 2, -.3))
            slots.append(blade(v.crack / 2 + e, R, z_add=e + .2, low=1., back=e))
        core = fuse(dome, fins, 'cuore di lava')
        room = revolve([(0, -1), (core_r + e, -1), (core_r + e, hc * .45), (core_r * .45 + e, hc + e), (0, hc + e)])
        shell = single(cut(rock, [room] + slots, 'crepe'), 'Masso (riduci le crepe o la loro larghezza)')
        if led:
            d_, long, rim = LED_BODY[led]
            core = cut(core, [cq.Solid.makeCylinder(d_ / 2 + e, min(long, hc - 1.6) + 1, cq.Vector(0, 0, -1)), cq.Solid.makeCylinder(rim / 2 + e, 3, cq.Vector(0, 0, -1))], 'posto del LED')
            shell = single(cut(shell, [cq.Solid.makeBox(3, R * 3, 2.2, cq.Vector(-1.5, 0, -.5))], 'fili'), 'Masso')
            core = cut(core, [cq.Solid.makeBox(3 + 2 * e, R * 3, 2.2 + e, cq.Vector(-1.5 - e, 0, -.5))], 'fili')
        name = f' {m + 1}' if v.count > 1 else ''
        out.append(k.part(f'Masso{name}', shell, ROCK_TINT[v.stone], at=(c[0], c[1], 0)))
        out.append(k.part(f'Masso{name} · lava', single(core, 'Cuore di lava'), LAVA, 'scenery_glass', at=(c[0], c[1], 0)))
    return out


# ---------------------------------------------------------------- smoke
@piece('smoke', 'Fumo', 'volcano', 'Pennacchio a sbuffi, da infilare in un foro o da appoggiare',
       [mm('height', 'Altezza', 60, 20, 180), mm('wide', 'Larghezza degli sbuffi', 34, 12, 100), count('puffs', 'Sbuffi', 4, 2, 6), mm('peg', 'Diametro del perno', 8, 4, 20, .5)],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti; in bianco o grigio trasparente si può illuminare.'])
def smoke(v, k):
    return [k.part('Fumo', _plume(v.peg / 2, v.height, v.wide, k.rng('smoke'), puffs=v.puffs), SMOKE)]
