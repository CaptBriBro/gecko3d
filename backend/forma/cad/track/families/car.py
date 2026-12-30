"""Car track family: two-lane toy race track for small printed cars.

Cross-section of the road deck (section plane: u = left lateral, v = up):

    slab            v = 0 .. 6        flat road surface on top (v = 6)
    lanes           2 x 40 mm, lane centres u = +-20 (right lane = u < 0)
    guide slots     3 mm wide, 3 mm deep, round bottom, on each lane centre
                    (options['guide'], default True): the cars' guide pin rides in it
    lane divider    raised strip 2 x 0.6 mm on u = 0
    side walls      u = +-40 .. +-45, top at v = 14, round top (r 2.5), concave
                    r 2 fillet to the road: they keep the cars on the track
    underside       3 longitudinal channels 3 mm deep save material (ribs stay
                    under the slots and the walls); the 26 mm joint segments at
                    both ends have a flat, full-width (90 mm) bottom for the
                    support cradle
    joints          two exact-circle puzzle joints side by side (u = +-30), female
                    at the start, male at the end; the slots and the divider run
                    between them.

Every section is swept with ``Body.sweep`` (exact under banking and loops).
Plan-view details on flat curves (red/white kerbs) are exact annular sectors;
straights use exact prisms. Inserts in another colour (kerbs, gantry, truss,
tunnel roof, tyre wall) are separate printable parts that sit on the deck.
"""
from dataclasses import replace
from math import cos, sin, tan, atan, radians, degrees, sqrt, asin, acos, pi
import numpy as np

import cadquery as cq

from ..builder import Body, Outline, rounded_rect, rounded_polygon, polygon, EPS, as_profile, section_plane, _fit
from ..family import TrackFamily, PieceDef, PieceContext
from ..joints import JointSpec, add_joint
from ..supports import SupportSpec
from ..path import Frame, plateau, _raw

# --- section (mm) ----------------------------------------------------------------
LANE = 40.
LANE_U = 20.                 # lane centre offset; right lane = -LANE_U
HALF = 45.                   # half deck width (outer wall faces)
DECK_W = 2 * HALF
WALL_IN = 40.                # inner wall face
SLAB = 6.                    # road surface height above the deck underside
WALL_TOP = 14.
SLOT_W, SLOT_D = 3., 3.
CHANNELS = ((22.5, 37.),)  # plus the central channel |u| < CH_MID
CH_DEPTH = 3.
CH_MID = 17.5
JOINT_U = 30.
CRADLE_L = 34.
ZONE = CRADLE_L / 2 + 9.     # joint segment length at each end (flat seat >= 17 mm)
STEP = 20.
R1, R2 = 180., 280.

ASPHALT = '#41464d'
KERB_RED = '#d7262b'
KERB_WHITE = '#f3f3f0'
STEEL_RED = '#b8322a'
GANTRY = '#e9e9e4'
STONE = '#9b8a6e'
TYRE = '#26282b'
SUPPORT = '#a7afb8'


# --- profiles ----------------------------------------------------------------------
def deck_outline(guide=True, channels=True, right_wall=True, divider=True):
    """Exact deck section: slab, slots, divider, round-topped walls, underside channels."""
    pts, rr = [], []

    def P(u, v, r=0.):
        pts.append((u, v))
        rr.append(r)
    # underside, left to right (u from -45 to 45)
    P(-HALF, 0, 1.)
    if channels:
        for a, b in channel_spans():
            P(a, 0)
            if channels != 'split':          # 'split': flat bottom, same vertices
                P(a, CH_DEPTH)
                P(b, CH_DEPTH)
            P(b, 0)
    P(HALF, 0, 1.)
    # left wall (u > 0), then the road top from left to right
    P(HALF, WALL_TOP, 2.5)
    P(WALL_IN, WALL_TOP, 2.5)
    P(WALL_IN, SLAB, 2.)

    def slot(c):
        if not guide:
            return
        h = SLOT_W / 2
        P(c + h, SLAB)
        P(c + h, SLAB - SLOT_D, h)
        P(c - h, SLAB - SLOT_D, h)
        P(c - h, SLAB)
    slot(LANE_U)
    if divider:
        P(1., SLAB)
        P(1., SLAB + .6, .3)
        P(-1., SLAB + .6, .3)
        P(-1., SLAB)
    slot(-LANE_U)
    if right_wall:
        P(-WALL_IN, SLAB, 2.)
        P(-WALL_IN, WALL_TOP, 2.5)
        P(-HALF, WALL_TOP, 2.5)
    else:
        P(-HALF, SLAB, 0.)
    return rounded_polygon(pts, rr)


def channel_spans():
    """Lateral spans (u0, u1) of the underside channels."""
    return [(-b, -a) for a, b in reversed(CHANNELS)] + [(-CH_MID, CH_MID)] + list(CHANNELS)


def slot_profile(c, top=SLAB + 1.):
    """Guide slot cutter (u, v): round bottom at v = SLAB - SLOT_D."""
    h = SLOT_W / 2
    o = Outline((c + h, top))
    o.line(c - h, top).line(c - h, SLAB - SLOT_D + h)
    o.arc_to(c + h, SLAB - SLOT_D + h, (c, SLAB - SLOT_D + h))
    return o.profile()


def _xz_prism(b: Body, op, profile, y0, y1, label=''):
    """Prism of a side-view profile (x, z) between y0 > y1 (extruded along -Y)."""
    return b.prism(op, (0, y0, 0), (0, -1, 0), (1, 0, 0), profile, y0 - y1, label)


def _yz_prism(b: Body, op, profile, x0, x1, label=''):
    """Prism of a front-view profile (y, z) from x0 to x1 (extruded along +X)."""
    return b.prism(op, (x0, 0, 0), (1, 0, 0), (0, 1, 0), profile, x1 - x0, label)


def sector(cx, cy, r0, r1, p0, p1):
    """Exact annular sector (plan) between radii r0 < r1 and polar angles p0 < p1 (rad)."""
    def P(r, p):
        return (cx + r * cos(p), cy + r * sin(p))
    o = Outline(P(r0, p0))
    o.line(*P(r1, p0))
    o.arc_to(*P(r1, p1), (cx, cy))
    o.line(*P(r0, p1))
    o.arc_to(*P(r0, p0), (cx, cy), cw=True)
    return o.profile()


# --- frames helpers ------------------------------------------------------------------
def _frame_xz(x, z, theta, s):
    """Frame of a path in the XZ plane (heading +X, pitched by theta)."""
    c, si = cos(theta), sin(theta)
    return Frame((float(x), 0., float(z)), (c, 0., si), (-si, 0., c), (0., 1., 0.), float(s))


