"""Vehicles for the car track: race car, sports coupé, truck and trailing modules.

Vehicle local frame (each body is drawn in it, then placed):
    x forward, y lateral (0 = lane centre), z up with z = 0 on the road surface.
Convoy frame returned to the core (contract): origin on the track centreline at
the deck-underside level of a straight; the convoy runs in the RIGHT lane, i.e.
lateral offset y = -LANE_U (-20 mm), road surface at z = SLAB (6 mm).

Common parts, sized for a 40 mm lane (overall width <= 31 mm):
    wheels   tyre + rim, two separate revolved parts (exact profiles, tread
             groove, dished rim with hub and five lightening pockets)
    axles    separate 3 mm pins; they turn in bores of diameter 3 + 2*clearance
    guide    2.2 mm pin with a round tip, 0.8 mm above the slot bottom
    hitch    standard ball hitch (3-axis joint): every vehicle has a rear tow
             plate (top at z = PLATE_TOP) with a 5 mm ball on a 2.6 mm neck
             (centre at z = BALL_Z); every module has a front drawbar whose end
             is a spherical cup (ball + 2*clearance) resting on the ball from
             above. The cup covers only the top cap of the ball, so the trailer
             yaws freely and pitches / rolls up to HITCH_TILT before its rim
             reaches the neck or the plate.
"""
from math import cos, sin, radians, sqrt
import cadquery as cq

from ..builder import Body, Outline, rounded_rect, rounded_polygon, circle, polygon, as_profile, EPS
from ..family import VehicleDef
from .car import LANE_U, SLAB
from ....domain.fits import resolve

AXLE = 3.
PIN_D = 2.2
PIN_DEPTH = 2.2              # guide pin tip below the road (slot 3 deep: 0.8 left under it)
PLATE_TOP = 11.5             # tow plate 9.5 .. 11.5: clears the deck at the entry of the 110 mm loop
BALL_D = 5.
NECK_D = 2.6
BALL_Z = PLATE_TOP + 3.5     # ball centre = pivot of the hitch
CUP_GAP = .6                 # cup rim above the ball centre (covers the top 76 deg cap)
CUP_R = 4.5                  # drawbar end radius
BAR_TOP = BALL_Z + 4.
HITCH_TILT = 45.             # pitch / roll freedom (rim on the plate at ~58 deg)

TYRE_C = '#24262a'
RIM_C = '#c9ced4'
AXLE_C = '#8e959c'
INTERIOR_C = '#33302e'
DRIVER_C = '#ffd21f'

VEHICLES = [
    VehicleDef('coupe', 'Coupé sportiva', 'Coupé a due porte con coda fastback, abitacolo aperto con sedili e volante, fari incassati.'),
    VehicleDef('f1', 'Monoposto da corsa', 'Formula a ruote scoperte: alettoni anteriore e posteriore, pance laterali, halo e pilota.'),
    VehicleDef('truck', 'Camion (trattore)', 'Motrice cabinata con serbatoi, scarichi verticali, ralla e parafanghi.'),
    VehicleDef('rimorchio', 'Rimorchio a sponde', 'Rimorchio a un asse con pianale, sponde e montanti.', role='module'),
    VehicleDef('roulotte', 'Roulotte', 'Caravan a un asse con finestre, porta, presa d’aria e timone ad A.', role='module'),
    VehicleDef('bisarca', 'Bisarca (trasporto auto)', 'Rimorchio a due piani con asse tandem per trasportare le macchinine.', role='module'),
]


# --- raw solids --------------------------------------------------------------------
def _ext(origin, normal, xdir, profile, h):
    plane = cq.Plane(origin=tuple(map(float, origin)), xDir=xdir, normal=normal)
    face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
    return cq.Solid.extrudeLinear(face, cq.Vector(*normal) * float(h))


def xz(profile, y0, y1):
    """Side-view profile (x, z), from y0 down to y1 (y0 > y1)."""
    return _ext((0, y0, 0), (0, -1, 0), (1, 0, 0), profile, y0 - y1)


