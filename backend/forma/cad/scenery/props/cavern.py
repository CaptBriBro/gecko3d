"""Crystal cave: niches, gallery mouth, stalactites, terraced cascade and lantern posts with rope."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
from shapely.geometry import box

from ...castle.services import LED_BODY
from .. import furniture
from ..shapes import END, beveled, block as brick, cq, revolve
from ..solids import cut, fuse, ring_solid, single
from .common import TINT, WATER, tint
from .crystals import COLORS, GLOW, bunch, crystal
from .ice import spike
from .japan import boulder, led_seat, xz, yz
from .registry import check, count, light, mm, pct, pick, piece, vehicle
from .rock import blob, pile

POST, ROPE = '#5d5a66', '#8a6a42'


def blob_ccw(P):
    return float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])) > 0


def arch(a, floor, spring, rise):
    """(x, z) outline of a pointed opening that prints without supports."""
    return [(-a, floor), (a, floor), (a, spring), (a * .55, spring + rise * .62), (0, spring + rise), (-a * .55, spring + rise * .62), (-a, spring)]


def columns(a, side, D, crown, g, size, what, front=.6):
    """Basalt columns around an opening of half width ``a``: tall enough above it, uneven at the sides."""
    W = a + side
    size = max(size, math.sqrt(2 * W * D / 55))

    def h(x, y):
        if abs(x) < a + 2:
            return crown + 3 + 7 * g.random()
        t = min(1., (abs(x) - a) / side)
        low = 1. if y > 0 else front + (1 - front) * g.random()
        return crown * (1.12 - .5 * t + .28 * (g.random() - .4)) * low
    rock = pile(box(-W, -D / 2, W, D / 2), h, size, g, what)
    core = xz([(-a - .6 * side, 0), (a + .6 * side, 0), (a + .6 * side, crown * .5), (a + 2.5, crown + 2.5), (-a - 2.5, crown + 2.5), (-a - .6 * side, crown * .5)], -D / 2 + 2., D / 2 - 1.5)
    return fuse(rock, [core], what)


def stones(a, floor, spring, rise, D, g, size):
    """Wedge stones round the opening, a little proud of the front; they never touch one another."""
    line = arch(a, floor, spring, rise)
    line = np.array(line[1:] + line[:1], float)                  # from the right foot round to the left foot
    seg = np.diff(line, axis=0)
    out_n = np.array([(z, -x) / np.hypot(x, z) for x, z in seg])
    # outward direction at every corner, so that neighbouring stones stay apart
    corner = [out_n[0]] + [(p + q) / (1 + float(p @ q)) for p, q in zip(out_n, out_n[1:])] + [out_n[-1]]
    r = min(.45 * size, max(2.6, .18 * a))
    out = []
    for i, d in enumerate(seg):
        L = float(np.hypot(*d))
        m = max(1, round(L / (1.6 * r)))
        for j in range(m):
            t0, t1 = j / m + .3 / L, (j + 1) / m - .3 / L
            wide = r * (.9 + .5 * g.random())
            at = lambda t, w: line[i] + d * t + (corner[i] * (1 - t) + corner[i + 1] * t) * w
            P = [at(t0, -.4), at(t1, -.4), at(t1, wide), at(t0, wide)]
            mid = sum(P) / 4
            front = -D / 2 - .6 - 1.4 * g.random()
            back = -D / 2 + 3.2 + .5 * g.random()
            out.append(ring_solid([[(x, back, z) for x, z in P], [(x, front + .8, z) for x, z in P],
                                   [(mid[0] + (x - mid[0]) * .8, front, mid[1] + (z - mid[1]) * .8) for x, z in P]]))
    return out


# ---------------------------------------------------------------- niche
@piece('niche', 'Nicchia nella roccia', 'crystal', 'Arco di basalto per cristalli o per una cascatella',
       [pick('content', 'Dentro', 'crystals', [('crystals', 'Cristalli'), ('water', 'Cascata'), ('none', 'Vuota')]), mm('width', 'Larghezza dell’apertura', 36, 18, 130), mm('height', 'Altezza dell’apertura', 55, 26, 180),
        mm('depth', 'Profondità', 32, 20, 100), mm('side', 'Roccia ai lati', 14, 8, 60), mm('block', 'Grandezza dei blocchi', 10, 6, 30), pick('color', 'Colore dei cristalli', 'violet', COLORS, when={'content': 'crystals'}), tint(), light('5')],
       steps=lambda v, k: (['Spingi il LED da sotto: i fili escono dalla scanalatura dietro.'] if v.led != '0' else []) + {'crystals': ['Infila il gruppo di cristalli nel foro del pavimento.'], 'water': ['Fai scivolare l’acqua dentro la nicchia, contro la parete di fondo.'], 'none': []}[v.content],
       notes=lambda v, k: ['Si stampa in piedi: la volta a punta non vuole supporti.'] + (['Cristalli o acqua in materiale trasparente.'] if v.content != 'none' else []))
def niche(v, k):
    g = k.rng('niche')
    a, D, e = v.width / 2, v.depth, k.gap
    led = int(v.led)
    floor = 11.6 if led else 4.
    rise = min(1.15 * a, .55 * v.height)
    spring = floor + v.height - rise
    if rise < .95 * a:                                           # low openings: narrower vault, never flat
        rise = .95 * a
        spring = floor + v.height - rise
    if spring < floor + 3:
        raise ValueError(f'Nicchia: con un’apertura larga {v.width:g} mm serve un’altezza di almeno {0.95 * a + 4:.0f} mm.')
    crown = spring + rise
    back = D / 2 - 6.                                            # face of the back wall
    rock = columns(a, v.side, D, crown, g, v.block, 'Nicchia')
    rock = fuse(rock, stones(a, floor, spring, rise, D, g, v.block), 'conci')
    rock = cut(rock, [xz(arch(a, floor, spring, rise), -D, back)], 'apertura')
    out = []
    pins = [(-a - v.side / 2, 0), (a + v.side / 2, 0)] if v.side >= 10 else ()
    if v.content == 'crystals':
        high = .8 * (crown - floor)
        for tries in range(14):
            gc = k.rng('niche', 'crystals')
            r = max(1.7, .1 * high)
            foot = min(2.2 * r, a - 2.5, (D - 12) / 2)
            yc = back - max(foot + 3., min(.3 * high, (D - 6) / 2))
            plug = foot + .6
            deep = 2.6
            base = revolve([(0, floor - deep), (plug - .4, floor - deep), (plug, floor - deep + .4), (plug, floor + .8), (plug - .8, floor + 1.6), (0, floor + 1.6)])
            top = [q.translate(cq.Vector(0, 0, floor + .4)) for q in bunch(9, high, r, 20, gc, foot)]
            glass = single(fuse(base, top, 'cristalli'), 'Cristalli')
            bb = glass.BoundingBox()
            glass = glass.translate(cq.Vector(0, yc, 0))
            wide = max(-bb.xmin, bb.xmax)
            if wide < a - .3 and yc + bb.ymax < back - .3 and yc + bb.ymin > -D / 2 + .5 and bb.zmax < spring + .9 * rise * (1 - wide / a):
                break
            high *= .86
        else:
            raise ValueError('Nicchia: i cristalli non ci stanno, allarga o approfondisci la nicchia.')
        rock = cut(rock, [cq.Solid.makeCylinder(plug + e, deep + 1, cq.Vector(0, yc, floor - deep))], 'foro dei cristalli')
        if led:
            d, long, rim = LED_BODY[led]
            if plug > d / 2 + e + 1.4:
                glass = single(cut(glass, [ring_solid([[(math.cos(t) * (d / 2 + e), yc + math.sin(t) * (d / 2 + e), z) for t in np.linspace(0, 6.283, 13)[:-1]] for z in (floor - deep - 1, floor + .2)])], 'posto del LED'), 'Cristalli')
        lamp_y = yc
    elif v.content == 'water':
        wa = max(4., .62 * a)
        t = 1.6
        top = spring + (a - wa) * .6
        y1 = back - e
        n = max(6, int(wa / 1.4)) * 2
        xs = np.linspace(-wa, wa, n + 1)
        front = [(x, y1 - t - (.9 * g.random() if i % 2 and 0 < i < n else 0.)) for i, x in enumerate(xs)]
        sheet = ring_solid([[(x, y, z) for x, y in front] + [(wa, y1, z), (-wa, y1, z)] for z in (floor + 1., top)])
        yf = max(-D / 2 + 1., back - 16.)
        P = [(x * (.9 + .1 * g.random()), y) for x, y in ((-wa - 1, y1), (-a + 1.2, (yf + back) / 2), (-wa * .7, yf), (0, yf - 1), (wa * .7, yf), (a - 1.2, (yf + back) / 2), (wa + 1, y1))]
        puddle = ring_solid([[(x, y, z) for x, y in P] for z in (floor, floor + 1.6)])
        drops = [cq.Solid.makeSphere(r, cq.Vector(wa * .8 * (2 * g.random() - 1), y1 - t - r * .4, floor + 1.2), angleDegrees1=0, angleDegrees2=90) for r in (1.2 + 1.6 * g.random() for _ in range(int(3 + wa / 3)))]
        glass = single(fuse(sheet, [puddle] + drops, 'acqua'), 'Acqua')
        # the ledge the water falls from, with 45 degrees under it
        lip = yz([(back + 1, top + e), (back - 3.5, top + e + 4.5), (back - 3.5, top + e + 6), (back + 1, top + e + 6)], -a - .5, a + .5)
        rock = fuse(rock, [lip], 'ciglio')
        lamp_y = y1 - 4.
    else:
        glass, lamp_y = None, back - 6.
    if led:
        d, long, rim = LED_BODY[led]
        deep_to = floor - 2.6 if v.content == 'crystals' else floor
        tools = [cq.Solid.makeCylinder(d / 2 + e, deep_to + 1, cq.Vector(0, lamp_y, -.5)), cq.Solid.makeCylinder(rim / 2 + e, max(2.4, deep_to - 2.) + .5, cq.Vector(0, lamp_y, -.5)),
                 brick(-1.5, 1.5, lamp_y, D, -1, 2.3)]
        rock = cut(rock, tools, 'posto del LED')
    out = [k.part('Nicchia · roccia', single(rock, 'Nicchia: la roccia'), TINT[v.stone], pins=pins)]
    if v.content == 'crystals':
        out.append(k.part('Nicchia · cristalli', glass, GLOW[v.color], 'scenery_glass'))
    elif v.content == 'water':
        out.append(k.part('Nicchia · acqua', glass, WATER, 'scenery_water'))
    return out


# ---------------------------------------------------------------- gallery
def _gallery(v, k):
    w, h = k.passage(v.fits_for, v.width, v.height)
    a = w / 2
    rise = 1.12 * a
    return a, h, rise, h + rise


@piece('gallery', 'Imbocco di galleria', 'crystal', 'Portale di basalto in cui entra la pista, con o senza cristalli',
       [vehicle(), mm('width', 'Passaggio, larghezza', 50, 16, 200, when={'fits_for': 'none'}), mm('height', 'Passaggio, altezza', 45, 14, 280, when={'fits_for': 'none'}),
        mm('depth', 'Lunghezza', 40, 16, 160), mm('side', 'Roccia ai lati', 18, 10, 60), mm('block', 'Grandezza dei blocchi', 11, 6, 35), check('gems', 'Cristalli sulle spalle', True),
        pick('color', 'Colore dei cristalli', 'blue', COLORS, when={'gems': True}), tint()],
       steps=lambda v, k: ['Metti il portale a cavallo della pista.'] + (['Infila i due gruppi di cristalli nei fori ai lati.'] if v.gems else []),
       notes=lambda v, k: ['Si stampa in piedi: la volta a punta non vuole supporti.'])
def gallery(v, k):
    g = k.rng('gallery')
    a, h, rise, crown = _gallery(v, k)
    D, side, e = v.depth, v.side, k.gap
    rock = columns(a, side, D, crown, g, v.block, 'Galleria', front=.75)
    rock = fuse(rock, stones(a, 0., h, rise, D, g, v.block), 'conci')
    rock = cut(rock, [xz(arch(a, -1, h, rise), -D, D), brick(-3 * a - side, 3 * a + side, -D, D, -20, 0)], 'passaggio')
    plug = min(side * .3, 8.)
    zs = max(6., .3 * crown) if crown < 120 else 40.
    xc, yc = a + side * .55, -D / 2 - plug - 2.
    if v.gems:
        stands = []
        for s in (-1, 1):
            foot = [(s * xc + (plug + 2) * math.cos(t), yc + (plug + 2) * math.sin(t)) for t in np.linspace(0, 6.283, 9)[:-1]]
            stands.append(ring_solid([[(x, y, z) for x, y in foot] for z in (0, zs)]))
            stands.append(brick(s * xc - plug, s * xc + plug, yc, -D / 2 + 3, 0, zs - .7))
        rock = fuse(rock, stands, 'mensole')
        rock = cut(rock, [cq.Solid.makeCylinder(plug + e, 4, cq.Vector(s * xc, yc, zs - 3)) for s in (-1, 1)], 'sedi dei cristalli')
    out = [k.part('Galleria · roccia', single(rock, 'Galleria: la roccia'), TINT[v.stone], pins=[(-a - side / 2, D * .25), (a + side / 2, D * .25)] if D >= 18 and side >= 12 else ())]
    if v.gems:
        for i, s in enumerate((-1, 1)):
            gc = k.rng('gallery', 'gems', i)
            r = max(1.5, plug * .36)
            high = max(9., min(34., .3 * crown, 3.2 * plug))
            base = revolve([(0, -3), (plug - .4, -3), (plug, -2.6), (plug, .2), (plug - .8, 1), (0, 1)])
            glass = single(fuse(base, bunch(7, high, r, 18, gc, plug * .6), 'cristalli'), 'Cristalli')
            out.append(k.part(f'Galleria · cristalli {i + 1}', glass, GLOW[v.color], 'scenery_glass', at=(s * xc, yc, zs)))
    return out


# ---------------------------------------------------------------- stalactites
@piece('stalactites', 'Stalattiti e stalagmiti', 'crystal', 'Punte di roccia da terra, da soffitto o a colonna',
       [pick('kind', 'Tipo', 'up', [('up', 'Stalagmiti (da terra)'), ('down', 'Stalattiti (da appendere)'), ('column', 'Colonne')]), mm('width', 'Larghezza del gruppo', 50, 20, 200), count('count', 'Quante', 9, 1, 24),
        mm('height', 'Altezza della più lunga', 40, 12, 160), mm('thick', 'Spessore della più grossa', 0, 0, 40, .5, zero='naturale'),
        pick('look', 'Materiale', 'stone', [('stone', 'Roccia'), ('glow', 'Trasparente')]), tint(when={'look': 'stone'}), pick('color', 'Colore', 'ice', COLORS, when={'look': 'glow'})],
       steps=lambda v, k: ['Incolla la piastra sotto il soffitto o sotto un arco.'] if v.kind == 'down' else ['Appoggia il gruppo, o fissalo con le spine.'],
       notes=lambda v, k: ['Si stampa capovolto, con la piastra sul piatto.' if v.kind == 'down' else 'Si stampa in piedi, senza supporti.'])
def stalactites(v, k):
    g = k.rng('stalactites')
    W, H = v.width / 2, v.height
    R = (v.thick / 2) or max(2.6, min(.13 * H, .24 * W))
    R = min(R, .6 * W)
    base = 4.
    P = np.array(blob(W, W * .75, g, .5, 22).exterior.coords)[:-1]
    P = P if blob_ccw(P) else P[::-1]
    slab = ring_solid([[(x, y, 0) for x, y in P], [(x, y, base - 1) for x, y in P], [(x * .93, y * .93, base) for x, y in P]])
    pebbles = []
    for i in range(int(5 + W / 8)):
        t, q = 6.283 * (i + .5 * g.random()) / int(5 + W / 8), .5 + .28 * g.random()
        r = max(2.2, min(9., W * .11)) * (.7 + .6 * g.random())
        pebbles.append(boulder(r, r * .55, g).translate(cq.Vector(W * q * math.cos(t), .75 * W * q * math.sin(t), base - .6)))
    spikes, placed = [], []
    for i in range(v.count):
        r = R if i == 0 else R * (.42 + .42 * g.random())
        for _ in range(60):
            x, y = (2 * g.random() - 1) * max(0., W - r - 1.5), (2 * g.random() - 1) * max(0., W * .75 - r - 1.5)
            if i == 0:
                x, y = x * .2, y * .2
            if x * x / W ** 2 + y * y / (W * .75) ** 2 < .7 and all(math.hypot(x - p, y - q) > (r + s) * .9 for p, q, s in placed):
                break
        else:
            continue
        placed.append((x, y, r))
        ln = H * (1. if i == 0 else (.25 + .6 * g.random()) * (.6 + .4 * r / R))
        if v.kind == 'column':
            top = base + H
            n, ph = 8, g.random() * 6.28
            w = [.85 + .3 * g.random() for _ in range(n)]
            ring = lambda f, z: [(x + f * r * w[j] * math.cos(ph + 6.283 * j / n), y + f * r * w[j] * math.sin(ph + 6.283 * j / n), z) for j in range(n)]
            spikes.append(ring_solid([ring(1, base - 1.5), ring(.62, base + .22 * H), ring(.45, base + H * (.4 + .2 * g.random())), ring(.6, base + .8 * H), ring(.92, top)]))
        else:
            spikes.append(spike(x, y, base - 1.5, max(1.3, r), ln + 1.5, g, lean=ln * .06))
    body = single(fuse(slab, pebbles + spikes, 'punte'), 'Stalagmiti')
    color, role = (TINT[v.stone], 'scenery_prop') if v.look == 'stone' else (GLOW[v.color], 'scenery_glass')
    if v.kind == 'down':
        body = body.rotate((0, 0, 0), (1, 0, 0), 180)
        body = body.translate(cq.Vector(0, 0, -body.BoundingBox().zmin))
        return [k.part('Stalattiti', body, color, role, print_frame=[180, 0, 0])]
    return [k.part('Colonne' if v.kind == 'column' else 'Stalagmiti', body, color, role)]


# ---------------------------------------------------------------- cascade
@piece('cascade', 'Gradoni d’acqua', 'crystal', 'Cascatelle tra due o più vasche a livelli diversi',
       [mm('width', 'Larghezza dell’acqua', 30, 10, 140), count('steps', 'Salti', 2, 1, 4), mm('drop', 'Altezza di un salto', 14, 5, 60), mm('run', 'Lunghezza di una vasca', 24, 10, 90),
        mm('side', 'Sponde di roccia', 14, 6, 50), mm('block', 'Grandezza dei blocchi', 9, 5, 25), mm('sheet', 'Spessore dell’acqua', 1.6, 1.2, 4, .2), tint()],
       steps=lambda v, k: ['Cala l’acqua dall’alto nel canale della roccia: poggia sui gradini.'],
       notes=lambda v, k: ['La roccia si stampa in piedi. L’acqua si stampa coricata su un fianco, in materiale trasparente: nessun supporto.', 'È acqua finta: la roccia non è a tenuta.'])
def cascade(v, k):
    g = k.rng('cascade')
    n, t, e = v.steps, v.sheet, k.gap
    w, run, drop = v.width / 2, v.run, v.drop
    D = run * (n + 1)
    low = 5.
    edges = [-D / 2 + run * i for i in range(n + 2)]
    level = [low + drop * i for i in range(n + 1)]
    stair = []                                                   # top of the rock, from the front to the back
    for i in range(n + 1):
        stair += [(edges[i], level[i]), (edges[i + 1], level[i])]
    ch = w + e
    core = yz([(-D / 2, 0)] + stair + [(D / 2, 0)], -ch - .6 * v.side, ch + .6 * v.side)
    banks = []
    for s in (-1, 1):
        x0, x1 = sorted((s * (ch + .2), s * (ch + v.side)))

        def h(x, y):
            i = min(n, max(0, int((y + D / 2) / run)))
            far = (abs(x) - ch) / v.side
            return level[i] + t + 2 + (3 + min(12., .5 * drop) * g.random()) * (1.3 - far)
        banks.append(pile(box(x0, -D / 2, x1, D / 2), h, min(v.block, .9 * run), g, 'Sponda'))
    # two smooth walls hold the water, whatever the blocks behind them do
    curb = [(y, z + t + 1.5) for y, z in stair]
    walls = [yz([(-D / 2, 0)] + curb + [(D / 2, 0)], *sorted((s * (ch - .5), s * (ch + 1.8)))) for s in (-1, 1)]
    rock = fuse(core, walls + banks, 'sponde')
    channel = yz(stair + [(D / 2 + 2, level[-1]), (D / 2 + 2, level[-1] + 3 * drop + 60), (-D / 2 - 2, level[-1] + 3 * drop + 60), (-D / 2 - 2, level[0])], -ch, ch)
    rock = single(cut(rock, [channel], 'canale'), 'Gradoni: la roccia')
    # the water: the same stairs, lifted and pushed forward by its thickness, with small waves
    top = []
    for i in range(n + 1):
        a = edges[i] - (t if i else 0.)
        b = edges[i + 1] - (t if i < n else 0.)
        top.append((a, level[i] + t))
        m = max(1, int((b - a) / 5))
        for j in range(1, m):
            y = a + j * (b - a) / m
            top += [(y - 1.1, level[i] + t), (y, level[i] + t + .5 + .4 * g.random()), (y + 1.1, level[i] + t)]
        top.append((b, level[i] + t))
    water = yz(top + stair[::-1], -w, w)
    pins = [(-ch - v.side / 2, 0), (ch + v.side / 2, 0)] if v.side >= 10 else ()
    return [k.part('Gradoni · roccia', rock, TINT[v.stone], pins=pins), k.part('Gradoni · acqua', single(water, 'Acqua'), WATER, 'scenery_water', print_frame=[0, 90, 0])]


# ---------------------------------------------------------------- lantern posts with rope
def _posts(v, k):
    led = int(v.led)
    h = v.height
    s = None
    if v.top == 'lantern':
        look = SimpleNamespace(style='single', led=str(led) if led else 'none', lantern=.34 * h, height=0)
        s = furniture.LampSizes(look, h / 2600, k.gap)
    a = max(10.5 if led else 7., .26 * h)
    if s is not None:
        a = max(a, 2 * s.boss + .6)
    return led, h, s, a


@piece('ropeposts', 'Paletti con lanterna e corda', 'crystal', 'La ringhiera bassa con le luci lungo il sentiero',
       [count('posts', 'Paletti', 3, 1, 8), mm('spacing', 'Distanza tra i paletti', 32, 14, 80), mm('height', 'Altezza del paletto', 22, 14, 60), pick('top', 'In cima', 'lantern', [('lantern', 'Lanterna'), ('crystal', 'Cristallo'), ('knob', 'Pomolo')]),
        count('ropes', 'Corde', 1, 0, 2), pct('sag', 'La corda pende', .5), pick('color', 'Colore del cristallo', 'violet', COLORS, when={'top': 'crystal'}), light('3')],
       steps=lambda v, k: (['Infila i LED con i fili nel foro di ogni paletto.'] if v.led != '0' and v.top != 'knob' else []) + (['Infila i capi della corda nelle fessure di due paletti vicini, poi fissa i paletti al piano.'] if v.ropes and v.posts > 1 else []) + {'lantern': ['Monta su ogni paletto testa, vetro e tetto della lanterna.'], 'crystal': ['Infila il cristallo in cima a ogni paletto.'], 'knob': []}[v.top],
       notes=lambda v, k: ['Paletti in piedi, corde distese sul piatto: nessun supporto.'], seeded=False)
def ropeposts(v, k):
    led, h, s, a = _posts(v, k)
    if v.top == 'knob':
        led = 0
    e = k.gap
    half = a / 2
    foot = half + 1.6
    body = fuse(beveled(-foot, foot, -foot, foot, 0, 2.6, .5), [beveled(-half, half, -half, half, 2, h - 2.4, .5),
                ring_solid([[(x * q, y * q, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, z in ((half - .4, h - 3.2), (half + 1, h - 1.8), (half + 1, h))])], 'paletto')
    pitch = v.spacing + a
    deep, rt, rh = 2., 2., 1.8
    sag = v.sag * min(.35 * h, .2 * v.spacing)
    heights = [h - 6.2] if v.ropes == 1 else [h - 6.2, max(4.5 + sag, h * .42)] if v.ropes == 2 else []
    if v.ropes == 2 and heights[0] - heights[1] < sag + rh + 1.5:
        raise ValueError('Paletti: per due corde serve un paletto più alto o una corda che pende meno.')
    if v.ropes and heights and heights[-1] - sag < 3:
        raise ValueError('Paletti: la corda tocca terra, alza il paletto o fai pendere meno.')
    cuts = []
    if led:
        d, long, rim = LED_BODY[led]
        if s is not None:
            cuts.append(cq.Solid.makeCylinder(s.bore / 2, h + 20, cq.Vector(0, 0, -1)))
        else:
            cuts += [cq.Solid.makeCylinder(rim / 2 + e, h - 4 + 1, cq.Vector(0, 0, -1)), cq.Solid.makeCylinder(d / 2 + e, 8, cq.Vector(0, 0, h - 5))]
        cuts.append(brick(-1.2, 1.2, 0, foot + 2, -1, 1.8))
    if s is not None:
        peg = revolve([(0, h - .5), (s.r, h - .5), (s.r, h + s.socket - END - .4), (s.r - .4, h + s.socket - END), (0, h + s.socket - END)])
        body = fuse(body, [peg], 'perno')
    elif v.top == 'crystal':
        plug = max(3.4, half - 1.6)
        cuts.append(cq.Solid.makeCylinder(plug + e, 3, cq.Vector(0, 0, h - 2)))
    else:
        r = half * .8
        body = fuse(body, [revolve([(0, h - .4), (r * .6, h - .4), (r * .5, h + .6), (r, h + r * .8), (r * .8, h + r * 1.5), (.6, h + r * 2), (0, h + r * 2)])], 'pomolo')
    body = single(cut(body, cuts, 'fori del paletto'), 'Paletto') if cuts else single(body, 'Paletto')
    xs = [(i - (v.posts - 1) / 2) * pitch for i in range(v.posts)]
    out = []
    for i, x in enumerate(xs):
        slots = []
        for z in heights:
            for side in (-1, 1):
                if 0 <= i + side < v.posts:
                    x0, x1 = sorted((side * (half - deep - e), side * (half + 3)))
                    slots.append(brick(x0, x1, -rt / 2 - e, rt / 2 + e, z - e, z + rh + e))
        post = single(cut(body, slots, 'fessure della corda'), 'Paletto') if slots else body
        out.append(k.part(f'Paletto {i + 1}', post, POST, at=(x, 0, 0), pins=[(0, 0)] if not led and a >= 9 else ()))
        if s is not None:
            for q, o in zip(('testa', 'vetro', 'tetto'), furniture._lantern(s, e, x, 0., h)):
                o.update(name=f'Paletto {i + 1} · {q}', _pins=[])
                out.append(o)
        elif v.top == 'crystal':
            plug = max(3.4, half - 1.6)
            gc = k.rng('ropeposts', i)
            base = revolve([(0, h - 2), (plug - .4, h - 2), (plug, h - 1.6), (plug, h + .6), (plug - .8, h + 1.4), (0, h + 1.4)])
            tip = crystal(plug * .72, .55 * h, 3, gc.random() * 6, gc, h + .6)
            glass = single(fuse(base, [tip], 'cristallo'), 'Cristallo')
            if led:
                glass = single(cut(glass, [cq.Solid.makeCylinder(LED_BODY[led][0] / 2 + e, 5, cq.Vector(0, 0, h - 3))], 'posto del LED'), 'Cristallo')
            out.append(k.part(f'Paletto {i + 1} · cristallo', glass, GLOW[v.color], 'scenery_glass', at=(x, 0, 0)))
    for j, z in enumerate(heights):
        for i in range(v.posts - 1):
            x0, x1 = xs[i] + half, xs[i + 1] - half
            line = [(x0 + (x1 - x0) * q, z - sag * math.sin(math.pi * q)) for q in np.linspace(0, 1, 13)]
            low = [(x0 - deep, z)] + line + [(x1 + deep, z)]
            rope = xz(low + [(x, q + rh) for x, q in low[::-1]], -rt / 2, rt / 2)
            out.append(k.part(f'Corda {i + 1}' + (f' · {j + 1}' if v.ropes > 1 else ''), single(rope, 'Corda'), ROPE, print_frame=[90, 0, 0]))
    return out
