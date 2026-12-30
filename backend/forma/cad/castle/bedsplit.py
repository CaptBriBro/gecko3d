"""Divisione in pianta dei pezzi del castello più grandi del piano di stampa (B-rep esatto).

Un pezzo troppo largo (livelli del mastio, sale, tetti di un castello habitat da 1200 mm)
viene tagliato con piani verticali in tessere che entrano nel piano di stampa:

* i tagli cadono a intervalli uguali; se un lato si spezzerebbe in più solidi il taglio si
  sposta di mezzo modulo alla volta (fino a un quarto della tessera);
* dove un muro attraversa il giunto, una **chiave a farfalla** (coda di rondine doppia, 15°)
  entra dall'alto in una sede cieca aperta in cima al muro, a cavallo del giunto: tiene
  allineate le tessere e impedisce che si allontanino. Gioco = incastro «scorrevole» (fits);
* dove non c'è un muro con la cima libera (tetti, lastre), il giunto riceve **spine**
  orizzontali in fori a goccia (stampabili senza supporti), gioco = incastro «a pressione».

Le chiavi e le spine sono pezzi separati: quelle identiche diventano un solo pezzo con il
numero di copie da stampare nel nome.
"""
from __future__ import annotations

import math

import cadquery as cq

V = cq.Vector
TAN15 = math.tan(math.radians(15))
MARGIN = 3.          # mm kept free on each side of the bed


def needs_split(shape, bed):
    """True if the part does not fit the bed in plan (either way round) — height is not checked here."""
    bb = shape.BoundingBox()
    bx, by = bed[0] - 2 * MARGIN, bed[1] - 2 * MARGIN
    return not ((bb.xlen <= bx and bb.ylen <= by) or (bb.xlen <= by and bb.ylen <= bx))


def _box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def _pieces(shape, axis, cuts):
    bb = shape.BoundingBox()
    lo, hi = (bb.xmin - 5, bb.xmax + 5) if axis == 0 else (bb.ymin - 5, bb.ymax + 5)
    edges = [lo] + list(cuts) + [hi]
    out = []
    for a, b in zip(edges, edges[1:]):
        box = (_box(a, b, bb.ymin - 5, bb.ymax + 5, bb.zmin - 5, bb.zmax + 5) if axis == 0 else
               _box(bb.xmin - 5, bb.xmax + 5, a, b, bb.zmin - 5, bb.zmax + 5))
        sol = shape.intersect(box).Solids()
        if len(sol) != 1:
            return None
        out.append(sol[0])
    return out


def _cuts(shape, axis, n, step):
    """n-1 cut positions along ``axis``: even, shifted by half modules until every piece is one solid."""
    bb = shape.BoundingBox()
    lo, L = (bb.xmin, bb.xlen) if axis == 0 else (bb.ymin, bb.ylen)
    base = [lo + L * i / n for i in range(1, n)]
    tries = [0.]
    k = 1
    while k * step <= L / n / 4:
        tries += [k * step, -k * step]
        k += 1
    for d in tries:
        cuts = [c + d for c in base]
        if _pieces(shape, axis, cuts) is not None:
            return cuts
    return None


def _bowtie(a, n, f):
    return [(-a, -f / 2), (0, -n / 2), (a, -f / 2), (a, f / 2), (0, n / 2), (-a, f / 2)]


def _prism(pts, z0, h):
    w = cq.Wire.makePolygon([V(x, y, z0) for x, y in pts], close=True)
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(w), V(0, 0, h))


def _place(solid, axis, c, t):
    """Local tool frame (u across the seam, v along it) -> part frame: seam plane x=c (axis 0) or y=c."""
    if axis == 0:
        return solid.translate(V(c, t, 0))
    return solid.rotate(V(0, 0, 0), V(0, 0, 1), 90).translate(V(t, c, 0))


def _inside_ratio(tool, shape):
    v = tool.Volume()
    return shape.intersect(tool).Volume() / v if v > 0 else 0.


def _seam_slab(shape, axis, c, half):
    bb = shape.BoundingBox()
    box = (_box(c - half, c + half, bb.ymin - 1, bb.ymax + 1, bb.zmin - 1, bb.zmax + 1) if axis == 0 else
           _box(bb.xmin - 1, bb.xmax + 1, c - half, c + half, bb.zmin - 1, bb.zmax + 1))
    return shape.intersect(box)


def _column(slab, axis, c, t, z0, z1):
    """Material intervals [(za, zb)] on the vertical line at (seam c, t): one edge ∩ solid boolean."""
    p0, p1 = (V(c, t, z0), V(c, t, z1)) if axis == 0 else (V(t, c, z0), V(t, c, z1))
    got = slab.intersect(cq.Edge.makeLine(p0, p1))
    out = []
    for e in got.Edges():
        zs = [v.Z for v in e.Vertices()]
        if zs and max(zs) - min(zs) > 1e-3:
            out.append((min(zs), max(zs)))
    return sorted(out)