def banked_frames(path, base):
    """Banked curve frames pivoting about the inner bottom edge.

    The core rolls the section around the centreline, which would push the
    inner edge below the floor. Here the centreline is lifted by
    HALF * |sin(roll)| (C2, zero at both ends), so the inner deck edge stays on
    the floor plane while the outer edge rises: like a real banked turn.
    """
    if not path.bank:
        return base
    Z = np.array((0., 0., 1.))
    bank = radians(path.bank)

    def centre(s):
        p = _raw(path, s)
        roll = bank * plateau(s, .5)
        p[:, 2] += HALF * np.abs(np.sin(roll))
        return p

    def unit(a):
        return a / np.linalg.norm(a, axis=-1)[..., None]

    n = len(base)
    sd = np.linspace(0, 1, 40 * n + 1)
    cd = centre(sd)
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(cd, axis=0), axis=1))])
    s = np.interp(np.linspace(0, arc[-1], n), arc, sd)
    s[0], s[-1] = 0., 1.
    P = centre(s)
    d = 1e-5
    T = unit(centre(np.clip(s + d, 0, 1)) - centre(np.clip(s - d, 0, 1)))
    U0 = unit(Z[None, :] - (T @ Z)[:, None] * T)
    L0 = np.cross(U0, T)
    roll = bank * plateau(s, .5)
    U = U0 * np.cos(roll)[:, None] + L0 * np.sin(roll)[:, None]
    L = np.cross(U, T)
    seg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    out = [Frame(tuple(map(float, P[i])), tuple(map(float, T[i])), tuple(map(float, U[i])), tuple(map(float, L[i])), float(seg[i]))
           for i in range(n)]
    out[0] = base[0]
    out[-1] = Frame(base[-1].p, base[-1].t, base[-1].u, base[-1].l, float(seg[-1]))
    return out


# --- catalogue ----------------------------------------------------------------------
def _p(id, label, group, description, ends=('female', 'male'), options=None, **path):
    return PieceDef(id, label, group, description, path, tuple(ends), {'guide': True, **(options or {})})


# Jump: a table-top sized for the flight of a car at ~1.5 m/s. Lip slope 0.20, landing
# slope 0.24: over the gap the car follows the parabola z'' = -(0.20 + 0.24) / gap =
# -0.004 /mm (ballistic at v = sqrt(g / 0.004) ~ 1.57 m/s) and meets the landing ramp
# tangentially. Both ramps are circular arcs tangent to the floor: H = D tan(angle / 2).
KICK_FLAT, KICK_LEN, KICK_GAP = 50., 160., 110.
KICK_SLOPE, LAND_SLOPE = .20, .24
KICK_H = (KICK_LEN - KICK_FLAT) * tan(atan(KICK_SLOPE) / 2)          # 11.0
LAND_H = KICK_H + (KICK_SLOPE - LAND_SLOPE) * KICK_GAP / 2            # 8.8
LAND_RAMP = LAND_H / tan(atan(LAND_SLOPE) / 2)                        # 74.2
FLIGHT_CURV = (KICK_SLOPE + LAND_SLOPE) / KICK_GAP
FILL = CH_DEPTH / 2              # ramp filler top, above the deck underside
LAND_LEN = 200.
PIT_LEN, PIT_C, PIT_R, PIT_IN = 420., -65., 120., 30.


