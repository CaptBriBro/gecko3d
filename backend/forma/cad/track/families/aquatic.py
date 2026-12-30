"""Percorso acquatico: modular printable water channel with transparent cover panels.

Real, watertight product rather than a toy track:

* every module (~500 mm) is split into printed segments that fit the chosen bed
  (option ``bed`` 180 / 256 / 350 mm, Bambu Lab A1 Mini = 180): segments are
  joined by flanges with an O-ring cord (Ø3) groove, 6 M4 bolts and 2 Ø5 dowels
  outside the seal, so module joints and internal joints are identical;
* the channel (inner 100 mm, 4 mm walls, 10 mm floor) has an LED groove above
  the water line and a cable conduit; fittings (inlet, overflow, drain, pump
  outlet, cable gland) are the only openings in wetted walls;
* the cover is a half hexagon of flat polycarbonate panels (2 inclined + top,
  3 mm) in U gaskets, held by printed frames (rings) and ridge rails screwed with
  M3 into heat-set inserts. Panels are REFERENCE parts with a cut list;
* modules stand on adjustable feet (M4 insert + TPU pad) placed just after the
  start joint of each module; elevated joints use the stackable pedestals (the
  feet stand in the pedestal tray).

Contract: z = 0 = pad underside at the joints, pieces start at the origin heading
+X with a female flange and end with a male flange; rises are multiples of 40 mm.
"""
import math

import numpy as np

from ..builder import Body, EPS, Outline, polygon, circle, rounded_rect
from ..family import TrackFamily, PieceDef, PieceContext
from ..joints import JointSpec
from ..supports import SupportSpec
from . import aquatic_parts as A
from .aquatic_parts import (JPlane, Span, CoverPlane, Hex, v3, unit, build_base, build_frame, build_section, feet,
                            foot_inserts, arc_plane, miter_plane, segment_extent, print_frame_line, print_frame_arc,
                            ZB, FT, RT, LEVEL, W_STD, FLM, FL_T, STEP, BLUE, DARK, STEEL, TPU)

RADIUS = 480.            # curve centreline radius
SLOPE = 30.              # ramp angle (max 30°)
LEVEL_ZONE = 70.         # level ends of ramps (feet, flanges, frames)
STATION_W = 120.         # wider viewing / rest chamber
BEDS = (180., 256., 350.)
MAX_COVER_DEG = 10.      # chord sections of curved covers (sagitta ≤ 2.1 mm on the rim seat)
X, Y, Z = v3(1, 0, 0), v3(0, 1, 0), v3(0, 0, 1)


def P(id, label, group, description, path, ends=('female', 'male'), **options):
    return PieceDef(id, label, group, description, path, ends, options)


def ramp_length(levels):
    return 2 * LEVEL_ZONE + abs(levels) * STEP / math.tan(math.radians(SLOPE))


def _bed(o):
    """180 / 256 / 350, also from a print volume 'XxYxZ' (the largest of them on the smaller side)."""
    v = o.get('bed', 256)
    try:
        bed = float(v)
    except (TypeError, ValueError):
        from ..print_split import parse_bed
        dims = parse_bed(v) or (256., 256., 256.)
        fit = [b for b in BEDS if b <= min(dims) + 1e-6]
        if not fit:
            raise ValueError(f'Piatto di stampa {v}: il percorso acquatico richiede almeno 180 mm') from None
        return fit[-1]
    if bed not in BEDS:
        raise ValueError('Piatto di stampa: 180 (Bambu Lab A1 Mini), 256 o 350 mm')
    return bed


def usable(bed):
    return bed - 4.


def _plane(x=0., z=0., n=X):
    return JPlane(v3(x, 0, z), unit(n), Y)


def _line_span(a, b, W0=W_STD, W1=W_STD, t=X, u=Z):
    return Span('line', a, b, W0, W1, t=unit(t), u=unit(u))


def split_line(x0, x1, n, z=0.):
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    return [_plane(x, z) for x in xs]


