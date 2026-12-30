"""Run-simulator hooks (``<family>_simkin``) of the car track (see ``track/sim_kinematics.py``).

Reads ``car.py`` / ``car_vehicles.py`` constants (never edits them). A car runs in
the right lane (u = -LANE_U) on the road surface (v = SLAB). The guide pin in the
lane slot fixes the lateral position (front support of a lead car, rear support of
a trailer), the tyres fix the pitch (``pitch_x``); trailers hang on the tow ball
of the vehicle ahead (ball + cup, 3-axis joint). Probes: guide pin depth in the
slot (lift / bottom contact), tyre lift on crests and in valleys. Jumps: the
running line follows the kicker deck, the flight parabola over the gap and the
landing ramp (``car.kicker_frames(flight=True)``).
"""
import numpy as np

from ..sim_kinematics import Coupler, Probe
from . import car as C
from . import car_vehicles as V

PIN_DEPTH = V.PIN_DEPTH              # pin tip below the road (slot bottom 0.8 below it)
PIN_BOTTOM_GAP = C.SLOT_D - PIN_DEPTH
SLOT_PLAY = (C.SLOT_W - V.PIN_D) / 2

PROFILE = dict(
    gravity=False,
    speed=1500.,                     # mm/s: a printed car on a slot track runs 1–3 m/s (loop needs ~1.1)
    flangeless=True,
    min_gap=.5,
    interface=1.5,
    underside_band=C.LANE / 2,
    lane_limit=(-C.WALL_IN, 0.),
    lift_off='error',
    # ball hitch: the cup turns freely about the ball centre, rim limits the tilt (car_vehicles.HITCH_TILT)
    coupler=dict(kind='ball', yaw=60., pitch=V.HITCH_TILT, roll=V.HITCH_TILT, tilt=V.HITCH_TILT, slack=.25,
                 label='Gancio a sfera'),
)


# pieces a hitched convoy cannot run: in the 110 mm loop the hitch would pitch ~56 deg and the
# bodies of neighbouring cars fold into each other; trailers would also drop off the ball upside down
NO_TRAILERS = {'loop': 'Il giro della morte è solo per auto singole: sgancia i rimorchi.'}


# lead vehicles a piece cannot take (verified with the run simulator): the tractor's long low
# body (fifth wheel, tanks) bottoms out and touches the 110 mm loop
NO_LEAD = {('loop', 'truck'): 'Il camion non passa nel giro della morte: è troppo lungo e basso per '
                              'l\'anello di raggio 110 mm (il fondo e la carrozzeria toccano la pista). '
                              'Nel loop usa la coupé o la monoposto.'}


def layout_issues(piece_ids, modules, vehicle=None):
    """Rule checks of a layout for a train with ``modules`` trailers (``vehicle`` =
    dict(lead=..., module=..., modules=...) when known): [(severity, piece_index, message)]."""
    lead = (vehicle or {}).get('lead')
    out = []
    for k, p in enumerate(piece_ids):
        if modules and p in NO_TRAILERS:
            out.append(('error', k, NO_TRAILERS[p]))
        elif (p, lead) in NO_LEAD:
            out.append(('error', k, NO_LEAD[(p, lead)]))
    return out


def split(parts, lead, modules):
    groups, car = [], -1
    for j, p in enumerate(parts):
        if 'track_hitch' in p or car < 0:
            car += 1
            groups.append([])
        groups[min(car, len(groups) - 1)].append(j)
    while len(groups) < 1 + len(modules):
        groups.append([])
    return groups[:1 + len(modules)]


def adjust(cars, ctx):
    lane, road = -C.LANE_U, C.SLAB
    for k, car in enumerate(cars):
        car.lane, car.contact = lane, road
        body = [j for j in car.parts if ctx.parts[j].get('mechanical_role') == 'vehicle_body']
        gx = None
        if body:
            v = np.concatenate([ctx.meshes[j][0] for j in body])
            low = v[v[:, 2] < road - .5]
            if len(low):
                gx = float((low[:, 0].min() + low[:, 0].max()) / 2)
        axles = sorted(car.axles)
        probes = []
        if gx is not None:
            probes.append(Probe(gx, lane, road - PIN_DEPTH, SLOT_PLAY, PIN_DEPTH, PIN_BOTTOM_GAP, 'perno guida nella scanalatura'))
        wy = [abs((ctx.meshes[j][0][:, 1].min() + ctx.meshes[j][0][:, 1].max()) / 2 - lane)
              for j in car.parts if ctx.parts[j].get('mechanical_role') == 'wheel']
        yc = float(np.mean(wy)) if wy else 10.
        for x in axles:
            for sg, side in ((1, 'sinistra'), (-1, 'destra')):
                probes.append(Probe(x, lane + sg * yc, road, float('inf'), 4., .6 + ctx.clearance, f'ruota {side} asse x={x:+.0f}'))
        car.probes = probes
        car.hitch_front = k > 0 and car.front_pivot is not None   # every module has a front eye
        if not car.hitch_front:
            if gx is not None and len(axles) >= 2:
                car.front, car.rear, car.pitch_x = gx, min(axles), max(axles)
                if gx < car.rear + 1:      # guide pin behind the rear axle (unusual): plain axles
                    car.front, car.rear, car.pitch_x = max(axles), min(axles), None
            elif len(axles) >= 2:
                car.front, car.rear = max(axles), min(axles)
        else:
            # trailer: front on the tow pin, guide pin keeps the lane, tyres the pitch
            car.rear = gx if gx is not None else (axles[0] if axles else car.rear)
            car.pitch_x = float(np.mean(axles)) if axles else None
            if car.pitch_x is not None and abs(car.pitch_x - car.rear) < 1.:
                car.pitch_x = None
        if k > 0:
            car.coupler = Coupler(**{**PROFILE['coupler'], 'slack': .25 + ctx.clearance})


def frames(piece, path, options, base):
    """Running frames as ``car.build_piece`` lays the deck (banking about the inner edge)."""
    if piece.id == 'jump_kicker':      # deck, then the flight over the gap onto the landing ramp
        return C.kicker_frames(base, flight=True)
    if piece.id == 'jump_landing':
        return C.landing_frames(base)
    if piece.id == 'pit_lane':
        return base
    return C.banked_frames(path, base)
