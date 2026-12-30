"""What the person reads about every piece of scenery, and the view from above."""
from __future__ import annotations

import math

import numpy as np

from .caves import AIR, VEHICLES
from .trees import Sizes


def ground_notes(c, H):
    T, v = H.T, H.T.cave
    lo, hi = T.edge_line.min(axis=0), T.edge_line.max(axis=0)
    out = [f'Ingombro {hi[0] - lo[0]:.0f} × {hi[1] - lo[1]:.0f} × {T.z.max():.0f} mm.']
    if H.nx * H.ny > 1:
        out.append(f'{H.nx * H.ny} tessere da unire con {len(H.pins)} spine; i bordi combaciano.')
    if not c.split and (hi[0] - lo[0] > c.bed_x or hi[1] - lo[1] > c.bed_y):
        out.append('⚠ È più grande del piatto di stampa: attiva la divisione in tessere.')
    if T.trail and T.trail['slope'] > 22:
        out.append(f'⚠ Il sentiero sale a {T.trail["slope"]:.0f}°: per renderlo più dolce aumenta il giro o abbassa la collina.')
    if v:
        out += _cave_notes(v)
    if T.rails:
        out += T.rails.notes()
    if T.h.hollow:
        out.append(f'Vuota sotto: pareti di almeno {T.h.wall:g} mm, stanze con il soffitto a 47° che si stampano senza supporti.')
    if H.sites:
        out.append(f'{len(H.sites)} alberi a incastro nei loro fori.')
    return out + T.notes


def _cave_notes(v):
    out = [f'Passaggio libero: {2 * v.sec.a:.0f} mm di larghezza a terra e {v.sec.H:.0f} mm di altezza al centro.']
    if v.c.fits_for != 'none':
        q = VEHICLES[v.c.fits_for]
        where = 'al tavolo' if v.floor <= 0 else 'al pavimento della galleria'
        out.append(f'{q["label"]}: ci passa un ingombro di {2 * q["half"]:g} × {q["height"]:g} mm (pista e veicoli del kit) con almeno {AIR:g} mm d’aria, '
                   f'sul rettilineo. Metti il binario al centro, appoggiato {where}.')
    if v.c.vault == 'round':
        out.append('⚠ Volta tonda: vicino al colmo la stampa può aver bisogno di supporti. Con la volta a punta non servono.')
    elif v.sec.angle < 44:
        need = math.ceil(1.04 * (v.sec.a - v.sec.cap) / .88)
        out.append(f'⚠ La volta è troppo piatta ({v.sec.angle:.0f}°) per stamparla senza supporti: alza l’ingresso ad almeno {need} mm o restringilo.')
    if v.c.stalactites:
        out.append('⚠ Le stalattiti pendono nel vuoto: servono supporti dentro la grotta.')
    return out


def tree_notes(t, gap=.2):
    s = Sizes(t)
    w, k = t.wood if t.custom else None, s.skeleton if s.wooden else None
    wide = 2 * k.reach if k else s.width
    out = [f'Altezza {t.height:g} mm, {"larghezza" if k else "chioma larga"} {wide:.0f} mm, tronco {2 * s.r:.1f} mm.']
    if t.copies > 1:
        out.append(f'{t.copies} alberi diversi: le misure qui sopra sono del primo.')
    if t.stand == 'peg':
        out.append(f'Va in un foro di {2 * s.foot:.1f} mm più il gioco, profondo {s.peg + .3:.1f} mm.')
    if t.kind == 'palm' and not k:
        out.append('Stampa la chioma capovolta, appoggiata sulla parte piatta: non servono supporti.')
    if k:
        out += _wood_notes(t, k, gap)
    elif t.kind == 'bare':
        out.append(f'I rami più fini sono da {2 * max(.75, .0105 * t.height):.1f} mm: stampa lentamente e con buona ventilazione.')
    if w and not s.low and not k and t.kind != 'bare' and w.clear > (.88 if t.kind == 'palm' else .75):
        out.append('La chioma parte un po’ più in basso di quanto chiesto, per lasciarle posto.')
    if 2 * s.r < 2.7:
        out.append('⚠ Tronco sottile, si può spezzare: aumenta lo spessore o l’altezza.')
    return out


