"""Roller coaster trains: lead cars and trailing modules that really run on the coaster track.

Car-local coordinates of a straight piece (x along the track, y = left, z up, z = 0 deck
underside at the joints). The rails are tubes r 2.5 at y = +-13, z = 22.

Every wheel assembly ("carrello") clamps both rails at ONE station x, like a real
steel coaster bogie seen from the side, so it follows any rail twist:
    running wheel     on top of the rail, crowned tread, through-axle along y
    guide wheel       outside the rail, vertical pin
    up-stop wheel     under the rail (offset outward, clear of the cross ties), lateral pin
All wheels, axles and pins are separate printable parts with radial clearance; the
carriers (fork plates, legs, brackets) belong to the car body.

Articulation (see coaster_kinematics.py):
    * every car rides on one assembly at its rear, fused to the body;
    * every module hangs at the front on the coupler ball of the car ahead: an 8 mm
      ball on a thin neck, held by a slotted snap-on socket (free roll, free tilt
      up to COUPLER_CONE in any direction);
    * the lead car rests at the front on a separate pilot truck ("carrello pilota",
      it carries the bumper) through a longitudinal roll pin: yaw and pitch follow
      the car, roll is free within PILOT_ROLL, inside a cavity under the nose.
"""
import math
import cadquery as cq

from ..builder import Body, Outline, rounded_rect, rounded_polygon, circle, as_profile, _pipe, EPS
from ..family import VehicleDef

# --- running gear (mm) ---------------------------------------------------------
RAIL_U, RAIL_V, RAIL_R = 13., 22., 2.5
GAP = .3                        # up-stop wheel gap under the rail
RW_GAP = .2                     # running wheel above the rail top
GW_GAP = .5                     # guide wheel gap beside the rail
# running wheel: crowned tread on the rail top (real coasters run flat wheels on round tubes)
RW_R, RW_HALF, RW_HUB, RW_HUB_R, RW_CROWN = 4.6, 2.4, 2.8, 2.5, 14.
RW_Z = RAIL_V + RAIL_R + RW_GAP + RW_R          # axle height
AXLE_D = 2.5
# guide wheel: vertical axis outside the rail, at the assembly station
GW_R, GW_HALF, GW_HUB = 2.8, 1.8, 2.0
GW_Y = RAIL_U + RAIL_R + GW_GAP + GW_R
GW_Z = RAIL_V
# up-stop wheel: lateral axis below the rail, shifted outward
UW_R, UW_HALF, UW_HUB = 3.0, 1.6, 1.9
UW_Y = RAIL_U + 1.2
UW_Z = RAIL_V - RAIL_R - GAP - UW_R
PIN_D = 2.0
# carrier geometry
LEG_Y0, LEG_Y1 = 21.8, 23.8
FORK_OUT = (16.1, 17.6)
FORK_IN = (8.2, 9.9)
BLOCK_Y0 = 17.0
LOW_Z0, LOW_Z1 = 12.8, GW_Z - GW_HUB - .2
UP_Z0, UP_Z1 = GW_Z + GW_HUB + .2, GW_Z + GW_HUB + 2.2
FLOOR_Z0, FLOOR_Z1 = 35.5, 39.5
# car body
CAR_L, CAR_W, CAR_R = 56., 2 * LEG_Y1 + .8, 10.
HALF_L, HALF_W = CAR_L / 2, CAR_W / 2
PITCH = 72.                     # distance between car centres
SET_X = 14.                     # wheel assembly offset from the car centre
GUIDE_DX = 0.                   # guide wheels at the assembly station
DECK_TOP = 51.
SKIRT_Z = 31.
# coupler: ball on the rear of every car, snap-on socket on the front of every module
BALL_D, BALL_DX, BALL_Z = 8., 35., 29.5
NECK_D = 2.8
SOCKET_CL, SOCKET_T, SOCKET_MOUTH = .2, 1.6, 64.      # socket clearance, wall, mouth half-angle (deg)
SOCKET_R = BALL_D / 2 + SOCKET_CL
FRONT_DX = PITCH - BALL_DX         # module front hitch (on the ball of the car ahead)
COUPLER_CONE = round(SOCKET_MOUTH - math.degrees(math.asin((NECK_D / 2 + .1) / SOCKET_R)), 1)
COUPLER_FLARE = COUPLER_CONE       # (name kept for the run simulator)
COUPLER_YAW = COUPLER_CONE
# lead car pilot truck
PILOT_X = SET_X                 # pilot station (lead coordinates)
PIN_Z, ROLL_PIN_D = 34., 2.4    # roll pin axis height and diameter
PILOT_ROLL = 35.                # roll freedom of the pilot under the nose (deg)
PILOT_TOP = 33.5
FIN_X = (-11., 4.)              # brake fin (x from the car centre)

WHEEL_COLOR = '#2a2e35'
PIN_COLOR = '#c3c9cf'

