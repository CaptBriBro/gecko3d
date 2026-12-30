"""Rocks, water, bridges and stairs: used by every scenario."""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import Point, box

from ..shapes import beveled, block as brick, cq, joined, peg_tube
from ..solids import circle, fuse, ring_solid, rod, single
from .registry import THIN, check, count, deg, mm, pct, pick, piece, vehicle
from .rock import DARK, ROCK, blob, pile

WATER, FOAM, WOOD, RED, IRON = '#3aa0d8', '#d9f1fb', '#7b5a3a', '#b5342b', '#3c4148'
STONES = [('basalt', 'Basalto scuro'), ('grey', 'Grigia'), ('sand', 'Arenaria'), ('snow', 'Ghiaccio')]
TINT = dict(basalt=DARK, grey='#7d7a78', sand='#b59a6c', snow='#cfe6f2')
tint = lambda **more: pick('stone', 'Pietra', 'basalt', STONES, **more)


def hull(points, z0, z1):
    """Prism on a convex outline."""
    return ring_solid([[(x, y, z) for x, y in points] for z in (z0, z1)])


@piece('rocks', 'Rocce', 'common', 'Mucchio o parete di blocchi: i bordi dello scenario',
       [pick('shape', 'Forma', 'heap', [('heap', 'Mucchio'), ('wall', 'Parete dritta'), ('corner', 'Angolo'), ('arc', 'Parete curva')]),
        mm('width', 'Larghezza', 90, 15, 400), mm('depth', 'Profondità', 45, 10, 300), mm('height', 'Altezza', 50, 5, 220),
        mm('block', 'Grandezza dei blocchi', 11, 5, 40), pct('rough', 'Differenze di altezza', .5), pct('slope', 'Scende verso il davanti', .6), tint()],
       notes=lambda v, k: ['Si stampa in piedi, senza supporti.'],
       steps=lambda v, k: ['Accosta più pezzi per fare il bordo dello scenario: con «Un’altra forma» ognuno è diverso.'])
def rocks(v, k):
    g, w, d = k.rng('rocks'), v.width / 2, v.depth / 2
    if v.shape == 'heap':
        area = blob(w, d, g)
        down = lambda x, y: math.hypot(x / w, y / d) ** 2
    elif v.shape == 'wall':
        area = box(-w, -d, w, d)
        down = lambda x, y: (d - y) / (2 * d)
    elif v.shape == 'corner':
        t = min(v.depth, w * .9)
        area = box(-w, -w, w, w).difference(box(-w - 1, -w - 1, w - t, w - t))
        down = lambda x, y: min(w - x, w - y) / t
    else:
        t, R = min(v.depth, w * .8), w
        area = Point(0, 0).buffer(R, 24).difference(Point(0, 0).buffer(R - t, 24)).intersection(box(-R, 0, R, R))
        down = lambda x, y: (R - math.hypot(x, y)) / t
        area = area.buffer(0)
    h = lambda x, y: v.height * max(.12, (1 - v.slope * min(1., down(x, y))) * (1 - v.rough * .55 * g.random()))
    c = area.representative_point()
    return [k.part('Rocce', pile(area, h, min(v.block, .8 * min(v.width, v.depth)), g, 'Rocce'), TINT[v.stone], pins=[(c.x, c.y)])]


@piece('islet', 'Isolotto', 'common', 'Scoglio con la cima piana, per cristalli, alberi o lanterne',
       [mm('width', 'Larghezza', 60, 20, 300), mm('depth', 'Profondità', 48, 20, 300), mm('height', 'Altezza', 18, 4, 100), mm('top', 'Cima piana, larghezza', 24, 0, 200, zero='nessuna'),
        mm('block', 'Grandezza dei blocchi', 9, 5, 30), tint()])
def islet(v, k):
    g = k.rng('islet')
    top = min(v.top / 2, .42 * min(v.width, v.depth))
    area = blob(v.width / 2, v.depth / 2, g, .3)

    def h(x, y):
        e = math.hypot(x / v.width, y / v.depth) * 2
        return v.height * max(.25, 1.05 - .7 * e * e + .3 * (g.random() - .5))
    body = pile(area, h, v.block, g, 'Isolotto')
    if top > 1:                                                  # a level place cut into the blocks and filled up to it
        from ..solids import cut, cylinder
        body = single(fuse(cut(body, [cylinder(top, v.height, 3 * v.height)]), [ring_solid([circle(top, 0, 14), circle(top, v.height, 14)])]), 'Isolotto')
    return [k.part('Isolotto', body, TINT[v.stone], pins=[(0, 0)])]


