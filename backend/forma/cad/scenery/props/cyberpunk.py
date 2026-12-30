"""Cyberpunk city: stacking skyscrapers, neon signs, screens, antennas, walkways and street machines.

Signs are made of three parts: a dark box, a coloured translucent plate whose invented symbols fill the openings of the
front, and a lid at the back that carries the LED strip.
"""
from __future__ import annotations

import math

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..furniture import LED_BODY
from ..shapes import block as brick, cq, peg_tube, turned
from ..solids import circle, cut, fuse, ring_solid, rod, single
from .registry import check, count, light, mm, pct, pick, piece, vehicle
from .steampunk import disc, side, slab, truss

SHELL, TRIM, METAL = '#2b2d42', '#4a4e69', '#8d99ae'
GLOWS = [('cyan', 'Ciano'), ('magenta', 'Magenta'), ('violet', 'Viola'), ('green', 'Verde'), ('amber', 'Ambra')]
GLOW = dict(cyan='#22d3ee', magenta='#ff2e97', violet='#a855f7', green='#4ade80', amber='#ffb703')
glow = lambda default='cyan', **more: pick('color', 'Colore della luce', default, GLOWS, **more)


# ---------------------------------------------------------------- invented symbols
def glyph(style, s, g):
    """A symbol of side ``s`` around the origin, made of strokes: arrows, circuits, rings or made-up writing."""
    w = max(1.5, .1 * s)
    h = s / 2 - w / 2
    line = lambda *p: LineString(p).buffer(w / 2, cap_style=1, quad_segs=3)
    if style == 'arrows':
        n = 2 + int(g.random() * 2)
        shape = unary_union([line((-h * .75, y + h * .3), (0, y - h * .3), (h * .75, y + h * .3)) for y in (h * .7 * (1 - 2 * i / (n - 1)) for i in range(n))])
    elif style == 'circuit':
        parts = []
        for i in range(3):
            x = h * (-.75 + .75 * i)
            y = h * (g.random() - .5)
            x2 = max(-h * .8, min(h * .8, x + h * .4 * (1 if g.random() > .5 else -1)))
            end = h * (.8 if i % 2 else -.8)
            parts += [line((x, -end), (x, y), (x2, y + (x2 - x) * (1 if end > y else -1)), (x2, end)), disc(x2, end, w * 1.05, 14), disc(x, -end, w * 1.05, 14)]
        shape = unary_union(parts)
    elif style == 'circles':
        a0 = g.random() * 6.28
        arc = lambda r, a, b: line(*[(r * math.cos(t), r * math.sin(t)) for t in (a + (b - a) * i / 16 for i in range(17))])
        shape = unary_union([arc(h * .95, a0, a0 + 4.9), arc(h * .55, a0 + 2.6, a0 + 6.6), disc(0, 0, max(w * .8, h * .16), 14)])
    else:                                                       # made-up writing: bars on a small grid
        parts, step = [], h / 1.5
        at = lambda i: -h * .9 + i * h * .6
        rows = [0, 1, 2, 3]
        g.shuffle(rows)
        for y in rows[:2 + int(g.random() * 2)]:
            a, b = sorted(int(q) for q in g.choice(4, 2, replace=False))
            parts.append(line((at(a), at(y)), (at(b), at(y))))
        x = at(int(g.random() * 4))
        parts.append(line((x, -h * .9), (x, h * (.2 + .7 * g.random()))))
        q = -h * .9 if x > 0 else h * .9
        parts.append(line((q, -h * .8), (q * .25, -h * .1)) if g.random() > .4 else disc(q * .7, -h * .65, w * .9, 12))
        shape = unary_union(parts)
    return shape


STYLES = ['arrows', 'circuit', 'circles', 'writing']