def _wood_notes(t, k, gap):
    out, n = [], len(k.branches)
    if n:
        slope = 'mai più piatti di 45°, si stampano senza supporti' if k.w.printable else 'con qualsiasi pendenza'
        out.append(f'{n} rami in un pezzo solo con il tronco, {slope}. I più fini sono da {2 * k.thin:.1f} mm: stampa lentamente e con buona ventilazione.')
    if not k.w.printable:
        out.append('⚠ I rami possono essere piatti o pendere: servono supporti, e i rami fini si rompono facilmente nel toglierli.')
    if k.tufts:
        W = [q.width for q in k.tufts]
        out.append(f'{len(W)} ciuffi larghi da {min(W):.0f} a {max(W):.0f} mm, ognuno su un perno da {2 * k.tufts[0].r:.1f} mm. Si stampano appoggiati sulla parte piatta.')
        if gap > .4:
            out.append('⚠ Con un gioco così largo i ciuffi ballano sui loro perni sottili: usa colla densa.')
        if t.tuft and min(W) < .9 * t.tuft:
            out.append('Alcuni ciuffi sono più piccoli del chiesto: più grandi si toccherebbero.')
        if not t.wood.printable and t.custom:
            out.append('Con i ciuffi i rami restano comunque in salita: i perni entrano da sotto.')
    if k.full:
        out.append(f'I rami si fermano a {n}: di più sarebbero troppo pesanti da calcolare e da stampare.')
    if k.reach < .8 * k.R and n:
        out.append(f'È più stretto dei {2 * k.R:.0f} mm chiesti: rami più larghi sarebbero troppo piatti da stampare. Abbassa il punto da cui partono, o aumenta il loro angolo.')
    if k.top < .93 * k.H:
        out.append(f'Con questi rami arriva a {k.top:.0f} mm di altezza.')
    return out


def line(P):
    return [[round(float(x), 1), round(float(y), 1)] for x, y in P]