def print_dims(part):
    """Extents (mm) of a part along the rows of its print frame (x', y' on the bed, z' up)."""
    s = part['_shape']
    m = part['aquatic_meta'].get('print_frame') or [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    R = np.array(m, float)
    v, _ = s.tessellate(.05, .2)
    pts = np.array([q.toTuple() for q in v] + [q.toTuple() for q in s.Vertices()])
    q = pts @ R.T
    return tuple(float(d) for d in q.max(0) - q.min(0))


def fits(part, bed):
    """(ok, (lx, ly, lz)) of a printable part in its print orientation."""
    dims = print_dims(part)
    return dims[0] <= usable(bed) + 1e-6 and dims[1] <= usable(bed) + 1e-6 and dims[2] <= bed + 1e-6, dims


class AquaticFamily(TrackFamily):
    id = 'aquatic'
    label = 'Percorso acquatico'
    description = ('Canale d’acqua modulare reale: base stampata a tenuta (flange con O-ring, bulloni M4), '
                   'copertura a mezzo esagono con pannelli in policarbonato su guarnizioni a U, LED e passacavi '
                   'integrati, piedini regolabili. Ogni pezzo è diviso in parti che entrano nel piatto scelto '
                   '(A1 Mini 180 mm, 256 o 350 mm).')
    height_step = STEP
    gauge = W_STD
    deck_width = 2 * (A.FOOT_Y + 13)
    color = BLUE
    support_style = 'tower'
    splits_to_bed = True     # every part already fits the chosen bed (option 'bed')

    def pieces(self):
        return _PIECES

    def vehicles(self):
        return []

    def joint_spec(self, style):
        # flanges are geometry of the family itself; the connector option does not apply
        return JointSpec('peg', neck=0., reach=0., pegs=())

    def support_spec(self, style='auto'):
        st = 'tower' if style in ('auto', '', 'tower') else style
        if st not in ('tower', 'pillar'):
            raise ValueError('Piedistallo: «tower» o «pillar»')
        return SupportSpec(step=STEP, cradle_width=self.deck_width + 2, cradle_length=2 * (A.FOOT_X + 15) + 6, lip=5.,
                           lip_thickness=3., floor=4., column=40., foot=130., foot_thickness=5., tenon=12., tenon_height=8.,
                           style=st, color='#3a3f47')

    def build_vehicle(self, lead, modules, clearance, options):
        raise NotImplementedError('il percorso acquatico non ha veicoli: la copertura e i pannelli sono gli accessori')

    # -- notes / BOM / cut list ------------------------------------------------
    def notes_for(self, parts):
        return summarize(parts)

    # -- pieces ------------------------------------------------------------------
    def build_piece(self, ctx: PieceContext):
        token = A._FITS.set(ctx.fits)      # dowels, tabs, panels, O-ring groove, inserts read the fits
        try:
            return self._build_piece(ctx)
        finally:
            A._FITS.reset(token)

    def _build_piece(self, ctx: PieceContext):
        o, piece, path = ctx.options, ctx.piece, ctx.path
        bed = _bed(o)
        cover = str(o.get('cover', 'half_hex'))
        if cover not in ('none', 'half_hex', 'full_hex'):
            raise ValueError('Copertura: none, half_hex o full_hex')
        gasket = str(o.get('gasket', 'cord'))
        if gasket not in ('cord', 'tpu'):
            raise ValueError('Guarnizioni: cord (cordone O-ring commerciale) o tpu (stampate in TPU)')
        feet_mode = str(o.get('feet', 'start'))
        if feet_mode not in ('start', 'both', 'none'):
            raise ValueError('Piedini: start, both o none')
        cfg = dict(bed=bed, U=usable(bed), cover=cover, gasket=gasket, feet=feet_mode, leds=bool(o.get('leds', True)),
                   steps=bool(o.get('steps', False)), panels=bool(o.get('panels', True)), label=piece.label,
                   color=str(o.get('color', BLUE)))
        kind = str(o.get('kind', 'straight'))
        builder = getattr(self, '_' + kind)
        parts = builder(ctx, cfg)
        for p in parts:
            meta = p.setdefault('aquatic_meta', {})
            meta['bed'] = bed
            if meta.get('printable', True) and meta.get('print_frame') is not None:
                ok, dims = fits(p, bed)
                meta['print_size'] = [round(d, 1) for d in dims]
                if not ok:
                    raise ValueError(f'«{p["name"]}» non entra nel piatto da {bed:g} mm ({dims[0]:.0f}×{dims[1]:.0f}×{dims[2]:.0f} mm)')
        return parts

    # -- shared assembly -----------------------------------------------------------
    def _assemble(self, ctx, cfg, spans, cover_planes, ends=None, extras=None, base_extra=None, pump=False):
        """Base segments (+ fittings), feet, cover; ``cover_planes`` = list of CoverPlane or []."""
        ends = ends or ctx.piece.ends
        parts = []
        n = len(spans)
        tag = cfg['label']
        for i, sp in enumerate(spans):
            st = 'female' if i else ('wall' if ends[0] == 'none' else 'female')
            en = 'male' if i < n - 1 else ('wall' if ends[1] == 'none' else 'male')
            extra = base_extra(i, sp) if base_extra else None
            feet_here = []
            if i == 0 and cfg['feet'] != 'none' and not pump:
                feet_here.append((sp.a, sp.t if sp.kind == 'line' else sp.a.n, 1))
            if i == n - 1 and not pump and (cfg['feet'] == 'both' or (ends[1] == 'none' and cfg['feet'] != 'none')):
                feet_here.append((sp.b, sp.t if sp.kind == 'line' else sp.b.n, -1))

            def ex(b, extra=extra, feet_here=feet_here):
                for pl, t, side in feet_here:
                    foot_inserts(b, pl, unit(v3(t[0], t[1], 0)), side)
                if extra:
                    extra(b)
            name = f'Base {tag}' + (f' ({i + 1}/{n})' if n > 1 else '')
            b = build_base(sp, name, st, en, cfg['leds'], True, cfg['color'], ex)
            part = b.part()
            parts.append(_base_meta(part, sp, st, en, cfg))
            for pl, t, side in feet_here:
                parts += feet(pl, t, side, cfg['gasket'] == 'tpu', '' if side > 0 else ' (fine)')
            if cfg['gasket'] == 'tpu' and st == 'female':
                parts.append(_tpu_gasket(sp, tag, i))
        if extras:
            parts += extras
        if cover_planes and cfg['cover'] != 'none':
            parts += self._cover(cover_planes, cfg, tag)
        return parts

    def _cover(self, cps, cfg, tag):
        full = cfg['cover'] == 'full_hex'
        parts, screws = [], [[] for _ in cps]
        for i, cp in enumerate(cps):
            up = unit(cp.plane.o - cps[i - 1].plane.o) if i else cp.plane.n
            dn = unit(cps[i + 1].plane.o - cp.plane.o) if i < len(cps) - 1 else cp.plane.n
            cp.dirs = (up, dn)
        for i in range(len(cps) - 1):
            sec_tag = f'{tag}' + (f' {i + 1}' if len(cps) > 2 else '')
            sp, sa, sb = build_section(cps[i], cps[i + 1], sec_tag, cfg['U'], full, cfg['panels'])
            parts += sp
            screws[i] += sa
            screws[i + 1] += sb
        frames = []
        for i, cp in enumerate(cps):
            nm = 'Telaio ' + ('di testata' if cp.closed else 'esagonale') + f' {tag} {i + 1}'
            frames.append(build_frame(cp, nm, full, screws[i]))
        return frames + parts

    # -- catalogue builders -----------------------------------------------------------
    def _straight(self, ctx, cfg):
        L = ctx.path.length
        n = max(1, math.ceil(L / cfg['U']))
        planes = split_line(0, L, n)
        spans = [_line_span(planes[i], planes[i + 1]) for i in range(n)]
        cps = [CoverPlane(planes[0], W_STD, 'start', module_joint=True, tabs=(1,)),
               CoverPlane(planes[-1], W_STD, 'end', module_joint=True, tabs=(-1,))]
        return self._assemble(ctx, cfg, spans, cps)

    def _tunnel(self, ctx, cfg):
        """Open channel on one half, covered on the other (tunnel portal at the middle joint)."""
        L = ctx.path.length
        n = max(2, 2 * math.ceil(L / 2 / cfg['U']))
        planes = split_line(0, L, n)
        spans = [_line_span(planes[i], planes[i + 1]) for i in range(n)]
        mid = planes[n // 2]
        if ctx.options.get('covered') == 'end':
            cps = [CoverPlane(mid, W_STD, 'start', tabs=(1,)), CoverPlane(planes[-1], W_STD, 'end', module_joint=True, tabs=(-1,))]
        else:
            cps = [CoverPlane(planes[0], W_STD, 'start', module_joint=True, tabs=(1,)), CoverPlane(mid, W_STD, 'end', tabs=(-1,))]
        return self._assemble(ctx, cfg, spans, cps)

    def _curve(self, ctx, cfg):
        turn = ctx.path.turn
        R = ctx.path.radius
        sg = 1 if turn > 0 else -1
        tot = math.radians(abs(turn))
        n = max(1, math.ceil(abs(turn) / MAX_COVER_DEG - 1e-9))
        c = v3(0, sg * R, 0)
        while True:
            d = tot / n
            probe = Span('arc', arc_plane(c, R, sg, 0), arc_plane(c, R, sg, d), center=c, radius=R, sign=sg, phi0=0, phi1=d)
            if max(segment_extent(probe)) <= cfg['U']:
                break
            n += 1
        phis = [tot * i / n for i in range(n + 1)]
        planes = [arc_plane(c, R, sg, p) for p in phis]
        spans = [Span('arc', planes[i], planes[i + 1], center=c, radius=R, sign=sg, phi0=phis[i], phi1=phis[i + 1]) for i in range(n)]
        cps = [CoverPlane(pl, W_STD, 'mid', tabs=(-1, 1)) for pl in planes]
        cps[0] = CoverPlane(planes[0], W_STD, 'start', module_joint=True, tabs=(1,))
        cps[-1] = CoverPlane(planes[-1], W_STD, 'end', module_joint=True, tabs=(-1,))
        return self._assemble(ctx, cfg, spans, cps)

    def _ramp(self, ctx, cfg):
        H = ctx.path.rise
        L = ctx.path.length
        th = math.atan2(H, L - 2 * LEVEL_ZONE)
        t = v3(math.cos(th), 0, math.sin(th))
        u = v3(-math.sin(th), 0, math.cos(th))
        K1, K2 = v3(LEVEL_ZONE, 0, 0), v3(L - LEVEL_ZONE, 0, H)
        p0, pe = _plane(0), _plane(L, H)
        m1 = miter_plane(K1, X, t, Z, Y)
        m2 = miter_plane(K2, t, X, Z, Y)
        S = float(np.linalg.norm(K2 - K1))
        m = 1
        while True:
            pts = [K1 + t * S * i / m for i in range(m + 1)]
            mids = [JPlane(p, t, Y) for p in pts[1:-1]]
            chain = [m1] + mids + [m2]
            inc = [_line_span(chain[i], chain[i + 1], t=t, u=u) for i in range(m)]
            if all(max(segment_extent(s)) <= cfg['U'] for s in inc):
                break
            m += 1
        spans = [_line_span(p0, m1)] + inc + [_line_span(m2, pe)]
        planes = [p0] + chain + [pe]
        cps = [CoverPlane(pl, W_STD, 'mid', tabs=(-1, 1)) for pl in planes]
        cps[0] = CoverPlane(p0, W_STD, 'start', module_joint=True, tabs=(1,))
        cps[-1] = CoverPlane(pe, W_STD, 'end', module_joint=True, tabs=(-1,))
        steps = cfg['steps']
        extras = []

        def base_extra(i, sp):
            if not steps or sp.t is None or abs(sp.t[2]) < 1e-6:
                return None
            return lambda b, sp=sp: _studs(b, sp, H)
        if steps:
            for k, sp in enumerate(inc):
                extras.append(_step_insert(sp, H, f'{cfg["label"]} ({k + 1}/{len(inc)})'))
        return self._assemble(ctx, cfg, spans, cps, extras=extras, base_extra=base_extra)

    def _station(self, ctx, cfg):
        L = ctx.path.length
        planes = split_line(0, L, 3)
        Ws = [W_STD, STATION_W, STATION_W, W_STD]
        spans = [_line_span(planes[i], planes[i + 1], Ws[i], Ws[i + 1]) for i in range(3)]
        flare = A.FRAME_END * (STATION_W - W_STD) / 2 / (L / 3) + A.tab_gap()   # rim widens under the end frames
        cps = [CoverPlane(planes[0], W_STD, 'start', module_joint=True, tabs=(1,), tab_gap=flare),
               CoverPlane(planes[1], STATION_W, 'mid', tabs=(-1, 1)),
               CoverPlane(planes[2], STATION_W, 'mid', tabs=(-1, 1)),
               CoverPlane(planes[3], W_STD, 'end', module_joint=True, tabs=(-1,), tab_gap=flare)]

        def base_extra(i, sp):
            if i != 1:
                return None

            def bench(b, sp=sp):
                h = STATION_W / 2
                x0, x1 = float(sp.a.o[0]) + FL_T + 4, float(sp.b.o[0]) - FL_T - 4
                o = Outline((h - 0.5, FT - 1))
                o.line(h - 0.5, FT + 18).line(h - 30, FT + 18).line(h - 34, FT + 14).line(h - 34, FT - 1)
                b.prism('add', (x0, 0, 0), X, Y, o.profile(), x1 - x0, 'Panchina di sosta')
            return bench
        return self._assemble(ctx, cfg, spans, cps, base_extra=base_extra)

    def _cap(self, ctx, cfg):
        L = ctx.path.length
        planes = split_line(0, L, max(1, math.ceil(L / cfg['U'])))
        spans = [_line_span(planes[i], planes[i + 1]) for i in range(len(planes) - 1)]
        start = ctx.piece.ends[0] == 'none'
        h = W_STD / 2
        fittings = []

        def base_extra(i, sp):
            if start and i == 0:
                def inlet(b):
                    x = 60.
                    b.prism('add', (x - 12, h + A.T - .5, ZB), Z, X, rounded_rect(0, 0, 24, 12.5, 0), 34, 'Bossolo ingresso')
                    b.prism('cut', (x, h + A.T + 13, 0), -Y, X, A.teardrop(0, 46, 6.1), 15 + A.T, 'Foro ingresso pompa')
                return inlet
            if not start and i == len(spans) - 1:
                def overflow(b):
                    b.prism('cut', (L + 1, 0, 0), -X, -Y, A.teardrop(0, LEVEL + 6.1, 6.1), FL_T + 2, 'Troppopieno')
                    b.prism('cut', (L + 1, 0, 0), -X, -Y, A.teardrop(20, FT + 4, 4), FL_T + 2, 'Scarico di fondo')
                return overflow
            return None
        if start:
            fittings.append(_barb((60., h + A.T + 12.5, 46.), Y, 'Portagomma ingresso Ø12'))
        else:
            fittings.append(_barb((L, 0., LEVEL + 6.1), X, 'Portagomma troppopieno Ø12'))
            fittings.append(_plug((L, -20., FT + 4.), X))
        cps = [CoverPlane(planes[0], W_STD, 'start', module_joint=not start, closed=start, tabs=(1,)),
               CoverPlane(planes[-1], W_STD, 'end', module_joint=start, closed=not start, tabs=(-1,))]
        return self._assemble(ctx, cfg, spans, cps, extras=fittings, base_extra=base_extra)

    def _pump(self, ctx, cfg):
        L = ctx.path.length
        a, b_ = _plane(0), _plane(L)
        sp = _line_span(a, b_)
        part = _sump(sp, cfg)
        parts = [part]
        if cfg['gasket'] == 'tpu':
            parts.append(_tpu_gasket(sp, cfg['label'], 0))
        parts += _pump_accessories(L, cfg)
        return parts

    def _tee(self, ctx, cfg):
        L = ctx.path.length
        h = W_STD / 2
        a, b_ = _plane(0), _plane(L)
        sp = _line_span(a, b_)
        xc = L / 2
        port = JPlane(v3(xc, h + FLM, 0), Y, -X)

        def side_port(b):
            fl = A.flange_outline(W_STD, leds=cfg['leds'])
            A.prism_on(b, 'add', port, fl, -16, 16, 'Flangia laterale')
            b.prism('cut', (xc, 0, 0), Y, -X, A.channel_void(W_STD), h + FLM + 1, 'Apertura laterale')
            for i, (y, v) in enumerate(A.bolt_points(W_STD)):
                b.cylinder('cut', port.tup(y, v, EPS), tuple(-port.n), 5.6, 10, f'Sede inserto M4 {i + 1}')
            for y, v in A.dowel_points(W_STD):
                b.cylinder('cut', port.tup(y, v, EPS), tuple(-port.n), A.dowel_d(), 6, 'Sede spina Ø5')
        parts = self._assemble(ctx, dict(cfg, cover='none'), [sp], [], base_extra=lambda i, s: side_port)
        stub = Span('line', port, port.offset(90.), t=Y, u=Z)
        bs = build_base(stub, f'Derivazione {cfg["label"]}', 'female', 'male', cfg['leds'], True, cfg['color'])
        parts.append(_base_meta(bs.part(), stub, 'female', 'male', cfg))
        parts[-1]['aquatic_meta']['bom']['Inserto filettato M4 (flangia laterale)'] = 6
        return parts


# --- fittings and special parts ---------------------------------------------------------------
def _base_meta(part, sp, st, en, cfg):
    fem = int(st == 'female')
    length = abs(sp.phi1 - sp.phi0) * sp.radius if sp.kind == 'arc' else float(np.linalg.norm(sp.b.o - sp.a.o))
    bom = {'Bullone M4×30 + dado + 2 rondelle (flange)': 6 * fem, 'Spina in acciaio Ø5×10': 2 * fem}
    if cfg['gasket'] == 'cord':
        bom['Cordone O-ring Ø3 NBR/EPDM (mm)'] = round(A.oring_length(sp.W0, sp.a.k), 0) * fem
    if cfg['leds']:
        bom['Striscia LED 24 V IP68 (mm)'] = round(2 * length, 0)
    bom['Cavo 2×0,75 mm² nel condotto (mm)'] = round(length, 0)
    pf = print_frame_arc(sp) if sp.kind == 'arc' else print_frame_line(sp)
    orient = 'Fondo sul piatto, nessun supporto (smussi e sedi a 45°)'
    if sp.kind == 'line' and abs(sp.t[2]) > 1e-6:
        orient = f'Fondo inclinato sul piatto (ruotato di {math.degrees(math.asin(abs(sp.t[2]))):.0f}°), nessun supporto'
    part['aquatic_meta'] = dict(kind='base', material='PETG / ASA', print_frame=pf, orientation=orient, bom=bom,
                                female=bool(fem), length=round(length, 1))
    return part


def _tpu_gasket(sp, tag, i):
    pl = sp.a
    b = Body(f'Guarnizione flangia TPU {tag} {i + 1}', TPU, 'gasket')
    # printed cord: seat fit to the 4.0 groove walls, height from the gasket compression
    w = A.OR_W - 2 * A.fit('seat', .3)
    depth = A.or_depth()
    hgt = 3.0 if A._explicit() is None else round(depth / (1 - A._explicit().gasket() / 100), 3)
    A.prism_on(b, 'add', pl, A.oring_band(sp.W0, pl.k, w), -(hgt - depth), hgt, 'Cordone TPU')
    part = b.part()
    part['aquatic_meta'] = dict(kind='gasket', material='TPU 95A', print_frame=[list(map(float, pl.y)), list(map(float, pl.s)), list(map(float, pl.n))],
                                orientation='In piano, 100 % riempimento', printable=True)
    return part


def _barb(pos, axis, name):
    """Printed hose barb Ø12 (PETG): flange against the wall, spigot through the wall, 3 barbs."""
    pos, axis = v3(pos), unit(axis)
    b = Body(name, DARK, 'fitting')
    b.revolve('add', tuple(pos - axis * 10), tuple(axis), tuple(_perp(axis)), _barb_profile(), 360, 'Portagomma')
    b.cylinder('cut', tuple(pos - axis * 11), tuple(axis), 8., 50, 'Passaggio')
    part = b.part()
    return _meta(part, kind='fitting', material='PETG', print_frame=_frame_z(axis),
                 orientation='In verticale, flangia sul piatto', bom={'O-ring 12×2 (raccordo)': 1, 'Fascetta per tubo Ø12': 1})


def _barb_profile():
    o = Outline((4.2, 0))
    o.line(5.9, 0).line(5.9, 10).line(12, 10).line(12, 13).line(6, 13)
    for k in range(3):
        z = 13 + 7 * k
        o.line(6, z + 1).line(7, z + 6).line(5.6, z + 7)
    o.line(5.6, 35).line(4.2, 35)
    return o.profile()


def _plug(pos, axis):
    pos, axis = v3(pos), unit(axis)
    b = Body('Tappo di scarico', DARK, 'fitting')
    o = Outline((0, -FL_T + .5))
    o.line(3.7, -FL_T + .5).line(3.9, 0).line(7, 0).line(7, 4).line(0, 4)
    b.revolve('add', tuple(pos), tuple(axis), tuple(_perp(axis)), o.profile(), 360, 'Tappo')
    return _meta(b.part(), kind='fitting', material='TPU 95A', print_frame=_frame_z(-axis),
                 orientation='In verticale, testa sul piatto')


def _perp(a):
    p = np.cross(a, Z if abs(a[2]) < .9 else X)
    return unit(p)


def _frame_z(axis):
    z = unit(axis)
    x = _perp(z)
    return [list(map(float, x)), list(map(float, np.cross(z, x))), list(map(float, z))]


def _meta(part, **kw):
    part['aquatic_meta'] = kw
    return part


def _sump(sp, cfg):
    """Pump / filter sump: deep box, channel flanges at both ends, filter slots, outlet and gland."""
    L = float(sp.b.o[0])
    h = W_STD / 2
    hw = h + FLM
    b = Body(f'Vasca pompa e filtro {cfg["label"]}', cfg['color'], 'track')
    b.prism('add', (0, 0, 6), X, Y, rounded_rect(-hw, 0, hw, RT - 6, 0), L, 'Vasca')
    b.box('cut', L / 2, 0, 10, L - 28, 2 * (hw - 8), RT, 'Vano interno')
    for x0 in (-1, L - 15):
        b.prism('cut', (x0, 0, 0), X, Y, A.channel_void(W_STD), 16, 'Canale di passaggio')
    from .aquatic_parts import _end
    _end(b, sp, sp.a, 'female', 1, W_STD, cfg['leds'])
    _end(b, sp, sp.b, 'male', -1, W_STD, cfg['leds'])
    for sy in (1, -1):
        b.box('cut', 70, sy * (hw - 8 + 1.25 - EPS), 10, 4.4, 2.5, RT, 'Guida cartuccia filtro')
    b.box('cut', 70, 0, 8, 4.4, 2 * (hw - 8) + 5, 2 + EPS, 'Guida cartuccia filtro (fondo)')
    b.prism('cut', (135, -hw - 1, 0), Y, -X, A.teardrop(0, 24, 6.1), 10, 'Uscita pompa')
    b.prism('cut', (135, hw + 1, 0), -Y, X, A.teardrop(0, 80, 6.25), 10, 'Foro pressacavo PG7')
    part = b.part()
    part['aquatic_meta'] = dict(kind='base', material='PETG / ASA', print_frame=print_frame_line(sp),
                                orientation='Fondo sul piatto, nessun supporto', female=True, length=L,
                                bom={'Bullone M4×30 + dado + 2 rondelle (flange)': 6, 'Spina in acciaio Ø5×10': 2,
                                     'Pressacavo PG7 IP68': 1, 'Pompa sommergibile 24 V ~600 l/h (60×45×50 mm)': 1,
                                     'Spugna filtrante 120×75×20 mm': 1, 'Tubo Ø12 interno (mm)': 0,
                                     **({'Cordone O-ring Ø3 NBR/EPDM (mm)': round(A.oring_length(W_STD), 0)} if cfg['gasket'] == 'cord' else {})})
    return part


def _pump_accessories(L, cfg):
    h = W_STD / 2
    hw = h + FLM
    out = []
    # filter cartridge: printed grid frame sliding in the side guides
    b = Body(f'Cartuccia filtro {cfg["label"]}', '#4c8f6a', 'filter')
    wy = hw - 8 + 2.0
    b.box('add', 70, 0, 8.4, 3.6, 2 * wy, RT - 8 - 8.4, 'Telaio')
    for iy in range(6):
        for iz in range(5):
            y = -wy + 10 + iy * (2 * wy - 20) / 5
            z = 16 + iz * 12
            b.box('cut', 70, y, z, 6, 13, 8, 'Finestra')
    b.box('add', 70, 0, RT - 8, 3.6, 30, 6, 'Maniglia')
    out.append(_meta(b.part(), kind='filter', material='PETG', print_frame=[[0, 1, 0], [0, 0, 1], [1, 0, 0]],
                     orientation='Di piatto, nessun supporto'))
    # pump (reference)
    pb = Body('Pompa sommergibile (riferimento)', STEEL, 'reference')
    pb.box('add', 122, 0, 10, 50, 45, 50, 'Pompa')
    pb.cylinder('add', (135, -22.5 + EPS, 24), (0, -1, 0), 12, hw - 8 - 22.5 + 8, 'Mandata')
    pp = pb.part()
    pp['manufacturing_reference'] = True
    out.append(_meta(pp, kind='pump', printable=False, material='commerciale'))
    out.append(_barb((135., -hw, 24.), -Y, 'Portagomma mandata pompa Ø12'))
    if cfg['cover'] != 'none':
        lb = Body(f'Coperchio di servizio {cfg["label"]}', DARK, 'cover_lid')
        lb.prism('add', (1, 0, RT), X, Y, rounded_rect(-hw + 1, 0, hw - 1, 4, 0), L - 2, 'Coperchio')
        lb.box('add', L / 2, 0, RT - 6, L - 32, 2 * (hw - 8) - 1, 6 + EPS, 'Bordo di centraggio')
        lb.box('cut', L / 2, 0, RT - 7, L - 36, 2 * (hw - 8) - 5, 7 + EPS, 'Alleggerimento')
        lb.box('cut', 30, 0, RT - 1, 12, 50, 6, 'Presa')
        for i in range(5):
            lb.box('cut', 90 + i * 12, 0, RT - 1, 4, 80, 6, 'Feritoia di ventilazione')
        out.append(_meta(lb.part(), kind='lid', material='PETG', print_frame=[[1, 0, 0], [0, -1, 0], [0, 0, -1]],
                         orientation='Capovolto (piano superiore sul piatto)'))
    if cfg['gasket'] != 'tpu':
        out[0]['aquatic_meta']['bom'] = {'Tampone antivibrante in gomma Ø26×6 (sotto la vasca, commerciale)': 4}
        return out
    for x in (25., L - 25.):
        for sy in (1, -1):
            pd = Body('Tampone vasca', TPU, 'gasket')
            pd.prism('add', (x, sy * 50, 0), Z, X, circle(13), 6, 'Tampone')
            out.append(_meta(pd.part(), kind='pad', material='TPU 95A' if cfg['gasket'] == 'tpu' else 'Gomma (commerciale)',
                             print_frame=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], orientation='In piano',
                             printable=cfg['gasket'] == 'tpu'))
    return out


# --- step inserts (snap-in) ---------------------------------------------------------------------
STEP_H = 12.


def _step_poly(sp, H):
    """Sawtooth (world-horizontal treads, vertical risers) on the inclined floor, in (s, v)."""
    t, u, o = sp.t, sp.u, sp.a.o
    g = 1 if H > 0 else -1
    th = abs(math.asin(t[2]))
    # floor / plate lines in world (x, z) as functions of xi = g * x
    L = float(np.dot(sp.b.o - o, t))

    def z_line(x, off):
        p0 = o + off * u
        return p0[2] + (x - p0[0]) * t[2] / t[0]
    xa = float((o + (-20) * t)[0])
    xb = float((o + (L + 20) * t)[0])
    x0, x1 = min(xa, xb), max(xa, xb)
    xi0, xi1 = (x0, x1) if g > 0 else (-x1, -x0)
    dxi = STEP_H / math.tan(th)

    def zp(xi):
        return z_line(g * xi, FT + 3)

    def zf(xi):
        return z_line(g * xi, FT - .5)
    top = [(xi0, zp(xi0))]
    k = 0
    xi = xi0
    while xi < xi1 - 1e-6:
        top.append((xi, zp(xi) + STEP_H))
        nx = min(xi + dxi, xi1)
        top.append((nx, zp(xi) + STEP_H))
        if nx >= xi1 - 1e-6:
            top.append((xi1, zp(xi1)))
        xi = nx
        k += 1
    pts = [(xi0, zf(xi0)), (xi1, zf(xi1))] + list(reversed(top))
    risers = [p[0] for p in top[1::2]]
    out = []
    for xi, z in pts:
        P = v3(g * xi, 0, z) - o
        out.append((float(np.dot(P, t)), float(np.dot(P, u))))
    rs = [float(np.dot(v3(g * (r + 7 * 1), 0, 0) - o, t) + 0) for r in risers]
    return out, rs


def _stud_points(sp, H):
    poly, risers = _step_poly(sp, H)
    L = float(np.dot(sp.b.o - sp.a.o, sp.t))
    xs = sorted(r for r in _riser_s(sp, H) if 25 < r < L - 25)
    if len(xs) < 2:
        xs = [L / 3, 2 * L / 3]
    sel = [xs[0], xs[-1]] if len(xs) > 1 else xs
    h = W_STD / 2
    return [(s, y) for s in sel for y in (h - 22, -(h - 22))]


def _riser_s(sp, H):
    """Along-axis positions just downstream (uphill side) of each riser foot, where the insert is thick."""
    t, o = sp.t, sp.a.o
    g = 1 if H > 0 else -1
    poly, _ = _step_poly(sp, H)
    out = []
    # risers are vertical pairs of consecutive points with equal x in world
    pts = [(o + s * t + v * sp.u) for s, v in poly]
    for p, q in zip(pts, pts[1:]):
        if abs(p[0] - q[0]) < 1e-6 and abs(p[2] - q[2]) > 1:
            out.append(float(np.dot(p - o, t)) + 7 * g * np.sign(t[0]) * (1 if H > 0 else -1))
    return out


def _stud_profile():
    o = Outline((0, -1.5))
    o.line(4, -1.5).line(4, 3.6).line(4.5, 4.0).line(3.4, 5.0).line(0, 5.0)
    return o.profile()


def _studs(b, sp, H):
    for s, y in _stud_points(sp, H):
        p = sp.a.o + s * sp.t + y * sp.a.y + FT * sp.u
        b.revolve('add', tuple(p), tuple(sp.u), tuple(sp.t), _stud_profile(), 360, 'Perno a scatto gradini')


def _step_insert(sp, H, tag):
    poly, _ = _step_poly(sp, H)
    h = W_STD / 2
    hw = h - A.fit('seat', .3)           # insert seated in the channel
    b = Body(f'Gradini interni {tag}', '#2f74d8', 'insert')
    b.prism('add', tuple(sp.a.o + hw * sp.a.y), -sp.a.y, sp.t, polygon(poly), 2 * hw, 'Gradini')
    A.halfspace_cut(b, sp.a.offset(1.) if abs(np.dot(sp.a.n, sp.t) - 1) < 1e-9 else _shift(sp.a, sp.t, 1.), -1)
    A.halfspace_cut(b, _shift(sp.b, sp.t, -1.), 1)
    b.solid('cut', _floor_cut(sp), 'Sotto il fondo')
    void = _void_prism(sp, A.fit('seat', .3))
    b.post.append(lambda s, void=void: s.intersect(void).Solids()[0])
    for s, y in _stud_points(sp, H):
        p = sp.a.o + s * sp.t + y * sp.a.y + FT * sp.u
        b.cylinder('cut', tuple(p - sp.u), tuple(sp.u), 8. + 2 * A.fit('snap', .2), 6, 'Foro a scatto')
        b.cylinder('cut', tuple(p + 3.6 * sp.u), tuple(sp.u), 9. + 2 * (A.fit('snap', .2) + .2), 40, 'Sede testa perno')
    part = b.part()
    return _meta(part, kind='insert', material='PETG', print_frame=[list(map(float, sp.t)), list(map(float, sp.a.y)), list(map(float, sp.u))],
                 orientation='Piastra sul piatto (alzate inclinate di 30° < 45°), nessun supporto')


def _shift(pl, t, d):
    """Plane moved by d along the span axis (keeps its orientation)."""
    return JPlane(pl.o + d * t / np.dot(t, pl.n) * 1., pl.n, pl.y, pl.k) if False else JPlane(pl.o + d * unit(t), pl.n, pl.y, pl.k)


def _void_prism(sp, gap=.3):
    """Channel interior shrunk by ``gap`` (insert clearance to walls, fillets and floor)."""
    import cadquery as cq
    h = W_STD / 2
    o = Outline((h - gap, FT + 300))
    o.line(h - gap, FT + A.R_IN).arc_to(h - A.R_IN, FT + gap, (h - A.R_IN, FT + A.R_IN), cw=True)
    o.line(-(h - A.R_IN), FT + gap).arc_to(-(h - gap), FT + A.R_IN, (-(h - A.R_IN), FT + A.R_IN), cw=True)
    o.line(-(h - gap), FT + 300)
    L = float(np.dot(sp.b.o - sp.a.o, sp.t))
    pl = cq.Plane(origin=tuple(sp.a.o - 60 * sp.t), xDir=tuple(sp.a.y), normal=tuple(sp.t))
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(o.profile().wire(pl)), cq.Vector(*sp.t) * (L + 120))