@piece('waterfall', 'Cascata', 'common', 'Roccia con il salto e l’acqua trasparente, da illuminare da dietro',
       [mm('width', 'Larghezza dell’acqua', 26, 8, 150), mm('height', 'Altezza del salto', 55, 15, 220), mm('side', 'Roccia ai lati', 20, 8, 80), mm('depth', 'Profondità della roccia', 30, 18, 120),
        mm('sheet', 'Spessore dell’acqua', 1.6, 1.2, 5, .2), check('pool', 'Schiuma ai piedi', True), mm('lamp', 'Canale per la striscia LED', 0, 0, 14, zero='nessuno', hint='Passa dietro l’acqua, dall’alto in basso'), tint()],
       steps=lambda v, k: ['Infila la lastra d’acqua dall’alto, nelle due guide della roccia.'] + (['Incolla la striscia LED nel canale dietro l’acqua prima di infilare la lastra.'] if v.lamp else []) + (['Appoggia la schiuma ai piedi della cascata.'] if v.pool else []),
       notes=lambda v, k: ['Stampa acqua e schiuma in PETG o PLA trasparente, a strati alti: la luce si diffonde meglio.', 'È una cascata finta: la roccia non è a tenuta d’acqua.'])
def waterfall(v, k):
    g = k.rng('waterfall')
    w, t, H = v.width / 2, v.sheet, v.height
    W, D = w + v.side, v.depth
    s = 2.4                                                      # how deep the sheet enters the guides
    face = -D / 2 + 7.                                         # front of the sheet
    from ..solids import cut
    h = lambda x, y: H + 3 + (.32 * H * g.random() + 4 if abs(x) > w + 2 else 0) * (1 if y > face else .45 + .4 * g.random())
    body = pile(box(-W, -D / 2, W, D / 2), h, min(10., v.side * .8), g, 'Cascata')
    e = k.gap
    tools = [brick(-w, w, -D, face + t / 2, -1, 3 * H),                                          # open in front of the water
             brick(-w - s - e, w + s + e, face - e, face + t + e, 2., 3 * H)]                      # the two guides
    if v.lamp:
        tools.append(brick(-min(v.lamp / 2, w - 1), min(v.lamp / 2, w - 1), face, min(face + t + 4.5, D / 2 - 3), 2., 3 * H))
    tools.append(brick(-w, w, -D, D, H + 2.2, 3 * H))                                            # bed of the stream on top
    body = single(cut(body, tools, 'cascata'), 'Cascata: la roccia')
    n = max(6, int(v.width / 2.2)) * 2
    xs = np.linspace(-w - s, w + s, n + 1)
    wave = [min(.9, .5 * t) * (.35 + .65 * g.random()) if i % 2 and abs(x) < w - .6 else 0. for i, x in enumerate(xs)]
    # folds of the falling water only in front, inside the opening
    front = [(x, face - q) for x, q in zip(xs, wave)]
    sheet = ring_solid([[(x, y, z) for x, y in front] + [(w + s, face + t, z), (-w - s, face + t, z)] for z in (2.2, H + 1.4)])
    out = [k.part('Cascata · roccia', body, TINT[v.stone], pins=[(0, D / 4)]), k.part('Cascata · acqua', sheet, WATER, 'scenery_water')]
    if v.pool:
        a = blob(w + 2, 9, g, .8).buffer(0)
        P = np.array(a.simplify(.3).exterior.coords)[:-1]
        P = P if a.exterior.is_ccw else P[::-1]
        y0 = -D / 2 - 9.8
        disc = ring_solid([[(x, y, 0.) for x, y in P], [(x, y, 1.6) for x, y in P]])
        drops = [cq.Solid.makeSphere(r, cq.Vector(x, y, 1.2), angleDegrees1=0, angleDegrees2=90) for x, y, r in ((w * .8 * (2 * g.random() - 1), 5 * (g.random() - .4), 1.6 + 2 * g.random()) for _ in range(int(5 + w / 3)))]
        out.append(k.part('Cascata · schiuma', single(fuse(disc, drops, 'schiuma'), 'Schiuma'), FOAM, 'scenery_water', at=(0, y0, 0)))
    return out


