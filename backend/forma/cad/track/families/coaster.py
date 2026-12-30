"""Roller coaster family: steel three-tube track, lattice supports, articulated trains.

Cross-section of the track (section plane: u = left lateral, v = up of the deck):

    running rails   two round tubes  r = 2.5 at u = +-13, v = 22   (gauge 26 mm)
    spine           round tube       r = 4.5 at u = 0,    v = 13
    cross ties      "U" brackets 3.2 mm thick, hugging the spine and entering the
                    rails from the inner side only: the outer/lower quadrant of each
                    rail stays free for the train's guide and up-stop wheels.
    joint blocks    flat-bottomed blocks 30 x 10 mm, 18 mm long at both ends,
                    v = 0 is the deck underside the support cradle hugs.

Rolled pieces (banked curves, corkscrews) roll around a *heartline* placed above
the rails, like real coasters: the riders stay on a smooth line while the track
swings around them, and the deck never dips under its end height.
"""
from math import cos, sin, radians, pi
import math
import numpy as np

from ..builder import Body, Outline, rounded_rect, rounded_polygon, mirror_u, EPS
from ..family import TrackFamily, PieceDef, VehicleDef, PieceContext
from ..joints import JointSpec, standard_joints
from ..supports import SupportSpec
from ..path import Frame, _raw, ease_curve, plateau, sample_count

# --- track section (mm) -------------------------------------------------------
RAIL_U, RAIL_V, RAIL_R = 13., 22., 2.5
SPINE_V, SPINE_R = 13., 4.5
DECK_W, BLOCK_H, BLOCK_L = 30., 10., 18.
CRADLE_L = 34.
TIE_T = 3.2
TIE_PITCH = 14.
HEART_BANK, HEART_TWIST = 32., 32.
BANK_BLEND = .35                # fraction of a banked piece used to roll in / out

TRACK_RED = '#d42a2f'
SUPPORT_GREY = '#8d98a4'


def tie_profile():
    """Front view of a cross tie: a U bracket around the spine with arms into the rails."""
    a = RAIL_U - 1.2             # arm ends 1.3 mm inside the rail tube
    pts = [(-4.2, 8.9), (4.2, 8.9), (a, 20.3), (a, 22.7), (8.9, 22.7), (2.2, 13.5),
           (-2.2, 13.5), (-8.9, 22.7), (-a, 22.7), (-a, 20.3)]
    radii = [2., 2., .3, .3, 1.6, 1.0, 1.0, 1.6, .3, .3]
    return rounded_polygon(pts, radii)


def block_profile():
    """Joint block section: full-width flat bottom, rounded top edges and a collar that
    wraps the whole spine, so the spine's end face lies entirely inside the block face."""
    h, r, f = DECK_W / 2, SPINE_R + .8, 3.
    a = (r * r - (SPINE_V - BLOCK_H) ** 2) ** .5          # collar meets the block top at u = +-a
    o = Outline((-h, 0)).line(h, 0).line(h, BLOCK_H - f).arc_to(h - f, BLOCK_H, (h - f, BLOCK_H - f))
    o.line(a, BLOCK_H).arc_to(-a, BLOCK_H, (0, SPINE_V))
    o.line(-h + f, BLOCK_H).arc_to(-h, BLOCK_H - f, (-h + f, BLOCK_H - f))
    return o.profile()


# --- frames -------------------------------------------------------------------
def _unit(a):
    return a / np.linalg.norm(a, axis=-1)[..., None]


def coaster_frames(path, options, base):
    """Frames of the piece; heartline-rolled when the piece banks or twists.

    Loops and plain pieces use the core frames unchanged. The ends are always the
    core's level end frames (roll and its derivative vanish there).
    """
    if path.loop or not (path.bank or path.twist):
        return base
    Z = np.array((0., 0., 1.))
    h = HEART_TWIST if path.twist else HEART_BANK

    def centre(s):
        return _raw(path, s)

    def up0(t):
        u = Z[None, :] - (t @ Z)[:, None] * t
        return _unit(u)

    def tangent(fn, s, d=1e-5):
        return _unit(fn(np.clip(s + d, 0, 1)) - fn(np.clip(s - d, 0, 1)))

    def heart(s):
        return centre(s) + h * up0(tangent(centre, s))

    n = sample_count(path)
    if path.twist:
        n = min(200, max(n, 90))
    sd = np.linspace(0, 1, 40 * n + 1)
    hd = heart(sd)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(hd, axis=0), axis=1))])
    s = np.interp(np.linspace(0, arc[-1], n), arc, sd)
    s[0], s[-1] = 0., 1.
    H = heart(s)
    T = tangent(heart, s)
    U0 = up0(T)
    L0 = np.cross(U0, T)
    roll = np.radians(path.bank) * plateau(s, BANK_BLEND) + np.radians(path.twist) * ease_curve(s, path.ease)
    U = U0 * np.cos(roll)[:, None] + L0 * np.sin(roll)[:, None]
    L = np.cross(U, T)
    P = H - h * U
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    out = [Frame(tuple(map(float, P[i])), tuple(map(float, T[i])), tuple(map(float, U[i])), tuple(map(float, L[i])), float(seg[i]))
           for i in range(n)]
    # exact level ends (identical to the core frames)
    out[0], out[-1] = base[0], Frame(base[-1].p, base[-1].t, base[-1].u, base[-1].l, float(seg[-1]))
    return out


