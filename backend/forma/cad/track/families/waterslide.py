"""Waterslide family: modular printable water slides (open trough and closed tube).

Section (u lateral, v up; v = 0 is the underside of the joint seat):

    * open trough: round channel of radius RI, constant wall T, straight walls up
      to V_WALL ending in a rolled bead (exact tangent arc on the inner side);
    * tube: annulus RI..RO around the same centre, so floors match exactly;
    * saddle: flat-bottomed seat (width DECK) under every joint, held by the
      tower cradle; external hoops every ~48 mm for stiffness and the classic look.

Joint and water direction (water flows from start to end of a standard piece):
the MALE end (upstream piece) carries a thin tongue that continues its channel
surface exactly and protrudes into a RECESS cut in the inner surface of the
FEMALE start (downstream piece), which is reinforced by an outer collar. Both
seats lie in the same cradle, so the channels are coaxial: the tongue's inner
surface is flush with the downstream floor, and any tolerance only becomes a
downward step in the flow direction - never a lip the water or the rider hits.
The seats are locked by a vertical dovetail: the key protrudes from the female
start, the socket is in the male saddle, so the upstream piece is simply
lowered onto the downstream one (tongue into recess, socket over key). Tubes use
the same lower tongue plus an upper hood that rests on the downstream walls.
"""
import math

import cadquery as cq
import numpy as np

from ..builder import Body, EPS, Outline, rounded_rect, circle, section_plane
from ..family import TrackFamily, PieceDef, VehicleDef, PieceContext
from ..joints import JointSpec, add_joint
from ..path import Frame
from ..supports import SupportSpec
from .waterslide_vehicles import build_train, VEHICLES

# --- section constants (mm) -------------------------------------------------
STEP = 30.
S0 = 5.0                 # trough outer bottom above the seat underside
T = 2.4                  # wall thickness
RI = 23.0                # channel radius (inner width 46)
RO = RI + T
VC = S0 + T + RI         # channel arc centre height (30.4)
FLOOR = VC - RI          # channel floor height (7.4)
V_WALL = VC + 12.        # straight walls end (bead centre height)
RB = 2.2                 # rolled bead radius
DECK = 56.               # seat width hugged by the cradle
SEAT_H = 11.             # seat height at its sides
CRADLE_L = 24.
SEAT_L = CRADLE_L / 2 + 1.
TONGUE = 1.4             # thickness of the male tongue
REACH = 10.              # tongue length beyond the end
COLLAR = 1.8             # collar thickness on the female start
RIB_PITCH = 48.

YELLOW, ORANGE, BLUE, CYAN, PINK = '#ffc21a', '#ff8a1f', '#1f8fff', '#22b8cf', '#ff5d8f'


# --- exact profiles ---------------------------------------------------------
def wall_profile():
    """Open U trough wall with rolled beads (single closed outline)."""
    dv = math.sqrt(RB ** 2 - (RO - RI - RB) ** 2)
    o = Outline((RI, V_WALL))
    o.line(RI, VC).arc_to(-RI, VC, (0, VC), cw=True).line(-RI, V_WALL)
    o.arc_to(-RO, V_WALL - dv, (-(RI + RB), V_WALL))
    o.line(-RO, VC).arc_to(RO, VC, (0, VC)).line(RO, V_WALL - dv)
    o.arc_to(RI, V_WALL, (RI + RB, V_WALL))
    return o.profile()


def half_wall_profile():
    """Right half of the trough wall (u >= 0), for the revolved entry basin."""
    dv = math.sqrt(RB ** 2 - (RO - RI - RB) ** 2)
    o = Outline((0, FLOOR))
    o.arc_to(RI, VC, (0, VC)).line(RI, V_WALL)
    o.arc_to(RO, V_WALL - dv, (RI + RB, V_WALL), cw=True)
    o.line(RO, VC).arc_to(0, VC - RO, (0, VC), cw=True)
    return o.profile()


def band_profile(r_in, r_out, top):
    """U band (lower half annulus + straight legs with round caps)."""
    rc = (r_out - r_in) / 2
    o = Outline((r_in, top))
    o.line(r_in, VC).arc_to(-r_in, VC, (0, VC), cw=True).line(-r_in, top)
    o.arc_to(-r_out, top, (-(r_in + r_out) / 2, top))
    o.line(-r_out, VC).arc_to(r_out, VC, (0, VC)).line(r_out, top)
    o.arc_to(r_in, top, ((r_in + r_out) / 2, top))
    return o.profile()


def upper_half_annulus(r_in, r_out):
    o = Outline((r_in, VC))
    o.line(r_out, VC).arc_to(-r_out, VC, (0, VC)).line(-r_in, VC).arc_to(r_in, VC, (0, VC), cw=True)
    return o.profile()


