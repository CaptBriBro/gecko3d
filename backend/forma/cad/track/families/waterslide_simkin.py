"""Run-simulator hooks (``<family>_simkin``) of the waterslide (see ``track/sim_kinematics.py``).

Reads ``waterslide.py`` / ``waterslide_vehicles.py`` (never edits them). Riders slide
in the round channel: each rider rests on two contact points on the channel floor
(front and rear of its inflatable), trailing riders are pulled by a tow bar with a
pin at each end (length HITCH). Gravity driven: start tower launch, friction,
pools / basins brake. Dynamic checks: lift-off on crests and wall climb in curves
(open channels only: closed tubes cannot be left).
"""
import numpy as np

from ..sim_kinematics import Coupler
from . import waterslide as W
from . import waterslide_vehicles as V

PROFILE = dict(
    gravity=True,
    friction=.04,
    launch=300.,               # riders push off from the start basin
    brake=120.,
    flangeless=True,
    lift_off='error',
    climb=(45., 70.),
    # round channel: riders roll about its axis (sideways shift + wall climb) in the pose
    channel=dict(axis=W.VC, limit=70.),
    min_gap=.4,
    interface=2.,
    underside_band=1.,
    # two pin joints: twice the angular play of one
    coupler=dict(kind='bar', yaw=110., pitch=30., roll=30., slack=.35, label='Barra di traino'),
)


def frames(piece, path, options, base):
    """Slide surface frames as ``waterslide.build_piece`` sweeps the channel."""
    return W.slide_frames(base, path)


# A rigid hull of half length b on two contact stations at +-a over a channel of curvature k:
# on a crest its middle sinks k a^2 / 2 below the surface, in a valley its ends sink
# k (b^2 - a^2) / 2. a = b / sqrt(2) halves the worst case of contacts at the very ends (long
# rafts used to "touch" the round walls on every gentle crest of a drop).
_BALANCE = 2 ** -.5


def _half(vid, car):
    if vid in ('ring_rider', 'ring_trailer'):
        return V.RR
    if vid == 'raft_duo':
        return (V.RAFT_A[vid] + V.RR) * _BALANCE
    if vid == 'raft_trailer':
        return (V.RAFT_A[vid] + V.RR) * _BALANCE
    return max(5., car.length / 2 - 14.)


def _riders(vid):
    return 2 if vid == 'raft_duo' else 1


def split(parts, lead, modules):
    """Parts per car as ``waterslide_vehicles.build_train`` emits them: lead = body + riders,
    module = tow bar + body + riders (the two-seat raft carries two riders)."""
    n0 = 1 + _riders(lead.id)
    groups = [list(range(min(n0, len(parts))))]
    j = len(groups[0])
    for m in modules:
        n = 2 + _riders(m.id)
        groups.append(list(range(j, min(j + n, len(parts)))))
        j += n
    if j < len(parts):
        groups[-1] += list(range(j, len(parts)))
    return groups


def adjust(cars, ctx):
    zc = V.rest_height(ctx.clearance)
    pin_z = zc + V.LUG_T / 2 + 1.
    centres = [0.]
    f0, r0 = V._pins(ctx.lead.id)
    rear_pin = r0
    for m in ctx.modules:
        f, r = V._pins(m.id)
        cx = rear_pin - V.HITCH - f
        centres.append(cx)
        rear_pin = cx + r
    for k, car in enumerate(cars):
        vid = ctx.vdef(k).id
        cx = centres[k] if k < len(centres) else car.center[0]
        if vid == 'sled_mat':   # asymmetric (curled nose): centre of the mat body
            body = [j for j in car.parts if ctx.parts[j].get('mechanical_role') == 'vehicle']
            if body:
                v = ctx.meshes[body[0]][0]
                cx = float((v[:, 0].min() + v[:, 0].max()) / 2)
        h = _half(vid, car)
        car.front, car.rear = cx + h, cx - h
        car.lane, car.contact = 0., W.FLOOR
        car.hitch_front = False
        car.probes = []
        f, r = V._pins(vid)
        base = centres[k] if k < len(centres) else cx
        car.front_pivot = np.array([base + f, 0., pin_z]) if k > 0 else None
        car.rear_pivot = np.array([base + r, 0., pin_z]) if k < len(cars) - 1 else None
        if k > 0:
            car.coupler = Coupler(**{**PROFILE['coupler'], 'length': V.HITCH, 'slack': .35 + ctx.clearance})