def _floor_cut(sp):
    import cadquery as cq
    L = float(np.dot(sp.b.o - sp.a.o, sp.t))
    pl = cq.Plane(origin=tuple(sp.a.o - 60 * sp.t), xDir=tuple(sp.a.y), normal=tuple(sp.t))
    face = cq.Face.makeFromWires(rounded_rect(-200, FT - 100, 200, FT, 0).wire(pl))
    return cq.Solid.extrudeLinear(face, cq.Vector(*sp.t) * (L + 120))


# --- notes: BOM, cut list, print orientation -------------------------------------------------------
def summarize(parts):
    metas = [(p.get('name', ''), p.get('aquatic_meta')) for p in parts if p.get('aquatic_meta')]
    if not metas:
        return []
    bom = {}
    for _, m in metas:
        for k, v in (m.get('bom') or {}).items():
            bom[k] = bom.get(k, 0) + v
    feet_n = sum(1 for _, m in metas if m['kind'] == 'foot')
    if feet_n:
        bom['Vite M4×20 svasata di livellamento + dado'] = feet_n
        bom['Inserto filettato M4 (piedino)'] = feet_n
        bom['Vite M3×8 (piedino-base)'] = 2 * feet_n
        bom['Inserto filettato M3 (fondo base)'] = 2 * feet_n
    panels = [(n, m['cut']) for n, m in metas if m['kind'] == 'panel']
    gasket = sum(c['gasket'] for _, c in panels)
    if gasket:
        bom['Guarnizione a U per lastra 3 mm (mm)'] = round(gasket)
    beds = {m.get('bed') for _, m in metas if m.get('bed')}
    bed = max(beds) if beds else 256
    printable = [(n, m) for n, m in metas if m.get('printable', True) and m['kind'] not in ('panel', 'pump')]
    notes = [f'Percorso acquatico: {len(printable)} parti da stampare per piatto da {bed:g} mm '
             f'(ognuna verificata nell’orientamento di stampa), {len(panels)} pannelli da tagliare.']
    notes.append('Materiali: PETG o ASA (esterno/UV) per base, telai, profili, piedini; TPU 95A per tamponi e guarnizioni '
                 'stampate; policarbonato compatto 3 mm per i pannelli. Pareti ≥ 4 mm (4–5 perimetri), riempimento '
                 'gyroid 30–40 %, strato 0,2 mm.')
    orient = {}
    for n, m in printable:
        orient.setdefault(m['kind'], m.get('orientation', ''))
    names = {'base': 'Base/canale', 'frame': 'Telai', 'rail': 'Profili di chiusura', 'foot': 'Piedini', 'pad': 'Tamponi',
             'insert': 'Gradini', 'gasket': 'Guarnizioni', 'fitting': 'Raccordi', 'filter': 'Cartuccia filtro', 'lid': 'Coperchio'}
    notes.append('Orientamento di stampa: ' + '; '.join(f'{names.get(k, k)}: {v}' for k, v in orient.items()) + '.')
    if panels:
        groups = {}
        for n, c in panels:
            key = (c['shape'], c['length'], c['width'], c['thickness'], tuple(tuple(h) for h in c['holes']))
            groups.setdefault(key, []).append(n)
        lines = []
        for (shape, L, Wd, th, holes), names_ in groups.items():
            c = next(cc for nn, cc in panels if nn == names_[0])
            desc = f'{len(names_)}× {shape} {L:.1f} × {Wd:.1f} mm sp. {th:g}'
            if shape != 'rettangolo':
                desc += ' vertici ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in c['corners'])
            if holes:
                desc += f', {len(holes)} fori Ø{c["hole_d"]:g} a ' + ' '.join(f'({x:.1f}, {y:.1f})' for x, y in holes)
            lines.append(desc + f' [{names_[0]}]')
        notes.append('Distinta di taglio pannelli (CNC/laser, coordinate dal primo vertice, x lungo il bordo inferiore): '
                     + '; '.join(lines) + '.')
    notes.append('Distinta minuteria: ' + '; '.join(f'{k}: {v:g}' for k, v in sorted(bom.items()) if v) + '.')
    notes.append('Tenuta: cordone O-ring nella sede a U della flangia femmina (compressione ~25 %), bulloni M4 serrati a croce; '
                 'prova di tenuta con acqua prima di montare la copertura. Geometria verificata solo come B-rep: tenuta e '
                 'resistenza reali vanno provate.')
    return notes


