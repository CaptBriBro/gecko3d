"""Muretti, muri con arco, cime rovinate e rupi: strutture per presepi, giardini e diorami.

Voci registrate in ``structures.STRUCTURES`` / ``_FN``; usano gli stessi muri e la stessa muratura.
"""
from __future__ import annotations

import math

import cadquery as cq

from . import cells as CL
from .masonry import Arch, PlaneFace, arch_apex, arch_profile, prism_uvw
from ..brep_kit import polygon

DRYSTONE = dict(style='drystone', joint=.4, joint_depth=.9, bevel=.5, roughness=.7, size_variation=.6)


def entries(e):
    return [
        e('garden_wall', 'Muretto a secco', 'Mura', 'linear',
          'Muretto basso da giardino o da campo, senza merli né incastri: pietre piatte posate a secco e copertina di sassi.',
          length=120, height=6, thickness=2, arrow_slits=0, crenellations=False, connector='none',
          masonry=dict(DRYSTONE), options={'coping': 'stones'}),
        e('wall_arch', 'Muro con arco', 'Mura', 'linear',
          'Muro con un passaggio ad arco e, se vuoi, la ghiera di mattoni: per portici, porte e scene di borgo.',
          length=96, height=14, thickness=2, arrow_slits=0, crenellations=False, options={'arch_trim': 'brick'}),
        e('rock_base', 'Rupe rocciosa', 'Torrioni e mastio', 'round',
          'Base di roccia a strati con la cima piana, da mettere sotto torri, case e castelli.', radius=50, height=8),
    ]


# ---------------------------------------------------------------- broken tops
def ruin_amount(ctx):
    return min(1., max(0., ctx.opt('ruin', 0.)))


def ruin_wall(ctx, body, pts, ds, rs, floor, runs=()):
    """Broken top of a straight or cornered wall: jagged profile cut through its thickness.

    ``floor`` = lowest level the break may reach (tenons and receivers stay whole).
    ``runs`` = crenel centres of each side: a merlon falls whole or stays whole, never in slivers."""
    k = ruin_amount(ctx)
    if k <= .02:
        return
    H, C, T = ctx.H, ctx.C, ctx.T
    top = ctx.zw if runs else H
    deep = (top - max(floor, .3 * H)) * k
    if deep < .5 * C:
        if not runs:
            ctx.notes.append('Cima rovinata non applicata: il muro è troppo basso per rompersi sopra gli incastri.')
            return
        deep = 0.
    rng = ctx.mason.rng('rovina', ctx.label)
    for i, (d, n) in enumerate(zip(ds, rs)):
        L = math.dist(pts[i], pts[i + 1])
        prof = profile(rng, L, top, max(deep, .01), ctx.mason.stone, C)
        spans = [(-T, L + T)]
        if runs:
            cuts = [0.] + list(runs[i]) + [L]
            gone = [rng.random() < .25 + .6 * k for _ in cuts[1:]]
            spans = [(a if a > 0 else -T, b if b < L else L + T) for a, b, g in zip(cuts, cuts[1:], gone) if g]
        for a, b in spans:
            q = [(u, z) for u, z in prof if a + .3 < u < b - .3]
            za, zb = (q[0][1], q[-1][1]) if q else (top, top)
            poly = [(a, min(za, top))] + q + [(b, min(zb, top)), (b, H + 9), (a, H + 9)]
            o = (pts[i][0] + n[0] * (T + 6), pts[i][1] + n[1] * (T + 6), 0)
            prism_uvw(body, 'cut', o, (d[0], d[1], 0), (0, 0, 1), (-n[0], -n[1], 0), polygon(poly), 2 * T + 12, 'rovina')


def profile(rng, L, H, deep, stone, C):
    """Broken skyline from left to right: a few big gaps, stone-sized steps, never vertical teeth."""
    n = max(3, round(L / (stone * .6)))
    waves = [(rng.random() * L, (.18 + .25 * rng.random()) * L, .45 + .55 * rng.random()) for _ in range(max(1, round(L / (9 * stone))) + 1)]
    pts = []
    for i in range(n):
        u = L * (i + .5) / n
        low = max(a * math.exp(-((u - c) / w) ** 2) for c, w, a in waves)
        z = H - deep * min(1., low) - rng.random() * .35 * C * min(1., deep / C)
        a, b = L * i / n, L * (i + 1) / n
        t = (rng.random() - .5) * .3 * C
        pts += [(a + (.12 * (b - a) if i else 0), min(z - t, H - .05)), (b - (.12 * (b - a) if i < n - 1 else 0), min(z + t, H - .05))]
    return pts