VEHICLES = [
    VehicleDef('classic', 'Vagoncino classico', 'Vagone di testa aperto con cofano arrotondato, parabrezza, fari e barre di sicurezza.'),
    VehicleDef('dragon', 'Drago', 'Vagone di testa a forma di drago: testa con corna, occhi e narici, ali laterali e coda.'),
    VehicleDef('rocket', 'Razzo', 'Vagone di testa a razzo: ogiva, oblò, alette e ugelli posteriori.'),
    VehicleDef('wooden', 'Vagone in legno', 'Vagone di testa in stile montagne russe in legno: fasce a doghe, cruscotto alto e lanterna.'),
    VehicleDef('module_open', 'Carrozza aperta', 'Carrozza trainata con due sedili e barra di sicurezza.', 'module'),
    VehicleDef('module_wood', 'Carrozza in legno', 'Carrozza trainata in stile legno, a doghe.', 'module'),
    VehicleDef('module_rocket', 'Carrozza razzo', 'Carrozza trainata con alette e ugelli, da abbinare al razzo.', 'module'),
]

STYLE = {
    'classic': ('#f6c21c', '#f28c1b'),
    'dragon': ('#2fae5b', '#9bd64a'),
    'rocket': ('#2f6fe0', '#e9eef5'),
    'wooden': ('#a8662f', '#8a5326'),
    'module_open': ('#f28c1b',),
    'module_wood': ('#8a5326',),
    'module_rocket': ('#e9eef5',),
}


# --- solid helpers (car coordinates) ------------------------------------------
def _v(p):
    return cq.Vector(float(p[0]), float(p[1]), float(p[2]))


def prism(origin, normal, xdir, profile, h):
    plane = cq.Plane(origin=tuple(map(float, origin)), xDir=tuple(map(float, xdir)), normal=tuple(map(float, normal)))
    face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
    return cq.Solid.extrudeLinear(face, _v(normal) * float(h))


def plan(x0, y0, x1, y1, r, z0, z1):
    """Plan rounded rectangle extruded from z0 to z1."""
    return prism((0, 0, z0), (0, 0, 1), (1, 0, 0), rounded_rect(x0, y0, x1, y1, r), z1 - z0)


def plan_profile(profile, z0, z1):
    return prism((0, 0, z0), (0, 0, 1), (1, 0, 0), profile, z1 - z0)


def side(profile, y0, y1):
    """Side-view profile (x, z) extruded across y0..y1."""
    return prism((0, y1, 0), (0, -1, 0), (1, 0, 0), profile, y1 - y0)


def front(profile, x0, x1):
    """Front-view profile (y, z) extruded along x0..x1."""
    return prism((x0, 0, 0), (1, 0, 0), (0, 1, 0), profile, x1 - x0)


def revolve(origin, axis, profile):
    """Revolve a (radial, axial) profile 360 degrees around ``axis`` through ``origin``."""
    axis = cq.Vector(*axis).normalized()
    ref = cq.Vector(0, 0, 1) if abs(axis.z) < .9 else cq.Vector(1, 0, 0)
    xdir = (ref - axis * ref.dot(axis)).normalized()
    normal = xdir.cross(axis)
    plane = cq.Plane(origin=tuple(map(float, origin)), xDir=xdir.toTuple(), normal=normal.toTuple())
    face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
    return cq.Solid.revolve(face, 360, _v(origin), _v(origin) + axis)


def cyl(p, axis, d, h):
    return cq.Solid.makeCylinder(d / 2, h, _v(p), cq.Vector(*axis).normalized())


def sphere(p, d):
    return cq.Solid.makeSphere(d / 2, _v(p), angleDegrees1=-90, angleDegrees2=90)


def rod(points, r, bend):
    """Round bar along a polyline with exact tangent-arc bends (radius ``bend``)."""
    P = [cq.Vector(*p) for p in points]
    edges, cur = [], P[0]
    for i in range(1, len(P) - 1):
        a, c, b = P[i - 1], P[i], P[i + 1]
        u0, u1 = (a - c).normalized(), (b - c).normalized()
        half = math.acos(max(-1., min(1., u0.dot(u1)))) / 2
        t = bend / math.tan(half)
        s, e = c + u0 * t, c + u1 * t
        bis = (u0 + u1).normalized()
        ctr = c + bis * (bend / math.sin(half))
        mid = ctr + (c - ctr).normalized() * bend
        if (s - cur).Length > 1e-6:
            edges.append(cq.Edge.makeLine(cur, s))
        edges.append(cq.Edge.makeThreePointArc(s, mid, e))
        cur = e
    edges.append(cq.Edge.makeLine(cur, P[-1]))
    wire = cq.Wire.assembleEdges(edges)
    t0 = (P[1] - P[0]).normalized()
    face = cq.Face.makeFromWires(cq.Wire.assembleEdges([cq.Edge.makeCircle(r, P[0], t0)]))
    body = _pipe(wire, face)
    return body.fuse(sphere(points[0], 2 * r), sphere(points[-1], 2 * r)).clean()


def _fillet(shape, r, keep):
    """Best-effort exact fillet of the edges selected by ``keep(edge)``."""
    edges = [e for e in shape.Edges() if keep(e)]
    if not edges:
        return shape
    try:
        out = shape.fillet(r, edges)
        if out.isValid() and len(out.Solids()) == 1:
            return out.Solids()[0]
    except Exception:
        pass
    return shape


def _ymirror(shape):
    return shape.mirror('XZ', (0, 0, 0))


def _part(shape, name, color, role):
    b = Body(name, color, role)
    b.solid('add', shape, name)
    return b.part()