def _wall_runs(slab, axis, c, along, z0, z1, tol):
    """Runs along the seam with the same material top: [(t0, t1, ztop)] (ztop exact, min over the run)."""
    tops = []
    for t in along:
        col = _column(slab, axis, c, t, z0, z1)
        tops.append(col[-1][1] if col else None)
    runs, cur = [], None
    for t, zt in zip(along, tops):
        if zt is not None and cur is not None and abs(zt - cur[2]) <= tol:
            cur = [cur[0], t, min(cur[2], zt)]
        else:
            if cur:
                runs.append(tuple(cur))
            cur = [t, t, zt] if zt is not None else None
    if cur:
        runs.append(tuple(cur))
    return runs


def _try_key(shape, slab, axis, c, tm, zt, dz, a, n, f, C, bb, slide, slots, keys):
    col = _column(slab, axis, c, tm, bb.zmin - 1, bb.zmax + 1)
    if not col:
        return False
    zt = col[-1][1]      # exact wall top at the key axis
    above = _place(_prism(_bowtie(a + .6, n + 1.2, f + 1.2), zt + .05, 4 * C), axis, c, tm)
    over = shape.intersect(above)
    top = zt
    if over.Volume() > 1e-3:      # something on the wall top: a low lip / coping is notched, a merlon is not
        top = over.BoundingBox().zmax
        if top - zt > 1.05 * C:
            return False
    for hk in (3 * C, 2 * C, 1.5 * C, C):
        if hk < 6 or zt - hk < bb.zmin + 1.2:
            continue
        below = _place(_prism(_bowtie(a + 1.2, n + 2.4, f + 2.4), zt - hk - 1.2, hk + 1.2), axis, c, tm)
        if _inside_ratio(below, shape) > .995:
            slots.append(_place(_prism(_bowtie(a, n, f), zt - hk, hk + (top - zt) + 1.), axis, c, tm))
            key = _key_solid(a, n, f, hk, slide)
            keys.append((_place(key.translate(V(0, 0, zt - hk)), axis, c, tm), (round(a, 2), round(n, 2), round(hk, 2))))
            return True
    return False


def _seam_joints(shape, axis, c, other_cuts, M, C, T, slide, press):
    """(slot tools, key parts [(shape, kind, dims)], pin holes, pin parts) for the seam plane axis=c."""
    bb = shape.BoundingBox()
    t_lo, t_hi = (bb.ymin, bb.ymax) if axis == 0 else (bb.xmin, bb.xmax)
    a = min(max(.6 * T, 4.), 15.)
    n = min(max(.3 * T, 3.), 12.)
    f = n + 2 * a * TAN15
    slab = _seam_slab(shape, axis, c, a + 1)
    step = max(M / 4, 1.)
    along = [t_lo + step * (i + .5) for i in range(int((t_hi - t_lo) / step))]
    dz = max(C / 4, 1.)
    slots, keys = [], []
    for t0, t1, zt in _wall_runs(slab, axis, c, along, bb.zmin - 1, bb.zmax + 1, 1.05 * C):   # a lip on the wall top stays in the run
        width = t1 - t0 + step
        if width < f + 2.4:
            continue
        lo_t, hi_t = t0 - step / 2 + f / 2 + 1.2, t1 + step / 2 - f / 2 - 1.2
        mid = (t0 + t1) / 2
        for tm in (mid, lo_t + .3, hi_t - .3):    # centre, then against either face (a lip on the wall top)
            if not lo_t - 1e-6 <= tm <= hi_t + 1e-6 or any(abs(tm - oc) < f for oc in other_cuts):
                continue
            if _try_key(shape, slab, axis, c, tm, zt, dz, a, n, f, C, bb, slide, slots, keys):
                break
    holes, pins = [], []
    if not keys:   # no wall top on this seam (roof, slab): horizontal pins in teardrop holes
        d = min(max(.25 * T, 2.5), 6.)
        r = d / 2 + press
        h = min(2.5 * d, 12.)
        cands = []
        st = max(d * 1.5, 2.)
        along2 = [t_lo + st * (i + .5) for i in range(int((t_hi - t_lo) / st))]
        slab2 = _seam_slab(shape, axis, c, h + 1.5)
        for t in along2:
            for za, zb in _column(slab2, axis, c, t, bb.zmin - 1, bb.zmax + 1):
                z = za + 1.2 + r * 1.5
                while z <= zb - 1.2 - r * 1.5:
                    cands.append((t, z))
                    z += max(d, 2.)
        chosen = []
        for t, z in sorted(cands, key=lambda q: (q[1], q[0])):
            if len(chosen) >= 4 or any(math.dist((t, z), q) < 4 * d for q in chosen):
                continue
            env = _pin_tool(r + 1.2, h + 1.2, axis, c, t, z)
            if _inside_ratio(env, slab2) > .995:
                chosen.append((t, z))
        for t, z in chosen:
            holes.append(_pin_tool(r, h, axis, c, t, z))
            pins.append(((t, z), d, h))
    return slots, keys, holes, pins


def _key_solid(a, n, f, hk, slide):
    """Bowtie key: the slot profile offset inward by the sliding fit, 0.3 mm below the wall top."""
    w = cq.Wire.makePolygon([V(x, y, 0) for x, y in _bowtie(a, n, f)], close=True)
    wk = w.offset2D(-slide, 'intersection')[0]
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(wk), V(0, 0, hk - .3))