def tie_indices(frames, keep_out, pitch=TIE_PITCH):
    """Station indices for cross ties: about every ``pitch`` mm, outside the joint blocks."""
    total = frames[-1].s
    span = total - 2 * keep_out
    if span <= 0:
        return []
    k = max(1, int(round(span / pitch)))
    ss = np.array([f.s for f in frames])
    out = []
    for i in range(k):
        j = int(np.argmin(np.abs(ss - (keep_out + span * (i + .5) / k))))
        if 0 < j < len(frames) - 1 and (not out or j > out[-1]):
            out.append(j)
    return out


def tie_frames(frames, v=17.):
    """Frames for the ties, square to the tubes they join.

    On rolled pieces the tubes swing around the heartline, so their direction differs
    from the heartline tangent (up to ~30 degrees in a corkscrew). Each tie plane is
    made perpendicular to the curve through the middle of the section (u = 0, v = 17),
    which is within a few degrees of every tube: clean, robust intersections.
    """
    if not _rolled(frames):
        return frames
    pts = [f.at(0, v) for f in frames]
    tan = _curve_tangents(pts, frames[0].t, frames[-1].t)
    out = []
    for f, t in zip(frames, tan):
        t = np.asarray(t)
        u = np.asarray(f.u) - (np.asarray(f.u) @ t) * t
        u /= np.linalg.norm(u)
        l = np.cross(u, t)
        out.append(Frame(f.p, tuple(map(float, t)), tuple(map(float, u)), tuple(map(float, l)), f.s))
    return out


def _rolled(frames):
    """True when the section rolls along the piece (banking / twist)."""
    for f in frames:
        z = np.array((0., 0., 1.))
        t = np.asarray(f.t)
        u0 = z - (z @ t) * t
        n = np.linalg.norm(u0)
        if n > 1e-9 and abs((u0 / n) @ np.asarray(f.u) - 1) > 1e-6:
            return True
    return False


def segment_splits(n, ties):
    """Tube segment boundaries: halfway between ties, so every tie crosses a short, light segment."""
    # no junction inside the joint blocks; one just before the first and after the last tie,
    # so that the end segments (through the blocks) do not also carry a tie
    cuts = [0]
    marks = list(ties)
    if len(marks) >= 2:
        h = (marks[1] - marks[0]) // 2
        marks = [marks[0] - 2 * h] + marks + [marks[-1] + 2 * h]
    for a, b in zip(marks, marks[1:]):
        if b - a >= 2:
            m = (a + b) // 2
            if m not in (0, n - 1) and m > cuts[-1]:
                cuts.append(m)
    if cuts[-1] != n - 1:
        cuts.append(n - 1)
    return cuts


def _curve_tangents(pts, t0, t1):
    """Unit tangents of the sampled curve (5-point stencil); exact frame tangents at the level ends."""
    P = np.asarray(pts, float)
    n = len(P)
    D = np.zeros_like(P)
    for i in range(n):
        if 2 <= i <= n - 3:
            D[i] = (-P[i + 2] + 8 * P[i + 1] - 8 * P[i - 1] + P[i - 2])
        elif 1 <= i <= n - 2:
            D[i] = P[i + 1] - P[i - 1]
    D[0], D[-1] = t0, t1
    return _unit(D)


