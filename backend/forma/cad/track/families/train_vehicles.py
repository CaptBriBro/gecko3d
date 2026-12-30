"""Toy train vehicles: locomotives and wagons that run on the train family track.

Running gear (shared by every vehicle, so any wagon couples to any locomotive):

    wheels      exact revolved profile: tread rolls on the rail bead (z = 13.5 above
                the deck underside), 1.6 mm flange inboard runs in the groove;
                small wheels tread r = 7 (axle at z = 20.5), steam drivers r = 10
                (axle at z = 23.5), middle drivers flangeless (blind) for curves.
                Bore = axle diameter: press fit on the printed axle.
    axles       separate 4 mm pins, turning in the chassis frames with clearance.
    couplers    drawbar: every coupled end has a tongue (z 21.5-24.5) with a collar
                and a vertical pin 5.5 mm beyond the buffer beam; a separate 19 mm
                drawbar (eye on the wagon's front pin, 5 mm slot on the pin of the
                vehicle ahead) joins two vehicles. The bar turns freely on both pins
                (the lateral offset of the pins at straight / curve transitions is
                taken by the bar), its 4.6 mm holes on the 3.6 mm pins tilt by
                ~18 deg at each end (ramps), the slot lets it lengthen by 5 mm (its
                end then enters a window in the buffer beam).
                Buffer beams stay 30 mm apart (they clear up to ~80 deg of yaw). Option ``coupler='magnete'``: each pin
                carries a pivoting arm (2.5 mm slotted eye) ending in a pocket for a 6 x 3 mm
                disc magnet (glue front N / rear S); the two arms meet face to face midway.

Local frame: origin on the track centreline at deck-underside level, heading +X;
the lead vehicle is centred on x = 0, modules follow toward -X.
"""
import copy
from math import cos, degrees, sin, radians, sqrt

import cadquery as cq

from ..builder import Body, Outline, rounded_rect, rounded_polygon, circle, as_profile, EPS, place
from ...model import create
from .train import RAIL_TOP
from ....domain.fits import resolve

AXLE_D = 4.
W_IN, W_FL, W_OUT = 11.7, 13.3, 17.7          # wheel inner face, flange/tread limit, outer face
HUB_IN = 11.0
SMALL_R, SMALL_FR = 7., 9.2
BIG_R, BIG_FR = 10., 12.2
BLIND_RELIEF = .6                             # blind (flangeless) drivers: tread 0.6 mm smaller, they ride
                                              # just above the bead and never lift the rigid frame on sags
PIN_REACH = 15.                               # coupling point (drawbar middle) beyond each buffer beam
PIN_INSET = 5.5                               # coupler pin beyond the buffer beam
PIN_D = 3.6
TONGUE = (21.5, 24.5)                         # coupler tongue (pin base)
COLLAR_D, COLLAR_H = 5.6, 1.2                 # collar the drawbar rests on
BAR_T, BAR_W = 3., 8.                         # drawbar thickness / width
BAR_Z = (TONGUE[1] + COLLAR_H, TONGUE[1] + COLLAR_H + BAR_T)
BAR_LEN = 2 * (PIN_REACH - PIN_INSET)         # pin-to-pin length of a drawbar (19 mm)
BAR_HOLE = PIN_D + 1.                         # 0.5 mm radial play: ~18 deg tilt on a 3 mm bar
BAR_SLOT = 5.                                 # slot at the bar end on the vehicle ahead: the bar may lengthen by 5 mm
NOTCH = (24.6, 30., 8.5, 5.)                  # window through the 4 mm buffer beam for the slotted bar end: z0, z1, half width, depth
PIN_H = COLLAR_H + BAR_T + 2.3                # pin height above the tongue
MAGNET_D, MAGNET_H = 6.2, 3.2
MAGNET_Z = (22., 30.5)                        # magnet head of the pivoting arm

BLACK = '#2b2b2f'
DARK = '#3b3f45'
STEEL = '#9aa1a8'
SILVER = '#c6cacf'
WHEEL_RED = '#b23a2c'


# --- raw solids -------------------------------------------------------------------
def prism(origin, normal, x_dir, profile, height):
    plane = cq.Plane(origin=tuple(map(float, origin)), xDir=tuple(map(float, x_dir)), normal=tuple(map(float, normal)))
    face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
    return cq.Solid.extrudeLinear(face, cq.Vector(*map(float, normal)) * float(height))


def px(profile_yz, x0, x1):
    return prism((x0, 0, 0), (1, 0, 0), (0, 1, 0), profile_yz, x1 - x0)


def py(profile_xz, y0, y1):
    return prism((0, y1, 0), (0, -1, 0), (1, 0, 0), profile_xz, y1 - y0)


def pz(profile_xy, z0, z1):
    return prism((0, 0, z0), (0, 0, 1), (1, 0, 0), profile_xy, z1 - z0)


def inter(*shapes):
    s = shapes[0]
    for o in shapes[1:]:
        s = s.intersect(o)
    solids = s.Solids()
    return solids[0] if len(solids) == 1 else s


def arch_section(half, z0, z_side, z_top):
    """(y, z) section: vertical sides to z_side, exact roof arc up to z_top."""
    R = (half * half + (z_top - z_side) ** 2) / (2 * (z_top - z_side))
    zc = z_top - R
    o = Outline((-half, z0)).line(half, z0).line(half, z_side)
    o.arc_to(-half, z_side, (0, zc))
    return o.profile(), zc, R


def arc_band(half, zc, r_in, r_out):
    """Roof shell section: band between two concentric arcs, ends at y = +-half."""
    zi, zo = zc + sqrt(r_in ** 2 - half ** 2), zc + sqrt(r_out ** 2 - half ** 2)
    o = Outline((half, zi)).line(half, zo)
    o.arc_to(-half, zo, (0, zc)).line(-half, zi)
    o.arc_to(half, zi, (0, zc), cw=True)
    return o.profile()


def dome(b: Body, x, y, z0, r, h, label, lip=0.):
    """Revolved dome: cylinder from z0 up to z0+h-r, exact quarter-circle cap."""
    o = Outline((0, z0)).line(r + lip, z0)
    if lip:
        o.line(r + lip, z0 + .8).line(r, z0 + 1.6)
    o.line(r, z0 + h - r).arc_to(0, z0 + h, (0, z0 + h - r))
    b.revolve('add', (x, y, 0), (0, 0, 1), (1, 0, 0), o.profile(), label=label)