@piece('pool', 'Specchio d’acqua', 'common', 'Lastra trasparente increspata, da illuminare da sotto',
       [mm('width', 'Larghezza', 100, 20, 400), mm('depth', 'Profondità', 70, 20, 400), mm('thickness', 'Spessore', 2, 1.2, 8, .2), pick('shape', 'Forma', 'natural', [('natural', 'Naturale'), ('rect', 'Rettangolare')]), pct('waves', 'Onde', .5)],
       notes=lambda v, k: ['Stampala in materiale trasparente. È acqua finta, non una vasca.'])
def pool(v, k):
    g = k.rng('pool')
    a = blob(v.width / 2, v.depth / 2, g, .7) if v.shape == 'natural' else box(-v.width / 2, -v.depth / 2, v.width / 2, v.depth / 2)
    P = np.array(a.simplify(.3).exterior.coords)[:-1]
    P = P if a.exterior.is_ccw else P[::-1]
    body = cq.Solid.extrudeLinear(cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in P], close=True), [], cq.Vector(0, 0, v.thickness))
    rings = []
    inside = a.buffer(-7)
    for _ in range(int(v.waves * 14)):
        x, y = (2 * g.random(2) - 1) * [v.width / 2, v.depth / 2]
        r = 3 + 3 * g.random()
        if inside.buffer(1 - r / 2).contains(Point(x, y)) and all(math.hypot(x - p, y - q) > r + s + 1.6 for p, q, s in rings):
            rings.append((x, y, r))
    ripple = [cq.Solid.makeTorus(r, .7, cq.Vector(x, y, v.thickness), cq.Vector(0, 0, 1)) for x, y, r in rings]
    return [k.part('Acqua', single(fuse(body, ripple, 'onde'), 'Acqua'), WATER, 'scenery_water')]


@piece('bridge', 'Ponte ad arco', 'common', 'Pietra, legno o rosso giapponese; sotto può passare la pista',
       [pick('style', 'Stile', 'stone', [('stone', 'Pietra'), ('wood', 'Legno'), ('red', 'Rosso giapponese')]), vehicle(), mm('span', 'Luce dell’arco', 50, 12, 300, when={'fits_for': 'none'}),
        mm('clear', 'Altezza sotto l’arco', 24, 6, 280, when={'fits_for': 'none'}), mm('width', 'Larghezza del ponte', 24, 8, 150), pct('camber', 'Schiena d’asino', .5),
        mm('rail', 'Altezza del parapetto', 9, 0, 40, zero='nessuno'), count('posts', 'Colonnine per lato', 5, 2, 12, when={'style': ['stone', 'red', 'wood']})],
       steps=lambda v, k: ['Infila i due parapetti nelle fessure del ponte: una goccia di colla basta.'] if v.rail else ['Appoggia il ponte: è un pezzo solo.'],
       notes=lambda v, k: ['Il ponte si stampa coricato su un fianco: così l’arco non ha bisogno di supporti. I parapetti si stampano distesi.'], seeded=True)
