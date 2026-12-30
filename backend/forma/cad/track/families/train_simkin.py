"""Run-simulator hooks (``<family>_simkin``) of the toy train (see ``track/sim_kinematics.py``).

Reads the running-gear constants of ``train.py`` / ``train_vehicles.py`` (never
edits them): wheels on the bead top (z = RAIL_TOP), flanges in grooves with
+-1.5 mm lateral play, flange depth = flange radius - tread radius, rigid
chassis (outer axles are the supports, a middle axle is checked for lift / play;
blind drivers are relieved by BLIND_RELIEF and have no lateral constraint).
Coupler: a separate drawbar between two vertical pins PIN_INSET beyond the buffer
beams (or two pivoting magnet arms meeting midway), simulated as a tow bar of
length BAR_LEN between the two pins.
"""
from math import atan, degrees

import numpy as np

from ..sim_kinematics import Coupler, Probe
from . import train as T
from . import train_vehicles as V

PLAY = 1.5                                       # lateral flange play in the groove (train.py)
HOLE_PLAY = (V.BAR_HOLE - V.PIN_D) / 2           # radial play of a drawbar / arm eye on its pin
PIVOT_Z = (V.BAR_Z[0] + V.BAR_Z[1]) / 2
TILT = degrees(atan((V.BAR_HOLE - V.PIN_D) / V.BAR_T))   # ~18.4 deg: an eye binds on its pin
# length play of the coupling: both eyes + the slot (drawbar: one 5 mm slot;
# magnets: two 2.5 mm slotted eyes). The poser keeps the pins' rest spacing along
# the mean car axis, so at straight / curve transitions the pins' lateral offset shows
# up as a bar that should lengthen: up to ~3.4 mm for steam + coaches, ~4.8 mm behind
# the long-nosed diesel on R 180 curves (the real train just rolls).
BAR_SLACK = 2 * HOLE_PLAY + V.BAR_SLOT
MAGNET_SLACK = BAR_SLACK
YAW = 60.    # bodies and buffer beams 2 x PIN_REACH apart clear up to ~80 deg

PROFILE = dict(
    gravity=False,
    speed=180.,
    lat_tol=PLAY,
    up_tol=V.SMALL_FR - V.SMALL_R,
    down_tol=.5,
    min_gap=.4,
    interface=1.2,
    underside_band=T.DECK_W / 2,
    # yaw: the bar turns freely on both pins, YAW keeps the buffer beams clear;
    # pitch / roll: one eye tilts by TILT on its pin (warning), both ends together
    # give 2 x TILT (error, hard = 2); the collar keeps the bar off the tongue (45 deg)
    coupler=dict(kind='bar', yaw=YAW, pitch=round(TILT, 1), roll=round(TILT, 1), slack=round(BAR_SLACK, 2),
                 length=V.BAR_LEN, label='Barra di traino', hard=2.),
)


def split(parts, lead, modules):
    owner = []
    for p in parts:
        name = str(p.get('name', ''))
        k = 0
        for i, m in enumerate(modules):
            if name.startswith(f'{m.label} {i + 1} · '):
                k = i + 1
                break
        owner.append(k)
    return [[j for j, o in enumerate(owner) if o == k] for k in range(1 + len(modules))]


def adjust(cars, ctx):
    coupler = str(ctx.options.get('coupler', 'perno'))
    # coupling points exactly as build_train places the vehicles; the pins are
    # PIN_REACH - PIN_INSET inboard of them
    inset = V.PIN_REACH - V.PIN_INSET
    _, xf, xr = V.vehicle_parts(ctx.lead.id, ctx.clearance, coupler)
    pivots = [(None, xr + inset)]
    rear = xr
    for m in ctx.modules:
        _, f, r = V.vehicle_parts(m.id, ctx.clearance, coupler)
        dx = rear - f
        pivots.append((f + dx - inset, r + dx + inset))
        rear = r + dx
    for k, car in enumerate(cars):
        car.contact = T.RAIL_TOP
        car.lane = 0.
        if len(car.axles) >= 2:
            car.front, car.rear = max(car.axles), min(car.axles)
        f, r = pivots[k] if k < len(pivots) else (None, None)
        car.front_pivot = None if f is None or k == 0 else np.array([f, 0., PIVOT_Z])
        car.rear_pivot = None if r is None or k == len(cars) - 1 else np.array([r, 0., PIVOT_Z])
        # wheels: flanged or blind, tread / flange radius per axle
        probes = []
        for x in car.axles:
            wheels = [j for j in car.parts if ctx.parts[j].get('mechanical_role') == 'wheel'
                      and abs((ctx.meshes[j][0][:, 0].min() + ctx.meshes[j][0][:, 0].max()) / 2 - x) < 2]
            blind = any('senza bordino' in str(ctx.parts[j].get('name', '')) for j in wheels)
            if wheels:
                v = ctx.meshes[wheels[0]][0]
                r_out = (v[:, 2].max() - v[:, 2].min()) / 2
            else:
                r_out = V.SMALL_FR
            depth = V.BIG_FR - V.BIG_R if r_out > V.SMALL_FR + .5 else V.SMALL_FR - V.SMALL_R
            for sg, side in ((1, 'sinistra'), (-1, 'destra')):
                if blind:   # relieved tread: rests BLIND_RELIEF above the bead, nothing to lose when it lifts
                    probes.append(Probe(x, sg * T.GAUGE / 2, T.RAIL_TOP, float('inf'), float('inf'), .5 + ctx.clearance + V.BLIND_RELIEF,
                                        f'ruota {side} asse x={x:+.0f} (senza bordino)'))
                else:
                    probes.append(Probe(x, sg * T.GAUGE / 2, T.RAIL_TOP, PLAY, depth, .5 + ctx.clearance, f'ruota {side} asse x={x:+.0f}'))
        car.probes = probes
        if k > 0 and car.front_pivot is not None and cars[k - 1].rear_pivot is not None:
            magnet = coupler == 'magnete'
            car.coupler = Coupler(**{**PROFILE['coupler'], 'label': 'Bracci magnetici' if magnet else 'Barra di traino',
                                     'slack': round(MAGNET_SLACK if magnet else BAR_SLACK, 2),
                                     'length': float(np.linalg.norm(car.front_pivot - cars[k - 1].rear_pivot))})