# --- running gear -------------------------------------------------------------------
def wheel(tr, fr, flange=True, spokes=False, crank=None, color=WHEEL_RED, clearance=.25, press=0.):
    """Left wheel (y > 0) at the origin, axis Y. Place it at the axle; yaw 180 = right wheel.

    ``press``: press fit of the bore on the axle (legacy 0: bore = axle diameter)."""
    b = Body('Ruota a bordino' if flange else 'Ruota motrice senza bordino', color, 'wheel')
    br = AXLE_D / 2 + press
    dd = 1.6 if tr >= 9 else .8
    pts = [((br, HUB_IN), 0), ((3.6, HUB_IN), .35), ((3.6, W_IN), .3)]
    if flange:
        pts += [((fr, W_IN), .4), ((fr, W_IN + .8), .5), ((tr, W_FL + .6), .8)]
    else:
        pts += [((tr, W_IN), .5)]
    pts += [((tr, W_OUT), .6), ((tr - 1.2, W_OUT), .3), ((tr - 1.6, W_OUT - dd), .4),
            ((4.4, W_OUT - dd), .4), ((4.0, W_OUT), .2), ((br, W_OUT), 0)]
    prof = rounded_polygon([p for p, _ in pts], [r for _, r in pts])
    b.revolve('add', (0, 0, 0), (0, 1, 0), (1, 0, 0), prof, label='Ruota')
    if crank is not None:
        a = radians(crank)
        cx, cz = 5.5 * cos(a), 5.5 * sin(a)
        b.cylinder('add', (cx, W_OUT - dd - .4, cz), (0, 1, 0), 6.2, dd + .4, 'Mozzo manovella')
        b.cylinder('add', (cx, W_OUT - .4, cz), (0, 1, 0), 3., 2.9, 'Perno di biella')
    if spokes:
        n, r0, r1 = 12, 4.7, tr - 2.3
        half = radians(9.5)
        for k in range(n):
            c = (k + .5) * 360 / n
            if crank is not None:
                d = abs((c - crank + 180) % 360 - 180)
                if d < 28 or d > 140:      # crank boss and counterweight stay solid
                    continue
            ca = radians(c)
            a0, a1 = ca - half, ca + half
            # plane normal +Y, x_dir +X: local (x, -z)
            P = lambda r, a: (r * cos(a), -r * sin(a))
            o = Outline(P(r0, a0)).line(*P(r1, a0))
            o.arc_to(*P(r1, a1), (0, 0), cw=True).line(*P(r0, a1))
            o.arc_to(*P(r0, a0), (0, 0))
            b.prism('cut', (0, HUB_IN - 1, 0), (0, 1, 0), (1, 0, 0), o.profile(), W_OUT - HUB_IN + 4, f'Razza {k + 1}')
    return b


def axle():
    b = Body('Asse', STEEL, 'axle')
    r = AXLE_D / 2
    prof = [(0, -W_OUT), (r - .4, -W_OUT), (r, -W_OUT + .4), (r, W_OUT - .4), (r - .4, W_OUT), (0, W_OUT)]
    b.revolve('add', (0, 0, 0), (0, 1, 0), (1, 0, 0), prof, label='Asse')
    return b


def rod(pins, y0, y1, clearance):
    """Coupling rod over crank pins [(x, z), ...] between y0 and y1."""
    b = Body('Biella di accoppiamento', SILVER, 'rod')
    (xa, z), xb = pins[0], pins[-1][0]
    b.solid('add', py(rounded_rect(xa, z - 1.9, xb, z + 1.9, 1.89), y0, y1), 'Biella')
    for x, zz in pins:
        b.solid('add', py(circle(3.1, x, zz), y0, y1), 'Occhio biella')
        b.solid('cut', py(circle(1.5 + clearance, x, zz), y0 - 1, y1 + 1), 'Foro biella')
    return b