def ruin_tower(ctx, body, plan, center, info, floor):
    """Broken top of a tower: one side fallen lower than the other, in stone-sized blocks."""
    k = ruin_amount(ctx)
    if k <= .02:
        return
    C, H, crenels = ctx.C, info['H'], info.get('crenels') or {}
    top = info['zw'] if crenels else H
    deep = (top - max(floor, .45 * H)) * k
    if deep < .5 * C and not crenels:
        ctx.notes.append('Cima rovinata non applicata: la torre è troppo bassa per rompersi sopra gli incastri.')
        return
    rng = ctx.mason.rng('rovina', ctx.label)
    half = max(plan.reach(a) for a in range(0, 360, 15)) * 1.45 + 6
    turn = rng.random() * math.pi
    c, q = math.cos(turn), math.sin(turn)
    start = -.14 * half * (.4 + .6 * k) if crenels else -half    # the fallen side begins here
    if crenels:
        _fallen_merlons(body, center, info, (c, q), start, top, H)
        start += .75 * ctx.mw + ctx.cw
    if deep < .5 * C:
        return
    n = max(5, min(9, round(2 * half / (1.25 * ctx.mason.stone))))
    w, e = 2 * half / n, .004
    for i in range(n):
        for j in range(n):
            x, y = -half + w * i, -half + w * j
            if max(abs(x + w / 2), abs(y + w / 2)) - w > half / 1.4 or x + w < start + .4 * w:
                continue
            x0 = max(x, start)
            fall = min(1., max(0., .5 + .75 * (x + w / 2) / half)) ** 1.3
            z = min(top - deep * fall - rng.random() * .9 * C * min(1., deep / C), top - .3)
            p = [(x0 - e, y - e), (x + w + e, y - e), (x + w + e, y + w + e), (x0 - e, y + w + e)]
            p = [(center[0] + u * c - v * q, center[1] + u * q + v * c) for u, v in p]
            body.prism('cut', (0, 0, z), (0, 0, 1), (1, 0, 0), polygon(p), H - z + 9, 'rovina')