# --- separate parts: wheels, axles, pins (built once at the origin) ---------------
def running_wheel(cl):
    """Crowned running wheel, axis along y, centred at the origin."""
    rb = AXLE_D / 2 + cl
    f = .6
    h = RW_HALF - f
    c0 = RW_R - RW_CROWN
    re = c0 + math.sqrt(RW_CROWN ** 2 - h * h)            # tread radius at the fillet start
    o = Outline((rb, -RW_HUB)).line(RW_HUB_R, -RW_HUB).line(RW_HUB_R, -RW_HALF).line(re - f, -RW_HALF)
    o.arc_to(re, -h, (re - f, -h))
    o.arc_to(re, h, (c0, 0.))
    o.arc_to(re - f, RW_HALF, (re - f, h))
    o.line(RW_HUB_R, RW_HALF).line(RW_HUB_R, RW_HUB).line(rb, RW_HUB)
    w = revolve((0, 0, 0), (0, 1, 0), o.profile())
    # five lightening holes in the web
    for k in range(5):
        a = 2 * math.pi * k / 5
        p = (3.4 * math.cos(a), -RW_HALF - 1, 3.4 * math.sin(a))
        w = w.cut(cyl(p, (0, 1, 0), 1.2, 2 * RW_HALF + 2))
    return w.clean()


def _plain_wheel(R, half, hub, bore, axis):
    f = .5
    hr = bore + .9
    o = Outline((bore, -hub)).line(hr, -hub).line(hr, -half).line(R - f, -half)
    o.arc_to(R, -half + f, (R - f, -half + f)).line(R, half - f).arc_to(R - f, half, (R - f, half - f))
    o.line(hr, half).line(hr, hub).line(bore, hub)
    return revolve((0, 0, 0), axis, o.profile())


def guide_wheel(cl):
    return _plain_wheel(GW_R, GW_HALF, GW_HUB, PIN_D / 2 + cl, (0, 0, 1))


def upstop_wheel(cl):
    return _plain_wheel(UW_R, UW_HALF, UW_HUB, PIN_D / 2 + cl, (0, 1, 0))


def headed_pin(d, length, head_d, head_h, axis=(0, 0, 1)):
    """Pin from 0 to ``length`` along ``axis`` (chamfered tip) with a domed head beyond it."""
    r, R = d / 2, head_d / 2
    c = .3
    a, h = length + head_h * .4, length + head_h
    zc = (h * h - a * a - R * R) / (2 * (h - a))          # dome centre on the axis
    o = Outline((0, 0)).line(r - c, 0).line(r, c).line(r, length).line(R, length).line(R, a)
    o.arc_to(0, h, (0, zc)).line(0, 0)
    return revolve((0, 0, 0), axis, o.profile())


class Gear:
    """Reference shapes of one wheel assembly, built once per train."""

    def __init__(self, cl):
        self.cl = cl
        self.rw = running_wheel(cl)
        self.gw = guide_wheel(cl)
        self.uw = upstop_wheel(cl)
        # axle: y from -(FORK_OUT[1]) to +FORK_OUT[1], head on the left
        y1 = FORK_OUT[1]
        self.axle = headed_pin(AXLE_D, 2 * y1, 4.0, 1.0, (0, 1, 0)).translate(cq.Vector(0, -y1, 0))
        # guide pin: from inside the lower block up through the upper bracket, head on top
        z0 = LOW_Z1 - 2.0               # clear of the up-stop pin below
        self.gpin = headed_pin(PIN_D, UP_Z1 - z0, 3.6, 1.0).translate(cq.Vector(0, 0, z0))
        # up-stop pin: from the wheel's inner hub out through block and leg, head outside
        y0 = UW_Y - UW_HUB + .1
        self.upin = headed_pin(PIN_D, LEG_Y1 - y0, 3.6, 1.0, (0, 1, 0)).translate(cq.Vector(0, y0, 0))

    def parts(self, xs, tag):
        """The 11 separate parts of one assembly at x = xs."""
        xg = xs + GUIDE_DX
        out = [_part(self.axle.translate(cq.Vector(xs, 0, RW_Z)), f'Assale {tag}', PIN_COLOR, 'axle')]
        for sg, nm in ((1, 'sinistra'), (-1, 'destra')):
            def put(shape, x, y, z):
                s = shape if sg > 0 else _ymirror(shape)
                return s.translate(cq.Vector(x, sg * y, z))
            out.append(_part(put(self.rw, xs, RAIL_U, RW_Z) if sg > 0 else self.rw.translate(cq.Vector(xs, -RAIL_U, RW_Z)),
                             f'Ruota portante {tag} {nm}', WHEEL_COLOR, 'wheel'))
            out.append(_part(self.gw.translate(cq.Vector(xg, sg * GW_Y, GW_Z)), f'Ruota laterale {tag} {nm}', WHEEL_COLOR, 'wheel'))
            out.append(_part(self.gpin.translate(cq.Vector(xg, sg * GW_Y, 0)), f'Perno ruota laterale {tag} {nm}', PIN_COLOR, 'pin'))
            out.append(_part(self.uw.translate(cq.Vector(xs, sg * UW_Y, UW_Z)), f'Ruota antisollevamento {tag} {nm}', WHEEL_COLOR, 'wheel'))
            out.append(_part(put(self.upin, xs, 0, UW_Z), f'Perno antisollevamento {tag} {nm}', PIN_COLOR, 'pin'))
        return out


