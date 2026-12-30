"""Maya temple: stacking pyramid with its temple and water, ruined arch, columns, heads, statues, carved blocks and fire."""
from __future__ import annotations

import math

import numpy as np

from ..furniture import LED_BODY
from ..shapes import beam, beveled, block as brick, cq, peg_tube
from ..solids import circle, cut, facet_solid, fuse, ring_solid, single
from .common import TINT, WATER, tint
from .registry import check, count, light, mm, pct, pick, piece, vehicle

MOSS, FLAME, GOLD = '#5f7f3a', '#ffa832', '#c99a45'
SKIN = 1.4                          # water sheet of the pyramid, mm
PEG, PEG_DEEP = 2.5, 4.             # pegs between the storeys and in the statues
stone = lambda **more: tint(**more) | dict(default='sand')


# ---------------------------------------------------------------- small shared shapes
def rect(a, b, z, cx=0., cy=0.):
    return [(cx - a, cy - b, z), (cx + a, cy - b, z), (cx + a, cy + b, z), (cx - a, cy + b, z)]


def octa(a, b, z, cx=0., cy=0., c=.3):
    """Rectangle with its corners cut."""
    d = c * min(a, b)
    return [(cx + x, cy + y, z) for x, y in ((-a + d, -b), (a - d, -b), (a, -b + d), (a, b - d), (a - d, b), (-a + d, b), (-a, b - d), (-a, -b + d))]


def box(x0, x1, y0, y1, z0, z1):
    return brick(x0, x1, y0, y1, z0, z1)


def turn(s, a):
    return s.rotate((0, 0, 0), (0, 0, 1), a) if a else s


def move(s, x=0., y=0., z=0.):
    return s.translate(cq.Vector(x, y, z))


def plate(points, y0, y1):
    """Prism along Y from an (x, z) outline."""
    return ring_solid([[(x, y, z) for x, z in points] for y in (y0, y1)])


