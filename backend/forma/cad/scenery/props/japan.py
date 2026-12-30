"""Japanese village: torii, pagoda, house, stone lantern, fence and zen garden.

``roof``, ``pyramid_tiles`` and ``boulder`` are also used by the other themes written with these."""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import Polygon

from ...castle.services import LED_BODY
from ..shapes import beveled, block as brick, cq, flat_ring, revolve
from ..solids import cut, fuse, ring_solid, single
from .registry import PIN_DEEP, PIN_ROOM, check, count, light, mm, pct, pick, piece, vehicle

RED, BLACK, PAPER, SAND = '#c0392b', '#2b2b30', '#ffe7ad', '#d9cda9'
STONE, PALE, WOOD, TILE, GREEN = '#8b8378', '#b9b2a4', '#8a5f38', '#3f4652', '#3f6f5a'
ROOFS = [('tile', 'Tegole scure'), ('red', 'Rosso'), ('green', 'Verde antico')]
ROOF_TINT = dict(tile=TILE, red='#a8352c', green=GREEN)
WALL = 1.6


# ---------------------------------------------------------------- shared bodies
def xz(points, y0, y1):
    """Prism along Y from a closed (x, z) outline."""
    return ring_solid([[(x, y, z) for x, z in points] for y in (y0, y1)])


def yz(points, x0, x1):
    """Prism along X from a closed (y, z) outline."""
    return ring_solid([[(x, y, z) for y, z in points] for x in (x0, x1)])


def rect(hx, hy):
    return [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]


def ngon(r, n):
    """Corners of a regular polygon with its flats at ``r``, one in front."""
    return [(x, y) for x, y, _ in flat_ring(r, 0, n)]


def diamond(r, z, c=(0., 0.)):
    return [(c[0] + r, z), (c[0], z + r), (c[0] - r, z), (c[0], z - r)]


def roof(inner, eave, top, rise, lip=1.4, up=0., rib=.6, per=10, what='tetto'):
    """Curved tiled roof on the corners ``inner`` (flat underside), ``eave`` and ``top`` (lists of (x, y)).

    It prints standing: the underside climbs at 45 degrees or more. ``up`` = how much the corners curl up.
    Returns (solid, total height)."""
    n, per = len(inner), per + per % 2
    out = max(_to_edge(q, inner) for q in eave)
    loops = []
    for Q in (inner, eave, eave, None, top):
        pts = []
        for i in range(n):
            for j in range(per):
                s = j / per
                c = abs(2 * s - 1) ** 3
                at = lambda P: np.array(P[i]) * (1 - s) + np.array(P[(i + 1) % n]) * s
                pts.append((at(Q) if Q is not None else (at(eave) + at(top)) / 2, c, j % 2))
        loops.append(pts)
    o, H = out, out + lip + rise
    rings = [[(p[0], p[1], 0.) for p, c, odd in loops[0]],
             [(p[0] * (1 + .06 * c * (up > 0)), p[1] * (1 + .06 * c * (up > 0)), o + up * c) for p, c, odd in loops[1]],
             [(p[0] * (1 + .06 * c * (up > 0)), p[1] * (1 + .06 * c * (up > 0)), o + up * c + lip + rib * odd + (.8 * rib if c > .99 else 0)) for p, c, odd in loops[2]],
             [(p[0], p[1], o + lip + .3 * rise + .35 * up * c + rib * odd + (1.6 * rib if c > .99 else 0)) for p, c, odd in loops[3]],
             [(p[0], p[1], H) for p, c, odd in loops[4]]]
    return single(ring_solid(rings), what), H


def _to_edge(q, poly):
    """Distance of a point outside a convex polygon from its edge lines."""
    best = 0.
    for i in range(len(poly)):
        a, b = np.array(poly[i]), np.array(poly[(i + 1) % len(poly)])
        e = (b - a) / np.linalg.norm(b - a)
        best = max(best, float(np.dot(np.array(q) - a, (e[1], -e[0]))))
    return best


def boulder(r, h, g, n=9, plug=0., plug_r=0.):
    """Rounded stone on z = 0, optionally with a round plug under it."""
    w = [(.82 + .36 * g.random()) for _ in range(n)]
    ph = g.random() * 6.28
    ring = lambda f, z: [(f * r * w[i] * math.cos(ph + 2 * math.pi * i / n), f * r * w[i] * math.sin(ph + 2 * math.pi * i / n), z) for i in range(n)]
    s = ring_solid([ring(.86, 0), ring(1, .4 * h), ring(.74, .8 * h), ring(.32, h)])
    if plug:
        s = single(fuse(s, [cq.Solid.makeCylinder(plug_r, plug + .3, cq.Vector(0, 0, -plug))], 'sasso'), 'Sasso')
    return s


# ---------------------------------------------------------------- torii
def _torii(v, k):
    W, H = k.passage(v.fits_for, v.width, v.height)
    g = k.gap
    d = max(6., .085 * H)
    br = max(6.2, .85 * d) if v.bases else .5 * d
    X = W / 2 + br
    nh, nt = max(4., .7 * d), max(2.4, .4 * d)
    top = H + 2 * g + nh + max(4., d)
    a, L = .46 * d, max(2.5, .5 * d)
    return SimpleNamespaceLike(W=W, H=H, g=g, d=d, br=br, X=X, nh=nh, nt=nt, top=top, a=a, L=L, kd=max(1.15 * d, a + 3.4), kh=max(L + g + 1.4, .8 * d))


class SimpleNamespaceLike:
    def __init__(self, **kw):
        self.__dict__.update(kw)