def segmented_tube(b: Body, frames, radius, u, v, splits, label, shell=True):
    """Round rail made of exact canal-surface segments.

    Each segment interpolates every station it spans (stations are ~6 mm apart, so the
    tube follows the analytic curve far inside 0.01 mm) and starts / ends with the
    true curve tangent, so neighbouring segments share the same circular face.
    Short segments keep the surfaces light: booleans with the ties are fast and robust.
    """
    import cadquery as cq
    from ..builder import _spline, _vec
    pts = [f.at(u, v) for f in frames]
    tan = _curve_tangents(pts, frames[0].t, frames[-1].t)
    wires = []
    # one circle per junction, shared by both segments: their end faces are identical
    rings = {i: cq.Wire.assembleEdges([cq.Edge.makeCircle(radius, _vec(pts[i]), _vec(tuple(tan[i])))]) for i in splits}
    for k, (a, c) in enumerate(zip(splits, splits[1:])):
        sub = pts[a:c + 1]
        wire = _spline(sub, tuple(tan[a]), tuple(tan[c]))
        seg = None
        # exact end circles shared with the neighbours first, then the plain shell, then the core pipe
        variants = [dict(shell=True, end_wire=rings[c]), dict(shell=True),
                    dict(shell=True, end_wire=rings[c], discrete=True), dict(shell=True, discrete=True)] if shell else []
        for kw in variants + [dict(shell=False)]:
            seg = canal(wire, rings[a], **kw)
            if not kw['shell'] or (_sound_tube(seg, wire, radius)
                                   and all(_boolean_ok(seg, q, radius) for q in sub[1:-1:2] or sub[len(sub) // 2:][:1])):
                break
        b.solid('add', seg, f'{label} tratto {k + 1}')
        wires.append(wire)
    return wires


def _sound_tube(seg, wire, radius):
    """A swept tube must hold pi r^2 L of volume: a sweep that folds (the surface crosses
    itself) still passes the validity check but loses volume."""
    try:
        return abs(seg.Volume() - math.pi * radius ** 2 * wire.Length()) < .01 * math.pi * radius ** 2 * wire.Length()
    except Exception:
        return False


def _boolean_ok(seg, centre, radius):
    """A pipe shell occasionally builds a valid-looking solid that booleans see as empty
    (all of it or only along a stretch): intersect it with a small cube on its centre
    line and check the cube comes back whole (the caller probes every other station)."""
    import cadquery as cq
    a = .55 * radius
    cube = cq.Solid.makeBox(2 * a, 2 * a, 2 * a, cq.Vector(centre[0] - a, centre[1] - a, centre[2] - a))
    try:
        return abs(seg.intersect(cube).Volume() - cube.Volume()) < 1e-3 * cube.Volume()
    except Exception:
        return False


def canal(path, circle_wire, shell=True, end_wire=None, discrete=False):
    """Circular pipe along ``path``.

    Default: a pipe shell (corrected Frenet) limited to degree-5 patches: radius error
    below 1e-6 mm and light surfaces, so booleans with the ties stay fast even on
    twisted segments (the plain pipe reaches degree 14 there).  ``shell=False`` uses the
    core pipe (radius error < 0.002 mm), the fallback when a rare boolean fails.
    ``end_wire``: the exact end circle (the start circle of the next segment), so that
    neighbouring segments share identical faces instead of two approximations of one.
    """
    import cadquery as cq
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from ..builder import _pipe
    if shell:
        try:
            ps = BRepOffsetAPI_MakePipeShell(path.wrapped)
            if discrete:
                ps.SetDiscreteMode()              # nearly straight stretches: Frenet is undefined
            else:
                ps.SetMode(False)                 # corrected Frenet
            ps.SetMaxDegree(5)
            ps.SetMaxSegments(64)
            ps.SetTolerance(1e-5, 1e-5, 1e-4)
            ps.Add(circle_wire.wrapped)
            if end_wire is not None:
                ps.Add(end_wire.wrapped)
            ps.Build()
            if ps.IsDone() and ps.MakeSolid():
                solids = cq.Shape.cast(ps.Shape()).Solids()
                if len(solids) == 1 and solids[0].isValid():
                    return solids[0]
        except Exception:
            pass
    return _pipe(path, cq.Face.makeFromWires(circle_wire))



# --- family ---------------------------------------------------------------------
def _p(id, label, group, description, ends=('female', 'male'), options=None, **path):
    return PieceDef(id, label, group, description, path, tuple(ends), options or {})


class CoasterFamily(TrackFamily):
    id = 'coaster'
    label = 'Montagne russe'
    description = ('Ottovolante in acciaio a tre tubi: due rotaie tonde e una spina centrale, '
                   'traversine a U, giro della morte, avvitamento ed elica. Treni articolati con '
                   'ruote portanti, laterali e antisollevamento.')
    height_step = 25.
    gauge = 2 * RAIL_U
    deck_width = DECK_W
    color = TRACK_RED
    support_style = 'lattice'

    def __init__(self):
        self._pieces = self._catalogue()

    # -- catalogue -------------------------------------------------------------
    def _catalogue(self):
        R, C, B, S, X, A = 'Rettilinei', 'Curve', 'Curve sopraelevate', 'Salite e discese', 'Elementi speciali', 'Adattatori'
        return [
            _p('straight_xs', 'Rettilineo corto 60', R, 'Tratto dritto da 60 mm, utile per pareggiare i circuiti.', length=60),
            _p('straight_s', 'Rettilineo 100', R, 'Tratto dritto da 100 mm.', length=100),
            _p('straight_m', 'Rettilineo 150', R, 'Tratto dritto da 150 mm: il pezzo base.', length=150),
            _p('straight_l', 'Rettilineo 220', R, 'Tratto dritto lungo da 220 mm.', length=220),
            _p('straight_xl', 'Rettilineo 300', R, 'Tratto dritto lunghissimo da 300 mm.', length=300),
            _p('curve_90_s', 'Curva 90° stretta (R120)', C, 'Curva a sinistra di 90° con raggio 120 mm.', turn=90, radius=120),
            _p('curve_90_m', 'Curva 90° (R180)', C, 'Curva a sinistra di 90° con raggio 180 mm.', turn=90, radius=180),
            _p('curve_90_l', 'Curva 90° larga (R250)', C, 'Curva a sinistra di 90° con raggio 250 mm.', turn=90, radius=250),
            _p('curve_90_m_dx', 'Curva 90° destra (R180)', C, 'Curva a destra di 90° con raggio 180 mm.', turn=-90, radius=180),
            _p('curve_45_s', 'Curva 45° stretta (R120)', C, 'Curva a sinistra di 45° con raggio 120 mm.', turn=45, radius=120),
            _p('curve_45_m', 'Curva 45° (R180)', C, 'Curva a sinistra di 45° con raggio 180 mm.', turn=45, radius=180),
            _p('curve_45_m_dx', 'Curva 45° destra (R180)', C, 'Curva a destra di 45° con raggio 180 mm.', turn=-45, radius=180),
            _p('curve_30_l', 'Curva 30° larga (R250)', C, 'Curva dolce a sinistra di 30° con raggio 250 mm.', turn=30, radius=250),
            _p('banked_90', 'Curva sopraelevata 90°', B, 'Curva a sinistra di 90° inclinata di 40° verso l’interno.', turn=90, radius=180, bank=40),
            _p('banked_90_dx', 'Curva sopraelevata 90° destra', B, 'Curva a destra di 90° inclinata di 40° verso l’interno.', turn=-90, radius=180, bank=-40),
            _p('banked_45', 'Curva sopraelevata 45°', B, 'Curva larga a sinistra di 45° inclinata di 30°.', turn=45, radius=250, bank=30),
            _p('banked_180', 'Curva a ferro di cavallo 180°', B, 'Inversione di marcia a sinistra con raggio 150 mm, inclinata di 55°.', turn=180, radius=150, bank=55),
            _p('lift_1', 'Salita 1 livello', S, 'Sale di 25 mm (un livello di sostegno) in 150 mm, con catena di traino.', options={'chain': True}, length=150, rise=25),
            _p('lift_2', 'Salita 2 livelli', S, 'Sale di 50 mm in 220 mm, con catena di traino.', options={'chain': True}, length=220, rise=50, ease=.35),
            _p('lift_4', 'Salita con catena 4 livelli', S, 'Rampa di lancio: sale di 100 mm in 340 mm con catena e cremagliera antiritorno.', options={'chain': True}, length=340, rise=100, ease=.25),
            _p('drop_1', 'Discesa 1 livello', S, 'Scende di 25 mm in 150 mm.', length=150, rise=-25),
            _p('drop_2', 'Discesa 2 livelli', S, 'Scende di 50 mm in 220 mm.', length=220, rise=-50, ease=.35),
            _p('drop_4', 'Discesa mozzafiato 4 livelli', S, 'Picchiata: scende di 100 mm in 320 mm.', length=320, rise=-100, ease=.3),
            _p('hill_up', 'Collina: metà in salita', S, 'Prima metà di una collina a gravità zero: sale di 50 mm in 210 mm con profilo a S. Abbinala a «Collina: metà in discesa».', length=210, rise=50, ease=.5),
            _p('hill_down', 'Collina: metà in discesa', S, 'Seconda metà della collina a gravità zero: scende di 50 mm in 210 mm.', length=210, rise=-50, ease=.5),
            _p('curve_lift_90', 'Curva in salita 90°', S, 'Curva a sinistra di 90° (R180) che sale di 50 mm con la catena di sollevamento.', options={'chain': True}, turn=90, radius=180, rise=50),
            _p('s_curve', 'Curva a S sinistra', X, 'Spostamento laterale di 60 mm verso sinistra in 220 mm.', length=220, offset=60),
            _p('s_curve_dx', 'Curva a S destra', X, 'Spostamento laterale di 60 mm verso destra in 220 mm.', length=220, offset=-60),
            _p('helix', 'Elica 360° in discesa', X, 'Giro completo inclinato che scende di 100 mm e si allarga verso l’esterno di 80 mm.', turn=360, radius=130, rise=-100, offset=-80, bank=30),
            _p('loop', 'Giro della morte', X, 'Anello verticale di raggio 150 mm; l’uscita è spostata di 60 mm a sinistra per non scontrarsi con l’ingresso.', loop=360, loop_radius=150, offset=60),
            _p('corkscrew', 'Avvitamento (cavatappi)', X, 'Il binario ruota di 360° attorno alla linea dei passeggeri in 540 mm.', length=540, twist=360, ease=.25),
            _p('airtime_hill', 'Collina a gravità zero', X, 'Gobba di 40 mm su 310 mm: il brivido della sospensione. Estremità in piano alla stessa quota.', length=310, wave=40),
            _p('station', 'Stazione con banchina', X, 'Rettilineo di 220 mm con banchina d’imbarco, ringhiera e pinze freno.', options={'station': True, 'brakes': True}, length=220),
            _p('brake_run', 'Tratto frenante', X, 'Rettilineo di 160 mm con pinze freno sulla spina centrale.', options={'brakes': True}, length=160),
            _p('buffer_end', 'Fine corsa con respingenti', X, 'Terminale: giunto femmina all’inizio, respingenti alla fine.', ends=('female', 'none'), options={'buffer': True}, length=100),
            _p('start_end', 'Inizio linea con respingenti', A, 'Terminale di partenza: respingenti all’inizio, giunto maschio alla fine.', ends=('none', 'male'), options={'buffer': True}, length=100),
            _p('adapter_mm', 'Adattatore maschio-maschio', A, 'Rettilineo di 60 mm con due giunti maschi: inverte il verso dei giunti.', ends=('male', 'male'), length=60),
            _p('adapter_ff', 'Adattatore femmina-femmina', A, 'Rettilineo di 60 mm con due giunti femmina: inverte il verso dei giunti.', ends=('female', 'female'), length=60),
        ]

    def pieces(self):
        return list(self._pieces)

    def vehicles(self):
        from .coaster_vehicles import VEHICLES
        return list(VEHICLES)

    # -- geometry ----------------------------------------------------------------
    def joint_spec(self, style='auto'):
        if style in ('auto', 'peg'):
            return JointSpec(style='peg', neck=5., reach=6., pegs=((-8., 5.), (8., 5.)))
        if style == 'dovetail':
            return JointSpec(style='dovetail', u=0., v0=0., height=6., neck=8., knob=14., reach=10.)
        if style == 'puzzle':
            return JointSpec(style='puzzle', u=0., v0=0., height=6., neck=6., knob=11., reach=12.)
        raise ValueError(f'Giunto «{style}» non disponibile per le montagne russe')

    def support_spec(self, style='auto'):
        if style not in ('auto', 'lattice'):
            raise ValueError('Le montagne russe usano sostegni a traliccio')
        return SupportSpec(step=self.height_step, cradle_width=DECK_W, cradle_length=CRADLE_L, lip=6., lip_thickness=2.4,
                           floor=3., column=16., foot=50., foot_thickness=3.5, tenon=7., tenon_height=6.,
                           style='lattice', color=SUPPORT_GREY,
                           extra={'saddle_depth': 4.0})   # mid-span saddles hug the tie bottoms / spine

    def support_frames(self, path, options, frames):
        """Real deck frames (heartline roll) for mid-span saddles on banked / twisted pieces."""
        return coaster_frames(path, options, frames)

    def build_piece(self, ctx: PieceContext):
        piece, opts = ctx.piece, ctx.options
        frames = coaster_frames(ctx.path, opts, ctx.frames)
        # If a rare boolean fails on a twisted piece: core pipes, then shifted ties.
        tries = ((BLOCK_L + 5, True), (BLOCK_L + 5, False), (BLOCK_L + 7.5, True))
        for attempt, (keep_out, shell) in enumerate(tries):
            b, probes = self._assemble(ctx, frames, keep_out, shell)
            if prefuse(b, probes, chunked_first=bool(ctx.path.twist)) or attempt == len(tries) - 1:
                break
        standard_joints(b, frames[0], frames[-1], ctx.joint, ctx.clearance, piece.ends, fits=ctx.fits)
        return [b.part()]

    def _assemble(self, ctx, frames, keep_out, shell=True):
        piece, opts = ctx.piece, ctx.options
        first, last = frames[0], frames[-1]
        b = Body(piece.label, str(opts.get('color', TRACK_RED)), 'track')
        ties = tie_indices(frames, keep_out)
        splits = segment_splits(len(frames), ties)
        # probe points: one station per tube segment; every inner station on rolled pieces
        where = range(1, len(frames) - 1) if _rolled(frames) else [(a + c) // 2 for a, c in zip(splits, splits[1:])]
        probes = [frames[i].at(u, v) for i in where for u, v in ((RAIL_U, RAIL_V), (-RAIL_U, RAIL_V), (0., SPINE_V))]
        for sg in (1, -1):
            segmented_tube(b, frames, RAIL_R, sg * RAIL_U, RAIL_V, splits, 'Rotaia ' + ('sinistra' if sg > 0 else 'destra'), shell)
        segmented_tube(b, frames, SPINE_R, 0., SPINE_V, splits, 'Spina centrale', shell)
        # joint blocks (straight along the end tangent: flat bottom for the cradle)
        blk, tie = block_profile(), tie_profile()
        for f, dw, name in ((first, 0., 'inizio'), (last, -1., 'fine')):
            # block + head tie pre-fused: one simple prism group per end
            tmp = Body('tmp')
            tmp.cross('add', f, blk, BLOCK_L, centered=False, dw=dw * BLOCK_L)
            # head tie set back 0.6 mm: the rail end faces stay free of partially overlapping faces
            tmp.cross('add', f, tie, 4., centered=False, dw=.6 if dw == 0 else -4.6)
            b.solid('add', tmp.shape(), f'Blocco giunto {name}')
        if ctx.ties:
            tf = tie_frames(frames)
            for i, j in enumerate(ties):
                b.cross('add', tf[j], tie, TIE_T, f'Traversina {i + 1}')
        if opts.get('chain'):
            _chain(b, frames)
        if opts.get('brakes'):
            _brakes(b, frames)
        if opts.get('station'):
            _platform(b, frames)
        if opts.get('buffer'):
            _buffer(b, first if piece.ends[0] == 'none' else last, piece.ends[0] == 'none')
        return b, probes

    def build_vehicle(self, lead, modules, clearance, options, fits=None):
        from .coaster_vehicles import build_train
        return build_train(lead, modules, clearance, options, fits)


def prefuse(b: Body, probes=(), fuzzy=(1e-5, 1e-4), chunked_first=False):
    """Fuse the collected solids (fuzzy 0.01 um, then 0.1 um; parallel).

    The result is accepted only if it is one valid solid, not smaller than its tube
    segments, that still contains every probe point: a boolean that silently drops a
    piece of rail is rejected.  Strategies: one boolean of everything; consecutive
    chunks fused first, then the chunks (twisted pieces start with this one: the big
    boolean of a corkscrew loses a rail stretch); glued tubes.  On failure the solids
    stay in the Body and the caller retries with other tube surfaces, then the core
    fusion (with its diagnostics) runs.
    """
    if len(b.adds) < 2:
        return True
    one = lambda: any(_fuse_all(b, probes, f) for f in fuzzy)
    chunks = lambda: _fuse_chunked(b, probes)
    order = (chunks, one) if chunked_first else (one, chunks)
    return any(f() for f in order) or _fuse_glued(b, probes)


def _station_group(label, n_seg):
    """Segment number a labelled solid belongs to (None: fused at the end)."""
    if ' tratto ' in label:
        return int(label.split(' tratto ')[1].split('/')[0])
    if label.startswith('Traversina '):
        return int(label.split()[1]) + 1           # tie n crosses segment n + 1
    if label == 'Blocco giunto inizio':
        return 1
    if label == 'Blocco giunto fine':
        return n_seg
    return None


def _fuse_chunked(b, probes, size=5):
    """Fuse runs of ``size`` consecutive tube segments with their ties, check each, then
    fuse the chunks (they meet only on the shared end circles of the tube segments)."""
    try:
        n_seg = max((_station_group(l, 0) or 0) for _, l in b.adds if ' tratto ' in l)
        groups, rest = {}, []
        for sh, label in b.adds:
            g = _station_group(label, n_seg)
            if g is None:
                rest.append(sh)
            else:
                groups.setdefault((g - 1) // size, []).append(sh)
        parts = []
        for k in sorted(groups):
            vol = sum(x.Volume() for x in groups[k])
            out = _bop(groups[k], 1e-5)
            sol = out.clean().Solids() if out is not None else []
            if len(sol) != 1 or not sol[0].isValid() or sol[0].Volume() > vol + 1e-6:
                return False
            parts.append(sol[0])
        out = _bop(parts + rest, 1e-5)
        if out is None:
            return False
        solids = out.clean().Solids()
        if len(solids) == 1 and solids[0].isValid() and _whole(solids[0], b) and _contains(solids[0], probes):
            b.adds = [(solids[0], 'Binario')]
            b._shape = None
            return True
    except Exception:
        pass
    return False


def _bop(shapes, fuzzy=0., glue=False):
    import cadquery as cq
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.TopTools import TopTools_ListOfShape
    from OCP.BOPAlgo import BOPAlgo_GlueShift
    args, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
    args.Append(shapes[0].wrapped)
    for t in shapes[1:]:
        tools.Append(t.wrapped)
    op = BRepAlgoAPI_Fuse()
    op.SetArguments(args)
    op.SetTools(tools)
    op.SetRunParallel(True)
    op.SetNonDestructive(True)
    op.SetCheckInverted(True)
    if fuzzy:
        op.SetFuzzyValue(fuzzy)
    if glue:
        op.SetGlue(BOPAlgo_GlueShift)
    op.Build()
    if not op.IsDone():
        return None
    return cq.Shape.cast(op.Shape())


def _fuse_glued(b, probes):
    """Fallback for twisted pieces: the segments of each tube only share their end
    faces, so they are glued into one tube first; then everything is fused."""
    try:
        groups, rest = {}, []
        for sh, label in b.adds:
            if ' tratto ' in label:
                groups.setdefault(label.split(' tratto ')[0], []).append(sh)
            else:
                rest.append(sh)
        tubes = []
        for segs in groups.values():
            g = _bop(segs, glue=True) if len(segs) > 1 else segs[0]
            if g is None or len(g.Solids()) != 1:
                return False
            tubes.append(g.Solids()[0])
        for fz in (0., 1e-5):
            out = _bop(tubes + rest, fz)
            if out is None:
                continue
            solids = out.clean().Solids()
            if len(solids) == 1 and solids[0].isValid() and _whole(solids[0], b) and _contains(solids[0], probes):
                b.adds = [(solids[0], 'Binario')]
                b._shape = None
                return True
    except Exception:
        pass
    return False


def _fuse_all(b, probes, fuzzy):
    import cadquery as cq
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.TopTools import TopTools_ListOfShape
    try:
        args, tools = TopTools_ListOfShape(), TopTools_ListOfShape()
        args.Append(b.adds[0][0].wrapped)
        for s, _ in b.adds[1:]:
            tools.Append(s.wrapped)
        op = BRepAlgoAPI_Fuse()
        op.SetArguments(args)
        op.SetTools(tools)
        op.SetFuzzyValue(fuzzy)
        op.SetRunParallel(True)
        op.Build()
        if not op.IsDone():
            return False
        out = cq.Shape.cast(op.Shape()).clean()
        solids = out.Solids()
        if len(solids) == 1 and solids[0].isValid() and _whole(solids[0], b) and _contains(solids[0], probes):
            b.adds = [(solids[0], 'Binario')]
            b._shape = None
            return True
    except Exception:
        pass
    return False


def _whole(solid, b):
    """The union cannot be smaller than its disjoint tube segments: catches a boolean that
    silently drops a stretch of rail between two probe points."""
    tubes = sum(sh.Volume() for sh, label in b.adds if ' tratto ' in label)
    return solid.Volume() >= .999 * tubes


def _contains(solid, points):
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt
    cl = BRepClass3d_SolidClassifier(solid.wrapped)
    for p in points:
        cl.Perform(gp_Pnt(*p), 1e-6)
        if cl.State() != TopAbs_IN:
            return False
    return True


# --- piece details --------------------------------------------------------------
def _span(frames, margin):
    total = frames[-1].s
    return [f for f in frames if margin <= f.s <= total - margin]


def _chain(b: Body, frames):
    """Lift chain trough on the spine with an anti-rollback ratchet."""
    inner = _span(frames, BLOCK_L + 4)
    if len(inner) < 3:
        return
    # low enough that the train's brake fin (bottom at v = 22) clears the teeth by ~3.8 mm on crests and sags
    trough = Outline((-3.0, 14.4)).line(3.0, 14.4).line(3.0, 17.4).line(1.7, 17.4).line(1.7, 15.8) \
        .line(-1.7, 15.8).line(-1.7, 17.4).line(-3.0, 17.4).profile()
    b.sweep('add', inner, trough, 'Canalina catena')
    # ratchet teeth: profile in (w, v), extruded across the trough
    tooth = [(-2.6, 15.2), (2.0, 15.2), (2.0, 18.2), (1.0, 18.2)]
    total = inner[-1].s - inner[0].s
    k = int(total // 9)
    ss = np.array([f.s for f in inner])
    for i in range(k):
        f = inner[int(np.argmin(np.abs(ss - (inner[0].s + 4.5 + 9 * i))))]
        nl = tuple(-c for c in f.l)   # plane (T, U): normal -L
        b.prism('add', f.at(u=1.7 + .3), nl, f.t, tooth, 3.4 + .6, f'Dente antiritorno {i + 1}')


def _brakes(b: Body, frames):
    """Brake calipers: pairs of pads either side of the train's central fin."""
    inner = _span(frames, BLOCK_L + 8)
    if not inner:
        return
    total = inner[-1].s - inner[0].s
    k = max(1, int(total // 34))
    ss = np.array([f.s for f in inner])
    pad = rounded_polygon([(1.7, 14.5), (4.6, 14.5), (4.6, 23.2), (1.7, 23.2)], [0, 0, 1.0, .6])
    base = rounded_rect(-5.4, 14.0, 5.4, 17.6, 1.2)
    for i in range(k):
        f = inner[int(np.argmin(np.abs(ss - (inner[0].s + total * (i + .5) / k))))]
        b.cross('add', f, base, 14., f'Base pinza freno {i + 1}')
        for sg in (1, -1):
            prof = pad if sg > 0 else mirror_u(pad)
            b.cross('add', f, prof, 12., f'Pattino freno {i + 1}')


def _platform(b: Body, frames):
    """Boarding platform on the left at car-floor level, carried by brackets under the train."""
    f0, f1 = frames[0], frames[-1]
    length = f1.s
    w0, w1 = BLOCK_L + 6, length - BLOCK_L - 6
    u0, u1, top = 28., 54., 33.
    # deck slab (straight piece: a prism along the track)
    slab = rounded_rect(w0, u0, w1, u1, 3.)
    b.deck_prism('add', f0, slab, top - 3., 3., 'Banchina')
    # brackets: from the spine, under the wheel carriers (v <= 11), then up to the slab
    n = max(2, int((w1 - w0) // 60) + 1)
    bracket = rounded_polygon([(-2., 7.0), (49., 7.0), (49., top - 2.), (44., top - 2.), (44., 11.5), (-2., 11.5)],
                              [0, 1.5, .5, .5, 2.5, 0])
    for i in range(n):
        w = w0 + 6 + (w1 - w0 - 12) * i / (n - 1)
        b.prism('add', f0.at(w=w - 2.), f0.t, f0.l, bracket, 4., f'Mensola banchina {i + 1}')
    # railing on the outer edge: posts + handrail with rounded ends
    posts = max(3, int((w1 - w0) // 30) + 1)
    for i in range(posts):
        w = w0 + 4 + (w1 - w0 - 8) * i / (posts - 1)
        b.cylinder('add', f0.at(w=w, u=u1 - 2.5, v=top - EPS - .5), (0, 0, 1), 2.2, 15.5, f'Paletto ringhiera {i + 1}')
    b.cylinder('add', f0.at(w=w0 + 4 - 1.3, u=u1 - 2.5, v=top + 14.), (1, 0, 0), 2.6, w1 - w0 - 8 + 2.6, 'Corrimano')
    for w in (w0 + 4 - 1.3, w1 - 4 + 1.3):
        b.sphere('add', f0.at(w=w, u=u1 - 2.5, v=top + 14.), 2.6, 'Pomolo corrimano')
    # mid rail
    b.cylinder('add', f0.at(w=w0 + 4, u=u1 - 2.5, v=top + 6.), (1, 0, 0), 1.6, w1 - w0 - 8, 'Traverso ringhiera')
    # boarding edge: a yellow-line groove look (raised strip) and a small control booth at the far end
    b.deck_prism('add', f0, rounded_rect(w0 + 3, u0 + 1.5, w1 - 3, u0 + 4, 1.2), top - EPS, .8, 'Bordo di sicurezza')
    booth = rounded_rect(w1 - 26, u0 + 9, w1 - 6, u1 - 6, 3.)
    b.deck_prism('add', f0, booth, top - EPS, 16., 'Cabina operatore')
    b.deck_prism('add', f0, rounded_rect(w1 - 28, u0 + 7, w1 - 4, u1 - 4, 3.5), top + 16. - EPS, 2.2, 'Tetto cabina')
    b.deck_prism('cut', f0, rounded_rect(w1 - 23, u0 + 8, w1 - 9, u0 + 10, .8), top + 6., 7., 'Finestra cabina')


def _buffer(b: Body, f: Frame, at_start: bool):
    """Buffer stop on the free end: rounded portal with two spring buffers."""
    sg = 1 if at_start else -1            # material lies along +sg*T from the end
    d = 12.
    side = Outline((0, BLOCK_H - 1)).line(d, BLOCK_H - 1).line(d, 33.).arc_to(d - 4, 37., (d - 4, 33.)) \
        .line(3., 37.).arc_to(0, 34., (3., 34.)).profile()
    if not at_start:
        side = side.mapped(lambda p: (-p[0], p[1]))
        side = type(side)('outline', [(e[0], *reversed(e[1:])) for e in reversed(side.data)])
    half = DECK_W / 2 + 1.
    nl = tuple(-c for c in f.l)           # plane (T, U): normal -L
    b.prism('add', f.at(u=half), nl, f.t, side, 2 * half, 'Portale respingenti')
    into = tuple(sg * c for c in f.t)     # toward the arriving train
    for u in (-9., 9.):
        b.cylinder('add', f.at(u=u, v=29., w=sg * (d - 1.)), into, 5.5, 7., 'Respingente')
        b.cylinder('add', f.at(u=u, v=29., w=sg * (d + 5.5)), into, 9., 2.4, 'Piattello respingente')


FAMILY = CoasterFamily()
