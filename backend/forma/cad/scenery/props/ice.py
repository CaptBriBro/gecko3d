"""Ice zone: peaks with snow, arch, icicles, floes and frozen rocks."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box

from ..shapes import cq
from ..solids import circle, common, cut, fuse, ring_solid, single
from .common import TINT, tint
from .crystals import bunch
from .japan import boulder, xz
from .registry import count, mm, pct, pick, piece, vehicle
from .rock import blob

SNOW, ICE, DEEP = '#f4f8fb', '#a9dcf5', '#6fa9cf'
ICE_STONE = [('ice', 'Ghiaccio azzurro'), ('grey', 'Roccia grigia'), ('basalt', 'Roccia scura')]
ICE_TINT = dict(ice=DEEP, grey=TINT['grey'], basalt=TINT['basalt'])
ice_tint = lambda default='grey', **more: pick('stone', 'Colore della roccia', default, ICE_STONE, **more)


def ccw(poly, simplify=.2):
    P = np.array(poly.simplify(simplify).exterior.coords)[:-1]
    return [tuple(map(float, q)) for q in (P if Polygon(P).exterior.is_ccw else P[::-1])]


def spike(x, y, z, r, length, g, tip=.65, n=7, lean=0.):
    """Icicle pointing up from (x, y, z): it prints upside down with the bar it hangs from."""
    ph = g.random() * 6.28
    w = [.85 + .3 * g.random() for _ in range(n)]
    dx, dy = lean * (g.random() - .5), lean * (g.random() - .5)
    ring = lambda q, f, rough=True: [(x + dx * f + q * (w[i] if rough else 1) * math.cos(ph + 2 * math.pi * i / n),
                                      y + dy * f + q * (w[i] if rough else 1) * math.sin(ph + 2 * math.pi * i / n), z + length * f) for i in range(n)]
    mid = max(tip, .62 * r)
    return ring_solid([ring(r, 0), ring(mid * 1.06, .28), ring(mid * .72, .4), ring(max(tip, .42 * r), .68), ring(tip, 1, False)] if r > 1.6 else [ring(r, 0), ring(tip, 1, False)])


# ---------------------------------------------------------------- peak
def _peak(cx, cy, R, H, g, n=15, layers=9):
    """Sharp faceted mountain: ridges that keep their angle from the foot to the top."""
    ridge = [1 + (.3 * g.random() + .08 if i % 3 == 0 else -.22 * g.random()) for i in range(n)]
    lean = (R * .16 * (g.random() - .5), R * .16 * (g.random() - .5))
    rings = []
    for j in range(layers):
        f = j / (layers - 1)
        z = H * f
        shrink = max(.07, (1 - f) ** 1.08)
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            r = R * shrink * ridge[i] * (1 + (.24 * (g.random() - .5) if 0 < j < layers - 1 else 0))
            ring.append((cx + lean[0] * f + r * math.cos(a), cy + lean[1] * f + r * math.sin(a), z + (H / layers * .5 * (g.random() - .5) if 0 < j < layers - 1 else 0)))
        rings.append(ring)
    return ring_solid(rings), lean


def _snow_tool(cx, cy, zc, R, H, g, jag, n=30):
    """Everything above the snow line; the line has long tongues that run down."""
    far = 2 * R
    low = []
    for i in range(n):
        a = 2 * math.pi * i / n
        z = zc + jag * ((-1) ** i) * (.4 + g.random()) - (jag * 1.3 if i % 6 == 0 else 0)
        low.append((cx + far * math.cos(a), cy + far * math.sin(a), max(1., z)))
    centre = [(cx + .05 * math.cos(2 * math.pi * i / n), cy + .05 * math.sin(2 * math.pi * i / n), zc + jag * .6) for i in range(n)]
    top = [(x, y, H * 2) for x, y, _ in low]
    return ring_solid([centre, low, top])


@piece('icepeak', 'Cima innevata', 'ice', 'Montagna aguzza con il cappuccio di neve',
       [mm('width', 'Larghezza', 90, 30, 250), mm('height', 'Altezza', 90, 25, 220), count('peaks', 'Punte', 3, 1, 5),
        pct('snow', 'Quanta neve', .45), pick('join', 'Neve', 'cap', [('cap', 'Cappuccio separato, a incastro'), ('jagged', 'Bordo frastagliato, due colori'), ('none', 'Senza neve')]), ice_tint()],
       steps=lambda v, k: {'cap': ['Appoggia il cappuccio di neve sul perno quadrato in cima alla montagna.'], 'jagged': ['Montagna e neve combaciano: incolla la neve, oppure stampale insieme in due colori.'], 'none': ['Appoggia la montagna al suo posto.']}[v.join],
       notes=lambda v, k: ['Si stampa in piedi.'] + (['⚠ La neve frastagliata poggia su una superficie a punta: stampala insieme alla montagna in due colori, oppure da sola con i supporti.'] if v.join == 'jagged' else []))
def icepeak(v, k):
    g = k.rng('icepeak')
    R, H = v.width / 2 * .86, v.height
    body, lean = _peak(0, 0, R, H, g)
    others = []
    for i in range(v.peaks - 1):
        a = g.random() * .6 + 2 * math.pi * i / max(1, v.peaks - 1)
        f = .38 + .2 * g.random()
        others.append(_peak(R * .74 * math.cos(a), R * .74 * math.sin(a), R * (.46 + .12 * g.random()), H * (f + .12), g, n=11, layers=6)[0])
    body = single(fuse(body, others, 'montagna'), 'Montagna') if others else body
    zc = H * (1 - .25 - .35 * v.snow)
    pins = [(-R * .35, 0), (R * .35, 0)] if R > 16 and H > 30 else ()
    col = ICE_TINT[v.stone]
    if v.join == 'none' or v.snow <= 0:
        return [k.part('Montagna', body, col, pins=pins)]
    if v.join == 'jagged':
        tool = _snow_tool(lean[0] * zc / H, lean[1] * zc / H, zc, R, H, g, .07 * H)
        cap = common(body, tool, 'neve')
        rest = cut(body, [tool], 'montagna')
        caps = sorted(cap.Solids(), key=lambda s: -s.Volume())
        if len(caps) > 1:                                        # small crumbs of snow stay with the mountain
            rest = fuse(rest, caps[1:], 'montagna')
        return [k.part('Montagna', single(rest, 'Montagna'), col, pins=pins), k.part('Montagna · neve', single(caps[0], 'Neve'), SNOW)]
    big = 3 * R
    above = cq.Solid.makeBox(2 * big, 2 * big, 2 * H, cq.Vector(-big, -big, zc))
    top = common(body, above, 'cappuccio')
    tops = sorted(top.Solids(), key=lambda s: -s.Volume())
    rest = cut(body, [above], 'montagna')
    if len(tops) > 1:
        rest = fuse(rest, tops[1:], 'montagna')
    cap, rest = tops[0], single(rest, 'Montagna')
    cx, cy = lean[0] * zc / H, lean[1] * zc / H
    here = R * (1 - zc / H) ** 1.08                              # radius of the mountain at the cut
    a, h = .42 * here, min(.3 * (H - zc), .7 * here, 14.)
    e = k.gap
    if a >= 2 and h >= 2:
        peg = ring_solid([[(cx + s * q, cy + t * q, z) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for q, z in ((a / 2, zc - .5), (a / 2, zc + h - .6), (a / 2 - .5, zc + h))])
        rest = single(fuse(rest, [peg], 'perno'), 'Montagna')
        cap = single(cut(cap, [cq.Solid.makeBox(a + 2 * e, a + 2 * e, h + e + 1, cq.Vector(cx - a / 2 - e, cy - a / 2 - e, zc - 1))], 'sede del perno'), 'Neve')
    return [k.part('Montagna', rest, col, pins=pins), k.part('Montagna · neve', cap, SNOW)]


# ---------------------------------------------------------------- arch
@piece('icearch', 'Arco di ghiaccio', 'ice', 'Blocchi gelati con i ghiaccioli; la pista ci passa sotto',
       [vehicle(), mm('width', 'Passaggio, larghezza', 60, 16, 220, when={'fits_for': 'none'}), mm('height', 'Passaggio, altezza', 60, 16, 280, when={'fits_for': 'none'}),
        mm('thick', 'Spessore', 18, 10, 60), mm('rim', 'Larghezza del ghiaccio', 16, 8, 60), mm('icicle', 'Ghiaccioli, lunghezza', 10, 0, 40, zero='nessuno'), pick('snow', 'Neve sopra', 'yes', [('yes', 'Sì'), ('no', 'No')])],
       steps=lambda v, k: ['Metti l’arco in piedi a cavallo della pista.'] + (['Appoggia la neve in cima: segue la forma dell’arco.'] if v.snow == 'yes' else []),
       notes=lambda v, k: ['Stampa arco e neve coricati sulla schiena: nessun supporto.', 'In materiale trasparente azzurro si illumina bene da sotto.'])
def icearch(v, k):
    g = k.rng('icearch')
    W, H = k.passage(v.fits_for, v.width, v.height)
    a, T, rim = W / 2, v.thick, v.rim
    spring = max(.45 * H, H - .9 * a) if v.fits_for == 'none' else H
    ic = v.icicle
    rise = max(a * .75, ic + 3.)
    crown = spring + rise
    # inner outline: straight sides, then an elliptic vault that starts at the clear height of the vehicles
    qs = np.linspace(0, math.pi, 25)
    inner = [(a * math.cos(q), spring + rise * math.sin(q)) for q in qs]           # right to left
    n = max(9, int((math.pi * (a + rim) + 2 * spring) / 11))
    right = [(a + rim * (1 + .35 * g.random()), 0.)]
    out = []
    for i in range(n + 1):
        t = i / n
        q = math.pi * (1 - t)
        bump = rim * (.85 + .55 * g.random() * (i % 2) + .25 * g.random())
        z = spring * min(1., math.sin(math.pi * t) * 2.2 + .35)
        out.append(((a + bump) * math.cos(q), z + (rise + bump) * math.sin(q)))
    outline = [(-a - rim * 1.25, 0.), (-a, 0.)] + inner[::-1] + [(a, 0.), (a + rim * 1.25, 0.)] + out[::-1]
    face = Polygon(outline).buffer(0)
    body = xz(ccw(face, .1), -T / 2, T / 2)
    adds = []
    # icicles hang from the vault and stay above the clear height
    if ic:
        x = -a * .8
        while x <= a * .8:
            zv = spring + rise * math.sqrt(max(0., 1 - (x / a) ** 2))
            r = 1.8 + 1.4 * g.random()
            low = max(H + .3 if v.fits_for != 'none' else spring + .3, zv - ic * (.4 + .6 * g.random()))
            if zv - low > 2.5:
                adds.append(xz([(x - r, zv + 1.4), (x - .6, low), (x + .6, low), (x + r, zv + 1.4)], -T / 2, -T / 2 + max(2.4, .3 * T)))
            x += 2 * r + 1. + 2.5 * g.random()
    # raised blocks of ice on the front
    ring = face.difference(Polygon(inner + [(-a, -1), (a, -1)]).buffer(1.2))
    step = max(7., .7 * rim)
    for xi in np.arange(-a - rim, a + rim, step):
        for zi in np.arange(step * .5, crown + rim, step * .85):
            p = Point(xi + step * .4 * g.random(), zi + step * .3 * g.random())
            r = step * (.34 + .16 * g.random())
            q = [(p.x + r * (.8 + .4 * g.random()) * math.cos(t), p.y + r * (.7 + .4 * g.random()) * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]]
            if ring.buffer(-.8).contains(Polygon(q)):
                d = 1.2 + 2.6 * g.random()
                adds.append(ring_solid([[(x, -T / 2 + .3, z) for x, z in q], [(p.x + (x - p.x) * .62, -T / 2 - d, p.y + (z - p.y) * .62) for x, z in q]]))
    body = single(fuse(body, adds, 'arco'), 'Arco di ghiaccio')
    pins = []
    if k.peg and rim >= 9 and T >= 10:
        pins = [(-a - rim / 2, 0), (a + rim / 2, 0)]
    parts = [k.part('Arco di ghiaccio', body, ICE, 'scenery_glass', print_frame=[-90, 0, 0], pins=pins)]
    if v.snow == 'yes':
        # what the arch would cover if pushed up: snow on every slope that faces the sky
        solid = Polygon(ccw(face, .1))
        th = max(2.5, .2 * rim)
        band = affinity.translate(solid, 0, th).difference(solid).intersection(box(-a - 3 * rim, spring + .45 * rise, a + 3 * rim, crown + 4 * rim))
        band = max(getattr(band, 'geoms', [band]), key=lambda q: q.area)
        parts.append(k.part('Arco · neve', single(xz(ccw(band, 0), -T / 2, T / 2), 'Neve'), SNOW, print_frame=[-90, 0, 0]))
    return parts


# ---------------------------------------------------------------- icicles
@piece('icicles', 'Ghiaccioli', 'ice', 'Fila da appendere a un bordo',
       [mm('width', 'Lunghezza della fila', 90, 20, 250), mm('length', 'Ghiacciolo più lungo', 28, 6, 90), pct('dense', 'Quanto fitti', .6), mm('edge', 'Spessore del bordo da agganciare', 0, 0, 30, .5, zero='da incollare'),
        mm('depth', 'Profondità della mensola', 8, 5, 30), pct('wild', 'Irregolarità', .6)],
       steps=lambda v, k: ['Infila la fila sul bordo: la graffa lo stringe.'] if v.edge else ['Incolla la mensola sotto il bordo dell’arco, della roccia o del tetto.'],
       notes=lambda v, k: ['Si stampa capovolta, con la mensola sul piatto e le punte in alto: nessun supporto.', 'In materiale trasparente, un LED dietro la fa brillare.'])
def icicles(v, k):
    g = k.rng('icicles')
    w, D, L = v.width / 2, v.depth, v.length
    bar = 3.
    z = L
    top = ccw(Polygon([(x, -D / 2 - v.wild * 1.6 * g.random() * (i % 2)) for i, x in enumerate(np.linspace(-w, w, max(6, int(v.width / 6)) + 1))] + [(w, D / 2), (-w, D / 2)]), 0)
    body = ring_solid([[(x, y, q) for x, y in top] for q in (z, z + bar)])
    adds = []
    step = 8.5 - 4. * v.dense
    x = -w + 3.
    rows = 0
    while x <= w - 3.:
        swell = .55 + .45 * math.sin(x * .09 + g.random())
        ln = L * max(.18, min(1., (1 - v.wild * g.random()) * (swell if v.wild > .2 else 1)))
        r = min(D * .36, step * .55, 1.3 + .07 * ln) * (.8 + .4 * g.random())
        y = -D / 2 + r + .4 + (D - 2 * r - 1) * .5 * g.random() * v.wild
        if abs(x) < w - r - .2:
            adds.append(spike(x, y, z + .4, r, -ln - .4, g, lean=ln * .06 * v.wild))
        if D > 9 and rows % 2:
            s = ln * (.25 + .3 * g.random())
            adds.append(spike(x + step * .4, D / 2 - r - .6, z + .4, r * .8, -s - .4, g))
        rows += 1
        x += step * (.75 + .5 * g.random())
    if v.edge:                                                   # a clip: two jaws above the bar, open towards +Y
        e = v.edge + k.gap * 2
        adds.append(cq.Solid.makeBox(2 * w - 4, 2., e + 2. + .4, cq.Vector(-w + 2, -D / 2 + .6, z + bar - .4)))
        adds.append(cq.Solid.makeBox(2 * w - 4, D - .6, 2., cq.Vector(-w + 2, -D / 2 + .6, z + bar + e)))
    body = single(fuse(body, adds, 'ghiaccioli'), 'Ghiaccioli')
    low = body.BoundingBox().zmin
    body = body.translate(cq.Vector(0, 0, -low))
    return [k.part('Ghiaccioli', body, ICE, 'scenery_glass', print_frame=[180, 0, 0])]


# ---------------------------------------------------------------- floes
@piece('floes', 'Lastroni di ghiaccio', 'ice', 'Lastre galleggianti, lisce o con la neve',
       [mm('width', 'Zona, larghezza', 110, 40, 300), mm('depth', 'Zona, profondità', 80, 30, 250), count('count', 'Lastroni', 6, 1, 14), mm('thick', 'Spessore', 4, 2, 14, .5),
        pick('top', 'Sopra', 'snow', [('snow', 'Mucchietti di neve'), ('cracks', 'Crepe'), ('flat', 'Lisci')])],
       steps=lambda v, k: ['Appoggia i lastroni sull’acqua finta, a caso.'],
       notes=lambda v, k: ['In materiale trasparente azzurro; con la luce sotto brillano sui bordi.'])
def floes(v, k):
    g = k.rng('floes')
    w, d, t = v.width / 2, v.depth / 2, v.thick
    n = v.count
    cols = max(1, round(math.sqrt(n * v.width / v.depth)))
    rows = math.ceil(n / cols)
    cw, ch = v.width / cols, v.depth / rows
    if min(cw, ch) < 9:
        raise ValueError('Lastroni: la zona è troppo piccola per così tanti, allargala o mettine meno.')
    spots = [(i, j) for j in range(rows) for i in range(cols)]
    g.shuffle(spots)
    out = []
    for m, (i, j) in enumerate(spots[:n]):
        cx, cy = -w + (i + .5) * cw, -d + (j + .5) * ch
        rx, ry = cw / 2 * (.72 + .22 * g.random()), ch / 2 * (.72 + .22 * g.random())
        k_ = int(g.integers(5, 9))
        a0 = g.random() * 6.28
        P = [(rx * (.75 + .25 * g.random()) * math.cos(a0 + 2 * math.pi * q / k_), ry * (.75 + .25 * g.random()) * math.sin(a0 + 2 * math.pi * q / k_)) for q in range(k_)]
        b = min(1.2, t * .3)
        small = 1 - 2 * b / min(rx, ry)
        body = ring_solid([[(x, y, 0) for x, y in P], [(x, y, t - b) for x, y in P], [(x * small, y * small, t) for x, y in P]])
        r = min(rx, ry)
        if v.top == 'snow' and m % 3 != 2:
            s = boulder(r * .42, min(r * .3, 7.) + 1, g)
            body = fuse(body, [s.translate(cq.Vector(r * .2 * (g.random() - .5), r * .2 * (g.random() - .5), t - .3))], 'neve')
        elif v.top == 'cracks':
            tools = []
            a = g.random() * 6.28
            for q in range(3):
                an = a + q * 2.1 + g.random()
                e = (r * .72 * math.cos(an), r * .72 * math.sin(an))
                px, py = -.5 * math.sin(an), .5 * math.cos(an)
                tools.append(ring_solid([[(x, y, z) for x, y in ((-px, -py), (e[0], e[1]), (px, py))] for z in (t - .7, t + 1)]))
            body = cut(body, tools, 'crepe')
        out.append(k.part(f'Lastrone {m + 1}', single(body, 'Lastrone'), ICE if m % 4 else '#cdeefa', 'scenery_glass', at=(cx, cy, 0)))
    return out


# ---------------------------------------------------------------- frozen rocks
@piece('frozen', 'Rocce ghiacciate', 'ice', 'Rocce con la neve sopra o punte di ghiaccio',
       [mm('width', 'Larghezza', 70, 30, 250), mm('depth', 'Profondità', 55, 25, 200), mm('height', 'Altezza', 30, 10, 140), mm('block', 'Grandezza dei blocchi', 11, 6, 35),
        pick('top', 'Sopra', 'snow', [('snow', 'Cumulo di neve'), ('shards', 'Punte di ghiaccio'), ('both', 'Neve e punte'), ('none', 'Niente')]), ice_tint('basalt')],
       steps=lambda v, k: {'snow': ['Infila il cumulo di neve nel foro in cima.'], 'shards': ['Infila le punte di ghiaccio nel foro in cima.'], 'both': ['Infila le punte nel foro in cima, poi calza la neve intorno.'], 'none': ['Appoggia le rocce al loro posto.']}[v.top],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti.'] + (['Punte in materiale trasparente azzurro.'] if v.top in ('shards', 'both') else []))
def frozen(v, k):
    from .rock import pile
    g = k.rng('frozen')
    w, d, H = v.width / 2, v.depth / 2, v.height
    area = blob(w, d, g, .35)
    top = min(w, d) * .55                                        # radius of the level place on top
    h = lambda x, y: H * max(.3, 1.2 - .8 * (math.hypot(x / w, y / d)) ** 1.4 + .35 * (g.random() - .5))
    body = pile(area, h, max(min(v.block, .7 * min(v.width, v.depth)), math.sqrt(v.width * v.depth / 70)), g, 'Rocce ghiacciate')
    pins = [(-w * .45, 0), (w * .45, 0)] if H > 8 and w > 14 else ()
    if v.top == 'none':
        return [k.part('Rocce ghiacciate', body, ICE_TINT[v.stone], pins=pins)]
    zt = H * .8
    big = cq.Solid.makeCylinder(top, 3 * H, cq.Vector(0, 0, zt))
    body = fuse(cut(body, [big], 'cima'), [ring_solid([circle(top + .4, 0, 17), circle(top + .4, zt, 17)])], 'cima')
    e, deep, plug = k.gap, min(4., .25 * zt), max(2.6, top * .42)
    body = single(cut(body, [cq.Solid.makeCylinder(plug + e, deep + 2, cq.Vector(0, 0, zt - deep))], 'foro in cima'), 'Rocce ghiacciate')
    out = [k.part('Rocce ghiacciate', body, ICE_TINT[v.stone], pins=pins)]
    foot = cq.Solid.makeCylinder(plug, deep + .5, cq.Vector(0, 0, zt - deep))
    if v.top in ('shards', 'both'):
        r = max(1.6, plug * .42)
        ice = [q.translate(cq.Vector(0, 0, zt - .4)) for q in bunch(9, max(8., .8 * H), r, 30 if v.top == 'shards' else 10, g, plug + .6)]
        base = cq.Solid.makeCylinder(plug + .6, 1.2, cq.Vector(0, 0, zt))
        shards = single(fuse(foot, [base] + ice, 'punte'), 'Punte')
        out.append(k.part('Rocce · punte di ghiaccio', shards, ICE, 'scenery_glass'))
    if v.top in ('snow', 'both'):
        P = ccw(blob(top * 1.15, top * 1.1, g, .7, 22), .1)
        th = max(2.4, .14 * H)
        mound = ring_solid([[(x, y, zt) for x, y in P], [(x, y, zt + th * .55) for x, y in P], [(x * .66, y * .66, zt + th) for x, y in P]])
        lumps = [boulder(top * (.28 + .14 * g.random()), th, g).translate(cq.Vector(top * .45 * math.cos(a), top * .45 * math.sin(a), zt + th * .55)) for a in (g.random() * 6, g.random() * 6, g.random() * 6)]
        inside = cq.Solid.makeCylinder(top - e, 4 * H, cq.Vector(0, 0, zt - 1))
        mound = common(fuse(mound, lumps, 'neve'), inside, 'neve')
        if v.top == 'snow':
            mound = fuse(mound, [foot], 'neve')
        else:
            low = common(shards, cq.Solid.makeBox(4 * top, 4 * top, 2.2 * th, cq.Vector(-2 * top, -2 * top, zt)), 'punte')
            reach = max(math.hypot(q.X, q.Y) for q in low.Vertices()) + e + .2
            if reach > top - 2:
                raise ValueError('Rocce ghiacciate: punte e neve insieme non ci stanno, allarga le rocce o abbassale.')
            mound = cut(mound, [cq.Solid.makeCylinder(reach, 4 * H, cq.Vector(0, 0, zt - 1))], 'neve')
        out.append(k.part('Rocce · neve', single(mound, 'Neve'), SNOW))
    return out