def carriers(b: Body, xs, ft, top=FLOOR_Z0 + .6):
    """Fork plates, legs and brackets of one assembly up to z = top, with pin seats."""
    xg = xs + GUIDE_DX
    fit = ft.press                           # pins and axle are a snug (press) fit in the carriers
    for sg in (1, -1):
        def yr(a, c):
            return (min(sg * a, sg * c), max(sg * a, sg * c))
        y0, y1 = yr(LEG_Y0, LEG_Y1)
        xm = (xs + xg) / 2
        strut = rounded_polygon([(xm - 3.9, LOW_Z0), (xm + 3.9, LOW_Z0), (xm + 6.5, top), (xm - 6.5, top)], [2.2, 2.2, 0, 0])
        leg = side(strut, y0, y1).cut(cyl((xm, y0 - 1, 28.5), (0, 1, 0), 4.2, y1 - y0 + 2))
        b.solid('add', leg, 'Gamba carrello')
        # members overlap clearly (no coincident faces): blocks end 0.5 mm inside the leg
        y0, y1 = yr(BLOCK_Y0, LEG_Y1 - .5)
        b.solid('add', plan(min(xs - 4.2, xg - 3.8), y0, max(xs + 4.2, xg + 3.8), y1, 2.4, LOW_Z0 + .5, LOW_Z1), 'Blocco inferiore carrello')
        y0, y1 = yr(FORK_OUT[0], LEG_Y1 - .5)
        b.solid('add', plan(min(xs - 4.8, xg - 3.8), y0, max(xs + 4.8, xg + 3.8), y1, 1.5, UP_Z0, UP_Z1), 'Staffa ruota laterale')
        y0, y1 = yr(*FORK_OUT)
        b.solid('add', side(rounded_rect(xs - 4.2, UP_Z0 + .6, xs + 4.2, top, 1.5), y0, y1), 'Forcella esterna')
        y0, y1 = yr(*FORK_IN)
        b.solid('add', side(rounded_rect(xs - 4.5, RW_Z - 3.6, xs + 4.5, top, 2.), y0, y1), 'Forcella interna')
        # seats of the pins
        b.cylinder('cut', (xg, sg * GW_Y, LOW_Z1 - 2.2), (0, 0, 1), PIN_D + 2 * fit, UP_Z1 - LOW_Z1 + 2.6, 'Sede perno ruota laterale')
        # the guide wheel sits at the running-wheel station: clear the pin head in the outer fork
        b.cylinder('cut', (xg, sg * GW_Y, UP_Z1 - .01), (0, 0, 1), 3.6 + 2 * ft.loose, 1.5, 'Sede testa perno')
        b.cylinder('cut', (xs, sg * (BLOCK_Y0 - .5), UW_Z), (0, sg, 0), PIN_D + 2 * fit, LEG_Y1 - BLOCK_Y0 + 1., 'Sede perno antisollevamento')
    b.cylinder('cut', (xs, -FORK_OUT[1] - .5, RW_Z), (0, 1, 0), AXLE_D + 2 * fit, 2 * FORK_OUT[1] + 1., 'Sede assale')


# --- bodies -----------------------------------------------------------------------
def _shell(cx, profile, r_plan=CAR_R, cockpit=(-20., 10.), fillet=1.6):
    """Car tub: side profile intersected with the rounded plan, edges filleted, cockpit cut."""
    s = side(profile, -HALF_W - 1, HALF_W + 1).intersect(plan(cx - HALF_L, -HALF_W, cx + HALF_L, HALF_W, r_plan, FLOOR_Z0, 90))
    s = s.Solids()[0]
    s = _fillet(s, fillet, lambda e: e.Center().z > FLOOR_Z1 + 1)
    pit = plan(cx + cockpit[0], -HALF_W + 3.2, cx + cockpit[1], HALF_W - 3.2, 7., FLOOR_Z1, 95)
    s = s.cut(pit).clean()
    s = s.Solids()[0] if len(s.Solids()) == 1 else s
    return _fillet(s, .8, lambda e: e.Center().z > DECK_TOP - 1.5 and abs(e.Center().y) < HALF_W - 2.5)


def _flat_profile(cx, top=DECK_TOP, r=5.):
    return rounded_polygon([(cx - HALF_L, FLOOR_Z0), (cx + HALF_L, FLOOR_Z0), (cx + HALF_L, top), (cx - HALF_L, top)], [0, 0, r, r])


