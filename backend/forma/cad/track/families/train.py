"""Toy train family: wooden-toy style track bed with grooves and rail beads.

Cross-section of the track (section plane: u = left lateral, v = up of the deck):

    deck            42 x 12 mm, flat bottom (v = 0 is the deck underside the support
                    cradle hugs), top edges rounded r = 2, bottom edges r = 1
    grooves         two flangeways 4.6 wide x 3.2 deep centred at u = +-12.5
                    (gauge = groove centre spacing = 25 mm), bottom corners r = 1
    rail beads      raised 1.5 mm, 3.2 wide, on the outer side of each groove: the
                    wheel tread rolls on the bead top (v = 13.5), the flange runs in
                    the groove (lateral play +-1.5 mm, enough for R = 180 mm curves)
    sleepers        optional relief (``ties``) 0.9 mm high between the grooves

Every profile is exact (lines and tangent arcs) and swept with ``Body.sweep`` along
the core centreline, so curves, ramps and helices are exact.

Joints: classic wooden-track puzzle peg (exact circle knob) through the whole deck
thickness: female at the start, male at the end.
"""
import copy
import json
from collections import OrderedDict
from math import cos, sin, radians, sqrt


from ..builder import Body, Outline, rounded_rect, rounded_polygon, circle, EPS, place
from ..family import TrackFamily, PieceDef, VehicleDef, PieceContext
from ..joints import JointSpec, standard_joints, add_joint
from ..supports import SupportSpec
from ..path import Frame, frames as path_frames
from ...model import create
from ....domain.track import TrackPath

# --- track section (mm) -------------------------------------------------------
DECK_W, DECK_H = 42., 12.
GAUGE = 25.                       # groove centre spacing
GROOVE_W, GROOVE_D = 4.6, 3.2
G_IN, G_OUT = GAUGE / 2 - GROOVE_W / 2, GAUGE / 2 + GROOVE_W / 2      # 10.2 / 14.8
BEAD_OUT, BEAD_TOP = 18., 13.5
RAIL_TOP = BEAD_TOP               # wheel tread contact height above deck underside
SLEEPER_HALF, SLEEPER_T, SLEEPER_TOP, SLEEPER_PITCH = 9.4, 6., 12.9, 16.
END_MARGIN = 22.                  # plain deck near the joints (cradle + socket)
CRADLE_L = 34.
STEP = 20.
R1, R2 = 180., 260.               # standard curve radii (centreline)
BASE = 160.                       # standard straight length

WOOD = '#d9a86c'
WOOD_DARK = '#a8743f'
RED = '#c0392b'
STONE = '#a39a8c'
GREY = '#8c939a'


def deck_profile():
    """Exact section of the standard deck: grooves, rail beads, rounded edges."""
    h, H, b = DECK_W / 2, DECK_H, G_OUT
    gb = H - GROOVE_D
    right = [((h, 0), 1.), ((h, H), 2.), ((BEAD_OUT, H), .4), ((BEAD_OUT, BEAD_TOP), .8),
             ((b, BEAD_TOP), .8), ((b, gb), 1.), ((G_IN, gb), 1.), ((G_IN, H), .6)]
    left = [((-u, v), r) for (u, v), r in reversed(right)]
    pts = [((-h, 0), 1.)] + right + left[:-1]
    return rounded_polygon([p for p, _ in pts], [r for _, r in pts])


def blank_profile(half=DECK_W / 2):
    """Deck without grooves (switches and crossings add beads and cut grooves after the union)."""
    return rounded_polygon([(-half, 0), (half, 0), (half, DECK_H), (-half, DECK_H)], [1., 1., 2., 2.])


def bead_profile(side):
    lo, hi = sorted((side * G_OUT, side * BEAD_OUT))
    return rounded_polygon([(lo, DECK_H - .6), (hi, DECK_H - .6), (hi, BEAD_TOP), (lo, BEAD_TOP)], [0, 0, .8, .8])


def groove_tool(side):
    lo, hi = sorted((side * G_IN, side * G_OUT))
    return rounded_polygon([(lo, DECK_H - GROOVE_D), (hi, DECK_H - GROOVE_D), (hi, BEAD_TOP + 1.5), (lo, BEAD_TOP + 1.5)], [1., 1., 0, 0])


def sleeper_profile():
    return rounded_rect(-SLEEPER_HALF, DECK_H - .6, SLEEPER_HALF, SLEEPER_TOP, .45)


# --- frames helpers -------------------------------------------------------------
def _lerp_frame(frames, s):
    """Frame at arc length s (linear blend of the dense core stations, renormalised)."""
    if s <= frames[0].s:
        return frames[0]
    for a, b in zip(frames, frames[1:]):
        if b.s >= s:
            k = (s - a.s) / max(b.s - a.s, 1e-9)

            def mix(x, y, norm=True):
                v = [x[i] + (y[i] - x[i]) * k for i in range(3)]
                if norm:
                    n = sqrt(sum(c * c for c in v))
                    v = [c / n for c in v]
                return tuple(v)
            return Frame(mix(a.p, b.p, False), mix(a.t, b.t), mix(a.u, b.u), mix(a.l, b.l), s)
    return frames[-1]


def _shift(frames, dx=0., dy=0.):
    return [Frame((f.p[0] + dx, f.p[1] + dy, f.p[2]), f.t, f.u, f.l, f.s) for f in frames]


def _sub(frames, s0, s1=None):
    s1 = frames[-1].s if s1 is None else s1
    out = [_lerp_frame(frames, s0)] + [f for f in frames if s0 + 1 < f.s < s1 - 1] + [_lerp_frame(frames, s1)]
    return out