@piece('torii', 'Torii', 'japan', 'Portale rosso a incastro; la pista o il canale ci passano sotto',
       [vehicle(), mm('width', 'Passaggio, larghezza', 60, 20, 250, when={'fits_for': 'none'}), mm('height', 'Passaggio, altezza', 70, 30, 280, when={'fits_for': 'none'}),
        pick('style', 'Stile', 'myojin', [('myojin', 'Curvo (myojin)'), ('shinmei', 'Dritto (shinmei)')]), pick('color', 'Colore', 'red', [('red', 'Rosso'), ('stone', 'Pietra'), ('wood', 'Legno')]),
        check('plaque', 'Targa al centro', True), check('bases', 'Pietre alla base', True)],
       steps=lambda v, k: (['Metti i due pilastri nelle pietre di base.'] if v.bases else []) + ['Infila la traversa nelle fessure dei due pilastri.', 'Calza l’architrave sui due perni quadrati in cima ai pilastri.'] + (['Incolla la copertura nera sopra l’architrave.'] if v.style == 'myojin' else []),
       notes=lambda v, k: ['Pilastri in piedi; architrave, copertura e traversa distesi su un fianco: nessun supporto.'], seeded=False)
def torii(v, k):
    s = _torii(v, k)
    g, d, X, H, top = s.g, s.d, s.X, s.H, s.top
    color = dict(red=RED, stone=STONE, wood=WOOD)[v.color]
    pin = k.peg
    bh = max(3., .55 * d, 9. if pin else 0.)
    floor = bh - max(1.8, .4 * d) if not pin else PIN_DEEP + PIN_ROOM + 1.2
    bh = max(bh, floor + 2.)
    z0 = floor if v.bases else 0.
    c = min(.8, .08 * d)
    post = revolve([(0, z0), (d / 2 - c, z0), (d / 2, z0 + c), (d / 2, top - c), (d / 2 - c, top), (0, top)])
    post = fuse(post, [brick(-s.a / 2, s.a / 2, -s.a / 2, s.a / 2, top - .6, top + s.L)], 'pilastro del torii')
    post = single(cut(post, [brick(-d, d, -s.nt / 2 - g, s.nt / 2 + g, H, H + s.nh + 2 * g)], 'fessura del pilastro'), 'Pilastro del torii')
    out = []
    for x in (-X, X):
        out.append(k.part('Torii · pilastro', post, color, at=(x, 0, 0), pins=[(0, 0)] if not v.bases and d >= 9 else ()))
    if v.bases:
        stone = ring_solid([flat_ring(s.br, 0, 8), flat_ring(s.br, .55 * bh, 8), flat_ring(max(d / 2 + g + 1.3, .78 * s.br), bh, 8)])
        stone = single(cut(stone, [cq.Solid.makeCylinder(d / 2 + g, bh, cq.Vector(0, 0, floor))], 'pietra di base'), 'Pietra di base')
        for x in (-X, X):
            out.append(k.part('Torii · pietra di base', stone, '#6d6a66', at=(x, 0, 0), pins=[(0, 0)] if s.br >= 6 else ()))
    curved = v.style == 'myojin'
    ext = X + d / 2 + (.9 * d if curved else .35 * d)
    nuki = beveled(-ext, ext, -s.nt / 2, s.nt / 2, H + g, H + g + s.nh, min(.6, .2 * s.nt))
    out.append(k.part('Torii · traversa', nuki, color, print_frame=[90, 0, 0]))
    Xe = X + (2.3 if curved else 1.5) * d
    lift = 1.0 * d if curved else 0.
    start = X + .8 * d
    xs = sorted(set(np.linspace(-Xe, Xe, 33).tolist() + [-start, start]))
    low = lambda x: top + lift * max(0., min(1., (abs(x) - start) / (Xe - start))) ** 2
    high = lambda x: top + s.kh + lift * 1.35 * (abs(x) / Xe) ** 4
    lean = .25 * s.kh if curved else 0.
    under = [(x, low(x)) for x in xs]
    over = [(x + lean * (1 if x == xs[-1] else -1 if x == xs[0] else 0), high(x)) for x in xs[::-1]]
    beam = xz(under + over, -s.kd / 2, s.kd / 2)
    if v.plaque:
        pw, pd = min(.95 * d, X - d), max(2.4, .5 * s.kd)
        z = H + 2 * g + s.nh
        board = brick(-pw, pw, -s.kd / 2, -s.kd / 2 + pd, z, top + .6)
        rim = min(1.4, .2 * pw)
        if top - z - 2 * rim > 1.5:
            frame = cut(brick(-pw + rim, pw - rim, -s.kd / 2 - 1, -s.kd / 2 + .7, z + rim, top - rim * .4),
                        [brick(-pw + rim + .9, pw - rim - .9, -s.kd / 2 - 2, -s.kd / 2 + 2, z + rim + .9, top - rim * .4 - .9)], 'cornice')
            board = cut(board, [frame], 'targa')
        beam = fuse(beam, [board], 'architrave e targa')
    e = s.a / 2 + g
    beam = single(cut(beam, [brick(x - e, x + e, -e, e, top - 1, top + s.L + g) for x in (-X, X)], 'sedi dell’architrave'), 'Architrave')
    out.append(k.part('Torii · architrave', beam, color, print_frame=[90, 0, 0]))
    if curved:
        t = max(1.8, .32 * d)
        ex = Xe + lean
        cap = [(x + lean * (1 if x == xs[-1] else -1 if x == xs[0] else 0), high(x)) for x in xs]
        upper = [(x * (1 + .03 * (abs(x) / ex)), z + t + .5 * t * (abs(x) / ex) ** 4) for x, z in cap[::-1]]
        out.append(k.part('Torii · copertura', single(xz(cap + upper, -s.kd / 2 - .8, s.kd / 2 + .8), 'Copertura'), BLACK, print_frame=[90, 0, 0]))
    return out