def _common(b: Body, cx, ft, front_coupler, color_band=True, r_plan=CAR_R):
    """Floor, side skirt, rub rail, seats, lap bar, brake fin, couplers."""
    b.solid('add', plan(cx - HALF_L, -HALF_W, cx + HALF_L, HALF_W, r_plan, FLOOR_Z0, FLOOR_Z1 + EPS), 'Pianale')
    # side skirt: the body sides drop below the floor and hide the top of the wheel carriers
    skirt = plan(cx - HALF_L, -HALF_W, cx + HALF_L, HALF_W, r_plan, SKIRT_Z, FLOOR_Z0 + .6)
    skirt = skirt.cut(plan(cx - HALF_L + 1.6, -HALF_W + 1.6, cx + HALF_L - 1.6, HALF_W - 1.6, max(r_plan - 1.6, .5), SKIRT_Z - 1, FLOOR_Z0 + 2))
    skirt = _fillet(skirt.Solids()[0], .6, lambda e: abs(e.Center().z - SKIRT_Z) < 1e-6)
    # no front skirt wall across the rails: 40 mm ahead of the car's only assembly it would
    # meet the rails where the track rolls (banked turns, corkscrew); the floor clears them
    skirt = skirt.cut(plan(cx + 6., -HALF_W + 5., cx + HALF_L + 1., HALF_W - 5., 2., SKIRT_Z - 1., FLOOR_Z0 + .2))
    b.solid('add', skirt.Solids()[0] if len(skirt.Solids()) == 1 else skirt, 'Minigonna laterale')
    if color_band:
        band = plan(cx - HALF_L - .6, -HALF_W - .6, cx + HALF_L + .6, HALF_W + .6, CAR_R + .6, 42.2, 44.6)
        band = _fillet(band, .5, lambda e: True)
        band = band.cut(plan(cx - HALF_L + 1.5, -HALF_W + 1.5, cx + HALF_L - 1.5, HALF_W - 1.5, CAR_R - 1.5, 40., 47.))
        b.solid('add', band.Solids()[0], 'Fascia paracolpi')
    for yc in (-10., 10.):
        xb = cx - 20.
        b.solid('add', plan(xb, yc - 7.6, xb + 13.5, yc + 7.6, 3., FLOOR_Z1 - EPS, 43.4), 'Cuscino sedile')
        back = side(rounded_polygon([(xb - 1.5, FLOOR_Z1), (xb + 5.2, FLOOR_Z1), (xb + 3.6, 55.5), (xb + 1.6, 59.5), (xb - 1.5, 59.)],
                                    [0, 0, 2.5, 2.2, 1.5]), yc - 7.2, yc + 7.2)
        back = back.intersect(front(rounded_rect(yc - 7.2, FLOOR_Z1 - 1, yc + 7.2, 61., 3.2), xb - 3, xb + 7))
        b.solid('add', back.Solids()[0], 'Schienale')
        b.solid('add', plan(cx - 7.6, yc - 5., cx - 2.4, yc + 5., 2.2, 43.4, 47.), 'Imbottitura barra')
    b.solid('add', rod([(cx - 5., -HALF_W + 1.5, 47.), (cx - 5., HALF_W - 1.5, 47.)], 1.6, 2.), 'Barra di sicurezza')
    # brake fin / chain dog under the floor
    b.solid('add', side(rounded_rect(cx + FIN_X[0], 22., cx + FIN_X[1], FLOOR_Z0 + .6, 2.5), -1., 1.), 'Pinna freno')
    # rear coupler: drawbar under the tail, thin neck and the 8 mm ball
    bx = cx - BALL_DX
    sr = BALL_D / 2 + ft.snap                            # socket inner radius (snap fit on the ball)
    xe = bx + SOCKET_R + SOCKET_T + .5                   # drawbar end: clear of the socket in any tilt
    b.solid('add', plan(xe, -3., cx - 19.5, 3., 1., BALL_Z - 2., BALL_Z + 2.), 'Timone')
    b.solid('add', side(rounded_polygon([(xe + .6, BALL_Z - 2.), (cx - 20., BALL_Z - 2.), (cx - 20., FLOOR_Z0 + .6), (cx - 27.6, FLOOR_Z0 + .6)],
                                        [1.5, 0, 0, 1.5]), -3., 3.), 'Supporto timone')
    b.solid('add', cyl((bx, 0, BALL_Z), (1, 0, 0), NECK_D, xe - bx + .5), 'Collo sfera')
    b.sphere('add', (bx, 0, BALL_Z), BALL_D, 'Sfera di aggancio')
    if front_coupler:
        b.solid('add', socket(cx + FRONT_DX, sr), 'Presa a scatto')
        xs = cx + FRONT_DX - sr - .3
        b.solid('add', plan(cx + 24., -3., xs, 3., 1., BALL_Z - 2., BALL_Z + 2.), 'Braccio presa')
        b.solid('add', side(rounded_rect(cx + 22., BALL_Z - 2., cx + 27.5, FLOOR_Z0 + .6, 1.2), -3., 3.), 'Supporto presa')
        b.solid('cut', sphere((cx + FRONT_DX, 0, BALL_Z), 2 * sr), 'Sede sfera')


def socket(x, sr=SOCKET_R):
    """Snap-on spherical socket centred at (x, 0, BALL_Z), mouth toward +x, four slits."""
    c = (x, 0, BALL_Z)
    ro = SOCKET_R + SOCKET_T            # fixed outside: a looser snap fit thins the wall
    shell = sphere(c, 2 * ro).cut(sphere(c, 2 * sr))
    h = ro + 1.
    mouth = cq.Solid.makeCone(0., h * math.tan(math.radians(SOCKET_MOUTH)), h, _v(c), cq.Vector(1, 0, 0))
    shell = shell.cut(mouth)
    for a in (45., 135., 225., 315.):
        slit = cq.Solid.makeBox(h + 1., ro + 1., .8, cq.Vector(x - .8, 0, BALL_Z - .4))
        shell = shell.cut(slit.rotate(_v(c), _v((x + 1, 0, BALL_Z)), a))
    # flat underside 3.6 mm below the centre: clears the ties in sags; the hole left there
    # (r ~2.2) still holds the 8 mm ball
    shell = shell.cut(cq.Solid.makeBox(2 * ro + 2, 2 * ro + 2, ro, cq.Vector(x - ro - 1, -ro - 1, BALL_Z - 3.6 - ro)))
    return shell.clean().Solids()[0]