# --- chassis ------------------------------------------------------------------------
class Chassis:
    """Floor, inner frames with axle bearings, buffer beams, buffers and couplers."""

    def __init__(self, name, x0, x1, axles, axle_z, floor=(30.5, 34.), half=17., color=BLACK, clearance=.25, press=0.,
                 front='pin', rear='pin', front_buffers=True, coupler='perno', beam_bottom=TONGUE[0]):
        self.b = Body(name, color, 'vehicle_chassis')
        self.x0, self.x1, self.axles, self.axle_z = x0, x1, axles, axle_z
        self.floor, self.half, self.c, self.press = floor, half, clearance, press   # loose axle bores, press wheels
        b = self.b
        f0, f1 = floor
        b.solid('add', pz(rounded_rect(x0, -half, x1, half, 3.), f0, f1), 'Pianale')
        xa, xb = min(axles) - 11, max(axles) + 11
        fz0 = axle_z - 5.
        for s in (1, -1):
            lo, hi = sorted((s * 6.8, s * 10.4))
            b.solid('add', py(rounded_polygon([(xa, fz0), (xb, fz0), (xb, f0 + .6), (xa, f0 + .6)], [4., 4., 0, 0]), lo, hi), 'Longherone')
        for x in axles:
            b.cylinder('cut', (x, -11, axle_z), (0, 1, 0), AXLE_D + 2 * clearance, 22, 'Sede asse')
        beams = [(x1, 1, front, front_buffers), (x0, -1, rear, True)]
        for xe, sg, cpl, buf in beams:
            lo, hi = sorted((xe, xe - sg * 4))
            b.solid('add', px(rounded_rect(-half, beam_bottom, half, f1, 1.5), lo, hi), 'Trave respingenti')
            if buf:
                for y in (-12., 12.):
                    b.revolve('add', (xe - sg * EPS, y, 27.5), (sg, 0, 0), (0, 0, 1),
                              rounded_polygon([(0, -1), (1.8, -1), (1.8, 2.2), (3.4, 2.5), (3.4, 4.), (0, 4.)], [0, 0, .3, .5, .7, 0]),
                              label='Respingente')
            if cpl:
                self.coupler(xe, sg, cpl, coupler)

    def coupler(self, xe, sg, kind, style):
        """Tongue, collar and vertical pin; the drawbar / magnet arm is a separate part."""
        b = self.b
        xp = xe + sg * PIN_INSET
        z0, z1 = TONGUE
        lo, hi = sorted((xe - sg * 4, xp + sg * 4))
        b.solid('add', pz(rounded_rect(lo, -4, hi, 4, 3.99), z0, z1), 'Timone gancio')
        n0, n1, nh, nd = NOTCH
        lo, hi = sorted((xe - sg * nd, xe + sg))
        b.solid('cut', px(rounded_rect(-nh, n0, nh, n1, 1.2), lo, hi), 'Incavo barra')
        b.zcyl('add', xp, 0, z1 - EPS, COLLAR_D, COLLAR_H + EPS, 'Collare perno')
        b.revolve('add', (xp, 0, z1 - EPS), (0, 0, 1), (1, 0, 0),
                  rounded_polygon([(0, 0), (PIN_D / 2, 0), (PIN_D / 2, PIN_H), (0, PIN_H)], [0, 0, .9, 0]), label='Perno gancio')

    def pegs(self, pts, h=3.):
        for x, y in pts:
            self.b.zcyl('add', x, y, self.floor[1] - EPS, 4., h + EPS, 'Perno di centraggio')

    def bogie_frames(self, z_bottom=16.):
        """Decorative bogie side frames outside the wheels, hung from the floor edge."""
        b = self.b
        az = self.axle_z
        for x in self.axles:
            for s in (1, -1):
                lo, hi = sorted((s * 18.0, s * 19.6))
                prof = rounded_polygon([(x - 17, az + 3), (x - 11, z_bottom), (x + 11, z_bottom), (x + 17, az + 3), (x + 17, 31.2), (x - 17, 31.2)],
                                       [2., 3., 3., 2., 0, 0])
                b.solid('add', py(prof, lo, hi), 'Fiancata carrello')
                lo2, hi2 = sorted((s * 16.6, s * 18.4))
                b.solid('add', py(rounded_rect(x - 17, 29., x + 17, 31.2, 0), lo2, hi2), 'Attacco carrello')
                b.cylinder('add', (x, s * 19.3, az), (0, s, 0), 8., 1.0, 'Boccola')
                b.cylinder('add', (x, s * 19.9, az), (0, s, 0), 5., .4, 'Coperchio boccola')
                for dx in (-8.5, 8.5):
                    b.solid('cut', py(rounded_rect(x + dx - 2.6, az + 1.5, x + dx + 2.6, 28.5, 1.2), lo - 1, hi + 1), 'Finestra molla')
                    b.solid('add', py(rounded_rect(x + dx - 1.4, az + 1.5, x + dx + 1.4, 28.5, .6), (lo + hi) / 2 - .5, (lo + hi) / 2 + .5), 'Molla')

    def wheelsets(self, out, tr, fr, color=WHEEL_RED, flangeless=(), spokes=False, cranks=None):
        """Append wheel and axle parts; returns crank pin world positions per side."""
        z = self.axle_z
        cache = {}
        for i, x in enumerate(self.axles):
            fl = i not in flangeless
            for side, yaw in ((1, 0.), (-1, 180.)):
                crank = None
                if cranks is not None:
                    crank = cranks[0] if side > 0 else 180 - cranks[1]
                key = (fl, crank)
                if key not in cache:
                    t = tr if fl else tr - BLIND_RELIEF
                    cache[key] = wheel(t, fr if fl else t, fl, spokes, crank, color, self.c, self.press).part()
                out.append(_clone(cache[key], x, 0, z, yaw))
            out.append(_clone(_AXLE(), x, 0, z))
        return out

    def part(self):
        return self.b.part()


_axle_cache = []


def _AXLE():
    if not _axle_cache:
        _axle_cache.append(axle().part())
    return _axle_cache[0]


def _clone(part, x=0., y=0., z=0., yaw=0.):
    q = copy.deepcopy({k: v for k, v in part.items() if k != '_shape'})
    q['id'] = create('track_part')['id']
    q['_shape'] = part['_shape']
    return place(q, x, y, z, yaw)


def _sockets(b: Body, pts, z, c):
    """Sockets of the body centring pegs (``c`` = stacking fit)."""
    for x, y in pts:
        b.zcyl('cut', x, y, z - EPS, 4. + 2 * c, 3. + c + EPS, 'Sede centraggio')