# ---------------------------------------------------------------- pagoda
def _pagoda_levels(v):
    f = 1 - .16 * v.shrink
    return [(v.width * f ** i, max(10., v.height * (.96 - .02 * v.shrink) ** i)) for i in range(v.storeys)]


def led_seat(shape, led, top, e, wires=True):
    """Through hole for a LED pushed in from below, with room for its rim and a groove for the wires (towards +Y)."""
    d, long, rim = LED_BODY[led]
    tools = [cq.Solid.makeCylinder(d / 2 + e, top + 2, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(rim / 2 + e, max(2.4, top - 2.) + .5, cq.Vector(0, 0, -.5))]
    if wires:
        tools.append(brick(-1.5, 1.5, 0, 500, -1, 2.3))
    return cut(shape, tools, 'posto del LED')


@piece('pagoda', 'Pagoda', 'japan', 'Piani impilati con tetti curvi, finestre illuminate',
       [count('storeys', 'Piani', 3, 1, 7), mm('width', 'Larghezza del piano terra', 30, 16, 110), mm('height', 'Altezza di un piano', 20, 12, 55), pct('eaves', 'Sporgenza dei tetti', .5),
        pct('curve', 'Punte all’insù', .6), pct('shrink', 'Si restringe salendo', .5), pick('windows', 'Finestre', 'lattice', [('lattice', 'Fessure'), ('door', 'Porta ad arco'), ('moon', 'Rombo')]),
        pick('roofs', 'Tetti', 'red', ROOFS), pick('walls', 'Pareti', 'cream', [('cream', 'Chiare'), ('red', 'Rosse'), ('wood', 'Legno')]), light('5')],
       steps=lambda v, k: (['Infila il LED da sotto nel basamento: i fili escono dalla scanalatura.'] if v.led != '0' else []) + ['Per ogni piano: metti la parete nell’incavo, calaci dentro il vetro e chiudi con il tetto.', 'Il tetto del piano sotto fa da pavimento al piano sopra: la luce sale dai fori.', 'In cima infila la guglia.'],
       notes=lambda v, k: ['Stampa i vetri in materiale trasparente o bianco sottile.', 'Tetti e pareti si stampano in piedi, senza supporti.'], seeded=False)
def pagoda(v, k):
    g = k.gap
    levels = _pagoda_levels(v)
    wall = dict(cream='#e8dcc2', red=RED, wood=WOOD)[v.walls]
    led = int(v.led)
    rd, ph = 1.5, 7.
    B0 = levels[0][0]
    over = lambda B: max(3.5, B * (.14 + .22 * v.eaves))
    side = B0 / 2 + .75 * over(B0) + 1.5
    base = fuse(beveled(-side, side, -side, side, 0, .55 * ph, .8), [beveled(-side + 2, side - 2, -side + 2, side - 2, .3 * ph, ph, .6)], 'basamento')
    base = cut(base, [brick(-B0 / 2 - g, B0 / 2 + g, -B0 / 2 - g, B0 / 2 + g, ph - rd, ph + 2)], 'incavo del basamento')
    if led:
        base = led_seat(base, led, ph, g)
    out = [k.part('Pagoda · basamento', single(base, 'Basamento della pagoda'), STONE, pins=[(-.62 * side, 0), (.62 * side, 0)] if side > 11 else ())]
    z = ph - rd                                                  # foot of the walls
    for i, (B, h) in enumerate(levels):
        half = B / 2
        body = brick(-half, half, -half, half, z, z + h)
        inner = half - WALL - .4
        tools = [brick(-inner, inner, -inner, inner, z - 1, z + h + 1)]
        post = max(1.5, .11 * B)
        lo, hi = z + rd + 1.2, z + h - rd - 1.2                  # what stays visible
        free = half - post
        for turn in (0, 90, 180, 270):
            face = lambda s: s.rotate((0, 0, 0), (0, 0, 1), turn) if turn else s
            tools.append(face(brick(-free, free, -half - 1, -half + .4, lo, hi)))          # panel between the corner posts
            holes = []
            if v.windows == 'lattice':
                n = max(2, min(5, int(2 * free / 4.5)))
                w = min(4.5, 2 * free / n - 1.4)
                for j in range(n):
                    x = -free + (j + .5) * 2 * free / n
                    holes.append([(x - w / 2, lo + 1), (x + w / 2, lo + 1), (x + w / 2, hi - 1 - w / 2), (x, hi - 1), (x - w / 2, hi - 1 - w / 2)])
            elif v.windows == 'door':
                w = min(free - .8, .34 * (hi - lo))
                holes.append([(-w, lo - .4), (w, lo - .4), (w, max(lo + 1, hi - 1 - w)), (0, max(lo + 1, hi - 1 - w) + w), (-w, max(lo + 1, hi - 1 - w))])
            else:
                r = min(free - .8, (hi - lo) / 2 - .6)
                holes.append(diamond(r, (lo + hi) / 2))
            tools += [face(xz(p, -half - 1, -inner + .6)) for p in holes]
        body = single(cut(body, tools, 'finestre'), 'Pareti della pagoda')
        out.append(k.part(f'Pagoda · pareti {i + 1}', body, wall))
        o, t = inner - g, inner - g - 1.2
        glass = single(cut(brick(-o, o, -o, o, z, z + h), [brick(-t, t, -t, t, z - 1, z + h + 1)], 'vetro'), 'Vetro')
        out.append(k.part(f'Pagoda · vetro {i + 1}', glass, PAPER, 'scenery_glass'))
        zr = z + h - rd
        last = i == len(levels) - 1
        Bn = levels[i + 1][0] if not last else max(5., .34 * B)
        b0, E, p = half + g + 1.4, half + over(B), Bn / 2 + g + 1.4
        rise = max(rd + 1.6, .42 * (E - p))
        body, Hr = roof(rect(b0, b0), rect(E, E), rect(p, p), rise, up=v.curve * .5 * over(B), per=max(6, min(20, int(E / 2.2))))
        tools = [brick(-half - g, half + g, -half - g, half + g, -1, rd)]
        if last:
            peg = max(1.6, .09 * B)
            tools.append(cq.Solid.makeCylinder(peg + g, 4, cq.Vector(0, 0, Hr - 3)))
        else:
            nxt = Bn / 2
            tools.append(brick(-nxt - g, nxt + g, -nxt - g, nxt + g, Hr - rd, Hr + 3))
            h_in = max(2., min(inner, nxt - WALL - .4) - g - 1.2)
            tools.append(brick(-h_in, h_in, -h_in, h_in, -1, Hr + 3))
        out.append(k.part(f'Pagoda · tetto {i + 1}', single(cut(body, tools, 'tetto della pagoda'), 'Tetto'), ROOF_TINT[v.roofs], at=(0, 0, zr)))
        z = zr + Hr - (0 if last else rd)
    peg = max(1.6, .09 * levels[-1][0])
    tall = max(10., .75 * levels[-1][0])
    r = max(2.2, 1.35 * peg)
    prof = [(0, -2.6), (peg, -2.6), (peg, 0), (r, 0), (r, .08 * tall)]
    for j in range(4):
        zj = (.14 + .15 * j) * tall
        q = r * (1 - .14 * j)
        prof += [(.55 * q, zj), (q, zj + .06 * tall), (.55 * q, zj + .12 * tall)]
    prof += [(.7, .78 * tall), (1.5, .86 * tall), (.6, tall), (0, tall)]
    out.append(k.part('Pagoda · guglia', revolve(prof), '#d9a93a', at=(0, 0, z)))
    return out


# ---------------------------------------------------------------- house
def _lattice(body, holes, y0, y1, turn):
    """Thin bars of a paper window, inside its opening."""
    bars = []
    for x0, x1, z0, z1 in holes:
        n = max(1, int((x1 - x0) / 4.5))
        for j in range(1, n + 1):
            x = x0 + j * (x1 - x0) / (n + 1)
            bars.append(brick(x - .6, x + .6, y0, y1, z0 - .3, z1 + .3))
        m = max(1, int((z1 - z0) / 7))
        for j in range(1, m + 1):
            z = z0 + j * (z1 - z0) / (m + 1)
            bars.append(brick(x0 - .3, x1 + .3, y0 + .1, y1 - .1, z - .6, z + .6))
    bars = [b.rotate((0, 0, 0), (0, 0, 1), turn) if turn else b for b in bars]
    return fuse(body, bars, 'grata') if bars else body


@piece('jhouse', 'Casetta giapponese', 'japan', 'Carta illuminata, tetto curvo di tegole che si solleva',
       [mm('width', 'Larghezza', 60, 32, 180), mm('depth', 'Profondità', 44, 26, 140), mm('height', 'Altezza delle pareti', 28, 18, 80),
        pick('style', 'Tetto', 'hip', [('hip', 'A quattro falde'), ('gable', 'A due falde'), ('tower', 'A punta, ripido')]), pct('eaves', 'Sporgenza del tetto', .5), pct('curve', 'Punte all’insù', .6),
        pick('windows', 'Finestre', 'shoji', [('shoji', 'Carta a quadretti'), ('open', 'Aperte'), ('round', 'Tonde sui lati')]), pick('roofs', 'Tegole', 'tile', ROOFS), light('5')],
       steps=lambda v, k: (['Infila il LED da sotto nel pavimento: i fili escono dalla scanalatura dietro.'] if v.led != '0' else []) + ['Metti le pareti nell’incavo del pavimento e calaci dentro la carta.', 'Appoggia il tetto: si solleva quando vuoi.'],
       notes=lambda v, k: ['Stampa la carta in materiale bianco o trasparente.', 'Tutto in piedi, senza supporti.'], seeded=False)
def house(v, k):
    g = k.gap
    w, d, h = v.width / 2, v.depth / 2, v.height
    led = int(v.led)
    rd, ph = 1.5, 7.
    deck = max(3.5, .09 * v.width)
    base = beveled(-w - deck, w + deck, -d - deck, d + deck, 0, ph, .7)
    tools = [brick(-w - g, w + g, -d - g, d + g, ph - rd, ph + 2)]
    for x in np.arange(-w - deck + 4, w + deck - 2, 4.):          # boards of the deck
        tools += [brick(x - .3, x + .3, s * (d + g + 1.2) - (0 if s > 0 else deck), s * (d + g + 1.2) + (deck if s > 0 else 0), ph - .5, ph + 1) for s in (-1, 1)]
    base = cut(base, tools, 'pavimento')
    if led:
        base = led_seat(base, led, ph, g)
    out = [k.part('Casa · pavimento', single(base, 'Pavimento'), WOOD, pins=[(-w * .65, 0), (w * .65, 0)])]
    z = ph - rd
    body = brick(-w, w, -d, d, z, z + h)
    tools = [brick(-w + 2, w - 2, -d + 2, d - 2, z - 1, z + h + 1)]
    lo, hi = z + rd + 1.6, z + h - rd - 2.2
    grids = []                                                   # (turn, holes)
    for turn, half, dist in ((0, w, d), (90, d, w), (180, w, d), (270, d, w)):
        face = lambda s: s.rotate((0, 0, 0), (0, 0, 1), turn) if turn else s
        free = half - 3.
        n = max(1, int(2 * free / 17))
        step = 2 * free / n
        holes = []
        for j in range(n):
            x = -free + (j + .5) * step
            wd = min(14., step - 2.4)
            door = turn == 0 and j == n // 2
            x0, x1, z0, z1 = x - wd / 2, x + wd / 2, z + rd + .2 if door else lo + .2 * (hi - lo), hi
            if v.windows == 'round' and turn in (90, 270):
                r = min(wd / 2, (hi - lo) / 2)
                q = [(x + r * math.cos(a), (lo + hi) / 2 + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
                tools.append(face(xz(q, -dist - 1, -dist + 3)))
                continue
            tools.append(face(brick(x0, x1, -dist - 1, -dist + 3, z0, z1)))
            holes.append((x0, x1, z0, z1))
        if v.windows != 'open':
            grids.append((turn, holes, dist))
        # beam under the roof and posts in relief
        tools += [face(brick(-half + 2.4, half - 2.4, -dist - 1, -dist + .4, hi + 1, z + h - rd - .8))]
    body = cut(body, tools, 'finestre della casa')
    for turn, holes, dist in grids:
        body = _lattice(body, holes, -dist + .5, -dist + 1.7, turn)
    out.append(k.part('Casa · pareti', single(body, 'Pareti'), '#e6d8b8'))
    ox, oy = w - 2 - g, d - 2 - g
    glass = cut(brick(-ox, ox, -oy, oy, z, z + h), [brick(-ox + 1.2, ox - 1.2, -oy + 1.2, oy - 1.2, z - 1, z + h + 1)], 'carta')
    out.append(k.part('Casa · carta', single(glass, 'Carta'), PAPER, 'scenery_glass'))
    zr = z + h - rd
    over = max(4., (.09 + .12 * v.eaves) * min(v.width, v.depth) + 1)
    ix, iy, ex, ey = w + g + 1.4, d + g + 1.4, w + over, d + over
    up = v.curve * .55 * over
    steep = 1.1 if v.style == 'tower' else .65
    if v.style == 'gable':
        top, H = _gable(ix, iy, ex, ey, ey * steep, up)
    else:
        tx, ty = (max(1.4, ex - ey * .9), 1.4) if v.style == 'hip' else (1.6, 1.6)
        rise = max(rd + 2., steep * min(ex, ey) * (1.15 if v.style == 'tower' else .9))
        top, H = roof(rect(ix, iy), rect(ex, ey), rect(tx, ty), rise, up=up, per=max(8, min(24, int(max(ex, ey) / 2.4))))
        if v.style == 'hip':
            ridge = xz([(-tx - .8, H - .9), (tx + .8, H - .9), (tx + 2.2, H + 2.6), (tx, H + 1.8), (-tx, H + 1.8), (-tx - 2.2, H + 2.6)], -1.7, 1.7)
        else:
            ridge = revolve([(0, H - .8), (2.4, H - .8), (2.4, H + 1), (1.1, H + 2), (2, H + 3.2), (.6, H + 5.5), (0, H + 5.5)])
        top = fuse(top, [ridge], 'colmo')
    top = single(cut(top, [brick(-w - g, w + g, -d - g, d + g, -1, rd)], 'tetto della casa'), 'Tetto della casa')
    out.append(k.part('Casa · tetto', top, ROOF_TINT[v.roofs], at=(0, 0, zr)))
    return out


def _gable(ix, iy, ex, ey, rise, up, rib=.6):
    """Two curved slopes along X; the ends curl up, so the underside never lies flat."""
    o = ey - iy
    n = max(8, int(2 * ex / 1.8))
    n += n % 2
    xs = sorted(set(np.linspace(-ex, ex, n + 1).round(3).tolist()) | {-ix, ix})
    rings, H = [], o + 1.4 + rise
    for i, x in enumerate(xs):
        zb = max(0., abs(x) - ix)
        ez = o + up * (abs(x) / ex) ** 3 + zb
        r = rib * (i % 2)
        mid = o + 1.4 + .3 * rise + .4 * up * (abs(x) / ex) ** 3 + .5 * zb + r
        ridge = H + .5 * up * (abs(x) / ex) ** 4 + r
        rings.append([(x, y, z) for y, z in ((-iy, zb), (iy, zb), (ey, ez), (ey, ez + 1.4 + r), (ey * .5, mid), (1.2, ridge), (1.2, ridge + 1.6), (-1.2, ridge + 1.6), (-1.2, ridge), (-ey * .5, mid), (-ey, ez + 1.4 + r), (-ey, ez))])
    return single(ring_solid(rings), 'Tetto'), H


# ---------------------------------------------------------------- stone lantern
def _arches(half, z0, top, r):
    """Pointed openings through a square foot, both ways: four legs."""
    hole = [(-half, z0 - 1), (half, z0 - 1), (half, max(z0, top - half)), (0, top), (-half, max(z0, top - half))]
    a = xz(hole, -r - 2, r + 2)
    return [a, a.rotate((0, 0, 0), (0, 0, 1), 90)]


@piece('toro', 'Lanterna di pietra', 'japan', 'Con la luce dentro: tre forme classiche',
       [pick('style', 'Forma', 'kasuga', [('kasuga', 'Alta sul palo (kasuga)'), ('yukimi', 'Bassa con le gambe (yukimi)'), ('oribe', 'Quadrata (oribe)')]),
        mm('height', 'Altezza', 55, 32, 180), pick('window', 'Aperture', 'arch', [('arch', 'Ad arco'), ('round', 'Tonde'), ('bars', 'A fessure')]), pick('stone', 'Pietra', 'grey', [('grey', 'Grigia'), ('dark', 'Scura'), ('pale', 'Chiara')]), light('3')],
       steps=lambda v, k: (['Fai scendere i fili nel foro del piede e appoggia il LED nella sede in cima al piano.'] if v.led != '0' else []) + ['Metti il vetro sul piano, poi la camera di pietra che lo circonda.', 'Appoggia il tetto.'],
       notes=lambda v, k: ['Il vetro in materiale trasparente; il resto in piedi, senza supporti.'], seeded=False)
def toro(v, k):
    g, H = k.gap, v.height
    col = dict(grey=STONE, dark='#55545a', pale=PALE)[v.stone]
    led = int(v.led)
    n = 4 if v.style == 'oribe' else 6
    low = v.style == 'yukimi'
    Rf = max(6.6 if led == 3 else 7.4 if led else 6., (.15 if low else .125) * H)    # fire chamber, to the flats
    Rp = Rf + max(1.8, .03 * H)
    fh = max(9. if led else 7., .22 * H)
    zp = (.34 if low else .52) * H                               # top of the platform
    pt = max(4.2, .09 * H)
    bore = 1.7 if led else 0.
    zlow = zp - pt
    plat = ring_solid([flat_ring(max(Rp - pt * .9, 2.), zlow, n), flat_ring(Rp, zlow + pt * .65, n), flat_ring(Rp, zp, n)])
    if low:
        R = max(Rp * 1.2, .22 * H)
        leg = ring_solid([flat_ring(R, 0, 4), flat_ring(R * .84, .5 * zlow, 4), flat_ring(Rp - pt * .9, zlow + .3, 4)])
        leg = cut(leg, _arches(R * .66, 0, zlow - 2.4, R), 'gambe')
        if led:
            leg = fuse(leg, [cq.Solid.makeCylinder(3.2, zlow - 1.6, cq.Vector(0, 0, 1.6))], 'colonnina dei fili')
            leg = fuse(leg, [brick(-R * .9, R * .9, -1.8, 1.8, 0, 1.8)], 'traversa dei fili')
        foot = fuse(leg, [plat], 'piede')
    else:
        pr = max(3.4 if led else 2.6, (.075 if v.style == 'kasuga' else .085) * H)
        fz = .1 * H
        foot = ring_solid([flat_ring(Rp * 1.12, 0, n), flat_ring(Rp * 1.12, .55 * fz, n), flat_ring(pr * 1.5, fz, n), flat_ring(pr * 1.15, fz + .06 * H, n)])
        post = revolve([(0, fz - .5), (pr, fz - .5), (pr, .26 * H), (pr * 1.25, .27 * H), (pr * 1.25, .3 * H), (pr, .31 * H), (pr, zlow + .5), (0, zlow + .5)])
        foot = fuse(foot, [post, plat], 'piede')
    sock = 1.2
    ring = lambda r, z0, z1: ring_solid([flat_ring(r, z0, n), flat_ring(r, z1, n)])
    tools = [ring(Rf + g, zp - sock, zp + 2)]
    if led:
        d, long, rim = LED_BODY[led]
        tools += [cq.Solid.makeCylinder(bore, zp + 2, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(rim / 2 + g, 2.4, cq.Vector(0, 0, zp - sock - 1.8)), brick(-1.4, 1.4, 0, 3 * H, -1, 1.8)]
    foot = single(cut(foot, tools, 'piede della lanterna'), 'Piede della lanterna')
    out = [k.part('Lanterna · piede', foot, col, pins=[] if not low and Rp * 1.12 < 9 else [(0, -.62 * (Rp if not low else R * .9))] if not led and not low else [])]
    zb = zp - sock
    Hf = fh + sock
    room = ring(Rf, zb, zb + Hf)
    inner = Rf - WALL
    tools = [ring(inner, zb - 1, zb + Hf + 1)]
    chord = 2 * Rf * math.tan(math.pi / n)
    zc, rw = zp + fh / 2, min(chord / 2 - 1.3, fh / 2 - 1.3)
    for i in range(n):
        turn = lambda s: s.rotate((0, 0, 0), (0, 0, 1), 360 * i / n)
        if v.window == 'round':
            q = [(rw * math.cos(a), zc + rw * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
            shapes = [q]
        elif v.window == 'bars':
            w = rw * .34
            shapes = [[(x - w, zc - rw), (x + w, zc - rw), (x + w, zc + rw - w), (x, zc + rw), (x - w, zc + rw - w)] for x in (-.55 * rw, .55 * rw)]
        else:
            shapes = [[(-rw * .8, zc - rw), (rw * .8, zc - rw), (rw * .8, zc + rw - rw * .8), (0, zc + rw), (-rw * .8, zc + rw - rw * .8)]]
        tools += [turn(xz(q, -Rf - 2, -inner + .8)) for q in shapes]
    room = single(cut(room, tools, 'aperture'), 'Camera della lanterna')
    out.append(k.part('Lanterna · camera', room, col))
    glass = single(cut(ring(inner - g, zb, zb + Hf), [ring(inner - g - 1.2, zb - 1, zb + Hf + 1)], 'vetro'), 'Vetro')
    out.append(k.part('Lanterna · vetro', glass, PAPER, 'scenery_glass'))
    zr = zp + fh - 1.2                                           # the roof caps the chamber
    b0 = Rf + g + 1.3
    E = max(b0 + 3., (.3 if low else .23) * H)
    top, Hr = roof(ngon(b0, n), ngon(E, n), ngon(max(2., .14 * E), n), max(3., (.13 if low else .17) * H), lip=max(1.2, .025 * H), up=.22 * (E - b0) + .6, rib=.001, per=6)
    s = max(1.8, .045 * H)
    knob = revolve([(0, Hr - .6), (s * .8, Hr - .6), (s * .6, Hr + .5 * s), (s * 1.15, Hr + 1.3 * s), (s * .9, Hr + 2.1 * s), (.6, Hr + 3. * s), (0, Hr + 3. * s)])
    top = single(cut(fuse(top, [knob], 'pomo'), [ring(Rf + g, -1, 1.2)], 'tetto'), 'Tetto della lanterna')
    out.append(k.part('Lanterna · tetto', top, col, at=(0, 0, zr)))
    return out


# ---------------------------------------------------------------- fence
@piece('jfence', 'Staccionata giapponese', 'japan', 'Moduli che si agganciano uno nell’altro',
       [pick('style', 'Stile', 'bamboo', [('bamboo', 'Bambù legato'), ('picket', 'Assi a punta'), ('wall', 'Muretto con tegole')]), count('modules', 'Moduli', 2, 1, 8), mm('length', 'Lunghezza di un modulo', 55, 26, 180), mm('height', 'Altezza', 22, 10, 80)],
       steps=lambda v, k: ['Cala ogni modulo dall’alto sulla linguetta di quello accanto.'], notes=lambda v, k: ['Si stampa in piedi, senza supporti.'], seeded=False)
def fence(v, k):
    g = k.gap
    L, h = v.length / 2, v.height
    pw = 6.
    ht = .72 * h
    plan = [(L - .3, -.8), (L + .5, -.8), (L + 2., -1.3), (L + 2., 1.3), (L + .5, .8), (L - .3, .8)]
    male = ring_solid([[(x, y, z) for x, y in plan] for z in (0., ht)])
    # the socket is the tongue of the module before, one clearance away, grown by one clearance
    here = Polygon([(x - 2 * L - g, y) for x, y in plan]).buffer(g, join_style=2)
    female = ring_solid([[(x, y, z) for x, y in list(here.exterior.coords)[:-1]] for z in (-1., ht + g)])
    posts = [beveled(x, x + pw, -pw / 2, pw / 2, 0, h, .7) for x in (-L, L - pw)]
    caps = [ring_solid([[(x + pw / 2 + a * s, b * s, z) for a, b in rect(1, 1)] for s, z in ((pw / 2 - .6, h - .4), (.6, h + 2.4))]) for x in (-L, L - pw)]
    adds = [posts[1]] + caps + [male, brick(-L + pw - .4, L - pw + .4, -2.2, 2.2, 0, 1.6)]
    a, b = -L + pw - .5, L - pw + .5
    if v.style == 'bamboo':
        r = max(1.1, min(2., .06 * h))
        n = max(2, int((b - a) / max(2 * r + 2.6, 5.)))
        for i in range(n):
            x = a + (i + .5) * (b - a) / n
            top = .9 * h - (.06 * h if i % 2 else 0)
            adds.append(ring_solid([circ(r, 0, (x, 0)), circ(r, top - .6, (x, 0)), circ(.6 * r, top, (x, 0))]))
            for z in (.45 * top, .8 * top):                      # knots
                adds.append(ring_solid([circ(r, z - .9, (x, 0)), circ(r + .35, z - .2, (x, 0)), circ(r + .35, z + .2, (x, 0)), circ(r, z + .9, (x, 0))]))
        adds += [brick(a, b, -.8, .8, z - 1, z + 1) for z in (.32 * h, .68 * h)]
    elif v.style == 'picket':
        n = max(1, int((b - a) / 5.4))
        step = (b - a) / n
        w = min(3.6, step - 1.4)
        for i in range(n):
            x = a + (i + .5) * step
            adds.append(xz([(x - w / 2, 0), (x + w / 2, 0), (x + w / 2, .86 * h - w / 2), (x, .86 * h), (x - w / 2, .86 * h - w / 2)], -1.1, 1.1))
        adds += [brick(a, b, -.7, .7, z - 1.1, z + 1.1) for z in (.28 * h, .62 * h)]
    else:
        adds.append(brick(a, b, -1.7, 1.7, 0, .84 * h))
        n = max(6, int(2 * L / 2.2))
        n += n % 2
        rings = []
        for i, x in enumerate(np.linspace(-L + .02, L - .02, n + 1)):
            r = .6 * (i % 2)
            rings.append([(x, y, z) for y, z in ((-1.7, .8 * h - 1.2), (1.7, .8 * h - 1.2), (4.4, .8 * h + 1.5), (4.4, .8 * h + 2.8 + r), (0, h + 2. + r), (-4.4, .8 * h + 2.8 + r), (-4.4, .8 * h + 1.5))])
        adds.append(ring_solid(rings))
    body = fuse(posts[0], adds, 'staccionata')
    if v.style == 'wall':                                        # little windows in the wall, pointed on top
        n = max(1, int((b - a) / 16))
        holes = []
        for i in range(n):
            x, r = a + (i + .5) * (b - a) / n, min(.2 * h, .28 * (b - a) / n)
            holes.append(xz(diamond(r, .4 * h, (x, 0)), -6, 6))
        body = cut(body, holes, 'finestrelle')
    body = single(cut(body, [female], 'sede della linguetta'), 'Staccionata')
    pitch = v.length + g
    x0 = -(v.modules - 1) * pitch / 2
    return [k.part(f'Staccionata · modulo {i + 1}' if v.modules > 1 else 'Staccionata', body, WOOD if v.style != 'wall' else '#d8c7a4', at=(x0 + i * pitch, 0, 0)) for i in range(v.modules)]


def circ(r, z, c, n=10):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


# ---------------------------------------------------------------- zen garden
def _groove(line, T, w=1., deep=1.2):
    """V cut that follows a line of (x, y) on a surface at height T."""
    rings = []
    for i, (x, y) in enumerate(line):
        a, b = line[max(0, i - 1)], line[min(len(line) - 1, i + 1)]
        t = np.array([b[0] - a[0], b[1] - a[1]])
        t /= np.linalg.norm(t)
        s = np.array([-t[1], t[0]])
        p = np.array([x, y])
        rings.append([(*(p + s * w * 1.4), T + .4), (*p, T - deep), (*(p - s * w * 1.4), T + .4)])
    return ring_solid(rings)


@piece('zen', 'Giardino zen', 'japan', 'Sabbia rastrellata con i sassi, in una cornice di legno',
       [mm('width', 'Larghezza', 90, 40, 220), mm('depth', 'Profondità', 65, 35, 180), count('stones', 'Sassi', 3, 0, 7),
        pick('rake', 'Rastrellata', 'lines', [('lines', 'Righe dritte'), ('waves', 'Onde')]), count('rings', 'Cerchi intorno ai sassi', 2, 0, 3), check('frame', 'Cornice di legno', True)],
       steps=lambda v, k: (['Metti la sabbia dentro la cornice.'] if v.frame else []) + (['Ogni sasso ha un perno: va nel suo foro.'] if v.stones else []),
       notes=lambda v, k: ['Stampa la sabbia con strati bassi: le righe vengono meglio.'])
def zen(v, k):
    g = k.rng('zen')
    w, d, T = v.width / 2, v.depth / 2, 3.6
    m = min(v.width, v.depth)
    for crowd in (1., .78, .6):                                  # in a small garden the circles may cross
        stones, gs = [], k.rng('zen', 'stones')
        for _ in range(500):
            if len(stones) >= v.stones:
                break
            r = max(2.6, m * (.045 + .045 * gs.random()) * crowd)
            R = r * 1.3 + 3. * v.rings + .5
            x, y = (2 * gs.random() - 1) * max(0., w - R - 1.5), (2 * gs.random() - 1) * max(0., d - R - 1.5)
            if R < min(w, d) - 1 and all(math.hypot(x - a, y - b) > max((R + S + .8) * crowd ** 2, 1.2 * (r + q) + 2) for a, b, q, S in stones):
                stones.append((x, y, r, R))
        if len(stones) >= v.stones:
            break
    else:
        raise ValueError(f'Giardino zen: ci stanno solo {len(stones)} sassi; allarga il giardino o togli cerchi.')
    tools = []
    y = -d + 2.4
    amp = 1.6 if v.rake == 'waves' else 0.
    pitch = max(3.6, (2 * d - 4.8) / 28)
    step = (2 * w - 3.6) / max(2, int((2 * w - 3.6) / 4.5))
    while y <= d - 2.4:
        if amp:
            runs, run = [], []
            for x in np.arange(-w + 1.8, w - 1.8 + .01, step):
                q = (float(x), float(y + amp * math.sin(x * .28)))
                if abs(q[1]) < d - 1.6 and all(math.hypot(q[0] - a, q[1] - b) > R + 1.2 for a, b, _, R in stones):
                    run.append(q)
                else:
                    runs.append(run)
                    run = []
            runs.append(run)
        else:                                                    # straight rows: only their ends, the circles taken out
            row = [(-w + 1.8, w - 1.8)]
            for a, b, _, R in stones:
                if abs(y - b) < R + 1.2:
                    half = math.sqrt((R + 1.2) ** 2 - (y - b) ** 2)
                    row = [(p, q) for x0, x1 in row for p, q in ((x0, min(x1, a - half)), (max(x0, a + half), x1)) if q - p > 4]
            runs = [[(x0, y), (x1, y)] for x0, x1 in row]
        tools += [_groove(run, T) for run in runs if len(run) > (2 if amp else 1)]
        y += pitch
    for x, y, r, R in stones:
        for i in range(v.rings):
            q = r * 1.3 + 3. * i + 1.6
            tools.append(revolve([(q - 1.1, T + .4), (q, T - .9), (q + 1.1, T + .4)]).translate(cq.Vector(x, y, 0)))
        tools.append(cq.Solid.makeCylinder(r * .5 + k.gap, 3, cq.Vector(x, y, T - 1.8)))
    sand = single(cut(brick(-w, w, -d, d, 0, T), tools, 'rastrellata'), 'Sabbia')
    out = [k.part('Giardino · sabbia', sand, SAND)]
    for i, (x, y, r, R) in enumerate(stones):
        s = boulder(r, r * (.9 + .8 * g.random()), g, plug=1.6, plug_r=r * .5)
        out.append(k.part(f'Giardino · sasso {i + 1}', s, '#57565c', at=(x, y, T)))
    if v.frame:
        e = k.gap
        fr = cut(beveled(-w - e - 2.6, w + e + 2.6, -d - e - 2.6, d + e + 2.6, 0, T + 1.8, .7), [brick(-w - e, w + e, -d - e, d + e, -1, T + 5)], 'cornice')
        out.append(k.part('Giardino · cornice', single(fr, 'Cornice'), WOOD))
    return out