def xy(profile, z0, z1):
    return _ext((0, 0, z0), (0, 0, 1), (1, 0, 0), profile, z1 - z0)


def yz(profile, x0, x1):
    return _ext((x0, 0, 0), (1, 0, 0), (0, 1, 0), profile, x1 - x0)


def shell(side, plan, front, width=40., length=200., height=80.):
    """Body as the intersection of side, plan and front views (all exact)."""
    s = xz(side, width / 2, -width / 2)
    s = s.intersect(xy(plan, -height / 2, height))
    if front is not None:
        s = s.intersect(yz(front, -length / 2, length / 2))
    return s.Solids()[0]


def stadium(x0, x1, w):
    """Plan slot from x0 to x1 with round ends of diameter w (x0 < x1)."""
    r = w / 2
    o = Outline((x0, -r))
    o.line(x1, -r).arc_to(x1, r, (x1, 0)).line(x0, r).arc_to(x0, -r, (x0, 0))
    return o.profile()


# --- shared elements -----------------------------------------------------------------
def wheel_parts(name, x, y, r, w, side, press=.05):
    """Tyre and rim of one wheel, centred at (x, y, r); ``side`` +1 left, -1 right.

    ``press``: press fit of the rim bore on the axle (legacy .05, then glued)."""
    axis = (0, side, 0)
    rr = r - 2.                       # rim radius = tyre inner radius
    hw = w / 2
    tyre = Body(f'Pneumatico {name}', TYRE_C, 'wheel')
    g = .35
    prof = rounded_polygon([(rr, -hw), (r, -hw), (r, -g), (r - .45, -g), (r - .45, g), (r, g), (r, hw), (rr, hw)],
                           [0, 1.1, 0, 0, 0, 0, 1.1, 0])
    tyre.revolve('add', (x, y, r), axis, (0, 0, 1), prof, 360, 'Pneumatico')
    rim = Body(f'Cerchio {name}', RIM_C, 'wheel')
    rb = AXLE / 2 + press             # pressed (and glued) on the axle
    hub = AXLE / 2 + .95              # hub size does not follow the fit
    hr = hw - .3
    dish = hr - .8
    rprof = rounded_polygon([(rb, -hr), (rr, -hr), (rr, hr), (rr - .5, hr), (rr - 1.1, dish), (hub, dish), (hub, hr - .2), (rb, hr - .2)],
                            [0, 0, 0, .2, .3, .3, .2, 0])
    rim.revolve('add', (x, y, r), axis, (0, 0, 1), rprof, 360, 'Cerchio')
    rp = (hub + rr - 1.1) / 2
    d = min(1.3, (rr - 1.1 - hub) * .8)
    for k in range(5):
        a = radians(90 + 72 * k)
        cx, cz = x + rp * cos(a), r + rp * sin(a)
        rim.cylinder('cut', (cx, y + side * (dish + EPS), cz), (0, -side, 0), d, .9, 'Alleggerimento cerchio')
    return [tyre, rim]


def axle_part(name, x, z, half):
    a = Body(f'Assale {name}', AXLE_C, 'axle')
    a.cylinder('add', (x, -half, z), (0, 1, 0), AXLE, 2 * half, 'Perno assale')
    return a


def guide_pin(b: Body, x, z_body):
    """Guide pin riding in the lane slot (slot bottom at z = -3)."""
    tip = -PIN_DEPTH + PIN_D / 2
    b.sphere('add', (x, 0, tip), PIN_D, 'Punta perno guida')
    b.cylinder('add', (x, 0, tip), (0, 0, 1), PIN_D, z_body + 1. - tip, 'Perno guida')


def tow_pin(b: Body, x_root, x_pin):
    """Standard rear hitch: tow plate (top at z = PLATE_TOP), neck and ball."""
    b.solid('add', xy(stadium(x_pin, x_root, 6.), PLATE_TOP - 2., PLATE_TOP), 'Barra di traino')
    b.cylinder('add', (x_pin, 0, PLATE_TOP - EPS), (0, 0, 1), NECK_D, BALL_Z - PLATE_TOP + EPS, 'Collo sfera di traino')
    b.sphere('add', (x_pin, 0, BALL_Z), BALL_D, 'Sfera di traino')