# --- vehicles -----------------------------------------------------------------------
def steam(f, coupler):
    """Tank engine: chassis with smokebox and cylinders, green body, 3 coupled axles."""
    axles = (-26., 0., 26.)
    az = RAIL_TOP + BIG_R
    board0, board1 = 36.5, 39.
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio locomotiva a vapore', -52., 52., axles, az, floor=(board0, board1), half=18., clearance=f.get('loose'), press=f.get('press', legacy=0.),
                 front=None, rear='pin', coupler=coupler)
    b = ch.b
    # cylinders + saddle
    for s in (1, -1):
        b.revolve('add', (39., s * 14.5, 27.5), (1, 0, 0), (0, 0, 1),
                  rounded_polygon([(0, 0), (5.5, 0), (5.5, 12.5), (0, 12.5)], [0, .9, .9, 0]), label='Cilindro')
        b.revolve('add', (38.2, s * 14.5, 27.5), (1, 0, 0), (0, 0, 1),
                  rounded_polygon([(0, 0), (4.6, 0), (4.6, 14.4), (0, 14.4)], [0, .5, .5, 0]), label='Coperchio cilindro')
    b.solid('add', px(rounded_rect(-14, 24., 14, board0 + .6, 2.), 39.5, 50.5), 'Sella')
    # smokebox, door and chimney
    b.cylinder('add', (36., 0, 49.), (1, 0, 0), 25., 13., 'Camera a fumo')
    b.revolve('add', (49. - EPS, 0, 49.), (1, 0, 0), (0, 0, 1), rounded_polygon([(0, 0), (11., 0), (11., .9), (0, 2.4)], [0, 0, .7, 0]), label='Portello')
    b.cylinder('add', (50.5, 0, 49.), (1, 0, 0), 2.4, 2.5, 'Maniglia portello')
    b.revolve('add', (42.5, 0, 0), (0, 0, 1), (1, 0, 0),
              rounded_polygon([(0, 56.), (4.4, 56.), (4.4, 62.3), (3.5, 64.), (3.5, 68.6), (4.7, 70.), (4.7, 71.5), (0, 71.5)],
                              [0, 0, 1.4, 1., 1., .5, .4, 0]), label='Fumaiolo')
    b.zcyl('cut', 42.5, 0, 67.5, 4.6, 5, 'Bocca fumaiolo')
    # pilot (cowcatcher) with slots
    b.solid('add', py(rounded_polygon([(48.5, 18.5), (54.2, 18.5), (51.5, 27.), (48.5, 27.)], [.6, .8, .8, 0]), -13, 13), 'Cacciapietre')
    for y in (-9, -4.5, 0, 4.5, 9):
        b.solid('cut', px(rounded_rect(y - .8, 20., y + .8, 24.5, .79), 50., 57.), 'Feritoia cacciapietre')
    b.solid('add', py(rounded_rect(48.5, board0 - .5, 54., board1, 1.), -13, 13), 'Pedana anteriore')
    for y in (-11., 11.):   # lamps
        b.revolve('add', (52., y, board1 - EPS), (0, 0, 1), (1, 0, 0), rounded_polygon([(0, 0), (2.4, 0), (2.4, 4.), (0, 5.)], [0, .3, 1., 0]), label='Fanale')
    # steps under the cab
    for s in (1, -1):
        lo, hi = sorted((s * 16., s * 19.))
        b.solid('add', py(rounded_rect(-44., 27., -38., board0 + .6, .8), lo, hi), 'Predellino')
    pegs = [(0., 12.5), (0., -12.5), (-46., 0.)]
    ch.pegs(pegs)

    g = Body('Caldaia e cabina', '#2f7d4c', 'vehicle_body')
    zb = 49.
    g.cylinder('add', (-14.5, 0, zb), (1, 0, 0), 22., 35.8 + 14.5, 'Caldaia')
    for x in (2., 18., 33.):
        g.cylinder('add', (x - .7, 0, zb), (1, 0, 0), 22.9, 1.4, 'Fascia caldaia')
    for s in (1, -1):
        lo, hi = sorted((s * 7., s * 17.5))
        prof = rounded_polygon([(lo, board1), (hi, board1), (hi, 55.), (lo, 55.)], [0, 0, 3. if s > 0 else 1., 1. if s > 0 else 3.])
        g.solid('add', px(prof, -14.5, 24.), 'Cassa acqua')
    dome(g, 9., 0, 56., 5., 10.5, 'Duomo vapore')
    dome(g, -4., 0, 56., 3.8, 8., 'Duomo sabbiera')
    g.revolve('add', (-11., 0, 0), (0, 0, 1), (1, 0, 0), rounded_polygon([(0, 56), (1.6, 56), (1.6, 63.5), (0, 64.5)], [0, 0, .6, 0]), label='Fischietto')
    # cab: hollow box under an exact arc roof
    sec, zc, R = arch_section(18., board1, 63., 68.)
    outer = inter(pz(rounded_rect(-41.5, -18., -14., 18., 2.), board1, 80.), px(sec, -42., -13.))
    sec_i, _, _ = arch_section(16., board1 - 1, 63., 66.)
    inner = inter(pz(rounded_rect(-39.5, -16., -16., 16., 1.), board1 - 1, 80.), px(sec_i, -40., -15.))
    g.solid('add', outer, 'Cabina')
    g.solid('cut', inner, 'Interno cabina')
    g.solid('add', px(arc_band(19.6, zc, R - .6, R + 1.6), -43.5, -12.5), 'Tetto cabina')
    for s in (1, -1):
        g.solid('cut', px(circle(3.6, s * 10., 58.), -18., -12.), 'Finestrino frontale')
        g.solid('cut', py(rounded_rect(-37.5, 46., -19., 59.5, 3.5), -20., 20.), 'Apertura cabina')
    g.solid('cut', px(rounded_rect(-11, 56.8, 11, 61.5, 2.), -43., -39.), 'Finestrino posteriore')
    # coal bunker
    g.solid('add', pz(rounded_rect(-52., -16.5, -40.5, 16.5, 2.5), board1, 56.), 'Carbonaia')
    g.solid('cut', pz(rounded_rect(-50.5, -15., -42., 15., 1.5), 53.5, 57.), 'Vano carbone')
    g.box('cut', 0, 0, 20., 200., 80., board1 - 20., 'Piano di appoggio')
    _sockets(g, pegs, board1, c)

    parts = [ch.part(), g.part()]
    ch.wheelsets(parts, BIG_R, BIG_FR, flangeless=(1,), spokes=True, cranks=(0., 90.))
    pins_l = [(x + 5.5, az) for x in axles]
    pins_r = [(x, az + 5.5) for x in axles]
    parts.append(rod(pins_l, W_OUT + .25, W_OUT + 2.05, f.get('loose')).part())
    parts.append(rod(pins_r, -(W_OUT + 2.05), -(W_OUT + .25), f.get('loose')).part())
    return parts, 52., -52.


