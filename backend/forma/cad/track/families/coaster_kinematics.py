"""Kinematics of the coaster trains: simulator metadata and a sampled rigid-body
traverse check along any chain of coaster pieces.

Model (mm; car-local axes x forward, y left, z up, z = 0 deck underside; the rail
centres are at y = +-RAIL_U, z = RAIL_V):
    * every assembly clamps both rails at one station x (running wheel above, up-stop
      below, guide outside): it locks the car's roll to the track there and lets the
      car pitch and yaw about the station within the wheel play;
    * every car has one assembly fused at x = -SET_X;
    * a module hangs at the front (x = +FRONT_DX, z = BALL_Z) on the ball of the car
      ahead (x = -BALL_DX): snap-on socket, free roll, tilt up to COUPLER_CONE;
    * the lead car rests at the front on the pilot truck through a roll pin along x at
      (y = 0, z = PIN_Z): the truck follows the car in yaw and pitch, rolls freely
      (up to PILOT_ROLL) and clamps the rails at x = +PILOT_X.
The check places the train exactly (no dynamics) and measures at every assembly the
distance between each wheel and the rail (skew-line distance of the wheel axis and the
local rail axis, minus both radii). The car may float within the play, so it reports the
vertical margin min(running) + min(up-stop) and the lateral margin guide(left) +
guide(right); both must stay >= 0. It also reports the pilot roll, the coupler tilt and
the gap between neighbouring car-body envelopes (rounded boxes).
A sampled geometric check, not a dynamic or continuous-collision simulation.
"""
from __future__ import annotations
import math
import numpy as np

from . import coaster_vehicles as V

CONTACT = 'rail+upstop'


def kinematics(vdef) -> dict:
    """Simulator metadata for one car type, car-local coordinates (see the module doc)."""
    lead = vdef.role == 'lead'
    coupler = {'joint': 'ball_socket', 'rear': [-V.BALL_DX, V.BALL_Z],
               'max_yaw': V.COUPLER_CONE, 'max_pitch': V.COUPLER_CONE, 'max_roll': 180.,
               'max_tilt': V.COUPLER_CONE}
    if not lead:
        coupler['front'] = [V.FRONT_DX, V.BALL_Z]
    out = {
        'axles': [-V.SET_X],                         # rigid assembly of the body (x)
        'guide_stations': [-V.SET_X],
        'contact': CONTACT,
        'coupler': coupler,
        'ride_height': V.RW_Z,                       # running-wheel axle above the deck underside
        'pitch': V.PITCH,                            # car-centre spacing in a straight train
        'rail': {'gauge': 2 * V.RAIL_U, 'height': V.RAIL_V, 'radius': V.RAIL_R},
        'play': {'lateral': V.GW_GAP, 'up': V.RW_GAP, 'down': V.GAP},
        'body': {'length': V.CAR_L, 'width': V.CAR_W, 'corner_radius': V.CAR_R,
                 'z': [V.SKIRT_Z, V.DECK_TOP]},
    }
    if lead:
        out['front_support'] = {'kind': 'pilot_roll_pin', 'x': V.PILOT_X, 'pin_z': V.PIN_Z,
                                'max_roll': V.PILOT_ROLL}
        out['axles_all'] = [V.PILOT_X, -V.SET_X]     # pilot station + rear assembly
    return out


def pilot_kinematics() -> dict:
    """Metadata of the lead car's pilot truck (lead coordinates)."""
    return {'axles': [V.PILOT_X], 'contact': CONTACT, 'kind': 'pilot',
            'roll_pin': {'x': [V.PILOT_X + 2.8, V.PILOT_X + 11.], 'z': V.PIN_Z, 'max_roll': V.PILOT_ROLL},
            'play': {'lateral': V.GW_GAP, 'up': V.RW_GAP, 'down': V.GAP}}


