"""Enchanted forest: mushrooms, arches of roots, hollow giant trunks, fallen logs, lanterns and ferns."""
from __future__ import annotations

import math

import numpy as np

from ..furniture import LED_BODY
from ..shapes import cq, revolve
from ..solids import circle, cut, fuse, ring_solid, single
from .maya import box, led_bore, move, plate, rect, spike, turn, wires
from .registry import THIN, check, count, light, mm, pct, pick, piece, vehicle
from .rock import blob

BARK = [('brown', 'Castagno'), ('dark', 'Scura'), ('grey', 'Grigia'), ('moss', 'Muschiata')]
BARKS = dict(brown='#7a5a3c', dark='#4e3b30', grey='#7b736a', moss='#63673f')
bark = lambda **more: pick('bark', 'Corteccia', 'brown', BARK, **more)
MOSS, LEAF, STEM, CREAM = '#5f7f3a', '#5f9440', '#e8dcc0', '#f1e4bd'
CAPS = [('red', 'Rosso'), ('violet', 'Viola'), ('blue', 'Azzurro'), ('brown', 'Marrone'), ('green', 'Verde acqua')]
CAP = dict(red='#c8382e', violet='#9d55c9', blue='#4c8fe0', brown='#96603a', green='#3fc7a2')


def mound(rx, ry, h, g, rough=.35, top=.76):
    """Low uneven hillock with a flat top."""
    P = np.array(blob(rx, ry, g, rough, 24).exterior.coords)[:-1]
    P = P if _ccw(P) else P[::-1]
    return ring_solid([[(x * f, y * f, z) for x, y in P] for f, z in ((1., 0.), ((1 + top) / 2 + .05, .55 * h), (top, h))])


def _ccw(P):
    Q = np.roll(P, -1, axis=0)
    return (P[:, 0] * Q[:, 1] - Q[:, 0] * P[:, 1]).sum() > 0


# ---------------------------------------------------------------- mushrooms
SHAPES = [('dome', 'Cupola'), ('cone', 'A punta'), ('flat', 'Piatto'), ('bell', 'Campana')]


def _cap_outline(shape, R):
    """(radius, height) from the rim of the flat underside to the top."""
    q = dict(dome=[(1., 0), (1., .08), (.93, .3), (.76, .52), (.5, .68), (.22, .76), (0, .78)],
             cone=[(1., 0), (.96, .12), (.66, .45), (.42, .82), (.2, 1.12), (0, 1.26)],
             flat=[(1., 0), (1.03, .1), (.9, .24), (.62, .34), (.3, .4), (0, .42)],
             bell=[(1., 0), (.84, .16), (.74, .5), (.66, .84), (.45, 1.08), (0, 1.2)])[shape]
    return [(R * r, R * z) for r, z in q]


def _faceted(out, z0=0.):
    """Body of revolution in flat facets from a cap outline that ends on the axis."""
    return spike([circle(r, z + z0, 32) for r, z in out[:-1]], (0., 0., out[-1][1] + z0))


def _bump(s, c):
    """Faceted ball of radius ``s``: a spot, a pebble."""
    ring = lambda f, h: circle(s * f, c[2] + s * h, 8, (c[0], c[1]))
    return ring_solid([ring(.45, -.9), ring(.95, -.35), ring(.95, .35), ring(.45, .9)])


def _radius_at(out, z):
    r = [p[0] for p in out]
    return float(np.interp(z, [p[1] for p in out], r))


def cap(shape, R, socket_r, socket_d, g, spots, hollow=0.):
    """Cap lying on its flat underside: socket in the middle, gills engraved; ``hollow``: radius of the light chamber."""
    out = _cap_outline(shape, R)
    tall = max(1., (socket_d + 1.8) / out[-1][1])                # small caps grow taller: material over the socket
    out = [(r, z * tall) for r, z in out]
    top = out[-1][1]
    body = _faceted(out)
    adds = []
    if spots and R >= 6:
        n, a0 = int(6 + R / 2.5), g.random() * 6.28
        for i in range(n):
            a = a0 + i * 2.399963
            z = top * (.18 + .7 * (i + .5) / n)
            rr = _radius_at(out, z)
            s = R * (.075 + .06 * g.random())
            adds.append(_bump(s, ((rr - s * .45) * math.cos(a), (rr - s * .45) * math.sin(a), max(z, s + .3))))
    if adds:
        body = fuse(body, adds, 'macchie')
    tools = []
    if hollow:                                                   # chamber of the light, with a roof at 50 degrees
        h = min(top - 1.6 - socket_d, hollow * 1.2)
        if h > 1.:
            tools.append(revolve([(0, -1), (socket_r, -1), (socket_r, socket_d), (socket_r + .01, socket_d), (.4, socket_d + socket_r * 1.2), (0, socket_d + socket_r * 1.2)]))
        else:
            tools.append(cq.Solid.makeCylinder(socket_r, socket_d + 1, cq.Vector(0, 0, -1)))
    else:
        tools.append(cq.Solid.makeCylinder(socket_r, socket_d + 1, cq.Vector(0, 0, -1)))
    m = max(10, min(36, int(2.2 * R)))
    inner, outer = socket_r + 1.3, R * .9
    if outer - inner > 1.5:                                      # gills
        for i in range(m):
            tools.append(turn(box(inner, outer, -.35, .35, -1, min(.9, .1 * R)), 360 * i / m + 3.3))
    parts = cut(body, tools, 'cappello').Solids()
    main = max(parts, key=lambda s: s.Volume())
    if main.Volume() < .97 * sum(s.Volume() for s in parts):
        raise ValueError('Funghi: cappello troppo piccolo per il suo gambo, allargalo o assottiglia il gambo.')
    return main


def stem(r, h, bend, a, spigot_r, spigot, foot_z=0.):
    """Stem that swells at the foot and may lean; ends flat at ``h`` with a round spigot."""
    n, m = 14, 7
    off = lambda t: (bend * math.cos(a) * t * t, bend * math.sin(a) * t * t)
    rings = []
    for i in range(m + 1):
        t = i / m
        q = r * (1.55 - .55 * min(1., t / .3) if t < .3 else 1. - .12 * math.sin((t - .3) / .7 * math.pi))
        rings.append(circle(q, foot_z + (h - foot_z) * t, n, off(t)))
    body = ring_solid(rings)
    end = off(1.)
    c = min(.4, spigot_r * .2)
    peg = ring_solid([circle(spigot_r, h - .5, 24, end), circle(spigot_r, h + spigot - c, 24, end), circle(spigot_r - c, h + spigot, 24, end)])
    return body, peg, end


def _mush_sizes(v, k):
    led = int(v.led)
    d, long, rim = LED_BODY[led] if led else (0, 0, 0)
    r = max(1.6, v.stem / 2, (rim / 2 + k.gap + 1.3) if led else 0.)
    R = max(v.cap / 2, r * 1.7)
    return led, d, long, rim, r, R