class CarFamily(TrackFamily):
    id = 'car'
    label = 'Pista per macchinine'
    description = ('Pista modulare a due corsie da 40 mm con sponde arrotondate, guida centrale per il '
                   'perno delle auto, cordoli bianchi e rossi in curva, parabolica, salti, giro della '
                   'morte, ponte, galleria e corsia box. Auto da corsa, coupé e camion con rimorchi.')
    height_step = STEP
    gauge = LANE
    deck_width = DECK_W
    color = ASPHALT
    support_style = 'pillar'

    def __init__(self):
        self._pieces = self._catalogue()

    def _catalogue(self):
        R, C, B, S, X, A = 'Rettilinei', 'Curve', 'Curve sopraelevate', 'Salite e discese', 'Speciali', 'Adattatori'
        return [
            _p('straight_xs', 'Rettilineo corto 50', R, 'Tratto dritto da 50 mm per pareggiare i circuiti.', length=50),
            _p('straight_s', 'Rettilineo 100', R, 'Tratto dritto da 100 mm.', length=100),
            _p('straight_m', 'Rettilineo 200', R, 'Tratto dritto da 200 mm: il pezzo base.', length=200),
            _p('straight_l', 'Rettilineo 300', R, 'Rettifilo lungo da 300 mm.', length=300),
            _p('curve_45', 'Curva 45° (R180)', C, 'Curva a sinistra di 45°, raggio 180 mm sulla mezzeria, con cordoli.', turn=45, radius=R1),
            _p('curve_90', 'Curva 90° (R180)', C, 'Curva a sinistra di 90°, raggio 180 mm, con cordoli bianchi e rossi.', turn=90, radius=R1),
            _p('curve_180', 'Tornante 180° (R180)', C, 'Inversione a sinistra di 180°, raggio 180 mm, con cordoli.', turn=180, radius=R1),
            _p('curve_45_l', 'Curva 45° larga (R280)', C, 'Curva veloce a sinistra di 45°, raggio 280 mm.', turn=45, radius=R2),
            _p('curve_90_l', 'Curva 90° larga (R280)', C, 'Curva veloce a sinistra di 90°, raggio 280 mm.', turn=90, radius=R2),
            _p('curve_45_dx', 'Curva 45° destra (R180)', C, 'Curva a destra di 45°, raggio 180 mm, con cordoli.', turn=-45, radius=R1),
            _p('curve_90_dx', 'Curva 90° destra (R180)', C, 'Curva a destra di 90°, raggio 180 mm, con cordoli.', turn=-90, radius=R1),
            # 15 deg: the outer lane rises 17 mm and comes down within 283 mm (gentle for hitched trailers)
            _p('banked_90', 'Curva sopraelevata 90°', B, 'Curva a sinistra di 90° inclinata di 15°: il bordo interno resta a terra.', turn=90, radius=R1, bank=15),
            _p('banked_90_dx', 'Curva sopraelevata 90° destra', B, 'Curva a destra di 90° inclinata di 15°.', turn=-90, radius=R1, bank=-15),
            _p('parabolica', 'Parabolica 180°', B, 'Grande curva sopraelevata a sinistra di 180°, raggio 280 mm, inclinata di 28°.', turn=180, radius=R2, bank=28),
            _p('ramp_up_1', 'Salita 1 livello', S, 'Sale di 20 mm (un livello di sostegno) in 200 mm.', length=200, rise=20),
            _p('ramp_up_2', 'Salita 2 livelli', S, 'Sale di 40 mm in 300 mm.', length=300, rise=40, ease=.4),
            _p('ramp_up_4', 'Salita 4 livelli', S, 'Rampa ripida: sale di 80 mm in 400 mm.', length=400, rise=80, ease=.35),
            _p('ramp_down_1', 'Discesa 1 livello', S, 'Scende di 20 mm in 200 mm.', length=200, rise=-20),
            _p('ramp_down_2', 'Discesa 2 livelli', S, 'Scende di 40 mm in 300 mm.', length=300, rise=-40, ease=.4),
            _p('ramp_down_4', 'Discesa 4 livelli', S, 'Picchiata: scende di 80 mm in 400 mm.', length=400, rise=-80, ease=.35),
            _p('start_finish', 'Partenza / arrivo', X, 'Rettilineo da 200 mm con scacchiera in rilievo e portale di partenza con semaforo.',
               options={'gantry': True}, length=200),
            _p('chicane', 'Chicane a S', X, 'Esse veloce: la pista si sposta di 60 mm a sinistra in 300 mm.', length=300, offset=60),
            _p('chicane_dx', 'Chicane a S destra', X, 'Esse veloce: la pista si sposta di 60 mm a destra in 300 mm.', length=300, offset=-60),
            _p('helix', 'Elica 360° (rampa a spirale)', X, 'Giro completo stile parcheggio multipiano: sale di 80 mm e si allarga di 100 mm verso l’esterno.',
               turn=360, radius=120, rise=80, offset=-100),
            _p('jump_kicker', 'Trampolino di salto', X, f'Rampa di lancio alta {KICK_H:.0f} mm; il pezzo lascia {KICK_GAP:.0f} mm di vuoto '
               'prima dell’atterraggio (salto calibrato per circa 1,5 m/s).',
               ends=('female', 'none'), length=KICK_LEN + KICK_GAP),
            _p('jump_landing', 'Rampa di atterraggio', X, 'Rampa che riceve l’auto dopo il salto e la riporta sulla pista: da mettere subito '
               'dopo il trampolino.',
               ends=('none', 'male'), length=LAND_LEN),
            _p('loop', 'Giro della morte', X, 'Anello verticale di raggio 110 mm, l’uscita è spostata di 100 mm a sinistra. Solo auto '
               'singole e veloci (almeno 1,1 m/s): i rimorchi non possono affrontare il giro.',
               loop=360, loop_radius=110, offset=100),
            _p('bridge', 'Ponte reticolare', X, 'Rettilineo da 300 mm con travata reticolare in acciaio e portali: da usare sui sostegni.',
               options={'truss': True}, length=300),
            _p('tunnel', 'Galleria', X, 'Rettilineo da 240 mm con volta in pietra removibile e portali ad arco.', options={'roof': True}, length=240),
            _p('pit_lane', 'Rettilineo con corsia box', X, 'Rettilineo da 420 mm: dalla corsia destra si stacca la corsia box che rientra alla fine.',
               length=PIT_LEN),
            _p('end_barrier', 'Fine pista con barriera', A, 'Terminale: giunto femmina all’inizio, muro con muro di gomme alla fine.',
               ends=('female', 'none'), options={'tyres': True}, length=110),
            _p('start_barrier', 'Inizio pista con barriera', A, 'Terminale di partenza: muro all’inizio, giunto maschio alla fine.',
               ends=('none', 'male'), length=110),
            _p('adapter_mm', 'Adattatore maschio-maschio', A, 'Rettilineo da 60 mm con due giunti maschi: inverte il verso.', ends=('male', 'male'), length=60),
            _p('adapter_ff', 'Adattatore femmina-femmina', A, 'Rettilineo da 60 mm con due giunti femmina: inverte il verso.', ends=('female', 'female'), length=60),
        ]

    def pieces(self):
        return list(self._pieces)

    def vehicles(self):
        from .car_vehicles import VEHICLES
        return list(VEHICLES)

    # -- geometry --------------------------------------------------------------------
    def joint_spec(self, style='auto'):
        if style in ('auto', 'puzzle'):
            return JointSpec(style='puzzle', u=JOINT_U, v0=0., height=SLAB, neck=6., knob=11., reach=12.)
        if style == 'dovetail':
            return JointSpec(style='dovetail', u=JOINT_U, v0=0., height=SLAB, neck=7., knob=12., reach=10.)
        if style == 'peg':
            return JointSpec(style='peg', neck=4., reach=7., pegs=((JOINT_U, 3.), (-JOINT_U, 3.)))
        raise ValueError(f'Giunto «{style}» non disponibile per la pista per macchinine')

    def support_spec(self, style='auto'):
        if style not in ('auto', 'pillar'):
            raise ValueError('La pista per macchinine usa sostegni a pilastro')
        return SupportSpec(step=STEP, cradle_width=DECK_W, cradle_length=CRADLE_L, lip=6., lip_thickness=2.4,
                           floor=3., column=20., foot=72., foot_thickness=3.5, tenon=8., tenon_height=6.,
                           style='pillar', color=SUPPORT)

    def build_piece(self, ctx: PieceContext):
        piece, opts = ctx.piece, ctx.options
        guide = bool(opts.get('guide', True))
        b = Body(piece.label, str(opts.get('color', ASPHALT)), 'track')
        extra = []
        pid = piece.id
        if pid == 'jump_kicker':
            frames = _kicker(b, ctx, guide)
        elif pid == 'jump_landing':
            frames = _landing(b, ctx, guide)
        elif pid == 'pit_lane':
            frames = ctx.frames
            _pit_lane(b, ctx, guide)
        else:
            frames = banked_frames(ctx.path, ctx.frames)
            _deck(b, frames, guide, ctx)
        first, last = frames[0], frames[-1]
        path = ctx.path
        flat_curve = path.turn and not (path.bank or path.rise or path.offset or path.loop)
        if flat_curve and opts.get('kerbs', True):
            extra += _kerbs(b, path, frames, ctx.fit('seat', legacy=.2))
        if pid == 'start_finish':
            extra += _checker(b, frames[-1].s / 2, guide, ctx.fit('seat', legacy=.2))
            if opts.get('gantry', True):
                extra.append(_gantry(b, frames[-1].s / 2, ctx.fit('press')))
        if pid == 'bridge' and opts.get('truss', True):
            extra.append(_truss(b, frames[-1].s, ctx.fit('press')))
        if pid == 'tunnel' and opts.get('roof', True):
            extra.append(_tunnel(frames[-1].s, ctx.fit('sliding', legacy=.25)))
        if pid in ('end_barrier', 'start_barrier'):
            at_end = piece.ends[1] == 'none'
            _end_wall(b, frames[-1].s, at_end)
            if opts.get('tyres', True):
                extra.append(_tyre_wall(frames[-1].s, at_end))
        return [b.part()] + extra

    def build_vehicle(self, lead, modules, clearance, options, fits=None):
        from .car_vehicles import build_convoy
        return build_convoy(lead, modules, clearance, options, fits)