# --- track as a continuous curve ------------------------------------------------------
class Track:
    """Deck frames of a chain of coaster pieces, as functions of arc length."""

    def __init__(self, piece_ids, family=None):
        from ..path import frames as path_frames, end_pose, compose, EndPose
        from ....domain.track import TrackPath
        from . import coaster as C
        fam = family or C.FAMILY
        pose = EndPose(0., 0., 0., 0.)
        P, T, U, L, S = [], [], [], [], []
        s0 = 0.
        for pid in piece_ids:
            path = TrackPath.model_validate(fam.piece(pid).path)
            fr = C.coaster_frames(path, {}, path_frames(path))
            c, s = math.cos(math.radians(pose.yaw)), math.sin(math.radians(pose.yaw))
            Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            off = np.array([pose.x, pose.y, pose.z])
            for k, f in enumerate(fr):
                if P and k == 0:
                    continue
                P.append(Rz @ np.array(f.p) + off)
                T.append(Rz @ np.array(f.t))
                U.append(Rz @ np.array(f.u))
                L.append(Rz @ np.array(f.l))
                S.append(s0 + f.s)
            s0 += fr[-1].s
            pose = compose(pose, end_pose(path))
        self.P, self.T, self.U, self.L = map(np.array, (P, T, U, L))
        self.S = np.array(S)
        self.length = s0

    def frame(self, s):
        s = min(max(s, 0.), self.length)
        i = int(np.clip(np.searchsorted(self.S, s) - 1, 0, len(self.S) - 2))
        a = (s - self.S[i]) / (self.S[i + 1] - self.S[i])
        p = self.P[i] * (1 - a) + self.P[i + 1] * a
        u = _unit(self.U[i] * (1 - a) + self.U[i + 1] * a)
        t = _unit(self.T[i] * (1 - a) + self.T[i + 1] * a)
        lat = _unit(np.cross(u, t))
        u = np.cross(t, lat)
        return p, t, u, lat

    def rail(self, side, s_from, s_to, step=1.):
        ss = np.arange(s_from, s_to + step, step)
        out = []
        for s in ss:
            p, t, u, lat = self.frame(s)
            out.append(p + side * V.RAIL_U * lat + V.RAIL_V * u)
        return np.array(out)


def _unit(v):
    return v / np.linalg.norm(v)


class Pose:
    def __init__(self, R, o):
        self.R, self.o = R, o                     # columns: car x, y, z in world

    def world(self, q):
        return self.o + self.R @ np.asarray(q, float)

    def local(self, w):
        return self.R.T @ (np.asarray(w, float) - self.o)


def _arc_behind(track, point, dist, s_hi, s_lo, v=0.):
    """Largest s in [s_lo, s_hi] with |hub(s) - point| == dist, approached from behind."""
    def f(s):
        p, t, u, lat = track.frame(s)
        return np.linalg.norm(p + v * u - point) - dist
    ss = np.arange(s_lo, s_hi + 1e-9, 1.)
    if len(ss) < 2:
        return None
    vals = [f(s) for s in ss]
    # the last crossing from outside (f > 0) to inside, scanning forward
    k = None
    for i in range(len(ss) - 1):
        if vals[i] > 0 >= vals[i + 1]:
            k = i
    if k is None:
        return None
    a, b = ss[k], ss[k + 1]
    for _ in range(40):
        m = (a + b) / 2
        if f(m) > 0:
            a = m
        else:
            b = m
    return (a + b) / 2


def _hub(track, s):
    """Track point midway between the rails (the point an assembly clamps) and frame."""
    p, t, u, lat = track.frame(s)
    return p + V.RAIL_V * u, t, u, lat



def _frame_map(d_loc, e, up):
    """Rotation taking the car-local vector d_loc onto the world direction e, with the
    car's up as close as possible to `up` (roll locked by an assembly)."""
    a = _unit(np.asarray(d_loc, float))
    zl = np.array([0., 0., 1.])
    b = _unit(zl - np.dot(zl, a) * a)
    Lm = np.column_stack([a, b, np.cross(a, b)])
    aw = _unit(e)
    bw = _unit(up - np.dot(up, aw) * aw)
    W = np.column_stack([aw, bw, np.cross(aw, bw)])
    return W @ Lm.T