def _fallen_merlons(body, center, info, axis, start, top, H):
    """Remove whole merlons on the fallen side of a tower (cut from crenel to crenel)."""
    from .structures import _seg_at, _seg_len
    marks = []                              # around the outline: crenel centres and the points between them
    for i, sg in enumerate(info['segs_m']):
        kind, data = info['crenels'].get(i, ('line', []))
        L = _seg_len(sg)
        us = [(a - sg[3]) * sg[2] for a in data] if kind == 'arc' else list(data)
        steps = 6 if sg[0] != 'line' else 1
        got = [(L * k / (steps * (len(us) + 1)), False) for k in range(steps * (len(us) + 1))] + [(u, True) for u in us]
        marks += [(_seg_at(sg, u)[0], cut) for u, cut in sorted(got)]
    first = next((k for k, m in enumerate(marks) if m[1]), None)
    if first is None:
        return
    marks = marks[first:] + marks[:first + 1]
    run = [marks[0][0]]
    for p, cut in marks[1:]:
        run.append(p)
        if not cut:
            continue
        mid = (run[0][0] + run[-1][0]) / 2, (run[0][1] + run[-1][1]) / 2
        if len(run) > 2:
            mid = run[len(run) // 2]
        if mid[0] * axis[0] + mid[1] * axis[1] > start:
            poly = [center] + [(center[0] + 1.3 * x, center[1] + 1.3 * y) for x, y in run]
            clean = [q for k, q in enumerate(poly) if math.dist(q, poly[k - 1]) > 1e-3]
            body.prism('cut', (0, 0, top), (0, 0, 1), (1, 0, 0), polygon(clean), H - top + 9, 'merlo caduto')
        run = [p]


# ---------------------------------------------------------------- structures
def garden_wall(ctx):
    from .relief import polyhedron
    from .structures import Body, STONE, _snap
    s, C, T = ctx.s, ctx.C, ctx.T
    L = _snap(s.length, ctx.M, 2)
    coping = str(ctx.opt('coping', 'stones'))
    cap = 1.15 * C if coping == 'stones' and ruin_amount(ctx) <= .02 else 0.
    H = ctx.H - cap
    if H < 1.5 * C:
        raise ValueError(f'Muretto troppo basso ({s.height} corsi): servono almeno 3 corsi con la copertina di sassi')
    lean = min(.09 * H, .16 * T)                       # dry walls narrow towards the top
    b = Body('Muretto a secco', STONE, 'castle_wall')
    b.prism('add', (-L / 2, 0, 0), (1, 0, 0), (0, 1, 0), polygon([(-T / 2, 0), (T / 2, 0), (T / 2 - lean, H), (-T / 2 + lean, H)]), L, 'muretto')
    ln = math.hypot(lean, H)
    faces = []
    for key, x0, sg in (('gwf', -L / 2, -1), ('gwb', L / 2, 1)):
        faces.append(PlaneFace(key, (x0, sg * T / 2, 0), (-sg, 0, 0), (0, sg * H / ln, lean / ln), 0, H, width=L,
                               up=(0, -sg * lean / ln, H / ln), ext_z=(True, True), depth=T))
    for key, sg in (('gwl', -1), ('gwr', 1)):          # visible ends
        faces.append(PlaneFace(key, (sg * L / 2, -sg * T / 2, 0), (0, sg, 0), (sg, 0, 0), 0, H, depth=T, ext=(True, True),
                               urange=lambda z: (lean * z / H, T - lean * z / H)))
    if cap:
        rng = ctx.mason.rng('copertina')
        half = T / 2 - lean
        n = max(2, round(L / (1.15 * C + .25 * T)))
        w = [1 + .5 * (rng.random() - .5) for _ in range(n)]
        x = -L / 2
        for k in w:
            dx = L * k / sum(w)
            g = min(.25, .04 * dx)
            y0, y1 = -half * (.86 + .12 * rng.random()), half * (.86 + .12 * rng.random())
            p = [(x + g, y0), (x + dx - g, y0), (x + dx - g, y1), (x + g, y1)]
            for _ in range(2):                 # broken corners: no two stones alike
                t = rng.random() * 2 * math.pi
                m = max(math.cos(t) * u + math.sin(t) * v for u, v in p)
                p = CL.clip(p, math.cos(t), math.sin(t), m - .22 * dx * rng.random())
            p = CL.soften(p, .22)
            c = CL.centroid(p)
            top = cap * (.6 + .4 * rng.random()) if k != max(w) else cap
            rings = [[(u, v, H - .6) for u, v in p]]
            for ins, h in ((0, .45), (.1, .8), (.3, 1)):
                rings.append([(c[0] + (1 - ins) * (u - c[0]), c[1] + (1 - ins) * (v - c[1]), H + h * top) for u, v in p])
            b.solid('add', polyhedron(rings), 'sasso di copertina')
            x += dx
    else:
        ruin_wall(ctx, b, [(-L / 2, 0), (L / 2, 0)], [(1, 0)], [(0, -1)], 0.)
    ctx.add(b, faces, split=False, structural=True)
    ctx.notes.append(f'Muretto L = {L:.0f} mm, alto {ctx.H:.0f} mm, spesso {T:.0f} mm alla base e {T - 2 * lean:.0f} mm in cima: '
                     'sta in piedi da solo, senza incastri.')


def wall_arch(ctx):
    from .structures import _snap, _wall_path, _clamp
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    L = max(2 * M, float(s.length)) if ctx.opt('exact_length', False) else _snap(s.length, M, 4)
    b, faces, info = _wall_path(ctx, [(-L / 2, 0), (L / 2, 0)], 'arco', slits=0,
                                ends=('tenon', 'tenon') if s.connector != 'none' else ('none', 'none'))
    top = info['zw'] - 1.6 * C
    side = max(1.4 * M, ctx.dd + M)
    a = _clamp(ctx.opt('door_width', 0.) or .42 * L, 5., L - 2 * side) / 2
    pointed = str(ctx.opt('arch', 'round')) == 'pointed'
    a = min(a, (top - C) / (1.5 if pointed else 1.))
    if a < 2.5:
        raise ValueError('Muro troppo corto o troppo basso per un arco: aumenta la lunghezza o l’altezza')
    r = a * (1.6 if pointed else 1.)
    rise = arch_apex(a, r, 0)
    spring = max(.5 * C, min(top - rise, 1.5 * a))
    prism_uvw(b, 'cut', (0, -T / 2 - 3, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), arch_profile(0, a, r, spring, -1), T + 6, 'arco')
    for f in faces[:2]:
        f.openings.append(Arch(L / 2, a, r, spring, -1))
        f.ringed = True
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f'Muro L = {L:.0f} mm con arco {"acuto" if pointed else "a tutto sesto"} largo {2 * a:.0f} mm e alto {spring + rise:.0f} mm.')
    if s.connector == 'pins':
        ctx.pin_part(2 * len(ctx.pin_levels(info['zt'])))