def spike(rings, apex):
    """Closed rings bottom to top, ended by a point: the top may be as jagged as wanted."""
    n, k = len(rings[0]), len(rings)
    V = [p for r in rings for p in r] + [apex]
    faces = [list(range(n))[::-1]]
    for i in range(k - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces += [[a, b, b + n], [a, b + n, a + n]]
    faces += [[(k - 1) * n + j, (k - 1) * n + (j + 1) % n, k * n] for j in range(n)]
    return facet_solid(V, faces)


# ---------------------------------------------------------------- fire
def flame_shape(r, h, g):
    """Twisted tongue of fire with two smaller ones, flat underneath."""
    n, phase = 8, g.random() * 6.28
    sway = (g.random(2) - .5) * .5 * r

    def ring(f, z, t):
        c = sway * (z / h) ** 2 * 2
        return [(c[0] + f * r * (1 + .2 * math.cos(3 * a)) * math.cos(a + t), c[1] + f * r * (1 + .2 * math.cos(3 * a)) * math.sin(a + t), z) for a in [phase + 2 * math.pi * i / n for i in range(n)]]
    body = ring_solid([ring(.7, 0, 0), ring(1, .28 * h, .35), ring(.72, .52 * h, .8), ring(.36, .76 * h, 1.3), ring(.1, h, 1.7)])
    tongues = []
    for i in range(2):
        a = phase + 2.6 * i + g.random()
        long, q = h * (.42 + .18 * g.random()), r * .42
        c, s = math.cos(a), math.sin(a)
        t = [circle(q, .16 * h, 6, (c * r * .35, s * r * .35)), circle(q * .7, .16 * h + .55 * long, 6, (c * r * .85, s * r * .85)), circle(.3, .16 * h + long, 6, (c * r * .95, s * r * .95))]
        tongues.append(ring_solid(t))
    return single(fuse(body, tongues, 'fiamma'), 'Fiamma')


def flame(r, h, spigot, gap, led, g):
    """Translucent flame with a round foot that enters a socket ``spigot + gap`` wide and 3 mm deep."""
    body = move(flame_shape(r, h, g), z=2.6)
    foot = ring_solid([circle(spigot - .4, -.4, 24), circle(spigot, 0, 24), circle(spigot, 2.4, 24), circle(min(spigot, .6 * r), 3.4, 24)])
    s = move(single(fuse(foot, [body], 'fiamma'), 'Fiamma'), z=-2.6)
    if led:
        d = LED_BODY[led][0]
        s = single(cut(s, [ring_solid([circle(d / 2 + gap, -4, 12), circle(d / 2 + gap, -1.4, 12), circle(.4, -1.4 + d / 2 + .4, 12)])], 'posto del LED'), 'Fiamma')
    return s                                                     # z = 0: top of the socket


def led_bore(led, gap, tip, x=0., y=0., start=-1.):
    """LED pushed from below: room for the rim, then the body up to ``tip``."""
    d, long, rim = LED_BODY[led]
    seat = max(start + 1.2, tip - long + 1.2)
    return [cq.Solid.makeCylinder(rim / 2 + gap, seat - start, cq.Vector(x, y, start)), cq.Solid.makeCylinder(d / 2 + gap, tip - seat + .4, cq.Vector(x, y, seat - .1))]


def wires(y1, x=0., y0=0.):
    """Groove under the base, from the LED to the back."""
    return box(x - 1.6, x + 1.6, y0, y1, -1, 2.4)


# ---------------------------------------------------------------- pyramid
class Pyramid:
    def __init__(self, v):
        self.n, self.h, self.W0 = v.storeys, v.rise, v.width / 2
        self.batter = self.h * (.52 - .3 * v.slope)
        self.run = self.batter + self.h * (.66 - .4 * v.slope)
        self.terrace = self.run - self.batter
        self.W = [self.W0 - i * self.run for i in range(self.n)]
        self.T = [w - self.batter for w in self.W]
        need = 17. if v.temple == 'none' else 19.
        if self.W[-1] < need:
            most = 1 + int((self.W0 - need) // self.run)
            raise ValueError(f'Piramide: con questa base ci stanno al massimo {max(1, most)} piani: allargala, abbassa i piani o rendila più ripida.')
        self.cornice = min(1.4, .1 * self.h)
        self.p = self.terrace + 3.                               # stairs in front of the foot of a storey
        self.steps = max(3, min(int(self.run / 1.9), round(self.h / 2.2)))
        self.sw = min(v.stair, 1.5 * self.T[-1]) if v.stairs else 0.
        self.cw = max(7., min(.42 * max(v.stair, 20.), self.T[-1])) if v.water else 0.
        if v.water:
            self.sw = max(self.sw, self.cw + 4.4) if v.stairs else self.cw + 4.4
        t = self.T[-1]
        self.ta = max(9.5, .66 * t)
        self.tb = max(8., min(.52 * t, t - 4.5))
        self.ty = t - self.tb - 2.

    def front(self, i):
        return -(self.W[i] + self.p)


def _storey_body(v, q, i, g):
    W, T, h, c = q.W[i], q.T[i], q.h, q.cornice
    sq = lambda a, z: rect(a, a, z)
    if v.style == 'tablero':
        z1 = .5 * h
        body = ring_solid([sq(W, 0), sq(W - q.batter, z1), sq(W - q.batter + c, z1 + c), sq(W - q.batter + c, h)])
    else:
        body = ring_solid([sq(W, 0), sq(T + c * (2 * c / h) * 0, h - 2 * c), sq(T + c, h - c), sq(T + c, h)])
    tools = []
    face = T + c
    if v.style == 'tablero':                                     # sunk panels with a glyph left standing
        z0, z1 = .5 * h + c + 1.2, h - 1.6
        if z1 - z0 >= 2.4:
            m = max(2, int(2 * face / max(9., 1.5 * (z1 - z0))))
            step = (2 * face - 5) / m
            for j in range(m):
                x0 = -face + 2.5 + j * step + .9
                x1 = x0 + step - 1.8
                panel = box(x0, x1, -face - 1, -face + .9, z0, z1)
                w, t = x1 - x0, z1 - z0
                kind = int(g.integers(0, 3))
                a, b = (.3, .3) if kind == 0 else (.14, .32) if kind == 1 else (.34, .12)
                knob = box(x0 + a * w, x1 - a * w, -face - 2, -face + 2, z0 + b * t, z1 - b * t)
                panel = cut(panel, [knob], 'riquadro')
                tools += [turn(s, r) for r in (0, 90, 180, 270) if not (r == 0 and q.sw and x0 < q.sw / 2 and x1 > -q.sw / 2) for s in panel.Solids()]
    else:                                                        # courses of stones, the bed joints are in the profile itself
        u = max(1., W / 55.)
        rows = max(2, round((h - 2 * c) / (4.6 * u)))
        zs = [(h - 2 * c) * j / rows for j in range(rows + 1)]
        at = lambda z: W - q.batter * min(1., z / (h - 2 * c))
        rings = [sq(W, 0)]
        for z in zs[1:-1]:
            rings += [sq(at(z - .6), z - .6), sq(at(z) - .6, z), sq(at(z + .6), z + .6)]
        body = ring_solid(rings + [sq(T, h - 2 * c), sq(T + c, h - c), sq(T + c, h)])
        for j, (z0, z1) in enumerate(zip(zs[:-1], zs[1:])):
            lo, hi = z0 + (.45 if j else .3), z1 - .45
            span = at(z1) - 2.
            x = -span + (4 + 5 * g.random()) * u * (1 if j % 2 else 1.6)
            joints = []
            while x < span - 3:
                joints.append(ring_solid([rect(.3, 1.4, lo, x, -at(lo) - .75), rect(.3, 1.4, hi, x, -at(hi) - .75)]))
                x += (8 + 6 * g.random()) * u
            tools += [turn(t, r) for r in (0, 90, 180, 270) for t in joints if not (r == 0 and q.sw and abs(t.Center().x) < q.sw / 2)]
    if v.style == 'ruin':                                        # corners and edges knocked off
        for _ in range(int(5 + W / 7)):
            a, r = 2 * g.random() - 1, 90 * int(g.integers(0, 4))
            if g.random() < .35:
                a = math.copysign(1., a)
            x, size = a * face, 2.5 + min(3.8, .06 * W) * g.random()
            if r == 0 and abs(x) < q.sw / 2 + size:
                continue
            chip = beveled(-size, size, -size * .8, size * .8, -size * .8, size * .8, size * .3).rotate((0, 0, 0), (1, 1, .4), 30 + 40 * g.random())
            tools.append(turn(move(chip, x, -face - .2 * size, h - .3 * size), r))
    return cut(body, tools, f'piano {i + 1}') if tools else body


def _flight(q, i, x0, x1, back, deep=0.):
    """Steps of one storey between x0 and x1, set ``deep`` back from the front."""
    r, d = q.h / q.steps, q.run / q.steps
    y = q.front(i) + deep
    pts = [(back, 0.), (back, q.h)]
    for j in range(q.steps - 1, -1, -1):
        pts += [(y + j * d, (j + 1) * r), (y + j * d, j * r)]
    return beam(pts[::-1], x0, x1)


def _stair(q, v, i, body):
    W = q.W[i]
    back = -(W - q.batter - 1.5)
    r, d = q.h / q.steps, q.run / q.steps
    y = q.front(i)
    rail = lambda x0, x1: beam([(y - .8, 0.), (back + .37, 0.), (back + .37, q.h), (y + (q.steps - 1) * d - .8, q.h), (y - .8, 1.7 * r)], x0, x1)
    adds, half = [], q.sw / 2
    inner = q.cw / 2 if q.cw else 0.
    for s in (-1, 1):
        adds.append(rail(*sorted((s * (half - .3), s * (half + 1.9)))))
        if q.cw:
            adds.append(rail(*sorted((s * inner, s * (inner + 1.8)))))
    if q.cw:
        adds.append(_flight(q, i, -inner - .2, inner + .2, back, 2.2))
        if half - .3 > inner + 1.8 + 1.5:
            adds += [_flight(q, i, *sorted((s * (inner + 1.6), s * (half - .1))), back + .2) for s in (-1, 1)]
    else:
        adds.append(_flight(q, i, -half, half, back))
    return fuse(body, adds, f'scala del piano {i + 1}')


def _water_sheet(q, i, back, gap):
    """Stepped ribbon that lies on the bed of one storey (z = 0: foot of the storey)."""
    r, d, t = q.h / q.steps, q.run / q.steps, SKIN
    y = q.front(i) + 2.2
    bed = [(y, 0.)]
    for j in range(q.steps):
        bed += [(y + j * d, (j + 1) * r), (y + (j + 1) * d, (j + 1) * r)]
    top = i == q.n - 1
    end = back if top else q.front(i + 1) + 2.2 - t
    bed[-1] = (end, q.h)
    over = [(a - t, b + t) for a, b in bed[1:-1]]
    pts = bed + [(end, q.h + t)] + over[::-1]
    if i == 0:                                                   # the splash in front of the foot
        pts += [(y - t, t), (y - 10, t), (y - 10, 0.)]
    else:
        pts += [(y - t, 0.)]
    return beam(pts, -q.cw / 2 + gap, q.cw / 2 - gap)


def _temple(v, k, q, g):
    a, b, w = q.ta, q.tb, 2.4
    s = min(a, b) - w
    rise = (s - .8) * 1.28                                       # corbel vault at 52 degrees
    spring = max(9., .5 * a + 2)
    th = spring + rise + 1.
    base = ring_solid([rect(a, b, -1.6), rect(a, b, th - 1.3), rect(a + 1.3, b + 1.3, th), rect(a + 1.3, b + 1.3, th + 2.4)])
    adds, tools = [], []
    top = th + 2.4
    if v.temple == 'comb':                                       # stepped roof comb with slits
        hc = .75 * th
        cy = b * .15
        comb = plate([(-.85 * a, top - .5), (.85 * a, top - .5), (.85 * a, top + .34 * hc), (.62 * a, top + .34 * hc), (.62 * a, top + .68 * hc), (.36 * a, top + .68 * hc), (.36 * a, top + hc), (-.36 * a, top + hc), (-.36 * a, top + .68 * hc), (-.62 * a, top + .68 * hc), (-.62 * a, top + .34 * hc), (-.85 * a, top + .34 * hc)], cy - 1.5, cy + 1.5)
        slits = []
        for x in (-.52 * a, 0., .52 * a):
            h1 = top + (.62 * hc if x == 0 else .2 * hc)
            slits.append(plate([(x - 1.1, top + .1 * hc), (x + 1.1, top + .1 * hc), (x + 1.1, h1), (x, h1 + 1.4), (x - 1.1, h1)], cy - 3, cy + 3))
        adds.append(cut(comb, slits, 'cresta'))
    elif v.temple == 'flat':                                     # merlons on the roof
        m = max(3, int(a / 3.2))
        for i in range(m):
            x = -a - 1.3 + (2 * a + 2.6) * (i + .5) / m
            for y in (-b - 1.3 + 1.2, b + 1.3 - 1.2):
                adds.append(beveled(x - 1.3, x + 1.3, y - 1.2, y + 1.2, top - .4, top + 3.2, .5))
    else:                                                        # hipped thatch roof
        hr = min(a, b) * 1.15
        roof = ring_solid([rect(a + 1., b + 1., top - .6), rect(a - b + 1.6, 1.6, top + hr)])
        cuts = []
        z = top + 1.6
        while z < top + hr - 2:
            f = 1 - (z - top + .6) / (hr + .6)
            cuts += cut(box(-a - 3, a + 3, -b - 3, b + 3, z, z + .6), [ring_solid([rect(1.6 + (a - b) + (b - .6) * f - .65, 1.6 + (b - .6) * f - .65, z - 1), rect(1.6 + (a - b) + (b - .6) * f - .65, 1.6 + (b - .6) * f - .65, z + 2)])], 'paglia').Solids()
            z += 2.4
        adds.append(cut(roof, cuts, 'tetto'))
    body = fuse(base, adds, 'tempio') if adds else base
    tools.append(ring_solid([rect(s + (a - b if a > b else 0), s + (b - a if b > a else 0), -3), rect(s + (a - b if a > b else 0), s + (b - a if b > a else 0), spring), rect(.8 + max(0, a - b), .8 + max(0, b - a), spring + rise)]))
    dw = min(.45 * a, 5.2)
    dz = spring - 1.
    door = plate([(-dw, -3), (dw, -3), (dw, dz - 1.2 * dw), (0, dz), (-dw, dz - 1.2 * dw)], -b - 3, -b + w + 1.5)
    tools.append(door)
    for side in (-1, 1):                                         # side windows
        t = beam([(-1.5, 4.), (1.5, 4.), (1.5, spring - 2.4), (0, spring - .8), (-1.5, spring - 2.4)], *sorted((side * (a - w - 1), side * (a + 3))))
        tools.append(t)
    for x in (-a + 2.2, -dw - 1.8, dw + 1.8, a - 2.2):           # pilasters as grooves
        tools.append(box(x - .35, x + .35, -b - 2, -b + .6, 0, th - 2.2))
    tools.append(box(-a - 2, a + 2, -b - 2, -b + .6, spring + .5, spring + 1.2))
    return single(cut(body, tools, 'tempio'), 'Tempietto')


def _pyramid_note(v, k):
    q = Pyramid(v)
    out = ['Piani e tempietto si stampano in piedi, senza supporti.']
    if v.water:
        out.append('Le strisce d’acqua si stampano coricate su un fianco, in materiale trasparente.')
    if v.led != '0':
        out.append('Il LED sta nel piano più alto e illumina il tempietto: i fili scendono nel foro centrale ed escono da dietro.')
    return out


def _pyramid_steps(v, k):
    out = ['Impila i piani dal più grande: i pioli entrano nei fori del piano sopra, con la scala sempre davanti.']
    if v.led != '0':
        out.insert(0, 'Prima di impilare, spingi il LED da sotto nel foro dell’ultimo piano e fai scendere i fili.')
    if v.temple != 'none':
        out.append('Metti il tempietto nella sede sulla cima.')
    if v.water:
        out.append('Appoggia le strisce d’acqua nel canale, dal basso verso l’alto.')
    return out


@piece('pyramid', 'Piramide a gradoni', 'maya', 'Piani da impilare con scalinata, tempietto in cima, luce e cascata',
       [mm('width', 'Larghezza della base', 120, 64, 300), count('storeys', 'Piani', 3, 1, 7), mm('rise', 'Altezza di ogni piano', 16, 9, 40), pct('slope', 'Ripidezza', .5),
        pick('style', 'Muri', 'tablero', [('tablero', 'Riquadri scolpiti'), ('blocks', 'Blocchi di pietra'), ('ruin', 'In rovina')]),
        check('stairs', 'Scalinata davanti', True), mm('stair', 'Larghezza della scalinata', 30, 12, 90, when={'stairs': True}), check('water', 'Cascata al centro', False),
        pick('temple', 'In cima', 'comb', [('comb', 'Tempio con la cresta'), ('flat', 'Tempio con merli'), ('hut', 'Tempio con tetto di paglia'), ('none', 'Niente')]), light('0'), stone()],
       steps=_pyramid_steps, notes=_pyramid_note)
def pyramid(v, k):
    q, g = Pyramid(v), k.rng('pyramid')
    led, color = int(v.led), TINT[v.stone]
    out, water, z = [], [], 0.
    temple_front = q.ty - q.tb - .3 if v.temple != 'none' else q.T[-1] - 3
    for i in range(q.n):
        body = _storey_body(v, q, i, g)
        if q.sw:
            body = _stair(q, v, i, body)
        adds, tools = [], []
        if i < q.n - 1:                                          # pegs for the storey above
            x = q.W[i + 1] - 8.5
            adds = [peg_tube(PEG, q.h - .6, q.h + PEG_DEEP).translate(cq.Vector(s * x, 0, 0)) for s in (-1, 1)]
        if i:
            x = q.W[i] - 8.5
            tools = [cq.Solid.makeCylinder(PEG + k.gap, PEG_DEEP + .5, cq.Vector(s * x, 0, -.01)) for s in (-1, 1)]
        if i == q.n - 1 and v.temple != 'none':
            a, b = q.ta + k.gap, q.tb + k.gap
            tools.append(box(-a, a, q.ty - b, q.ty + b, q.h - 1.6, q.h + 9))
        if led:
            top = i == q.n - 1
            d, long, _ = LED_BODY[led]
            tip = q.h + 1.6
            ly = q.ty if v.temple != 'none' else 0.
            seat = max(2.5, tip - long + 1.2)
            if top:
                tools.append(cq.Solid.makeCylinder(6., seat + 1, cq.Vector(0, 0, -1)))
                if abs(ly) > 3.:                                 # the temple is set back: the shaft follows it
                    ly = math.copysign(3., ly)
                tools.append(cq.Solid.makeCylinder(d / 2 + k.gap, q.h + 2 - seat, cq.Vector(0, ly, seat)))
            else:
                tools.append(cq.Solid.makeCylinder(6., q.h + 2, cq.Vector(0, 0, -1)))
            if i == 0:
                tools.append(wires(q.W0 + 3))
        if adds:
            body = fuse(body, adds, f'pioli del piano {i + 1}')
        if tools:
            body = cut(body, tools, f'piano {i + 1}')
        pins = [(s * (q.W0 - 10), 6.) for s in (-1, 1)] if i == 0 else []
        out.append(k.part(f'Piramide · piano {i + 1}', single(body, f'Piramide: piano {i + 1}'), color, at=(0, 0, z), pins=pins))
        if v.water:
            water.append(k.part(f'Piramide · acqua {i + 1}', _water_sheet(q, i, temple_front, k.gap), WATER, 'scenery_water', at=(0, 0, z), print_frame=[0, 90, 0]))
        z += q.h
    if v.temple != 'none':
        out.append(k.part('Piramide · tempietto', _temple(v, k, q, g), color, at=(0, q.ty, z)))
    return out + water


# ---------------------------------------------------------------- ruined arch
class Arch:
    def __init__(self, v, k):
        self.w, self.c = k.passage(v.fits_for, v.span, v.clear)
        self.pw = max(v.pier, .09 * max(self.w, self.c))
        self.D = max(v.depth, .05 * max(self.w, self.c))
        self.a = self.w / 2
        self.lintel = max(7., .12 * self.w)
        self.xc = self.a + self.pw / 2


def _courses(body, x0, x1, z0, z1, D, g, step=None):
    """Stone joints cut on the front and back of a plate between x0..x1, z0..z1."""
    u = max(1., max(z1 - z0, x1 - x0) / 80.)                  # large arches have large stones
    step = (step or 7.5) * u
    tools = []
    rows = max(1, round((z1 - z0) / step))
    zs = [z0 + (z1 - z0) * j / rows for j in range(rows + 1)]
    for y in (-D / 2, D / 2):
        for j, (lo, hi) in enumerate(zip(zs[:-1], zs[1:])):
            if j:
                tools.append(box(x0 - 1.3, x1 + 1.3, y - .55, y + .55, lo - .3, lo + .3))
            x = x0 + (3.5 + 4 * g.random()) * u * (1 if j % 2 else 1.7)
            while x < x1 - 3:
                tools.append(box(x - .3, x + .3, y - .6, y + .6, lo + .2, hi - .2))
                x += (8 + 7 * g.random()) * u
    return cut(body, tools, 'fughe')


def _chips(body, edges, D, g, many):
    """Bites out of the outline: ``edges`` = points (x, z) on the outside."""
    tools = []
    for x, z in edges:
        if g.random() < many:
            r = 1.2 + 2.4 * g.random()
            a = g.random() * 1.5
            pts = [(x + r * math.cos(a + 2 * math.pi * i / 4), z + r * .8 * math.sin(a + 2 * math.pi * i / 4)) for i in range(4)]
            tools.append(plate(pts, -D, D))
    if not tools:
        return body
    parts = cut(body, tools, 'sbrecciature').Solids()
    return max(parts, key=lambda s: s.Volume())                  # a chip may free a crumb: it falls


def _mask(x, z, s, y):
    """Small carved face standing out of a front at ``y``; ``s`` = half width."""
    q = [plate([(x - s, z - s * .8), (x + s, z - s * .8), (x + s, z + s * .8), (x - s, z + s * .8)], y - .9, y + .4)]
    bump = lambda cx, cz, a, b, d: beveled(x + cx - a, x + cx + a, y - d, y + .2, z + cz - b, z + cz + b, min(a, b, d) * .22)
    q += [bump(-.45 * s, .3 * s, .26 * s, .16 * s, 1.9), bump(.45 * s, .3 * s, .26 * s, .16 * s, 1.9), bump(0, -.02 * s, .16 * s, .34 * s, 2.3), bump(0, -.52 * s, .5 * s, .13 * s, 1.9)]
    return q


def _vine(x, top, long, y, g):
    """Wavy stem with leaves, standing out of a front at ``y``."""
    out, z, n = [], top, max(3, int(long / 4.5))
    px = x
    for i in range(n):
        z1 = top - long * (i + 1) / n
        nx = x + (1.6 if i % 2 else -1.6) * (.4 + g.random())
        out.append(plate([(px - .7, z + .4), (px + .7, z + .4), (nx + .7, z1 - .4), (nx - .7, z1 - .4)], y - .8 - .02 * i, y + .45))
        side = 1 if i % 2 else -1
        leaf = [(nx, z1 - .2), (nx + side * 1.8, z1 - .9), (nx + side * 3.2, z1 + .6), (nx + side * 1.4, z1 + 1.5)]
        out.append(plate(leaf if side > 0 else leaf[::-1], y - 1.15 - .03 * i, y + .4))
        px, z = nx, z1
    return out


def _decorate(body, adds, what):
    return single(fuse(body, adds, what), what) if adds else single(body, what)


def _tenon(x, z, D, g_=0.):
    """Square tongue (``g_`` > 0: its socket) on top of a pier."""
    return box(x - 2.6 - g_, x + 2.6 + g_, -D * .24 - g_, D * .24 + g_, z - (.6 if not g_ else .01), z + 4. + (.5 if g_ else 0.))


@piece('ruin_arch', 'Arco in rovina', 'maya', 'Pilastri e architrave da montare; ci passano treni, montagne russe e il canale d’acqua',
       [pick('style', 'Forma', 'corbel', [('corbel', 'Volta maya a gradini'), ('lintel', 'Architrave'), ('broken', 'Crollato')]), vehicle(),
        mm('span', 'Larghezza del passaggio', 34, 12, 300, when={'fits_for': 'none'}), mm('clear', 'Altezza del passaggio', 40, 12, 300, when={'fits_for': 'none'}),
        mm('pier', 'Larghezza dei pilastri', 14, 9, 60), mm('depth', 'Spessore', 14, 8, 60), pct('wear', 'Quanto è rovinato', .5), check('mask', 'Mascherone', True), check('vines', 'Liane', True), stone()],
       steps=lambda v, k: ['Incastra l’architrave sui pilastri: i tasselli quadrati entrano da sopra.'] if v.style != 'corbel' else ['Metti le due metà ai lati del passaggio e chiudile in alto con la lastra: i tasselli entrano da sopra.'],
       notes=lambda v, k: ['Stampa tutti i pezzi coricati sulla schiena: niente supporti.'])
def ruin_arch(v, k):
    q, g = Arch(v, k), k.rng('ruin_arch')
    a, c, pw, D, xc, lin = q.a, q.c, q.pw, q.D, q.xc, q.lintel
    color, lying, e = TINT[v.stone], [-90, 0, 0], k.gap
    out = []
    plinth = lambda s: plate([(s * a, 0), (s * (a + pw + 2.2), 0), (s * (a + pw + 2.2), 4.), (s * (a + pw), 6.2), (s * a, 6.2)][::int(s)], -D / 2 - .02, D / 2)

    def pier(s, top, jag=False):
        x0, x1 = a, a + pw
        outline = [(x0, 0), (x1 + 2.2, 0), (x1 + 2.2, 4), (x1, 6.2), (x1, top)]
        if jag:
            outline += [(x1 - pw * (j + 1) / 5, top + (4 if j % 2 == 0 else -1) * g.random()) for j in range(4)] + [(x0, top)]
        else:
            outline += [(x0, top)]
        body = plate([(s * x, z) for x, z in outline][::s], -D / 2, D / 2)
        body = _courses(body, *sorted((s * x0, s * x1)), 6.2, top, D, g)
        return _chips(body, [(s * x1, 8 + (top - 12) * g.random()) for _ in range(3)], D, g, v.wear)

    if v.style == 'corbel':
        gx = max(1.2, min(4., .1 * a))
        rise = (a - gx) * 1.15
        n = max(3, round(rise / 6.5))
        zt = c + rise + 3.
        for s in (-1, 1):
            inner = [(a, c)]
            for j in range(n):
                x = a - (a - gx) * (j + 1) / n
                z = c + rise * (j + 1) / n
                inner += [(x + (a - gx) / n * .8, z - rise / n * .12), (x, z)]
            outline = [(a, 0), (a + pw + 2.2, 0), (a + pw + 2.2, 4), (a + pw, 6.2), (a + pw, zt), (gx, zt)] + inner[::-1]
            body = plate([(s * x, z) for x, z in outline][::s], -D / 2, D / 2)
            body = _courses(body, *sorted((s * gx, s * (a + pw))), 6.2, zt, D, g, 7.)
            body = _chips(body, [(s * (a + pw), 8 + (zt - 14) * g.random()) for _ in range(4)], D, g, v.wear)
            body = single(fuse(body, [_tenon(s * xc, zt, D)], 'tassello'), 'Arco')
            if v.vines:
                body = _decorate(body, _vine(s * (a + pw * .55), zt - 1.5, zt * (.25 + .3 * g.random()), -D / 2, g), 'Arco: liane')
            out.append(k.part(f'Arco · metà {"sinistra" if s < 0 else "destra"}', body, color, print_frame=lying, pins=[(s * xc, 0)]))
        X = a + pw
        top = [(-X - 1.8, zt), (X + 1.8, zt), (X + 1.8, zt + lin * .55)]
        m = max(5, int(2 * X / max(7., X / 6)) | 1)
        for i in range(m):                                       # broken crest of merlons
            x1, x0 = X + 1.8 - (2 * X + 3.6) * i / m, X + 1.8 - (2 * X + 3.6) * (i + 1) / m
            tall = zt + lin * (.55 + (0 if i % 2 else .6 * (1 - .8 * v.wear * g.random())))
            top += [(x1, tall), (x0, tall)]
        top += [(-X - 1.8, zt + lin * .55)]
        slab = plate([p for i, p in enumerate(top) if i == 0 or math.dist(p, top[i - 1]) > .05], -D / 2, D / 2)
        slab = cut(slab, [_tenon(s * xc, zt, D, e) for s in (-1, 1)] + [box(-X - 4, X + 4, -D / 2 - 1, -D / 2 + .6, zt + lin * .55 - .9, zt + lin * .55 - .3)], 'lastra')
        face = max(4., min(.25 * a + 2, lin * .75))
        adds = _mask(0, zt + max(lin * .5, face * .8 + .3), face, -D / 2) if v.mask else []
        if v.vines:
            adds += _vine(-a * .7 * g.random(), zt + lin * .5, lin * .5 - 1.4, -D / 2, g)
        out.append(k.part('Arco · lastra di chiusura', _decorate(slab, adds, 'Arco: lastra'), color, print_frame=lying))
        return out

    broken = v.style == 'broken'
    X = a + pw
    for s in (-1, 1):
        top = c * (.55 + .25 * (1 - v.wear)) if broken and s > 0 else c
        body = pier(s, top, jag=broken and s > 0)
        if not (broken and s > 0):
            body = fuse(body, [_tenon(s * xc, c, D)], 'tassello')
        body = single(body, 'Arco: pilastro')
        if v.vines:
            body = _decorate(body, _vine(s * (a + pw * .5), top - 3, top * (.3 + .3 * g.random()), -D / 2, g), 'Arco: liane')
        out.append(k.part(f'Arco · pilastro {"sinistro" if s < 0 else "destro"}', body, color, print_frame=lying, pins=[(s * xc, 0)]))
    if broken:
        end = -a + min(.8 * a, .7 * pw)
        outline = [(-X - 1.6, c), (end - 3, c), (end - 1 - 2 * g.random(), c + lin * .3), (end + 2, c + lin * .55), (end - 2, c + lin * .8), (end, c + lin), (-X - 1.6, c + lin)]
    else:
        outline = [(-X - 1.6, c), (X + 1.6, c), (X + 1.6, c + lin), (-X - 1.6, c + lin)]
        outline = outline[:3] + [(X * .72, c + lin), (X * .72, c + lin * 1.55), (-X * .72, c + lin * 1.55), (-X * .72, c + lin)] + outline[3:]
    beam_ = plate(outline, -D / 2 - .03, D / 2)
    beam_ = _courses(beam_, -X - 1.6, (end - 2 if broken else X + 1.6), c, c + lin, D + .06, g, lin)
    beam_ = cut(beam_, [_tenon(s * xc, c, D, e) for s in ((-1,) if broken else (-1, 1))] + [box(-X - 4, (end - 3 if broken else X + 4), -D / 2 - 1, -D / 2 + .5, c + lin - 2., c + lin - 1.4)], 'architrave')
    adds = _mask(-xc if broken else 0, c + lin * .55, max(3.5, lin * .5), -D / 2 - .03) if v.mask else []
    out.append(k.part('Arco · architrave', _decorate(beam_, adds, 'Arco: architrave'), color, print_frame=lying))
    if broken:
        s = max(5., pw * .7)
        rock = beveled(-s * .7, s * .7, -s * .5, s * .5, 0, s * .7, s * .18)
        rock = cut(rock, [box(-s * .4, s * .4, -s * .25, s * .25, s * .7 - .7, s)], 'blocco')
        out.append(k.part('Arco · blocco caduto', turn(rock, 15 + 50 * g.random()), color, at=(xc + s * .3, -D / 2 - s - 1.5, 0)))
    return out


# ---------------------------------------------------------------- columns
@piece('column', 'Colonna', 'maya', 'Intera col capitello o spezzata, con il rocchio caduto',
       [pick('style', 'Forma', 'drums', [('drums', 'Rocchi scanalati'), ('square', 'Pilastro scolpito'), ('twisted', 'Attorcigliata')]), mm('height', 'Altezza', 56, 16, 240),
        mm('thick', 'Spessore', 15, 7, 60), pct('broken', 'Quanto è spezzata', .5), check('fallen', 'Pezzo caduto', True), stone()],
       steps=lambda v, k: ['Metti la colonna in piedi' + (' e il pezzo caduto davanti.' if v.fallen else '.')],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti.'] + (['Il pezzo caduto si stampa in piedi su una delle sue facce piane.'] if v.fallen else []))
def column(v, k):
    g = k.rng('column')
    R, H = v.thick / 2, v.height * (1 - .35 * v.broken)
    n = 24 if v.style != 'square' else 8
    drum = max(5., v.thick * (.75 if v.style != 'square' else 1.3))
    nd = max(1, round((H - 4) / drum))
    z0, step = 4., (H - 4) / nd

    def ring(r, z, t=0.):
        if v.style == 'square':
            return octa(r * .92, r * .92, z, c=.16)
        flute = lambda i: 1 - (.09 if i % 2 else 0.)
        return [(r * flute(i) * math.cos(t + 2 * math.pi * i / n), r * flute(i) * math.sin(t + 2 * math.pi * i / n), z) for i in range(n)]
    twist = lambda z: (z / max(8., v.thick * 1.6)) * 1.5 if v.style == 'twisted' else 0.
    rings = []
    for i in range(nd):
        a, b = z0 + i * step, z0 + (i + 1) * step
        r = R * (1 - .1 * i / max(1, nd))
        rings.append(ring(r - .7, a + (.01 if i else -1.), twist(a)))
        rings.append(ring(r, a + .7, twist(a + .7)))
        m = 3 if v.style == 'twisted' else 1
        for j in range(1, m):
            rings.append(ring(r, a + .7 + (b - a - 1.4) * j / m, twist(a + .7 + (b - a - 1.4) * j / m)))
        if i < nd - 1 or v.broken < .05:
            rings.append(ring(r, b - .7, twist(b - .7)))
    top_r = R * (1 - .1 * (nd - 1) / max(1, nd))
    if v.broken >= .05:
        tooth = min(.3 * v.thick, .25 * step) * (.5 + v.broken)
        tilt = g.random() * 6.28
        jag = [(x, y, H - tooth * .5 + tooth * (.55 * math.cos(math.atan2(y, x) - tilt) + .9 * (g.random() - .5))) for x, y, _ in ring(top_r, H, twist(H))]
        shaft = spike(rings + [jag], (0, 0, H + tooth * (.4 * g.random() - .2)))
    else:
        shaft = ring_solid(rings + [ring(top_r - .7, H, twist(H))])
    s = R + 2.4
    base = ring_solid([rect(s, s, 0), rect(s, s, 2.6), rect(s - 1.3, s - 1.3, 4.6)])
    adds = [shaft]
    if v.broken < .05:                                           # capital
        adds.append(ring_solid([octa(top_r * .9, top_r * .9, H - .8, c=.3), octa(R + 2, R + 2, H + R * .45, c=.12), octa(R + 2, R + 2, H + R * .45 + 3, c=.12)]))
    body = fuse(base, adds, 'colonna')
    if v.style == 'square':                                      # glyphs on the four faces
        tools = []
        for i in range(nd):
            a, b = z0 + i * step + 1.8, z0 + (i + 1) * step - 1.8
            if i == nd - 1 and v.broken >= .05:
                b -= 3.
            if b - a < 3:
                continue
            f = R * (1 - .1 * i / max(1, nd)) * .92
            w = f * .6
            frame = cut(box(-w, w, -f - 1, -f + .8, a, b), [box(-w + 1, w - 1, -f - 2, -f + 2, a + 1, b - 1)], 'glifo')
            dot = int(g.integers(0, 3))
            mark = box(-w * (.3 if dot != 1 else .55), w * (.3 if dot != 1 else .55), -f - 1, -f + .8, (a + b) / 2 - (b - a) * (.14 if dot != 2 else .02) - .5, (a + b) / 2 + (b - a) * (.14 if dot != 2 else .02) + .5)
            tools += [turn(t, r) for r in (0, 90, 180, 270) for t in [*frame.Solids(), mark]]
        body = cut(body, tools, 'glifi') if tools else body
    out = [k.part('Colonna', single(body, 'Colonna'), TINT[v.stone], pins=[(0, 0)] if R > 4.5 else ())]
    if v.fallen:
        long = v.thick * (.8 + .6 * g.random())
        r = R * .9
        sec = [(r * math.cos(math.pi / 12 + 2 * math.pi * i / 12 - math.pi / 2), r * math.sin(math.pi / 12 + 2 * math.pi * i / 12 - math.pi / 2)) for i in range(12)]
        low = min(z for _, z in sec)
        piece_ = beam([(y, z - low) for y, z in sec], -long / 2, long / 2)
        tools = [beam([(y * .62, (z) * .62 - low) for y, z in sec], s_ * long / 2 - .7, s_ * long / 2 + .7) for s_ in (-1, 1)]
        core = [beam([(y * .34, z * .34 - low) for y, z in sec], s_ * long / 2 - 2, s_ * long / 2 + 2) for s_ in (-1, 1)]
        grooves = [cut(t, [c_], 'anello') for t, c_ in zip(tools, core)]
        piece_ = single(cut(piece_, grooves, 'rocchio'), 'Rocchio')
        ang = 90 * g.random() - 45
        far = s + .5 * long * abs(math.sin(math.radians(ang))) + r + 1.5
        out.append(k.part('Colonna · pezzo caduto', turn(piece_, ang), TINT[v.stone], at=(R * (g.random() - .5), -far, 0), print_frame=[90, ang - 90, 0]))       # on one of its ends
    return out


# ---------------------------------------------------------------- heads
HEADS = [('olmec', 'Testa colossale con l’elmo'), ('mask', 'Re con le piume'), ('skull', 'Teschio')]


def head_shape(W, style, g, eyes_through=False):
    """The head of ``_head`` at any width: carved at 44 mm and scaled, so that small ones are the same head."""
    body, ze, front = _head(44., style, g, eyes_through)
    f = W / 44.
    return body.scale(f), ze * f, front * f


def _head(W, style, g, eyes_through):
    """A carved head standing on z = 0, ``W`` wide, looking towards -Y; returns (solid, z of the eyes, front)."""
    a = W / 2
    H = W * 1.16
    f, b = .76 * a, .76 * a
    levels = [(0., .72, .86), (.1, .86, 1.), (.26, .98, 1.), (.7, 1., 1.), (.84, .92, .96), (.94, .74, .84), (1., .46, .62)]
    if style == 'skull':
        levels = [(0., .56, .9), (.2, .6, .96), (.34, .86, 1.), (.66, .98, 1.), (.82, .92, .96), (.93, .72, .82), (1., .42, .58)]
    body = ring_solid([octa(a * s, (f * fr + b * s) / 2, z * H, cy=(b * s - f * fr) / 2, c=.42) for z, s, fr in levels])
    ridge = lambda pts, x0, x1: beam(pts, x0, x1)
    adds, tools = [], []
    ze = .56 * H
    n = .12 * a                                                  # how much features stand out
    if style != 'skull':
        # brow, nose and lips with 45 degree undersides
        adds.append(ridge([(-f + 1, ze + .11 * H - 1), (-f - n * 1.25, ze + .11 * H + n * 1.25), (-f - n * 1.25, ze + .11 * H + n * 1.25 + .05 * H), (-f + 1, ze + .11 * H + n * 2.5 + .08 * H)], -.62 * a, .62 * a))
        nz = .36 * H
        for s, w in ((1., .13), (.62, .24)):
            adds.append(ridge([(-f + 1 + .02 * s, nz - 1), (-f - 2.1 * n * s, nz + 2.1 * n * s), (-f - 1.3 * n * s, nz + .14 * H), (-f + 1, ze + .13 * H + .2 * s)], -w * a, w * a))
        for z, tall, w, out in ((.2 * H, .06 * H, .42, 1.1 * n), (.27 * H, .055 * H, .36, .9 * n)):
            adds.append(ridge([(-f + 1, z - 1), (-f - out, z + out), (-f - out, z + out + tall * .4), (-f + 1, z + out + tall)], -w * a, w * a))
        for s in (-1, 1):
            x = s * .42 * a
            almond = [(x - .24 * a, ze), (x - .08 * a, ze - .075 * H), (x + .1 * a, ze - .065 * H), (x + .24 * a, ze + .01 * H), (x + .08 * a, ze + .065 * H), (x - .1 * a, ze + .065 * H)]
            lid = plate(almond, -f - .6 * n - .01 * (s > 0), -f + 1)
            lid = cut(lid, [plate([(x + (px - x) * .62, ze + (pz - ze) * .55) for px, pz in almond], -f - 3 * n, -f - .1)], 'occhio')
            adds += lid.Solids()
            if not eyes_through:
                adds.append(beveled(x - .07 * a, x + .07 * a, -f - .55 * n, -f + 1, ze - .035 * H, ze + .035 * H, .015 * a))
            # ears with their plugs
            ear = beveled(*sorted((s * (a - 1), s * (a + 1.6 * n))), -.22 * a, .2 * a, .34 * H, .66 * H, .05 * a)
            plug = [(s * (a - 1), .45 * H), (s * (a + 3. * n), .45 * H)]
            r = .12 * a
            pts = [(r * math.cos(math.pi / 8 + math.pi * i / 4), r * math.sin(math.pi / 8 + math.pi * i / 4)) for i in range(8)]
            disc = beam([(y - .02 * a, z + .4 * H) for y, z in pts], *sorted((plug[0][0], plug[1][0])))
            adds += [ear, disc]
    if style == 'olmec':
        band = (ring_solid([octa(a * 1.0, (f + b) / 2, .7 * H, cy=(b - f) / 2, c=.42), octa(a * 1.0 + 1.7, (f + b) / 2 + 1.7, .7 * H + 2.2, cy=(b - f) / 2, c=.42),
                               octa(a * 1.0 + 1.7, (f + b) / 2 + 1.7, .8 * H, cy=(b - f) / 2, c=.42), octa(a * .95 + .8, (f + b) / 2, .86 * H, cy=(b - f) / 2, c=.42)]))
        emblem = [plate([(-.2 * a, .76 * H), (0, .72 * H), (.2 * a, .76 * H), (.2 * a, .9 * H), (0, .95 * H), (-.2 * a, .9 * H)], -f - 2.9, -f + 1.5)]
        adds += [band] + emblem
        for x in (-.62 * a, .62 * a):
            tools.append(box(x - .4, x + .4, -f - 8, -f + .2, .72 * H + 2, .86 * H))
        tools.append(box(-.08 * a, .08 * a, -f - 8, -f - 2.1, .79 * H, .86 * H))
    elif style == 'mask':
        band = ring_solid([octa(a * .99, (f + b) / 2, .72 * H, cy=(b - f) / 2, c=.42), octa(a * .99 + 1.4, (f + b) / 2 + 1.4, .72 * H + 2, cy=(b - f) / 2, c=.42), octa(a * .96 + 1.4, (f + b) / 2 + 1.2, .8 * H, cy=(b - f) / 2, c=.42)])
        adds.append(band)
        m = 7
        for i in range(m):                                       # feathers fanning out behind
            t = math.radians(-40 + 80 * i / (m - 1))
            long = H * (.62 - .12 * abs(t)) * (.9 + .2 * g.random())
            base = (math.sin(t) * a * .55, .7 * H)
            tip = (base[0] + math.sin(t) * long, base[1] + math.cos(t) * long)
            wx, wz = math.cos(t) * .15 * a, -math.sin(t) * .15 * a
            y0 = .2 * a + (.05 * a if i % 2 else 0)
            feather = plate([(base[0] - wx * .7, base[1] - wz * .7), (base[0] + wx * .7, base[1] + wz * .7), (tip[0] + wx, tip[1] + wz - .08 * H), (tip[0], tip[1]), (tip[0] - wx, tip[1] - wz - .08 * H)], y0, y0 + max(2.4, .14 * a) + .03 * i)
            quill = plate([(base[0] - wx * .12, base[1]), (base[0] + wx * .12, base[1]), (tip[0] + wx * .12, tip[1] - .1 * H), (tip[0] - wx * .12, tip[1] - .1 * H)], y0 - .7 - .02 * i, y0 + 1)
            adds += [feather, quill]
        jewel = beveled(-.13 * a, .13 * a, -f - 3, -f + 1.5, .71 * H, .83 * H, min(1., .06 * a))
        adds.append(jewel)
    else:                                                        # skull
        for s in (-1, 1):
            x = s * .42 * a
            tools.append(plate([(x - .26 * a, ze - .02 * H), (x - .12 * a, ze - .11 * H), (x + .14 * a, ze - .1 * H), (x + .26 * a, ze + .02 * H), (x + .1 * a, ze + .11 * H), (x - .14 * a, ze + .1 * H)], -f - 3, -f + .24 * a))
        tools.append(plate([(-.13 * a, .36 * H), (.13 * a, .36 * H), (0, .46 * H)], -f - 3, -f + .16 * a))
        adds.append(ridge([(-f + 1, ze + .13 * H - 1), (-f - n, ze + .13 * H + n), (-f - n, ze + .15 * H + n), (-f + 1, ze + .18 * H + 2 * n)], -.7 * a, .7 * a))
        for i in range(-3, 4):
            tools.append(box(i * .14 * a - .35, i * .14 * a + .35, -f - 4, -f + 1.3, .07 * H, .27 * H))
        tools.append(box(-.55 * a, .55 * a, -f - 4, -f + 1.1, .165 * H, .185 * H))
    body = fuse(body, adds, 'testa')
    if tools:
        body = cut(body, tools, 'testa')
    return single(body, 'Testa'), ze, -f


@piece('head', 'Testa di pietra', 'maya', 'Testa gigante: colossale, re piumato o teschio, anche con gli occhi accesi',
       [pick('style', 'Volto', 'olmec', HEADS), mm('width', 'Larghezza', 44, 22, 160), pct('wear', 'Pietra rovinata', .4), light('0'), stone()],
       steps=lambda v, k: ['Spingi il LED da sotto nel foro: la luce esce dagli occhi, i fili da dietro.'] if v.led != '0' else ['Appoggia la testa al suo posto.'],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti.'])
def head(v, k):
    g = k.rng('head')
    led = int(v.led)
    if led and v.width < 30:
        raise ValueError('Testa: per la luce deve essere larga almeno 30 mm.')
    body, ze, front = head_shape(v.width, v.style, g, eyes_through=bool(led))
    a, H = v.width / 2, v.width * 1.16
    tools = []
    if led:
        r = .48 * a
        top = ze + .08 * H
        tools.append(ring_solid([rect(r, r, 4.), rect(r, r, top), rect(.8, .8, min(H - 2.5, top + (r - .8) * 1.25))]))
        tools += led_bore(led, k.gap, 8.) + [wires(a * 1.3)]
        for s in (-1, 1):
            x = s * .42 * a
            tools.append(plate([(x - .09 * a, ze), (x, ze - .04 * H), (x + .09 * a, ze), (x, ze + .04 * H)], front - 8, -r + 1))
    for _ in range(int(v.wear * 7)):                             # cracks and knocks
        side = 1 if g.random() < .5 else -1
        x, z = side * a * (.55 + .45 * g.random()), H * (.15 + .7 * g.random())
        crack = plate([(0, 0), (.8, .2), (2.4 + 3 * g.random(), 5 + 4 * g.random())], -a * 2, 0)
        crack = crack.rotate((0, 0, 0), (0, 1, 0), 360 * g.random())
        tools.append(move(crack, x, front + 2.2, z))
    if tools:
        body = single(cut(body, tools, 'testa'), 'Testa')
    return [k.part('Testa', body, TINT[v.stone], pins=[] if led else [(0, 0)])]


# ---------------------------------------------------------------- statues
@piece('statue', 'Statua seduta', 'maya', 'Figura a gambe incrociate o sdraiata, anche con il braciere acceso',
       [pick('pose', 'Posa', 'offering', [('offering', 'Offre il braciere'), ('calm', 'Mani sulle ginocchia'), ('chacmool', 'Sdraiata (chac mool)')]),
        mm('height', 'Altezza', 58, 46, 180), pick('face', 'Volto', 'mask', HEADS), light('0', when={'pose': 'offering'}), stone()],
       steps=lambda v, k: (['Spingi il LED da sotto nel foro: i fili escono da dietro.'] if v.led != '0' else []) + ['Infila la fiamma nel braciere.'] if v.pose == 'offering' else ['Appoggia la statua al suo posto.'],
       notes=lambda v, k: ['La statua si stampa in piedi, senza supporti.'] + (['La fiamma va in materiale trasparente arancione o neutro.'] if v.pose == 'offering' else []))
def statue(v, k):
    g = k.rng('statue')
    H, color = v.height, TINT[v.stone]
    if v.pose == 'chacmool':
        return _chacmool(v, k, g)
    u = H / 58.
    led = int(v.led) if v.pose == 'offering' else 0
    P = 6 * u                                                    # plinth
    W, D = 21 * u, 16 * u
    plinth = beveled(-W, W, -D, D, 0, P, 1.2 * u)
    tools = [box(x - .9 * u, x + .9 * u, -D - 1, -D + .7, 1.6 * u, P - 1.6 * u) for x in np.linspace(-W + 5 * u, W - 5 * u, 7)]
    adds = []
    legs = ring_solid([octa(18 * u, 11 * u, P - 1, cy=-2 * u, c=.5), octa(19 * u, 12 * u, P + 3 * u, cy=-2 * u, c=.5), octa(16 * u, 9.5 * u, P + 7 * u, cy=-2 * u, c=.6)])
    adds.append(legs)
    for s in (-1, 1):                                            # knees and feet
        adds.append(ring_solid([octa(5 * u, 5.5 * u, P + .5 * u, s * 14 * u, -5 * u, .5), octa(4.5 * u, 5 * u, P + 8 * u, s * 14.5 * u, -5 * u, .6), octa(2.5 * u, 3 * u, P + 9.6 * u, s * 14.5 * u, -5 * u, .7)]))
        adds.append(beveled(*sorted((s * 1.2 * u, s * 11 * u)), -14.4 * u + .2 * (s > 0), -9 * u, P - .5, P + 3.6 * u, .9 * u))
    z0 = P + 5 * u
    torso = ring_solid([octa(8 * u, 6 * u, z0, cy=1.5 * u), octa(9 * u, 6.2 * u, z0 + 8 * u, cy=1.5 * u), octa(12 * u, 6.8 * u, z0 + 17 * u, cy=1.5 * u), octa(11.5 * u, 6 * u, z0 + 20 * u, cy=1.5 * u), octa(5 * u, 4 * u, z0 + 22.5 * u, cy=1.5 * u)])
    adds.append(torso)
    adds.append(ring_solid([octa(8.6 * u, 6.7 * u, z0 + 1 * u, cy=1.5 * u), octa(9.4 * u, 7.2 * u, z0 + 2.6 * u, cy=1.5 * u), octa(8.9 * u, 6.9 * u, z0 + 4.6 * u, cy=1.5 * u)]))   # belt
    adds.append(plate([(-7 * u, z0 + 19 * u), (0, z0 + 11 * u), (7 * u, z0 + 19 * u), (7 * u, z0 + 21 * u), (-7 * u, z0 + 21 * u)], -6.4 * u, -3 * u))   # collar
    hand = (4.6 * u, -9.5 * u) if v.pose == 'offering' else (14 * u, -6 * u)
    hz = P + (11 * u if v.pose == 'offering' else 10 * u)
    for s in (-1, 1):
        path = [((s * 12 * u, 1.5 * u, z0 + 17.5 * u), 3.1 * u), ((s * 14 * u, -.5 * u, z0 + 7.5 * u), 2.7 * u), ((s * hand[0], hand[1], hz), 2.4 * u)]
        for (p, r), (q, t) in zip(path[:-1], path[1:]):
            adds.append(ring_solid([circle(r, p[2], 8, (p[0], p[1])), circle(t, q[2], 8, (q[0], q[1]))][::1 if p[2] < q[2] else -1]) if abs(p[2] - q[2]) > 2 * u
                        else ring_solid([circle(r, p[2] - r, 8, (p[0], p[1])), circle(t, q[2], 8, (q[0], q[1]))][::1 if p[2] - r < q[2] else -1]))
        p, r = path[1]
        adds.append(cq.Solid.makeSphere(r * 1.06, cq.Vector(*p), angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360))
        adds.append(ring_solid([circle(2.6 * u, P + 1, 8, (s * hand[0], hand[1])), circle(2.9 * u, hz + .6 * u, 8, (s * hand[0], hand[1])), circle(1.8 * u, hz + 1.8 * u, 8, (s * hand[0], hand[1]))]))
    hw = 15 * u
    head_, _, _ = head_shape(hw, v.face, g)
    adds.append(move(head_, y=.6 * u, z=z0 + 21.6 * u))
    by, bz = -11.2 * u, P + 14 * u
    sp = max(2.2, 3.1 * u, LED_BODY[led][0] / 2 + 1.5 if led else 0.)     # foot of the flame
    br = max(5.6 * u, 4.4, sp + 1.8)
    if v.pose == 'offering':                                     # bowl in the lap, on its foot
        bowl = ring_solid([circle(br * .8, P + 2 * u, 20, (0, by)), circle(br * .75, bz - br * .55, 20, (0, by)), circle(br * 1.15, bz - .8, 20, (0, by)), circle(br * 1.15, bz + 1.2, 20, (0, by))])
        adds.append(bowl)
        tools.append(cq.Solid.makeCylinder(sp + k.gap, 6, cq.Vector(0, by, bz + 1.2 - 3.2)))
    body = fuse(plinth, adds, 'statua')
    if led:
        tools += led_bore(led, k.gap, bz + .2, y=by) + [box(-1.6, 1.6, by, D + 3, -1, 2.4)]
    body = single(cut(body, tools, 'statua'), 'Statua')
    out = [k.part('Statua', body, color, pins=[(s * (W - 6), D - 6) for s in (-1, 1)])]
    if v.pose == 'offering':
        out.append(k.part('Statua · fiamma', flame(max(sp + .4, 3.3 * u), 12 * u, sp, k.gap, led, g), FLAME, 'scenery_glass', at=(0, by, bz + 1.2)))
    return out


def _chacmool(v, k, g):
    """Reclining figure: raised knees, raised chest, head turned to the front, plate on the belly."""
    H = v.height
    u = H / 40.
    W, D = 30 * u, 13 * u
    P = 5 * u
    plinth = beveled(-W, W, -D, D, 0, P, 1.2 * u)
    tools = [box(x - 1.1 * u, x + 1.1 * u, -D - 1, -D + .8, 1.4 * u, P - 1.4 * u) for x in np.linspace(-W + 5 * u, W - 5 * u, 11)]
    y0, y1 = -5.5 * u, 6.5 * u
    hips = plate([(-6 * u, P - 1), (16 * u, P - 1), (20 * u, P + 14 * u), (13 * u, P + 14 * u), (8 * u, P + 8 * u), (0, P + 7.5 * u), (-6 * u, P + 8 * u)], y0, y1)
    chest = plate([(-21 * u, P - .9), (-5 * u, P - .9), (-4 * u, P + 8.2 * u), (-11 * u, P + 15 * u), (-19 * u, P + 17 * u), (-22 * u, P + 9 * u)], y0 - .4 * u, y1 + .4 * u)
    shin = plate([(15 * u, P - .8), (23 * u, P - .8), (25 * u, P + 2.5 * u), (21 * u, P + 4 * u), (19.5 * u, P + 14 * u), (16 * u, P + 14 * u)], y0 + .3 * u, y1 - .3 * u)
    adds = [hips, chest, shin]
    for y in (y0 - 1.6 * u, y1 - 1. * u):                        # arms along the sides
        adds.append(plate([(-20 * u, P - .7), (-16 * u, P - .7), (-13 * u, P + 4 * u), (-1 * u, P + 5.5 * u), (-1 * u, P + 9 * u), (-15 * u, P + 8 * u), (-21 * u, P + 13 * u)], y, y + 2.6 * u))
    head_, _, _ = head_shape(13 * u, v.face, g)
    adds.append(move(head_, -18 * u, -.5 * u, P + 14 * u))
    adds.append(ring_solid([circle(3 * u, P + 5 * u, 16, (1 * u, 0)), circle(5.4 * u, P + 9 * u, 16, (1 * u, 0)), circle(5.4 * u, P + 10.6 * u, 16, (1 * u, 0))]))
    tools.append(cq.Solid.makeCylinder(3.8 * u, 3 * u, cq.Vector(1 * u, 0, P + 9.6 * u)))
    tools += [box(x - .35, x + .35, y0 - 3 * u, y0 - .9 * u, P - .2, P + 20 * u) for x in (8 * u,)]
    body = single(cut(fuse(plinth, adds, 'chac mool'), tools, 'chac mool'), 'Statua')
    return [k.part('Statua', body, TINT[v.stone], pins=[(s * (W - 6), 0) for s in (-1, 1)])]


# ---------------------------------------------------------------- carved blocks
def glyph(a, b, kind):
    """Cuts of a carving in a square of half sides a x b, drawn on the plane z = 0, 0.8 deep."""
    slab = lambda x0, x1, y0, y1: box(x0, x1, y0, y1, -.8, 1.)
    t = min(.75, .14 * min(a, b))
    frame = lambda f: cut(slab(-a * f, a * f, -b * f, b * f), [box(-a * f + 2 * t, a * f - 2 * t, -b * f + 2 * t, b * f - 2 * t, -2, 2)], 'glifo')
    if kind == 0:                                                # square in square
        return [*frame(.82).Solids(), slab(-a * .2, a * .2, -b * .2, b * .2)]
    if kind == 1:                                                # face
        return [slab(-a * .65, -a * .2, b * .15, b * .55), slab(a * .2, a * .65, b * .15, b * .55), slab(-a * .55, a * .55, -b * .6, -b * .3), slab(-a * .12, a * .12, -b * .18, b * .4)]
    if kind == 2:                                                # stepped fret
        return [slab(-a * .7, -a * .7 + 2 * t, -b * .7, b * .7), slab(-a * .7 + t, a * .7, b * .7 - 2 * t, b * .7), slab(a * .7 - 2 * t, a * .7, -b * .2, b * .7 - t),
                slab(-a * .1, a * .7 - t, -b * .2 - 2 * t, -b * .2), slab(-a * .1, -a * .1 + 2 * t, -b * .2 - t, b * .25)]
    return [slab(-a * .7, a * .7, b * .35, b * .35 + 2 * t), slab(-a * .7, a * .7, -t, t), *[slab(x - t * 1.3, x + t * 1.3, -b * .6, -b * .3) for x in (-a * .45, 0, a * .45)]]


@piece('glyphs', 'Blocchi scolpiti', 'maya', 'Pietre con i simboli, sparse o impilate',
       [count('count', 'Quanti', 6, 1, 16), mm('size', 'Grandezza', 13, 7, 50), pick('layout', 'Come sono messi', 'scattered', [('scattered', 'Sparsi a terra'), ('stack', 'Mucchio impilato'), ('wall', 'Muretto crollato')]), pct('wear', 'Spigoli rovinati', .5), stone()],
       steps=lambda v, k: ['Appoggia i blocchi come vuoi; per fermarli basta una goccia di colla.'],
       notes=lambda v, k: ['Ogni blocco si stampa sulla sua base, senza supporti.'])
def glyphs(v, k):
    g = k.rng('glyphs')
    s, color = v.size, TINT[v.stone]

    def one(w, d, h):
        a, b = w / 2, d / 2
        body = beveled(-a, a, -b, b, 0, h, .06 * s + .08 * s * v.wear)
        tools = [move(t, z=h) for t in glyph(a * .82, b * .82, int(g.integers(0, 4)))]
        for t in glyph(a * .8, h / 2 * .8, int(g.integers(0, 4))):
            tools.append(move(t.rotate((0, 0, 0), (1, 0, 0), 90), y=-b, z=h / 2))
        for _ in range(int(v.wear * 3.5)):
            r = s * (.12 + .12 * g.random())
            chip = box(-r, r, -r, r, -r, r).rotate((0, 0, 0), (1, 1, 0), 45).rotate((0, 0, 0), (0, 0, 1), 40 * g.random())
            tools.append(move(chip, a * (1 if g.random() < .5 else -1), b * (1 if g.random() < .5 else -1), h * (.4 + .6 * g.random())))
        return single(cut(body, tools, 'blocco'), 'Blocco')
    out = []
    add = lambda shape, x, y, z, a: out.append(k.part(f'Blocco {len(out) + 1}', turn(shape, a), color, at=(x, y, z)))
    n = v.count
    if v.layout == 'scattered':
        cols = math.ceil(math.sqrt(n * 1.6))
        rows = math.ceil(n / cols)
        cell = s * 1.75
        spots = [(i, j) for j in range(rows) for i in range(cols)]
        for i, j in [spots[q] for q in g.permutation(len(spots))[:n]]:
            f = .7 + .45 * g.random()
            add(one(s * f, s * f * (.7 + .3 * g.random()), s * f * (.55 + .35 * g.random())), (i - (cols - 1) / 2) * cell + s * .15 * (g.random() - .5), (j - (rows - 1) / 2) * cell + s * .15 * (g.random() - .5), 0, 40 * (g.random() - .5))
        return out
    if v.layout == 'stack':                                      # pyramid of blocks, each on two or four below
        base = 1
        while sum(i * i for i in range(1, base + 1)) < n:
            base += 1
        z, left = 0., n
        for m in range(base, 0, -1):
            h = s * .7
            spots = [((i - (m - 1) / 2) * s * 1.04, (j - (m - 1) / 2) * s * 1.04) for j in range(m) for i in range(m)]
            for x, y in spots[::-1][:left]:
                add(one(s * .96, s * .96, h), x, y, z, 6 * (g.random() - .5) if m < base else 0)
            left -= min(left, len(spots))
            z += h
            if left <= 0:
                break
        return out
    per = max(2, math.ceil(n / 2.2))                             # broken wall: courses with gaps
    h, z, done, row = s * .65, 0., 0, 0
    while done < n:
        m = max(1, min(n - done, per - row))
        x0 = -(per - 1) / 2 * s * 1.3 + row * s * .65
        for i in range(m):
            add(one(s * 1.26, s * .8, h), x0 + i * s * 1.3, s * .04 * (g.random() - .5), z, 0)
        done += m
        z += h
        row += 1
        if row >= per:
            for i in range(n - done):
                add(one(s, s * .8, h), x0 + i * s * 1.6, -s * 1.6, 0, 50 * (g.random() - .5))
            break
    return out


# ---------------------------------------------------------------- torches and braziers
@piece('torch', 'Torcia e braciere', 'maya', 'Fiamma trasparente con il LED sotto: a palo, a braciere o da muro',
       [pick('style', 'Forma', 'post', [('post', 'Torcia su palo di pietra'), ('brazier', 'Braciere'), ('wall', 'Da muro')]), mm('height', 'Altezza fino al fuoco', 34, 16, 140),
        mm('flame', 'Altezza della fiamma', 14, 7, 50), light('3'), stone()],
       steps=lambda v, k: (['Spingi il LED da sotto: la punta sbuca nella coppa, i fili escono in basso dietro.'] if v.led != '0' else []) + ['Infila la fiamma nella coppa.'] + (['Incolla la piastra al muro o alla piramide.'] if v.style == 'wall' else []),
       notes=lambda v, k: ['La fiamma si stampa in materiale trasparente; il resto in piedi, senza supporti.'])
def torch(v, k):
    g = k.rng('torch')
    led, H = int(v.led), v.height
    d, long, rim = LED_BODY[led] if led else (0, 0, 0)
    fr = max(3.6, .3 * v.flame, d / 2 + 1.6)
    sp = max(2.4, d / 2 + 1.5, .6 * fr)                          # foot of the flame
    cup = max(sp + 2.2, fr * 1.15)
    stem = max(rim / 2 + 1.6, 3.4, .1 * H)
    n = 8
    ring = lambda r, z, y=0.: circle(r, z, n, (0, y), math.pi / n)
    tools = [cq.Solid.makeCylinder(sp + k.gap, 5, cq.Vector(0, 0, H - 3.2))]
    adds, plate_y = [], None
    if v.style == 'post':
        cup = max(cup, stem + 1)
        foot = max(stem * 2, .2 * H, 7.)
        body = ring_solid([ring(foot, 0), ring(foot, 2.4), ring(foot - 2, 4.4)])
        flare = (cup - stem) * 1.2
        adds.append(ring_solid([ring(stem * 1.15, 3), ring(stem, H - flare - 4), ring(cup, H - 4), ring(cup, H - .6), ring(cup - .6, H)]))
        for z in (H * .3, H * .3 + 3.4):
            adds.append(ring_solid([ring(stem, z - 1.2), ring(stem * 1.15 + 1.1, z + .2), ring(stem * 1.15 + 1.1, z + 1.2), ring(stem, z + 2.2)]))
    elif v.style == 'brazier':
        cup = max(cup * 1.3, .28 * H)
        foot = max(cup * 1.05, stem + 2)
        body = ring_solid([rect(foot, foot, 0), rect(foot, foot, H * .18), rect(foot - 1.4, foot - 1.4, H * .18 + .02)])
        adds.append(ring_solid([rect(foot * .72, foot * .72, H * .14), rect(foot * .66, foot * .66, H * .32), rect(foot * .6, foot * .6, H * .34)]))
        low = max(stem, cup * .48)
        adds.append(ring_solid([ring(low, H * .3), ring(low * .8, H * .52), ring(cup, max(H * .52 + cup - low * .8, H - 6)), ring(cup * 1.12, H - 1), ring(cup * 1.12, H)]))
        tools += [beam([(y, z) for y, z in ((-1.2, H * .04), (1.2, H * .04), (1.2, H * .1), (0, H * .13), (-1.2, H * .1))], foot - .9, foot + 2).rotate((0, 0, 0), (0, 0, 1), a) for a in (0, 90, 180, 270)]
        m = 8
        tools += [turn(box(cup * .9, cup * 1.6, -1, 1, H - 2.4, H + 2), 360 * i / m) for i in range(m)]
    else:                                                        # on the wall: a corbel that carries the cup
        plate_y = cup + 2.5
        zc = H - 4 - (plate_y + cup) * .9
        if zc < 2:
            zc = 2.
        body = beveled(-cup - 1, cup + 1, plate_y - 1., plate_y + 2., 0, H + 3, .6)
        arm = ring_solid([rect(cup * .5, 1.2, zc, cy=plate_y - .2), rect(cup * .74, (plate_y - .3 + cup * .74) / 2, max(zc + 1, H - 3.9), cy=(plate_y - .3 - cup * .74) / 2)])
        adds.append(arm)
        adds.append(ring_solid([ring(cup * .72, H - 6), ring(cup, H - 3.6), ring(cup, H - .6), ring(cup - .6, H)]))
        adds.append(plate([(-cup * .6, H + 1), (0, H + 1 + cup * .7), (cup * .6, H + 1)], plate_y - .98, plate_y + 1.98))
        tools.append(box(-cup * .5, cup * .5, plate_y - 1.6, plate_y - .4, 3, max(4., zc - 2)))
    body = fuse(body, adds, 'torcia')
    if led:
        tools += led_bore(led, k.gap, H - .8)
        if v.style != 'wall':
            tools.append(wires(30 + .4 * H))
    body = single(cut(body, tools, 'torcia'), 'Torcia')
    out = [k.part('Torcia' if v.style != 'brazier' else 'Braciere', body, TINT[v.stone])]
    out.append(k.part('Fiamma', flame(fr, v.flame, sp, k.gap, led, g), FLAME, 'scenery_glass', at=(0, 0, H)))
    return out