def bridge(v, k):
    g = k.rng('bridge')
    span, clear = k.passage(v.fits_for, v.span, v.clear)
    a, half = span / 2 + (2. if v.fits_for != 'none' else 0.), v.width / 2
    foot = max(6., .16 * span)
    L = a + foot
    rise = min(a, clear * .75)
    wall = clear - rise
    if v.fits_for != 'none':                                    # the corners of the vehicle stay under the arch: a flatter one
        rise = min(a, .45 * clear)
        wall = clear - rise * math.sqrt(1 - (span / 2 / a) ** 2)
    crown = wall + rise + max(3., .07 * span)
    drop = v.camber * min(.55 * crown, .32 * L)
    end = max(4., crown - drop)
    m = 28
    deck = lambda x: end + (crown - end) * math.cos(math.pi / 2 * min(1., abs(x) / L)) ** 1.3
    # side view, counter-clockwise: feet, arch, deck
    under = [(a * math.cos(t), wall + rise * math.sin(t)) for t in np.linspace(math.pi, 0, 25)]
    need = [max(deck(x), z + 2.6) for x, z in under]
    if max(q - deck(x) for q, (x, _) in zip(need, under)) > .01:
        lift = max(q - deck(x) for q, (x, _) in zip(need, under))
        end, crown = end + lift, crown + lift
    over = [(x, deck(x)) for x in np.linspace(L, -L, m + 1)]
    side = [(-L, 0.), (-a, 0.)] + under + [(a, 0.), (L, 0.)] + over
    face = cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(x, -half, z) for x, z in side], close=True))
    body = cq.Solid.extrudeLinear(face, cq.Vector(0, 2 * half, 0))
    color = dict(stone='#8b8378', wood=WOOD, red=RED)[v.style]
    slot, t = 1.6, 1.6
    cuts, out = [], []
    # joints between stones or boards, across the deck
    step = 4.2 if v.style == 'stone' else 3.2
    for x in np.arange(-L + step, L - step / 2, step):
        z = deck(x)
        cuts.append(brick(x - .3, x + .3, -half - 1, half + 1, z - .6, z + 9))
    if v.style == 'stone':                                      # wedges of the arch, engraved on both faces
        for q in np.linspace(.12, math.pi - .12, max(7, int(span / 6))):
            c, s = math.cos(q), math.sin(q)
            A, B = ((a - .5) * c, wall + (rise - .5) * s), ((a + 5) * c, wall + (rise + 5) * s)
            for y in (-half, half):
                d = cq.Vector(B[0] - A[0], 0, B[1] - A[1])
                nx, nz = -.3 * d.z / d.Length, .3 * d.x / d.Length      # across the line, whatever its slope
                ring = [cq.Vector(A[0] + e * nx, y + w, A[1] + e * nz) for e, w in ((-1, -.5), (-1, .5), (1, .5), (1, -.5))]
                cuts.append(cq.Solid.extrudeLinear(cq.Wire.makePolygon(ring, close=True), [], d))
    X = L - 2.5
    if v.rail:
        y = half - 1.4 - t / 2
        deep = 2.2
        for s in (-1, 1):
            low = [(x, deck(x) - deep) for x in np.linspace(-X - k.gap, X + k.gap, m + 1)]
            up = [(x, crown + 20) for x in (X + k.gap, -X - k.gap)]
            cuts.append(cq.Solid.extrudeLinear(cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(x, s * y - t / 2 - k.gap, z) for x, z in low + up], close=True)), cq.Vector(0, t + 2 * k.gap, 0)))
    body = joined(body, (), cuts, 'ponte')
    out.append(k.part('Ponte', body, color, print_frame=[90, 0, 0], pins=[(-a - foot / 2, 0), (a + foot / 2, 0)] if foot >= 9 else ()))
    if v.rail:
        rail = _railing(v, k, deck, X, t, 2.2 - .2)
        for s in (-1, 1):
            out.append(k.part('Ponte · parapetto', rail, WOOD if v.style == 'stone' else color, at=(0, s * y, 0), print_frame=[90, 0, 0]))
    return out


def _railing(v, k, deck, X, t, deep):
    """Flat railing that follows the deck: foot in the slot, posts, hand rail."""
    m, h, bar = 28, v.rail, max(THIN, .16 * v.rail)
    xs = np.linspace(-X, X, m + 1)

    def band(z0, z1):
        low, high = [(x, deck(x) + z0) for x in xs], [(x, deck(x) + z1) for x in xs[::-1]]
        return cq.Solid.extrudeLinear(cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(x, -t / 2, z) for x, z in low + high], close=True)), cq.Vector(0, t, 0))
    adds = [band(h - bar, h)] + ([band(h * .5 - bar / 2, h * .5 + bar / 2)] if h > 8 else [])
    wide = max(1.4, .2 * h)
    for i in range(v.posts):
        x = -X + wide / 2 + (2 * X - wide) * i / (v.posts - 1)
        top = deck(x) + h + (.2 * h if v.style != 'wood' else 0)
        adds.append(brick(x - wide / 2, x + wide / 2, -t / 2, t / 2, deck(x) - .4, top))
    return joined(band(-deep, 1.), adds, what='parapetto')


@piece('stairs', 'Scalinata', 'common', 'Gradini di pietra, dritti o consumati',
       [mm('width', 'Larghezza', 26, 8, 200), mm('height', 'Altezza', 24, 4, 200), count('steps', 'Gradini', 7, 2, 40), pct('slope', 'Ripidezza', .5), mm('side', 'Muretti ai lati', 4, 0, 30, zero='nessuno'), pct('wear', 'Pietra consumata', .4), tint()])