def tow_eye(b: Body, x_root, x_eye, clearance, width=4.):
    """Standard front drawbar ending in a spherical cup that rests on the tow ball."""
    z0 = BALL_Z + CUP_GAP
    b.solid('add', xy(rounded_rect(x_root, -width / 2, x_eye, width / 2, 0), z0, BAR_TOP), 'Timone')
    b.solid('add', xy(circle(CUP_R, x_eye, 0), z0, BAR_TOP), 'Testa del timone')
    b.sphere('cut', (x_eye, 0, BALL_Z), BALL_D + 2 * clearance, 'Coppa sferica')


def axle_bore(b: Body, x, z, half, clearance):
    b.cylinder('cut', (x, -half, z), (0, 1, 0), AXLE + 2 * clearance, 2 * half, 'Sede assale')


class Built:
    """A vehicle drawn in its own frame: bodies and hitch points (x)."""

    def __init__(self, bodies, pin_x=None, eye_x=None):
        self.bodies, self.pin_x, self.eye_x = bodies, pin_x, eye_x


def running_gear(name, axles, press=.05):
    """Wheels and axles: ``axles`` = [(x, r, w, y_centre)]."""
    out = []
    for i, (x, r, w, yc) in enumerate(axles):
        tag = f'{name} {i + 1}'
        for side in (1, -1):
            out += wheel_parts(f'{tag} {"sx" if side > 0 else "dx"}', x, side * yc, r, w, side, press)
        out.append(axle_part(tag, x, r, yc + w / 2 - .6))
    return out