def diesel(f, coupler):
    axles = (-36., 36.)          # long wheelbase: short overhangs on R 180 curves (bridge portals, drawbar)
    az = RAIL_TOP + SMALL_R
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio locomotiva diesel', -62., 62., axles, az, clearance=f.get('loose'), press=f.get('press', legacy=0.), front=None, rear='pin', coupler=coupler, color=DARK)
    ch.bogie_frames()
    b = ch.b
    b.solid('add', px(rounded_rect(-12., 19.5, 12., 31., 4.), -14., 14.), 'Serbatoio')
    for x in (-8., 0., 8.):
        b.solid('add', px(rounded_rect(-12.6, 22., 12.6, 23.4, .6), x - .8, x + .8), 'Fascia serbatoio')
    for s in (1, -1):   # walkway steps
        lo, hi = sorted((s * 15.5, s * 18.6))
        for x in (-56., 56.):
            b.solid('add', py(rounded_rect(x - 3.5, 23., x + 3.5, 31., .8), lo, hi), 'Predellino')
    pegs = [(-40., 0.), (0., 0.), (55., 0.)]
    ch.pegs(pegs)

    g = Body('Cassa locomotiva diesel', '#e3a82b', 'vehicle_body')
    f1 = 34.
    hsec, hzc, hR = arch_section(12.5, f1, 52., 56.)
    g.solid('add', inter(pz(rounded_rect(-60., -12.5, 26., 12.5, 4.), f1, 70.), px(hsec, -61., 27.)), 'Cofano')
    csec, czc, cR = arch_section(17.5, f1, 61., 65.)
    cab = inter(pz(rounded_rect(24., -17.5, 48., 17.5, 2.5), f1, 80.), px(csec, 23., 49.))
    csec_i, _, _ = arch_section(15.5, f1 - 1, 61., 63.)
    cab_in = inter(pz(rounded_rect(26., -15.5, 46., 15.5, 1.), f1 - 1, 80.), px(csec_i, 25., 47.))
    g.solid('add', cab, 'Cabina')
    g.solid('add', px(arc_band(18.8, czc, cR - .6, cR + 1.4), 22.5, 49.5), 'Tetto cabina')
    nsec = rounded_polygon([(-12.5, f1), (12.5, f1), (12.5, 47.), (-12.5, 47.)], [0, 0, 3.5, 3.5])
    g.solid('add', inter(pz(rounded_rect(40., -12.5, 61., 12.5, 5.), f1, 50.), px(nsec, 40., 62.)), 'Muso')
    g.solid('cut', cab_in, 'Interno cabina')
    for s in (1, -1):
        g.solid('cut', px(rounded_rect(min(s * 2., s * 14.), 50., max(s * 2., s * 14.), 59., 2.5), 45., 51.), 'Parabrezza')
        g.solid('cut', py(rounded_rect(29., 49., 43.5, 59., 2.5), -20., 20.), 'Finestrino cabina')
        g.solid('cut', px(rounded_rect(min(s * 4., s * 13.), 57., max(s * 4., s * 13.), 61., 1.8), 22., 27.), 'Finestrino posteriore')
        # engine hood grilles and doors
        yo = s * 12.5
        lo, hi = sorted((yo - s * .9, yo + s * 2))
        for x0 in (-54., -30., -6.):
            for k in range(5):
                z = 38.5 + k * 2.6
                g.solid('cut', py(rounded_rect(x0, z, x0 + 18., z + 1.3, .64), lo, hi), 'Griglia cofano')
        for x in (-34., -10., 14.):
            g.solid('cut', py(rounded_rect(x - .35, 37., x + .35, 50., .34), lo, hi), 'Porta cofano')
    g.revolve('add', (-46., 0, 0), (0, 0, 1), (1, 0, 0), rounded_polygon([(0, 54.), (2.4, 54.), (2.4, 60.5), (0, 60.5)], [0, 0, .6, 0]), label='Scarico')
    g.zcyl('add', -20., 0, 54., 14., 3.4, 'Ventilatore')
    g.zcyl('cut', -20., 0, 56.4, 11., 2., 'Griglia ventilatore')
    g.revolve('add', (61. - EPS, 0, 42.), (1, 0, 0), (0, 0, 1), rounded_polygon([(0, 0), (3.4, 0), (3.4, 1.6), (0, 2.4)], [0, 0, .5, 0]), label='Faro')
    for s in (1, -1):
        g.revolve('add', (61. - EPS, s * 8., 38.), (1, 0, 0), (0, 0, 1), rounded_polygon([(0, 0), (1.8, 0), (1.8, 1.2), (0, 1.6)], [0, 0, .4, 0]), label='Fanale')
    g.solid('add', py(rounded_polygon([(32., 64.4), (38., 64.4), (38., 67.), (32., 67.)], [0, 0, .8, .8]), -3., 3.), 'Tromba')
    _sockets(g, pegs, f1, c)
    parts = [ch.part(), g.part()]
    ch.wheelsets(parts, SMALL_R, SMALL_FR, color=BLACK)
    return parts, 62., -62.


HS_NOSE_X, HS_NOSE_A, HS_TIP = 34., 48., 82.     # plan ellipse: centre x, semi-axis; nose tip x
HS_SIDE_X, HS_SIDE_Z, HS_TOP = 14., 38., 64.     # side ellipse centre (x, z) and roof height
GLASS = '#1f2a33'


def _hs_shapes(t=0.):
    """Outer (t = 0) or inset (t > 0) solid of the high-speed body: plan x side x section.

    Plan: straight sides closed by a half ellipse; side: roof falling to the nose
    tip along a quarter ellipse; section: vertical sides with an exact roof arc.
    """
    z0 = 34. - (1 if t else 0)
    yb = 17.5 - t
    pl = cq.Plane(origin=(0, 0, z0), xDir=(1, 0, 0), normal=(0, 0, 1))
    k = 3 * .7071
    plan = (cq.Workplane(pl).moveTo(-59. + t, -yb).lineTo(HS_NOSE_X, -yb)
            .ellipseArc(HS_NOSE_A - t, yb, -90, 90, startAtCurrent=True)
            .lineTo(-59. + t, yb).threePointArc((-59. + t - k, yb - 3 + k), (-62. + t, yb - 3))
            .lineTo(-62. + t, -yb + 3).threePointArc((-59. + t - k, -yb + 3 - k), (-59. + t, -yb))
            .close().extrude(45.).val())
    ps = cq.Plane(origin=(0, 22, 0), xDir=(1, 0, 0), normal=(0, -1, 0))
    top = HS_TOP - t
    side = (cq.Workplane(ps).moveTo(-64., z0).lineTo(HS_TIP + 2 - t, z0).lineTo(HS_TIP + 2 - t, HS_SIDE_Z)
            .ellipseArc(HS_TIP + 2 - HS_SIDE_X - t, HS_TOP - HS_SIDE_Z - t, 0, 90, startAtCurrent=True)
            .lineTo(-64., top).close().extrude(44.).val())
    sec, _, _ = arch_section(yb, z0, 54., top)
    return plan.intersect(side).intersect(px(sec, -65., HS_TIP + 4))


def _largest(shape):
    return max(shape.Solids(), key=lambda s: s.Volume())