def _layout(v, k):
    """(x, y, stem height, stem radius, cap radius, bend, direction) of every mushroom; the first is the tall one."""
    led, _, _, _, r, R = _mush_sizes(v, k)
    g = k.rng('mushroom-layout')
    out = [(0., 0., v.height, r, R, 0. if led else .08 * v.height * g.random(), 6.28 * g.random())]
    a = 6.28 * g.random()
    for i in range(1, v.count):
        f = .34 + .3 * g.random()
        ri, Ri, hi = max(1.6, r * (f + .15)), max(4.5, R * f), max(5., v.height * (.25 + .4 * g.random()))
        for tries in range(200):
            a += 2.399963
            q = r * 1.55 + ri * 1.55 + 1 + tries * .12 * R * g.random()
            x, y = q * math.cos(a), q * math.sin(a)
            tip = hi + _cap_outline(v.shape, Ri)[-1][1]
            under = tip < v.height - 2
            ok = (under or q > R + Ri + 1.5) and q > Ri + r * 1.6 + 1.5
            for (px, py, ph, pr, pR, _, _) in out[1:]:
                ok = ok and math.hypot(x - px, y - py) > max(Ri + pR + 1., Ri + pr * 1.6 + 1.5, pR + ri * 1.6 + 1.5)
            if ok:
                out.append((x, y, hi, ri, Ri, .1 * hi * g.random(), a))
                break
    return out


@piece('mushroom', 'Funghi', 'forest', 'Un fungo gigante o un gruppo, con i cappelli anche trasparenti e la luce',
       [count('count', 'Quanti', 3, 1, 9), mm('height', 'Altezza del gambo più alto', 38, 10, 200), mm('cap', 'Larghezza del cappello più grande', 32, 9, 160), mm('stem', 'Spessore del gambo', 10, 4, 50),
        pick('shape', 'Forma del cappello', 'dome', SHAPES), pick('color', 'Colore del cappello', 'red', CAPS), check('glass', 'Cappelli trasparenti', False), check('spots', 'Macchie', True), check('ring', 'Anello sul gambo', True), light('0')],
       steps=lambda v, k: (['Spingi il LED da sotto la base fino in cima al gambo grande: i fili escono da dietro.'] if v.led != '0' else []) + ['Infila ogni cappello sul suo gambo.'],
       notes=lambda v, k: ['Gambi e cappelli si stampano in piedi, senza supporti.'] + (['I cappelli vanno in materiale trasparente con poco riempimento.'] if v.glass else []) + (['La luce è nel fungo più alto.'] if v.led != '0' else []))
def mushroom(v, k):
    g = k.rng('mushroom')
    led, d, long, rim, _, _ = _mush_sizes(v, k)
    spots = _layout(v, k)
    mh = 3.5
    wide = (max(math.hypot(x, y) + r * 1.55 for x, y, _, r, _, _, _ in spots) + 1.) / .8 + .5   # every foot on the flat top
    base = mound(wide, wide, mh, g, .15, .9)
    adds, tools, caps = [], [], []
    for i, (x, y, h, r, R, bend, a) in enumerate(spots):
        sr = max(1.2, r * .55)
        if i == 0 and led:
            sr = max(sr, d / 2 + k.gap + THIN)
        sd = max(2.2, min(5., .16 * R + 1.2))
        top = h + mh
        body, peg, end = stem(r, top, bend, a, sr, sd, mh - 1.)
        adds += [move(body, x, y), move(peg, x, y)]
        if v.ring and h > 12:                                    # skirt: its underside rises at 45 degrees
            z = mh + h * .62
            q = r * .9
            t = (z - mh + 1) / (top - mh + 1)
            c = (x + bend * math.cos(a) * t * t, y + bend * math.sin(a) * t * t)
            w = max(1.2, .3 * r)
            adds.append(ring_solid([circle(q * .8, z - w - .8, 14, c), circle(r + w, z, 14, c), circle(r + w - .5, z + .7, 14, c), circle(q * .8, z + 1.6 + w * .5, 14, c)]))
        if i == 0 and led:
            tools += led_bore(led, k.gap, top + sd + 1.5) + [wires(wide + 2)]
            # the bore runs all the way up: the light goes into the cap
        shape = cap(v.shape, R, sr + k.gap, sd + .4, g, v.spots, hollow=R * .7 if (led and i == 0) else 0.)
        caps.append(k.part(f'Fungo {i + 1} · cappello', turn(shape, 360 * g.random()) if not v.spots else shape, CAP[v.color], 'scenery_glass' if v.glass else 'scenery_prop', at=(x + end[0], y + end[1], top)))
    for i in range(int(3 + wide / 6)):                           # pebbles of moss
        a, q = 6.28 * g.random(), wide * (.35 + .27 * g.random())
        px, py, s = q * math.cos(a), q * math.sin(a), 1. + 1.6 * g.random()
        if all(math.hypot(px - x, py - y) > r * 1.6 + s for x, y, _, r, _, _, _ in spots) and abs(px) > 2.6:
            adds.append(_bump(s, (px, py, mh - s * .3)))
    body = fuse(base, adds, 'gambi')
    if tools:
        body = cut(body, tools, 'gambi')
    return [k.part('Funghi · gambi e base', single(body, 'Gambi'), '#cbbd97', pins=[] if led else [(wide * .45, 0)] if all(math.hypot(wide * .45 - x, y) > r * 1.6 + 3 for x, y, _, r, _, _, _ in spots) else [])] + caps


# ---------------------------------------------------------------- arch of roots
def band(path, widths, yb, deep):
    """Ribbon in the (x, z) plane with a flat back at ``y = yb`` and a rounded front."""
    rings = []
    P = np.array(path, float)
    for i, (p, w, d) in enumerate(zip(P, widths, deep)):
        t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        n = np.array([-t[1], t[0]])
        at = lambda s, y: (p[0] + n[0] * s * w, y, p[1] + n[1] * s * w)
        rings.append([at(.5, yb), at(.5, yb - d * .55), at(.24, yb - d), at(-.24, yb - d), at(-.5, yb - d * .55), at(-.5, yb)])
    return ring_solid(rings)


def _root_sizes(v, k):
    w, c = k.passage(v.fits_for, v.span, v.clear)
    root = max(v.thick, .07 * max(w, c))
    D = max(v.depth, .06 * max(w, c))
    return w, c, root, D