def rock_base(ctx):
    """Layered cliff as one star-shaped polyhedron r(angle, z): flat foot, flat top, no booleans."""
    from .structures import Body, _clamp
    s, H, C = ctx.s, ctx.H, ctx.C
    R, stretch = s.radius, _clamp(ctx.opt('stretch', 1.25), 1, 3)
    slope = _clamp(ctx.opt('slope', 72.), 45, 85)
    rng = ctx.mason.rng('rupe')
    rough = .35 + .65 * ctx.m.roughness
    size = max(1.3 * ctx.mason.stone, .26 * R)
    n = max(28, min(104, round(2 * math.pi * R * 1.25 / (size * .2))))
    m = max(5, min(20, round(H / (size * .17))))
    # blocks: every point takes the bulge of its nearest seed, the borders become ledges and cracks
    cols, rows = max(5, round(2 * math.pi * R / (1.5 * size))), max(2, round(H / (.8 * size)))
    seeds = [((i + rng.random()) / cols, (j + .15 + .7 * rng.random()) / rows, rng.random()) for i in range(cols) for j in range(-1, rows + 1)]
    big = [(rng.random() * 2 * math.pi, rng.random()) for _ in range(4)]

    def bulge(t, z):
        near = sorted((min(abs(t - a), 1 - abs(t - a)) ** 2 * cols ** 2 + (z / H - b) ** 2 * rows ** 2 * 1.6, k) for a, b, k in seeds)[:2]
        crack = min(1., (math.sqrt(near[1][0]) - math.sqrt(near[0][0])) / .28)
        return near[0][1] * .55 * size * rough - (1 - crack) * .2 * size

    zs = [H * j / m for j in range(m + 1)]
    ang = [2 * math.pi * (i + .3 * (rng.random() - .5)) / n for i in range(n)]
    lay = []
    for j, z in enumerate(zs):
        row = []
        for i, a in enumerate(ang):
            wave = sum((.06 - .012 * k) * R * w * math.sin((k + 2) * a + p) for k, (p, w) in enumerate(big))
            r = R * 1.06 + (H - z) / math.tan(math.radians(slope)) + max(-.03 * R, wave) + max(0., bulge(a / (2 * math.pi) % 1, z)) + .035 * size * rng.random()
            if j:       # printable without supports: at most 45° outwards
                r = min(r, lay[-1][i] + .9 / stretch * (z - zs[j - 1]))
            row.append(max(r, R))
        lay.append(row)
    P = [[cq.Vector(r * stretch * math.cos(a), r * math.sin(a), z) for r, a in zip(row, ang)] for row, z in zip(lay, zs)]

    def tri(*p):
        return cq.Face.makeFromWires(cq.Wire.makePolygon(list(p), close=True))
    fs = [cq.Face.makeFromWires(cq.Wire.makePolygon(P[0][::-1], close=True)), cq.Face.makeFromWires(cq.Wire.makePolygon(P[-1], close=True))]
    for j in range(m):
        for i in range(n):
            a, b_, c, d = P[j][i], P[j][(i + 1) % n], P[j + 1][(i + 1) % n], P[j + 1][i]
            fs += [tri(a, b_, c), tri(a, c, d)] if (i + j) % 2 else [tri(a, b_, d), tri(b_, c, d)]
    solid = cq.Solid.makeSolid(cq.Shell.makeShell(fs))
    if solid.Volume() < 0:
        solid = cq.Solid(solid.wrapped.Reversed())
    b = Body('Rupe rocciosa', '#b5a07c', 'castle_rock')
    b.solid('add', solid, 'rupe')
    ctx.add(b)
    ctx.notes.append(f'Rupe: cima piana di almeno {2 * R * stretch:.0f} × {2 * R:.0f} mm a {H:.0f} mm di altezza. '
                     'Si stampa senza supporti; basta un riempimento basso.')