def _headlights(b, cx, z=45.5):
    for sg in (1, -1):
        b.sphere('add', (cx + HALF_L - 1.2, sg * 9., z), 6., 'Faro')


def _roundel(b, cx, x, z=47.5, d=9.):
    for sg in (1, -1):
        b.solid('add', cyl((cx + x, sg * (HALF_W - .5), z), (0, sg, 0), d, 1.1), 'Medaglione')


def body_classic(b, cx, cl):
    prof = rounded_polygon([(cx - HALF_L, FLOOR_Z0), (cx + HALF_L, FLOOR_Z0), (cx + HALF_L, 47.), (cx + 19., 55.5), (cx + 11., 55.5),
                            (cx + 7., DECK_TOP), (cx - HALF_L, DECK_TOP)], [0, 0, 6., 4., 3., 3., 5.])
    b.solid('add', _shell(cx, prof), 'Scocca')
    _common(b, cx, cl, False, color_band=False)
    screen = rounded_polygon([(-16., 52.), (16., 52.), (13., 61.5), (-13., 61.5)], [0, 0, 3., 3.])
    b.solid('add', front(screen, cx + 12.4, cx + 13.6), 'Parabrezza')
    _headlights(b, cx)
    _roundel(b, cx, 17.)


def body_dragon(b, cx, cl):
    b.solid('add', _shell(cx, _flat_profile(cx)), 'Scocca')
    _common(b, cx, cl, False)
    hx, hz = cx + 30., 62.
    b.solid('add', rod([(cx + 17., 0, 50.), (cx + 24., 0, 56.), (hx, 0, hz)], 5.6, 9.), 'Collo')
    b.sphere('add', (hx, 0, hz + .5), 15., 'Testa')
    snout = Outline((0, 0)).line(6.4, 0).fillet_to((3.4, 16.5), (0, 16.5), 2.6).line(0, 16.5).profile()
    b.solid('add', revolve((hx + 1., 0, hz - 1.), (1, 0, -.08), snout), 'Muso')
    for sg in (1, -1):
        b.sphere('add', (hx + 4.5, sg * 5.4, hz + 4.6), 4.6, 'Occhio')
        b.sphere('add', (hx + 3.0, sg * 5.0, hz + 7.2), 3.6, 'Arcata sopraccigliare')
        horn = Outline((0, -1)).line(2.3, -1).fillet_to((.7, 11.), (0, 11.4), 1.2).line(0, 11.4).profile()
        b.solid('add', revolve((hx - 2.5, sg * 4.2, hz + 5.5), (-.65, sg * .3, .7), horn), 'Corno')
        b.sphere('cut', (hx + 17.6, sg * 2.1, hz - .2), 2.0, 'Narice')
        wing = rounded_polygon([(cx - 24., 44.), (cx - 4., 44.), (cx - 19., 60.), (cx - 25., 58.)], [2., 2., 3., 2.])
        y0, y1 = (HALF_W - .4, HALF_W + 1.0) if sg > 0 else (-HALF_W - 1.0, -HALF_W + .4)
        b.solid('add', side(wing, y0, y1), 'Ala')
    b.solid('cut', side(rounded_rect(hx + 8., hz - 3.9, hx + 19., hz - 3.1, .3), -8., 8.), 'Bocca')
    b.solid('add', rod([(cx - 26., 0, 47.), (cx - 30., 0, 53.), (cx - 30.5, 0, 60.)], 2.2, 5.), 'Coda')
    spike = rounded_polygon([(-3.5, 0), (3.5, 0), (0, 6.5)], [.6, .6, .8])
    for k, (x, z) in enumerate(((cx - 25., DECK_TOP - 1.), (hx - 6.5, hz + 6.))):
        b.solid('add', side(spike.mapped(lambda p, x=x, z=z: (p[0] + x, p[1] + z)), -.9, .9), 'Cresta')


def _rocket_fins(b, cx):
    for sg in (1, -1):
        fin = rounded_polygon([(cx - HALF_L + .5, 20.), (cx - 13., 20.), (cx - 25., 31.), (cx - 30.5, 31.)], [0, 3., 1.5, 1.5])
        if sg < 0:
            fin = fin.mapped(lambda p: (p[0], -p[1]))
            fin = type(fin)('outline', [(e[0], *reversed(e[1:])) for e in reversed(fin.data)])
        b.solid('add', plan_profile(fin, 44., 45.8), 'Aletta laterale')
    top = rounded_polygon([(cx - HALF_L + .5, DECK_TOP - 1.), (cx - 21.5, DECK_TOP - 1.), (cx - 25.5, 63.), (cx - 29.5, 63.)], [0, 2., 1.5, 1.5])
    b.solid('add', side(top, -.9, .9), 'Aletta dorsale')
    bell = Outline((0, -1.5)).line(4.2, -1.5).line(5.6, 3.5).line(4.8, 3.5).line(3.3, .6).line(0, .6).profile()
    for sg in (1, -1):
        b.solid('add', revolve((cx - HALF_L + 1., sg * 9.5, 45.5), (-1, 0, 0), bell), 'Ugello')