def _pin_tool(r, h, axis, c, t, z):
    """Teardrop hole (apex up) of radius r, length 2h centred on the seam plane."""
    k = r * math.sqrt(.5)
    w = (cq.Workplane('YZ').moveTo(k, k).threePointArc((0, -r), (-k, k)).lineTo(0, r * math.sqrt(2)).close()
         .extrude(2 * h).val())
    s = w.translate(V(-h, 0, 0))     # along X, centred on x = 0
    if axis == 0:
        return s.translate(V(c, t, z))
    return s.rotate(V(0, 0, 0), V(0, 0, 1), 90).translate(V(t, c, z))


def _pin_part(d, h):
    """Dowel along +Y, centred on the origin, 0.6 mm shorter than the two holes, chamfered ends."""
    L = 2 * h - .6
    r = d / 2
    ch = min(.4, r * .3)
    pin = cq.Solid.makeCone(r - ch, r, ch, V(0, 0, 0)).fuse(cq.Solid.makeCylinder(r, L - 2 * ch, V(0, 0, ch)),
                                                           cq.Solid.makeCone(r, r - ch, ch, V(0, 0, L - ch))).clean()
    pin = pin.Solids()[0]
    return pin.rotate(V(0, 0, 0), V(1, 0, 0), -90).translate(V(0, -L / 2, 0))


def split_for_bed(shape, bed, M, C, T, slide, press, name):
    """-> (tiles, extras, notes). extras: [(name, shape baked in the part frame, role)]."""
    bx, by = bed[0] - 2 * MARGIN, bed[1] - 2 * MARGIN
    bb = shape.BoundingBox()
    if (bb.xlen <= by and bb.ylen <= bx) and not (bb.xlen <= bx and bb.ylen <= by):
        bx, by = by, bx                     # fits turned by 90°: count tiles that way
    nx, ny = max(1, math.ceil(bb.xlen / bx - 1e-9)), max(1, math.ceil(bb.ylen / by - 1e-9))
    if nx * ny == 1:
        return [shape], [], []
    if nx * ny > 16:
        return [shape], [], [f'{name}: troppo grande anche a tessere ({nx}×{ny}): riduci la scala.']
    cx = _cuts(shape, 0, nx, M / 2) if nx > 1 else []
    cy = _cuts(shape, 1, ny, M / 2) if ny > 1 else []
    if cx is None or cy is None:
        return [shape], [], [f'{name}: nessun taglio lascia tessere intere (un pezzo si staccherebbe): '
                             'non diviso, riduci la scala o le misure.']
    tools, keys, pins = [], [], []
    for axis, cuts, other in ((0, cx, cy), (1, cy, cx)):
        for c in cuts:
            s, k, h, p = _seam_joints(shape, axis, c, other, M, C, T, slide, press)
            tools += s + h
            keys += k
            pins += [(axis, c) + q for q in p]
    work = shape.cut(*tools).clean() if tools else shape
    if len(work.Solids()) != 1 or not work.isValid():
        work, keys, pins = shape, [], []
    tiles = []
    for strip in (_pieces(work, 0, cx) if cx else [work]):
        got = _pieces(strip, 1, cy) if cy else [strip]
        if got is None:
            return [shape], [], [f'{name}: divisione in tessere non riuscita, pezzo lasciato intero.']
        tiles += got
    if any(not t.isValid() for t in tiles):
        return [shape], [], [f'{name}: divisione in tessere non valida, pezzo lasciato intero.']
    extras, notes = [], []
    groups = {}
    for sh, dims in keys:
        groups.setdefault(dims, []).append(sh)
    for dims, shs in groups.items():
        extras.append((f'Chiave a farfalla di giunzione ({len(shs)} pz)', shs[0], 'castle_key'))
    pg = {}
    for axis, c, (t, z), d, h in pins:
        pg.setdefault((round(d, 2), round(h, 2)), []).append((axis, c, t, z))
    for (d, h), where in pg.items():
        axis, c, t, z = where[0]
        pin = _pin_part(d, h)                                          # along +Y, centred
        pin = pin.translate(V(t, c, z)) if axis == 1 else pin.rotate(V(0, 0, 0), V(0, 0, 1), -90).translate(V(c, t, z))
        extras.append((f'Spina di giunzione Ø{d:.1f} ({len(where)} pz)', pin, 'castle_pin'))
    nk, npn = len(keys), len(pins)
    notes.append(f'{name}: diviso in {len(tiles)} tessere ({nx}×{ny}) per il piano di stampa; '
                 + (f'{nk} chiavi a farfalla a cavallo dei giunti (entrano dall\'alto nelle sedi dei muri, gioco {slide:.2f} mm)'
                    if nk else '')
                 + ('; ' if nk and npn else '')
                 + (f'{npn} spine nei fori a goccia (gioco {press:.2f} mm, vedi i pezzi «Spina»), incollare' if npn else '')
                 + ('' if nk or npn else 'nessun punto pieno per chiavi o spine: incollare le tessere') + '.')
    return tiles, extras, notes