def stairs(v, k):
    g = k.rng('stairs')
    r = v.height / v.steps
    tread = max(1.6, r * (1.7 - 1.1 * v.slope))
    D, w = tread * v.steps, v.width / 2
    solids = []
    for i in range(v.steps):
        j = .25 * tread * v.wear * g.random()
        solids.append(beveled(-w + .3 * v.wear * g.random(), w - .3 * v.wear * g.random(), -D / 2 + i * tread + j, D / 2, 0, (i + 1) * r - .12 * r * v.wear * g.random(), min(.5, .2 * r)))
    if v.side:
        for s in (-1, 1):
            x0, x1 = sorted((s * (w - .4), s * (w + v.side)))
            solids.append(ring_solid([[(x, -D / 2 - 1, 0), (x, D / 2, 0), (x, D / 2, v.height + 2 + .3 * r), (x, D / 2 - tread, v.height + 2 + .3 * r), (x, -D / 2 - 1, r + 2)] for x in (x0, x1)]))
    return [k.part('Scalinata', single(fuse(solids[-1], solids[:-1], 'scalinata'), 'Scalinata'), TINT[v.stone], pins=[(0, D / 2 - max(4.5, D / 4))] if D > 18 and v.width > 9 and v.height > 8 else ())]


@piece('base', 'Base con i fori', 'common', 'Piastra per fissare i pezzi con le spine; più basi si uniscono con le chiavi',
       [mm('width', 'Larghezza', 160, 40, 400, 20), mm('depth', 'Profondità', 160, 40, 400, 20), mm('thickness', 'Spessore', 8, 7, 20, .5), mm('grid', 'Distanza tra i fori', 20, 10, 60, 5), pick('look', 'Superficie', 'rock', [('rock', 'Roccia'), ('flat', 'Liscia')]), tint()],
       steps=lambda v, k: ['Nei pezzi scegli «Con i fori per le spine»: ogni spina entra a metà nel pezzo e a metà nella base.', 'Accosta due basi e infila una chiave a farfalla da sotto, a cavallo della giunzione.'])
def base(v, k):
    from ..solids import cut
    from .registry import PIN_DEEP, PIN_R, PIN_ROOM
    g = k.rng('base')
    w, d, t = v.width / 2, v.depth / 2, v.thickness
    body = brick(-w, w, -d, d, 0, t)
    r = PIN_R + k.fits.get('press')
    nx, ny = int((v.width - 12) // v.grid), int((v.depth - 12) // v.grid)
    spots = [((i - nx / 2) * v.grid, (j - ny / 2) * v.grid) for i in range(nx + 1) for j in range(ny + 1)]
    tools = [ring_solid([circle(r, t - PIN_DEEP - PIN_ROOM, 16, q, outside=True), circle(r, t + 1, 16, q, outside=True)]) for q in spots]
    if v.look == 'rock':                                        # shallow cracks that go round the holes
        for _ in range(int(v.width * v.depth / 900)):
            x, y, a = (2 * g.random() - 1) * w, (2 * g.random() - 1) * d, g.random() * math.pi
            for _ in range(3):
                n = 5 + 7 * g.random()
                x1, y1 = x + n * math.cos(a), y + n * math.sin(a)
                line = [(x, y), (x1, y1)]
                if all(math.hypot(px - qx, py - qy) > r + 1.6 for px, py in line + [((x + x1) / 2, (y + y1) / 2)] for qx, qy in spots) and abs(x1) < w and abs(y1) < d:
                    c, s = .35 * math.cos(a + math.pi / 2), .35 * math.sin(a + math.pi / 2)
                    tools.append(hull([(x - c, y - s), (x1 - c, y1 - s), (x1 + c, y1 + s), (x + c, y + s)], t - .5, t + 1))
                x, y, a = x1, y1, a + (g.random() - .5) * 1.6
    keys = [(s * w, 0, 0) for s in (-1, 1)] + [(0, s * d, 90) for s in (-1, 1)]
    e = k.gap
    for x, y, a in keys:
        tools.append(_key(2.2 + e, e).rotate((0, 0, 0), (0, 0, 1), a).translate(cq.Vector(x, y, 0)))
    out = [k.part('Base', single(cut(body, tools, 'base'), 'Base'), TINT[v.stone])]
    out.append(k.part('Base · chiave', _key(2., 0.), IRON, at=(0, -d - 12, 0)))
    return out


def _key(h, e):
    """Butterfly key lying on z = 0, across the seam x = 0; ``e`` = extra on each side."""
    L, a, b = 8. + e, 2. + e, 4.6 + e
    left = hull([(-L, -b), (.01, -a), (.01, a), (-L, b)], -1 if e else 0, h)
    right = hull([(-.01, -a), (L, -b), (L, b), (-.01, a)], -1 if e else 0, h)
    return single(fuse(left, [right], 'chiave'), 'Chiave')
