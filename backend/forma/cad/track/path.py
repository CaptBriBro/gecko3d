"""Track centreline: sampled points with oriented frames (pure math, no CAD).

Frame convention for every sample:
    T  tangent (direction of travel)
    U  up of the track deck (after banking / twist)
    L  left lateral, L = U x T
A cross-section profile point (u, v) maps to p + u*L + v*U.
"""
from dataclasses import dataclass
from math import radians, sin, cos, pi, ceil, atan2, degrees
import numpy as np

from ...domain.track import TrackPath

Z = np.array((0., 0., 1.))


@dataclass(frozen=True)
class Frame:
    p: tuple[float, float, float]
    t: tuple[float, float, float]
    u: tuple[float, float, float]
    l: tuple[float, float, float]
    s: float  # arc length from start, mm

    def at(self, u=0., v=0., w=0.):
        """World point at lateral u, vertical v, along-track w."""
        return tuple(float(self.p[i] + u * self.l[i] + v * self.u[i] + w * self.t[i]) for i in range(3))


@dataclass(frozen=True)
class EndPose:
    """Pose of the end of a piece relative to its start: level, unbanked."""
    x: float
    y: float
    z: float
    yaw: float  # degrees


def _smoother(x):
    """C2 blend 0..1 (smootherstep)."""
    x = np.clip(x, 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def _smoother_int(x):
    """Integral of smootherstep from 0 to x (x in [0, 1])."""
    x = np.clip(x, 0, 1)
    return x ** 6 - 3 * x ** 5 + 2.5 * x ** 4


def ease_curve(s, b):
    """Monotone 0..1 profile, level at both ends; slope blended in over fraction b.

    Velocity is a trapezoid with C2 (smootherstep) ramps of width b, integrated
    and normalised, so the centreline is C3: no visible curvature steps.
    b = .5 gives a full S profile; small b gives a long constant slope.
    """
    s = np.clip(np.asarray(s, float), 0, 1)

    def integ(x):
        x = np.asarray(x, float)
        up = b * _smoother_int(np.minimum(x, b) / b)
        mid = np.clip(x - b, 0, 1 - 2 * b)
        y = np.clip(x - (1 - b), 0, b)
        down = np.where(x > 1 - b, b * (_smoother_int(1.) - _smoother_int(1 - y / b)), 0)
        return up + mid + down
    return integ(s) / integ(np.array(1.))


def plateau(s, b=.25):
    """0 at the ends, 1 in the middle, C2 blends of width b."""
    s = np.asarray(s, float)
    return _smoother(s / b) * _smoother((1 - s) / b)


def plan_length(path: TrackPath):
    if path.loop:
        return 2 * pi * path.loop_radius
    if path.turn:
        return abs(radians(path.turn)) * path.radius
    return path.length


def _raw(path: TrackPath, s):
    """Unbanked points for parameters s in [0, 1]."""
    s = np.asarray(s, float)
    if path.loop:
        th = 2 * pi * s
        r = path.loop_radius
        x = r * np.sin(th)
        z = r * (1 - np.cos(th))
        y = path.offset * ease_curve(s, .5)
        z = z + path.rise * ease_curve(s, path.ease)
        return np.stack([x, y, z], 1)
    if path.turn:
        a = radians(path.turn) * s
        sg = 1 if path.turn > 0 else -1
        x = path.radius * np.sin(np.abs(a))
        y = sg * path.radius * (1 - np.cos(a))
        nx, ny = -np.sin(a), np.cos(a)      # left normal of the plan curve
    else:
        x = path.length * s
        y = np.zeros_like(s)
        nx, ny = np.zeros_like(s), np.ones_like(s)
    off = path.offset * ease_curve(s, .5)
    x = x + nx * off
    y = y + ny * off
    z = path.rise * ease_curve(s, path.ease) + path.wave * np.sin(np.pi * s) ** 2
    return np.stack([x, y, z], 1)


def sample_count(path: TrackPath):
    if path.samples:
        return path.samples
    # Dense stations (about every 6 mm): sweeps pick an adaptive subset of them,
    # families use them to place ties, and they validate the 0.01 mm fit.
    n = int(ceil(plan_length(path) / 6)) + 8
    return max(12, min(200, n))


def frames(path: TrackPath, n: int | None = None) -> list[Frame]:
    n = n or sample_count(path)
    dense = 20 * n
    sd = np.linspace(0, 1, dense + 1)
    pd = _raw(path, sd)
    seg = np.linalg.norm(np.diff(pd, axis=0), axis=1)
    arc = np.concatenate([[0], np.cumsum(seg)])
    # Sample uniformly in arc length so lofts have evenly spaced sections.
    targets = np.linspace(0, arc[-1], n)
    s = np.interp(targets, arc, sd)
    p = _raw(path, s)
    h = 1e-5
    t = _raw(path, np.clip(s + h, 0, 1)) - _raw(path, np.clip(s - h, 0, 1))
    t /= np.linalg.norm(t, axis=1)[:, None]
    # Up vector: world-up projected for normal pieces, rotation-minimising for loops.
    ups = []
    if path.loop:
        # Loops lie in the XZ plane (plus a small lateral drift): the lateral axis is
        # world Y projected on the normal plane, so the deck is exactly inverted at
        # the top and exactly level at both ends.
        Y = np.array((0., 1., 0.))
        for i in range(n):
            l = Y - (Y @ t[i]) * t[i]
            l /= np.linalg.norm(l)
            ups.append(np.cross(t[i], l))
    else:
        for i in range(n):
            u = Z - (Z @ t[i]) * t[i]
            ups.append(u / np.linalg.norm(u))
    ups = np.array(ups)
    roll = np.radians(path.bank) * plateau(s) + np.radians(path.twist) * ease_curve(s, .5)
    out = []
    for i in range(n):
        u0 = ups[i]
        l0 = np.cross(u0, t[i])
        u1 = u0 * cos(roll[i]) + l0 * sin(roll[i])
        l1 = np.cross(u1, t[i])
        out.append(Frame(tuple(map(float, p[i])), tuple(map(float, t[i])), tuple(map(float, u1)), tuple(map(float, l1)), float(targets[i])))
    # Ends are exact by construction; snap round-off.
    return out


def end_pose(path: TrackPath) -> EndPose:
    p = _raw(path, [1.])[0]
    # Ends are level with zero lateral drift rate, so the end heading is exactly the turn.
    yaw = -((180 - path.turn) % 360) + 180  # normalised to (-180, 180]
    yaw = 0. if abs(yaw - 180) < 1e-9 and abs(path.turn) in (0, 360) else yaw
    return EndPose(float(p[0]), float(p[1]), float(p[2]), float(yaw))


def centerline(path: TrackPath, n: int = 48):
    """Light polyline for 2D/3D previews."""
    return [list(map(float, v)) for v in _raw(path, np.linspace(0, 1, n))]


def compose(pose: EndPose, local: EndPose) -> EndPose:
    """Pose of ``local`` expressed after a piece placed at ``pose``."""
    a = radians(pose.yaw)
    x = pose.x + local.x * cos(a) - local.y * sin(a)
    y = pose.y + local.x * sin(a) + local.y * cos(a)
    yaw = -((180 - pose.yaw - local.yaw) % 360) + 180
    return EndPose(x, y, pose.z + local.z, yaw)