def highspeed(f, coupler):
    axles = (-38., 26.)
    az = RAIL_TOP + SMALL_R
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio elettrotreno', -60., 52., axles, az, clearance=f.get('loose'), press=f.get('press', legacy=0.), front=None, rear='pin', coupler=coupler,
                 color=DARK, front_buffers=False)
    ch.bogie_frames()
    b = ch.b
    # nose skirt under the streamlined front (follows the body's ellipse, inset)
    skirt = cq.Workplane(cq.Plane(origin=(0, 0, 23.), xDir=(1, 0, 0), normal=(0, 0, 1))) \
        .moveTo(HS_NOSE_X, -15.5).ellipseArc(HS_NOSE_A - 2., 15.5, -90, 90, startAtCurrent=True).close().extrude(11.).val()
    b.solid('add', skirt.cut(cq.Solid.makeBox(60, 40, 20, cq.Vector(-10, -20, 20))), 'Spoiler muso')
    b.solid('add', px(rounded_rect(-12., 20., 12., 31., 4.), -16., 10.), 'Cassone apparecchiature')
    pegs = [(-50., 0.), (0., 0.), (64., 0.)]
    ch.pegs(pegs)

    g = Body('Cassa elettrotreno', '#c8102e', 'vehicle_body')
    outer = _hs_shapes()
    g.solid('add', outer, 'Cassa aerodinamica')
    skin = outer.cut(_hs_shapes(1.1))
    # glazing: recesses in the shell, filled by separate dark inlays (exact fill)
    zone = py(rounded_polygon([(41., 67.), (45., 56.5), (73., 50.5), (71., 56.)], [1.5, 1.5, 1., 1.5]), -12.5, 12.5)
    glass = [('Vetro parabrezza', _largest(skin.intersect(zone)))]
    for s in (1, -1):
        lo, hi = sorted((s * 16.4, s * 20.))
        glass.append((f'Vetri laterali {"sinistra" if s > 0 else "destra"}', _largest(outer.intersect(py(rounded_rect(-55., 46., 20., 52.5, 3.), lo, hi)))))
        g.solid('cut', py(rounded_rect(24., 38., 29., 56., 1.8), lo, hi), 'Porta macchinista')
        g.solid('cut', py(rounded_rect(-60., 37., 30., 38.6, .79), lo - .4, hi), 'Filetto')
        g.solid('cut', skin.intersect(pz(rounded_rect(62., min(s * 4.5, s * 12.5), HS_TIP + 2, max(s * 4.5, s * 12.5), 2.), 37.2, 40.6)), 'Faro')
    for name, shape in glass:
        g.solid('cut', shape, name)
    # pantograph (lowered): base, insulators, folded arms, head
    g.solid('add', pz(rounded_rect(-42., -6., -24., 6., 2.), 61., 65.), 'Base pantografo')
    for x in (-39., -27.):
        for y in (-4., 4.):
            g.revolve('add', (x, y, 0), (0, 0, 1), (1, 0, 0), rounded_polygon([(0, 64.), (1.6, 64.), (1.6, 66.5), (0, 66.5)], [0, 0, .5, 0]), label='Isolatore')
    for y in (-4.6, 3.4):
        g.solid('add', py(rounded_polygon([(-40., 66.), (-30., 70.5), (-18., 67.5), (-18., 68.9), (-30., 72.), (-40., 67.4)], [.4, .4, 0, 0, .4, .4]), y, y + 1.2), 'Braccio pantografo')
    g.cylinder('add', (-18.5, -11., 68.6), (0, 1, 0), 2., 22., 'Strisciante')
    g.solid('add', pz(rounded_rect(-10., -7., 8., 7., 3.), 60., 65.2), 'Cassone tetto')
    _sockets(g, pegs, 34., c)
    parts = [ch.part(), g.part()]
    for name, shape in glass:
        v = Body(name, GLASS, 'vehicle_glass')
        v.solid('add', shape, name)
        parts.append(v.part())
    ch.wheelsets(parts, SMALL_R, SMALL_FR, color=BLACK)
    return parts, 52., -60.


def coach(f, coupler):
    axles = (-32., 32.)
    az = RAIL_TOP + SMALL_R
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio carrozza', -56., 56., axles, az, clearance=f.get('loose'), press=f.get('press', legacy=0.), coupler=coupler)
    b = ch.b
    for xa, xb in ((-52. + c, -45.), (45., 52. - c)):     # locating blocks inside the shell
        b.solid('add', pz(rounded_rect(xa, -15. + c, xb, 15. - c, 1.), 34. - EPS, 37.), 'Blocchetto centraggio')
    for s in (1, -1):    # trusses under the floor
        lo, hi = sorted((s * 12., s * 13.6))
        b.solid('add', py(rounded_polygon([(-20., 30.9), (20., 30.9), (13., 24.), (-13., 24.)], [0, 0, 1.2, 1.2]), lo, hi), 'Tirante')
    g = Body('Cassa carrozza', '#a8352d', 'vehicle_body')
    z0, z1 = 34., 58.
    g.solid('add', pz(rounded_rect(-54., -17., 54., 17., 3.5), z0, z1), 'Fiancate')
    g.solid('cut', pz(rounded_rect(-52., -15., 52., 15., 1.5), z0 - 1, z1 + 1), 'Interno')
    for s in (1, -1):
        lo, hi = sorted((s * 14., s * 18.))
        for k in range(6):
            x = -32.5 + k * 13.
            g.solid('cut', py(rounded_rect(x - 4.8, 44., x + 4.8, 53.5, 2.2), lo, hi), 'Finestrino')
        for x in (-46., 46.):
            g.solid('cut', py(rounded_rect(x - 3.6, 37., x + 3.6, 55.5, 1.6), s * 16.2 if s > 0 else -18., 18. if s > 0 else -16.2), 'Porta')
            g.solid('cut', py(rounded_rect(x - 2.2, 46., x + 2.2, 53.5, 1.4), lo, hi), 'Vetro porta')
        lo2, hi2 = sorted((s * 16.6, s * 17.6))
        for xa, xb in ((-41.5, 41.5),):
            g.solid('add', py(rounded_rect(xa, 41.4, xb, 42.8, .69), lo2, hi2), 'Cornice')
    for xe in (-54., 54.):    # gangway doors
        lo, hi = sorted((xe, xe - (1 if xe > 0 else -1) * 3))
        g.solid('cut', px(rounded_rect(-4., 37., 4., 55., 1.6), lo - .01 if xe < 0 else hi - .8, lo + .8 if xe < 0 else hi + .01), 'Porta intercomunicante')
        g.solid('cut', px(rounded_rect(-2.6, 46., 2.6, 53., 1.2), lo - 1, hi + 1), 'Vetro intercomunicante')
    roof = Body('Tetto carrozza', '#6b7178', 'vehicle_body')
    sec, zc, R = arch_section(18.6, z1, z1 + 1.2, 64.5)
    roof.solid('add', inter(px(sec, -57., 57.), pz(rounded_rect(-56.5, -18.6, 56.5, 18.6, 4.), z1, 70.)), 'Tetto')
    roof.solid('add', pz(rounded_rect(-52. + c, -15. + c, 52. - c, 15. - c, 1.5), z1 - 2.5, z1 + EPS), 'Battuta tetto')
    for x in (-36., -12., 12., 36.):
        dome(roof, x, 0, 62., 2.6, 5., 'Aeratore', lip=.8)
    parts = [ch.part(), g.part(), roof.part()]
    ch.wheelsets(parts, SMALL_R, SMALL_FR, color=BLACK)
    return parts, 56., -56.


