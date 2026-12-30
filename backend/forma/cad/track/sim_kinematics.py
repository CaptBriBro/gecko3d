"""Kinematics contract of the run simulator: how every car of a train rests on the track.

A ``CarKin`` is derived automatically from the real parts of the train (part roles,
wheel and axle positions, ``track_hitch`` metadata, tessellated B-rep) and can be
refined by an optional per-family module ``families/<family>_simkin.py`` with:

    PROFILE = {...}                              family defaults (see ``PROFILE_DEFAULT``)
    def split(parts, lead, modules) -> [[i, ...], ...]     part indices of each car
    def adjust(cars, ctx) -> None                exact stations, pivots, probes, limits

All car coordinates are *convoy coordinates*: the frame in which the family builds
the train (origin on the centreline at deck-underside level of a straight, +X
forward, Z up). A car pose (R, o) maps convoy coordinates of its parts to world.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from importlib import import_module

import numpy as np

from .sim_space import part_mesh, sample_surface

INF = math.inf
RUNNING_ROLES = {'wheel', 'axle', 'pin', 'tyre'}


@dataclass
class Probe:
    """A wheel / guide contact: car point (x, u, v) that must stay on the rail line (u, v).

    Deviations of the track from the probe, in the track frame: lateral beyond ``lat``
    (flange / guide play), lift beyond ``up`` (wheel leaves the running surface) or
    press beyond ``down`` (the running surface pushes into the wheel).
    """
    x: float
    u: float
    v: float
    lat: float = INF
    up: float = INF
    down: float = INF
    label: str = ''
    # wheel on a truck that rolls freely about a pin along x at height pivot_z (e.g. the
    # coaster pilot): the probe turns with the track roll there, up to max_roll degrees
    pivot_z: float | None = None
    max_roll: float = INF


@dataclass
class Coupler:
    """Joint between a car and the car ahead (stored on the trailing car)."""
    kind: str = 'pin'          # pin | ball | bar | magnet | hitch
    yaw: float = 45.           # allowed relative angles, degrees
    pitch: float = 15.
    roll: float = 10.
    tilt: float | None = None  # combined pitch/roll limit (ball joints)
    slack: float = .6          # allowed offset between the two pivots, mm
    length: float = 0.         # rest distance between the pivots (tow bars)
    label: str = 'Aggancio'
    hard: float = 1.25         # angles beyond limit * hard are errors (between: warnings)
    cone: float | None = None  # ball socket: max angle between the two car axes, degrees (roll free)


@dataclass
class CarKin:
    index: int
    vid: str
    label: str
    role: str
    parts: list = field(default_factory=list)
    front: float = 0.          # x of the front track support (ignored when hitch_front)
    rear: float = 0.           # x of the rear track support
    hitch_front: bool = False  # front end hangs on the rear pivot of the car ahead
    lane: float = 0.           # running line lateral offset (track u)
    contact: float = 0.        # running surface height above the deck underside (track v)
    pitch_x: float | None = None   # wheels fixing the pitch when the supports are guide points
    front_pivot: np.ndarray | None = None
    rear_pivot: np.ndarray | None = None
    coupler: Coupler | None = None
    probes: list = field(default_factory=list)
    points: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))   # body samples
    under: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))    # (x, z min) stations
    bbox: tuple = (0., 0., 0., 0., 0., 0.)
    axles: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    roll_from: str = 'both'    # 'both': lateral axis from both supports; 'rear': front truck rolls freely
    front_z: float | None = None   # height of the front support point (car z) if not the running line (roll pin)

    @property
    def center(self):
        x0, x1, y0, y1, z0, z1 = self.bbox
        return np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])

    @property
    def length(self):
        return self.bbox[1] - self.bbox[0]


PROFILE_DEFAULT = dict(
    gravity=False,          # coaster / waterslide: speed from energy conservation
    speed=200.,             # mm/s, powered families (constant)
    friction=.03,           # rolling / sliding resistance coefficient
    launch=200.,            # mm/s at the start (gravity families)
    chain=120.,             # lift chain speed
    brake=150.,             # trim speed of brake / station pieces
    lift_off='error',       # severity of negative vertical g ('info' if up-stop wheels exist)
    climb=None,             # (warn, error) wall climb angles, degrees (open channels)
    lat_tol=1.,             # default lateral play of a wheel probe
    up_tol=2.,              # default flange depth (lift before derailing)
    down_tol=.6,
    min_gap=.5,             # clearance warning below this, mm
    interface=1.5,          # points closer than this on a straight are running interfaces
    underside_band=None,    # half width of the strip under the body checked for sag
    underside_strips=None,  # or explicit [(y_min, y_max)] strips of running surface (rails)
    lane_limit=None,        # (u_min, u_max) lateral corridor the body must stay in
    coupler=None,
    flangeless=False,       # no lateral constraint on wheels (road vehicles, riders)
)


def family_hooks(fid):
    try:
        return import_module(f'.families.{fid}_simkin', __package__)
    except ModuleNotFoundError:
        return None


def layout_rules(fid, piece_ids, modules, vehicle=None):
    """Family rule checks of a layout: hook ``layout_issues(piece_ids, modules[, vehicle])`` of
    ``families/<fid>_simkin.py`` -> [(severity, piece_index, message)] (empty without hook).
    ``vehicle`` = dict(lead=<lead id>, module=<module id>, modules=<count>) is passed only to
    hooks that accept it (older hooks keep the two-argument form)."""
    import inspect
    hooks = family_hooks(fid)
    fn = getattr(hooks, 'layout_issues', None) if hooks is not None else None
    if fn is None:
        return []
    try:
        takes_vehicle = 'vehicle' in inspect.signature(fn).parameters
    except (TypeError, ValueError):
        takes_vehicle = False
    got = fn(list(piece_ids), modules, vehicle=vehicle) if takes_vehicle else fn(list(piece_ids), modules)
    out = []
    for sev, k, msg in got or []:
        sev = sev if sev in ('info', 'warning', 'error') else 'warning'
        out.append((sev, int(k), str(msg)))
    return out


def profile(fam):
    hooks = family_hooks(fam.id)
    out = dict(PROFILE_DEFAULT)
    out['underside_band'] = fam.deck_width / 2
    if hooks is not None:
        out.update(getattr(hooks, 'PROFILE', {}))
    return out


# ---------------------------------------------------------------------------
# splitting the train parts into cars
# ---------------------------------------------------------------------------
def _centre_x(mesh):
    v = mesh[0]
    return float((v[:, 0].min() + v[:, 0].max()) / 2) if len(v) else 0.


def generic_split(parts, lead, modules, meshes):
    """Assign parts to cars: by name (labels + index), then by nearest car along X."""
    n = 1 + len(modules)
    owner = [-1] * len(parts)
    pats = []
    for i, m in enumerate(modules):
        pats.append((i + 1, re.compile(rf'(^|\W){re.escape(m.label)} {i + 1}(\W|$)')))
    for j, p in enumerate(parts):
        name = str(p.get('name', ''))
        for car, pat in sorted(pats, key=lambda q: -len(q[1].pattern)):
            if pat.search(name):
                owner[j] = car
                break
        else:
            if name.startswith(lead.label):
                owner[j] = 0
    # vehicle_role / track_hitch markers: a part with track_hitch starts a new car
    if any(o < 0 for o in owner) and any('track_hitch' in p for p in parts):
        car = -1
        for j, p in enumerate(parts):
            if 'track_hitch' in p:
                car += 1
            if owner[j] < 0 and car >= 0:
                owner[j] = min(car, n - 1)
    # leftovers: nearest car centre along X
    known = {}
    for j, o in enumerate(owner):
        if o >= 0:
            known.setdefault(o, []).append(_centre_x(meshes[j]))
    centres = {k: float(np.mean(v)) for k, v in known.items()}
    for k in range(n):
        if k not in centres:   # spread unknown cars along -X
            centres[k] = (min(centres.values()) - 60.) if centres else -60. * k
    for j, o in enumerate(owner):
        if o < 0:
            x = _centre_x(meshes[j])
            owner[j] = min(centres, key=lambda k: abs(centres[k] - x))
    return [[j for j, o in enumerate(owner) if o == k] for k in range(n)]


# ---------------------------------------------------------------------------
# derivation
# ---------------------------------------------------------------------------
class Ctx:
    def __init__(self, fam, lead, modules, parts, meshes, clearance, options, prof):
        self.fam, self.lead, self.modules, self.parts, self.meshes = fam, lead, modules, parts, meshes
        self.clearance, self.options, self.profile = clearance, options, prof

    def vdef(self, k):
        return self.lead if k == 0 else self.modules[k - 1]


def _cluster(xs, tol=1.):
    out = []
    for x in sorted(xs):
        if out and abs(x - out[-1][-1]) <= tol:
            out[-1].append(x)
        else:
            out.append([x])
    return [float(np.mean(c)) for c in out]


def derive(fam, lead, modules, parts, clearance=.25, options=None, spacing=2.2, cap=2500):
    """Kinematics of every car of the train ``parts`` (generated, with ``_shape``)."""
    options = options or {}
    prof = profile(fam)
    hooks = family_hooks(fam.id)
    meshes = [part_mesh(p) for p in parts]
    ctx = Ctx(fam, lead, modules, parts, meshes, clearance, options, prof)
    if hooks is not None and hasattr(hooks, 'split'):
        groups = hooks.split(parts, lead, modules)
    else:
        groups = generic_split(parts, lead, modules, meshes)
    cars = []
    for k, idx in enumerate(groups):
        vd = ctx.vdef(k)
        car = CarKin(index=k, vid=vd.id, label=vd.label if k == 0 else f'{vd.label} {k}', role=vd.role, parts=list(idx))
        roles = [str(parts[j].get('mechanical_role', '')) for j in idx]
        run = [j for j, r in zip(idx, roles) if r in RUNNING_ROLES]
        body = [j for j, r in zip(idx, roles) if r not in RUNNING_ROLES] or list(idx)
        allv = np.concatenate([meshes[j][0] for j in idx]) if idx else np.zeros((1, 3))
        car.bbox = (*map(float, (allv[:, 0].min(), allv[:, 0].max(), allv[:, 1].min(), allv[:, 1].max(), allv[:, 2].min(), allv[:, 2].max())),)
        wheels = [j for j in idx if parts[j].get('mechanical_role') == 'wheel']
        axles = [j for j in idx if parts[j].get('mechanical_role') == 'axle']
        if axles:
            car.axles = _cluster([_centre_x(meshes[j]) for j in axles], 2.)
        elif wheels:
            car.axles = _cluster([_centre_x(meshes[j]) for j in wheels], 2.)
        if wheels:
            wv = np.concatenate([meshes[j][0] for j in wheels])
            car.contact = float(wv[:, 2].min())
            ys = [float((meshes[j][0][:, 1].min() + meshes[j][0][:, 1].max()) / 2) for j in wheels]
            car.lane = float((max(ys) + min(ys)) / 2)
        else:
            bv = np.concatenate([meshes[j][0] for j in body])
            car.contact = float(bv[:, 2].min())
            car.lane = float((bv[:, 1].min() + bv[:, 1].max()) / 2)
        x0, x1 = car.bbox[0], car.bbox[1]
        if len(car.axles) >= 2:
            car.front, car.rear = max(car.axles), min(car.axles)
        elif len(car.axles) == 1:
            car.rear = car.axles[0]
            car.hitch_front = k > 0
            car.front = car.axles[0] + 10.
        else:
            car.front, car.rear = x1 - .25 * (x1 - x0), x0 + .25 * (x1 - x0)
        for j in idx:
            h = parts[j].get('track_hitch') or {}
            if 'rear_pin' in h:
                car.rear_pivot = np.array(h['rear_pin'], float)
            if 'front_eye' in h:
                car.front_pivot = np.array(h['front_eye'], float)
        # body surface samples (collision) and underside profile (sag)
        pts = []
        for j in body:
            v, t = meshes[j]
            pts.append(v)
            pts.append(sample_surface(v, t, spacing, cap=cap)[0])
        pts = np.concatenate(pts) if pts else np.zeros((0, 3))
        if len(pts) > cap:
            pts = pts[np.random.default_rng(3).choice(len(pts), cap, replace=False)]
        car.points = pts
        gauge = getattr(fam, 'gauge', 0.) or 0.
        if not prof['flangeless'] and car.axles:
            for x in car.axles:
                for sg in (1, -1):
                    car.probes.append(Probe(x, car.lane + sg * gauge / 2, car.contact, prof['lat_tol'], prof['up_tol'], prof['down_tol'],
                                            f'ruota {"sinistra" if sg > 0 else "destra"} asse x={x:.0f}'))
        cars.append(car)
    _default_pivots(cars, prof)
    if hooks is not None and hasattr(hooks, 'adjust'):
        hooks.adjust(cars, ctx)
    for car in cars:
        _underside(car, prof)
    return cars, ctx


def _default_pivots(cars, prof):
    for k in range(1, len(cars)):
        a, b = cars[k - 1], cars[k]
        if b.coupler is None:
            b.coupler = Coupler(**prof['coupler']) if isinstance(prof['coupler'], dict) else Coupler()
        if a.rear_pivot is None or b.front_pivot is None:
            xm = (a.bbox[0] + b.bbox[1]) / 2
            z = (a.contact + b.contact) / 2 + .35 * min(a.bbox[5] - a.contact, b.bbox[5] - b.contact)
            p = np.array([xm, (a.lane + b.lane) / 2, z])
            if a.rear_pivot is None:
                a.rear_pivot = p.copy()
            if b.front_pivot is None:
                b.front_pivot = p.copy()
        b.coupler.length = float(np.linalg.norm(b.front_pivot - a.rear_pivot)) if b.coupler.kind == 'bar' else b.coupler.length


def _underside(car, prof, step=2., max_stations=48):
    """(x, z_min) of the body over the running strip, only where it clears the surface."""
    p = car.points
    if not len(p):
        return
    strips = prof.get('underside_strips')
    if strips:   # lateral strips (convoy y) where a running surface lies under the body
        m = np.zeros(len(p), bool)
        for a, b in strips:
            m |= (p[:, 1] >= a) & (p[:, 1] <= b)
    else:
        band = prof.get('underside_band') or 20.
        m = np.abs(p[:, 1] - car.lane) <= band
    p = p[m]
    if not len(p):
        return
    bins = np.floor((p[:, 0] - p[:, 0].min()) / step).astype(int)
    zmin = np.full(bins.max() + 1, np.inf)
    np.minimum.at(zmin, bins, p[:, 2])
    xs = p[:, 0].min() + (np.arange(len(zmin)) + .5) * step
    ok = np.isfinite(zmin) & (zmin - car.contact > .2)
    st = np.stack([xs[ok], zmin[ok]], 1)
    if len(st) > max_stations:
        st = st[np.linspace(0, len(st) - 1, max_stations).round().astype(int)]
    car.under = st