@piece('root_arch', 'Arco di radici', 'forest', 'Radici intrecciate che scavalcano il percorso',
       [vehicle(), mm('span', 'Larghezza del passaggio', 40, 12, 300, when={'fits_for': 'none'}), mm('clear', 'Altezza del passaggio', 42, 12, 300, when={'fits_for': 'none'}),
        count('roots', 'Quante radici', 4, 1, 7), mm('thick', 'Spessore delle radici', 8, 4, 30), mm('depth', 'Profondità', 12, 6, 50), pct('twist', 'Intreccio', .55), check('shrooms', 'Funghetti sopra', True), bark()],
       steps=lambda v, k: ['Mettilo a cavallo del percorso: i piedi larghi lo tengono in piedi.'],
       notes=lambda v, k: ['Stampalo coricato sulla schiena: niente supporti.'])
def root_arch(v, k):
    g = k.rng('root_arch')
    w, c, root, D = _root_sizes(v, k)
    if root > .36 * max(w, c):
        raise ValueError(f'Arco di radici: con questo passaggio le radici arrivano a {.36 * max(w, c):.0f} mm di spessore: assottigliale o allarga il passaggio.')
    half = w / 2
    A, B = half * 1.2 + root * .55, c * 1.2 + root * .55
    yb = D / 2
    solids = []

    def clear_of(p, r):
        """Pushes a point outwards until a disc of radius ``r`` leaves the passage free."""
        x, z = p
        for _ in range(60):
            dx, dz = max(abs(x) - half, 0.), max(z - c, 0.)
            if math.hypot(dx, dz) >= r + .6:
                return x, z
            x, z = x * 1.02 + math.copysign(.15, x), z * 1.02 + (.15 if z > c * .6 else 0.)
        return x, z

    m = 26
    q_ = np.linspace(math.pi, 0, 600)
    dense = np.column_stack([A * np.sign(np.cos(q_)) * np.abs(np.cos(q_)) ** .5, B * np.abs(np.sin(q_)) ** .5])
    run = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))])
    even = np.column_stack([np.interp(np.linspace(0, run[-1], m + 1), run, dense[:, j]) for j in range(2)])
    for i in range(v.roots):
        phase, freq = g.random() * 6.28, 1 + int(g.integers(0, 3))
        amp = root * (.1 + .6 * v.twist) * (.6 + .4 * g.random())
        lift = root * .5 * (i / max(1, v.roots - 1)) if v.roots > 1 else 0.
        wide = root * (1. if i == 0 else .45 + .35 * g.random())
        deep = D * (1. if i == 0 else .5 + .45 * g.random()) + .09 * i
        path, W, H = [], [], []
        for j in range(m + 1):
            s = j / m
            x, z = even[j]
            d = even[min(j + 1, m)] - even[max(j - 1, 0)]
            d = d / np.linalg.norm(d)
            ease = min(1., min(s, 1 - s) / .14)
            wobble = lift * ease + amp * math.sin(freq * math.pi * s * 2 + phase) * ease
            x, z = x - d[1] * wobble, z + d[0] * wobble
            flare = 1 + 1.1 * max(0., 1 - min(s, 1 - s) / .14) ** 2
            q = wide * flare * (1 + .1 * math.sin(7 * s * math.pi + phase))
            if j in (0, m):
                z = -.6 - .05 * i
                x = math.copysign(max(abs(x), half + q / 2 + .6), x)
            else:
                x, z = clear_of((float(x), float(z)), q / 2)
            path.append((float(x), float(z)))
            W.append(q)
            H.append(deep * (1 + .25 * (flare - 1)))
        clean = [0] + [j for j in range(1, m + 1) if math.dist(path[j], path[j - 1]) > .4]
        solids.append(band([path[j] for j in clean], [W[j] for j in clean], yb + .07 * i + .05, [H[j] for j in clean]))
    for s in (-1, 1):                                            # rootlets running out on the ground
        for i in range(2):
            z0 = root * (1.2 + 1.4 * i + g.random())
            x0 = s * (A + root * .1)
            x1 = s * (A + root * (1.6 + 1.2 * i + g.random()))
            pts = [(x0, z0), ((x0 + x1) / 2 + s * root * .2, z0 * .42), (x1, -.8)]
            solids.append(band(pts, [root * .62, root * .45, root * .36], yb + .5 + .07 * i + .03 * (s > 0), [D * .55, D * .45, D * .36 + .02 * i]))
    if v.shrooms:
        for i in range(3 + int(g.integers(0, 3))):
            x = (g.random() - .5) * 1.5 * A
            z = B * (1 - abs(x / A) ** 4) ** .25 if abs(x) < A else c
            z += root * .15
            r = max(2.2, root * (.3 + .3 * g.random()))
            y1 = yb - D * .3 - .03 * i
            solids.append(plate([(x - .7, z), (x + .7, z), (x + .7, z + root * .5 + r), (x - .7, z + root * .5 + r)], y1 - 1.6, yb - .1 - .011 * i))
            zc = z + root * .5 + r * .8
            solids.append(plate([(x - r * 1.3, zc), (x + r * 1.3, zc), (x + r, zc + r * .7), (x + r * .35, zc + r * 1.1), (x - r * .35, zc + r * 1.1), (x - r, zc + r * .7)], y1 - 2.6, yb - .2 - .009 * i))
    body = fuse(solids[0], solids[1:], 'radici')
    X = 3 * (A + 4 * root)
    body = cut(body, [box(-X, X, -X, X, -X, 0.), box(-half, half, -X, X, -1, c), box(-X, X, yb, X, -1, X)], 'radici')
    parts = body.Solids()
    main = max(parts, key=lambda s: s.Volume())
    if main.Volume() < .9 * sum(s.Volume() for s in parts):
        raise ValueError('Arco di radici: le radici si staccano, aumentane lo spessore.')
    pins = [(s * A, 0) for s in (-1, 1)] if root * 2 > 11 and D > 9 else []
    return [k.part('Arco di radici', main, BARKS[v.bark], print_frame=[-90, 0, 0], pins=pins)]


