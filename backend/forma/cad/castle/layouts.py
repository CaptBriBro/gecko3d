"""Castelli completi: preset, costruzione rapida da un perimetro, strutture piazzate.

Ogni castello è un elenco di posizionamenti (struttura, x, y, rotazione) nello
spazio del mondo: la struttura ha il centro in (x, y) e i muri corrono lungo la
sua X locale (lato esterno verso -Y locale), come in ``structures.py``.
Opzioni lette solo dal layout (mai dai generatori): ``options['z']`` della
struttura = quota di posa in mm (mastio sulla motta, piano superiore delle sale);
``options['mirror']`` = immagine speculare (x -> -x) dello stesso modello.
Opzioni del castello: ``options['build']`` (monolithic / sections / bricks),
``options['parallel']`` (default sì: i modelli diversi e pesanti si generano in
processi paralleli del pool CAD condiviso ``forma.cad.parallel``, le strutture grandi
divise per parti; FORMA_CAD_WORKERS limita i processi), ``options['moat_max_length']`` (tratti di fossato, mm).

Regola di collegamento: i muri sono tagliati ESATTAMENTE tra due sedi,
    lunghezza muro = distanza tra i centri − reach_A − reach_B
(``structures.reach``), così i tenoni entrano nelle sedi delle torri a qualsiasi
angolo. Le torri tonde ruotano con il primo muro: torri uguali (stesso angolo
tra i muri) diventano lo stesso modello, generato una volta sola e riusato.

Fossato (``settings.moat``): anello di tratti dritti e curvi a distanza costante
dal perimetro (le curve sono centrate sulle torri), ponte in pietra davanti alla
porta, pozzetto della pompa sul lato opposto. Acqua in senso antiorario: la
sponda +Y dei tratti (lato castello) guarda sempre il castello.
"""
import json
import math

from ...domain.castle import CastleStructureSettings, CastlePlacement, Masonry
from ..brep_kit import Body, print_layout
from . import structures as ST

MAX_PARTS = 140
EPS = 1e-6


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _unit(v):
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n)


def _ang(v):
    return math.degrees(math.atan2(v[1], v[0]))


def _norm(a):
    a = a % 360
    return 0. if abs(a - 360) < 1e-7 else a


def _r(x, nd=4):
    return round(float(x), nd)


def _area(pts):
    return sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts))) / 2