def hopper(f, coupler):
    axles = (-28., 28.)
    az = RAIL_TOP + SMALL_R
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio carro tramoggia', -50., 50., axles, az, clearance=f.get('loose'), press=f.get('press', legacy=0.), coupler=coupler)
    pegs = [(-28., 0.), (28., 0.)]
    ch.pegs(pegs)
    g = Body('Tramoggia', '#3d6fa6', 'vehicle_body')
    z0, z1 = 34., 60.
    g.solid('add', pz(rounded_rect(-47., -17., 47., 17., 2.5), z0, z1 - 2), 'Cassa')
    g.solid('add', pz(rounded_rect(-47.8, -17.8, 47.8, 17.8, 3.), z1 - 2.4, z1), 'Bordo superiore')
    vee = [(-45., 52.), (-12., 40.5), (12., 40.5), (45., 52.), (45., 62.), (-45., 62.)]
    g.solid('cut', py(rounded_polygon(vee, [2., 4., 4., 2., 0, 0]), -15., 15.), 'Vano tramoggia')
    for s in (1, -1):
        lo, hi = sorted((s * 16.5, s * 18.3))
        for k in range(7):
            x = -36. + k * 12.
            g.solid('add', py(rounded_rect(x - 1.1, z0 + .5, x + 1.1, z1 - 2.2, 1.09), lo, hi), 'Nervatura')
        # sloping discharge chutes on the sides
    for xe in (-47., 47.):
        sg = 1 if xe > 0 else -1
        lo, hi = sorted((xe - sg * .5, xe + sg * 1.3))
        for y in (-9., 0., 9.):
            g.solid('add', px(rounded_rect(y - 1.1, z0 + .5, y + 1.1, z1 - 2.2, 1.09), lo, hi), 'Nervatura testata')
    _sockets(g, pegs, z0, c)
    load = Body('Carico ghiaia', '#4a4642', 'vehicle_body')
    heap = inter(pz(rounded_rect(-44.6, -14.6, 44.6, 14.6, 1.2), 40., 66.),
                 cq.Solid.makeCylinder(20., 100., cq.Vector(-50, 0, 44.), cq.Vector(1, 0, 0)),
                 cq.Solid.makeCylinder(70., 40., cq.Vector(0, -20, -5.), cq.Vector(0, 1, 0)),
                 py(rounded_polygon([(x, z + .4 if z < 60 else 70.) for x, z in vee], [2., 4., 4., 2., 0, 0]), -16., 16.))
    load.solid('add', heap, 'Cumulo')
    parts = [ch.part(), g.part(), load.part()]
    ch.wheelsets(parts, SMALL_R, SMALL_FR, color=BLACK)
    return parts, 50., -50.


def _tank_profile(R, xl, xr, rc, rk):
    """(radial, axial) half section of a tank with torispherical heads (crown rc, knuckle rk)."""
    dx = sqrt((rc - rk) ** 2 - (R - rk) ** 2)
    xk_l, xk_r = xl, xr                  # knuckle centres (cylinder ends)
    xc_l, xc_r = xk_l + dx, xk_r - dx    # crown centres
    # tangent point between crown and knuckle (on the line crown centre -> knuckle centre)
    def tp(xc, xk):
        vx, vr = xk - xc, R - rk
        n = sqrt(vx * vx + vr * vr)
        return xc + vx / n * rc, vr / n * rc
    tl, tr = tp(xc_l, xk_l), tp(xc_r, xk_r)
    o = Outline((0., xc_l - rc))                         # left apex (radial, axial)
    o.arc_to(tl[1], tl[0], (0., xc_l))
    o.arc_to(R, xk_l, (R - rk, xk_l))
    o.line(R, xk_r)
    o.arc_to(tr[1], tr[0], (R - rk, xk_r))
    o.arc_to(0., xc_r + rc, (0., xc_r))
    return o.profile()


def tank(f, coupler):
    axles = (-28., 28.)
    az = RAIL_TOP + SMALL_R
    c = f.get('stacking')                         # body / roof centring on the chassis
    ch = Chassis('Telaio carro cisterna', -50., 50., axles, az, clearance=f.get('loose'), press=f.get('press', legacy=0.), coupler=coupler)
    pegs = [(-27., 0.), (27., 0.)]
    ch.pegs(pegs)
    for s in (1, -1):   # walkway boards along the frame
        lo, hi = sorted((s * 13., s * 17.))
        ch.b.solid('add', py(rounded_rect(-46., 33.9, 46., 35.2, .6), lo, hi), 'Passerella')
    g = Body('Cisterna', '#c9ced3', 'vehicle_body')
    R, zt = 13.5, 52.5
    prof = _tank_profile(R, -40., 40., 24., 4.)
    g.revolve('add', (0, 0, zt), (1, 0, 0), (0, 0, 1), prof, label='Serbatoio')
    for x in (-24., 0., 24.):
        g.cylinder('add', (x - .8, 0, zt), (1, 0, 0), 2 * R + 1., 1.6, 'Cerchiatura')
    for x in (-27., 27.):
        sad = rounded_polygon([(-11., 34.), (11., 34.), (11., zt - 7.), (-11., zt - 7.)], [0, 0, 1., 1.])
        g.solid('add', px(sad, x - 3.5, x + 3.5), 'Sella')
    g.box('cut', 0, 0, 20., 120., 60., 14., 'Piano sella')
    dome(g, 0., 0, zt + R - 2., 5.5, 7., 'Duomo', lip=1.)
    g.zcyl('add', 0, 0, zt + R + 4.5, 3., 1.8, 'Valvola')
    _sockets(g, pegs, 34., c)
    parts = [ch.part(), g.part()]
    ch.wheelsets(parts, SMALL_R, SMALL_FR, color=BLACK)
    return parts, 50., -50.