# --- lead vehicles -------------------------------------------------------------------
def coupe(f, color='#1f6fd1'):
    b = Body('Coupé sportiva', color, 'vehicle_body')
    # the underside rises towards both ends (approach / departure angles): clears the 110 mm loop
    side = rounded_polygon([(-27, 2.5), (27, 2.5), (38, 6.5), (37.5, 12), (14, 16), (1, 23), (-12, 23.5), (-30, 17), (-37, 15.5),
                            (-37.5, 6.)], [8, 8, 2, 4, 12, 5, 9, 6, 2, 2])
    plan = rounded_polygon([(-37.5, -14), (38, -14), (38, 14), (-37.5, 14)], [6, 9, 9, 6])
    front = rounded_polygon([(-14, 2.5), (14, 2.5), (14, 13), (10.5, 23.5), (-10.5, 23.5), (-14, 13)], [2, 2, 3, 4, 4, 3])
    b.solid('add', shell(side, plan, front), 'Carrozzeria')
    r, xf, xr, yc = 6., 22., -22., 11.4
    for x in (xf, xr):
        for y0 in (15.5, -8.6):
            b.cylinder('cut', (x, y0, r), (0, -1, 0), 2 * 7.2, 6.9, 'Passaruota')
        axle_bore(b, x, r, 9., f.get('loose'))
    # windows: through-cuts leaving A/B/C pillars and the roof
    for poly in ([(9.9, 16.4), (.25, 21.6), (-5, 21.6), (-5, 16.4)], [(-7.5, 16.4), (-7.5, 21.6), (-12.3, 21.6), (-26.7, 16.4)]):
        b.solid('cut', xz(rounded_polygon(poly, .8), 20, -20), 'Finestrino')
    b.solid('cut', yz(rounded_rect(-8.6, 16.4, 8.6, 21.6, 1.2), -27., 14.5), 'Parabrezza e lunotto')
    for sg in (1, -1):
        b.cylinder('cut', (35.4, sg * 9., 9.), (1, 0, 0), 4.6, 6, 'Faro')
        b.cylinder('cut', (-40.5, sg * 9.5, 11.), (1, 0, 0), 4., 4.3, 'Fanale posteriore')
    b.solid('cut', yz(rounded_rect(-6, 5, 6, 8, 1.4), 36.2, 42), 'Calandra')
    guide_pin(b, 25., 2.5)          # just ahead of the front axle: no dip in valleys / loops
    tow_pin(b, -33., -44.)
    # interior: separate dark part sitting on the cabin floor (z = 16.4)
    inside = Body('Interni coupé', INTERIOR_C, 'vehicle_detail')
    z = 16.4
    inside.solid('add', xy(rounded_rect(-19, -8.2, 7, 8.2, 1.5), z, z + .8), 'Pianale')
    for sg in (1, -1):
        inside.solid('add', xy(rounded_rect(-9, sg * 4.3 - 2.8, -3, sg * 4.3 + 2.8, 1.2), z + .8 - EPS, z + 2.2), 'Seduta')
        inside.solid('add', xz(rounded_polygon([(-10.5, z + .8 - EPS), (-8.6, z + .8 - EPS), (-7.6, z + 4.6), (-9.4, z + 4.6)], [0, 0, .7, .7]),
                               sg * 4.3 + 2.6, sg * 4.3 - 2.6), 'Schienale')
    inside.solid('add', xz(rounded_polygon([(4, z + .8 - EPS), (7, z + .8 - EPS), (7, z + 3.2), (4.8, z + 3.2)], [0, 0, .6, .6]), 8.2, -8.2), 'Cruscotto')
    ring = rounded_polygon([(0, -.35), (2.3, -.35), (2.3, .35), (0, .35)], [0, .3, .3, 0])
    sw = Body('tmp')
    sw.revolve('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), ring, 360)
    wheel = sw.adds[0][0].rotate((0, 0, 0), (0, 1, 0), -65).translate((3.2, 4.3, z + 3.4))
    inside.solid('add', wheel, 'Volante')
    inside.cylinder('add', (3.2, 4.3, z + 3.4), (1, 0, -.47), 1., 2.6, 'Piantone')
    return Built([b, inside] + running_gear('coupé', [(xf, r, 5., yc), (xr, r, 5., yc)], f.get('press', legacy=.05)), pin_x=-44.)


def f1(f, color='#e10600'):
    b = Body('Monoposto', color, 'vehicle_body')
    # wheelbase 56 (axles x = 30 / -26) and an underside that rises at both overhangs (high nose,
    # raked front wing): the car clears the concave entry of the 110 mm loop and ramp valleys
    plan = rounded_polygon([(46.5, -2.4), (46.5, 2.4), (20, 4.6), (8, 6), (-14, 6), (-30, 4.5), (-38, 4), (-38, -4), (-30, -4.5),
                            (-14, -6), (8, -6), (20, -4.6)], [2.2, 2.2, 20, 6, 6, 3, 1.5, 1.5, 3, 6, 6, 20])
    side = rounded_polygon([(-38, 5.8), (-30, 3), (34, 3), (47, 7.4), (47, 8.9), (24, 10.4), (10, 12.8), (-2, 13), (-7, 19),
                            (-12, 19), (-38, 10.5)], [1, 3, 3, .6, .7, 10, 3, 3, 2.5, 3, 3])
    front = rounded_polygon([(-6, 3), (6, 3), (6, 11), (3.5, 19.5), (-3.5, 19.5), (-6, 11)], [1.5, 1.5, 3, 2.5, 2.5, 3])
    b.solid('add', shell(side, plan, front), 'Monoscocca')
    pods = shell(rounded_polygon([(-15, 3), (9, 3), (9, 10), (-2, 11.5), (-15, 7)], [0, 1, 2, 6, 2]),
                 rounded_rect(-15, -10.6, 9, 10.6, 3), rounded_rect(-10.6, 3, 10.6, 12, 3.5))
    b.solid('add', pods, 'Pance laterali')
    for sg in (1, -1):
        b.solid('cut', yz(rounded_rect(sg * 8.2 - 1.8, 6.5, sg * 8.2 + 1.8, 9.6, 1.2), 6.5, 10), 'Presa radiatore')
    # front wing: raked main plane (rises toward the tip), flaps and end plates
    b.solid('add', xz(rounded_polygon([(38, 4.2), (46.5, 8.0), (46.5, 9.4), (38, 5.6)], [.3, .3, .3, .3]), 12.9, -12.9),
            'Alettone anteriore')
    for sg in (1, -1):
        ya, yb = sorted((sg * 5., sg * 12.9))
        b.solid('add', xz(rounded_polygon([(38.4, 5.4), (42, 6.95), (42, 8.35), (38.4, 6.8)], [.3, .3, .3, .3]), yb, ya), 'Flap anteriore')
        ya, yb = sorted((sg * 12.5, sg * 13.6))
        b.solid('add', xz(rounded_polygon([(37.5, 4.4), (47, 8.4), (47, 11.5), (37.5, 8.8)], [1, 1, 1.2, 1.2]), yb, ya), 'Paratia alettone')
    # rear wing: airfoil main plane, flap, end plates, pylon
    b.solid('add', xz(rounded_polygon([(-45, 20.4), (-36, 20.9), (-36.6, 22.4), (-45, 22.2)], [.8, .5, .5, .6]), 13.5, -13.5), 'Alettone posteriore')
    b.solid('add', xz(rounded_polygon([(-45.2, 22.0), (-41.5, 22.0), (-42.2, 24.2), (-45.2, 25.)], [.4, .4, .6, .5]), 13.5, -13.5), 'Flap posteriore')
    for sg in (1, -1):
        ya, yb = sorted((sg * 13.1, sg * 14.3))
        b.solid('add', xz(rounded_rect(-46, 12, -35, 26, 2.), yb, ya), 'Paratia posteriore')
    b.solid('add', xz(rounded_polygon([(-41, 9), (-35.5, 9), (-37.5, 20.8), (-41, 20.8)], [0, 0, .5, .5]), 1., -1.), 'Pilone alettone')
    # cockpit, airbox and halo
    b.solid('cut', xy(rounded_rect(-3, -3.4, 9, 3.4, 3.3), 9.5, 30), 'Abitacolo')
    b.cylinder('cut', (-8, 0, 17.), (1, 0, 0), 4.2, 3.5, 'Presa airbox')
    halo = Body('tmp')
    halo.revolve('add', (3, 0, 17), (0, 0, 1), (0, -1, 0), circle(.75, 4.6, 0), 180)
    b.solid('add', halo.adds[0][0], 'Halo')
    for sg in (1, -1):
        b.cylinder('add', (3, sg * 4.6, 11.5), (0, 0, 1), 1.5, 5.5, 'Montante halo')
        b.sphere('add', (3, sg * 4.6, 17), 1.5, 'Giunto halo')
    d = (13.5 - 7.6, 0, 12.2 - 17)
    b.cylinder('add', (7.6, 0, 17), d, 1.5, sqrt(d[0] ** 2 + d[2] ** 2) + .6, 'Puntone halo')
    b.sphere('add', (7.6, 0, 17), 1.5, 'Giunto halo')
    xf, xr = 30., -26.
    axle_bore(b, xf, 6., 6., f.get('loose'))
    axle_bore(b, xr, 7., 7.5, f.get('loose'))
    guide_pin(b, 31.5, 3.)
    tow_pin(b, -36., -46.)       # short tow bar: the ball clears the deck inside the loop
    # driver: separate yellow part, seated on the cockpit floor (z = 9.5)
    drv = Body('Pilota', DRIVER_C, 'vehicle_detail')
    drv.cylinder('add', (3, 0, 9.5), (0, 0, 1), 5.6, 3.2, 'Busto')
    drv.sphere('add', (3, 0, 13.2), 6.6, 'Casco')
    drv.box('cut', 6.2, 0, 13., 2.4, 5.4, 1.6, 'Visiera')
    gear = running_gear('monoposto', [(xf, 6., 4.6, 11.6), (xr, 7., 6., 11.)], f.get('press', legacy=.05))
    return Built([b, drv] + gear, pin_x=-46.)


def truck(f, color='#f2b705'):
    b = Body('Camion', color, 'vehicle_body')
    xf, xr, r, yc = 22., -16., 7., 11.3
    for sg in (1, -1):
        y0, y1 = sorted((sg * 3.6, sg * 7.2))
        b.box('add', 0, (y0 + y1) / 2, 4.5, 72, y1 - y0, 5, 'Longherone')
    for x in (-30, 0, 30):
        b.box('add', x, 0, 5., 3., 14.4 - EPS, 3.5, 'Traversa telaio')
    side = rounded_polygon([(13, 6), (39, 6), (39.5, 31), (36, 37), (13, 37)], [1, 1.5, 4, 4, 3])
    b.solid('add', shell(side, rounded_rect(13, -14, 40, 14, 3), rounded_rect(-14, 6, 14, 38, 5)), 'Cabina')
    for y0 in (15.5, -8.2):
        b.cylinder('cut', (xf, y0, r), (0, -1, 0), 16.6, 7.3, 'Passaruota')
    b.solid('cut', yz(rounded_rect(-11.8, 22, 11.8, 33, 2.), 37.9, 45), 'Parabrezza')
    for sg in (1, -1):
        y0 = 20 if sg > 0 else -13
        b.solid('cut', xz(rounded_rect(27, 22, 36.5, 32, 2.), y0, y0 - 7), 'Finestrino')
        b.solid('cut', yz(rounded_rect(sg * 11.5 - 1.7, 8.2, sg * 11.5 + 1.7, 10.8, 1.), 38.3, 45), 'Faro')
    for k in range(4):
        z = 11 + 2.5 * k
        b.solid('cut', yz(rounded_rect(-8.5, z, 8.5, z + 1.4, .7), 38.4, 45), 'Calandra')
    b.solid('add', yz(rounded_rect(-13.5, 3.8, 13.5, 7.5, 1.5), 38., 41.2), 'Paraurti')
    b.solid('add', shell(rounded_polygon([(14, 36), (30, 36), (24, 41.5), (14, 41.5)], [0, 0, 3, 2]),
                         rounded_rect(14, -12.5, 31, 12.5, 3), rounded_rect(-12.5, 30, 12.5, 41.5, 4)), 'Spoiler cabina')
    for sg in (1, -1):
        b.cylinder('add', (-6, sg * 10.4, 8.), (1, 0, 0), 7., 16., 'Serbatoio')
        b.cylinder('add', (13.2, sg * 12.4, 8.), (0, 0, 1), 3., 32., 'Scarico')
        b.cylinder('add', (13.2, sg * 12.4, 39.6), (0, 0, 1), 3.6, .8, 'Terminale scarico')
        y_out = 14.4 if sg > 0 else -8.4
        b.revolve('add', (xr, y_out, r), (0, -1, 0), (cos(radians(25)), 0, sin(radians(25))),
                  rounded_rect(8.4, 0, 9.6, 6., .4), 130, 'Parafango')
        y0, y1 = sorted((sg * 6.8, sg * 8.1))
        b.box('add', xr, (y0 + y1) / 2, 8., 2., y1 - y0, 8.6, 'Staffa parafango')
        y0, y1 = sorted((sg * 6.8, sg * 9.6))
        b.box('add', xr, (y0 + y1) / 2, 15.6, 2., y1 - y0, 1.2, 'Staffa parafango')
    b.cylinder('add', (-14, 0, 9.5 - EPS), (0, 0, 1), 16., 2., 'Ralla')
    b.box('cut', -18.5, 0, 9.4, 9., 3.2, 2.4, 'Gola ralla')
    for x in (xf, xr):
        axle_bore(b, x, r, 8.2, f.get('loose'))
    guide_pin(b, 26., 6.)
    b.box('add', -31., 0, 5., 5., 6., PLATE_TOP - 6., 'Supporto gancio')
    tow_pin(b, -33., -42.)
    return Built([b] + running_gear('camion', [(xf, r, 5.4, yc), (xr, r, 5.4, yc)], f.get('press', legacy=.05)), pin_x=-42.)


# --- modules -------------------------------------------------------------------------
def rimorchio(f, tag=''):
    b = Body(f'Rimorchio{tag}', '#ff7a1a', 'vehicle_body')
    b.solid('add', xy(rounded_rect(-28, -14, 24, 14, 2.), 13., 15.), 'Pianale')
    for sg in (1, -1):
        y0, y1 = sorted((sg * 12.4, sg * 14.))
        b.box('add', -2, (y0 + y1) / 2, 15. - EPS, 52, y1 - y0, 6.5, 'Sponda')
        for k in range(6):
            ya, yb = sorted((sg * (14. - .3), sg * 14.8))
            b.box('add', -24.5 + k * 9.8, (ya + yb) / 2, 13., 1.6, yb - ya, 8.5, 'Montante')
    b.solid('add', yz(rounded_polygon([(-14, 15 - EPS), (14, 15 - EPS), (14, 24), (-14, 24)], [0, 0, 2.5, 2.5]), 22.4, 24.), 'Sponda anteriore')
    b.box('add', -27.2, 0, 15. - EPS, 1.6, 28, 6.5, 'Sponda posteriore')
    b.box('add', -1, 0, 4., 52., 6., 9. + EPS, 'Trave centrale')
    axle_bore(b, -6., 6., 8.6, f.get('loose'))
    tow_eye(b, 20., 38., f.get('snap'))
    tow_pin(b, -24., -36.)
    guide_pin(b, -2., 4.)          # next to the axle: hardly any dip on crests
    return Built([b] + running_gear(f'rimorchio{tag}', [(-6., 6., 4.6, 11.4)], f.get('press', legacy=.05)), pin_x=-36., eye_x=38.)


def roulotte(f, tag=''):
    b = Body(f'Roulotte{tag}', '#f3ead2', 'vehicle_body')
    side = rounded_polygon([(-30, 9), (28, 9), (32, 14), (27, 33), (-26, 34), (-31, 28)], [3, 3, 4, 9, 6, 5])
    b.solid('add', shell(side, rounded_rect(-31.5, -14, 32.5, 14, 4), rounded_rect(-14, 9, 14, 36, 5)), 'Cellula')
    for y0 in (15.5, -8.8):
        b.cylinder('cut', (-2, y0, 6.), (0, -1, 0), 14.8, 6.7, 'Passaruota')
    for sg in (1, -1):
        y0 = 20 if sg > 0 else -13.2
        for x0, x1 in ((8, 22), (-24, -12)):
            b.solid('cut', xz(rounded_rect(x0, 20, x1, 28, 2.), y0, y0 - 6.8), 'Finestra')
        y0 = 20 if sg > 0 else -13.6
        b.solid('cut', xz(rounded_rect(-33, 16.5, 34, 17.6, 0), y0, y0 - 6.4), 'Filetto decorativo')
    b.solid('cut', yz(rounded_rect(-11, 20, 11, 27, 2.), 28., 40.), 'Finestra panoramica')
    b.solid('cut', xz(rounded_rect(-8, 11, 0, 30, 2.), -13.4, -20), 'Porta')
    b.solid('cut', xz(rounded_rect(-6.5, 22, -1.5, 28, 1.2), -12.8, -20), 'Oblò porta')
    b.solid('add', xy(rounded_rect(-6, -5, 4, 5, 2.), 32., 36.), 'Presa d’aria')
    b.box('add', -2, 0, 4., 12., 6., 5. + EPS, 'Supporto asse')
    b.box('add', -28.5, 0, 6.5, 5., 6., 3.5, 'Supporto gancio')
    b.solid('add', xy(polygon([(24, -7), (40, -2), (40, 2), (24, 7)]), BALL_Z + CUP_GAP, BAR_TOP), 'Timone ad A')
    tow_eye(b, 38., 44., f.get('snap'))
    tow_pin(b, -28., -38.)
    axle_bore(b, -2., 6., 8.6, f.get('loose'))
    guide_pin(b, 2., 4.)
    return Built([b] + running_gear(f'roulotte{tag}', [(-2., 6., 4.4, 11.3)], f.get('press', legacy=.05)), pin_x=-38., eye_x=44.)


def bisarca(f, tag=''):
    b = Body(f'Bisarca{tag}', '#c3ccd6', 'vehicle_body')
    b.solid('add', xy(rounded_rect(-46, -14, 40, 14, 2.), 13., 15.), 'Piano inferiore')
    b.solid('add', xy(rounded_rect(-46, -14, 40, 14, 2.), 42., 44.), 'Piano superiore')
    b.solid('cut', xy(rounded_rect(-40, -4.5, 34, 4.5, 4.5), 41.5, 44.5), 'Feritoia piano superiore')
    for x in (-44, -15, 14, 38):
        for sg in (1, -1):
            y0, y1 = sorted((sg * 12.4, sg * 14.))
            b.box('add', x, (y0 + y1) / 2, 15. - EPS, 2., y1 - y0, 27. + 2 * EPS, 'Montante')
        b.box('add', x, 0, 40.5, 2., 28., 1.5 + EPS, 'Traversa')
    for sg in (1, -1):
        y0, y1 = sorted((sg * 12.4, sg * 14.))
        b.box('add', -3, (y0 + y1) / 2, 44. - EPS, 86, y1 - y0, 2.5, 'Parapetto')
    b.box('add', -1, 0, 4., 90., 6., 9. + EPS, 'Trave centrale')
    for x in (-26., -40.):
        axle_bore(b, x, 6., 8.6, f.get('loose'))
    b.box('add', 38., 0, 13. - EPS, 8., 6., BAR_TOP - 13. + EPS, 'Attacco timone')
    tow_eye(b, 40., 56., f.get('snap'))
    tow_pin(b, -44., -54.)
    guide_pin(b, -33., 4.)
    return Built([b] + running_gear(f'bisarca{tag}', [(-26., 6., 4.6, 11.4), (-40., 6., 4.6, 11.4)], f.get('press', legacy=.05)), pin_x=-54., eye_x=56.)


BUILDERS = {'coupe': coupe, 'f1': f1, 'truck': truck, 'rimorchio': rimorchio, 'roulotte': roulotte, 'bisarca': bisarca}


def build_convoy(lead: VehicleDef, modules, clearance, options, fits=None):
    """Lead in the right lane (y = -LANE_U) heading +X, modules hitched behind toward -X.

    ``fits``: loose axle bores, snap ball-hitch cups, press rims (None = legacy ``clearance``)."""
    f = resolve(fits, clearance)
    color = options.get('color')
    lead_b = BUILDERS[lead.id](f, **({'color': str(color)} if color else {}))
    y, z = -LANE_U, SLAB

    def emit(built, x0, role):
        out = []
        for i, body in enumerate(built.bodies):
            p = body.part((x0, y, z))
            p['vehicle_role'] = role
            if i == 0:
                hitch = {}
                # both pivots at the ball centre: the cup turns about it on every axis
                if built.pin_x is not None:
                    hitch['rear_pin'] = [x0 + built.pin_x, y, z + BALL_Z]
                if built.eye_x is not None:
                    hitch['front_eye'] = [x0 + built.eye_x, y, z + BALL_Z]
                p['track_hitch'] = hitch
            out.append(p)
        return out
    parts = emit(lead_b, 0., 'lead')
    pin = lead_b.pin_x
    for k, m in enumerate(modules):
        mb = BUILDERS[m.id](f, tag=f' {k + 1}')
        x0 = pin - mb.eye_x
        parts += emit(mb, x0, 'module')
        pin = x0 + mb.pin_x
    return parts