def recess_profile(clearance, top):
    r = RI + TONGUE + clearance
    o = Outline((r, top))
    o.line(r, VC).arc_to(-r, VC, (0, VC), cw=True).line(-r, top)
    return o.profile()


def outside_profile(r, top, half=40.):
    """Everything outside the U of radius r (lower half + straight sides) below ``top``."""
    yv = math.sqrt(max(r * r - (VC - top) ** 2, 0.)) if top < VC else r
    vv = min(top, VC)
    o = Outline((yv, top))
    if top >= VC:
        o.line(r, VC)
    o.arc_to(-yv, vv, (0, VC), cw=True)
    if top >= VC:
        o.line(-r, top)
    o.line(-half, top).line(-half, -12.).line(half, -12.).line(half, top)
    return o.profile()


def lower_disc_profile(r, top):
    o = Outline((r, top))
    o.line(r, VC).arc_to(-r, VC, (0, VC), cw=True).line(-r, top)
    return o.profile()


def seat_profile(ends_open=True):
    """Flat-bottomed saddle; its top follows a circle inside the trough wall."""
    rr = RI + T / 2
    um = math.sqrt(rr ** 2 - (VC - SEAT_H) ** 2)
    h = DECK / 2
    o = Outline((0, 0))
    o.fillet_to((h, 0), (h, SEAT_H), 1.5)
    o.line(h, SEAT_H).line(um, SEAT_H)
    o.arc_to(-um, SEAT_H, (0, VC), cw=True)
    o.line(-h, SEAT_H)
    o.fillet_to((-h, 0), (0, 0), 1.5)
    return o.profile()


# --- helpers ----------------------------------------------------------------
def _span(inward, a, b):
    """Along-track interval for 'inward distances' a..b (negative = outward)."""
    return (a, b) if inward > 0 else (-b, -a)


def _seg(body, op, frame, profile, inward, a, b, label):
    w0, w1 = _span(inward, a, b)
    return body.cross(op, frame, profile, w1 - w0, label, centered=False, dw=w0)


def _ring(body, op, frame, r_in, r_out, inward, a, b, label, round_r=0.):
    """Exact annular ring (revolved) around the channel axis, along the track."""
    w0, w1 = _span(inward, a, b)
    prof = rounded_rect(r_in, w0, r_out, w1, round_r) if round_r else rounded_rect(r_in, w0, r_out, w1, 0)
    return body.revolve(op, frame.at(0, VC), frame.t, frame.l, prof, 360, label)


def tube_segment(sg):
    """Annular tube segment: loft of the outer circles minus a slightly longer loft of the bore."""
    outer = cq.Solid.makeLoft([circle(RO, 0, VC).wire(section_plane(f)) for f in sg], False)
    ext = [_shift(sg[0], -2.)] + sg + [_shift(sg[-1], 2.)]
    bore = cq.Solid.makeLoft([circle(RI, 0, VC).wire(section_plane(f)) for f in ext], False)
    return outer.cut(bore).Solids()[0]


def _is_straight(path):
    return not path.turn and not path.loop and abs(path.rise) < 1e-9 and abs(path.offset) < 1e-9 and abs(path.bank) < 1e-9 and abs(path.twist) < 1e-9 and abs(path.wave) < 1e-9


def _smoother(x):
    x = min(1., max(0., x))
    return x * x * x * (x * (6 * x - 15) + 10)


def slide_frames(frames, path):
    """Frames of the slide surface.

    Banking rolls the section about the CHANNEL CENTRE (where the rider is),
    not about the seat underside, and only outside the joint zones (the roll
    blends in with a C2 smootherstep after the seat), so the seats stay exactly
    flat and straight for the cradle. Without banking the core frames are used.
    """
    if not path.bank:
        return frames
    L = frames[-1].s
    z = np.array((0., 0., 1.))
    zone = SEAT_L + REACH + 6.
    ramp = L / 2 - zone          # roll blends in over the whole half piece: gentle roll rate for towed riders
    out = []
    for f in frames:
        p, t = np.array(f.p), np.array(f.t)
        u0 = z - (z @ t) * t
        u0 /= np.linalg.norm(u0)
        l0 = np.cross(u0, t)
        d = min(f.s, L - f.s)
        r = math.radians(path.bank) * (_smoother((d - zone) / ramp) if ramp > 1 else 0.)
        u = u0 * math.cos(r) + l0 * math.sin(r)
        l = np.cross(u, t)
        q = p + VC * (u0 - u)
        out.append(Frame(tuple(map(float, q)), tuple(map(float, t)), tuple(map(float, u)), tuple(map(float, l)), f.s))
    return out