# --- deck ---------------------------------------------------------------------------
def _junction(face, frame, tol=1e-4):
    """True if ``face`` is a planar face lying in the section plane of ``frame``."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Plane
    ad = BRepAdaptor_Surface(face.wrapped)
    if ad.GetType() != GeomAbs_Plane:
        return False
    pl = ad.Plane()
    n, o = pl.Axis().Direction(), pl.Location()
    n = (n.X(), n.Y(), n.Z())
    if abs(abs(sum(n[i] * frame.t[i] for i in range(3))) - 1) > 1e-6:
        return False
    o = (o.X(), o.Y(), o.Z())
    return abs(sum((o[i] - frame.p[i]) * frame.t[i] for i in range(3))) < tol


def _caps(frame):
    """Planar end caps closing the underside channels on a section plane."""
    import cadquery as cq
    from ..builder import section_plane
    out = []
    for a, c in channel_spans():
        w = polygon([(a, 0), (c, 0), (c, CH_DEPTH), (a, CH_DEPTH)]).wire(section_plane(frame))
        out.append(cq.Face.makeFromWires(w))
    return out


def _sew(shapes, cuts, caps=()):
    """Join solids that share identical section faces by sewing (no boolean).

    ``cuts`` = frames of the shared section planes. Every face lying on one of
    them is dropped and the remaining faces are sewn into one closed shell.
    """
    import cadquery as cq
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing, BRepBuilderAPI_MakeSolid
    from OCP.ShapeFix import ShapeFix_Solid
    sew = BRepBuilderAPI_Sewing(1e-4)
    for sh in shapes:
        for f in sh.Faces():
            if not any(_junction(f, fr) for fr in cuts):
                sew.Add(f.wrapped)
    for f in caps:
        sew.Add(f.wrapped)
    sew.Perform()
    shells = cq.Shape.cast(sew.SewedShape()).Shells()
    if len(shells) != 1:
        raise ValueError(f'cucitura: {len(shells)} gusci')
    ms = BRepBuilderAPI_MakeSolid(shells[0].wrapped)
    fix = ShapeFix_Solid(ms.Solid())
    fix.Perform()
    out = cq.Solid(fix.Solid())
    if not out.isValid() or out.Volume() <= 0:
        raise ValueError('cucitura')
    return out


def _sweep(b: Body, op, frames, profile, label=''):
    """``Body.sweep`` with the auxiliary spine matched by section plane, not by arc length.

    ``Body.sweep`` pairs the auxiliary spine (p + 25 L) with the centreline by
    curvilinear equivalence: on S curves (chicanes), helices and loops the two
    curves have different length distributions and the section skews by up to
    ~20 deg, pulling the guide slots 1.5 mm off their lane. Here OCC takes the aux
    point in the plane normal to the centreline, so the section stays exact.
    """
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
    from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner
    prof = as_profile(profile)
    try:
        path, _ = _fit(frames, lambda f: f.at(0., 0.))
        aux, _ = _fit(frames, lambda f: f.at(25., 0.))
        wire = prof.wire(section_plane(frames[0]))
        mk = BRepOffsetAPI_MakePipeShell(path.wrapped)
        mk.SetMode(aux.wrapped, False)
        mk.SetTransitionMode(BRepBuilderAPI_RightCorner)
        mk.Add(wire.wrapped, False, False)
        mk.Build()
        mk.MakeSolid()
        s = cq.Shape.cast(mk.Shape())
        if not s.isValid() or s.Volume() <= 0:
            raise ValueError
    except Exception:
        return b.sweep(op, frames, profile, label)
    return b.solid(op, s, label)


def _deck(b: Body, frames, guide, ctx, flat_ends=(True, True), label='Carreggiata'):
    """Deck swept in up to three segments that share their section faces.

    The joint segments carry the flat cradle seat (same section with a flat
    bottom split at the channel edges) and the joints, built on their own
    small solids; the long middle keeps the ribbed underside. The segments are
    sewn along their section planes (planar caps close the channel ends), so
    no boolean ever touches the long swept faces.
    """
    total = frames[-1].s
    if total <= 2 * ZONE + 12:
        seg = Body(label)
        _sweep(seg, 'add', frames, deck_outline(guide, channels=False), label)
        _joints(seg, ctx, frames[0], frames[-1], (True, True))
        b.solid('add', seg.shape(), label)
        return
    i0 = next(i for i, f in enumerate(frames) if f.s >= ZONE - 1e-6) if flat_ends[0] else 0
    i1 = max(i for i, f in enumerate(frames) if f.s <= total - ZONE + 1e-6) if flat_ends[1] else len(frames) - 1
    shapes, cuts = [], []
    if flat_ends[0]:
        seg = Body(label)
        sub = frames[:i0 + 1]
        _sweep(seg, 'add', sub, deck_outline(guide, 'split'), label)
        _joints(seg, ctx, frames[0], frames[-1], (True, False))
        shapes.append(seg.shape())
        cuts.append(frames[i0])
    shapes.append(_sweep(Body(label), 'add', frames[i0:i1 + 1], deck_outline(guide), label))
    if flat_ends[1]:
        seg = Body(label)
        sub = frames[i1:]
        _sweep(seg, 'add', sub, deck_outline(guide, 'split'), label)
        _joints(seg, ctx, frames[0], frames[-1], (False, True))
        shapes.append(seg.shape())
        cuts.append(frames[i1])
    if len(shapes) == 1:
        b.solid('add', shapes[0], label)
        return
    try:
        s = _sew(shapes, cuts, [c for fr in cuts for c in _caps(fr)])
    except Exception:
        s = shapes[0].fuse(*shapes[1:]).clean()
    b.solid('add', s, label)


def _joints(b: Body, ctx: PieceContext, first, last, which=(True, True)):
    """Two puzzle (or dovetail) joints side by side, or the peg pair."""
    spec = ctx.joint
    specs = [spec] if spec.style == 'peg' else [spec, replace(spec, u=-spec.u)]
    todo = ((first, ctx.piece.ends[0], 1, 'Giunto inizio'), (last, ctx.piece.ends[1], -1, 'Giunto fine'))
    for (frame, role, inward, name), on in zip(todo, which):
        if not on or role not in ('male', 'female'):
            continue
        for i, sp in enumerate(specs):
            side = ('sinistro', 'destro')[i] if len(specs) > 1 else ''
            add_joint(b, frame, sp, role, inward, ctx.clearance, f'{name} {side} ({"maschio" if role == "male" else "femmina"})', ctx.fits)


# --- kerbs (flat curves) -------------------------------------------------------------
def _kerbs(b: Body, path, frames, seat=.2):
    """Red/white kerb insert on the inside of a flat curve: two interlocking parts.

    Red part: base strip in a 0.8 mm recess of the deck + red blocks.
    White part: border line along the wall + white blocks between the red ones.
    All edges are exact arcs around the curve centre. ``seat``: fit of the inserts in their recess.
    """
    R = path.radius
    left = path.turn > 0
    cy = R if left else -R
    total = frames[-1].s
    a0 = ZONE / R + radians(1.5)          # start / end angle along the curve (rad)
    a1 = radians(abs(path.turn)) - a0
    if a1 - a0 < radians(8):
        return []
    # polar angle of a plan heading a: left turn phi = a - 90deg, right turn phi = 90deg - a
    def phi(a):
        return a - pi / 2 if left else pi / 2 - a
    p0, p1 = sorted((phi(a0), phi(a1)))
    r_wall = R - (WALL_IN - 2.2)          # just inside the wall fillet
    r_in = R - 31.6
    rp0, rp1 = R - 37.8, R - 31.4         # recess
    z_floor = SLAB - .8
    zb = z_floor + .7
    zt = SLAB + 1.4
    b.prism('cut', (0, 0, z_floor), (0, 0, 1), (1, 0, 0), sector(0, cy, rp0, rp1, p0 - seat / R, p1 + seat / R), 1., 'Sede cordolo')
    red = Body('Cordolo rosso', KERB_RED, 'track_detail')
    white = Body('Cordolo bianco', KERB_WHITE, 'track_detail')
    r_border = R - (WALL_IN - 2.2) + 1.3   # white border line, inner radius side
    rr0, rr1 = rp0 + seat, rp1 - seat
    red.prism('add', (0, 0, z_floor), (0, 0, 1), (1, 0, 0), sector(0, cy, rr0, rr1, p0, p1), zb - z_floor, 'Striscia di base')
    rb0, rb1 = rr0, rr0 + 1.4             # border (towards the wall: smaller radius)
    white.prism('add', (0, 0, zb), (0, 0, 1), (1, 0, 0), sector(0, cy, rb0, rb1, p0, p1), zt - zb, 'Filetto bianco')
    rm = (rr0 + rr1) / 2
    n = max(4, int(round((p1 - p0) * rm / 9.)))
    if n % 2 == 0:
        n += 1                             # red blocks at both ends
    dp = (p1 - p0) / n
    for k in range(n):
        q0, q1 = p0 + k * dp, p0 + (k + 1) * dp
        if k % 2 == 0:
            red.prism('add', (0, 0, zb - EPS), (0, 0, 1), (1, 0, 0), sector(0, cy, rb1, rr1, q0, q1), zt - zb + EPS, f'Blocco rosso {k // 2 + 1}')
        else:
            white.prism('add', (0, 0, zb), (0, 0, 1), (1, 0, 0), sector(0, cy, rb1 - .4, rr1, q0, q1), zt - zb, f'Blocco bianco {k // 2 + 1}')
    # keep the red blocks off the white border (they would overlap): trim them
    red.prism('cut', (0, 0, zb), (0, 0, 1), (1, 0, 0), sector(0, cy, rb0 - .5, rb1, p0 - .1, p1 + .1), zt - zb + 1, 'Spazio filetto')
    return [red.part(), white.part()]


# --- start / finish ------------------------------------------------------------------
def _checker(b: Body, xm, guide, seat=.2):
    """Chequered line: white inlay plates (one per lane half) set in a 0.8 mm recess.

    Each plate has square windows in a chequer pattern; raised squares of the
    deck fill the windows flush with the plate, so the line reads black/white.
    Returns the white plates (separate printable parts).
    """
    rows, depth, top = 3, .8, SLAB + .4
    m = SLOT_W / 2 + .3 if guide else 0.
    spans = [(1.3, LANE_U - m), (LANE_U + m, WALL_IN - 2.4)] if guide else [(1.3, WALL_IN - 2.4)]
    spans = spans + [(-c, -a) for a, c in spans]
    plates = []
    for k, (ua, ub) in enumerate(sorted(spans)):
        n = max(2, int(round((ub - ua) / 4.)))
        cell = (ub - ua) / n
        x0 = xm - rows * cell / 2
        b.box('cut', xm, (ua + ub) / 2, SLAB - depth, rows * cell + 2 * seat, ub - ua + 2 * seat, depth + 1, 'Sede scacchiera')
        pl = Body(f'Scacchiera {k + 1}', KERB_WHITE, 'track_detail')
        pl.box('add', xm, (ua + ub) / 2, SLAB - depth, rows * cell, ub - ua, top - SLAB + depth, 'Piastrina')
        for i in range(rows):
            for j in range(n):
                if (i + j + (1 if ua < 0 else 0)) % 2:
                    continue
                xc, uc = x0 + (i + .5) * cell, ua + (j + .5) * cell
                pl.box('cut', xc, uc, SLAB - depth - 1, cell - .4, cell - .4, 3, 'Finestra scacco')
                b.box('add', xc, uc, SLAB - depth - EPS, cell - .4 - 2 * seat, cell - .4 - 2 * seat, top - SLAB + depth + EPS, 'Scacco')
        plates.append(pl.part())
    return plates


def _wall_hole(b: Body, x, u, clearance, label):
    d = 3. + 2 * clearance
    b.cylinder('cut', (x, u, WALL_TOP - 6. - EPS), (0, 0, 1), d, 7., label)


def _peg(p: Body, x, u, label):
    p.cylinder('add', (x, u, WALL_TOP - 5.5), (0, 0, 1), 3., 5.5 + .6, label)


def _gantry(deck: Body, xm, clearance):
    """Start gantry: two pillars pegged into the wall tops, banner with checks, lights."""
    g = Body('Portale di partenza', GANTRY, 'track_detail')
    uw = (WALL_IN + HALF) / 2
    top = 74.
    for sg in (1, -1):
        u = sg * uw
        g.prism('add', (xm, u, WALL_TOP), (0, 0, 1), (1, 0, 0), rounded_rect(-4, -4, 4, 4, 1.2), 2.5, 'Piastra pilone')
        g.prism('add', (xm, u, WALL_TOP + 2.5 - EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-2.6, -2.6, 2.6, 2.6, .8), top - WALL_TOP - 4, 'Pilone')
        _peg(g, xm, u, 'Perno pilone')
        _wall_hole(deck, xm, u, clearance, 'Foro perno portale')
    # banner beam (front view outline, extruded along X)
    yb = uw + 4.
    _yz_prism(g, 'add', rounded_rect(-yb, top - 16, yb, top, 2.5), xm - 3., xm + 3., 'Striscione')
    # chequer relief on both faces of the banner
    s = 4.
    cols = int((2 * yb - 8) // s)
    for face in (-1, 1):
        for i in range(2):
            for j in range(cols):
                if (i + j) % 2:
                    continue
                y = -cols * s / 2 + (j + .5) * s
                z = top - 12 + i * s + s / 2
                g.box('add', xm + face * (3. + .3) , y, z - (s - .3) / 2, .8, s - .3, s - .3, 'Scacco striscione')
    # traffic lights pod on top: five domes facing the grid (-X)
    _yz_prism(g, 'add', rounded_rect(-17, top - EPS, 17, top + 7, 2.), xm - 2.5, xm + 2.5, 'Semaforo')
    for k in range(5):
        y = -12 + 6 * k
        g.sphere('add', (xm - 2.5, y, top + 3.5), 4., f'Luce {k + 1}')
    return g.part()


# --- bridge truss ---------------------------------------------------------------------
def _intersect(p, d, q, e):
    """Intersection of lines p + t d and q + s e (2D)."""
    den = d[0] * e[1] - d[1] * e[0]
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1])


def _truss(deck: Body, L, clearance):
    """Through-truss superstructure (Pratt panels) sitting on the wall tops, pegged."""
    t = Body('Travata reticolare', STEEL_RED, 'track_detail')
    x0, x1 = 7., L - 7.
    vb, vt = WALL_TOP, WALL_TOP + 47.
    m = 3.2                              # member width
    uw = (WALL_IN + HALF) / 2
    th = 3.
    n = max(4, int(round((x1 - x0) / 46.)))
    pitch = (x1 - x0) / n
    for sg in (1, -1):
        y0 = sg * uw + th / 2
        panel = rounded_rect(x0, vb, x1, vt, 3.)
        _xz_prism(t, 'add', panel, y0, y0 - th, 'Fiancata')
        for k in range(n):
            xa, xb = x0 + k * pitch + m / 2, x0 + (k + 1) * pitch - m / 2
            if k == 0:
                xa += m / 2
            if k == n - 1:
                xb -= m / 2
            za, zb = vb + m, vt - m
            # diagonal towards the centre (Pratt): from top at the end side down to the middle
            rising = (k < n / 2)
            p = (xa, zb) if rising else (xb, zb)
            q = (xb, za) if rising else (xa, za)
            d = (q[0] - p[0], q[1] - p[1])
            ln = sqrt(d[0] ** 2 + d[1] ** 2)
            nrm = (-d[1] / ln * m / 2, d[0] / ln * m / 2)
            for side in (1, -1):
                o = (p[0] + side * nrm[0], p[1] + side * nrm[1])
                c1 = _intersect(o, d, (xa, za), (1, 0))
                c2 = _intersect(o, d, (xa, zb), (1, 0))
                # triangle: corner of the panel opposite to the diagonal on this side
                if (side > 0) == rising:
                    corner = (xb, zb) if rising else (xa, zb)
                    tri = [c2, corner, _intersect(o, d, corner, (0, 1))]
                else:
                    corner = (xa, za) if rising else (xb, za)
                    tri = [c1, corner, _intersect(o, d, corner, (0, 1))]
                # orient counter-clockwise
                area = sum(tri[i][0] * tri[(i + 1) % 3][1] - tri[(i + 1) % 3][0] * tri[i][1] for i in range(3))
                if area < 0:
                    tri.reverse()
                _xz_prism(t, 'cut', rounded_polygon(tri, 1.2), y0 + 1, y0 - th - 1, f'Finestra {k + 1}')
        for k in range(n + 1):
            x = x0 + k * pitch
            if 0 < k < n:
                pass
        for x in (x0 + pitch * .5, (x0 + x1) / 2, x1 - pitch * .5):
            _peg(t, x, sg * uw, 'Perno travata')
            _wall_hole(deck, x, sg * uw, clearance, 'Foro perno travata')
    # overhead cross girders at every panel point
    for k in range(n + 1):
        x = x0 + k * pitch
        x = min(max(x, x0 + m / 2 + .5), x1 - m / 2 - .5)
        _yz_prism(t, 'add', rounded_rect(-uw, vt - 5, uw, vt, 1.), x - m / 2, x + m / 2, f'Trave alta {k + 1}')
    # handrail along the inner face of each wall top (railing for the cars' side)
    return t.part()


# --- tunnel ---------------------------------------------------------------------------
def tunnel_section(fit=.25):
    """Vault section (y, z): skirts outside the walls, ledge on the wall top, arch.

    ``fit``: sliding fit of the skirts on the walls (plus .25 mm allowance for the long vault)."""
    so, si = HALF + 3.5, HALF + .25 + fit  # skirt outer / inner face
    zc, ri = 30., WALL_IN                    # inner arch centre height and radius
    ro = so
    zs = SLAB + 1.                           # skirt bottom (clear of the support lips)
    o = Outline((si, zs))
    o.line(so, zs).line(so, zc)
    o.arc_to(-so, zc, (0, zc))
    o.line(-so, zs).line(-si, zs).line(-si, WALL_TOP).line(-ri, WALL_TOP).line(-ri, zc)
    o.arc_to(ri, zc, (0, zc), cw=True)
    o.line(ri, WALL_TOP).line(si, WALL_TOP)
    return o.profile()


def tunnel_opening():
    zc, ri = 30., WALL_IN
    o = Outline((ri, WALL_TOP - 1))
    o.line(ri, zc).arc_to(-ri, zc, (0, zc)).line(-ri, WALL_TOP - 1)
    return o.profile()


def _tunnel(L, fit=.25):
    """Removable stone vault: skirts outside the walls, portals with arch ring and keystone."""
    t = Body('Volta galleria', STONE, 'track_detail')
    zc = 30.
    _yz_prism(t, 'add', tunnel_section(fit), 4., L - 4., 'Volta')
    face = rounded_polygon([(-HALF - 11, SLAB + 1), (HALF + 11, SLAB + 1), (HALF + 11, 84), (-HALF - 11, 84)], [0, 0, 4, 4])
    ring = Outline((WALL_IN + 5, zc))
    ring.arc_to(-WALL_IN - 5, zc, (0, zc)).line(-WALL_IN, zc).arc_to(WALL_IN, zc, (0, zc), cw=True)
    ring = ring.profile()
    key = polygon([(-4, zc + WALL_IN + 2), (4, zc + WALL_IN + 2), (5.2, zc + WALL_IN + 8), (-5.2, zc + WALL_IN + 8)])
    for x0, x1, out in ((1.5, 7., -1), (L - 7., L - 1.5, 1)):
        p = Body('Portale')
        _yz_prism(p, 'add', face, x0, x1, 'Portale')
        _yz_prism(p, 'add', rounded_rect(-HALF - 13, 82, HALF + 13, 88, 1.5), x0 - 1, x1 + 1, 'Cornicione')
        xa, xb = (x0 - 1, x0 + 1.5) if out < 0 else (x1 - 1.5, x1 + 1)
        _yz_prism(p, 'add', ring, xa, xb, 'Ghiera')
        _yz_prism(p, 'add', key, xa - .3 if out < 0 else xa, xb if out < 0 else xb + .3, 'Chiave di volta')
        p.prism('cut', (x0 - 2, 0, 0), (1, 0, 0), (0, 1, 0), tunnel_opening(), x1 - x0 + 4, 'Fornice')
        t.solid('add', p.shape(), 'Portale')
    return t.part()


# --- terminals ------------------------------------------------------------------------
def _end_wall(b: Body, L, at_end):
    """Concrete end wall across the road with chevron relief."""
    th = 6.
    x0 = L - th if at_end else 0.
    prof = rounded_polygon([(-HALF, 0), (HALF, 0), (HALF, 30), (-HALF, 30)], [0, 0, 3, 3])
    _yz_prism(b, 'add', prof, x0, x0 + th, 'Muro di fine pista')
    face = x0 if at_end else x0 + th
    sg = -1 if at_end else 1
    for k in range(4):
        y = -30 + 20 * k
        chev = [(y - 4, 12), (y + 2, 19), (y - 4, 26), (y - 1, 26), (y + 5, 19), (y - 1, 12)]
        b.prism('add', (face - sg * EPS, 0, 0), (sg, 0, 0), (0, sg, 0) if sg > 0 else (0, -1, 0),
                polygon(chev if sg > 0 else [(-a, c) for a, c in chev]), .8 + EPS, f'Freccia {k + 1}')


def _tyre_wall(L, at_end):
    """Tyre barrier: stacks of exact tyres on a thin base plate, in front of the wall."""
    t = Body('Barriera di gomme', TYRE, 'track_detail')
    r_out, r_in, h = 6.2, 3., 4.6
    pitch = 11.4                              # tyres interpenetrate by 1 mm
    cols = 6
    xc = L - 6. - r_out - .2 if at_end else 6. + r_out + .2
    tyre = rounded_polygon([(r_in, 0), (r_out, 0), (r_out, h), (r_in, h)], [.8, 1.6, 1.6, .8])
    plate_y = (cols - 1) * pitch / 2 + r_out
    t.box('add', xc, 0, SLAB, 2 * r_out, 2 * plate_y, 1.2, 'Base')
    for j in range(cols):
        y = -(cols - 1) * pitch / 2 + j * pitch
        for k in range(3):
            z = SLAB + 1.2 - .5 + k * (h - .6)
            t.revolve('add', (xc, y, z), (0, 0, 1), (1, 0, 0), tyre, 360, f'Gomma {j + 1}.{k + 1}')
    return t.part()


# --- jump ramps ------------------------------------------------------------------------
def _arc_frames(x_a, x_b, rr, up=True, step=4.):
    """Frames along a concave circular arc tangent to the floor.

    up=True: tangent at x_a, rising towards x_b (centre (x_a, rr)).
    up=False: high at x_a, tangent to the floor at x_b (centre (x_b, rr)).
    """
    n = max(4, int(abs(x_b - x_a) / step) + 1)
    out = []
    for i in range(n + 1):
        x = x_a + (x_b - x_a) * i / n
        if up:
            dx = x - x_a
            z = rr - sqrt(rr * rr - dx * dx)
            th = asin(dx / rr)
        else:
            dx = x_b - x
            z = rr - sqrt(rr * rr - dx * dx)
            th = -asin(dx / rr)
        out.append((x, z, th))
    return out


def _chain_frames(points):
    out, s = [], 0.
    prev = None
    for x, z, th in points:
        if prev is not None:
            d = sqrt((x - prev[0]) ** 2 + (z - prev[1]) ** 2)
            if d < 1e-6:
                continue
            s += d
        out.append(_frame_xz(x, z, th, s))
        prev = (x, z)
    return out


def _kicker_points(flight=False):
    D = KICK_LEN - KICK_FLAT
    rr = (D * D + KICK_H * KICK_H) / (2 * KICK_H)
    pts = [(x, 0., 0.) for x in np.linspace(0, KICK_FLAT, 7)] + _arc_frames(KICK_FLAT, KICK_LEN, rr, True)[1:]
    if flight:   # the car's path over the gap: parabola from the lip onto the landing ramp
        for x in np.linspace(KICK_LEN, KICK_LEN + KICK_GAP, 29)[1:]:
            d = x - KICK_LEN
            pts.append((x, KICK_H + KICK_SLOPE * d - FLIGHT_CURV * d * d / 2, atan(KICK_SLOPE - FLIGHT_CURV * d)))
    return pts, rr


def kicker_frames(base, flight=False):
    """Deck frames of the kicker; ``flight``: plus the jump over the gap (run simulator)."""
    frames = _chain_frames(_kicker_points(flight)[0])
    frames[0] = base[0]
    return frames


def landing_frames(base):
    D = LAND_RAMP
    rr = (D * D + LAND_H * LAND_H) / (2 * LAND_H)
    arc = _arc_frames(0., LAND_RAMP, rr, False)
    flat = [(x, 0., 0.) for x in np.linspace(LAND_RAMP, LAND_LEN, 16)]
    frames = _chain_frames(arc + flat[1:])
    frames[-1] = Frame(base[-1].p, base[-1].t, base[-1].u, base[-1].l, frames[-1].s)
    return frames


def _kicker(b: Body, ctx, guide):
    """Kicker: the deck bends up along an exact arc and ends at the lip (KICK_H).

    The piece's path is KICK_GAP longer than the deck: chaining the landing ramp
    after it leaves exactly that jump gap. A filler under the arc keeps the
    piece flat on the floor / on a support.
    """
    D = KICK_LEN - KICK_FLAT
    frames = kicker_frames(ctx.frames)
    rr = _kicker_points()[1]
    _deck(b, frames, guide, ctx, (True, False), 'Rampa di lancio')
    # the filler top runs half way into the underside channels: no face coincides with the deck's
    rf = rr - FILL
    zt = rr - sqrt(rf * rf - D * D)
    o = Outline((KICK_FLAT, 0.))
    o.line(KICK_LEN, 0.).line(KICK_LEN, zt)
    o.arc_to(KICK_FLAT, FILL, (KICK_FLAT, rr), cw=True)
    _xz_prism(b, 'add', o.profile(), HALF - .5, -HALF + .5, 'Rinfianco rampa')
    return frames


def _landing(b: Body, ctx, guide):
    D = LAND_RAMP
    rr = (D * D + LAND_H * LAND_H) / (2 * LAND_H)
    frames = landing_frames(ctx.frames)
    _deck(b, frames, guide, ctx, (False, True), 'Rampa di atterraggio')
    rf = rr - FILL
    zt = rr - sqrt(rf * rf - D * D)
    o = Outline((0., 0.))
    o.line(LAND_RAMP, 0.).line(LAND_RAMP, FILL)
    o.arc_to(0., zt, (LAND_RAMP, rr), cw=True)
    _xz_prism(b, 'add', o.profile(), HALF - .5, -HALF + .5, 'Rinfianco rampa')
    return frames


# --- pit lane ----------------------------------------------------------------------------
def _pit_wall(edge, out):
    """Pit wall section (q, z): road edge at q = edge, wall towards q * out."""
    pts = [(edge - 3, 0), (edge + 5, 0), (edge + 5, WALL_TOP), (edge, WALL_TOP), (edge, SLAB), (edge - 3, SLAB)]
    rr = [0, 1., 2.5, 2.5, 2., 0]
    if out < 0:
        pts = [(2 * edge - q, z) for q, z in reversed(pts)]
        rr = list(reversed(rr))
    return rounded_polygon(pts, rr)


def _pit_lane(b: Body, ctx, guide):
    """Straight with a pit lane leaving the right lane and merging back.

    The pit lane centreline is made of exact tangent arcs (S out, straight,
    S back), so every element is exact and light: the slab is a plan prism,
    walls and guide slot along the arcs are revolutions about the arc centres,
    along straights they are prisms. The right wall of the main deck is opened
    where the pit lane branches and kept as the pit wall island in between.
    """
    L, x0, c, Rs = PIT_LEN, PIT_IN, PIT_C, PIT_R
    d = -LANE_U - c                                  # lateral shift (45 mm)
    phi = acos(1 - d / (2 * Rs))
    dx = 2 * Rs * sin(phi)
    xs0, xs1 = x0 + dx, L - x0 - dx                  # pit straight
    C1, C2 = (x0, -LANE_U - Rs), (xs0, c + Rs)
    C3, C4 = (xs1, c + Rs), (L - x0, -LANE_U - Rs)
    main = Body('Carreggiata', ASPHALT)
    _deck(main, ctx.frames, False, ctx)
    xi0, xi1 = xs0 - 8., xs1 + 8.
    for xa, xb, what in ((x0, xi0, 'ingresso'), (xi1, L - x0, 'uscita')):
        main.prism('cut', (0, 0, SLAB), (0, 0, 1), (1, 0, 0), rounded_rect(xa, -HALF - 1, xb, -WALL_IN + 2.01, 0), WALL_TOP, f'Varco {what} box')
    b.solid('add', main.shape(), 'Carreggiata')
    # pit slab (plan prism bounded by the outer face of the pit wall)
    ro, ri = 20. + 5., 20.
    def P(C, r, ang):
        return (C[0] + r * cos(ang), C[1] + r * sin(ang))
    h = pi / 2
    o = Outline((x0, -LANE_U - 10.))
    o.line(x0, -LANE_U - ro)
    o.arc_to(*P(C1, Rs - ro, h - phi), C1, cw=True)
    o.arc_to(*P(C2, Rs + ro, -h), C2)
    o.line(xs1, c - ro)
    o.arc_to(*P(C3, Rs + ro, -h + phi), C3)
    o.arc_to(*P(C4, Rs - ro, h), C4, cw=True)
    o.line(L - x0, -LANE_U - 10.)
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), o.profile(), SLAB, 'Piano corsia box')
    # pit walls: revolutions along the arcs, prism along the straight
    for C, start, edge, out in ((C1, h - phi, Rs - ri, -1), (C2, -h - phi, Rs + ri, 1),
                                (C3, -h, Rs + ri, 1), (C4, h, Rs - ri, -1)):
        b.revolve('add', (C[0], C[1], 0), (0, 0, 1), (cos(start), sin(start), 0), _pit_wall(edge, out), degrees(phi), 'Muro corsia box')
    _yz_prism(b, 'add', _pit_wall(c - ri, -1), xs0, xs1, 'Muro corsia box')
    # island noses: vertical round ends with a dome matching the wall's round top
    uw = -(WALL_IN + HALF) / 2
    r = (HALF - WALL_IN) / 2
    hh = WALL_TOP - r - SLAB + .5
    nose = Outline((0, 0)).line(r, 0).line(r, hh).arc_to(0, hh + r, (0, hh)).profile()
    for x in (xi0, xi1):
        b.revolve('add', (x, uw, SLAB - .5), (0, 0, 1), (1, 0, 0), nose, 360, 'Testata muretto box')
    # pit boxes: raised parking marks on the pit straight, right of the slot
    for k in range(2):
        xc = xs0 + (xs1 - xs0) * (k + .5) / 2
        for sg in (1, -1):
            b.box('add', xc + sg * 15, c - 10.5, SLAB - .3, 1.2, 13., .9, 'Segno piazzola box')
        b.box('add', xc, c - 16.4, SLAB - .3, 31.2, 1.2, .9, 'Segno piazzola box')
    if guide:
        for u in (LANE_U, -LANE_U):
            b.prism('cut', (-1., 0, 0), (1, 0, 0), (0, 1, 0), slot_profile(u), L + 2, 'Guida corsia')
        for C, start in ((C1, h - phi), (C2, -h - phi), (C3, -h), (C4, h)):
            b.revolve('cut', (C[0], C[1], 0), (0, 0, 1), (cos(start), sin(start), 0), slot_profile(Rs), degrees(phi), 'Guida corsia box')
        b.prism('cut', (xs0 - EPS, 0, 0), (1, 0, 0), (0, 1, 0), slot_profile(c), xs1 - xs0 + 2 * EPS, 'Guida corsia box')


FAMILY = CarFamily()