def _rx(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def place_train(track, s_pilot, modules):
    """Poses of the pilot truck, the lead car and `modules` cars.

    Returns [(pose, stations, kind, roll)]: stations = [(local x, arc length)]; the
    pilot's local x = 0 is its station (lead x = PILOT_X); roll = pilot roll (rad)."""
    A_loc = np.array([-V.SET_X, 0., V.RAIL_V])
    F, _, up_p, _ = _hub(track, s_pilot)
    phi, R, A, sr = 0., None, None, None
    for _ in range(10):
        h = V.PIN_Z - V.RAIL_V
        H = np.array([V.PILOT_X, h * math.sin(phi), V.PIN_Z - h * math.cos(phi)])
        d = H - A_loc
        sr = _arc_behind(track, F, np.linalg.norm(d), s_pilot, max(0., s_pilot - 3 * V.PITCH), V.RAIL_V)
        if sr is None:
            return None
        A, _, ur, _ = _hub(track, sr)
        R = _frame_map(d, F - A, ur)
        v = R.T @ up_p
        phi_new = math.atan2(-v[1], v[2])
        done = abs(phi_new - phi) < 1e-8
        phi = phi_new
        if done:
            break
    lead = Pose(R, A - R @ A_loc)
    Rp = R @ _rx(phi)
    pilot = Pose(Rp, F - Rp @ np.array([0., 0., V.RAIL_V]))
    out = [(pilot, [(0., s_pilot)], 'pilot', phi), (lead, [(-V.SET_X, sr)], 'lead', 0.)]
    d_mod = np.array([V.FRONT_DX + V.SET_X, 0., V.BALL_Z - V.RAIL_V])
    sm = sr
    for _ in range(modules):
        B = out[-1][0].world((-V.BALL_DX, 0., V.BALL_Z))
        sm = _arc_behind(track, B, np.linalg.norm(d_mod), sm + V.PITCH, max(0., sm - 3 * V.PITCH), V.RAIL_V)
        if sm is None:
            return None
        Am, _, um, _ = _hub(track, sm)
        Rm = _frame_map(d_mod, B - Am, um)
        out.append((Pose(Rm, Am - Rm @ A_loc), [(-V.SET_X, sm)], 'module', 0.))
    return out


def unit_transform(pose, kind, index):
    """4x4 matrix taking a part from the straight build pose (lead centre at x = 0,
    module i at x = -PITCH * i) to the placed pose."""
    x0 = V.PILOT_X if kind == 'pilot' else -V.PITCH * index
    u, _, vt = np.linalg.svd(pose.R)
    R = u @ vt                                   # exactly orthonormal (CAD transforms insist)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = pose.o - R @ np.array([x0, 0., 0.])
    return M


def transform_shape(shape, M):
    """A CAD shape moved by the rigid 4x4 matrix M (see unit_transform)."""
    import cadquery as cq
    from OCP.gp import gp_Trsf
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    t = gp_Trsf()
    t.SetValues(*[float(M[r, c]) for r in range(3) for c in range(4)])
    return cq.Shape.cast(BRepBuilderAPI_Transform(shape.wrapped, t, True).Shape())


def _skew(p, a, q, d):
    """Distance between the lines p + t a and q + s d."""
    n = np.cross(a, d)
    nn = np.linalg.norm(n)
    if nn < 1e-9:
        return np.linalg.norm(np.cross(q - p, a)) / np.linalg.norm(a)
    return abs(np.dot(q - p, n)) / nn


def wheel_margins(track, pose, xc, s_near):
    """(vertical margin, lateral margin, detail) of the assembly at local x = xc."""
    det = {}
    ey, ez = np.array([0., 1., 0.]), np.array([0., 0., 1.])
    for side in (1, -1):
        pts = np.array([pose.local(q) for q in track.rail(side, s_near - 10, s_near + 10, .5)])
        xs = pts[:, 0]
        k = None
        for i in range(len(xs) - 1):
            if (xs[i] - xc) * (xs[i + 1] - xc) <= 0 and xs[i] != xs[i + 1]:
                k = i
                break
        if k is None:
            return -1e9, -1e9, {'missing': side}
        a = (xc - xs[k]) / (xs[k + 1] - xs[k])
        Q = pts[k] * (1 - a) + pts[k + 1] * a
        d = _unit(pts[min(k + 2, len(pts) - 1)] - pts[max(k - 1, 0)])
        det[('run', side)] = _skew(np.array([xc, side * V.RAIL_U, V.RW_Z]), ey, Q, d) - V.RW_R - V.RAIL_R
        det[('up', side)] = _skew(np.array([xc, side * V.UW_Y, V.UW_Z]), ey, Q, d) - V.UW_R - V.RAIL_R
        det[('guide', side)] = _skew(np.array([xc, side * V.GW_Y, V.GW_Z]), ez, Q, d) - V.GW_R - V.RAIL_R
    vert = min(det[('run', 1)], det[('run', -1)]) + min(det[('up', 1)], det[('up', -1)])
    lat = det[('guide', 1)] + det[('guide', -1)]
    return vert, lat, det


def _envelope_gap(pa, pb):
    """Smallest distance from the rear face corners/edges of car a to the front of car b
    (rounded-box envelopes of the bodies, sampled on their facing ends)."""
    hl, hw, r = V.HALF_L, V.HALF_W, V.CAR_R
    zs = np.linspace(V.SKIRT_Z, V.DECK_TOP, 5)
    def outline(sign):
        pts = []
        for k in range(13):                      # corner arcs and the end face
            th = math.pi / 2 * k / 12
            for sy in (1, -1):
                pts.append((sign * (hl - r + r * math.sin(th)), sy * (hw - r + r * math.cos(th))))
        for yy in np.linspace(-hw + r, hw - r, 7):
            pts.append((sign * hl, yy))
        return [(x, y, z) for x, y in pts for z in zs]
    def inside_dist(q):
        # signed distance of a car-local point to the rounded-box envelope
        x, y, z = q
        dx, dy = abs(x) - (hl - r), abs(y) - (hw - r)
        d2 = math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - r
        dz = max(V.SKIRT_Z - z, z - V.DECK_TOP)
        return max(d2, dz) if d2 > 0 or dz > 0 else max(d2, dz)
    best = 1e9
    for q in outline(-1):
        best = min(best, inside_dist(pb.local(pa.world(q))))
    for q in outline(1):
        best = min(best, inside_dist(pa.local(pb.world(q))))
    return best




def traverse(piece_ids, modules=2, step=4.):
    """Run a train (pilot + lead + `modules` cars) along a chain of pieces; worst values
    over all sampled poses (margins in mm must stay >= 0; angles in degrees)."""
    track = piece_ids if isinstance(piece_ids, Track) else Track(piece_ids)
    head = V.PITCH * modules + 2 * V.SET_X + V.BALL_DX + 4.
    w = {'vertical': 1e9, 'lateral': 1e9, 'pilot_roll': 0., 'cone': 0., 'gap': 1e9, 'poses': 0, 'worst_at': {}}
    s = head
    while s <= track.length - 2.:
        units = place_train(track, s, modules)
        if units is not None:
            w['poses'] += 1
            for pose, stations, kind, roll in units:
                for xc, sn in stations:
                    v, l, _ = wheel_margins(track, pose, xc, sn)
                    if v < w['vertical']:
                        w['vertical'], w['worst_at']['vertical'] = v, (round(s, 1), kind)
                    if l < w['lateral']:
                        w['lateral'], w['worst_at']['lateral'] = l, (round(s, 1), kind)
                if kind == 'pilot' and abs(math.degrees(roll)) > w['pilot_roll']:
                    w['pilot_roll'], w['worst_at']['pilot_roll'] = abs(math.degrees(roll)), round(s, 1)
            cars = [u for u in units if u[2] != 'pilot']
            for (pa, _, _, _), (pb, _, _, _) in zip(cars, cars[1:]):
                c = math.degrees(math.acos(np.clip(np.dot(pa.R[:, 0], pb.R[:, 0]), -1, 1)))
                if c > w['cone']:
                    w['cone'], w['worst_at']['cone'] = c, round(s, 1)
                g = _envelope_gap(pa, pb)
                if g < w['gap']:
                    w['gap'], w['worst_at']['gap'] = g, round(s, 1)
        s += step
    return {k: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for k, v in w.items()}


def passes(w) -> bool:
    """The train fits: wheels within their play, pilot roll and coupler tilt within reach,
    car bodies clear of each other."""
    return (w['poses'] > 0 and w['vertical'] >= 0 and w['lateral'] >= 0 and w['pilot_roll'] <= V.PILOT_ROLL
            and w['cone'] <= V.COUPLER_CONE and w['gap'] >= 0)


def chain_for(pid):
    """Chain that runs the whole train (~250 mm) through piece `pid` from level straights."""
    return ['straight_xl', pid, 'straight_xl']