def hoop_profile():
    """Wall section thickened outside by a hoop with rounded shoulders."""
    dv = math.sqrt(RB ** 2 - (RO - RI - RB) ** 2)
    e, top = 1.6, V_WALL - RB - 1.6
    ro = RO + e
    o = Outline((RI, V_WALL))
    o.line(RI, VC).arc_to(-RI, VC, (0, VC), cw=True).line(-RI, V_WALL)
    o.arc_to(-RO, V_WALL - dv, (-(RI + RB), V_WALL))
    o.line(-RO, top + e).arc_to(-ro, top, (-RO, top))
    o.line(-ro, VC).arc_to(ro, VC, (0, VC)).line(ro, top)
    o.arc_to(RO, top + e, (RO, top)).line(RO, V_WALL - dv)
    o.arc_to(RI, V_WALL, (RI + RB, V_WALL))
    return o.profile()


def tube_hoop_profile(w0, w1):
    """Ring section (radial, axial): flush with the bore, rounded outside."""
    ro, r = RO + 1.6, .7
    o = Outline((RI, w0))
    o.line(ro - r, w0).arc_to(ro, w0 + r, (ro - r, w0 + r)).line(ro, w1 - r)
    o.arc_to(ro - r, w1, (ro - r, w1 - r)).line(RI, w1)
    return o.profile()


def _shift(f, dw):
    return Frame(f.at(w=dw), f.t, f.u, f.l, f.s + dw)