def symbols(style, W, H, g):
    """Symbols that fill a ``W`` x ``H`` panel around the origin, one after the other along the longer side."""
    n = max(1, min(6, round(max(W, H) / min(W, H))))
    first = int(g.random() * 4)
    if n == 1 and min(W, H) >= 36 and style in ('writing', 'mix'):          # a big square: four smaller ones
        from shapely.affinity import translate
        out = []
        for i in range(4):
            q = glyph(STYLES[(first + i) % 4] if style == 'mix' else style, min(W, H) * .46, g)
            out.append(translate(q, (i % 2 - .5) * W / 2, (.5 - i // 2) * H / 2))
        return unary_union(out)
    cell = max(W, H) / n
    s = min(cell * .9, min(W, H))
    out = []
    for i in range(n):
        kind = STYLES[(first + i) % 4] if style == 'mix' else style
        q = glyph(kind, s, g)
        t = (i - (n - 1) / 2) * cell
        from shapely.affinity import translate
        out.append(translate(q, 0 if H >= W else t, -t if H >= W else 0))
    return unary_union(out)


def screen_art(kind, W, H, g):
    """Picture of a big screen: equaliser, wave, pixel face or radar."""
    w, h = W / 2, H / 2
    t = max(1.6, .05 * H)
    if kind == 'bars':
        n = max(5, int(W / 9))
        step = W / n
        return unary_union([box(-w + i * step + .9, -h + j * (t + 2.2), -w + (i + 1) * step - .9, -h + j * (t + 2.2) + t + .6)
                            for i in range(n) for j in range(1 + int(g.random() * max(1, int((H - t) / (t + 2.2)))))])
    if kind == 'wave':
        out = []
        for amp, phase in ((h * .7, g.random() * 6), (h * .35, g.random() * 6)):
            out.append(LineString([(x, amp * math.sin(x / W * 11 + phase) * (1 - (x / W) ** 2)) for x in (-w + 1 + (W - 2) * i / 48 for i in range(49))]).buffer(t / 2))
        return unary_union(out + [box(-w, -h, -w + W * (.2 + .6 * g.random()), -h + t)])
    if kind == 'pixels':                                        # a made-up creature, mirrored
        p = min(W / 11, H / 7)
        cells = []
        for i in range(5):
            for j in range(7):
                if g.random() < .62:
                    for x in (i - 4.5, 3.5 - i):
                        y = j - 3.5
                        cells.append(box(x * p, y * p, (x + 1) * p, (y + 1) * p).buffer(.12, join_style=2))
        return unary_union(cells or [box(-p, -p, p, p)])
    r = h * .9                                                  # radar with side bars
    ring = lambda q: LineString([(q * math.cos(a / 24 * 5.6), q * math.sin(a / 24 * 5.6)) for a in range(25)]).buffer(t / 2)
    a = g.random() * 6.28
    out = [ring(r), ring(r * .55), LineString([(0, 0), (r * math.cos(a), r * math.sin(a))]).buffer(t / 2), disc(0, 0, t, 14)]
    for s in (-1, 1):
        for i in range(4):
            y = -h * .7 + i * h * .46
            x0 = r + 3
            x1 = x0 + (w - x0) * (.35 + .6 * g.random())
            if x1 - x0 > 2:
                a0, a1 = sorted((s * x0, s * x1))
                out.append(box(a0, y, a1, y + t))
    return unary_union(out)


def printable_openings(shape, area, gap):
    """Symbols whose openings leave the front in one piece: islands get a bridge, slivers are filled."""
    shape = shape.buffer(.6).buffer(-.6).intersection(area.buffer(-1.6)).simplify(.08)
    for _ in range(12):
        mask = area.buffer(.01).difference(shape.buffer(gap))
        islands = sorted(getattr(mask, 'geoms', [mask]), key=lambda p: -p.area)[1:]
        if not islands:
            break
        c = islands[0].representative_point()
        shape = shape.difference(box(c.x, c.y - 1.2, area.bounds[2], c.y + 1.2))
    return shape


# ---------------------------------------------------------------- the lit box, shared by signs and screens
DEEP = 11.


def lightbox(k, name, outline, art):
    """``outline`` and ``art`` in (x, z); the front is at y = -DEEP / 2. Returns frame, plate and lid as solids."""
    e, f = k.gap, -DEEP / 2
    inner = outline.buffer(-2.2, join_style=2)
    art = printable_openings(art, inner, e)
    frame = side(outline, f, DEEP / 2)
    holes = [side(p, f - 1, f + 2.1) for p in getattr(art.buffer(e, join_style=2), 'geoms', [art.buffer(e, join_style=2)])]
    cuts = [side(inner, f + 2, DEEP / 2 + 1)] + holes
    plate = side(inner.buffer(-e, join_style=2), f + 2, f + 3.2)
    proud = [side(p, f, f + 2.3) for p in getattr(art, 'geoms', [art]) if p.area > .5]
    glass = single(fuse(plate, proud, 'scritta'), name + ': la scritta')
    lid2d = inner.buffer(-e, join_style=2)
    lid = side(lid2d, DEEP / 2 - 2, DEEP / 2)
    x0, z0, x1, z1 = lid2d.bounds
    ribs = []
    if x1 - x0 > 18 and z1 - z0 > 18:                           # guides of the LED strip, along the longer side
        along_z = z1 - z0 >= x1 - x0
        for s in (-1, 1):
            rib = box(s * 5.6 - .7, z0 + 4, s * 5.6 + .7, z1 - 4) if along_z else box(x0 + 4, (z0 + z1) / 2 + s * 5.6 - .7, x1 - 4, (z0 + z1) / 2 + s * 5.6 + .7)
            rib = rib.intersection(lid2d)
            ribs += [side(p, DEEP / 2 - 3.6, DEEP / 2 - 1.9) for p in getattr(rib, 'geoms', [rib]) if p.area > 2]
    lid = fuse(lid, ribs, 'coperchio')
    return frame, cuts, glass, single(lid, name + ': il coperchio')


SIGN_STEPS = ['Infila la lastra colorata da dietro: i simboli entrano nelle aperture.', 'Incolla la striscia LED sul coperchio, tra le due guide, e fai uscire il filo dal foro sotto.', 'Chiudi con il coperchio: una goccia di colla se è lento.']
SIGN_NOTES = ['La cornice si stampa con il davanti sul piatto, la lastra in materiale trasparente con i simboli in alto, il coperchio piatto. Nessun supporto.']


def mounted(k, v, name, outline, art, mount, color, post=25.):
    """The lit box of ``outline`` on a post, on two feet, on legs or hung on a wall."""
    x0, z0, x1, z1 = outline.bounds
    half = (x1 - x0) / 2
    lift = dict(post=post + 12., feet=4., legs=post + 3., wall=0.)[mount]
    from shapely.affinity import translate
    outline, art = translate(outline, 0, lift - z0), translate(art, 0, lift - z0)
    frame, cuts, glass, lid = lightbox(k, name, outline, art)
    z1 = z1 - z0 + lift
    e, adds, extra, pins = k.gap, [], [], []
    def reach(x, wide):
        """Height a support must reach to join the whole of its width to the frame."""
        bottom = lambda q: outline.intersection(box(q - .05, -999, q + .05, 999)).bounds[1]
        return max(bottom(x - wide), bottom(x + wide), lift) + .8
    hole = lambda x: rod(2.2, (x, 1.2, lift - 1), (x, 1.2, reach(x, 0) + 3.5))
    if mount == 'post':
        adds.append(brick(-7, 7, -DEEP / 2, DEEP / 2, lift - 7, lift + .6))
        cuts += [hole(min(12., half - 6)), brick(-3 - e, 3 + e, -3 - e, 3 + e, lift - 8, lift - 1.6)]
        foot = max(20., .7 * half)
        shaft = unary_union([box(-foot / 2, 0, foot / 2, 1), box(-4, 0, 4, lift - 7), box(-3, lift - 8, 3, lift - 2)])
        stand = fuse(side(shaft, -3, 3), [brick(-foot / 2, foot / 2, -11, 3, 0, 6)], 'palo')
        extra.append(k.part(name + ' · palo', single(stand, 'Palo'), TRIM, print_frame=[-90, 0, 0], pins=[(-foot / 2 + 4.5, -4), (foot / 2 - 4.5, -4)]))
    elif mount == 'feet':
        x = half * .6
        adds += [side(Polygon([(s * x - 6, 0), (s * x + 6, 0), (s * x + 3.5, reach(s * x, 3.5)), (s * x - 3.5, reach(s * x, 3.5))]), -DEEP / 2, DEEP / 2) for s in (-1, 1)]
        cuts.append(hole(0))
        pins = [(-x, 0), (x, 0)]
    elif mount == 'legs':
        x = half * .62
        beam = [box(s * x - 3, 0, s * x + 3, reach(s * x, 3)) for s in (-1, 1)] + [box(s * x - 7, 0, s * x + 7, 3) for s in (-1, 1)]
        if post > 14:
            beam += [LineString([(-x, 4), (x, lift - 3)]).buffer(1.2), LineString([(x, 4), (-x, lift - 3)]).buffer(1.2), box(-x, lift - 4, x, lift - 1.6)]
        adds += [side(p, -DEEP / 2, -DEEP / 2 + 6) for p in getattr(unary_union(beam), 'geoms', [unary_union(beam)])]
        adds += [brick(s * x - 7, s * x + 7, -DEEP / 2, DEEP / 2 + 3, 0, 3) for s in (-1, 1)]
        cuts.append(hole(0))
        pins = [(-x, 4), (x, 4)]
    else:
        tab = unary_union([box(-7, z1 - (8 if v.frame == 'hex' else 1), 7, z1 + 5), disc(0, z1 + 5, 7)]).difference(disc(0, z1 + 4.6, 2.4, 20))
        adds.append(side(tab, -DEEP / 2, -DEEP / 2 + 2.6))
        cuts.append(hole(0))
    body = fuse(frame, adds, name)
    body = single(cut(body, cuts, name), name + ': la cornice')
    pf = [90, 0, 0]
    return [k.part(name + ' · cornice', body, SHELL, print_frame=pf, pins=pins),
            k.part(name + ' · scritta', glass, GLOW[color], 'scenery_glass', print_frame=[-90, 0, 0]),
            k.part(name + ' · coperchio', lid, TRIM, print_frame=[-90, 0, 0])] + extra


def frame_outline(kind, W, H):
    w, h = W / 2, H / 2
    if kind == 'round':
        r = min(w, h) * .7
        return box(-w + r, -h + r, w - r, h - r).buffer(r, quad_segs=6)
    if kind == 'cut':
        c = min(w, h) * .35
        return Polygon([(-w, -h + c), (-w + c, -h), (w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c)])
    if kind == 'hex':
        c = min(h, w * 1.2) * .5
        return Polygon([(0, -h), (w, -h + c), (w, h - c), (0, h), (-w, h - c), (-w, -h + c)])
    return box(-w, -h, w, h)


@piece('neon', 'Insegna al neon', 'cyberpunk', 'Simboli inventati luminosi, su palo, su piedini o a parete',
       [mm('width', 'Larghezza', 26, 20, 120), mm('height', 'Altezza', 70, 20, 160), pick('symbols', 'Simboli', 'mix', [('mix', 'Misti'), ('writing', 'Scrittura inventata'), ('arrows', 'Frecce'), ('circuit', 'Circuiti'), ('circles', 'Cerchi')]),
        pick('frame', 'Cornice', 'cut', [('cut', 'Angoli tagliati'), ('round', 'Tonda'), ('rect', 'Squadrata'), ('hex', 'A punta')]), pick('mount', 'Sostegno', 'post', [('post', 'Su palo'), ('feet', 'Su piedini'), ('wall', 'A parete')]),
        mm('post', 'Altezza del palo', 30, 10, 140, when={'mount': 'post'}), glow('magenta')],
       steps=lambda v, k: SIGN_STEPS + (['Infila la linguetta del palo sotto la cornice.'] if v.mount == 'post' else ['Appendi l’insegna a un chiodino o a una spina.'] if v.mount == 'wall' else []),
       notes=lambda v, k: SIGN_NOTES)
def neon(v, k):
    g = k.rng('neon')
    out = frame_outline(v.frame, v.width, v.height)
    pad = 4.6
    W, H = v.width - 2 * pad, v.height - 2 * pad
    if v.frame == 'hex':
        H -= min(v.height / 2, v.width * .6) * .5
    art = symbols(v.symbols, W, H, g)
    if v.frame in ('round', 'hex'):
        art = art.intersection(out.buffer(-pad))
    return mounted(k, v, 'Insegna', out, art, v.mount, v.color, v.post)


@piece('screen', 'Maxischermo', 'cyberpunk', 'Cartellone luminoso su traliccio, con un disegno che cambia',
       [mm('width', 'Larghezza', 100, 50, 200), mm('height', 'Altezza dello schermo', 52, 30, 110), pick('art', 'Disegno', 'bars', [('bars', 'Equalizzatore'), ('wave', 'Onde'), ('pixels', 'Creatura a pixel'), ('radar', 'Radar')]),
        mm('legs', 'Altezza delle gambe', 34, 6, 140), pick('frame', 'Cornice', 'rect', [('rect', 'Squadrata'), ('cut', 'Angoli tagliati'), ('round', 'Tonda')]), glow('cyan')],
       steps=lambda v, k: SIGN_STEPS,
       notes=lambda v, k: SIGN_NOTES)
def screen(v, k):
    g = k.rng('screen')
    out = frame_outline(v.frame, v.width, v.height)
    art = screen_art(v.art, v.width - 14, v.height - 14, g)
    if v.frame == 'round':
        art = art.intersection(out.buffer(-5))
    return mounted(k, v, 'Schermo', out, art, 'legs', v.color, v.legs)


# ---------------------------------------------------------------- skyscraper
WALL, LIP, TOPW = 2.4, 3., 2.


def rect_ring(w, d, z):
    return [(-w / 2, -d / 2, z), (w / 2, -d / 2, z), (w / 2, d / 2, z), (-w / 2, d / 2, z)]


def rect_tube(W, D, t, z0, z1, chamfer=0.):
    c = chamfer
    outer = ring_solid([rect_ring(W, D, z0), rect_ring(W, D, z1 - c)] + ([rect_ring(W - 2 * c, D - 2 * c, z1)] if c else []))
    return single(cut(outer, [brick(-W / 2 + t, W / 2 - t, -D / 2 + t, D / 2 - t, z0 - 1, z1 + 1)]), 'Anello')


def windows(style, width, z0, z1, g):
    """Windows of one face, (u0, u1, v0, v1) in the face."""
    usable = width - 2 * (WALL + 2.2)
    H = z1 - z0
    out = []
    if usable < 4 or H < 5:
        return out
    if style == 'grid':
        nx, ny = max(1, int((usable + 1.6) / 7.2)), max(1, int((H + 1.6) / 8.))
        a, b = (usable + 1.6) / nx - 1.6, (H + 1.6) / ny - 1.6
        out = [(-usable / 2 + i * (a + 1.6), -usable / 2 + i * (a + 1.6) + a, z0 + j * (b + 1.6), z0 + j * (b + 1.6) + b) for i in range(nx) for j in range(ny)]
    elif style == 'bands':
        ny = max(1, int((H + 2.4) / 6.4))
        b = (H + 2.4) / ny - 2.4
        for j in range(ny):
            nx = max(1, math.ceil(usable / (8 + 6 * g.random())))
            a = (usable + 1.2) / nx - 1.2
            out += [(-usable / 2 + i * (a + 1.2), -usable / 2 + i * (a + 1.2) + a, z0 + j * (b + 2.4), z0 + j * (b + 2.4) + b) for i in range(nx)]
    else:                                                       # slits
        nx = max(1, int((usable + 2.2) / 4.6))
        a = (usable + 2.2) / nx - 2.2
        for i in range(nx):
            u = -usable / 2 + i * (a + 2.2)
            out.append((u, u + a, z0 + H * .35 * g.random(), z1 - H * .2 * g.random()))
    return out


def on_face(face, W, D, u0, u1, z0, z1, inward, outward=1.):
    """Box on one of the four faces: ``inward`` deep in the wall, ``outward`` out of it."""
    if face == 0:
        return brick(u0, u1, -D / 2 - outward, -D / 2 + inward, z0, z1)
    if face == 1:
        return brick(-u1, -u0, D / 2 - inward, D / 2 + outward, z0, z1)
    if face == 2:
        return brick(-W / 2 - outward, -W / 2 + inward, -u1, -u0, z0, z1)
    return brick(W / 2 - inward, W / 2 + outward, u0, u1, z0, z1)


def wedge(face, W, D, u0, u1, z0, z1, out):
    """Box hanging out of a face, with a 45 degree chin so that it needs no support."""
    turn = [0, 180, -90, 90][face]
    far = (D if face < 2 else W) / 2
    prof = [(-far + .5, z0 - out - .5), (-far + .5, z1), (-far - out, z1), (-far - out, z0)]
    s = ring_solid([[(x, y, z) for y, z in prof] for x in (u0, u1)])
    return s.rotate((0, 0, 0), (0, 0, 1), turn)


def _setback(v):
    """Narrowing of each storey: never so much that the top one gets under 22 mm."""
    return min(v.setback, (min(v.width, v.depth) - 22.) / max(1, 2 * (v.floors - 1)))


ROOFS = [('antennas', 'Antenne'), ('tech', 'Impianti e serbatoio'), ('heliport', 'Eliporto'), ('spire', 'Guglia')]


@piece('tower', 'Grattacielo', 'cyberpunk', 'Piani che si impilano, finestre illuminabili e tetto a scelta',
       [count('floors', 'Quanti piani', 3, 1, 7), mm('width', 'Larghezza', 42, 30, 90), mm('depth', 'Profondità', 36, 28, 90), mm('storey', 'Altezza di un piano', 32, 24, 60), mm('setback', 'Si restringe a ogni piano', 2, 0, 5, .5),
        pick('style', 'Facciata', 'mix', [('mix', 'Mista'), ('grid', 'Finestre a griglia'), ('bands', 'Nastri orizzontali'), ('slits', 'Fessure verticali')]), pick('roof', 'Tetto', 'antennas', ROOFS),
        pct('detail', 'Condizionatori e tubi', .5), check('glass', 'Vetri colorati dentro', True), check('neon', 'Insegna verticale', True), light('5'), glow('cyan')],
       steps=lambda v, k: ([f'Spingi il LED da sotto nel basamento{", oppure fai salire una striscia LED per il cavo dello stesso foro" if v.floors > 1 else ""}.'] if v.led != '0' else [])
       + (['In ogni piano infila da sotto il suo vetro colorato.'] if v.glass else []) + ['Impila i piani dal basamento in su: il bordo di uno entra nel piano sopra.', 'Chiudi con il tetto.'] + (['Incolla l’insegna nel suo incavo.'] if v.neon else []),
       notes=lambda v, k: ['Piani, basamento e tetto si stampano in piedi, senza supporti; le finestre sono piccoli ponti.'] + (['I vetri in materiale trasparente, a parete singola.'] if v.glass else [])
       + ([f'Con questi piani il restringimento è ridotto a {_setback(v):.1f} mm per piano, per non avere la cima troppo stretta.'] if _setback(v) < v.setback - 1e-6 else []))
def tower(v, k):
    g = k.rng('tower')
    n, h, e = v.floors, v.storey, k.gap
    sizes = [(v.width - 2 * i * _setback(v), v.depth - 2 * i * _setback(v)) for i in range(n)]
    color = GLOW[v.color]
    cav = lambda i: (sizes[i][0] - 2 * WALL, sizes[i][1] - 2 * WALL)

    def lip(w, d, z):
        """Collar that enters the cavity ``w`` x ``d`` of what sits above."""
        return rect_tube(w - 2 * e, d - 2 * e, 1.4, z - .4, z + LIP, .4)
    out = []
    base_h = 9.
    W0, D0 = sizes[0]
    base = ring_solid([rect_ring(W0 + 6, D0 + 6, 0), rect_ring(W0 + 6, D0 + 6, base_h - 3), rect_ring(W0, D0, base_h)])
    base = fuse(base, [lip(*cav(0), base_h)], 'basamento')
    cuts = [brick(-4, 4, -D0 / 2 - 4, -D0 / 2 + 1.6, -1, 6.)]        # door niche
    led = int(v.led)
    if led:
        d, long, rim = LED_BODY[led]
        cuts += [cq.Solid.makeCylinder(d / 2 + e, base_h + 2, cq.Vector(0, 0, -.5)), cq.Solid.makeCylinder(rim / 2 + e, base_h - 2.4, cq.Vector(0, 0, -.5)),
                 brick(-1.5, 1.5, 0, D0, -.5, 2.4)]
    out.append(k.part('Grattacielo · basamento', single(cut(base, cuts, 'basamento'), 'Basamento'), TRIM, pins=[(-W0 * .32, -D0 * .25), (W0 * .32, D0 * .25)]))
    z = base_h
    sign_on = int(g.random() * n) if v.neon else -1
    sign = None
    for i in range(n):
        W, D = sizes[i]
        cw, cd = cav(i)
        nw, nd = cav(min(n - 1, i + 1))
        inward = (cw - (nw - 2 * e - 2.8)) / 2                  # ledge that holds the collar
        low = h - TOPW - inward
        body = brick(-W / 2, W / 2, -D / 2, D / 2, 0, h)
        hollow = ring_solid([rect_ring(cw, cd, -1), rect_ring(cw, cd, low), rect_ring(cw - 2 * inward, cd - 2 * inward, h - TOPW), rect_ring(cw - 2 * inward, cd - 2 * inward, h + 1)])
        body = cut(body, [hollow], 'piano')
        adds = [lip(nw, nd, h)]
        cornice = ring_solid([rect_ring(W - .6, D - .6, h - 3.2), rect_ring(W + 2, D + 2, h - 1.9), rect_ring(W + 2, D + 2, h)])
        adds.append(single(cut(cornice, [hollow]), 'Cornice'))
        cuts = []
        style = v.style
        z0, z1 = LIP + 1.4, min(low - .6, h - 5.)
        sign_u = None
        if i == sign_on:
            su = min(5.5, W / 2 - WALL - 3)
            sign_u = (W / 2 - WALL - 1.4 - 2 * su, W / 2 - WALL - 1.4)
        for face in range(4):
            fw = W if face < 2 else D
            face_style = ['grid', 'bands', 'slits'][int(g.random() * 3)] if style == 'mix' else style
            ac = None                                          # air conditioner on the sides and the back
            if face and g.random() < v.detail:
                aw = 6 + 3 * g.random()
                u = (g.random() - .5) * max(0, fw - aw - 6)
                za = h * (.3 + .3 * g.random())
                ac = (u - aw / 2, u + aw / 2, za, za + 5)
            for u0, u1, a, b in windows(face_style, fw, z0, z1, g):
                blind = g.random() < .16
                if face == 0 and sign_u and u1 > sign_u[0] - 1.2:
                    continue
                if ac and u0 < ac[1] + 1 and u1 > ac[0] - 1 and a < ac[3] + 1 and b > ac[2] - 4:
                    continue                                   # solid wall behind the unit
                cuts.append(on_face(face, W, D, u0, u1, a, b, .9 if blind else WALL + .6))
            if ac:
                adds.append(wedge(face, W, D, *ac, 2.6))
                cuts.append(on_face(face, W, D, ac[0] + 1, ac[1] - 1, ac[2] + 2, ac[2] + 2.8, -1.9, 4.))
            if g.random() < v.detail:
                u = (1 if g.random() > .5 else -1) * (fw / 2 - 2.6)
                if not (face == 0 and sign_u and u > 0):
                    x, y = [(u, -D / 2 - .5), (-u, D / 2 + .5), (-W / 2 - .5, -u), (W / 2 + .5, u)][face]
                    adds.append(cq.Solid.makeCylinder(1.3, h - 2.4, cq.Vector(x, y, 0)))
        body = fuse(body, adds, 'piano')
        if sign_u:
            sz0, sz1 = 2.4, h - 5.6
            cuts.append(brick(sign_u[0] - e, sign_u[1] + e, -D / 2 - 3, -D / 2 + 1.2, sz0 - e, sz1 + e))
            plate = brick(sign_u[0], sign_u[1], -D / 2 - 1.2, -D / 2 + 1.2, sz0, sz1)
            sw, sh = sign_u[1] - sign_u[0] - 2.4, sz1 - sz0 - 2.4
            art = symbols('writing', sw, sh, k.rng('tower-sign'))
            from shapely.affinity import translate
            art = translate(art, sum(sign_u) / 2, (sz0 + sz1) / 2).intersection(box(sign_u[0] + .8, sz0 + .8, sign_u[1] - .8, sz1 - .8))
            plate = cut(plate, [side(p, -D / 2 - 2, -D / 2 - .4) for p in getattr(art, 'geoms', [art]) if p.area > 1], 'insegna')
            sign = k.part('Grattacielo · insegna', single(plate, 'Insegna'), GLOW['magenta' if v.color != 'magenta' else 'amber'], 'scenery_glass', at=(0, 0, z), print_frame=[-90, 0, 0])
        body = single(cut(body, cuts, 'piano'), 'Grattacielo: un piano')
        out.append(k.part(f'Grattacielo · piano {i + 1}', body, SHELL if i % 2 == 0 else '#343757', at=(0, 0, z)))
        if v.glass:
            glass = rect_tube(cw - 2 * e, cd - 2 * e, 1.2, LIP, min(low - .2, h - 3.6))
            if sign_u:                                          # room for the back of the sign recess
                glass = cut(glass, [brick(sign_u[0] - 1, sign_u[1] + 1, -cd, -D / 2 + 1.3, 0, h)], 'vetro')
            out.append(k.part(f'Grattacielo · vetro {i + 1}', single(glass, 'Vetro'), color, 'scenery_glass', at=(0, 0, z)))
        z += h
    out += [sign] if sign else []
    W, D = sizes[-1]
    cw, cd = cav(n - 1)
    T = 7.
    roof = ring_solid([rect_ring(W, D, 0), rect_ring(W, D, 2.), rect_ring(W + 3, D + 3, 3.5), rect_ring(W + 3, D + 3, T)])
    groove = single(cut(brick(-cw / 2, cw / 2, -cd / 2, cd / 2, -1, LIP + .5), [brick(-cw / 2 + 1.4 + 2 * e, cw / 2 - 1.4 - 2 * e, -cd / 2 + 1.4 + 2 * e, cd / 2 - 1.4 - 2 * e, -2, T)]), 'Gola')
    roof = cut(roof, [groove], 'tetto')
    adds = [single(cut(brick(-W / 2 - 1.5, W / 2 + 1.5, -D / 2 - 1.5, D / 2 + 1.5, T - .2, T + 3), [brick(-W / 2 + .1, W / 2 - .1, -D / 2 + .1, D / 2 - .1, T - 1, T + 4)]), 'Parapetto')]
    cuts = []
    w, d = W / 2 - 3, D / 2 - 3
    top = lambda s: s.translate(cq.Vector(0, 0, T))

    def mast(x, y, height):
        out = [turned([(2.4, -.3), (2.4, 2), (1.2, 3.2), (1., height * .8), (.75, height)], 8)]
        for f in (.55, .75):
            out.append(turned([(1., height * f - 2), (2.6, height * f - .4), (2.6, height * f + .4), (.9, height * f + 1.2)], 8))
        return [top(s).translate(cq.Vector(x, y, 0)) for s in out]

    def unit(x, y, a, b, c):
        cuts.append(cq.Solid.makeCylinder(min(a, b) * .32, 3, cq.Vector(x, y, T + c - 1)))
        adds.append(brick(x - a / 2, x + a / 2, y - b / 2, y + b / 2, T - .3, T + c))
        adds.append(cq.Solid.makeCylinder(min(a, b) * .13, 1.4, cq.Vector(x, y, T + c - 1.2)))
    if v.roof == 'antennas':
        for x, y, q in ((-w * .6, d * .5, 24 + 10 * g.random()), (w * .1, d * .65, 14 + 6 * g.random()), (w * .65, d * .1, 9 + 6 * g.random())):
            adds += mast(x, y, q)
        unit(-w * .45, -d * .45, min(9, w * .9), min(8, d * .8), 4)
    elif v.roof == 'tech':
        r = min(w, d) * .5
        for sx in (-1, 1):
            for sy in (-1, 1):
                adds.append(top(cq.Solid.makeCylinder(.9, 6, cq.Vector(-w * .4 + sx * r * .25, d * .35 + sy * r * .25, -.3))))
        adds.append(top(turned([(r * .4, 4.6), (r, 4.6 + r * .6), (r, 4.6 + r * 1.9), (.6, 4.6 + r * 2.5)], 12)).translate(cq.Vector(-w * .4, d * .35, 0)))
        unit(w * .5, -d * .4, min(10, w * .8), min(9, d * .7), 5)
        unit(w * .55, d * .45, min(8, w * .6), min(8, d * .6), 3.4)
        unit(-w * .5, -d * .55, min(7, w * .6), min(6, d * .5), 3)
    elif v.roof == 'heliport':
        r = min(w, d) - .5
        cuts.append(single(cut(cq.Solid.makeCylinder(r, 2, cq.Vector(0, 0, T - .8)), [cq.Solid.makeCylinder(r - 1.1, 4, cq.Vector(0, 0, T - 2))]), 'Cerchio'))
        t = r * .5
        letter = unary_union([box(-t * .8, -t, -t * .4, t), box(t * .4, -t, t * .8, t), box(-t * .6, -.7, t * .6, .7)])
        cuts.append(slab(letter, T - .8, T + 1))
        adds += [top(turned([(1.4, -.3), (1.4, 1.6), (.7, 2.6)], 8)).translate(cq.Vector(sx * w, sy * d, 0)) for sx in (-1, 1) for sy in (-1, 1)]
    else:
        z = T - .3
        for q in (.8, .55, .34):
            a, b = W * q / 2, D * q / 2
            adds.append(ring_solid([rect_ring(2 * a, 2 * b, z), rect_ring(2 * a, 2 * b, z + 6), rect_ring(2 * a - 3, 2 * b - 3, z + 7.5)]))
            z += 7.2
        adds.append(turned([(2.6, z - .3), (1.8, z + 4), (.7, z + 26)], 8))
    roof = fuse(roof, adds, 'tetto')
    roof = single(cut(roof, cuts, 'tetto'), 'Grattacielo: il tetto')
    out.append(k.part('Grattacielo · tetto', roof, TRIM, at=(0, 0, base_h + n * h)))
    return out


# ---------------------------------------------------------------- antennas and dishes
@piece('antenna', 'Antenna', 'cyberpunk', 'Traliccio con ripetitori o parabola inclinata sul suo perno',
       [pick('shape', 'Tipo', 'dish', [('dish', 'Parabola'), ('mast', 'Traliccio')]), mm('height', 'Altezza', 70, 30, 200), mm('dish', 'Diametro della parabola', 42, 24, 100, when={'shape': 'dish'}),
        count('bars', 'Ripetitori', 3, 1, 7, when={'shape': 'mast'}), check('boxes', 'Cassette alla base', True)],
       steps=lambda v, k: ['Infila la parabola sul perno inclinato: si può girare.'] if v.shape == 'dish' else ['È un pezzo solo.'],
       notes=lambda v, k: ['La parabola si stampa con il fondo sul piatto, il palo in piedi.'] if v.shape == 'dish' else ['Il traliccio si stampa coricato sulla schiena, senza supporti.'])
def antenna(v, k):
    g = k.rng('antenna')
    H = v.height
    if v.shape == 'mast':
        wa = max(12., .18 * H)
        flat = [truss((0, 3), (0, H * .78), wa, 6.), box(-.9, H * .76, .9, H), disc(0, H, 1.8, 14), box(-wa / 2 - 1, 0, wa / 2 + 1, 6)]
        for i in range(v.bars):
            z = H * (.5 + .42 * (i + .5) / v.bars)
            half = 6 + 8 * g.random()
            flat.append(box(-half, z - .9, half, z + .9))
            for s in (-1, 1):
                if g.random() < .7:
                    flat.append(box(s * half - 1.6, z - 3 - 2 * g.random(), s * half + 1.6, z + 3 + 2 * g.random()))
        shape = unary_union(flat)
        body = side(max(getattr(shape, 'geoms', [shape]), key=lambda p: p.area), -2.5, 2.5)
        adds = [brick(-wa / 2 - 4, wa / 2 + 4, -11, 2.5, 0, 5)]
        if v.boxes:
            adds += [brick(-wa / 2 - 3, -1, -8, -2, 4.5, 12 + 3 * g.random()), brick(1, wa / 2 + 2, -6.5, -2, 4.5, 9 + 3 * g.random())]
        body = single(fuse(body, adds, 'traliccio'), 'Antenna')
        return [k.part('Antenna', body, METAL, print_frame=[-90, 0, 0], pins=[(-wa / 2, -5), (wa / 2, -5)])]
    R = v.dish / 2
    rb = max(7., .34 * R)
    lift = max(H, 1.0 * R + 14)
    q = math.radians(45)
    axis = cq.Vector(0, -math.sin(q), math.cos(q))
    P = cq.Vector(0, 0, lift)
    foot = max(9., .22 * H)
    column = [turned([(foot, 0), (foot, 3), (foot * .62, 5.5), (4.6, 5.5 + foot * .4), (4., lift - 6)], 8),
              cq.Solid.makeSphere(5.6, P - axis * 7, angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360), rod(5.6, (P - axis * 7).toTuple(), P.toTuple())]
    if v.boxes:
        column += [brick(2, foot * .8, -foot * .6, foot * .1, 2.5, 9 + 3 * g.random()), brick(-foot * .8, -2.5, -foot * .1, foot * .6, 2.5, 7 + 4 * g.random())]
    post = fuse(column[0], column[1:], 'palo')
    pr, pl = 2.8, 5.
    peg = peg_tube(pr, -1.5, pl).rotate((0, 0, 0), (1, 0, 0), 45).translate(P)
    post = single(fuse(post, [peg], 'palo'), 'Palo')
    # bowl: flat bottom, walls at 45 degrees, a feed on a stem
    t = 1.6
    deep = R - rb
    outer = turned([(rb, 0), (rb, 3.5), (R, 3.5 + deep), (R, 3.5 + deep + 1.6)], 24)
    inner = turned([(rb - 1., pl + 2.), (R - t, deep + 3.5 + .2 - t + 1.4), (R - t, deep + 8)], 24)
    bowl = cut(outer, [inner], 'parabola')
    stem = turned([(1.3, pl + 1.6), (1.3, deep * .9 + 6), (2.8, deep * .9 + 7.5), (2.8, deep * .9 + 9), (1., deep * .9 + 10.5)], 8)
    bowl = fuse(bowl, [stem], 'parabola')
    socket = ring_solid([circle(pr + k.gap, -1, 24, outside=True), circle(pr + k.gap, pl + .5, 24, outside=True)])
    bowl = single(cut(bowl, [socket], 'parabola'), 'Parabola')
    dish = bowl.rotate((0, 0, 0), (1, 0, 0), 45).translate(P)
    if dish.BoundingBox().zmin < 3.5:
        raise ValueError('Antenna: la parabola tocca terra, alza il palo.')
    return [k.part('Antenna · palo', post, TRIM, pins=[(-foot * .55, 0), (foot * .55, 0)]), k.part('Antenna · parabola', dish, METAL, print_frame=[-45, 0, 0])]


# ---------------------------------------------------------------- walkway and gate
@piece('walkway', 'Passerella', 'cyberpunk', 'Portale o passerella sospesa: sotto passano trenino, montagne russe o acqua',
       [pick('style', 'Tipo', 'open', [('open', 'Passerella aperta'), ('tube', 'Galleria di vetro'), ('gate', 'Portale con insegna')]), vehicle(), mm('span', 'Larghezza del passaggio', 60, 20, 260, when={'fits_for': 'none'}),
        mm('clear', 'Altezza del passaggio', 45, 12, 280, when={'fits_for': 'none'}), mm('width', 'Profondità del piano', 30, 18, 80), mm('pillar', 'Grossezza dei pilastri', 14, 10, 30), check('neon', 'Strisce luminose', True), glow('violet')],
       steps=lambda v, k: ['Appoggia il piano sui due pilastri: i perni entrano nei fori sotto.'] + (['Incastra le strisce colorate negli incavi dei pilastri e del piano.'] if v.neon or v.style == 'gate' else [])
       + (['Posa la galleria di vetro sul piano, tra i due bordi.'] if v.style == 'tube' else []),
       notes=lambda v, k: ['Pilastri in piedi, piano disteso, strisce distese: nessun supporto.'] + (['La galleria di vetro si stampa in piedi su una testata.'] if v.style == 'tube' else []))
def walkway(v, k):
    g = k.rng('walkway')
    w, h = k.passage(v.fits_for, v.span, v.clear)
    P, W, e = v.pillar, v.width, k.gap
    D = min(W, P + 4)
    sign_h = max(13., .14 * w) if v.style == 'gate' else 0.
    T = sign_h if v.style == 'gate' else 6.
    L = w + 2 * P + 4
    peg, pl = min(P, D) * .42, 3.5
    out = []
    color = GLOW[v.color]
    for s in (-1, 1):
        x = s * (w / 2 + P / 2)
        body = brick(x - P / 2, x + P / 2, -D / 2, D / 2, 0, h)
        outer = x + s * P / 2
        adds = [side(Polygon([(outer - s * .5, 0), (outer + s * 5, 0), (outer + s * 5, 3), (outer - s * .5, 8.5)]), -D / 2, D / 2),
                brick(x - peg / 2, x + peg / 2, -peg / 2, peg / 2, h - .4, h + pl)]
        cuts = []
        z = 12 + 4 * g.random()
        while z < h - 6:                                        # joints of the cladding
            for y in (-D / 2, D / 2):
                cuts.append(brick(x - P, x + P, y - .6, y + .6, z - .35, z + .35))
            z += 9 + 6 * g.random()
        bar = v.neon and h > 20
        if bar:
            bx = x + s * P * .12
            cuts.append(brick(bx - 1.6 - e, bx + 1.6 + e, -D / 2 - 1, -D / 2 + 1.6, 7 - e, h - 5 + e))
        body = single(cut(fuse(body, adds, 'pilastro'), cuts, 'pilastro'), 'Pilastro')
        out.append(k.part('Passerella · pilastro', body, SHELL, pins=[(x + s * max(0, P / 2 - 5), 0)] if P >= 9 else []))
        if bar:
            out.append(k.part('Passerella · striscia', brick(bx - 1.6, bx + 1.6, -D / 2 - .4, -D / 2 + 1.6, 7, h - 5), color, 'scenery_glass', print_frame=[90, 0, 0]))
    deck = brick(-L / 2, L / 2, -W / 2, W / 2, 0, T)
    cuts = [brick(s * (w / 2 + P / 2) - peg / 2 - e, s * (w / 2 + P / 2) + peg / 2 + e, -peg / 2 - e, peg / 2 + e, -1, pl + .5) for s in (-1, 1)]
    adds = []
    if v.style != 'gate':
        rh = 9. if v.style == 'open' else 3.
        for s in (-1, 1):
            y = sorted((s * (W / 2 - 1.6), s * W / 2))
            adds.append(brick(-L / 2, L / 2, y[0], y[1], T - .3, T + rh))
            if v.style == 'open':
                n = int((L - 4) / 7)
                step = (L - 4) / n
                cuts += [brick(-L / 2 + 2 + i * step + 1, -L / 2 + 2 + (i + 1) * step - 1, y[0] - 1, y[1] + 1, T + 1.6, T + rh - 1.8) for i in range(n)]
        for i in range(int(L // 14)):                           # plates of the floor
            x = -L / 2 + 14 * (i + 1)
            cuts.append(brick(x - .35, x + .35, -W / 2 + 1.6, W / 2 - 1.6, T - .6, T + .1))
    else:
        adds += [brick(x - 2, x + 2, -W / 2, W / 2, T - .3, T + 5) for x in (-L / 2 + 2, L / 2 - 2)]
        adds.append(turned([(2.5, T - .3), (2.5, T + 2), (.7, T + 12)], 8).translate(cq.Vector(L / 2 - 6, 0, 0)))
    front = -W / 2
    sw, sz0, sz1 = (w - 4, 1.8, T - 1.8) if v.style == 'gate' else (w - 2, 1.6, 4.4)
    strip = v.style == 'gate' or v.neon
    if strip:
        cuts.append(brick(-sw / 2 - e, sw / 2 + e, front - 1, front + 1.4, sz0 - e, sz1 + e))
    deck = single(cut(fuse(deck, adds, 'piano'), cuts, 'piano'), 'Piano della passerella')
    out.append(k.part('Passerella · piano', deck, TRIM, at=(0, 0, h)))
    if strip:
        plate = brick(-sw / 2, sw / 2, front - .4, front + 1.4, sz0, sz1)
        if v.style == 'gate':
            art = symbols('writing', sw - 4, sz1 - sz0 - 1.6, k.rng('walkway-sign'))
            from shapely.affinity import translate
            art = translate(art, 0, (sz0 + sz1) / 2).intersection(box(-sw / 2 + 1, sz0 + .6, sw / 2 - 1, sz1 - .6))
            plate = cut(plate, [side(p, front - 2, front + .4) for p in getattr(art, 'geoms', [art]) if p.area > 1], 'insegna')
        out.append(k.part('Passerella · insegna' if v.style == 'gate' else 'Passerella · striscia piano', single(plate, 'Striscia'), color, 'scenery_glass', at=(0, 0, h), print_frame=[90, 0, 0]))
    if v.style == 'tube':
        a, H = W / 2 - 1.6 - e, max(14., min(26., W * .7))
        prof = Polygon([(-a, 0), (a, 0), (a, H * .55), (a * .5, H), (-a * .5, H), (-a, H * .55)])
        inside = prof.buffer(-1.2, join_style=2).union(box(-a + 1.2, -2, a - 1.2, 2))
        shell = prof.difference(inside)
        ribs = max(2, int(L // 22))
        arch = lambda poly, x0, x1: ring_solid([[(x, y, z) for y, z in list(poly.exterior.coords)[:-1]] for x in (x0, x1)])
        ln = L - 1.
        glass = arch(max(getattr(shell, 'geoms', [shell]), key=lambda p: p.area), -ln / 2, ln / 2)
        outer = prof.buffer(.7, join_style=2).difference(inside).intersection(box(-a, 0, a, H + 2))
        outer = max(getattr(outer, 'geoms', [outer]), key=lambda p: p.area)
        glass = fuse(glass, [arch(outer, x - 1, x + 1) for x in (-ln / 2 + 1 + (ln - 2) * i / ribs for i in range(ribs + 1))], 'galleria')
        out.append(k.part('Passerella · galleria', single(glass, 'Galleria'), color, 'scenery_glass', at=(0, 0, h + T), print_frame=[0, -90, 0]))
    return out


# ---------------------------------------------------------------- street machines
@piece('vending', 'Distributore e chiosco', 'cyberpunk', 'Distributore di lattine luminoso o chiosco con tettoia',
       [pick('shape', 'Tipo', 'machine', [('machine', 'Distributore'), ('kiosk', 'Chiosco')]), mm('width', 'Larghezza', 28, 22, 70), mm('height', 'Altezza', 48, 36, 100), light('0'), glow('green')],
       steps=lambda v, k: (['Infila il vetro nel davanti del distributore.'] if v.shape == 'machine' else ['Metti la tettoia sul chiosco: i due perni entrano nei fori.', 'Incolla l’insegna nel suo incavo.', 'Metti gli sgabelli davanti al banco.'])
       + (['Spingi il LED da sotto.'] if v.led != '0' else []),
       notes=lambda v, k: ['Si stampa in piedi senza supporti; vetri e insegne distesi, la tettoia su un fianco.'])
def vending(v, k):
    g = k.rng('vending')
    W, H, e = v.width, v.height, k.gap
    w = W / 2
    led = int(v.led)
    color = GLOW[v.color]
    machine = v.shape == 'machine'
    D = max(16., .55 * W) if machine else max(24., .65 * W)
    d = D / 2
    body = ring_solid([rect_ring(W, D, 0), rect_ring(W, D, H - 1.6), rect_ring(W - 3.2, D - 3.2, H)])
    adds, cuts, out = [], [], []
    rec = 5. if machine else 8.
    if machine:
        x0, x1, z0, z1 = -w + 2.4, w - 8, .3 * H, H - 11
    else:
        x0, x1, z0, z1 = -w + 2.6, w - 2.6, .42 * H, H - 8
    cuts.append(brick(x0, x1, -d - 1, -d + rec, z0, z1))
    if led:
        dia, long, rim = LED_BODY[led]
        y = -d + dia / 2 + 2.2
        if z0 < long + 1:
            raise ValueError('Distributore: troppo basso per il LED, alzalo.')
        cuts += [cq.Solid.makeCylinder(dia / 2 + e, z0 + 1.5, cq.Vector((x0 + x1) / 2, y, -.5)), cq.Solid.makeCylinder(min(rim / 2 + e, y + d - .8), max(1.5, z0 - long) + .5, cq.Vector((x0 + x1) / 2, y, -.5)),
                 brick((x0 + x1) / 2 - 1.5, (x0 + x1) / 2 + 1.5, y, d + 1, -.5, 2.2)]
    if machine:
        rows = max(2, int((z1 - z0) / 9))
        step = (z1 - z0) / rows
        for j in range(rows):
            z = z0 + j * step
            if j:                                               # shelf with a 45 degree chin
                adds.append(ring_solid([[(x, y, q) for y, q in ((-d + rec + .4, z - 4.8), (-d + rec + .4, z), (-d + 1.8, z), (-d + 1.8, z - 1.2))] for x in (x0 - .4, x1 + .4)]))
            x = x0 + 2.4
            while x < x1 - 2.2:
                r = 1.3 + .5 * g.random()
                tall = min(step - 5.4, 3.6 + 2.6 * g.random())
                if not (led and j == 0 and abs(x - (x0 + x1) / 2) < LED_BODY[led][0] / 2 + r + .4):
                    adds.append(cq.Solid.makeCylinder(r, tall + .3, cq.Vector(x, -d + rec - r + .3, z - .3)))
                x += 2 * r + 1.
        for j in range(4):
            cuts.append(brick(w - 6, w - 2.6, -d - 1, -d + .9, .45 * H + 3.6 * j, .45 * H + 3.6 * j + 2.2))
        cuts.append(brick(w - 4.9, w - 3.7, -d - 1, -d + 1.5, .32 * H, .42 * H))
        cuts.append(brick(x0, x1, -d - 1, -d + 4, 4, min(.2 * H, z0 - 4)))            # where the cans come out
        cuts.append(brick(x0 - 1 - e, x1 + 1 + e, -d - 1, -d + 1.2, z0 - 1 - e, z1 + 1 + e))
    else:
        cuts.append(brick(x0 + 1, x1 - 1, -d - 1, -d + 1., 4, z0 - 6))
        for i in range(1, int(W / 5)):
            x = -w + i * W / int(W / 5)
            cuts.append(brick(x - .35, x + .35, -d - 1, -d + 1.8, 4, z0 - 6))
        # counter with a chamfered underside and bowls on it
        adds.append(ring_solid([[(x, y, q) for y, q in ((-d + .5, z0 - 6), (-d + .5, z0), (-d - 4.5, z0), (-d - 4.5, z0 - 1.))] for x in (-w, w)]))
        for i in range(int(W / 11)):
            x = -w + (i + .5) * W / int(W / 11) + (g.random() - .5) * 2
            adds.append(turned([(1.4, z0 - .3), (2.3, z0 + 1.4), (2.3, z0 + 2)], 12).translate(cq.Vector(x, -d - 1.6, 0)))
        for i in range(int(W / 7)):                             # pots on the back wall
            x = x0 + 3 + i * 7
            if x < x1 - 3:
                adds.append(cq.Solid.makeCylinder(1.6 + g.random(), 3 + 3 * g.random(), cq.Vector(x, -d + rec - 1.4, z0 - .3)))
    # sides
    for s in (-1, 1):
        for z in (H * .2 + 2.4 * i for i in range(4)):
            cuts.append(brick(*sorted((s * (w - .7), s * (w + 1))), -d * .5, d * .5, z, z + 1))
    body = cut(body, cuts, 'distributore')
    body = fuse(body, adds, 'distributore')
    if machine:
        sz0, sz1 = H - 8.6, H - 2.8
        body = cut(body, [brick(-w + 2 - e, w - 2 + e, -d - 1, -d + 1.2, sz0 - e, sz1 + e)], 'insegna')
        out.append(k.part('Distributore', single(body, 'Distributore'), SHELL, pins=[(-w + 5, 2), (w - 5, 2)]))
        pane = brick(x0 - 1, x1 + 1, -d, -d + 1.2, z0 - 1, z1 + 1)
        lines = [brick(x0, x1, -d - 1, -d + .45, z0 + j * (z1 - z0) / 3 - .3, z0 + j * (z1 - z0) / 3 + .3) for j in (1, 2)]
        out.append(k.part('Distributore · vetro', single(cut(pane, lines, 'vetro'), 'Vetro'), '#bfe9ff', 'scenery_glass', print_frame=[90, 0, 0]))
        sign = brick(-w + 2, w - 2, -d - .6, -d + 1.2, sz0, sz1)
        from shapely.affinity import translate
        art = translate(symbols('writing', W - 8, sz1 - sz0 - 1.2, k.rng('vending-sign')), 0, (sz0 + sz1) / 2).intersection(box(-w + 2.8, sz0 + .5, w - 2.8, sz1 - .5))
        sign = cut(sign, [side(p, -d - 2, -d + .2) for p in getattr(art, 'geoms', [art]) if p.area > .8], 'insegna')
        out.append(k.part('Distributore · insegna', single(sign, 'Insegna'), color, 'scenery_glass', print_frame=[90, 0, 0]))
        return out
    xs = (-w + 5, w - 5)
    body = fuse(body, [brick(x - 1.8, x + 1.8, d * .3 - 1.8, d * .3 + 1.8, H - .4, H + 3) for x in xs], 'chiosco')
    hang = min(9., D * .35)
    sz0, sz1 = H - 7, H - 2.4
    body = cut(body, [brick(-w + 3 - e, w - 3 + e, -d - 1, -d + 1.2, sz0 - e, sz1 + e)], 'insegna')
    out.append(k.part('Chiosco', single(body, 'Chiosco'), SHELL, pins=[(-w + 5, 2), (w - 5, 2)]))
    sign = brick(-w + 3, w - 3, -d - .6, -d + 1.2, sz0, sz1)
    from shapely.affinity import translate
    art = translate(symbols('writing', W - 10, sz1 - sz0 - 1., k.rng('vending-sign')), 0, (sz0 + sz1) / 2).intersection(box(-w + 3.8, sz0 + .4, w - 3.8, sz1 - .4))
    sign = cut(sign, [side(p, -d - 2, -d + .2) for p in getattr(art, 'geoms', [art]) if p.area > .8], 'insegna')
    out.append(k.part('Chiosco · insegna', single(sign, 'Insegna'), color, 'scenery_glass', print_frame=[90, 0, 0]))
    prof = [(-d - hang, H), (d + 1.5, H), (d + 1.5, H + 8), (-d - hang, H + 2.4)]
    roof = ring_solid([[(x, y, z) for y, z in prof] for x in (-w - 2.5, w + 2.5)])
    slope = 5.6 / (D + 1.5 + hang)
    grooves = []
    n = int((W + 5) / 5)
    for i in range(1, n):
        x = -w - 2.5 + i * (W + 5) / n
        grooves.append(ring_solid([[(q, y, z) for y, z in ((-d - hang - 1, H + 1.7), (d + 2.5, H + 7.4 + slope), (d + 2.5, H + 14), (-d - hang - 1, H + 14))] for q in (x - .6, x + .6)]))
    holes = [brick(x - 1.8 - e, x + 1.8 + e, d * .3 - 1.8 - e, d * .3 + 1.8 + e, H - 1, H + 3.4) for x in xs]
    out.append(k.part('Chiosco · tettoia', single(cut(roof, grooves + holes, 'tettoia'), 'Tettoia'), color, print_frame=[0, 90, 0]))
    for s in (-1, 1):
        stool = turned([(3.2, 0), (3.2, 1.2), (1.3, 3), (1.3, z0 * .45), (3.4, z0 * .45 + 2.1), (3.4, z0 * .45 + 3.6)], 12)
        out.append(k.part('Chiosco · sgabello', stool, METAL, at=(s * W * .22, -d - 10.5, 0)))
    return out