def straight_frame(x, y, yaw, s=0.):
    a = radians(yaw)
    t = (cos(a), sin(a), 0.)
    return Frame((float(x), float(y), 0.), t, (0., 0., 1.), (-sin(a), cos(a), 0.), s)


def add_sleepers(b: Body, frames, s0=END_MARGIN, s1=None, label='Traversina'):
    s1 = (frames[-1].s - END_MARGIN) if s1 is None else s1
    span = s1 - s0
    if span < SLEEPER_T:
        return
    n = int(span // SLEEPER_PITCH) + 1
    pitch = span / (n - 1) if n > 1 else 0
    for i in range(n):
        s = s0 + i * pitch if n > 1 else (s0 + s1) / 2
        b.cross('add', _lerp_frame(frames, s), sleeper_profile(), SLEEPER_T, f'{label} {i + 1}')


# --- catalogue ------------------------------------------------------------------
def _p(**kw):
    return kw


def _catalogue():
    P = PieceDef
    out = [
        # Rettilinei
        P('straight_240', 'Rettilineo lungo 240 mm', 'Rettilinei', 'Rettilineo da 1,5 moduli (240 mm).', _p(length=240)),
        P('straight_160', 'Rettilineo 160 mm', 'Rettilinei', 'Rettilineo modulo base (160 mm): due curve da 90° più due rettilinei fanno un ovale.', _p(length=BASE)),
        P('straight_80', 'Rettilineo 1/2 (80 mm)', 'Rettilinei', 'Mezzo modulo, per aggiustare i circuiti.', _p(length=BASE / 2)),
        P('straight_40', 'Rettilineo 1/4 (40 mm)', 'Rettilinei', 'Quarto di modulo: il pezzo più corto, utile per chiudere i circuiti.', _p(length=BASE / 4)),
        # Curve
        P('curve_r1_90', 'Curva stretta 90°', 'Curve', f'Curva a sinistra, raggio {R1:g} mm, 90°.', _p(turn=90, radius=R1)),
        P('curve_r1_45', 'Curva stretta 45°', 'Curve', f'Curva a sinistra, raggio {R1:g} mm, 45°.', _p(turn=45, radius=R1)),
        P('curve_r1_22', 'Curva stretta 22,5°', 'Curve', f'Curva a sinistra, raggio {R1:g} mm, 22,5°.', _p(turn=22.5, radius=R1)),
        P('curve_r2_90', 'Curva larga 90°', 'Curve', f'Curva a sinistra, raggio {R2:g} mm, 90°.', _p(turn=90, radius=R2)),
        P('curve_r2_45', 'Curva larga 45°', 'Curve', f'Curva a sinistra, raggio {R2:g} mm, 45°.', _p(turn=45, radius=R2)),
        P('curve_r2_22', 'Curva larga 22,5°', 'Curve', f'Curva a sinistra, raggio {R2:g} mm, 22,5°.', _p(turn=22.5, radius=R2)),
        P('curve_r1_45_right', 'Curva stretta 45° a destra', 'Curve', f'Curva a destra, raggio {R1:g} mm: dopo uno scambio riporta il binario parallelo.', _p(turn=-45, radius=R1)),
        P('curve_r1_90_right', 'Curva stretta 90° a destra', 'Curve', f'Curva a destra, raggio {R1:g} mm, 90°.', _p(turn=-90, radius=R1)),
        P('s_curve', 'Curva a S (spostamento 50 mm)', 'Curve', 'Sposta il binario di 50 mm a sinistra restando parallelo (doppio binario).', _p(length=240, offset=50)),
        # Salite e discese
        P('ramp_up_1', 'Salita 1 livello (+20 mm)', 'Salite e discese', 'Sale di 20 mm in 240 mm con raccordi dolci: metti un sostegno da 1 livello alla fine.', _p(length=240, rise=STEP, ease=.35)),
        P('ramp_up_2', 'Salita 2 livelli (+40 mm)', 'Salite e discese', 'Sale di 40 mm in 360 mm.', _p(length=360, rise=2 * STEP, ease=.35)),
        P('ramp_up_3', 'Salita 3 livelli (+60 mm)', 'Salite e discese', 'Sale di 60 mm in 480 mm (stampa in diagonale su piatti grandi).', _p(length=480, rise=3 * STEP, ease=.35)),
        P('ramp_down_1', 'Discesa 1 livello (−20 mm)', 'Salite e discese', 'Scende di 20 mm in 240 mm: parte da un sostegno di almeno 1 livello.', _p(length=240, rise=-STEP, ease=.35)),
        P('ramp_down_2', 'Discesa 2 livelli (−40 mm)', 'Salite e discese', 'Scende di 40 mm in 360 mm.', _p(length=360, rise=-2 * STEP, ease=.35)),
        P('ramp_down_3', 'Discesa 3 livelli (−60 mm)', 'Salite e discese', 'Scende di 60 mm in 480 mm.', _p(length=480, rise=-3 * STEP, ease=.35)),
        P('helix_quarter', 'Elica 1/4 (curva in salita +20 mm)', 'Salite e discese', f'Curva di 90° a sinistra (raggio {R2:g} mm) che sale di 20 mm: quattro pezzi fanno un giro completo alto 80 mm, abbastanza per far passare il treno sotto. Piano liscio senza traversine in rilievo.', _p(turn=90, radius=R2, rise=STEP, ease=.3), options=dict(sleepers=False)),
        P('helix_half', 'Elica 1/2 (mezzo giro +40 mm)', 'Salite e discese', f'Mezzo giro a sinistra (raggio {R1:g} mm) che sale di 40 mm: due pezzi = un giro con 80 mm di luce. Piano liscio senza traversine in rilievo.', _p(turn=180, radius=R1, rise=2 * STEP, ease=.25), options=dict(sleepers=False)),
        # Scambi e incroci
        P('switch_left', 'Scambio a sinistra', 'Scambi e incroci', f'Scambio a Y: via principale dritta 160 mm, deviata a sinistra di 45° con raggio {R1:g} mm (fine deviata a x 127, y 53, maschio). Con una curva stretta 45° a destra la deviata torna parallela a 105 mm: binario di incrocio.', _p(length=BASE), options=dict(kind='switch', branch_turn=45., branch_radius=R1)),
        P('switch_right', 'Scambio a destra', 'Scambi e incroci', f'Come lo scambio a sinistra ma la deviata va a destra (45°, raggio {R1:g} mm).', _p(length=BASE), options=dict(kind='switch', branch_turn=-45., branch_radius=R1)),
        P('crossing', 'Incrocio a 90°', 'Scambi e incroci', 'Due binari che si incrociano ad angolo retto: la via trasversale va da (80, −80) femmina a (80, +80) maschio.', _p(length=BASE), options=dict(kind='crossing')),
        # Speciali
        P('bridge_truss', 'Ponte a travata reticolare', 'Speciali', 'Rettilineo 240 mm con fiancate a traliccio: mettilo sui sostegni per attraversare una valle o un altro binario.', _p(length=240), options=dict(kind='bridge_truss')),
        P('bridge_arch', 'Ponte ad arco', 'Speciali', 'Rettilineo 240 mm con due archi laterali e tiranti verticali.', _p(length=240), options=dict(kind='bridge_arch')),
        P('tunnel', 'Galleria', 'Speciali', 'Rettilineo 240 mm con alette forate e galleria in pietra da incastrare sopra (parte separata con perni).', _p(length=240), options=dict(kind='tunnel')),
        P('station', 'Stazione con banchina', 'Speciali', 'Rettilineo 240 mm con banchina a sinistra e pensilina separata a incastro.', _p(length=240), options=dict(kind='station')),
        P('level_crossing', 'Passaggio a livello', 'Speciali', 'Rettilineo 160 mm attraversato da una strada a raso con due sbarre a incastro.', _p(length=BASE), options=dict(kind='level_crossing')),
        P('buffer_stop', 'Binario tronco con respingente', 'Speciali', 'Fine corsa: 80 mm con giunto femmina all’inizio e paraurti alla fine.', _p(length=BASE / 2), ends=('female', 'none'), options=dict(kind='buffer')),
        # Adattatori
        P('adapter_mm', 'Adattatore maschio-maschio', 'Adattatori', 'Rettilineo 80 mm con due maschi: inverte il verso dei giunti.', _p(length=BASE / 2), ends=('male', 'male')),
        P('adapter_ff', 'Adattatore femmina-femmina', 'Adattatori', 'Rettilineo 80 mm con due femmine: inverte il verso dei giunti.', _p(length=BASE / 2), ends=('female', 'female')),
    ]
    return out


VEHICLES = [
    VehicleDef('steam', 'Locomotiva a vapore', 'Locomotiva-tender con caldaia, duomi, cabina, casse d’acqua laterali e tre assi motori accoppiati con bielle.'),
    VehicleDef('diesel', 'Locomotiva diesel', 'Diesel da manovra con cabina avanzata, cofano con griglie, carrelli e serbatoio.'),
    VehicleDef('highspeed', 'Elettrotreno alta velocità', 'Motrice aerodinamica con muso affusolato, fascia finestrini e pantografo.'),
    VehicleDef('coach', 'Carrozza passeggeri', 'Carrozza con finestrini, porte, tetto separato con aeratori.', 'module'),
    VehicleDef('hopper', 'Carro tramoggia', 'Carro merci a tramoggia con nervature e carico separato.', 'module'),
    VehicleDef('tank', 'Carro cisterna', 'Cisterna con fondi bombati esatti, duomo e selle.', 'module'),
]


# --- family -----------------------------------------------------------------------
def _is_ramp(path) -> bool:
    return bool(path.rise) and not (path.turn or path.loop or path.wave or path.offset or path.bank or path.twist)


def flat_end_frames(path, frames, hold=CRADLE_L / 2 + 1.):
    """Frames of a straight ramp whose ends stay exactly level (z = 0 and z = rise) over the
    joint cradle length ``hold``: the core ease is level at the joint itself but already a
    few hundredths of a mm off inside the cradle, so the deck dipped into the joint support.
    The profile is re-timed only near the ends: x -> phi(x), phi = end for |x - end| < hold,
    then a C1 blend back to the identity at 2 * hold. Same end poses; elsewhere the
    centreline is the core one (deviation < 0.15 mm inside the blends). Stations every
    1 mm around the ends keep the swept deck spline from undershooting the level stretch."""
    import numpy as np
    from ..path import ease_curve
    L = path.length
    a = min(hold, .2 * L)

    def phi(x):
        x = np.asarray(x, float)
        t = np.clip((x - a) / a, 0., 1.)
        near = 2 * a * (2.5 * t ** 2 - 1.5 * t ** 3)            # phi(a)=0, phi'(a)=0, phi(2a)=2a, phi'(2a)=1
        return np.where(x >= 2 * a, x, near)

    def remap(x):
        x = np.asarray(x, float)
        return np.where(x <= L / 2, phi(x), L - phi(L - x))

    def zf(x):
        return path.rise * ease_curve(np.clip(remap(x) / L, 0., 1.), path.ease)

    x0 = np.array([f.p[0] for f in frames])
    m = 2 * a + 6.
    dense = np.concatenate([np.arange(0., m, 1.), L - np.arange(0., m, 1.)])
    xs = np.unique(np.round(np.concatenate([x0[(x0 > m) & (x0 < L - m)], dense, [0., L]]), 9))
    xs = xs[(xs >= 0) & (xs <= L)]
    y0 = frames[0].p[1]
    z = zf(xs)
    h = 1e-3
    dz = (zf(np.clip(xs + h, 0, L)) - zf(np.clip(xs - h, 0, L))) / (np.clip(xs + h, 0, L) - np.clip(xs - h, 0, L))
    out, s = [], 0.
    for i in range(len(xs)):
        p = (float(xs[i]), float(y0), float(z[i]))
        if i:
            s += float(np.linalg.norm(np.subtract(p, out[-1].p)))
        n = float(np.hypot(1., dz[i]))
        out.append(Frame(p, (1. / n, 0., float(dz[i]) / n), (-float(dz[i]) / n, 0., 1. / n), (0., 1., 0.), s))
    return out


class TrainFamily(TrackFamily):
    id = 'train'
    label = 'Trenino'
    description = ('Binari per trenini in stile legno: piano largo 42 mm con due gole e rotaie in rilievo, '
                   'giunto a puzzle, sostegni a cavalletto da 20 mm, locomotive e carri con ruote a bordino.')
    height_step = STEP
    gauge = GAUGE
    deck_width = DECK_W
    color = WOOD
    support_style = 'trestle'

    def __init__(self):
        self._pieces = _catalogue()
        self._cache: 'OrderedDict[str, list]' = OrderedDict()

    def pieces(self):
        return list(self._pieces)

    def vehicles(self):
        return list(VEHICLES)

    def joint_spec(self, style='auto'):
        if style in ('auto', 'puzzle'):
            return JointSpec(style='puzzle', u=0., v0=0., height=DECK_H, neck=6.5, knob=12., reach=17.)
        if style == 'dovetail':
            return JointSpec(style='dovetail', u=0., v0=0., height=DECK_H, neck=8., knob=13., reach=13.)
        if style == 'peg':
            return JointSpec(style='peg', neck=5., reach=9., pegs=((-5., 6.), (5., 6.)))
        raise ValueError(f'Giunto «{style}» non disponibile per i binari del trenino')

    def support_spec(self, style='auto'):
        if style not in ('auto', 'trestle'):
            raise ValueError('I binari del trenino usano sostegni a cavalletto')
        return SupportSpec(step=STEP, cradle_width=DECK_W, cradle_length=CRADLE_L, lip=6., lip_thickness=2.4,
                           floor=3., column=16., foot=62., foot_thickness=3.5, tenon=7., tenon_height=5.,
                           style='trestle', color=WOOD_DARK)

    # -- pieces ----------------------------------------------------------------
    def build_piece(self, ctx: PieceContext):
        key = json.dumps(dict(p=ctx.piece.id, path=ctx.path.model_dump(), j=repr(ctx.joint), c=ctx.clearance, f=ctx.fits.spec(),
                              t=ctx.ties, o=ctx.options, e=ctx.piece.ends), sort_keys=True, default=str)
        hit = self._cache.get(key)
        if hit is None:
            hit = self._build(ctx)
            self._cache[key] = hit
            while len(self._cache) > 64:
                self._cache.popitem(last=False)
        else:
            self._cache.move_to_end(key)
        out = []
        for p in hit:
            q = copy.deepcopy({k: v for k, v in p.items() if k != '_shape'})
            q['id'] = create('track_part')['id']
            q['_shape'] = p['_shape']
            out.append(q)
        return out

    def _build(self, ctx: PieceContext):
        if _is_ramp(ctx.path):
            ctx = copy.copy(ctx)
            ctx.frames = flat_end_frames(ctx.path, ctx.frames)
        kind = ctx.options.get('kind', 'plain')
        b = Body(ctx.piece.label, WOOD, 'track')
        extra = []
        if kind == 'switch':
            self._switch(b, ctx)
        elif kind == 'crossing':
            self._crossing(b, ctx)
        else:
            b.sweep('add', ctx.frames, deck_profile(), 'Piano binario')
            if ctx.ties and ctx.options.get('sleepers', True) and kind not in ('level_crossing',):
                add_sleepers(b, ctx.frames, s1=ctx.frames[-1].s - (8 if kind == 'buffer' else END_MARGIN) - (18 if kind == 'buffer' else 0))
            standard_joints(b, ctx.first, ctx.last, ctx.joint, ctx.clearance, ctx.piece.ends, fits=ctx.fits)
            L = ctx.frames[-1].s
            if kind == 'bridge_truss':
                _truss(b, L)
            elif kind == 'bridge_arch':
                _arch(b, L)
            elif kind == 'tunnel':
                extra += _tunnel(b, L, ctx.fit('press'))
            elif kind == 'station':
                extra += _station(b, L, ctx.fit('press'))
            elif kind == 'level_crossing':
                extra += _level_crossing(b, L, ctx.fit('loose'))      # the barrier turns on its pin
            elif kind == 'buffer':
                extra += _buffer(b, L, ctx.fit('press'))
        return [b.part()] + extra

    def _switch(self, b: Body, ctx: PieceContext):
        turn = float(ctx.options.get('branch_turn', 45.))
        radius = float(ctx.options.get('branch_radius', R1))
        main = ctx.frames
        branch = path_frames(TrackPath(turn=turn, radius=radius))
        b.sweep('add', main, blank_profile(), 'Piano via principale')
        # Slightly narrower branch deck: its sides cross the main deck sides at a
        # clear angle instead of leaving them tangentially.
        b.sweep('add', branch, blank_profile(DECK_W / 2 - .8), 'Piano deviata')
        s0 = 24.   # branch beads and grooves start where they have left the main ones
        bsub = _sub(branch, s0)
        for side in (1, -1):
            b.sweep('add', main, bead_profile(side), 'Rotaia principale')
            b.sweep('add', bsub, bead_profile(side), 'Rotaia deviata')
        for side in (1, -1):
            b.sweep('cut', main, groove_tool(side), 'Gola principale')
            b.sweep('cut', bsub, groove_tool(side), 'Gola deviata')
        add_joint(b, main[0], ctx.joint, 'female', 1, ctx.clearance, 'Giunto inizio (femmina)', ctx.fits)
        add_joint(b, main[-1], ctx.joint, 'male', -1, ctx.clearance, 'Giunto fine (maschio)', ctx.fits)
        add_joint(b, branch[-1], ctx.joint, 'male', -1, ctx.clearance, 'Giunto deviata (maschio)', ctx.fits)

    def _crossing(self, b: Body, ctx: PieceContext):
        L = ctx.frames[-1].s
        main = ctx.frames
        c0, c1 = straight_frame(L / 2, -L / 2, 90), straight_frame(L / 2, L / 2, 90, L)
        cross = [c0, c1]
        b.sweep('add', main, blank_profile(), 'Piano via principale')
        b.sweep('add', cross, blank_profile(), 'Piano via trasversale')
        for side in (1, -1):
            b.sweep('add', main, bead_profile(side), 'Rotaia principale')
            b.sweep('add', cross, bead_profile(side), 'Rotaia trasversale')
        for side in (1, -1):
            b.sweep('cut', main, groove_tool(side), 'Gola principale')
            b.sweep('cut', cross, groove_tool(side), 'Gola trasversale')
        add_joint(b, main[0], ctx.joint, 'female', 1, ctx.clearance, 'Giunto inizio (femmina)', ctx.fits)
        add_joint(b, main[-1], ctx.joint, 'male', -1, ctx.clearance, 'Giunto fine (maschio)', ctx.fits)
        add_joint(b, c0, ctx.joint, 'female', 1, ctx.clearance, 'Giunto trasversale inizio (femmina)', ctx.fits)
        add_joint(b, c1, ctx.joint, 'male', -1, ctx.clearance, 'Giunto trasversale fine (maschio)', ctx.fits)

    # -- vehicles --------------------------------------------------------------
    def build_vehicle(self, lead, modules, clearance, options, fits=None):
        from .train_vehicles import build_train
        return build_train(lead, modules, clearance, options, fits)


# --- special pieces (straight, local x along the track) -----------------------------
def _xz_prism(b: Body, profile, y0, y1, label, op='add'):
    """Profile drawn in the (x, z) plane, extruded laterally from y0 to y1."""
    # plane normal -Y with x_dir +X has local coords (x, z): extrude from y1 down to y0
    b.prism(op, (0, y1, 0), (0, -1, 0), (1, 0, 0), profile, y1 - y0, label)


def _yz_prism(b: Body, profile, x0, x1, label, op='add'):
    """Profile drawn in the (y, z) plane, extruded along X from x0 to x1."""
    b.prism(op, (x0, 0, 0), (1, 0, 0), (0, 1, 0), profile, x1 - x0, label)


def _xy_prism(b: Body, profile, z0, z1, label, op='add'):
    b.prism(op, (0, 0, z0), (0, 0, 1), (1, 0, 0), profile, z1 - z0, label)


BRIDGE_IN = 21.0          # inner face of side girders (deck side = 21)
BRIDGE_T = 3.


def _girder_bond(b: Body, x0, x1, side):
    lo, hi = sorted((side * (DECK_W / 2 - .6), side * (BRIDGE_IN + .5)))
    _xz_prism(b, rounded_rect(x0, 0, x1, DECK_H - 2.5, 0), lo, hi, 'Attacco fiancata')


def _inset_triangle(pts, d):
    (ax, ay), (bx, by), (cx, cy) = pts
    la, lb, lc = sqrt((bx - cx) ** 2 + (by - cy) ** 2), sqrt((ax - cx) ** 2 + (ay - cy) ** 2), sqrt((ax - bx) ** 2 + (ay - by) ** 2)
    per = la + lb + lc
    ix, iy = (la * ax + lb * bx + lc * cx) / per, (la * ay + lb * by + lc * cy) / per
    area = abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2
    r = 2 * area / per
    k = (r - d) / r
    return [(ix + (x - ix) * k, iy + (y - iy) * k) for x, y in pts]


def _truss(b: Body, L):
    x0, x1 = END_MARGIN, L - END_MARGIN
    n = 7
    p = (x1 - x0) / n
    zb, zt, d = 15., 40., 1.9
    for side in (1, -1):
        y0, y1 = sorted((side * BRIDGE_IN, side * (BRIDGE_IN + BRIDGE_T)))
        outline = rounded_polygon([(x0, 0), (x1, 0), (x1, zb + d), (x1 - p / 2 + d, zt + d), (x0 + p / 2 - d, zt + d), (x0, zb + d)],
                                  [0, 0, 2., 2.5, 2.5, 2.])
        _xz_prism(b, outline, y0, y1, 'Fiancata traliccio')
        for i in range(n):
            xa, xb = x0 + i * p, x0 + (i + 1) * p
            tri = _inset_triangle([(xa, zb), (xb, zb), ((xa + xb) / 2, zt)], d)
            _xz_prism(b, rounded_polygon(tri, 1.4), y0 - 1, y1 + 1, f'Finestra traliccio {i + 1}', 'cut')
            if i < n - 1:
                tri = _inset_triangle([((xa + xb) / 2, zt), (xb, zb), (xb + p / 2, zt)], d)
                _xz_prism(b, rounded_polygon(list(reversed(tri)), 1.4), y0 - 1, y1 + 1, f'Finestra traliccio {i + 1}b', 'cut')
        # rivet heads along the top chord
        for i in range(n):
            xm = x0 + (i + .5) * p
            yc = side * (BRIDGE_IN + BRIDGE_T)
            b.cylinder('add', (xm, yc - side * .5, zt), (0, side, 0), 3.2, 1.3, 'Nodo')
        _girder_bond(b, x0, x1, side)


def _arch(b: Body, L):
    x0, x1 = END_MARGIN - 2, L - END_MARGIN + 2
    xc = (x0 + x1) / 2
    a = (x1 - x0) / 2
    zs, rise, band = 15., 40., 5.
    Ro = (a * a + rise * rise) / (2 * rise)
    zc = zs + rise - Ro
    Ri = Ro - band
    hz = zs + 3.                        # top of the bottom chord
    zin = lambda x: zc + sqrt(Ri * Ri - (x - xc) ** 2)
    xe = sqrt(Ri * Ri - (hz - zc) ** 2)  # inner arc meets the chord
    nh = 7
    hw = 2.6
    xs = [xc - xe + (2 * xe) * (i + 1) / (nh + 1) for i in range(nh)]
    for side in (1, -1):
        y0, y1 = sorted((side * BRIDGE_IN, side * (BRIDGE_IN + BRIDGE_T)))
        o = Outline((x0, 0)).line(x1, 0).line(x1, zs)
        o.arc_to(x0, zs, (xc, zc))
        _xz_prism(b, o.profile(), y0, y1, 'Arco')
        edges = [xc - xe] + [v for x in xs for v in (x - hw / 2, x + hw / 2)] + [xc + xe]
        last = len(edges) - 2
        for i in range(0, len(edges), 2):
            xa, xb = edges[i], edges[i + 1]
            o = Outline((xa, hz)).line(xb, hz)
            if i != last:
                o.line(xb, zin(xb))
            o.arc_to(xa, hz if i == 0 else zin(xa), (xc, zc))
            _xz_prism(b, o.profile(), y0 - 1, y1 + 1, f'Luce arco {i // 2 + 1}', 'cut')
        _girder_bond(b, x0, x1, side)


TUN_X0, TUN_X1 = 34., 206.
TUN_IN, TUN_OUT, TUN_SPRING = 26., 34., 50.
FLANGE_OUT, FLANGE_T = 37., 3.


def _tunnel(b: Body, L, clearance):
    pins = (TUN_X0 + 18, (TUN_X0 + TUN_X1) / 2, TUN_X1 - 18)
    for side in (1, -1):
        lo, hi = sorted((side * (DECK_W / 2 - .6), side * FLANGE_OUT))
        _xy_prism(b, rounded_rect(TUN_X0 - 6, lo, TUN_X1 + 6, hi, 3.), 0, FLANGE_T, 'Aletta galleria')
        for x in pins:
            b.zcyl('cut', x, side * (TUN_IN + TUN_OUT) / 2, -EPS, 4. + 2 * clearance, FLANGE_T + 2 * EPS, 'Foro perno galleria')
    t = Body('Galleria', STONE, 'track_scenery')
    z0 = FLANGE_T
    outer = Outline((-TUN_OUT - 3, z0)).line(TUN_OUT + 3, z0).line(TUN_OUT + 3, TUN_SPRING)
    outer.arc_to(-TUN_OUT - 3, TUN_SPRING, (0, TUN_SPRING))
    _yz_prism(t, outer.profile(), TUN_X0 + 3, TUN_X1 - 3, 'Volta')
    inner = Outline((-TUN_IN, z0 - 1)).line(TUN_IN, z0 - 1).line(TUN_IN, TUN_SPRING)
    inner.arc_to(-TUN_IN, TUN_SPRING, (0, TUN_SPRING))
    # portals: a stone frame a little proud of the vault, with voussoir joints
    for xa, xb, face in ((TUN_X0, TUN_X0 + 7, TUN_X0), (TUN_X1 - 7, TUN_X1, TUN_X1)):
        po = Outline((-TUN_OUT - 5, z0)).line(TUN_OUT + 5, z0).line(TUN_OUT + 5, TUN_SPRING + 2)
        po.arc_to(-TUN_OUT - 5, TUN_SPRING + 2, (0, TUN_SPRING + 2))
        _yz_prism(t, po.profile(), xa, xb, 'Portale')
        # keystone
        ks = rounded_polygon([(-4, TUN_SPRING + TUN_IN - 2), (4, TUN_SPRING + TUN_IN - 2), (5.5, TUN_SPRING + TUN_IN + 8), (-5.5, TUN_SPRING + TUN_IN + 8)], .8)
        sx = -1 if face == TUN_X0 else 1
        _yz_prism(t, ks, (face - 1.5) if sx < 0 else (face - 6), (face + 6) if sx < 0 else (face + 1.5), 'Chiave di volta')
        # voussoir joints: thin radial grooves on the portal face
        for k in range(1, 10):
            ang = radians(180 * k / 10)
            r0, r1 = TUN_IN + .5, TUN_OUT + 4.5
            ca, sa = cos(ang), sin(ang)
            w = .45
            pts = [(r0 * ca - w * sa, TUN_SPRING + r0 * sa + w * ca), (r0 * ca + w * sa, TUN_SPRING + r0 * sa - w * ca),
                   (r1 * ca + w * sa, TUN_SPRING + r1 * sa - w * ca), (r1 * ca - w * sa, TUN_SPRING + r1 * sa + w * ca)]
            if abs(ca) < .2:
                continue   # keystone
            _yz_prism(t, pts, face - .8 if sx > 0 else face - 1, face + 1 if sx > 0 else face + .8, 'Giunto conci', 'cut')
    _yz_prism(t, inner.profile(), TUN_X0 - 2, TUN_X1 + 2, 'Fornice', 'cut')
    # stone courses on the vault: shallow horizontal grooves on both sides
    for zz in (14., 24., 34., 44.):
        for side in (1, -1):
            yo = side * (TUN_OUT + 3)
            lo, hi = sorted((yo - side * .7, yo + side * 2))
            t.prism('cut', (TUN_X0 + 8, lo, zz), (0, 0, 1), (1, 0, 0), rounded_rect(0, 0, TUN_X1 - TUN_X0 - 16, hi - lo, 0), .9, 'Corso di pietre')
    for x in pins:
        for side in (1, -1):
            t.zcyl('add', x, side * (TUN_IN + TUN_OUT) / 2, z0 - 2.8, 4., 2.8 + 1, 'Perno galleria')
    return [t.part()]


PLAT_Y0, PLAT_Y1, PLAT_TOP = 23.5, 58., 26.
PLAT_X0, PLAT_X1 = 26., 214.


def _station(b: Body, L, clearance):
    # web below the gap between deck and platform face (keeps wheels and rods free)
    _xy_prism(b, rounded_rect(PLAT_X0, DECK_W / 2 - .6, PLAT_X1, PLAT_Y0 + 1, 0), 0, 6, 'Raccordo banchina')
    _xy_prism(b, rounded_rect(PLAT_X0, PLAT_Y0, PLAT_X1, PLAT_Y1, 4.), 0, PLAT_TOP, 'Banchina')
    # coping stone overhang and safety line
    _yz_prism(b, rounded_polygon([(PLAT_Y0 - 1.2, PLAT_TOP - 3), (PLAT_Y0 + 4, PLAT_TOP - 3), (PLAT_Y0 + 4, PLAT_TOP), (PLAT_Y0 - 1.2, PLAT_TOP)], [0, 0, 0, .8]),
              PLAT_X0 + 4, PLAT_X1 - 4, 'Cordolo banchina')
    b.prism('cut', (PLAT_X0 + 6, PLAT_Y0 + 6, PLAT_TOP - .6), (0, 0, 1), (1, 0, 0), rounded_rect(0, 0, PLAT_X1 - PLAT_X0 - 12, 1.4, .7), 1, 'Linea gialla')
    # paving joints
    for i in range(1, 9):
        x = PLAT_X0 + i * (PLAT_X1 - PLAT_X0) / 9
        b.prism('cut', (x - .4, PLAT_Y0 + 9, PLAT_TOP - .6), (0, 0, 1), (1, 0, 0), rounded_rect(0, 0, .8, PLAT_Y1 - PLAT_Y0 - 12, 0), 1, 'Giunto lastre')
    posts = [(L / 2 - 60, PLAT_Y1 - 9), (L / 2, PLAT_Y1 - 9), (L / 2 + 60, PLAT_Y1 - 9)]
    for x, y in posts:
        b.zcyl('cut', x, y, PLAT_TOP - 5, 4. + 2 * clearance, 5 + EPS + clearance, 'Sede pilastro pensilina')
    c = Body('Pensilina', RED, 'track_scenery')
    roof_z = 86.
    for x, y in posts:
        c.zcyl('add', x, y, PLAT_TOP - 5, 4., 5 + EPS, 'Perno pilastro')
        c.revolve('add', (x, y, PLAT_TOP), (0, 0, 1), (1, 0, 0),
                  rounded_polygon([(0, 0), (4.2, 0), (4.2, 2.5), (2.6, 4.5), (2.6, roof_z - PLAT_TOP - 7), (4.5, roof_z - PLAT_TOP - 3), (4.5, roof_z - PLAT_TOP + .5), (0, roof_z - PLAT_TOP + .5)],
                                  [0, .5, .8, 1.5, 3, .8, 0, 0]), label='Pilastro')
    # roof: shallow butterfly canopy with curved soffit, overhanging toward the track
    y_in, y_out = 6., PLAT_Y1 + 4
    ym = PLAT_Y1 - 9
    prof = rounded_polygon([(y_in, roof_z + 1.2), (ym, roof_z - 2.4), (y_out, roof_z + 3.4), (y_out, roof_z + 6), (ym, roof_z + .6), (y_in, roof_z + 4.2)],
                           [.8, 3., .8, .8, 3., .8])
    _yz_prism(c, prof, PLAT_X0 + 10, PLAT_X1 - 10, 'Tettoia')
    # station sign hanging under the roof
    _xz_prism(c, rounded_rect(L / 2 - 30, roof_z - 17, L / 2 + 30, roof_z - 6, 2.), ym - 1.2, ym + 1.2, 'Cartello stazione')
    for x in (L / 2 - 22, L / 2 + 22):
        c.zcyl('add', x, ym, roof_z - 7, 1.6, 7, 'Tirante cartello')
    return [c.part()]


ROAD_X0, ROAD_X1, ROAD_HALF = 55., 105., 64.


def _level_crossing(b: Body, L, clearance):
    n0, n1 = SLEEPER_HALF, G_OUT + 1.1         # flangeway notch (wider than the groove)
    top = BEAD_TOP
    pts, rad = [], []
    pts += [(-ROAD_HALF, 0), (ROAD_HALF, 0), (ROAD_HALF, 1.), (33, top), (n1, top), (n1, 8.), (n0, 8.), (n0, top),
            (-n0, top), (-n0, 8.), (-n1, 8.), (-n1, top), (-33, top), (-ROAD_HALF, 1.)]
    rad += [0, 0, .8, 8., 0, 0, 0, 0, 0, 0, 0, 0, 8., .8]
    _yz_prism(b, rounded_polygon(pts, rad), ROAD_X0, ROAD_X1, 'Strada')
    # dashed centre line on the flat part of the road
    xm = (ROAD_X0 + ROAD_X1) / 2
    for y0 in (-31., 22.):
        b.prism('cut', (xm - .8, y0, top - .5), (0, 0, 1), (1, 0, 0), rounded_rect(0, 0, 1.6, 9, .8), 1, 'Linea mezzeria')
    posts = [(ROAD_X0 + 4, -27., 0.), (ROAD_X1 - 4, 27., 180.)]
    parts = []
    gate = _barrier(clearance)
    for x, y, yaw in posts:
        b.zcyl('cut', x, y, top - 5, 4. + 2 * clearance, 5 + EPS + clearance, 'Sede sbarra')
        p = copy.deepcopy({k: v for k, v in gate.items() if k != '_shape'})
        p['id'] = create('track_part')['id']
        p['_shape'] = gate['_shape']
        place(p, x, y, top, yaw)
        parts.append(p)
    return parts


def _barrier(clearance):
    g = Body('Sbarra passaggio a livello', RED, 'track_scenery')
    g.zcyl('add', 0, 0, -5, 4., 5 + EPS, 'Perno')
    g.revolve('add', (0, 0, 0), (0, 0, 1), (1, 0, 0),
              rounded_polygon([(0, 0), (5, 0), (5, 3), (2.6, 5), (2.6, 30), (3.4, 31), (3.4, 34), (0, 34)], [0, .6, .8, 1.2, .4, .4, 0, 0]), label='Palo')
    # arm across the road (closed position), with counterweight behind the post
    _xz_prism(g, rounded_rect(-11, 27.2, 46, 30.4, 1.6), -1.6, 1.6, 'Asta')
    _xz_prism(g, rounded_rect(-13, 25.5, -6, 32.5, 1.5), -2.6, 2.6, 'Contrappeso')
    for i, x in enumerate((8, 20, 32)):
        _xz_prism(g, rounded_rect(x - 3, 26.6, x + 3, 31.0, .6), -2.0, 2.0, f'Banda {i + 1}')
    _xz_prism(g, circle(3.2, 42, 28.8), -2.0, 2.0, 'Disco di segnalazione')
    return g.part()


def _buffer(b: Body, L, clearance):
    x1 = L
    xb = L - 20
    top = BEAD_TOP
    # flat pad over grooves and beads where the buffer block stands, two peg holes
    _xy_prism(b, rounded_rect(xb - 2, -DECK_W / 2 + 1.5, x1, DECK_W / 2 - 1.5, 1.5), DECK_H - .6, top, 'Piazzola respingente')
    for y in (-6., 6.):
        b.zcyl('cut', xb + 8, y, top - 5, 4. + 2 * clearance, 5 + EPS + clearance, 'Sede respingente')
    r = Body('Respingente fine corsa', RED, 'track_scenery')
    for y in (-6., 6.):
        r.zcyl('add', xb + 8, y, top - 5, 4., 5 + EPS, 'Perno')
    # base block with sloped back, beam on top, two round buffers facing -X
    side = rounded_polygon([(xb, top), (x1, top), (x1, top + 6), (xb + 12, top + 22), (xb + 2, top + 22), (xb, top + 18)], [0, 0, 1.5, 1.5, 1.5, 1.5])
    _xz_prism(r, side, -15, 15, 'Blocco respingente')
    _yz_prism(r, rounded_rect(-19, top + 13, 19, top + 23, 2.5), xb - 2, xb + 6, 'Trave')
    for y in (-12., 12.):
        r.revolve('add', (xb - 2 + EPS, y, top + 18), (-1, 0, 0), (0, 0, 1),
                  rounded_polygon([(0, -1), (2.2, -1), (2.2, 4), (4.2, 4.5), (4.2, 6.5), (0, 6.5)], [0, 0, .6, .6, .8, 0]), label='Respingente')
    r.revolve('add', (xb + 4, 0, top + 23 - EPS), (0, 0, 1), (1, 0, 0),
              rounded_polygon([(0, 0), (3.5, 0), (3.5, 5), (0, 7.5)], [0, .4, 1.8, 0]), label='Fanale')
    return [r.part()]


FAMILY = TrainFamily()