def body_rocket(b, cx, cl):
    b.solid('add', _shell(cx, _flat_profile(cx)), 'Scocca')
    _common(b, cx, cl, False)
    R, Lc, zc = 8., 22., DECK_TOP
    rho = (R * R + Lc * Lc) / (2 * R)
    ogive = Outline((0, 0)).line(R, 0).arc_to(0, Lc, (R - rho, 0.)).profile()
    b.solid('add', revolve((cx + 20., 0, zc), (1, 0, 0), ogive), 'Ogiva')
    b.solid('add', cyl((cx + 18.5, 0, zc), (1, 0, 0), 2 * R + 2., 2.), 'Anello ogiva')
    for sg in (1, -1):
        b.solid('add', cyl((cx + 15., sg * (HALF_W - .5), 46.5), (0, sg, 0), 7., 1.1), 'Oblò')
        b.solid('cut', cyl((cx + 15., sg * (HALF_W + .4), 46.5), (0, -sg, 0), 4.6, .8), 'Vetro oblò')
    _rocket_fins(b, cx)


def _planks(s, cx, levels):
    ring = plan(cx - HALF_L - 2, -HALF_W - 2, cx + HALF_L + 2, HALF_W + 2, 6., 0, 1).cut(plan(cx - HALF_L + .6, -HALF_W + .6, cx + HALF_L - .6, HALF_W - .6, 3.4, -1, 2))
    for z in levels:
        s = s.cut(ring.translate(cq.Vector(0, 0, z - .35)))
    return s.clean()


def body_wooden(b, cx, cl, lead=True):
    if lead:
        prof = rounded_polygon([(cx - HALF_L, FLOOR_Z0), (cx + HALF_L, FLOOR_Z0), (cx + HALF_L, 57.), (cx + 15., 57.), (cx + 11., DECK_TOP),
                                (cx - HALF_L, DECK_TOP)], [0, 0, 2., 2., 2., 2.])
    else:
        prof = _flat_profile(cx, r=2.)
    s = _shell(cx, prof, r_plan=4., fillet=1.)
    s = _planks(s, cx, (40.2, 45.8, 49.0) if not lead else (40.2, 45.8, 49.0, 53.5))
    b.solid('add', s, 'Scocca a doghe')
    _common(b, cx, cl, not lead, color_band=False, r_plan=4.)
    # metal corner straps
    for sx in ((-1,) if lead else (-1, 1)):
        for sy in (-1, 1):
            x0, x1 = sorted((cx + sx * (HALF_L - 4.5), cx + sx * (HALF_L + .5)))
            y0, y1 = sorted((sy * (HALF_W - 4.5), sy * (HALF_W + .5)))
            b.solid('add', plan(x0, y0, x1, y1, 1.2, FLOOR_Z0 + 1.5, 43.), 'Cantonale')
    if lead:
        b.solid('add', cyl((cx + 21., 0, 57. - EPS), (0, 0, 1), 5., 4.), 'Lanterna')
        b.sphere('add', (cx + 21., 0, 62.5), 5.4, 'Vetro lanterna')
        b.solid('add', cyl((cx + 21., 0, 64.6), (0, 0, 1), 3.4, 1.6), 'Cappello lanterna')


def body_module_open(b, cx, cl):
    b.solid('add', _shell(cx, _flat_profile(cx)), 'Scocca')
    _common(b, cx, cl, True)
    _roundel(b, cx, 17.)


def body_module_rocket(b, cx, cl):
    b.solid('add', _shell(cx, _flat_profile(cx)), 'Scocca')
    _common(b, cx, cl, True)
    _rocket_fins(b, cx)
    for sg in (1, -1):
        b.solid('add', cyl((cx + 15., sg * (HALF_W - .5), 46.5), (0, sg, 0), 7., 1.1), 'Oblò')


BODIES = {
    'classic': body_classic,
    'dragon': body_dragon,
    'rocket': body_rocket,
    'wooden': lambda b, cx, cl: body_wooden(b, cx, cl, True),
    'module_open': body_module_open,
    'module_wood': lambda b, cx, cl: body_wooden(b, cx, cl, False),
    'module_rocket': body_module_rocket,
}


def pilot_envelope(x0, x1):
    """Space swept by the pilot truck rolling +-PILOT_ROLL about the roll pin, with 1.2 mm of
    clearance: cut from the lead car (x from the truck's rear legs to beyond the nose)."""
    y1, z0, z1, yw, zw, yb, zb = LEG_Y1 + 1.2, LOW_Z0 - 1.2, PILOT_TOP + 1.2, 15.6 + 1.2, RW_Z + RW_R + 1.4, 4.0, PIN_Z + 4.1
    pts = [(-y1, z0), (y1, z0), (y1, z1), (yw, z1), (yw, zw), (yb, zw), (yb, zb), (-yb, zb), (-yb, zw), (-yw, zw), (-yw, z1), (-y1, z1)]
    shapes = []
    for k in range(-7, 8):
        a = math.radians(PILOT_ROLL * k / 7)
        q = [(y * math.cos(a) - (z - PIN_Z) * math.sin(a), PIN_Z + y * math.sin(a) + (z - PIN_Z) * math.cos(a)) for y, z in pts]
        shapes.append(front(rounded_polygon(q, [0] * len(q)), x0, x1))
    env = shapes[0].fuse(*shapes[1:]).clean()
    return env