# --- coupler hardware ---------------------------------------------------------------
def drawbar(f):
    """Separate drawbar, eye at x = 0 (wagon's front pin), slot from x = BAR_LEN (pin ahead, at rest) outwards."""
    b = Body('Barra di traino', STEEL, 'pin')
    z0, z1 = BAR_Z
    r = BAR_W / 2
    c = f.get('loose')                  # eye / slot on the coupler pin
    hole = max(BAR_HOLE, PIN_D + 2 * c)
    b.solid('add', pz(rounded_rect(-r, -r, BAR_LEN + BAR_SLOT + r, r, r - .01), z0, z1), 'Barra')
    b.zcyl('cut', 0, 0, z0 - 1, hole, BAR_T + 2, 'Occhiello')
    b.solid('cut', pz(rounded_rect(BAR_LEN - hole / 2, -hole / 2, BAR_LEN + BAR_SLOT + hole / 2, hole / 2, hole / 2 - .01),
                      z0 - 1, z1 + 1), 'Asola')
    return b.part()


def magnet_arm(f):
    """Pivoting magnet arm: pin at rest at x = 0 (slot toward -x), magnet face at x = BAR_LEN / 2 (pocket axis X)."""
    b = Body('Braccio magnetico', STEEL, 'pin')
    z0, z1 = BAR_Z
    r = BAR_W / 2
    xf = BAR_LEN / 2
    c = f.get('loose')                  # eye / slot on the coupler pin
    hole = max(BAR_HOLE, PIN_D + 2 * c)
    m0, m1 = MAGNET_Z
    sl = BAR_SLOT / 2      # the two arms together lengthen like the drawbar
    b.solid('add', pz(rounded_rect(-r - sl, -r, xf - 1, r, r - .01), z0, z1), 'Braccio')
    b.solid('add', px(rounded_rect(-4.5, m0, 4.5, m1, 1.5), xf - 4., xf), 'Testa magnete')
    b.solid('cut', pz(rounded_rect(-sl - hole / 2, -hole / 2, hole / 2, hole / 2, hole / 2 - .01), z0 - 1, z1 + 1), 'Asola')
    b.cylinder('cut', (xf + EPS, 0, (m0 + m1) / 2), (-1, 0, 0), 6. + 2 * f.get('seat', legacy=(MAGNET_D - 6.) / 2 + f.clearance * .4), MAGNET_H + EPS, 'Sede magnete')
    return b.part()


BUILDERS = dict(steam=steam, diesel=diesel, highspeed=highspeed, coach=coach, hopper=hopper, tank=tank)
LEADS = ('steam', 'diesel', 'highspeed')
_cache: dict = {}
_hw_cache: dict = {}


def _fkey(f):
    return (round(f.clearance, 3), None if f.legacy else tuple(sorted(f.values.items())))


def _hardware(kind, f):
    key = (kind, _fkey(f))
    if key not in _hw_cache:
        _hw_cache[key] = drawbar(f) if kind == 'bar' else magnet_arm(f)
    return _hw_cache[key]


def coupler_hardware(vid, xf, xr, f, coupler):
    """Loose coupler parts carried by a vehicle whose buffer beams are at xf / xr.

    'perno': a wagon carries the drawbar on its front pin (locomotives none);
    'magnete': every coupler pin carries a pivoting magnet arm.
    """
    out = []
    front = vid not in LEADS
    if coupler == 'magnete':
        arm = _hardware('arm', f)
        if front:
            out.append(_clone(arm, xf + PIN_INSET, 0, 0, 0.))
        out.append(_clone(arm, xr - PIN_INSET, 0, 0, 180.))
    elif front:
        out.append(_clone(_hardware('bar', f), xf + PIN_INSET, 0, 0, 0.))
    return out


def vehicle_parts(vid, clearance=.25, coupler='perno', fits=None):
    """(parts, front coupling point x, rear coupling point x) of one vehicle centred on x = 0
    (cached shapes); the coupling point is the drawbar middle, PIN_REACH beyond the buffer beam."""
    f = resolve(fits, clearance)
    key = (vid, _fkey(f), coupler)
    if key not in _cache:
        parts, xf, xr = BUILDERS[vid](f, coupler)
        parts = parts + coupler_hardware(vid, xf, xr, f, coupler)
        _cache[key] = (parts, xf + PIN_REACH, xr - PIN_REACH)
    parts, xf, xr = _cache[key]
    out = []
    for p in parts:
        x, y, z = p['position']
        out.append(_clone(p, x, y, z, degrees(p['assembly_pose']['rotation'][2])))
    return out, xf, xr


def build_train(lead, modules, clearance, options, fits=None):
    """``fits`` (FitTable / Fits): loose axles, rods and coupler eyes, press wheels, stacking bodies,
    seat magnets; None = legacy single ``clearance``."""
    fits = resolve(fits, clearance)
    coupler = str(options.get('coupler', 'perno'))
    if coupler not in ('perno', 'magnete'):
        raise ValueError('Gancio: scegli «perno» o «magnete»')
    out, _, rear = vehicle_parts(lead.id, clearance, coupler, fits)
    for p in out:
        p['name'] = f'{lead.label} · {p["name"]}'
    for i, m in enumerate(modules):
        parts, front, r = vehicle_parts(m.id, clearance, coupler, fits)
        dx = rear - front
        for p in parts:
            x, y, z = p['position']
            place(p, x + dx, y, z, degrees(p['assembly_pose']['rotation'][2]))
            p['name'] = f'{m.label} {i + 1} · {p["name"]}'
        out += parts
        rear = r + dx
    return out