def ground_map(H):
    """Lines of the ground seen from above, mm."""
    T, v, cave = H.T, H.T.cave, None
    if v:
        s = np.linspace(-v.yard, v.length + (v.yard if v.c.through else 0), 40)
        a = v.half(np.clip(s, 0, v.length))
        cave = line([v.world(p, q) for p, q in zip(s, a)] + [v.world(p, -q) for p, q in zip(s[::-1], a[::-1])])
    return dict(outline=line(T.edge_line[::max(1, len(T.edge_line) // 180)]), levels=[dict(z=round(float(z), 1), lines=[line(q) for q in ls]) for z, ls in _levels(T)],
                pads=[dict(label=p.label, z=round(p.z, 1), line=line(p.outline(4.))) for p in T.pads], rails=T.rails.map(line) if T.rails else [],
                path=dict(line=line(T.trail['C'][::4]), width=T.trail['w']) if T.trail else None, cave=cave,
                trees=[dict(x=round(q.x, 1), y=round(q.y, 1), r=round(q.sizes.reach, 1), kind=q.tree.kind) for q in H.sites],
                seams=dict(x=[round(x, 1) for x in T.tiles_x[1:-1]], y=[round(y, 1) for y in T.tiles_y[1:-1]]))


def _levels(T, n=6):
    from skimage.measure import find_contours
    q = max(T.a, T.b) / 45
    xs, ys = np.arange(-T.a - q, T.a + 2 * q, q), np.arange(-T.b - q, T.b + 2 * q, q)
    X, Y = np.meshgrid(xs, ys)
    z = T.surface()(np.column_stack([X.ravel(), Y.ravel()])).reshape(X.shape)
    out = []
    for k in range(1, n + 1):
        lv = T.h.edge + (z.max() - T.h.edge) * k / (n + 1)
        out.append((lv, [np.column_stack([xs[0] + c[:, 1] * q, ys[0] + c[:, 0] * q]) for c in find_contours(z, lv) if len(c) > 5]))
    return out


# ---------------------------------------------------------------- village pieces
def scale_note(c):
    return f'Scala: una persona è alta {c.person:g} mm (circa 1:{1750 / c.person:.0f}).'


def paving_notes(p, S, tiles, bed):
    x0, y0, x1, y1 = S.area.bounds
    out = [f'Ingombro {x1 - x0:.0f} × {y1 - y0:.0f} mm, si cammina a {p.thickness:g} mm di altezza. Pietre da circa {S.stone:.1f} mm.']
    if tiles > 1:
        out.append(f'{tiles} tessere da unire con le chiavi a farfalla.')
    elif not bed:
        out.append('⚠ Senza divisione in tessere: controlla che entri nel piatto di stampa.')
    if not p.keys:
        out.append('Senza sedi per le chiavi: i pezzi si uniscono solo con la colla.')
    return out


def bench_notes(b, ratio):
    from .furniture import BenchSizes
    s = BenchSizes(b, ratio)
    out = [f'Lunga {s.length:.0f} mm, seduta a {s.top:.0f} mm.']
    if s.slat > 42 * ratio + .05 or s.batten > 60 * ratio + .05:
        out.append('A questa scala le doghe e gli incastri sono un po’ più spessi del vero, per essere stampabili.')
    if b.style == 'slats' or b.style == 'backless':
        out.append('Stampa la seduta in piedi su un’estremità e i fianchi sdraiati: non servono supporti.')
    return out


def lamp_notes(l, ratio, c):
    from .furniture import LampSizes
    s = LampSizes(l, ratio, c)
    out = []
    if l.style != 'wall':
        out.append(f'Alto {s.height:.0f} mm, palo da {2 * s.r:.1f} mm.')
        if s.short:
            out.append(f'Alzato a {s.least:.0f} mm: sotto questa misura gli incastri non ci stanno.')
    else:
        out.append(f'Sporge {s.arm + s.lantern:.0f} mm dal muro.')
    if s.led:
        out.append(f'Canale per i fili da {s.bore:.1f} mm e sede per un LED da {s.led} mm. ' + ('I fili escono dietro la piastra.' if l.style == 'wall' else 'I fili escono sotto la base.'))
        if s.r > max(42 * ratio, 1.5) + .05:
            out.append('Il palo è più grosso del vero: serve per far passare i fili.')
    out.append('Stampa il vetro in materiale trasparente o traslucido.')
    if l.style == 'wall':
        out.append('Stampa il braccio con la piastra sul piatto. ⚠ L’ultimo tratto del braccio sporge: può servire un piccolo supporto.')
    elif l.style == 'double':
        out.append('I bracci salgono a 45°: si stampano in piedi senza supporti.')
    return out


def fountain_notes(f, ratio, c, bed):
    from .fountains import FountainSizes, pieces
    s = FountainSizes(f, ratio, c)
    out = [f'Larga {2 * s.reach:.0f} mm, alta {s.height:.0f} mm.']
    n = pieces(s, bed)
    if n > 1:
        out.append(f'Più grande del piatto di stampa: la vasca è divisa in {n} spicchi con le spine.')
    if f.tube:
        out.append(f'Passaggio per un tubo da {f.tube:g} mm con uscita sotto la vasca.')
        out.append('⚠ Una stampa non è a tenuta: per l’acqua vera sigilla la vasca con resina o vernice e tieni l’elettronica lontana dall’acqua.')
    if s.led:
        out.append(f'Sedi per LED da {s.led} mm sotto il fondo, che lì è spesso .8 mm: stampa la vasca in un colore chiaro.'.replace('.8', '0,8'))
    if f.water:
        out.append('L’acqua è un pezzo a parte: stampala in materiale trasparente azzurro.')
    if f.style == 'wall':
        out.append('Stampa la parete sdraiata, con il beccuccio in alto.')
    return out


def _outline(area):
    return line(area.exterior.coords)


def paving_map(S, pieces=()):
    return dict(outline=_outline(S.area), pieces=list(pieces))


def village_map(L, sheets):
    from shapely import affinity
    roads = []
    for name, S, at, turn in sheets[1:]:
        roads.append(dict(kind='road', line=_outline(affinity.translate(affinity.rotate(S.area, turn, origin=(0, 0)), *at))))
    return dict(outline=_outline(sheets[0][1].area), pieces=roads + [dict(kind=s.kind, line=_outline(s.area)) for s in L.spots])