# ---------------------------------------------------------------- hollow giant trunk
def _ridged(r, z, n, g_, twist, depth, flare=()):
    """Ring of bark: ridges and hollows; ``flare``: (angle, extra) of the roots."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        q = r * (1 + (depth if i % 2 else -depth * .4) * g_[i])
        for b, e in flare:
            q += e * max(0., math.cos(a - b)) ** 18
        out.append((q * math.cos(a + twist), q * math.sin(a + twist), z))
    return out


def pointed(w, z0, h, y0, y1, x=0.):
    """Opening with a pointed head, along Y."""
    a = w / 2
    spring = max(z0 + .3 * h, z0 + h - a * 1.15)
    pts = [(x - a, z0), (x + a, z0), (x + a, spring), (x, spring + a * 1.15), (x - a, spring)]
    return plate(pts, y0, y1)


class Trunk:
    def __init__(self, v, k):
        self.R, self.H = v.width / 2, v.height
        self.wall = max(2.4, .08 * v.width)
        self.ri = self.R - self.wall - .05 * self.R
        self.floor = 3.2
        self.dw = min(v.door, 1.3 * self.ri)
        self.dh = min(1.9 * self.dw, .55 * v.height)


@piece('hollow_trunk', 'Tronco gigante cavo', 'forest', 'Casa nell’albero: porta, finestrelle, luce dentro e cima che si toglie',
       [mm('width', 'Larghezza del tronco', 56, 26, 220), mm('height', 'Altezza', 85, 30, 300), mm('door', 'Larghezza della porta', 16, 0, 90, zero='nessuna'),
        count('windows', 'Finestrelle', 4, 0, 12), pick('top', 'Cima', 'roof', [('roof', 'Tetto di corteccia'), ('lid', 'Ceppo tagliato con gli anelli'), ('broken', 'Tronco spezzato'), ('mushroom', 'Tetto a fungo')]),
        count('roots', 'Radici', 6, 0, 10), count('stubs', 'Rami mozzi', 3, 0, 8), light('5'), bark()],
       steps=lambda v, k: (['Spingi il LED da sotto nel pavimento: i fili escono dalla scanalatura dietro.'] if v.led != '0' else []) + (['Appoggia la cima sull’anello del tronco: si toglie quando vuoi.'] if v.top != 'broken' else ['Appoggia il tronco al suo posto.']),
       notes=lambda v, k: ['Tronco e cima si stampano in piedi, senza supporti.'])
def hollow_trunk(v, k):
    g, t = k.rng('hollow_trunk'), Trunk(v, k)
    R, H, ri = t.R, t.H, t.ri
    color, led = BARKS[v.bark], int(v.led)
    n = max(28, min(56, 2 * int(v.width / 4)))
    ridges = .5 + .5 * g.random(n)
    depth = .07
    a0 = g.random() * 6.28
    flare = []
    for i in range(v.roots):
        a = a0 + 2 * math.pi * i / v.roots + .4 * (g.random() - .5)
        if t.dw and abs((a - 1.5 * math.pi + math.pi) % (2 * math.pi) - math.pi) < math.asin(min(.95, t.dw / 2 / R)) + .3:
            continue
        flare.append((a, R * (.38 + .25 * g.random())))
    ring = lambda f, z, fl=0., tw=0.: _ridged(R * f, z, n, ridges, tw, depth, [(a, e * fl) for a, e in flare])
    levels = [(1.06, 0, 1.), (1.02, .05, .62), (.99, .11, .28), (.96, .2, .06), (.93, .4, 0), (.92, .62, 0), (.93, .84, 0), (.96, 1., 0)]
    rings = [ring(f, z * H, fl, .14 * z) for f, z, fl in levels]
    body = ring_solid(rings)
    if v.top == 'broken':
        spikes = []
        tilt = g.random() * 6.28
        for i in range(7):
            a = tilt + 2 * math.pi * i / 7
            tall = H * .2 * (.25 + .75 * max(0., math.cos(a - tilt)) + .35 * g.random())
            rr, w = (ri + .9 * R) / 2, min(.36 * R, 6 + .2 * R)
            th = (.93 * R - ri) * .7
            tooth = ring_solid([rect(th / 2, w, H - 1.5, rr), rect(th * .35, w * .55, H + tall * .6, rr), rect(.7, .7, H + tall, rr)])
            spikes.append(turn(tooth, math.degrees(a)))
        body = fuse(body, spikes, 'schegge')
    adds = []
    for i in range(v.stubs):                                     # branch stubs, rising at 50 degrees
        a = a0 + 1.9 + i * 2.399963
        if abs((a - 1.5 * math.pi + math.pi) % (2 * math.pi) - math.pi) < .7:
            a += 1.4
        r = max(2., R * (.13 + .07 * g.random()))
        long = min(R * (.45 + .3 * g.random()), .3 * H)
        z = H * .35 + max(0., H * .65 - long * 1.3 - r - 1) * (i + g.random()) / max(1, v.stubs)
        p = lambda q, up: ((R * .9 - 2 + q * .64) * math.cos(a), (R * .9 - 2 + q * .64) * math.sin(a), z + up)
        stub = ring_solid([circle(r * 1.3, p(0, 0)[2], 9, p(0, 0)[:2]), circle(r, p(long * .5, long * .6)[2], 9, p(long * .5, long * .6)[:2]), circle(r * .7, p(long, long * 1.3)[2], 9, p(long, long * 1.3)[:2])])
        adds.append(stub)
    if adds:
        body = fuse(body, adds, 'rami')
    tools = [ring_solid([circle(ri, t.floor, n), circle(ri, H * 1.6, n)])]
    front = -R * 1.9
    if t.dw:
        tools.append(pointed(t.dw, t.floor, t.dh, front, 0))
    turns = (-52, 58, 180, -100, 105, 0, -145, 140, -30, 30, 75, -75)        # the first ones are seen from the front
    for i in range(v.windows):
        a = turns[i] + 8 * (g.random() - .5)
        z = H * (.32 + .46 * ((i * .618) % 1))
        if t.dw and abs(a) < 45:                                 # above the door
            z = max(z, t.floor + t.dh + 7.)
        w = min(.4 * ri, 5 + .06 * v.width)
        tools.append(turn(pointed(w, z, w * 2., front, 0), a))
    if led:
        tools += led_bore(led, k.gap, t.floor + 3.5) + [wires(R * 2)]
    body = single(cut(body, tools, 'tronco cavo'), 'Tronco')
    if t.dw:                                                     # frame and step of the door
        a = t.dw / 2
        y = -R * 1.06
        deep = math.sqrt(max(1., (R * .9) ** 2 - (a + 2.4) ** 2))
        spring = max(t.floor + .3 * t.dh, t.floor + t.dh - a * 1.15)
        frame = plate([(-a - 2.4, 0), (a + 2.4, 0), (a + 2.4, spring + 1), (0, spring + a * 1.15 + 3.6), (-a - 2.4, spring + 1)], y - .5, -deep + 1.5)
        frame = cut(frame, [pointed(t.dw, t.floor, t.dh, front, 0), box(-a - 9, a + 9, -ri, 0, -1, H), ring_solid([circle(ri + .02, -1, n), circle(ri + .02, H, n)])], 'stipite')
        step = box(-a - 3.4, a + 3.4, y - 3.5, y + 1.5, 0, t.floor - .9)
        body = single(fuse(body, [*frame.Solids(), step], 'porta'), 'Tronco')
    seat_r = ri + 1.8
    if v.top != 'broken':                                        # ring on the trunk that the top sits on
        lip = ring_solid([circle(seat_r, H - .8, n), circle(seat_r, H + 3., n), circle(seat_r - .4, H + 3.4, n)])
        lip = cut(lip, [cq.Solid.makeCylinder(ri, H, cq.Vector(0, 0, H - 2))], 'anello')
        body = single(fuse(body, lip.Solids(), 'anello'), 'Tronco')
    out = [k.part('Tronco cavo', body, color, pins=[] if led else [(0, ri * .5)])]
    if v.top == 'broken':
        return out
    gap = k.gap
    groove = cut(cq.Solid.makeCylinder(seat_r + gap, 5.0, cq.Vector(0, 0, -1)), [cq.Solid.makeCylinder(ri - gap, 8, cq.Vector(0, 0, -2))], 'gola')
    Ro = R * .96
    if v.top == 'lid':
        lid = ring_solid([_ridged(Ro, 0, n, ridges, .14, depth), _ridged(Ro, 4.8, n, ridges, .14, depth), _ridged(Ro * .93, 6.4, n, ridges, .14, depth)])
        tools = [groove]
        q = Ro * .2
        while q < Ro * .82:
            tools.append(cut(cq.Solid.makeCylinder(q + .4, 2, cq.Vector(0, 0, 5.6)), [cq.Solid.makeCylinder(q - .4, 3, cq.Vector(0, 0, 5.2))], 'anello'))
            q += max(2.6, Ro * .14)
        tools.append(turn(plate([(0, 6.6), (Ro * .9, 5.), (Ro * .9, 8), (0, 8)], -.5, .5), 360 * g.random()))
        shape = cut(lid, [s for q_ in tools for s in q_.Solids()], 'coperchio')
        name, col = 'Tronco · coperchio', '#b98d5c'
    elif v.top == 'roof':
        hr = R * 1.25
        eave = R * 1.18
        rows = max(4, int(hr / 7))
        rings = [_ridged(Ro, 0, n, ridges, .14, .03), _ridged(eave, (eave - Ro) * 1.1, n, ridges, .14, .04)]
        z0 = (eave - Ro) * 1.1
        for i in range(rows):                                    # overlapping courses of bark
            f0, f1 = 1 - i / rows, 1 - (i + 1) / rows
            z = z0 + hr * (i + 1) / rows
            rings.append(_ridged(eave * f1 + 1.2, z, n, ridges, .14 + .1 * (i % 2), .05))
            if i < rows - 1:
                rings.append(_ridged(eave * f1 + 2.6, z + .9, n, ridges, .14 + .1 * (i % 2), .05))
        shape = cut(ring_solid(rings), groove.Solids(), 'tetto')
        name, col = 'Tronco · tetto', '#5c4330'
    else:
        outline = _cap_outline('dome', R * 1.35)
        z0 = R * .42
        shape = spike([circle(Ro, 0, 32)] + [circle(r, z + z0, 32) for r, z in outline[1:-1]], (0., 0., outline[-1][1] + z0))
        dots = []
        for i in range(12):
            a = i * 2.399963
            z = outline[-1][1] * (.12 + .75 * (i + .5) / 12)
            rr, s = _radius_at(outline[1:], z), R * (.09 + .05 * g.random())
            dots.append(_bump(s, ((rr - s * .45) * math.cos(a), (rr - s * .45) * math.sin(a), z + z0)))
        shape = cut(fuse(shape, dots, 'macchie'), groove.Solids(), 'fungo')
        name, col = 'Tronco · fungo', '#c8382e'
    out.append(k.part(name, single(shape, 'Cima del tronco'), col, at=(0, 0, H)))
    return out


# ---------------------------------------------------------------- fallen log
def _irregular(r, n, g, rough):
    q = r * (1 + rough * (g.random(n) - .5))
    q[1::2] *= 1 - .6 * rough
    return q


@piece('log', 'Tronco caduto', 'forest', 'Pieno, cavo o a galleria sopra la pista',
       [pick('style', 'Forma', 'hollow', [('solid', 'Pieno, spezzato'), ('hollow', 'Cavo'), ('tunnel', 'Galleria per i veicoli')]), mm('length', 'Lunghezza', 90, 20, 300), mm('diameter', 'Diametro', 30, 10, 160, when={'style': ['solid', 'hollow']}),
        vehicle(when={'style': 'tunnel'}), mm('span', 'Larghezza del passaggio', 40, 12, 300, when={'style': 'tunnel', 'fits_for': 'none'}), mm('clear', 'Altezza del passaggio', 36, 12, 300, when={'style': 'tunnel', 'fits_for': 'none'}),
        count('stubs', 'Rami mozzi', 3, 0, 8), pct('rough', 'Corteccia ruvida', .5), check('moss', 'Muschio', True), bark()],
       steps=lambda v, k: (['Infila il muschio sopra il tronco: segue la corteccia, basta una goccia di colla.'] if v.moss else []) + (['Mettilo a cavallo della pista.'] if v.style == 'tunnel' else ['Coricalo dove vuoi.']),
       notes=lambda v, k: ['Stampa il tronco in piedi su una testa: niente supporti.'] + (['Il muschio si stampa anche lui in piedi.'] if v.moss else []))
def log(v, k):
    g = k.rng('log')
    L = v.length / 2
    wall = max(2., .1 * v.diameter)
    if v.style == 'tunnel':
        w, c = k.passage(v.fits_for, v.span, v.clear)
        a = w / 2
        wall = max(2.4, .05 * max(w, c))
        rise = a * .75                                           # vault above the walls, which are as high as the vehicle
        inner = [(a, 0.), (a, c)] + [(a * math.cos(t), c + rise * math.sin(t)) for t in np.linspace(0, math.pi, 14)[1:-1]] + [(-a, c), (-a, 0.)]
        n = 30
        ring = []
        radial = _irregular(1., n, g, .25 * v.rough)
        ax, az = a + wall, rise + wall
        for i in range(n + 1):
            t = i / n
            if t < .28:
                y, z, ny, nz = ax, c * t / .28, 1, 0
            elif t > .72:
                y, z, ny, nz = -ax, c * (1 - t) / .28, -1, 0
            else:
                q = math.pi * (t - .28) / .44
                y, z, ny, nz = ax * math.cos(q), c + az * math.sin(q), math.cos(q), math.sin(q)
            e = max(0., radial[i % n] - 1 + .12 * v.rough) * min(a, 30) * .8
            ring.append((y + ny * e, z + nz * e))
        outer_top = c + rise + wall
        profile = ring + inner[::-1]
        body = ring_solid([[(x, y, z) for y, z in profile] for x in (-L, L)])
        surface = lambda y: c + az * math.sqrt(max(0., 1 - (y / ax) ** 2)) if abs(y) < ax else c
        half_w, high = ax, outer_top
    else:
        R = v.diameter / 2
        n = 30
        q = _irregular(R, n, g, .2 * v.rough)
        cz = R * .72                                             # flat underneath
        pts = [(q[i] * math.cos(2 * math.pi * i / n), cz + q[i] * math.sin(2 * math.pi * i / n)) for i in range(n)]
        flat = [(y, max(0., z)) for y, z in pts]
        profile = [p for i, p in enumerate(flat) if math.dist(p, flat[i - 1]) > .3]
        body = ring_solid([[(x, y, z) for y, z in profile] for x in (-L, L)])
        half_w, high = R, cz + R
        surface = lambda y: cz + math.sqrt(max(0., R * R - y * y))
    tools, adds = [], []
    if v.style == 'hollow':
        ri = min(R - max(2.2, R * .16) - R * .1 * v.rough, cz + .1 * R - 2.)     # at least 2 mm of floor
        tools.append(ring_solid([[(x, ri * math.cos(2 * math.pi * i / 24), cz + .1 * R + ri * math.sin(2 * math.pi * i / 24)) for i in range(24)] for x in (-L - 2, L + 40)]))
    reach = half_w * 1.5 + 6
    # broken ends: deep bites on one side, a ring engraved on the other
    m, deep = 13, min(.2 * v.length, high * .6)
    ys = np.linspace(-reach, reach, m)
    jag = [(L - deep * (.15 + .85 * g.random()) if i % 2 else L - deep * .25 * g.random(), float(y)) for i, y in enumerate(ys)]
    tools.append(ring_solid([[(x, y, z) for x, y in jag + [(L + 8, reach), (L + 8, -reach)]] for z in (-2, high * 2 + 8)]))
    if v.style == 'solid':
        r = v.diameter / 2
        for f in (.62, .3):
            ring_ = cut(cq.Solid.makeCylinder(r * f + .4, 2, cq.Vector(-L - 1, 0, r * .72), cq.Vector(1, 0, 0)), [cq.Solid.makeCylinder(r * f - .4, 4, cq.Vector(-L - 2, 0, r * .72), cq.Vector(1, 0, 0))], 'anelli')
            tools += ring_.Solids()
    furrows = []
    for i in range(int(3 + 5 * v.rough)):                        # long furrows of the bark
        y = half_w * (1.6 * g.random() - .8)
        z = surface(y)
        x0 = -L + 2 * L * g.random() * .6
        long = L * (.35 + .6 * g.random())
        furrows.append(ring_solid([[(x, y - .6, z + .6), (x, y, z - 1.1), (x, y + .6, z + .6), (x, y, z + 3)] for x in (x0, min(L + 4, x0 + long))]))
    body = cut(body, furrows, 'corteccia')                       # before the stubs: a furrow never cuts one off
    for i in range(v.stubs):                                     # stubs rise towards +X: up, when printed on the other end
        along_at = (i + .5 * g.random()) / max(1, v.stubs)
        side = (-1) ** i
        a = math.radians(90 - side * (20 + 45 * g.random()))
        rs = max(1.6, half_w * (.15 + .08 * g.random())) if v.style != 'tunnel' else max(2., wall * .9)
        long = max(half_w * .7, 8.) * (.6 + .4 * g.random())
        ny, nz = math.cos(a), math.sin(a)
        if v.style == 'tunnel':                                  # the foot stays inside the skin
            rs = min(rs, wall)
            y0, base_z = (half_w - wall * .55) * ny, high - (wall + rise) - 0 + (rise + wall * .45) * nz
        else:
            rs = min(rs, max(2.2, R * .16))
            y0, base_z = R * .74 * ny, cz + R * .74 * nz

        def disc(r_, along, out_):
            cx, cy_, cz_ = x + along, y0 + ny * out_, base_z + nz * out_
            return [(cx + r_ * math.cos(2 * math.pi * j / 9), cy_ + r_ * math.sin(2 * math.pi * j / 9) * nz, cz_ - r_ * math.sin(2 * math.pi * j / 9) * ny) for j in range(9)]
        out_ = long * .75 if v.style == 'tunnel' else max(long * .75, half_w * .38)
        rise_ = max(long * .9, out_)
        room = 2 * L - deep - 2.4 * rs - 2                       # a stub stays clear of the broken end
        if room < rise_:
            continue
        x = -L + 1.2 * rs + 1 + (room - rise_) * along_at
        adds.append(ring_solid([disc(rs, 0, 0), disc(rs * .72, rise_, out_)]))
    body = fuse(body, adds, 'rami mozzi') if adds else body
    if v.style == 'tunnel':
        tools.append(ring_solid([[(x, y, z) for y, z in [(a, -20.), (a, c)] + [(a * math.cos(t), c + rise * math.sin(t)) for t in np.linspace(0, math.pi, 14)[1:-1]] + [(-a, c), (-a, -20.)]] for x in (-L - 8, L + 40)]))
    body = single(cut(body, [s for t in tools for s in t.Solids()], 'tronco caduto'), 'Tronco caduto')
    pins = [(s * L * .5, 0) for s in (-1, 1)] if v.style == 'solid' and v.diameter >= 18 else []
    out = [k.part('Tronco caduto', body, BARKS[v.bark], print_frame=[0, -90, 0], pins=pins)]
    if v.moss:                                                   # saddle of moss that follows the top of the bark
        x0, x1 = -L * .62, -L * .05
        span = half_w * .62
        ys = np.linspace(-span, span, 13)
        up = [(y, surface(y) + half_w * .02 + 1.3 + (1.1 if i % 2 else 0)) for i, y in enumerate(ys)]
        down = [(y, surface(y) - .2) for y in ys[::-1]]
        pad = ring_solid([[(x, y, z) for y, z in down + up] for x in (x0, x1)])
        pad = cut(pad, [body], 'muschio')
        best = max(pad.Solids(), key=lambda s: s.Volume())
        out.append(k.part('Tronco caduto · muschio', best, MOSS, print_frame=[0, -90, 0]))
    return out


# ---------------------------------------------------------------- lantern on a branch
class Lamp:
    def __init__(self, v, k):
        self.led = int(v.led)
        d, long, rim = LED_BODY[self.led] if self.led else (0, 0, 0)
        self.a = max(v.size / 2, (rim / 2 + k.gap + 2.6) if self.led else 4.5)     # half width of the lantern
        self.hl = self.a * 2.1                                                     # of the glass
        self.total = 2.4 + self.hl + self.a * 1.5 + 9
        self.H = max(v.height, self.total + 8)
        self.th = min(9., max(4.4, self.a * .7))                                   # thickness of the post
        self.arm = max(v.arm, self.a * 1.7 + 5, self.a + 3 + max(9., 2.2 * self.th))
        self.D = max(5., self.th * 1.1)


@piece('lantern', 'Lanterna sul ramo', 'forest', 'Palo nodoso con la lanterna appesa che si illumina',
       [mm('height', 'Altezza del palo', 62, 30, 220), mm('arm', 'Sporgenza del ramo', 26, 10, 90), mm('size', 'Larghezza della lanterna', 13, 9, 50),
        pick('shape', 'Lanterna', '4', [('4', 'Quadrata'), ('6', 'Esagonale'), ('12', 'Tonda')]), pct('knots', 'Ramo nodoso', .5), check('twigs', 'Rametti e foglie', True), light('3'), bark()],
       steps=lambda v, k: ['Pianta il palo nella sua base.'] + (['Spingi il LED da sotto la lanterna: usa fili sottili, salgono lungo il ramo e scendono nel solco dietro il palo.'] if v.led != '0' else [])
       + ['Infila il vetro tra le colonnine, chiudi con il tetto e aggancia l’occhiello alla punta del ramo.'],
       notes=lambda v, k: ['Il palo si stampa coricato sulla schiena; il resto in piedi, senza supporti.', 'Il vetro va in materiale trasparente.'])
def lantern(v, k):
    g, q = k.rng('lantern'), Lamp(v, k)
    a, th, D, H, arm, e = q.a, q.th, q.D, q.H, q.arm, k.gap
    color, yb = BARKS[v.bark], D / 2
    tip_z = H - 2.                                              # middle of the straight end that holds the lantern
    tw, td = max(2.8, th * .7), max(3.2, D * .62)               # end of the branch: square section
    end = arm
    # post and branch as flat ribbons, printed on their back
    zb = H - min(.35 * H, arm * .75)
    bx = arm - a - 3.                                            # where the straight end starts
    post = [(0, 1.), (0, zb * .33), (th * .3 * (g.random() - .5) * v.knots * 2, zb * .66), (0, zb), (bx * .16, zb + (H - zb) * .45), (bx * .45, H - 1.), (bx * .72, H + 1.4 * v.knots), (bx, tip_z)]
    widths = [th * 1.5, th * 1.05, th * (1 + .25 * v.knots), th, th * .9, th * .8, th * .7, tw * 1.05]
    solids = [band(post, widths, yb, [D] * len(post))]
    solids.append(box(arm - a - 4.5, end + 2.5, yb - td, yb - .02, tip_z - tw / 2, tip_z + tw / 2))
    solids.append(box(end + 1.3, end + 2.9, yb - td + .02, yb - .04, tip_z, tip_z + tw / 2 + 1.4))         # nib that keeps the lantern on
    # brace under the branch
    solids.append(band([(th * .2, zb - th), (bx * .25, zb + (H - zb) * .2), (bx * .6, H - th * .2)], [th * .5, th * .45, th * .5], yb - .03, [D * .7] * 3))
    foot = max(th * 1.5 + 1, 8.)
    solids.append(box(-th * .55, th * .55, yb - D * .75, yb - .05, -5.5, 2.))     # tongue that enters the base
    for i in range(int(v.knots * 4)):                           # knots
        z = zb * (.15 + .75 * g.random())
        s = -1 if g.random() < .5 else 1
        solids.append(plate([(s * th * .3, z - th * .45), (s * th * .82, z), (s * th * .82, z + th * .25), (s * th * .3, z + th * .5)][::1 if s > 0 else -1], yb - D * (.65 + .02 * i), yb - .06 - .01 * i))
    if v.twigs:
        for i, (seg, f, ang) in enumerate(((2, .9, 140), (4, .5, 110), (5, .6, 70), (1, .8, 125))):
            x, z = (post[seg][j] + (post[seg + 1][j] - post[seg][j]) * f for j in (0, 1))
            r = math.radians(ang + 15 * (g.random() - .5))
            long = th * (1.8 + 1.4 * g.random())
            p1 = (x + long * math.cos(r), z + long * math.sin(r))
            solids.append(band([(x, z), p1], [th * .5, 1.8], yb - .07 - .01 * i, [D * .5, D * .4]))
            nx, nz, cx, cz = -math.sin(r), math.cos(r), math.cos(r), math.sin(r)
            L = th * .9 + 2.4
            leaf = [(p1[0] - cx * .8, p1[1] - cz * .8), (p1[0] + cx * L * .45 - nx * L * .36, p1[1] + cz * L * .45 - nz * L * .36), (p1[0] + cx * L, p1[1] + cz * L), (p1[0] + cx * L * .45 + nx * L * .36, p1[1] + cz * L * .45 + nz * L * .36)]
            solids.append(plate(leaf, yb - 1.8 - .02 * i, yb - .11 - .01 * i))
    body = fuse(solids[0], solids[1:], 'palo')
    body = cut(body, [box(-4 * H, 4 * H, yb, 4 * H, -20, 2 * H), box(-.9, .9, yb - 1.4, yb + 1, 1.5, zb)], 'palo')
    post_part = single(body, 'Palo')
    lift = 5.4
    base = mound(foot + 5, foot + 2, 7.5, g, .5)
    base = single(cut(base, [box(-th * .55 - e, th * .55 + e, yb - D * .75 - e, yb - .05 + e, 7.5 - lift - .5, 12), box(-.9 - e, .9 + e, yb - .05, foot + 9, -1, 2.2)], 'base della lanterna'), 'Base')
    zfoot = 7.5                                                 # ground of the post: the tongue enters the base
    top_of_tip = zfoot + tip_z + tw / 2
    out = [k.part('Lanterna · base', base, '#6b6660', pins=[(-foot * .75, 0), (foot * .75, 0)] if th * .55 < foot * .75 - 5 else []),
           k.part('Lanterna · palo', post_part, color, at=(0, 0, zfoot), print_frame=[-90, 0, 0])]
    # the lantern hangs from the straight end
    n = int(v.shape)
    ph = math.pi / n
    ring = lambda r, z: circle(r / math.cos(math.pi / n), z, n, (0, 0), ph)
    bar = 1.8
    cage_h = 2.4 + q.hl
    plate_ = ring_solid([ring(a - .8, 0), ring(a, .8), ring(a, 2.4)])
    post_r = (a - bar / 2) / math.cos(math.pi / n) - .15 if n < 12 else a - bar / 2 - .1
    m = n if n < 12 else 4
    angles = [ph + 2 * math.pi * i / n for i in range(0, n, n // m)]
    at = [(post_r * math.cos(t), post_r * math.sin(t)) for t in angles]
    pegs = [turn(box(-bar / 2, bar / 2, -bar / 2, bar / 2, 2.2, cage_h + 2.2), math.degrees(t)).translate(cq.Vector(x, y, 0)) for t, (x, y) in zip(angles, at)]
    cage = fuse(plate_, pegs, 'gabbia')
    if q.led:
        cage = cut(cage, led_bore(q.led, e, 7.), 'gabbia')
    cage = single(cage, 'Gabbia')
    # glass: a tube inside the posts
    rg = post_r - bar / 2 * 1.42 - e - .05
    if rg < (LED_BODY[q.led][0] / 2 + e + 1.6 if q.led else 3.):
        raise ValueError('Lanterna: troppo stretta per la luce, allargala.')
    glass = ring_solid([circle(rg, 2.4, max(n, 8), phase=ph), circle(rg, cage_h - .1, max(n, 8), phase=ph)])
    glass = single(cut(glass, [ring_solid([circle(rg - 1.5, z_, max(n, 8), phase=ph) for z_ in (1., q.hl + 8)])], 'vetro'), 'Vetro')
    # roof with the eye that goes over the branch
    ov = a + 1.6
    roof = ring_solid([ring(ov, cage_h), ring(ov, cage_h + 1.4), ring(a * .34, cage_h + a * 1.25), ring(a * .3, cage_h + a * 1.25 + 1.2)])
    holes = [turn(box(-bar / 2 - e, bar / 2 + e, -bar / 2 - e, bar / 2 + e, cage_h - 1, cage_h + 2.2 + .3), math.degrees(t)).translate(cq.Vector(x, y, 0)) for t, (x, y) in zip(angles, at)]
    za = cage_h + a * 1.25 + 1.2
    hy0, hy1 = yb - td - e, yb + e                              # hole of the eye, around the branch
    hz0, hz1 = za + 1.6, za + 1.6 + tw + 1.4 + 2 * e
    hyc, hw = (hy0 + hy1) / 2, (hy1 - hy0) / 2
    eye = box(-1.1, 1.1, -hw - 1.5, hw + 1.5, za - .6, hz1 + 1.6)
    eye = cut(eye, [box(-2, 2, -hw, hw, hz0, hz1)], 'occhiello')
    roof = cut(fuse(roof, eye.Solids(), 'tetto'), holes, 'tetto')
    roof = single(roof, 'Tetto')
    # the eye rests on top of the branch
    z = top_of_tip - (hz1 - e)
    x = end - 1.
    y = hyc
    for name, shape, col, role in (('Lanterna · gabbia', cage, '#3b3430', 'scenery_prop'), ('Lanterna · vetro', glass, '#ffd27a', 'scenery_glass'), ('Lanterna · tetto', roof, '#3b3430', 'scenery_prop')):
        out.append(k.part(name, shape, col, role, at=(x, y, z)))
    return out


# ---------------------------------------------------------------- ferns and grass
def _blade(base, az, el0, el1, long, wide, thick, g, teeth=0, m=None):
    """Leaf that rises from ``base`` and bends from ``el0`` to ``el1`` degrees above the ground (never under 45)."""
    m = m or (2 * teeth + 2 if teeth else 6)
    p = np.array(base, float)
    side = np.array([-math.sin(az), math.cos(az), 0.])
    rings = []
    for i in range(m + 1):
        s = i / m
        el = math.radians(el0 + (el1 - el0) * s)
        d = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        nrm = np.cross(side, d)
        w = wide * (1 - s ** 2.2) * (.55 + .45 * min(1., s / .25)) + 1.2
        if teeth and 0 < i < m:                                  # leaflets: they widen slowly and end sharp
            w *= 1.2 if i % 2 == 0 else .5
        t = max(1.3, thick * (1 - .35 * s))
        rings.append([tuple(p + side * w / 2), tuple(p + nrm * t / 2), tuple(p - side * w / 2), tuple(p - nrm * t / 2)])
        p = p + d * long / m
    return ring_solid(rings), p


@piece('fern', 'Felci ed erba', 'forest', 'Ciuffo da mettere ai piedi di alberi e rocce',
       [pick('style', 'Pianta', 'fern', [('fern', 'Felce'), ('grass', 'Erba alta'), ('broad', 'Foglie larghe'), ('reeds', 'Canne di palude')]), mm('height', 'Altezza', 30, 12, 140),
        count('leaves', 'Foglie', 11, 4, 28), pct('spread', 'Quanto si apre', .6), check('flowers', 'Fiorellini', False)],
       steps=lambda v, k: ['Appoggialo sulla base o incastralo tra le rocce.'],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti: le foglie salgono sempre almeno a 45°.', 'Meglio con 3 pareti: le punte sono sottili.'])
def fern(v, k):
    g = k.rng('fern')
    H, n = v.height, v.leaves
    spread = v.spread
    base_r = max(5., .2 * H + n * .12)
    mh = max(2.5, .06 * H)
    base = mound(base_r, base_r, mh, g, .5)
    adds = []
    a0 = g.random() * 6.28
    for i in range(n):
        az = a0 + i * 2.399963
        f = math.sqrt((i + .5) / n)                              # inner leaves first: taller and straighter
        rr = base_r * .5 * f
        p = (rr * math.cos(az), rr * math.sin(az), mh - .8)
        h = H * (1. - .42 * f * spread) * (.8 + .2 * g.random()) - mh
        el0 = 88 - 34 * f * spread
        el1 = max(46., el0 - 46 * spread * (.5 + g.random()))
        long = h / math.sin(math.radians((el0 + el1) / 2))
        if v.style == 'fern':
            wide = max(3., .24 * H)
            leaf, _ = _blade(p, az, el0, el1, long, wide, max(1.6, .035 * H), g, teeth=max(3, min(9, int(long / 4))))
        elif v.style == 'grass':
            leaf, _ = _blade(p, az, el0, el1, long, max(2., .06 * H), max(1.4, .03 * H), g)
        elif v.style == 'broad':
            wide = max(4., .3 * H)
            leaf, _ = _blade(p, az, el0 - 6, el1, long * .92, wide, max(1.6, .035 * H), g)
        else:
            stalk = i % 3 == 0
            leaf, tip = _blade(p, az, 89 if stalk else el0, 86 if stalk else el1, long * (1.05 if stalk else .8), max(2., .05 * H) if not stalk else max(1.8, .035 * H), max(1.4, .03 * H) if not stalk else max(1.8, .045 * H), g)
            if stalk:                                            # cattail
                r = max(1.9, .045 * H)
                c, z = (tip[0], tip[1]), tip[2]
                adds.append(ring_solid([circle(.5, z - r * 3.6, 8, c), circle(r, z - r * 2.4, 8, c), circle(r, z + r * .8, 8, c), circle(.5, z + r * 1.8, 8, c)]))
        adds.append(leaf)
    body = fuse(base, adds, 'foglie')
    color = dict(fern='#4f8f3a', grass='#7b9c3a', broad='#3f7d46', reeds='#8a8f3c')[v.style]
    if v.flowers:
        blooms = []
        for i in range(5):
            a = a0 + 1.3 + i * 1.27
            q = base_r * .72
            c = (q * math.cos(a), q * math.sin(a))
            r = max(1.8, .05 * H) * (.8 + .4 * g.random())
            z = mh + r * 1.2 + g.random() * r
            blooms.append(ring_solid([circle(.7, mh - 1.2, 7, c), circle(.7, z - r * .7, 7, c), circle(r, z + r * .3, 7, c), circle(r * .5, z + r * .7, 7, c)]))
        body = fuse(body, blooms, 'fiori')
    return [k.part({'fern': 'Felce', 'grass': 'Erba', 'broad': 'Foglie', 'reeds': 'Canne'}[v.style], single(body, 'Ciuffo'), color)]