def hoop_stations(frames, ribs=True):
    L = frames[-1].s
    if not ribs:
        return []
    n = int((L - 52.) // RIB_PITCH)
    if n < 1:
        return [len(frames) // 2] if L > 90 else []
    pitch = (L - 52.) / n
    idx = []
    for k in range(n):
        st = 26. + pitch * (k + .5)
        i = min(range(len(frames)), key=lambda j: abs(frames[j].s - st))
        if (not idx or frames[i].s - frames[idx[-1]].s > 20) and 22 < frames[i].s < L - 22:
            idx.append(i)
    return idx


def channel_solid(frames, style, ribs=True, ext0=0., ext1=0.):
    """Trough or tube built as short segments joined under the hoops.

    Each segment is a loft through the exact sections at the dense stations
    (open trough) or a circular annulus pipe (tube); hoops are short prisms of
    the thickened section that share their end faces with the segments, so the
    parts are glued without any surface-surface intersection (fast and robust).
    """
    idx = hoop_stations(frames, ribs)
    L = frames[-1].s
    segs, hoops = [], []
    start = frames[0]
    for i in idx:
        hf = frames[i]
        a, nxt = _shift(hf, -1.5), _shift(hf, 1.5)
        mids = [f for f in frames if start.s + 2. < f.s < a.s - 2.]
        segs.append([start] + mids + [a])
        hoops.append(hf)
        start = nxt
    segs.append([start] + [f for f in frames if start.s + 2. < f.s < L - 2.] + [frames[-1]])
    # male ends: the channel itself continues straight and is thinned into the tongue
    if ext0:
        segs[0] = [_shift(frames[0], -ext0), _shift(frames[0], -ext0 / 2)] + segs[0]
    if ext1:
        segs[-1] = segs[-1] + [_shift(frames[-1], ext1 / 2), _shift(frames[-1], ext1)]
    solids = []
    for sg in segs:
        if style == 'tube':
            solids.append(tube_segment(sg))
        else:
            prof = wall_profile()
            solids.append(cq.Solid.makeLoft([prof.wire(section_plane(f)) for f in sg], False))
    tmp = Body('hoops')
    for k, hf in enumerate(hoops):
        if style == 'tube':
            tmp.revolve('add', hf.at(0, VC), hf.t, hf.l, tube_hoop_profile(-1.5, 1.5), 360, f'Cerchio {k + 1}')
        else:
            tmp.cross('add', hf, hoop_profile(), 3., f'Costola {k + 1}')
    solids += [sh for sh, _ in tmp.adds]
    if len(solids) == 1:
        return solids[0]
    return _glue(solids[0], solids[1:])


def _glue(first, others):
    """Fuse solids that only share faces (glue mode), checking the volume is conserved."""
    expected = first.Volume() + sum(o.Volume() for o in others)
    for glue in (True, False):
        try:
            out = first.fuse(*others, glue=glue).clean()
        except Exception:
            continue
        sols = out.Solids()
        if out.isValid() and len(sols) == 1 and abs(sols[0].Volume() - expected) < 1e-3 * expected + 1.:
            return sols[0]
    raise ValueError('Unione dei tratti dello scivolo non riuscita')


# --- family -----------------------------------------------------------------
def P(id, label, group, description, path, ends=('female', 'male'), **options):
    return PieceDef(id, label, group, description, path, ends, options)


class WaterslideFamily(TrackFamily):
    id = 'waterslide'
    label = 'Scivoli d’acqua'
    description = ('Scivoli modulari stampabili: canale aperto con bordo arrotondato o tubo chiuso, '
                   'giunti a sovrapposizione nel verso dell’acqua, torri impilabili da 30 mm, gommoni e ciambelle.')
    height_step = STEP
    gauge = 2 * RI
    deck_width = DECK
    color = YELLOW
    support_style = 'tower'

    def pieces(self):
        return _PIECES

    def vehicles(self):
        return VEHICLES

    def joint_spec(self, style):
        if style in ('auto', 'dovetail'):
            return JointSpec('dovetail', u=0., v0=0., height=3., neck=8., knob=12., reach=9.)
        if style == 'puzzle':
            return JointSpec('puzzle', u=0., v0=0., height=3., neck=6., knob=10., reach=10.)
        if style == 'peg':
            return JointSpec('peg', neck=5., reach=6., pegs=((-18., 5.5), (18., 5.5)))
        raise ValueError('Stile giunto non supportato: ' + style)

    def support_spec(self, style='auto'):
        return SupportSpec(step=STEP, cradle_width=DECK, cradle_length=CRADLE_L, lip=6., lip_thickness=2.4,
                           floor=3., column=24., foot=76., foot_thickness=3.5, tenon=8., tenon_height=6.,
                           style='tower', color='#eef1f4')

    # -- pieces -----------------------------------------------------------
    def build_piece(self, ctx: PieceContext):
        o, piece, path = ctx.options, ctx.piece, ctx.path
        frames = slide_frames(ctx.frames, path)
        style = str(o.get('style', 'open'))
        if style not in ('open', 'tube'):
            raise ValueError('Stile scivolo: «open» (canale aperto) o «tube» (tubo chiuso)')
        s0 = str(o.get('style_start', style))
        s1 = str(o.get('style_end', style))
        kind = str(o.get('kind', 'run'))
        color = str(o.get('color', BLUE if style == 'tube' else YELLOW))
        b = Body(piece.label, color, 'track')
        first, last = frames[0], frames[-1]
        L = frames[-1].s
        ribs = bool(ctx.ties and o.get('ribs', True))
        ends = piece.ends
        e0 = REACH if ends[0] == 'male' else 0.
        e1 = REACH if ends[1] == 'male' else 0.
        straight = _is_straight(path)

        # main channel (male ends: extended by the tongue length)
        if s0 != s1:
            self._adapter(b, L, s0, s1, e0, e1)
        elif straight and style == 'open':
            x0 = -16. if kind == 'start' else -e0
            x1 = L + (SEAT_L + 9. if kind in ('pool', 'basin') else 0.) + e1
            b.cross('add', first, wall_profile(), x1 - x0, 'Canale', centered=False, dw=x0)
            if ribs:
                for k, i in enumerate(hoop_stations(frames)):
                    if kind != 'start' or frames[i].s > 50:
                        b.cross('add', frames[i], band_profile(RO - .8, RO + 1.6, V_WALL - RB - 1.6), 3., f'Costola {k + 1}')
        else:
            b.solid('add', channel_solid(frames, style, ribs, e0, e1), 'Tubo' if style == 'tube' else 'Canale')

        # ends: seats, tongue / recess, seat lock
        for frame, role, inward, st in ((first, ends[0], 1, s0), (last, ends[1], -1, s1)):
            self._end(b, frame, role, inward, st, ctx)

        if kind == 'start':
            self._start_platform(b, first, L)
        elif kind == 'pool':
            self._pool(b, L)
        elif kind == 'basin':
            self._basin(b, L)
        return [b.part()]

    def _end(self, b, f, role, inward, style, ctx):
        c = ctx.fit('sliding')          # tongue in its recess slides in, like the joint keys
        if role == 'none':
            _seg(b, 'add', f, seat_profile(), inward, -SEAT_L, SEAT_L, 'Sella di appoggio')
            return
        _seg(b, 'add', f, seat_profile(), inward, 0., SEAT_L, 'Sella di appoggio')
        name = 'inizio' if inward > 0 else 'fine'
        if role == 'male':
            # the channel was extended by REACH: thin it into the tongue
            if style == 'tube':
                _ring(b, 'add', f, RO - 1., RO + COLLAR, inward, -(REACH - .5), 3., f'Cappa {name}')
                _seg(b, 'cut', f, outside_profile(RI + TONGUE, VC - .5), inward, -(REACH + 2.), 0., f'Linguetta {name}')
            else:
                _seg(b, 'cut', f, outside_profile(RI + TONGUE, V_WALL + RB + 5.), inward, -(REACH + 2.), 0., f'Linguetta {name}')
            add_joint(b, f, ctx.joint, 'female', inward, c, f'Sede incastro {name}', ctx.fits)
        else:
            if style == 'tube':
                _ring(b, 'add', f, RO - 1., RO + COLLAR, inward, 0., REACH + c + 3., f'Collare {name}')
                _seg(b, 'cut', f, lower_disc_profile(RI + TONGUE + c, VC + 1.), inward, -1., REACH + c, f'Sede linguetta {name}')
                _seg(b, 'cut', f, rounded_rect(-(RO + COLLAR + 2.), VC - .6, RO + COLLAR + 2., VC + RO + 12., 0), inward, -1., REACH + c, f'Sede cappa {name}')
            else:
                _seg(b, 'add', f, band_profile(RO - 1., RO + COLLAR, V_WALL - RB - .8), inward, 0., REACH + c + 3., f'Collare {name}')
                _seg(b, 'cut', f, recess_profile(c, V_WALL + RB + 6.), inward, -1., REACH + c, f'Sede linguetta {name}')
            add_joint(b, f, ctx.joint, 'male', inward, c, f'Chiave incastro {name}', ctx.fits)

    def _adapter(self, b, L, s0, s1, e0, e1):
        """Straight level open <-> tube transition with a bell collar at mid length."""
        xm = L / 2
        open_x = (-e0, xm) if s0 == 'open' else (xm, L + e1)
        tube_x = (xm, L + e1) if s0 == 'open' else (-e0, xm)
        b.prism('add', (open_x[0], 0, 0), (1, 0, 0), (0, 1, 0), wall_profile(), open_x[1] - open_x[0], 'Canale aperto')
        b.revolve('add', (0, 0, VC), (1, 0, 0), (0, 1, 0), rounded_rect(RI, tube_x[0], RO, tube_x[1], 0), 360, 'Tubo')
        b.revolve('add', (0, 0, VC), (1, 0, 0), (0, 1, 0), rounded_rect(RI + 1.2, xm - 6., 31.5, xm + 6., 2.5), 360, 'Bocca del tubo')
        b.box('cut', xm, 0, -6., 16., 80., 6.5, 'Base piatta della bocca')

    def _start_platform(self, b, f, L):
        # hemispherical entry basin closing the channel behind the start
        xb = -16.
        b.revolve('add', (xb, 0, 0), (0, 0, 1), (0, 1, 0), half_wall_profile(), 180, 'Vasca di partenza')
        # deck around the basin, with a hole inside the wall (mid thickness)
        top, th = V_WALL, 4.
        deck = cq.Workplane('XY').workplane(offset=top - th).center(-14, 0).rect(110, 104).extrude(th)
        deck = deck.edges('|Z').fillet(10)
        hole = (cq.Workplane('XY').workplane(offset=top - th - 1).center(xb, 0).circle(RI + T / 2).extrude(th + 2)
                .union(cq.Workplane('XY').workplane(offset=top - th - 1).center((xb + 45) / 2, 0).rect(45 - xb, 2 * (RI + T / 2)).extrude(th + 2)))
        b.solid('add', deck.cut(hole).val(), 'Piattaforma')
        # gussets under the deck, carried by the basin
        for sy in (-1, 1):
            b.prism('add', (0, sy * 38 + 1.5, 0), (0, -1, 0), (1, 0, 0),
                    [(-60, top - th + .5), (30, top - th + .5), (-10, top - 20), (-55, top - 20)], 3., 'Mensola piattaforma')
        # railings: posts + rails
        post_h, d = 26., 3.2
        pts = [(-62, -45), (-62, -16), (-62, 16), (-62, 45), (-30, -45), (0, -45), (30, -45), (-30, 45), (0, 45), (30, 45)]
        for x, y in pts:
            b.zcyl('add', x, y, top - 1., d, post_h + 1., 'Paletto')
            b.sphere('add', (x, y, top + post_h), d + 1.6, 'Pomello')
        rails = [((-62, -45), (-62, -16)), ((-62, 16), (-62, 45)), ((-62, -45), (30, -45)), ((-62, 45), (30, 45))]
        for (x0, y0), (x1, y1) in rails:
            for zz in (top + post_h, top + post_h / 2):
                ln = math.hypot(x1 - x0, y1 - y0)
                b.cylinder('add', (x0, y0, zz), (x1 - x0, y1 - y0, 0), 2.4, ln, 'Corrimano')
        # start bar across the channel
        for y in (-40, 40):
            b.zcyl('add', 14, y, top - 1., 4., 31., 'Montante barra')
            b.sphere('add', (14, y, top + 30.), 5.6, 'Pomello barra')
        b.cylinder('add', (14, -40, top + 26.), (0, 1, 0), 3.6, 80., 'Barra di partenza')
        # stair going down behind the deck (one height step)
        n, rise, tread, w = 4, STEP / 4, 9., 28.
        x_edge = -69.
        for k in range(n):
            ztop = top - rise * (k + 1)
            b.box('add', x_edge - tread * (k + .5) + 1.5, 0, ztop - 3., tread + 3., w + 1.6, 3., 'Gradino')
        for sy in (-1, 1):
            y0 = sy * (w / 2 + 1.2)
            pts2 = [(x_edge + 2, top), (x_edge + 2, top - 8), (x_edge - tread * n, top - STEP - 3), (x_edge - tread * n, top - STEP + 4)]
            b.prism('add', (0, y0 + 1.2, 0), (0, -1, 0), (1, 0, 0), pts2, 2.4, 'Cosciale scala')
            # stair handrail posts
            for xx, zz in ((x_edge - 2, top), (x_edge - tread * n + 3, top - STEP)):
                b.zcyl('add', xx, y0 + sy * .2, zz - 3, 2.6, 25., 'Paletto scala')
            b.cylinder('add', (x_edge - 2, y0 + sy * .2, top + 21), (-tread * n + 5, 0, -STEP), 2.2,
                       math.hypot(tread * n - 5, STEP), 'Corrimano scala')

    def _pool(self, b, L):
        """Stadium splash pool beyond the run-out; floor flush with the seat underside."""
        x0, length, width, wall, h = L + SEAT_L + 2., 170., 132., 3., 26.
        r = 50.
        cx = x0 + length / 2
        outer = cq.Workplane('XY').center(cx, 0).rect(length, width).extrude(h).edges('|Z').fillet(r)
        inner = cq.Workplane('XY').workplane(offset=2.4).center(cx, 0).rect(length - 2 * wall, width - 2 * wall).extrude(h).edges('|Z').fillet(r - wall)
        channel = cq.Workplane('YZ').workplane(offset=x0 - 2).placeSketch(
            cq.Sketch().polygon([(-(RI + T / 2), VC), (RI + T / 2, VC), (RI + T / 2, h + 5), (-(RI + T / 2), h + 5)])).extrude(wall + 4)
        channel = channel.union(cq.Workplane('YZ').workplane(offset=x0 - 2).center(0, VC).circle(RI + T / 2).extrude(wall + 4))
        pool = outer.cut(inner).edges('>Z').fillet(wall / 2 - .05).cut(channel)
        b.solid('add', pool.val(), 'Piscina')
        # ladder over the far wall
        xl = x0 + length - wall / 2
        for y in (-12, 12):
            b.revolve('add', (xl, y, h + 2.), (0, 1, 0), (1, 0, 0), circle(1.4, 9., 0), 180, 'Scaletta corrimano')
            b.zcyl('add', xl + 9., y, 0., 2.8, h + 2. + EPS, 'Scaletta montante est.')
            b.zcyl('add', xl - 9., y, 2.4 - .5, 2.8, h + .5, 'Scaletta montante int.')
        for zz in (8., 15., 22.):
            b.cylinder('add', (xl - 9., -12, zz), (0, 1, 0), 2.2, 24., 'Piolo')

    def _basin(self, b, L):
        """Small round landing basin (revolved, exact) beyond the run-out."""
        R, wall, h = 62., 3., 24.
        cx = L + SEAT_L + 2. + R
        o = Outline((0, 0))
        o.line(R - 2, 0).arc_to(R, 2, (R - 2, 2)).line(R, h).arc_to(R - wall, h, (R - wall / 2, h))
        o.line(R - wall, 2.4).line(0, 2.4)
        basin = cq.Solid.revolve(cq.Face.makeFromWires(o.profile().wire(cq.Plane(origin=(cx, 0, 0), xDir=(1, 0, 0), normal=(0, -1, 0)))), 360, cq.Vector(cx, 0, 0), cq.Vector(cx, 0, 1))
        cut = cq.Workplane('YZ').workplane(offset=cx - R - 2).center(0, VC).circle(RI + T / 2).extrude(wall + 6).union(
            cq.Workplane('YZ').workplane(offset=cx - R - 2).center(0, (VC + h + 6) / 2).rect(2 * (RI + T / 2), h + 6 - VC).extrude(wall + 6))
        b.solid('add', cq.Workplane().add(basin).cut(cut).val(), 'Vasca')
        rim = cq.Wire.assembleEdges([cq.Edge.makeCircle(R - wall / 2, cq.Vector(cx, 0, h), cq.Vector(0, 0, 1))])
        b.revolve('add', (cx, 0, h), (0, 0, 1), (1, 0, 0), circle(2.2, R - wall / 2, 0), 360, 'Bordo vasca')

    # -- vehicles ----------------------------------------------------------
    def build_vehicle(self, lead, modules, clearance, options, fits=None):
        return build_train(lead, modules, clearance, options, fits)


def _rounded_rect_wire(cx, cy, lx, ly, r, z):
    a, c = lx / 2 - r, ly / 2 - r
    pts = []
    edges = []
    def v(x, y):
        return cq.Vector(cx + x, cy + y, z)
    corners = [(a, c, 0), (-a, c, 90), (-a, -c, 180), (a, -c, 270)]
    # start mid right side, go CCW
    seq = []
    seq.append(cq.Edge.makeLine(v(lx / 2, 0), v(lx / 2, c)))
    for i, (px, py, ang) in enumerate(corners):
        a0, a1 = math.radians(ang), math.radians(ang + 90)
        am = (a0 + a1) / 2
        seq.append(cq.Edge.makeThreePointArc(v(px + r * math.cos(a0), py + r * math.sin(a0)), v(px + r * math.cos(am), py + r * math.sin(am)), v(px + r * math.cos(a1), py + r * math.sin(a1))))
        nx, ny, _ = corners[(i + 1) % 4]
        e0 = (px + r * math.cos(a1), py + r * math.sin(a1))
        a2 = math.radians(ang + 90)
        e1 = (nx + r * math.cos(a2), ny + r * math.sin(a2))
        if i < 3:
            seq.append(cq.Edge.makeLine(v(*e0), v(*e1)))
    seq.append(cq.Edge.makeLine(v(lx / 2, -c), v(lx / 2, 0)))
    return cq.Wire.assembleEdges(seq)


# --- catalogue ----------------------------------------------------------------
def _catalogue():
    G0, G1, G2, G3, G4, G5 = 'Partenza e arrivo', 'Discese', 'Curve', 'Elica', 'Speciali', 'Adattatori'
    out = [
        P('start_tower', 'Partenza con scaletta', G0,
          'Piattaforma di partenza con vasca d’ingresso arrotondata, ringhiere, barra di lancio e scaletta. Va in cima alla torre.',
          dict(length=150), ('none', 'male'), kind='start', color=ORANGE),
        P('splash_pool', 'Piscina d’arrivo', G0,
          'Tratto di frenata in piano che finisce in una grande piscina con bordo arrotondato e scaletta. Appoggiala a terra (quota 0).',
          dict(length=100), ('female', 'none'), kind='pool', color=CYAN),
        P('landing_basin', 'Vasca d’arrivo piccola', G0,
          'Tratto di frenata e vasca rotonda compatta: arrivo per scivoli corti.',
          dict(length=80), ('female', 'none'), kind='basin', color=CYAN),
        P('straight_s', 'Rettilineo corto', G1, 'Tratto in piano di 80 mm.', dict(length=80)),
        P('straight_m', 'Rettilineo', G1, 'Tratto in piano di 160 mm.', dict(length=160)),
        P('drop_1', 'Discesa dolce (−1 piano)', G1, 'Scende di 30 mm in 280 mm: raccordi morbidi, il gommone resta appoggiato anche se arriva veloce.', dict(length=280, rise=-30)),
        P('drop_2', 'Discesa (−2 piani)', G1, 'Scende di 60 mm in 400 mm con raccordi morbidi.', dict(length=400, rise=-60)),
        P('drop_2_steep', 'Picchiata corta (−2 piani)', G1, 'Scende di 60 mm in soli 220 mm: tratto veloce, da mettere subito dopo la partenza (a velocità alta il gommone salta).', dict(length=220, rise=-60, ease=.4), color=ORANGE),
        P('drop_4', 'Discesa ripida (−4 piani)', G1, 'Scende di 120 mm in 480 mm con pendenza costante al centro.', dict(length=480, rise=-120, ease=.4), color=ORANGE),
        P('wave_drop', 'Discesa a onda (−2 piani)', G1,
          'Discesa lunga con una gobba morbida a metà: il gommone rallenta e riparte, senza staccarsi.',
          dict(length=400, rise=-60, wave=10), color=PINK),
        P('curve_45_l', 'Curva 45° sinistra', G2, 'Curva sopraelevata, raggio 300 mm, scende di 30 mm.', dict(turn=45, radius=300, rise=-30, bank=20)),
        P('curve_45_r', 'Curva 45° destra', G2, 'Curva sopraelevata, raggio 300 mm, scende di 30 mm.', dict(turn=-45, radius=300, rise=-30, bank=-20)),
        P('curve_90_l', 'Curva 90° sinistra', G2, 'Curva molto sopraelevata, raggio 160 mm, scende di 30 mm.', dict(turn=90, radius=160, rise=-30, bank=35), color=ORANGE),
        P('curve_90_r', 'Curva 90° destra', G2, 'Curva molto sopraelevata, raggio 160 mm, scende di 30 mm.', dict(turn=-90, radius=160, rise=-30, bank=-35), color=ORANGE),
        P('curve_180_l', 'Tornante 180° sinistra', G2, 'Inversione di marcia sopraelevata, raggio 150 mm, scende di 60 mm.', dict(turn=180, radius=150, rise=-60, bank=40)),
        P('curve_180_r', 'Tornante 180° destra', G2, 'Inversione di marcia sopraelevata, raggio 150 mm, scende di 60 mm.', dict(turn=-180, radius=150, rise=-60, bank=-40)),
        P('s_curve_l', 'Curva a S verso sinistra', G2, 'Spostamento laterale di 70 mm in 360 mm scendendo di 30 mm.', dict(length=360, offset=70, rise=-30)),
        P('s_curve_r', 'Curva a S verso destra', G2, 'Spostamento laterale di 70 mm in 360 mm scendendo di 30 mm.', dict(length=360, offset=-70, rise=-30)),
        P('bowl_180', 'Catino 180° (parete inclinata)', G2,
          'Curva larga fortemente inclinata (55°), come la parete di un catino: il gommone sale sul bordo.',
          dict(turn=180, radius=220, rise=-30, bank=55), color=PINK),
        P('helix_2_l', 'Elica 360° (−2 piani)', G3,
          'Giro completo a sinistra scendendo di 60 mm; l’uscita è spostata di 90 mm verso l’esterno per lasciare posto alla torre.',
          dict(turn=360, radius=150, rise=-60, offset=-90, bank=25), color=BLUE),
        P('helix_3_l', 'Elica 360° (−3 piani)', G3, 'Giro completo a sinistra scendendo di 90 mm.', dict(turn=360, radius=150, rise=-90, offset=-90, bank=25), color=BLUE),
        P('helix_2_r', 'Elica 360° destra (−2 piani)', G3, 'Giro completo a destra scendendo di 60 mm.', dict(turn=-360, radius=150, rise=-60, offset=90, bank=-25), color=BLUE),
        P('tube_straight', 'Tubo dritto', G4, 'Tratto chiuso in piano di 160 mm.', dict(length=160), style='tube'),
        P('tube_drop', 'Tubo in discesa (−1 piano)', G4, 'Tubo chiuso che scende di 30 mm in 260 mm.', dict(length=260, rise=-30), style='tube'),
        P('tube_curve_90', 'Tubo curvo 90°', G4, 'Tubo chiuso, curva a sinistra di raggio 160 mm, scende di 30 mm.', dict(turn=90, radius=160, rise=-30), style='tube'),
        P('tube_curve_90_r', 'Tubo curvo 90° destra', G4, 'Tubo chiuso, curva a destra di raggio 160 mm, scende di 30 mm.', dict(turn=-90, radius=160, rise=-30), style='tube'),
        P('tube_helix', 'Elica in tubo (−3 piani)', G4, 'Tubo chiuso a spirale: un giro completo scendendo di 90 mm.', dict(turn=360, radius=150, rise=-90, offset=-90), style='tube'),
        P('open_to_tube', 'Raccordo canale → tubo', G5, 'Il canale aperto entra nel tubo attraverso una bocca svasata.', dict(length=140), style_start='open', style_end='tube', color=BLUE),
        P('tube_to_open', 'Raccordo tubo → canale', G5, 'Uscita dal tubo nel canale aperto.', dict(length=140), style_start='tube', style_end='open', color=BLUE),
        P('adapter_mm', 'Adattatore maschio-maschio', G5, 'Due linguette: inverte il verso dei giunti (usalo solo in piano).', dict(length=70), ('male', 'male')),
        P('adapter_ff', 'Adattatore femmina-femmina', G5, 'Due sedi: inverte il verso dei giunti (usalo solo in piano).', dict(length=70), ('female', 'female')),
    ]
    return out


_PIECES = _catalogue()
FAMILY = WaterslideFamily()
