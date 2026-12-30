"""Run-simulator hooks (``<family>_simkin``) of the roller coaster (see ``track/sim_kinematics.py``).

Reads ``coaster_vehicles.py`` (never edits it; it may still be evolving, so every
constant has a fallback). Each wheel assembly clamps both tubular rails: running
wheels on top (contact = rail top), guide wheels outside the rails (lateral gap),
up-stop wheels below (lift gap). The lead car rides on two rigid assemblies;
every module has one assembly at its rear and hangs at the front on the ball of
the car ahead (ball + clevis + vertical pin in a flared bore: free yaw, pitch and
roll limited by the cone of the bore). Gravity driven: chain lift, station, brakes.
"""
import math
import re

import numpy as np

from ..sim_kinematics import Coupler, Probe

try:
    from . import coaster_vehicles as V
    RAIL_U, RAIL_V, RAIL_R = V.RAIL_U, V.RAIL_V, V.RAIL_R
    GAP = getattr(V, 'GAP', .3)
    GUIDE_DX = getattr(V, 'GUIDE_DX', 6.)
    BALL_DX, BALL_Z, BALL_D = getattr(V, 'BALL_DX', 32.), getattr(V, 'BALL_Z', 28.), getattr(V, 'BALL_D', 6.4)
    CPIN_D = getattr(V, 'CPIN_D', 2.4)
    SET_X = getattr(V, 'SET_X', 14.)
    RW_GAP = getattr(V, 'RW_GAP', GAP)
    FRONT_DX = getattr(V, 'FRONT_DX', BALL_DX)
    COUPLER_YAW = getattr(V, 'COUPLER_YAW', 60.)
    COUPLER_FLARE = getattr(V, 'COUPLER_FLARE', None)
    COUPLER_CONE = getattr(V, 'COUPLER_CONE', COUPLER_FLARE)
    GW_GAP = getattr(V, 'GW_GAP', GAP)
    PILOT_X, PIN_Z, PILOT_ROLL = getattr(V, 'PILOT_X', None), getattr(V, 'PIN_Z', None), getattr(V, 'PILOT_ROLL', 180.)
except Exception:   # pragma: no cover - vehicles module being rewritten
    RAIL_U, RAIL_V, RAIL_R, GAP, GUIDE_DX = 13., 22., 2.5, .3, 6.
    BALL_DX, BALL_Z, BALL_D, CPIN_D, SET_X = 32., 28., 6.4, 2.4, 14.
    RW_GAP, FRONT_DX, COUPLER_YAW, COUPLER_FLARE = .3, 32., 60., None
    COUPLER_CONE, GW_GAP, PILOT_X, PIN_Z, PILOT_ROLL = None, .3, None, None, 180.

PROFILE = dict(
    gravity=True,
    friction=.03,
    launch=250.,
    chain=150.,
    brake=200.,
    lift_off='info',          # up-stop wheels hold the train on negative g
    min_gap=.4,
    interface=1.2,
    underside_band=RAIL_U + RAIL_R,
    underside_strips=[(-RAIL_U - RAIL_R, -RAIL_U + RAIL_R), (RAIL_U - RAIL_R, RAIL_U + RAIL_R)],
    coupler=dict(kind='ball', yaw=None, pitch=None, roll=None, tilt=None, slack=.3, cone=COUPLER_CONE, label='Sfera di aggancio'),
)


def split(parts, lead, modules):
    n = 1 + len(modules)
    owner = []
    pats = [(i + 1, re.compile(rf'^{re.escape(m.label)} {i + 1}$')) for i, m in enumerate(modules)]
    for p in parts:
        name = str(p.get('name', ''))
        k = 0
        m = re.search(r'carrozza (\d+)', name) or re.search(r'aggancio (\d+)', name)
        if m:
            k = int(m.group(1))
        else:
            for i, pat in pats:
                if pat.match(name):
                    k = i
        owner.append(min(k, n - 1))
    return [[j for j, o in enumerate(owner) if o == k] for k in range(n)]


def adjust(cars, ctx):
    """Lead: the rear assembly locks the roll; at the front it rests on the pilot truck,
    which rolls freely on its pin (its wheels are probed in the truck's roll, its parts are
    not posed with the lead body). Modules: one assembly at the rear, front on the ball
    (snap-on socket: free roll, cone COUPLER_CONE between the car axes).
    Merged with the coaster agent's proposal (coaster redesign, Dec 2026)."""
    c = ctx.clearance
    top = RAIL_V + RAIL_R
    for k, car in enumerate(cars):
        car.lane, car.contact = 0., top
        axles = sorted(car.axles)
        pilot = None
        if k == 0 and len(axles) >= 2:
            car.front, car.rear = axles[-1], axles[0]
            pilot = _pilot(car, ctx)
            if pilot is not None:
                car.roll_from = 'rear'
                car.front_z = pilot['z']          # the lead rests on the truck's roll pin
                p = car.points
                truck = (p[:, 0] >= pilot['x'] - 8.) & (p[:, 2] <= pilot['z'] + 4.2)
                car.points = p[~truck]
                if len(car.under):
                    car.under = car.under[car.under[:, 0] < pilot['x'] - 8.]
        else:
            car.rear = axles[0] if axles else car.rear
        cx = car.rear + SET_X
        if k > 0:
            car.hitch_front = True
            car.front = cx + FRONT_DX
            car.front_pivot = np.array([cx + FRONT_DX, 0., BALL_Z])
            car.coupler = Coupler(kind='ball', yaw=None, pitch=None, roll=None, tilt=None, slack=.3,
                                  cone=COUPLER_CONE, label='Sfera di aggancio')
        if k < len(cars) - 1:
            car.rear_pivot = np.array([cx - BALL_DX, 0., BALL_Z])
        stations = [(car.rear, {}, 'ruota')]
        if pilot is not None:
            stations.append((pilot['x'], dict(pivot_z=pilot['z'], max_roll=pilot['max_roll']), 'carrello pilota'))
        elif k == 0 and len(axles) >= 2:      # rigid lead (older vehicles): both assemblies
            stations.append((car.front, {}, 'ruota'))
        probes = []
        for xs, extra, where in stations:
            for sg, side in ((1, 'sinistra'), (-1, 'destra')):
                probes.append(Probe(xs, sg * RAIL_U, top, float('inf'), RW_GAP + c + .5, GAP + c,
                                    f'{where} portante {side} x={xs:+.0f}', **extra))
                probes.append(Probe(xs, sg * RAIL_U, RAIL_V, GW_GAP + c, float('inf'), float('inf'),
                                    f'{where} laterale {side} x={xs:+.0f}', **extra))
        car.probes = probes


def _pilot(car, ctx):
    """Pilot truck of the lead ({x, z, max_roll}) from its ``track_kinematics`` metadata
    (coaster_kinematics.pilot_kinematics), or None for a rigid car."""
    for j in car.parts:
        meta = ctx.parts[j].get('track_kinematics') or {}
        if meta.get('kind') == 'pilot' and meta.get('roll_pin'):
            pin = meta['roll_pin']
            return dict(x=float((meta.get('axles') or [PILOT_X if PILOT_X is not None else car.front])[0]),
                        z=float(pin.get('z', PIN_Z or 0.)), max_roll=float(pin.get('max_roll', PILOT_ROLL)))
    return None


def frames(piece, path, options, base):
    """Running frames exactly as ``coaster.build_piece`` sweeps the rails (heartline roll)."""
    from .coaster import coaster_frames
    return coaster_frames(path, options, base)