def _centroid(pts):
    A = _area(pts)
    if abs(A) < EPS:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    cx = cy = 0.
    for i in range(len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        k = x0 * y1 - x1 * y0
        cx += (x0 + x1) * k
        cy += (y0 + y1) * k
    return (cx / (6 * A), cy / (6 * A))


class Placement:
    """One structure placed in the world (z from ``options['z']``)."""

    def __init__(self, st, x=0., y=0., rot=0., z=0., mirror=False):
        self.st, self.x, self.y, self.rot, self.z = st, float(x), float(y), float(rot), float(z)
        self.mirror = bool(mirror)

    def item(self):
        """CastlePlacement dict for the UI (only the fields set explicitly)."""
        sd = self.st.model_dump(mode='json', exclude_unset=True)
        sd['structure'] = self.st.structure
        if self.z:
            sd.setdefault('options', {})['z'] = _r(self.z, 6)
        if self.mirror:
            sd.setdefault('options', {})['mirror'] = True
        return dict(structure=sd, x=_r(self.x, 6), y=_r(self.y, 6), rotation=_r(self.rot, 8))


class Planner:
    """Collects placements; builds structure settings that share the layout masonry/services."""

    def __init__(self, ls, masonry=None):
        self.ls = ls
        self.m = masonry or ls.masonry
        self.M, self.C = self.m.module, self.m.course
        self.items, self.notes = [], []

    def st(self, structure, **kw):
        kw.setdefault('masonry', self.m)
        kw.setdefault('services', self.ls.services)
        opts = {k: v for k, v in kw.pop('options', {}).items() if v is not None}
        st = CastleStructureSettings(structure=structure, options=opts, **kw)
        if self.ls.style:  # castle style: roofs, crenels, arches… where the preset did not choose
            from .styles import style_structure
            st = style_structure(st, self.ls.style)
        return st

    def put(self, st, x, y, rot=0., z=0., mirror=False):
        self.items.append(Placement(st, x, y, _norm(rot) if abs(rot) > EPS else 0., z, mirror))
        return self.items[-1]


# ---------------------------------------------------------------------------
# ring of walls and towers (quick build and presets)
# ---------------------------------------------------------------------------
class Ring:
    """Walls on the edges of a perimeter, towers on the vertices, optional gatehouse."""

    def __init__(self, P, pts, closed=True, tower='round_tower', tower_radius=30., tower_extra=4, wall_height=16,
                 thickness=2, gate_edge=0, every=0., mid_tower=None, gate_width=None, tower_kw=None, wall_kw=None):
        self.P = P
        pts = [(float(x), float(y)) for x, y in pts]
        clean = []
        for p in pts:  # drop repeated points
            if not clean or math.dist(clean[-1], p) > EPS:
                clean.append(p)
        if closed and len(clean) > 2 and math.dist(clean[0], clean[-1]) < EPS:
            clean.pop()
        if len(clean) < 2 or (closed and len(clean) < 3):
            raise ValueError('Perimetro: servono almeno 2 punti (3 per un recinto chiuso)')
        n_edges = len(clean) if closed else len(clean) - 1
        if closed and _area(clean) < 0:  # make it counter-clockwise: outside = right of travel
            clean = clean[::-1]
            if gate_edge >= 0:
                gate_edge = (n_edges - 2 - gate_edge) % n_edges
        self.pts, self.closed, self.n = clean, closed, n_edges
        self.gate_edge = gate_edge if 0 <= gate_edge < n_edges else -1
        if gate_edge >= n_edges:
            P.notes.append(f'Lato della porta {gate_edge} inesistente: porta non aggiunta.')
        self.tower, self.tr, self.extra = tower, float(tower_radius), int(tower_extra)
        self.wh, self.th = int(wall_height), int(thickness)
        self.every, self.mid = float(every), mid_tower or 'round_tower'
        self.gate_width = gate_width
        self.tower_kw, self.wall_kw = dict(tower_kw or {}), dict(wall_kw or {})
        M, C = P.M, P.C
        # receivers as tall as the wall tenons (walk level of the wall)
        pc = (4 if self.wh >= 10 else 3) if self.wall_kw.get('crenellations', True) and self.wh >= 6 else 0
        self.rc = int(max(1, min(8, self.wh - pc)))
        self.wall_reach = {}
        self.vertex = [None] * len(clean)
        self.max_reach = 0.

    # -- nodes -----------------------------------------------------------
    def _common(self):
        return dict(thickness=self.th)

    def _tower_settings(self, kind, rel_sides, door, height, radius=None):
        P, M = self.P, self.P.M
        r = radius or self.tr
        opts = dict(sides=','.join(f'{_r(a, 4):g}' for a in rel_sides) or 'none', receiver_courses=self.rc,
                    door_side=None if door is None else f'{_r(door, 4):g}')
        opts.update(self.tower_kw.get('options', {}))
        kw = {k: v for k, v in self.tower_kw.items() if k != 'options'}
        if kind in ('round_tower', 'd_tower'):
            dims = dict(radius=r) if kind == 'round_tower' else dict(width=2 * r)
        else:
            dims = dict(width=2 * r)
        return P.st(kind, height=height, options=opts, **dims, **self._common(), **kw)

    def _corner_node(self, i):
        """Structure placed on vertex i -> (settings, rotation, reach_next, reach_prev)."""
        P, pts, n = self.P, self.pts, len(self.pts)
        has_prev = self.closed or i > 0
        has_next = self.closed or i < n - 1
        a_next = _ang((pts[(i + 1) % n][0] - pts[i][0], pts[(i + 1) % n][1] - pts[i][1])) if has_next else None
        a_prev = _ang((pts[i - 1][0] - pts[i][0], pts[i - 1][1] - pts[i][1])) if has_prev else None
        base = a_next if a_next is not None else _norm(a_prev + 180)
        rel_prev = _norm(a_prev - base) if a_prev is not None else None
        sides = [0.] if a_next is not None else []
        if rel_prev is not None:
            sides.append(rel_prev)
        # interior direction (left of travel) for the door
        if a_next is not None and a_prev is not None:
            turn = (a_next - (a_prev + 180) + 180) % 360 - 180     # >0 left (convex for CCW)
            bis = _norm(rel_prev / 2) if turn >= 0 else _norm(rel_prev / 2 + 180)
            if abs(turn) < 1e-7:
                bis = 90.
        else:
            turn, bis = 0., 90. if a_next is not None else 270.
        door = bis
        height = self.wh + self.extra
        kind = self.tower
        if kind == 'none':
            ang = 180 - turn
            if has_prev and has_next and 45 <= ang <= 175 and turn > 0:
                L = 4 * P.M
                st = P.st('wall_corner', length=L, height=self.wh, options=dict(angle=_r(ang, 6), ends='slot', exact_length=True,
                                                                              receiver_courses=self.rc), **self._common(), **self.wall_kw)
                return st, _norm(a_prev + 180), L, L
            if has_prev and has_next and abs(turn) < 1e-7:
                kind = 'round_tower'
                P.notes.append(f'Vertice {i + 1} allineato: torretta tonda al posto dello spigolo.')
            else:
                kind = 'round_tower'
                P.notes.append(f'Vertice {i + 1}: angolo non adatto a uno spigolo semplice, uso una torre tonda.')
        if kind == 'square_tower' and not all(abs(((s + 45) % 90) - 45) < 1e-6 for s in sides):
            P.notes.append(f'Vertice {i + 1}: torre quadrata solo con muri a 90°, uso una torre tonda.')
            kind = 'round_tower'
        if kind == 'corner_tower' and not all(abs(((s + 22.5) % 45) - 22.5) < 1e-6 for s in sides):
            P.notes.append(f"Vertice {i + 1}: torre d'angolo ottagonale solo con muri a multipli di 45°, uso una torre tonda.")
            kind = 'round_tower'
        if kind not in ('round_tower', 'square_tower', 'corner_tower'):
            if kind != 'round_tower':
                P.notes.append(f'Torre «{kind}» non adatta ai vertici: uso una torre tonda.')
            kind = 'round_tower'
        if kind != 'round_tower':  # square/octagonal: doors must sit on a face
            step = 90 if kind == 'square_tower' else 45
            door = _norm(round(door / step) * step)
        st = self._tower_settings(kind, sides, door, height)
        rn = ST.reach(st, '0') if a_next is not None else 0.
        rp = ST.reach(st, f'{rel_prev:g}') if rel_prev is not None else 0.
        self.max_reach = max(self.max_reach, rn, rp, self.tr)
        return st, base, rn, rp

    def _gate_settings(self, width=None):
        P, M = self.P, self.P.M
        W = width or self.gate_width or 9 * M
        return P.st('gatehouse', width=W, height=max(self.wh + 2, 10),
                    options=dict(sides='E,W', receiver_courses=self.rc), **self._common())

    def _mid_settings(self, kind):
        if kind == 'd_tower':
            return self._tower_settings('d_tower', [0., 180.], None, self.wh + self.extra, radius=self.tr)
        return self._tower_settings('round_tower', [0., 180.], 90., self.wh + self.extra, radius=self.tr * .8)

    def _wall(self, L):
        P = self.P
        if L < 2 * P.M - 1e-6:
            raise ValueError(f'Muro troppo corto ({L:.1f} mm, minimo {2 * P.M:.0f}): allarga il perimetro o riduci torri/porta')
        kw = dict(self.wall_kw)
        opts = dict(exact_length=True, receiver_courses=self.rc)
        opts.update(kw.pop('options', {}))
        return P.st('wall', length=float(L), height=self.wh, options=opts, **self._common(), **kw)

    # -- build the plan --------------------------------------------------
    def plan(self):
        P, pts, n = self.P, self.pts, len(self.pts)
        nodes = [self._corner_node(i) for i in range(n)]
        for i, (st, rot, _, _) in enumerate(nodes):
            P.put(st, pts[i][0], pts[i][1], rot)
        self.gate = None
        for e in range(self.n):
            a, b = pts[e], pts[(e + 1) % n]
            d = _unit((b[0] - a[0], b[1] - a[1]))
            E = math.dist(a, b)
            rot = _ang(d)
            u0, u1 = nodes[e][2], E - nodes[(e + 1) % n][3]
            spans = [(u0, u1)]
            if e == self.gate_edge:
                gs = self._gate_settings()
                ug = (u0 + u1) / 2
                wr = ST.reach(gs, 'E')
                if ug - wr - u0 < 2 * P.M or u1 - ug - wr < 2 * P.M:
                    # short edge: narrow the gatehouse (whole modules) so a 2-module wall still fits on each side
                    W_fit = math.floor((u1 - u0 - 4 * P.M) / P.M + 1e-6) * P.M
                    w_min = ST.gate_min_width(gs)
                    if W_fit < w_min - 1e-6:
                        raise ValueError(f'Lato della porta troppo corto per porta e muri ({u1 - u0:.0f} mm liberi tra le torri, '
                                         f'servono almeno {w_min + 4 * P.M:.0f} mm): allunga il lato, riduci il raggio delle '
                                         'torri o lo spessore delle mura, oppure scegli un altro lato')
                    gs = self._gate_settings(W_fit)
                    wr = ST.reach(gs, 'E')
                    P.notes.append(f'Porta ristretta a {W_fit:.0f} mm di larghezza per stare sul lato {e} '
                                   f'({u1 - u0:.0f} mm liberi tra le torri).')
                P.put(gs, a[0] + d[0] * ug, a[1] + d[1] * ug, rot)
                self.gate = dict(settings=gs, u=ug, edge=e, p=(a[0] + d[0] * ug, a[1] + d[1] * ug), rot=rot)
                spans = [(u0, ug - wr), (ug + wr, u1)]
            for s0, s1 in spans:
                self._span(a, d, rot, s0, s1, e)
        return self

    def _span(self, a, d, rot, s0, s1, e):
        P = self.P
        L = s1 - s0
        k = 1
        mid = None
        if self.every > 0:
            mid = self._mid_settings(self.mid)
            rm = ST.reach(mid, 'E')
            k = max(1, math.ceil((L - 1e-6) / self.every))
            while k > 1 and (L - (k - 1) * 2 * rm) / k < 4 * P.M:
                k -= 1
        if k == 1:
            u = (s0 + s1) / 2
            P.put(self._wall(L), a[0] + d[0] * u, a[1] + d[1] * u, rot)
            return
        rm = ST.reach(mid, 'E')
        lw = (L - (k - 1) * 2 * rm) / k
        u = s0
        for j in range(k):
            c = u + lw / 2
            P.put(self._wall(lw), a[0] + d[0] * c, a[1] + d[1] * c, rot)
            u += lw
            if j < k - 1:
                c = u + rm
                P.put(mid, a[0] + d[0] * c, a[1] + d[1] * c, rot)
                self.max_reach = max(self.max_reach, ST.reach(mid, 'S'))
                u += 2 * rm


# ---------------------------------------------------------------------------
# moat ring
# ---------------------------------------------------------------------------
def _moat_ring(P, ring):
    """Moat segments around a closed CCW ring: straights + curves centred on the vertices."""
    from .moat import Section
    ls, pts, n = P.ls, ring.pts, len(ring.pts)
    if not ring.closed:
        P.notes.append('Fossato: disponibile solo per perimetri chiusi.')
        return
    base = P.st('moat_straight', moat=ls.moat_settings)
    sec = Section(base)
    Wt, M = sec.Wt, P.M
    gap = M
    front = 0.
    if ring.gate:
        ctx = ST.Ctx(ST.resolve(ring.gate['settings']))
        G = ST._gate_dims(ctx)
        front = G['D'] / 2 + (G['apex'] - ctx.c - G['za'])  # gatehouse front + lowered drawbridge
    d = max(ring.max_reach, front, ring.th * M) + gap + Wt / 2
    d = M * math.ceil(d / M - 1e-9)
    Rc = Wt / 2 + M
    lmin = 2 * M + 2 * 4. + 4. + 1e-6
    lmax = float(ls.options.get('moat_max_length', 240.))
    # turn at every vertex and consumed lengths
    turns, cons = [], []
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        t = (_ang((c[0] - b[0], c[1] - b[1])) - _ang((b[0] - a[0], b[1] - a[1])) + 180) % 360 - 180
        if abs(t) < 1e-7:
            t = 0.
        elif abs(t) < 5:
            P.notes.append(f'Fossato non aggiunto: al vertice {i + 1} il perimetro gira di {abs(t):.1f}° (minimo 5°, oppure allinea i punti).')
            return
        turns.append(t)
        cons.append(0. if t >= 0 else (d + Rc) * math.tan(math.radians(-t) / 2))
    sump = P.st('moat_pump_sump', moat=ls.moat_settings)
    sump_len = None
    edges = list(range(n))
    sump_edge = (ring.gate['edge'] + n // 2) % n if ring.gate else max(edges, key=lambda e: math.dist(pts[e], pts[(e + 1) % n]))
    if ring.gate and sump_edge == ring.gate['edge']:
        sump_edge = None
    segs = []  # (settings, x, y, rot)
    for e in range(n):
        a, b = pts[e], pts[(e + 1) % n]
        dd = _unit((b[0] - a[0], b[1] - a[1]))
        nr = (dd[1], -dd[0])                               # outward (right of travel)
        rot = _ang(dd)
        E = math.dist(a, b)
        s0, s1 = cons[e], E - cons[(e + 1) % n]
        if s1 - s0 < lmin:
            P.notes.append('Fossato non aggiunto: un lato è troppo corto per un tratto di fossato.')
            return
        special = None
        if ring.gate and e == ring.gate['edge']:
            bw = max(2 * M, min(ring.gate['settings'].width * .6, ring.gate['settings'].width - 2 * M))
            Lc = max(96., M * math.ceil((bw + 2 * M + 2 * 4 + 6) / M))
            special = ('moat_bridge_crossing', ring.gate['u'], Lc, dict(landing='arch', bridge_width=_r(bw, 3)))
        elif e == sump_edge:
            if sump_len is None:
                from .moat import build_spec
                sump_len = build_spec(sump).info['length']
            special = ('moat_pump_sump', (s0 + s1) / 2, sump_len, None)
        pieces = []  # (u_start, length, kind, options)
        if special:
            kind, uc, Ls, opts = special
            ua, ub = uc - Ls / 2, uc + Ls / 2
            if ua - s0 < lmin and ua - s0 > 1e-6:
                ua = s0 if kind != 'moat_bridge_crossing' else ua
            if kind == 'moat_bridge_crossing':
                # keep the bridge centred on the gate: grow it symmetrically to absorb short leftovers
                lo, hi = ua - s0, s1 - ub
                grow = 0.
                for left in (lo, hi):
                    if 1e-6 < left - grow < lmin:
                        grow = left
                ua, ub = ua - grow, ub + grow
                if ua < s0 - 1e-6 or ub > s1 + 1e-6 or (1e-6 < ua - s0 < lmin) or (1e-6 < s1 - ub < lmin):
                    P.notes.append('Fossato: il ponte non entra centrato sulla porta, ponte al centro del lato.')
                    ua, ub = (s0 + s1) / 2 - Ls / 2, (s0 + s1) / 2 + Ls / 2
                opts = dict(opts, bridge_width=min(opts['bridge_width'], ub - ua - 2 * 4 - 4 - 1))
            else:
                if 1e-6 < ua - s0 < lmin:
                    ua, ub = s0, s0 + Ls
                if 1e-6 < s1 - ub < lmin:
                    ua, ub = s1 - Ls, s1
            if ua < s0 - 1e-6 or ub > s1 + 1e-6:
                P.notes.append(f'Fossato: «{kind}» non entra nel lato {e + 1}, sostituito da un tratto dritto.')
                special = None
            else:
                pieces += _straights(s0, ua, lmax)
                pieces.append((ua, ub - ua, kind, opts))
                pieces += _straights(ub, s1, lmax)
        if not special:
            pieces = _straights(s0, s1, lmax)
        for u, L, kind, opts in pieces:
            q = (a[0] + dd[0] * u + nr[0] * d, a[1] + dd[1] * u + nr[1] * d)
            kw = dict(moat=ls.moat_settings)
            if kind != 'moat_pump_sump':
                kw['length'] = _r(L, 4)
            st = P.st(kind, options=opts or {}, **kw)
            segs.append((st, q, rot))
        # curve at vertex e+1
        t = turns[(e + 1) % n]
        if t:
            q = (a[0] + dd[0] * s1 + nr[0] * d, a[1] + dd[1] * s1 + nr[1] * d)
            st = P.st('moat_curve', radius=_r(d if t > 0 else Rc, 4), moat=ls.moat_settings,
                      options=dict(angle=_r(abs(t), 6), turn='left' if t > 0 else 'right'))
            segs.append((st, q, rot))
    for st, q, rot in segs:
        P.put(st, q[0], q[1], rot)
    P.notes.append(f'Fossato: {len(segs)} tratti a {d:.0f} mm dal perimetro (asse), larghezza totale {Wt:.0f} mm; '
                   'acqua in senso antiorario, ponte in pietra davanti alla porta, pozzetto pompa sul lato opposto.')


def _straights(u0, u1, lmax):
    L = u1 - u0
    if L <= 1e-6:
        return []
    k = max(1, math.ceil(L / lmax - 1e-9))
    return [(u0 + j * L / k, L / k, 'moat_straight', None) for j in range(k)]


# ---------------------------------------------------------------------------
# presets
# ---------------------------------------------------------------------------
def _rect(w, h):
    return [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]


def _snapv(x, M, lo=1):
    return max(lo, round(x / M)) * M


def _ring_preset(P, S, pts, keep=False, every=0., tower='round_tower', mid='round_tower', radius=None, wall_height=12,
                 extra=6, **kw):
    M = P.M
    r = radius or max(2 * M, _snapv(.12 * S, M / 2))
    ring = Ring(P, pts, True, tower, r, extra, wall_height, 2, 0, every, mid, **kw).plan()
    if keep:
        _keep(P, ring, wall_height + extra + 10)
    return ring


def _keep(P, ring, height, round_=False):
    M = P.M
    c = _centroid(ring.pts)
    inr = min(_dist_line(c, ring.pts[i], ring.pts[(i + 1) % len(ring.pts)]) for i in range(len(ring.pts)))
    room = inr - ring.th * M / 2 - 2 * M
    W = _snapv(min(.75 * room * 2 / 1.4, 14 * M), M)
    if W < 6 * M:
        P.notes.append('Mastio non aggiunto: il cortile è troppo piccolo.')
        return None
    st = P.st('round_keep' if round_ else 'keep', **(dict(radius=W / 2) if round_ else dict(width=W)), height=height,
              thickness=ring.th, options=dict(door_side='S', sides='none'))
    return P.put(st, c[0], c[1], 0.)


def _dist_line(p, a, b):
    d = _unit((b[0] - a[0], b[1] - a[1]))
    return abs((p[0] - a[0]) * d[1] - (p[1] - a[1]) * d[0])


def _p_square(P, S):
    return _ring_preset(P, S, _rect(S, S))


def _p_keep(P, S):
    return _ring_preset(P, S, _rect(S, .8 * S), keep=True, tower='square_tower', wall_height=12, extra=6)


def _p_motte(P, S):
    M, C = P.M, P.C
    w, h = S, .55 * S
    pts = [(-w / 2, -S / 2), (w / 2, -S / 2), (w / 2, -S / 2 + h), (-w / 2, -S / 2 + h)]
    ring = _ring_preset(P, S, pts, tower='round_tower', wall_height=10, extra=4, radius=max(2 * M, _snapv(.09 * S, M / 2)))
    rk = max(5 * M, _snapv(.13 * S, M / 2))
    hm = 8
    rt = rk + 2 * M
    yb = -S / 2 + h
    rb = rt + hm * C / math.tan(math.radians(35))
    yc = yb + ring.max_reach + rb + M
    P.put(P.st('motte', radius=rt, height=hm), 0, yc, 0)
    P.put(P.st('round_keep', radius=rk, height=26, thickness=2, options=dict(sides='none', door_side='S', floor_courses=8)),
          0, yc, 0, z=hm * C)
    P.notes.append('Motta e castello: il torrione si posa sulla sommità piana della motta (quota = altezza della motta).')
    return ring


def _p_watch(P, S):
    M, C = P.M, P.C
    r = max(3 * M, _snapv(.22 * S, M / 2))
    hm = 6
    P.put(P.st('motte', radius=r + 2 * M, height=hm), 0, 0, 0)
    P.put(P.st('round_tower', radius=r, height=30, roof='cone', arrow_slits=4,
               options=dict(sides='none', door_side='S', flag=True)), 0, 0, 0, z=hm * C)


def _p_city(P, S):
    M = P.M
    r = max(2 * M, _snapv(.07 * S, M / 2))
    ring = Ring(P, [(-S / 2, 0), (S / 2, 0)], False, 'round_tower', r, 6, 14, 2, 0, every=S * .3, mid_tower='d_tower').plan()
    return ring


def _habitat_masonry(ls, S):
    m = ls.masonry
    if 'module' in m.model_fields_set or 'course' in m.model_fields_set:
        return m
    C = max(2., min(30., round(S / 75 * 2) / 2))
    return m.model_copy(update=dict(module=max(3., min(40., round(1.25 * C * 2) / 2)), course=C))


def _p_habitat(P, S):
    """Hamster-habitat castle: 3 bays (two-storey halls + central keep), side round towers, keys, tube ports."""
    M, C = P.M, P.C
    U = S / 60.                                   # 60 units across the front
    q = P.ls.quick                                # optional overrides from the guided UI
    qs = q.model_fields_set if q is not None else set()
    th = q.wall_thickness if 'wall_thickness' in qs else 2
    R = float(q.tower_radius) if 'tower_radius' in qs else _snapv(5 * U, M / 2)
    R = max(R, th * M + M)                        # room for the receiver pad
    hh = max(8, int(q.wall_height)) if 'wall_height' in qs else 14   # hall storey height (courses)
    Wk = _snapv(16 * U, M)
    Wh = _snapv((S - 4 * R - Wk) / 2, M, 6)
    if Wh < max(6 * M, 2 * th * M + 4 * M):       # big towers: shrink the keep first
        Wk = max(_snapv(8 * U, M), 2 * th * M + 6 * M)
        Wh = _snapv((S - 4 * R - Wk) / 2, M, 6)
    if S - 4 * R - Wk - 2 * Wh < -M or Wh < 2 * th * M + 2 * M:
        raise ValueError(f'Castello habitat: torri di raggio {R:.0f} mm troppo grandi per {S:.0f} mm di fronte; '
                         'riduci il raggio delle torri o allarga il castello')
    D = _snapv(12 * U, M, 4)
    rc = min(8, hh - 1)
    xs = [-(Wk / 2 + Wh + R), -(Wk / 2 + Wh / 2), 0., Wk / 2 + Wh / 2, Wk / 2 + Wh + R]
    tube = str(P.ls.options.get('tube_port_sides', 'N'))
    T = th * M
    decor = str(P.ls.options.get('decor', True)).lower() not in ('0', 'false', 'no')
    tube_d, flange = 55., 55. + 2 * 9.                # standard habitat tube, habitat_tube_port flange
    hole = tube_d + 2 * 2.8                          # «foro nel muro» of habitat_tube_port (Ø + 2·(clearance+wall))
    ports = decor and R - T > hole / 2 + 2 and tube != 'none'
    topts = dict(sides='E', door_side='S', receiver_courses=rc, tube_port_sides=tube if (ports or not decor) else 'none', flag=True,
                 habitat=True)
    if ports:
        topts.update(tube_diameter=hole - 2 * .2, tube_seat=flange + 1)
    tower = P.st('round_tower', radius=R, height=2 * hh + 4, roof='cone', arrow_slits=3, windows=1, thickness=th,
                 options=topts)
    P.put(tower, xs[0], 0, 0)
    P.put(tower, xs[4], 0, 0, mirror=True)      # mirror image: one model for both towers
    for sg in (-1, 1):
        x = xs[2 + sg]
        P.put(P.st('arcade_hall', width=Wh, length=D, height=hh, crenellations=False, thickness=th,
                   options=dict(sides='E,W', receiver_courses=rc)), x, 0, 0)   # arch: round by default, or the castle style
        P.put(P.st('arcade_hall', width=Wh, length=D, height=hh, crenellations=True, thickness=th,
                   options=dict(sides='none')), x, 0, 0, z=hh * C)
    P.put(P.st('keep', width=Wk, height=2 * hh + 8, windows=1, door=False, roof='pyramid', thickness=th,
               options=dict(sides='E,W', front_arch=True, floor_courses=max(4, hh // 2), receiver_courses=rc)), 0, 0, 0)
    key = P.st('dovetail_key', height=rc, thickness=th)
    for x in (-(Wk / 2 + Wh), -Wk / 2, Wk / 2, Wk / 2 + Wh):
        P.put(key, x, 0, 0)
    if decor:
        _habitat_decor(P, R=R, T=T, Wk=Wk, Wh=Wh, D=D, hh=hh, xs=xs, ports=ports, hole=hole, flange=flange, tube_d=tube_d)
    P.notes.append(f'Castello habitat {S:.0f} mm di fronte: sale a due piani impilate con perni, mastio centrale con arco, '
                   f'torri con porte tubo sul retro ({tube}); chiavi a farfalla tra i corpi affiancati.')


def _habitat_decor(P, R, T, Wk, Wh, D, hh, xs, ports, hole, flange, tube_d):
    """Decor of the habitat castle (decor.py pieces placed as items, like the reference photos):
    lanterns beside the hall arches, banners on the keep and towers, flanged tube ports with gold
    collars on the back of the towers, wooden balconies in front of the upper halls."""
    M, C = P.M, P.C
    # tube ports: flange on the flat seat cut in the tower, spigot through the wall, socket outside
    if ports:
        seat = (flange + 1) / 2
        depth = R - math.sqrt(R * R - seat * seat)
        zc = hole / 2 - .2 + 2 * C                     # same rule as the tower (tube_port_z = 0)
        port = P.st('habitat_tube_port', thickness=T / M,
                    options=dict(tube_diameter=tube_d, wall_thickness=_r(T - depth, 4), collar=True))
        for x in (xs[0], xs[4]):
            P.put(port, x, R - depth, 180., z=zc)
    # lanterns on the piers of the lower halls (beside the big arches)
    lantern = P.st('decor_lantern', options=dict(size=_r(2.8 * M, 3)))
    zl = round(hh * .55) * C
    for sg in (-1, 1):
        for x in (Wk / 2 + T / 2, Wk / 2 + Wh - T / 2):
            P.put(lantern, sg * x, -D / 2, 0., z=zl)
    # wooden balconies in front of the upper halls
    bal = P.st('decor_balcony', length=_r(Wh - T, 3), width=_r(2.5 * M, 3),
               options=dict(rail_height=_r(2.5 * M, 3), post_every=_r(3 * M, 3)))
    for sg in (-1, 1):
        P.put(bal, sg * (Wk / 2 + Wh / 2), -D / 2, 0., z=hh * C)
    # banners hanging under the parapets of the keep and of the towers (sizes of the reference photos)
    k = M / 20.                                       # habitat scale (module 20 mm at 120 cm)
    def banner_of(w, l):
        return P.st('decor_banner', width=_r(max(20., min(120., w * k)), 3), length=_r(min(300., l * k), 3),
                    options=dict(end='swallow', wave=_r(2.4 * k, 3), emblem_part=True))
    kb = banner_of(60., 200.)
    zk = (2 * hh + 8 - 4) * C - C - kb.length
    for sg in (-1, 1):
        P.put(kb, sg * (Wk / 2 - max(2.5 * M, kb.width / 2 + T)), -Wk / 2, 0., z=zk)
    tb = banner_of(50., 160.)
    hook = tb.width / 2 + 6.7                          # outer edge of the wall hooks: seated on the curved wall
    zt = (2 * hh + 4 - 4) * C - C - tb.length
    for x in (xs[0], xs[4]):
        P.put(tb, x, -math.sqrt(max(R * R - hook * hook, 0.)), 0., z=zt)


def _p_quick(P, S, q=None):
    from ...domain.castle import QuickBuild
    if q is None:
        q = QuickBuild(perimeter=_rect(S, .75 * S))
    M = P.M
    pts = [(_snapv(x, M, -10 ** 6), _snapv(y, M, -10 ** 6)) for x, y in q.perimeter]
    ring = Ring(P, pts, q.closed, q.tower, q.tower_radius, q.tower_extra_courses, q.wall_height, q.wall_thickness,
                q.gate_edge, q.long_wall_tower_every).plan()
    if q.keep and q.closed:
        _keep(P, ring, q.wall_height + q.tower_extra_courses + 10)
    return ring


def _preset(id, label, description, fn, size, items=True):
    return dict(id=id, label=label, description=description, defaults=dict(size=size), _fn=fn, _items=items)


_PRESETS = [
    _preset('square_castle', 'Castello quadrato', 'Recinto quadrato con quattro torri tonde e porta fortificata con ponte levatoio.',
            _p_square, 240),
    _preset('castle_with_keep', 'Castello con mastio', 'Recinto rettangolare con torri quadrate, porta e mastio a livelli al centro.',
            _p_keep, 320),
    _preset('motte_bailey', 'Motta e cortile', 'Cortile murato con porta e, dietro, la motta con il torrione tondo.', _p_motte, 300),
    _preset('watch_tower', 'Torre di guardia', 'Torre tonda alta con tetto conico e bandiera, su una piccola motta.', _p_watch, 160),
    _preset('city_wall_segment', 'Tratto di mura cittadine', 'Mura dritte con porta centrale, torri tonde alle estremità e torri a D.',
            _p_city, 480),
    _preset('habitat_castle', 'Castello habitat (criceti)', 'Fronte a tre campate su due piani: sale ad arco impilabili, mastio '
            'centrale con grande arco, torri tonde con tetto conico e porte per i tubi. Circa 120 × 50 cm alla misura predefinita.',
            _p_habitat, 1200),
    _preset('quick', 'Costruzione rapida', 'Disegna il perimetro: muri sui lati tagliati esatti, torri sui vertici, porta sul lato scelto, '
            'mastio e fossato opzionali.', _p_quick, 320),
]
_BY_ID = {p['id']: p for p in _PRESETS}


def _planner(ls, preset, size):
    m = _habitat_masonry(ls, size) if preset == 'habitat_castle' else None
    return Planner(ls, m)


def plan_layout(settings):
    """-> (Planner with placements, ring or None) without building any geometry."""
    ls = settings
    preset = ls.preset
    if preset not in _BY_ID and preset != 'custom':
        raise ValueError(f'Preset sconosciuto «{preset}». Disponibili: ' + ', '.join(_BY_ID))
    # size not chosen by the user: the preset's own default (e.g. 1200 mm for the habitat castle)
    S = float(ls.size if 'size' in ls.model_fields_set or preset not in _BY_ID else _BY_ID[preset]['defaults']['size'])
    P = _planner(ls, preset, S)
    ring = None
    if preset == 'quick':
        ring = _p_quick(P, S, ls.quick)
    elif preset != 'custom' and not ls.items:
        ring = _BY_ID[preset]['_fn'](P, S)
    for it in ls.items:  # placed items: in addition to quick, otherwise they replace the preset
        st = it.structure
        upd = {}
        if 'masonry' not in st.model_fields_set and not st.structure.startswith(('decor_', 'habitat_')):
            upd['masonry'] = P.m
        if 'services' not in st.model_fields_set:
            upd['services'] = ls.services
        if upd:
            st2 = st.model_copy(update=upd)
            st2.__pydantic_fields_set__ = set(st.model_fields_set) | set(upd)
            st = st2
        mir = str(st.options.get('mirror', '')).lower() in ('1', 'true', 'yes')
        P.items.append(Placement(st, it.x, it.y, it.rotation, float(st.options.get('z', 0) or 0), mir))
    if not P.items:
        raise ValueError('Castello vuoto: scegli un preset o aggiungi delle strutture')
    if ls.moat and isinstance(ring, Ring):
        _moat_ring(P, ring)
    elif ls.moat:
        P.notes.append('Fossato automatico disponibile per i castelli con recinto chiuso (preset a recinto o costruzione rapida).')
    return P, ring


# catalogue entries: JSON-ready, each with the placements of its default castle
PRESETS = []
for _p in _PRESETS:
    _d = {k: v for k, v in _p.items() if not k.startswith('_')}
    _d['defaults'] = dict(_d['defaults'])
    try:
        from ...domain.castle import CastleLayoutSettings as _LS
        _pl, _ = plan_layout(_LS(preset=_p['id'], size=_p['defaults']['size']))
        _d['defaults']['items'] = [x.item() for x in _pl.items]
    except Exception:  # pragma: no cover - keep the catalogue usable
        _d['defaults']['items'] = []
    if _p['id'] == 'quick':
        _d['defaults']['quick'] = dict(perimeter=[list(p) for p in _rect(320, 240)])
    PRESETS.append(_d)


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
MAX_COLOURED = 24    # bigger castles keep bricks and bare stones fused to the walls (part limit of a scene)
_LAYOUT_ONLY = ('z', 'mirror')   # placement options read by the layout, never by the builders


def _mirror_mesh(src, dst):
    """Preview mesh of the mirror image = mirrored mesh of the source (no re-meshing)."""
    from .. import mesh_cache
    m = mesh_cache.peek(src)
    if m is not None:
        mesh_cache.put(dst, m[0] * (-1., 1., 1.), m[1][:, (0, 2, 1)])


def _mirrored(parts):
    """Mirror image of a built structure across its local YZ plane (x -> -x), exact.

    For a part posed T = Trans(x,y,z)·Rz(c)·Ry(b)·Rx(a): Mx·T = Trans(-x,y,z)·Rz(-c)·Ry(-b)·Rx(a)·Mx,
    so each part keeps its own shape mirrored in its local frame."""
    out = []
    for p in parts:
        q = dict(p)
        q['_shape'] = p['_shape'].mirror('YZ')
        _mirror_mesh(p['_shape'], q['_shape'])
        x, y, z = p.get('position', (0, 0, 0))
        rx, ry, rz = p.get('rotation', (0, 0, 0))
        q['position'] = [-float(x), float(y), float(z)]
        q['rotation'] = [float(rx), -float(ry), -float(rz)]
        out.append(q)
    return out


def _key(st):
    opts = {k: v for k, v in st.options.items() if k not in _LAYOUT_ONLY}
    d = st.model_dump(mode='json')
    d['options'] = opts
    d['_set'] = sorted(st.model_fields_set)
    return json.dumps(d, sort_keys=True)


def _run(st):
    from . import run_command
    return run_command(_clean(st))


def _copy_part(p):
    h = Body(p.get('name', 'Parte'), p.get('color', ST.STONE), p.get('mechanical_role', 'castle'))
    h._shape = p['_shape']
    out = h.part()
    for k, v in p.items():
        if k not in out and k not in ('_shape', 'id'):
            out[k] = v
    out['position'] = list(map(float, p.get('position', (0, 0, 0))))
    out['rotation'] = list(map(float, p.get('rotation', (0, 0, 0))))
    out['assembly_pose'] = {'position': out['position'], 'rotation': list(out['rotation'])}
    return out


def _compose(part, pl):
    """World pose = placement ∘ part pose (rotation about Z, then translation)."""
    x, y, z = part.get('position', (0, 0, 0))
    rx, ry, rz = part.get('rotation', (0, 0, 0))
    t = math.radians(pl.rot)
    c, s = math.cos(t), math.sin(t)
    X, Y, Z = pl.x + c * x - s * y, pl.y + s * x + c * y, pl.z + z
    yaw = math.degrees(rz) + pl.rot
    part['position'] = [float(X), float(Y), float(Z)]
    part['rotation'] = [float(rx), float(ry), math.radians(yaw)]
    part['assembly_pose'] = {'position': part['position'], 'rotation': list(part['rotation'])}
    return part


_COMPASS = ['est', 'nord-est', 'nord', 'nord-ovest', 'ovest', 'sud-ovest', 'sud', 'sud-est']


def _label(st, pl, cx, cy):
    """Italian progress label, e.g. 'Torre tonda nord-est'."""
    spec = ST._BY_ID.get(ST.ALIASES.get(st.structure, st.structure))
    name = spec['label'] if spec else st.structure.replace('_', ' ').capitalize()
    dx, dy = pl.x - cx, pl.y - cy
    if math.hypot(dx, dy) < 1:
        return f'{name} centrale'
    return f'{name} {_COMPASS[int(((math.degrees(math.atan2(dy, dx)) + 22.5) % 360) // 45)]}'


_LIGHT = ('dovetail_key', 'door', 'portcullis', 'drawbridge', 'floor_tile', 'motte', 'stairs', 'crenel_cap')


def _workers(ls, jobs):
    """Worker processes for the distinct heavy models (0 = build here, one after the other).

    The pool is the shared CAD pool (``forma.cad.parallel``: FORMA_CAD_WORKERS, alias
    FORMA_CASTLE_WORKERS); this only decides whether a castle is worth parallelising."""
    from .. import parallel
    if str(ls.options.get('parallel', True)).lower() in ('0', 'false', 'no'):
        return 0
    heavy = sum(_SPLIT.get(ST.ALIASES.get(st.structure, st.structure), 1) for st in jobs.values()
                if not st.structure.startswith(_LIGHT))
    if heavy < 2:
        return 0
    n = min(parallel.workers(), heavy)
    return n if n >= 2 else 0


_SPLIT = {'keep': 6, 'round_keep': 6, 'round_tower': 3, 'square_tower': 2, 'corner_tower': 2, 'd_tower': 2, 'gatehouse': 3}


def _clean(st):
    if any(k in st.options for k in _LAYOUT_ONLY):
        st = st.model_copy(update=dict(options={k: v for k, v in st.options.items() if k not in _LAYOUT_ONLY}))
    return st


def _build_job(st, part_slice=None):
    """Build one model, or one part slice of a big structure."""
    if part_slice:
        return ST.build_structure(_clean(st), part_slice)
    return _run(st)


def slice_task(spec):
    """Shared-pool task (``forma.cad.parallel``): JSON spec in, parts out (cached by spec)."""
    from . import _model_from_payload
    sl = spec.get('slice')
    return _build_job(_model_from_payload(spec['payload']), tuple(sl) if sl else None)


def _merge_slices(results):
    """Parts of one structure built in slices -> original item order; notes of slice 0."""
    parts = sorted((p for r in results for p in r[0]), key=lambda p: p['_item'])
    for p in parts:
        p.pop('_item', None)
    return parts, results[0][1]


def _build_parallel(jobs, order, n, pg, labels):
    """Build distinct models on the shared CAD worker pool; big structures are split into
    part slices. Every slice is cached (memory + disk, ``forma.cad.shape_cache``); progress,
    cancellation (workers terminated) and crash isolation are handled by ``forma.cad.parallel``."""
    from .. import parallel
    from ..shape_cache import command_payload
    tasks = []
    for k in order:
        st = jobs[k]
        m = _SPLIT.get(ST.ALIASES.get(st.structure, st.structure), 1) if st.build != 'bricks' else 1
        tasks += [(k, j, m) for j in range(m)]
    tasks.sort(key=lambda t: (jobs[t[0]].structure.startswith(_LIGHT), -t[2]))   # heavy first
    payloads = {k: command_payload(_clean(jobs[k])) for k in order}
    res = parallel.run([('forma.cad.castle.layouts:slice_task',
                         dict(payload=payloads[k], slice=[j, m] if m > 1 else None)) for k, j, m in tasks],
                       [labels[k] for k, _, _ in tasks])
    got = {}
    for (k, j, m), r in zip(tasks, res):
        got.setdefault(k, {})[j] = (r[0], r[1] or [])
    out = {}
    for k in order:
        sl = got[k]
        out[k] = sl[0] if len(sl) == 1 and 0 in sl and not any('_item' in p for p in sl[0][0]) \
            else _merge_slices([sl[j] for j in sorted(sl)])
    return out


def build_layout(settings):
    """-> (parts, notes) for a whole castle (parts carry live ``_shape``).

    Every distinct model is generated once (cache by recipe, mirror images reuse it);
    several distinct heavy models are generated in parallel worker processes.
    """
    ls = settings
    P, ring = plan_layout(ls)
    mode = ls.layout
    build = str(ls.options.get('build', 'monolithic'))
    notes = list(P.notes)
    # print volume: the habitat castle (1200 mm) fits a 220×220×250 bed by default (fit_bed=False keeps
    # the big monolithic parts); any castle can ask for it with options fit_bed / bed
    fit_opt = ls.options.get('fit_bed', ls.preset == 'habitat_castle')
    fit_bed = fit_opt if isinstance(fit_opt, bool) else str(fit_opt).lower() in ('1', 'true', 'si', 'sì', 'yes')
    bed_opt = ls.options.get('bed')
    pg = ST.progress()
    cx = sum(p.x for p in P.items) / len(P.items)
    cy = sum(p.y for p in P.items) / len(P.items)
    keys, jobs, order, labels = [], {}, [], {}
    plain = len(P.items) > MAX_COLOURED
    for pl in P.items:
        st = pl.st
        upd = {}
        if build in ('sections', 'bricks') and not st.structure.startswith(('moat_', 'decor_', 'habitat_')) and 'build' not in st.model_fields_set:
            upd['build'] = build
        if mode == 'print':
            upd['layout'] = 'print'
        elif mode == 'exploded' and not st.structure.startswith('moat_'):
            upd['layout'] = 'exploded'
        if ls.fits is not None and 'fits' not in st.model_fields_set:
            upd['fits'] = ls.fits   # castle-wide fits; a structure with its own fits keeps them
        if fit_bed and not st.structure.startswith(('moat_', 'decor_', 'habitat_')) and 'fit_bed' not in st.options:
            upd['options'] = {**st.options, 'fit_bed': True, **({'bed': bed_opt} if bed_opt and 'bed' not in st.options else {})}
        if plain and not st.structure.startswith(('moat_', 'decor_', 'habitat_')) and 'split_colors' not in st.options:
            upd['options'] = {**upd.get('options', st.options), 'split_colors': False}
        if upd:
            st2 = st.model_copy(update=upd)
            st2.__pydantic_fields_set__ = set(st.model_fields_set) | set(upd)
            st = st2
        k = _key(st)
        keys.append(k)
        if k not in jobs:
            jobs[k] = st
            order.append(k)
            labels[k] = _label(st, pl, cx, cy)
    cache = {}
    nw = _workers(ls, jobs)
    built = None
    if nw:
        try:
            built = _build_parallel(jobs, order, nw, pg, labels)
        except Exception as e:  # pool unavailable (sandbox, pickling…): build here instead
            if ST._is_cancel(e) or isinstance(e, ValueError):
                raise
            notes.append('Generazione parallela non disponibile: modelli generati uno alla volta.')
            built = None
    if built is None:
        built = {}
        for i, k in enumerate(order):
            pg.report(i, len(order), labels[k])
            with pg.span(i / len(order), (i + 1) / len(order)):
                built[k] = _run(jobs[k])
    for k in order:
        parts, nts = built[k]
        cache[k] = parts
        for nt in nts:
            if nt not in notes:
                notes.append(nt)
    out = []
    for pl, k in zip(P.items, keys):
        src = cache[k]
        if pl.mirror:
            if (k, 'mirror') not in cache:
                cache[(k, 'mirror')] = _mirrored(src)
            src = cache[(k, 'mirror')]
        for p in src:
            q = _copy_part(p)
            if mode != 'print':
                _compose(q, pl)
            out.append(q)
        if len(out) > MAX_PARTS:
            raise ValueError(f'Troppe parti per una scena ({len(out)}+, max {MAX_PARTS}): riduci il castello, '
                             'togli il fossato o usa la modalità monolitica')
    pg.report(len(order), len(order), 'Castello pronto')
    if mode == 'print':
        print_layout(out)
    notes.insert(0, f'Castello: {len(P.items)} strutture, {len(order)} modelli diversi generati una volta sola'
                    f'{f" ({nw} processi in parallelo)" if nw and built else ""}, {len(out)} parti.')
    return out, notes