def build_pilot(ft, gear: Gear, color):
    """Pilot truck of the lead car (lead coordinates): one assembly at PILOT_X, a bridge with
    the roll-pin boss, bumper arms and bumper. Returns its parts (frame, 11 gear parts, pin)."""
    xp = PILOT_X
    b = Body('Carrello pilota', color, 'vehicle_body')
    carriers(b, xp, ft, top=PILOT_TOP)
    x0, x1 = xp + 5.4, xp + 8.4
    b.solid('add', plan(x0, -LEG_Y1 + .5, x1, LEG_Y1 - .5, 1.2, 28., PILOT_TOP), 'Traversa pilota')
    for sg in (1, -1):
        for f0, f1 in (FORK_IN, FORK_OUT):
            y0, y1 = sorted((sg * f0, sg * f1))
            b.solid('add', plan(xp + 3.5, y0, x0 + .6, y1, .5, RW_Z - 2., PILOT_TOP), 'Prolunga forcella')
        y0, y1 = sorted((sg * 15., sg * 18.))
        b.solid('add', plan(x1 - .6, y0, xp + 16.4, y1, 1., 29.8, 33.), 'Braccio paraurti')
    b.solid('add', rod([(xp + 16.6, -18., 31.4), (xp + 16.6, 18., 31.4)], 1.8, 2.), 'Paraurti')
    b.solid('add', cyl((x0, 0, PIN_Z), (1, 0, 0), 5.4, x1 - x0), 'Mozzo perno di rollio')
    b.cylinder('cut', (x0 - 1, 0, PIN_Z), (1, 0, 0), ROLL_PIN_D + 2 * ft.loose, x1 - x0 + 2, 'Foro perno di rollio')
    parts = [b.part()]
    from .coaster_kinematics import pilot_kinematics
    parts[0]['track_kinematics'] = pilot_kinematics()
    parts += gear.parts(xp, 'pilota')
    pin = headed_pin(ROLL_PIN_D, 8., 4.2, 1., (1, 0, 0)).translate(cq.Vector(xp + 3., 0, PIN_Z))
    parts.append(_part(pin, 'Perno di rollio pilota', PIN_COLOR, 'pin'))
    return parts


def build_car(vdef: VehicleDef, cx, ft, gear: Gear, index, color=None):
    lead = vdef.role == 'lead'
    color = color or STYLE[vdef.id][0]
    name = vdef.label if lead else f'{vdef.label} {index}'
    b = Body(name, color, 'vehicle_body')
    BODIES[vdef.id](b, cx, ft)
    xs = cx - SET_X
    carriers(b, xs, ft)
    if lead:
        # nose cavity for the rolling pilot truck, then the two lugs of the roll pin
        b.solid('cut', pilot_envelope(cx + PILOT_X - 7.8, cx + HALF_L + 8.), 'Vano carrello pilota')
        shape = b.shape()
        b = Body(name, color, 'vehicle_body')
        b.solid('add', shape, name)
        for x0 in (cx + PILOT_X + 2.8, cx + PILOT_X + 8.8):
            b.solid('add', side(rounded_rect(x0, PIN_Z - 2.9, x0 + 2.2, 42., 1.), -3., 3.), 'Orecchia perno di rollio')
        b.cylinder('cut', (cx + PILOT_X + 2., 0, PIN_Z), (1, 0, 0), ROLL_PIN_D + 2 * ft.press, 10.5, 'Sede perno di rollio')
    parts = [b.part()]
    from .coaster_kinematics import kinematics
    parts[0]['track_kinematics'] = kinematics(vdef)
    parts[0]['vehicle_role'] = vdef.role
    parts += gear.parts(xs, ('testa' if lead else f'carrozza {index}') + ' posteriore')
    for q in parts:
        q['vehicle_unit'] = index
    if lead:
        pilot = build_pilot(ft, gear, STYLE[vdef.id][1] if len(STYLE[vdef.id]) > 1 else color)
        for q in pilot:
            q['vehicle_unit'] = 'pilot'
        parts += pilot
    return parts


class Fit:
    """The fits of the train (per side, mm). Legacy (no ``fits``): the historical values,
    wheel bores at ``clearance``, snug pin seats 0.1, socket 0.2. The running gaps of the
    wheels on the rails (GAP, RW_GAP, GW_GAP) are kinematics, not fits: never scaled."""

    def __init__(self, fits, clearance):
        from ....domain.fits import resolve
        f = resolve(fits, clearance)
        self.loose = f.get('loose')                 # wheel bores, roll-pin bore, pin-head pockets
        self.press = f.get('press', .1)             # axle / pins / roll pin seated in carriers and lugs
        self.snap = f.get('snap', SOCKET_CL)        # ball in the snap-on socket


def build_train(lead: VehicleDef, modules, clearance, options, fits=None):
    ft = Fit(fits, clearance)
    gear = Gear(ft.loose)
    parts = build_car(lead, 0., ft, gear, 0)
    accent = STYLE[lead.id][1] if len(STYLE[lead.id]) > 1 else None
    for i, m in enumerate(modules):
        # modules matching the lead theme keep the lead accent colour; others their own
        own = STYLE[m.id][0]
        color = accent if (lead.id, m.id) in (('classic', 'module_open'), ('dragon', 'module_open')) else own
        parts += build_car(m, -PITCH * (i + 1), ft, gear, i + 1, color)
    return parts