# --- catalogue ----------------------------------------------------------------------------------
def _catalogue():
    G0, G1, G2, G3, G4, G5 = 'Rettilinei', 'Curve', 'Salite e discese', 'Speciali', 'Terminali', 'Transizioni'
    out = [
        P('straight_500', 'Modulo rettilineo 500', G0, 'Modulo da 500 mm: base a tenuta divisa per il piatto, copertura a mezzo esagono con 3 pannelli.', dict(length=500)),
        P('straight_250', 'Modulo rettilineo 250', G0, 'Mezzo modulo da 250 mm.', dict(length=250)),
    ]
    for ang in (15, 30, 45, 90):
        for sg, nm, sx in ((1, 'sinistra', 'l'), (-1, 'destra', 'r')):
            out.append(P(f'curve_{ang}_{sx}', f'Curva {ang}° {nm}', G1,
                         f'Curva di {ang}° a {nm}, raggio {RADIUS:g} mm; copertura a settori piani (pannelli trapezoidali).',
                         dict(turn=sg * ang, radius=RADIUS), kind='curve'))
    for n in (1, 2, 3):
        L = ramp_length(n)
        out.append(P(f'ascent_{n}', f'Salita con gradini (+{n} livell{"o" if n == 1 else "i"})', G2,
                     f'Rampa a {SLOPE:g}° che sale di {n * STEP:g} mm, con inserti a gradini a scatto (scala di risalita).',
                     dict(length=round(L, 3), rise=n * STEP, ease=.2), kind='ramp', steps=True))
        out.append(P(f'descent_{n}', f'Discesa (−{n} livell{"o" if n == 1 else "i"})', G2,
                     f'Rampa a {SLOPE:g}° che scende di {n * STEP:g} mm; gradini opzionali (cascata).',
                     dict(length=round(L, 3), rise=-n * STEP, ease=.2), kind='ramp', steps=False))
    out += [
        P('station', 'Modulo stazione', G3, f'Camera di osservazione più larga ({STATION_W:g} mm) e più alta, con panchina di sosta sommersa.', dict(length=500), kind='station'),
        P('pump_filter', 'Modulo pompa e filtro', G3, 'Vasca profonda con cartuccia filtrante estraibile, vano pompa, portagomma di mandata, pressacavo e coperchio di servizio.', dict(length=170), kind='pump'),
        P('tee', 'Derivazione a T', G3, 'Rettilineo con uscita laterale flangiata (inserti M4) e tronchetto di derivazione. Senza copertura.', dict(length=170), kind='tee'),
        P('start_cap', 'Testata di partenza', G4, 'Inizio chiuso con portagomma di ingresso (mandata pompa) e telaio di testata.', dict(length=150), ('none', 'male'), kind='cap'),
        P('end_cap', 'Testata finale con troppopieno', G4, 'Fine chiusa con troppopieno a 70 mm, scarico di fondo con tappo e piedini su entrambe le estremità.', dict(length=150), ('female', 'none'), kind='cap'),
        P('tunnel_in', 'Ingresso galleria (aperto → coperto)', G5, 'Prima metà aperta, seconda coperta: portale della galleria al giunto centrale.', dict(length=250), kind='tunnel', covered='end'),
        P('tunnel_out', 'Uscita galleria (coperto → aperto)', G5, 'Prima metà coperta, seconda aperta.', dict(length=250), kind='tunnel', covered='start'),
        P('open_250', 'Canale aperto 250', G5, 'Tratto senza copertura (vasca a vista).', dict(length=250), cover='none'),
    ]
    return out


_PIECES = _catalogue()
FAMILY = AquaticFamily()
