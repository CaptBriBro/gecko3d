"""Vehicle run simulator ("Simula marcia") and fit check ("Prova di montaggio").

Given a layout and a train, every car is placed with its real support points ON
the composed centreline (bogie geometry: the body frame is the chord between its
front and rear supports, or hangs on the coupler of the car ahead), the couplers
are connected, and the train is stepped along the whole circuit. For each step:

* pose of every car (position + quaternion) for the animation;
* coupler yaw / pitch / roll against the joint limits, pivot misalignment / stretch;
* wheel and guide contacts (probes): lateral play (``scartamento``) and lift /
  press against flange depth (``uscita dal binario``), e.g. a rigid 3-axle chassis
  on a crest, guide wheels in tight curves, wheel sets on twisting track;
* underside sag over the running surface (``sottoscocca``) at crests and valleys;
* lateral swept envelope (end / mid throw) against the lane corridor;
* clearance of the real body (sampled B-rep surface) to the real track parts
  (pieces + supports, triangle mesh with exact point-triangle distance) and between
  neighbouring cars (``ingombro``);
* speed from energy conservation with friction for gravity families (chain lift,
  station and brakes), vertical / lateral g, stalls, lift-off and wall climb
  (``velocità``, ``uscita dal binario``).

Units: mm, s, degrees. g = 9810 mm/s^2.
"""
from __future__ import annotations

import copy
import json
import math
import threading
import time
from collections import OrderedDict

import numpy as np

from ...domain.track import TrackSettings, TrackSupportSettings, TrackVehicleSettings, TrackLayoutItem
from .sim_space import Line, TrackMesh, frame_from, rot_between, axis_angle, quat, euler_zyx, part_mesh, rz
from .sim_kinematics import derive, profile

G = 9810.
SEV_RANK = {'info': 0, 'warning': 1, 'error': 2}
KIND_LABEL = {
    'ingombro': 'Ingombro', 'aggancio': 'Aggancio', 'sottoscocca': 'Sottoscocca',
    'scartamento': 'Scartamento', 'velocità': 'Velocità', 'uscita dal binario': 'Uscita dal binario',
}


def _progress():
    try:
        from .. import progress
        return progress
    except Exception:   # pragma: no cover - progress module optional
        class _Nop:
            def report(self, *a, **k): pass
            def fraction(self, *a, **k): pass
            def stage(self, *a, **k): pass
            def heartbeat(self, *a, **k): pass
        return _Nop()


# ---------------------------------------------------------------------------
# caches (pieces, supports, trains): CAD is the slow part, everything else is numpy
# ---------------------------------------------------------------------------
class _LRU:
    def __init__(self, n):
        self.n, self.d, self.lock = n, OrderedDict(), threading.Lock()

    def get(self, k):
        with self.lock:
            v = self.d.get(k)
            if v is not None:
                self.d.move_to_end(k)
            return v

    def put(self, k, v):
        with self.lock:
            self.d[k] = v
            self.d.move_to_end(k)
            while len(self.d) > self.n:
                self.d.popitem(last=False)
        return v


_PIECES = _LRU(96)      # piece command json -> (parts with _shape, [(v, t) per part])
_SUPPORTS = _LRU(32)
_TRAINS = _LRU(16)
_MESHES = _LRU(6)       # layout json -> TrackMesh


def _piece_parts(fam, item: TrackLayoutItem, connector, clearance, ties):
    from . import _path, _build_piece
    from .store import remember, _disk_put
    piece, path = _path(fam, item.piece, item.path)
    # the recipe only selects local shapes (placement comes from each scene object), but
    # generate_piece refuses a descending piece at elevation 0: use the lowest valid level
    step = float(fam.height_step) or 1.
    elev = 0. if path.rise >= 0 else math.ceil(-path.rise / step - 1e-9) * step
    cmd = TrackSettings(family=fam.id, piece=item.piece, path=item.path, connector=connector, clearance=clearance,
                        ties=ties, elevation=elev, supports=False, options=dict(item.options), layout='assembly')
    dump = cmd.model_dump(mode='json', exclude={'replace_group'})
    key = json.dumps(dump, sort_keys=True)
    hit = _PIECES.get(key)
    if hit is None:
        parts = _build_piece(fam, piece, path, connector, clearance, ties, dict(item.options))
        meshes = [part_mesh(p) for p in parts]
        remember(dump, [p['_shape'] for p in parts])   # same recipe as generate_piece
        _disk_put(dump, [p['_shape'] for p in parts])  # meshing after a restart needs no rebuild
        hit = _PIECES.put(key, (parts, meshes, dump))
    return hit


def _support_parts(fam, levels, clearance):
    from .supports import support_parts
    from .store import remember, _disk_put
    cmd = TrackSupportSettings(family=fam.id, levels=levels, clearance=clearance)
    dump = cmd.model_dump(mode='json', exclude={'replace_group'})
    key = json.dumps(dump, sort_keys=True)
    hit = _SUPPORTS.get(key)
    if hit is None:
        parts = support_parts(fam.support_spec(), levels, clearance)
        meshes = [part_mesh(p) for p in parts]
        remember(dump, [p['_shape'] for p in parts])
        _disk_put(dump, [p['_shape'] for p in parts])
        hit = _SUPPORTS.put(key, (parts, meshes, dump))
    return hit


def _scene_copy(part, dump, index, x, y, z, yaw):
    """Scene object (recipe, no live shape) of a cached part placed at (x, y, z, yaw)."""
    from ..model import create
    from .builder import place
    q = copy.deepcopy({k: v for k, v in part.items() if k != '_shape'})
    q['id'] = create('track_part')['id']
    px, py, pz = part['position']
    a = math.radians(yaw)
    place(q, x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a), z + pz,
          yaw + math.degrees(part['rotation'][2]))
    q['track_recipe'] = {'command': dump, 'index': index}
    return q


def build_track(fam, items, elevation, connector, clearance, ties, supports, line, plan, collisions=True, corridor=80.):
    """Scene objects of the circuit and the collision mesh of its real parts."""
    from .supports import levels_for
    prog = _progress()
    objects, chunks, owners = [], [], []
    n = len(items)
    if not collisions:   # kinematics only: no CAD of the track (the client draws the centreline)
        return objects, None
    for k, (item, info) in enumerate(zip(items, plan['pieces'])):
        prog.report(k, n + 1, f'Pezzo {k + 1} di {n}: {line.meta[k]["label"]}')
        parts, meshes, dump = _piece_parts(fam, item, connector, clearance, ties)
        x, y, z, yaw = info['start']
        r, d = rz(yaw), np.array([x, y, z])
        for i, (p, (v, t)) in enumerate(zip(parts, meshes)):
            objects.append(_scene_copy(p, dump, i, x, y, z, yaw))
            if collisions:
                owners.append((k, f'{line.meta[k]["label"]} · {p.get("name", "parte")}'))
                chunks.append((v @ r.T + d, t, len(owners) - 1))
    if supports:
        seen = set()
        spec = fam.support_spec()
        for k, info in enumerate(plan['pieces']):
            for pose in (info['start'], info['end']):
                x, y, z, yaw = pose
                key = (round(x, 2), round(y, 2), round(z, 2))
                if z <= 1e-6 or key in seen:
                    continue
                seen.add(key)
                levels = levels_for(z, spec.step)
                parts, meshes, dump = _support_parts(fam, levels, clearance)
                r, d = rz(yaw), np.array([x, y, 0.])
                for i, (p, (v, t)) in enumerate(zip(parts, meshes)):
                    objects.append(_scene_copy(p, dump, i, x, y, 0., yaw))
                    if collisions:
                        owners.append((k, f'Sostegno ({levels} livelli)'))
                        chunks.append((v @ r.T + d, t, len(owners) - 1))
    mesh = None
    if collisions:
        key = json.dumps([fam.id, [i.model_dump(mode='json') for i in items], elevation, connector, clearance, ties, supports, corridor], sort_keys=True)
        mesh = _MESHES.get(key)
        if mesh is None:
            prog.stage('Mesh di collisione del circuito')
            mesh = TrackMesh.build(chunks, line, corridor)
            mesh.owners = owners
            _MESHES.put(key, mesh)
    return objects, mesh


def build_train(fam, spec, clearance):
    """(cars kinematics, ctx, vehicle scene objects) of the train, cached by command."""
    from . import run_command
    from .store import finalize
    lead = fam.vehicle(spec.style, 'lead')
    has_mod = any(v.role == 'module' for v in fam.vehicles())
    nmod = spec.modules if has_mod else 0
    cmd = TrackVehicleSettings(family=fam.id, style=lead.id, modules=nmod,
                               module_style=fam.vehicle(spec.module_style, 'module').id if nmod else 'auto',
                               clearance=clearance, options=dict(spec.options), layout='assembly')
    key = json.dumps(cmd.model_dump(mode='json'), sort_keys=True)
    hit = _TRAINS.get(key)
    if hit is None:
        modules = [fam.vehicle(cmd.module_style, 'module') for _ in range(nmod)]
        parts, _ = run_command(cmd)
        cars, ctx = derive(fam, lead, modules, parts, clearance, dict(spec.options))
        objects = finalize(cmd, [dict(p) for p in parts])
        hit = _TRAINS.put(key, (cars, ctx, objects, cmd))
    cars, ctx, objects, cmd = hit
    return cars, ctx, copy.deepcopy(objects), cmd


# ---------------------------------------------------------------------------
# placing the train on the line
# ---------------------------------------------------------------------------
class Pose:
    __slots__ = ('R', 'o', 'sA', 'sB')

    def __init__(self, R, o, sA, sB):
        self.R, self.o, self.sA, self.sB = R, o, sA, sB

    def world(self, p):
        return np.asarray(p) @ self.R.T + self.o

    def local(self, w):
        return (np.asarray(w) - self.o) @ self.R


def _probe_points(line, car, pose, Q):
    """World points of the probes; probes on a free-rolling truck turn with the track roll
    at their station (about the pin along x at ``pivot_z``). Returns (W, roll per probe, deg)."""
    roll = np.zeros(len(Q))
    piv = [j for j, p in enumerate(car.probes) if p.pivot_z is not None]
    if piv:
        Q = Q.copy()
        R = pose.R
        for j in piv:
            pr = car.probes[j]
            l = line.eval(pose.sB + (pr.x - car.rear))[3][0]
            phi = math.atan2(float(l @ R[:, 2]), float(l @ R[:, 1]))
            roll[j] = math.degrees(phi)
            lim = math.radians(pr.max_roll) if math.isfinite(pr.max_roll) else math.inf
            phi = max(-lim, min(lim, phi))
            y, z = Q[j, 1], Q[j, 2] - pr.pivot_z
            Q[j, 1] = y * math.cos(phi) - z * math.sin(phi)
            Q[j, 2] = pr.pivot_z + y * math.sin(phi) + z * math.cos(phi)
    return _car_points_world(pose, Q), roll


class Poser:
    def __init__(self, line: Line, cars):
        self.line, self.cars = line, cars

    def _chord(self, W, dist, guess, car):
        """s of the support behind ``W`` whose point is at distance ``dist`` from it."""
        line, s = self.line, float(guess)
        for _ in range(8):
            p, t, u, l = line.eval(s)
            Ws = p[0] + car.lane * l[0] + car.contact * u[0]
            d = W - Ws
            n = math.sqrt(float(d @ d))
            c = float(d @ t[0]) / max(n, 1e-9)
            step = (n - dist) / max(c, .25)
            step = max(-dist, min(dist, step))
            s += step
            if abs(n - dist) < 2e-4:
                break
        return s

    def _pitch_fix(self, car, R, o, centre, s_ref):
        """Rotate about the lateral axis through ``centre`` so the wheels at ``pitch_x`` touch."""
        if car.pitch_x is None:
            return R, o
        Q = np.array([car.pitch_x, car.lane, car.contact])
        for _ in range(2):
            W = R @ Q + o
            _, _, dv = self.line.project(W[None], s_ref + (car.pitch_x - car.rear))
            lift = float(dv[0]) - car.contact
            dx = float((W - centre) @ R[:, 0])
            if abs(dx) < 1e-6 or abs(lift) < 1e-5:
                break
            th = math.asin(max(-1., min(1., lift / dx)))
            Rw = axis_angle(R[:, 1], th)
            R = Rw @ R
            o = centre + Rw @ (o - centre)
        return R, o

    def two_station(self, car, sA):
        line = self.line
        # front support: on the running line, or (truck on a roll pin) the pin, carried by the
        # truck along the track normal at the front station
        zA = car.contact if car.front_z is None else car.front_z
        A = np.array([car.front, car.lane, zA])
        B = np.array([car.rear, car.lane, car.contact])
        pa, _, ua, la = line.eval(sA)
        WA = pa[0] + car.lane * la[0] + zA * ua[0]
        dist = float(np.linalg.norm(A - B))
        sB = self._chord(WA, dist, sA - (car.front - car.rear), car)
        pb, _, ub, lb = line.eval(sB)
        WB = pb[0] + car.lane * lb[0] + car.contact * ub[0]
        lA, lB = la[0], lb[0]
        R = frame_from(WA - WB, lB if car.roll_from == 'rear' else lA + lB)
        if car.front_z is not None and abs(zA - car.contact) > 1e-9:
            R = R @ frame_from(A - B, np.array([0., 1., 0.])).T
        o = WB - R @ B
        R, o = self._pitch_fix(car, R, o, WB, sB)
        return Pose(R, o, sA, sB)

    def hitch(self, car, WA, guess):
        line = self.line
        A = car.front_pivot
        B = np.array([car.rear, car.lane, car.contact])
        dist = float(np.linalg.norm(A - B))
        sB = self._chord(WA, dist, guess, car)
        WB = line.at(sB, car.lane, car.contact)[0]
        lB = line.eval(sB)[3][0]
        # map the local pair (pivot - support, car lateral) onto (WA - WB, track lateral):
        # the car keeps its lateral axis on the track's even when pivot and support are offset
        R = frame_from(WA - WB, lB) @ frame_from(A - B, np.array([0., 1., 0.])).T
        o = WB - R @ B
        R, o = self._pitch_fix(car, R, o, WA, sB)
        return Pose(R, o, sB + (car.front - car.rear), sB)

    def place(self, s):
        out = []
        for k, car in enumerate(self.cars):
            if k == 0:
                out.append(self.two_station(car, s))
                continue
            prev, pc = out[-1], self.cars[k - 1]
            Pw = prev.world(pc.rear_pivot)
            if car.hitch_front:
                WA = prev.world(car.front_pivot)    # rest offset of the joint in the leader frame
                out.append(self.hitch(car, WA, prev.sB - (pc.rear - car.rear)))
                continue
            rest = float(pc.rear_pivot[0] - car.front_pivot[0])
            sA = prev.sB - (pc.rear - car.front)
            pose = None
            if car.coupler is not None and car.coupler.kind == 'bar' and car.coupler.length > 0:
                # rigid drawbar between two pins: |P - F| = bar length (lateral pin offsets at
                # transitions turn the bar, they do not stretch it)
                L = float(car.coupler.length)
                for _ in range(8):
                    pose = self.two_station(car, sA)
                    e = float(np.linalg.norm(Pw - pose.world(car.front_pivot))) - L
                    sA += e
                    if abs(e) < 1e-3:
                        break
                out.append(pose)
                continue
            for _ in range(6):
                pose = self.two_station(car, sA)
                Fw = pose.world(car.front_pivot)
                t = prev.R[:, 0] + pose.R[:, 0]
                t /= np.linalg.norm(t)
                e = float((Pw - Fw) @ t) - rest
                sA += e
                if abs(e) < 1e-2:
                    break
            out.append(pose)
        return out


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------
class Issues:
    def __init__(self):
        self.ev = []   # (kind, key, severity, value, limit, step, track_s, message)

    def add(self, kind, key, sev, value, limit, step, track_s, msg):
        self.ev.append((kind, key, sev, float(value), None if limit is None else float(limit), step, float(track_s), msg))

    def merged(self, lead_s, line, gap=3):
        out = []
        groups = {}
        for e in sorted(self.ev, key=lambda e: (e[0], e[1], e[5])):
            k = (e[0], e[1])
            g = groups.get(k)
            if g and e[5] - g[-1][-1][5] <= gap:
                g[-1].append(e)
            else:
                groups.setdefault(k, []).append([e])
        for (kind, key), runs in groups.items():
            for run in runs:
                worst = max(run, key=lambda e: (SEV_RANK[e[2]], abs(e[3])))
                ts = [e[6] for e in run]
                pi = int(line.piece_at(worst[6])[0])
                out.append(dict(kind=kind, key=key, severity=worst[2], value=round(worst[3], 3),
                                limit=None if worst[4] is None else round(worst[4], 3),
                                s_from=round(float(lead_s[run[0][5]]), 2), s_to=round(float(lead_s[run[-1][5]]), 2),
                                track_s_from=round(min(ts), 2), track_s_to=round(max(ts), 2), track_s=round(worst[6], 2),
                                piece_index=pi, piece_label=line.meta[pi]['label'], step=int(worst[5]), message=worst[7]))
        out.sort(key=lambda i: (-SEV_RANK[i['severity']], i['s_from']))
        return out


def _opt(meta, *keys):
    o = meta['options']
    return any(bool(o.get(k)) and o.get(k) not in ('', 'false') for k in keys)


def _is_station(meta):
    return _opt(meta, 'station') or meta['options'].get('kind') in ('start', 'station')


def _is_brake(meta):
    return _opt(meta, 'brakes') or meta['options'].get('kind') in ('pool', 'basin', 'buffer')


def _is_chain(meta):
    return _opt(meta, 'chain', 'lift')


def _is_tube(meta):
    o = meta['options']
    return o.get('style') == 'tube' or (o.get('style_start') == 'tube' and o.get('style_end') == 'tube')


def _plan_points(car, nb=10):
    """Body points at the plan extremes (left / right) of ``nb`` slices along X."""
    p = car.points
    if not len(p):
        return np.zeros((0, 3)), np.zeros(0, bool)
    x0, x1 = p[:, 0].min(), p[:, 0].max()
    b = np.minimum(((p[:, 0] - x0) / max(x1 - x0, 1e-6) * nb).astype(int), nb - 1)
    pts, left = [], []
    for i in range(nb):
        m = np.nonzero(b == i)[0]
        if not len(m):
            continue
        pts.append(p[m[np.argmax(p[m, 1])]]); left.append(True)
        pts.append(p[m[np.argmin(p[m, 1])]]); left.append(False)
    return np.array(pts), np.array(left)


def _baseline(mesh_cache, cars, fam, connector, clearance, ties, prof):
    """Distance of every body point to a plain straight with the car centred on it.

    Points that run close to the track by design (guide pins, wheel carriers,
    skirts over the rails) are *interfaces*: they are only checked for penetration.
    """
    from . import _path
    straights = [p for p in fam.pieces() if not (p.path.get('turn') or p.path.get('loop') or p.path.get('rise') or p.path.get('offset')
                                                 or p.path.get('wave') or p.path.get('twist') or p.path.get('bank'))
                 and p.ends == ('female', 'male') and not p.options.get('kind') and not p.options.get('station')
                 and not p.options.get('buffer') and not p.options.get('style') and not p.options.get('roof') and not p.options.get('gantry')]
    if not straights:
        return [np.full(len(c.points), np.inf) for c in cars]
    longest = max(straights, key=lambda p: _path(fam, p.id, None)[1].length)
    item = TrackLayoutItem(piece=longest.id)
    parts, meshes, _ = _piece_parts(fam, item, connector, clearance, ties)
    L = _path(fam, longest.id, None)[1].length
    tm = mesh_cache.get(longest.id)
    if tm is None:
        tm = TrackMesh.build([(v, t, 0) for v, t in meshes], None, None, cell=4., pad=6.)
        mesh_cache[longest.id] = tm
    out = []
    for c in cars:
        dx = L / 2 - (c.front + c.rear) / 2
        d, _ = tm.query(c.points + np.array([dx, 0, 0]), upper=6.)
        out.append(np.abs(d))
    return out


def _car_points_world(pose, pts):
    return pts @ pose.R.T + pose.o


def _roll_pose(pose, line, channel, deg):
    """``pose`` rolled by ``deg`` about the channel axis at the car centre (+ = toward +L)."""
    if abs(deg) < 1e-9:
        return pose
    sc = (pose.sA + pose.sB) / 2
    p, T, U, _ = line.eval(sc)
    axis_pt = p[0] + float(channel['axis']) * U[0]
    Rw = axis_angle(T[0], math.radians(deg))
    return Pose(Rw @ pose.R, axis_pt + Rw @ (pose.o - axis_pt), pose.sA, pose.sB)


def _settle(pose, car, line, mesh, channel, v, tol=.3):
    """Flangeless rider in a round channel (profile ``channel = dict(axis=..., limit=...)``):
    roll the rider rigidly about the channel axis (tangent through the arc centre at the car
    centre) as a real rider shifts sideways and climbs the wall. Starts from the dynamic
    climb angle (atan of lateral over normal g) and, if the body still digs into the real
    channel, takes the nearest angle within ``limit`` that clears it (least penetration
    otherwise). Returns (pose, roll in degrees)."""
    sc = (pose.sA + pose.sB) / 2
    p, T, U, L = line.eval(sc)
    T, U, L = T[0], U[0], L[0]
    kap = line.curvature(sc)[0]
    f = v * v * kap + np.array([0., 0., G])
    gu, gl = float(f @ U), float(f @ L)
    lim = float(channel.get('limit', 70.))
    phys = max(-lim, min(lim, math.degrees(math.atan2(gl, max(gu, 1e-6)))))

    def rolled(deg):
        return _roll_pose(pose, line, channel, deg)

    def pen(ps):
        if not len(car.points):
            return 0.
        d, _ = mesh.query(_car_points_world(ps, car.points), upper=1.)
        d = d[np.isfinite(d)]
        return float(-d.min()) if len(d) else -1.

    best, best_pen = rolled(phys), None
    best_pen = pen(best)
    if best_pen <= tol:
        return best, phys
    cands = sorted(np.arange(-lim, lim + 1e-9, 4.), key=lambda a: abs(a - phys))
    best_deg = phys
    for a in cands:
        ps = rolled(float(a))
        q = pen(ps)
        if q <= tol:
            return ps, float(a)
        if q < best_pen:
            best, best_pen, best_deg = ps, q, float(a)
    for a in np.arange(best_deg - 3., best_deg + 3.01, 1.):   # refine the least-bad angle
        if abs(a) > lim:
            continue
        ps = rolled(float(a))
        q = pen(ps)
        if q < best_pen:
            best, best_pen, best_deg = ps, q, float(a)
    if best_pen <= tol:
        return best, best_deg
    # a rigid hull in a curved bore also floats sideways and yaws a little inside the round
    # section (it is not pinned to the centre line like a flanged wheel): try small slides
    # along the lateral axis and yaws about the normal through the axis point
    sc = (best.sA + best.sB) / 2
    p, T, U, L = line.eval(sc)
    axis_pt = p[0] + float(channel['axis']) * U[0]
    base = best
    for dl in (0., -.5, .5, -1., 1., -1.5, 1.5):
        for yaw in (0., -.75, .75, -1.5, 1.5, -2.5, 2.5):
            if dl == 0. and yaw == 0.:
                continue
            Rw = axis_angle(U[0], math.radians(yaw))
            ps = Pose(Rw @ base.R, axis_pt + Rw @ (base.o - axis_pt) + dl * L[0], base.sA, base.sB)
            q = pen(ps)
            if q < best_pen:
                best, best_pen = ps, q
            if q <= tol:
                return best, best_deg
    return best, best_deg


def simulate(req):
    """Run the train along the layout. ``req``: TrackSimRequest. Returns a JSON-ready dict."""
    from . import family
    t0 = time.time()
    prog = _progress()
    fam = family(req.family)
    prof = profile(fam)
    prog.fraction(.02, 'Linea d’asse del circuito')
    line, plan = Line.from_layout(fam, req.items, req.elevation)
    with_coll = bool(req.collisions)
    prog.fraction(.05, 'Pezzi del circuito')
    objects, mesh = build_track(fam, req.items, req.elevation, req.connector, req.clearance, req.ties, req.supports,
                                line, plan, with_coll)
    prog.fraction(.45, 'Veicoli e cinematica')
    cars, ctx, vobjs, vcmd = build_train(fam, req.train, req.clearance)
    poser = Poser(line, cars)
    issues = Issues()
    notes = []

    # -- run range ---------------------------------------------------------------
    span = cars[0].front - min(c.rear for c in cars)
    total = line.length
    if line.closed:
        st = [k for k, m in enumerate(line.meta) if _is_station(m)]
        if st:
            k = st[0]
            s0 = line.starts[k] + line.meta[k]['length'] - 8.
        else:
            s0 = span + 5.
        s_end = s0 + total
    else:
        s0 = span + 2.
        s_end = total - 1.
        if s_end <= s0:
            s0 = s_end = max(total - 1., 1.)
            notes.append('Il convoglio è più lungo del percorso aperto: verificato in una sola posizione.')
    ds = max(2., min(8., (s_end - s0) / 600)) if s_end > s0 else 1.
    lead_s = np.arange(s0, s_end + 1e-9, ds) if s_end > s0 else np.array([s0])
    n = len(lead_s)

    # -- kinematics over the run -------------------------------------------------------
    prog.fraction(.5, 'Marcia del convoglio')
    poses = []
    cpl = np.zeros((n, max(1, len(cars) - 1), 4))   # yaw, pitch, roll, misalignment
    lat_ext = np.zeros((n, len(cars), 2))
    plan_pts = [_plan_points(c) for c in cars]
    probe_q = [np.array([[p.x, p.u, p.v] for p in c.probes]) if c.probes else np.zeros((0, 3)) for c in cars]
    min_under = math.inf
    max_angles = [0., 0., 0.]
    worst_dev = 0.
    for i, s in enumerate(lead_s):
        if i % 50 == 0:
            prog.report(i, n, f'Marcia: {s - s0:.0f} di {s_end - s0:.0f} mm')
        ps = poser.place(s)
        poses.append(ps)
        for k, (car, pose) in enumerate(zip(cars, ps)):
            # wheel / guide probes
            if len(probe_q[k]):
                W, rolls = _probe_points(line, car, pose, probe_q[k])
                sp, du, dv = line.project(W, pose.sB + (probe_q[k][:, 0] - car.rear))
                for j, pr in enumerate(car.probes):
                    if pr.pivot_z is not None and abs(rolls[j]) > pr.max_roll:
                        issues.add('ingombro', f'{k}:rollio:{pr.x:.0f}', 'error', rolls[j], pr.max_roll, i, sp[j],
                                   f'{car.label}: il carrello a x={pr.x:+.0f} dovrebbe ruotare di {abs(rolls[j]):.0f}° sul perno '
                                   f'(massimo {pr.max_roll:.0f}°): urta la scocca.')
                    lat = float(du[j] - pr.u)
                    vert = float(pr.v - dv[j])   # >0: wheel above the running surface (lift)
                    worst_dev = max(worst_dev, abs(lat), abs(vert))
                    if abs(lat) > pr.lat:
                        sev = 'error' if abs(lat) > 2 * pr.lat else 'warning'
                        issues.add('scartamento', f'{k}:{pr.label}', sev, lat, pr.lat, i, sp[j],
                                   f'{car.label}: {pr.label} fuori di {abs(lat):.2f} mm rispetto al binario (gioco ammesso {pr.lat:.2f} mm).')
                    if vert > .5 * pr.up:
                        sev = 'error' if vert > pr.up else 'warning'
                        issues.add('uscita dal binario', f'{k}:{pr.label}:su', sev, vert, pr.up, i, sp[j],
                                   f'{car.label}: {pr.label} si solleva di {vert:.2f} mm'
                                   + (f': esce dal binario (sede {pr.up:.2f} mm).' if sev == 'error' else f' (sede {pr.up:.2f} mm, metà già persa).'))
                    elif -vert > pr.down:
                        issues.add('uscita dal binario', f'{k}:{pr.label}:giu', 'warning', -vert, pr.down, i, sp[j],
                                   f'{car.label}: il binario spinge {pr.label} di {-vert:.2f} mm: il telaio rigido si sbilancia e le altre ruote si alzano.')
            # underside sag
            if len(car.under):
                U = np.column_stack([car.under[:, 0], np.full(len(car.under), car.lane), car.under[:, 1]])
                W = _car_points_world(pose, U)
                sp, _, _ = line.project(W, pose.sB + (car.under[:, 0] - car.rear))
                T = line.at(sp, car.lane, car.contact)
                zl = pose.local(T)[:, 2]
                gap = car.under[:, 1] - zl
                j = int(np.argmin(gap))
                g = float(gap[j])
                min_under = min(min_under, g)
                if g < prof['min_gap']:
                    issues.add('sottoscocca', f'{k}', 'error' if g < 0 else 'warning', g, prof['min_gap'], i, sp[j],
                               f'{car.label}: il fondo passa a {g:.2f} mm dal piano di rotolamento (cresta / avvallamento).'
                               if g >= 0 else f'{car.label}: il fondo tocca il binario ({-g:.2f} mm di compenetrazione) su cresta / avvallamento.')
            # lateral swept envelope
            pp, left = plan_pts[k]
            if len(pp):
                W = _car_points_world(pose, pp)
                sp, du, _ = line.project(W, pose.sB + (pp[:, 0] - car.rear))
                lat_ext[i, k] = (du.max(), du.min())
                if prof['lane_limit']:
                    lo, hi = prof['lane_limit']
                    out = np.maximum(du - hi, lo - du)
                    j = int(np.argmax(out))
                    if out[j] > 0:
                        issues.add('ingombro', f'{k}:corsia', 'warning', float(out[j]), 0., i, sp[j],
                                   f'{car.label}: in curva la carrozzeria invade la corsia accanto di {out[j]:.1f} mm.')
            # coupler
            if k > 0:
                prev, pc = ps[k - 1], cars[k - 1]
                rel = prev.R.T @ pose.R
                yaw, pitch, roll = euler_zyx(rel)
                Pw, Fw = prev.world(pc.rear_pivot), pose.world(car.front_pivot)
                cp = car.coupler
                if cp.kind == 'bar':
                    mis = abs(float(np.linalg.norm(Fw - Pw)) - cp.length)
                else:
                    # rest offset of the pivots is car.front_pivot - pc.rear_pivot in the leader frame
                    mis = float(np.linalg.norm(prev.local(Fw) - car.front_pivot))
                cpl[i, k - 1] = (yaw, pitch, roll, mis)
                max_angles = [max(max_angles[0], abs(yaw)), max(max_angles[1], abs(pitch)), max(max_angles[2], abs(roll))]
                ts = float((pose.sA + prev.sB) / 2)
                lab = f'{cp.label} {pc.label} – {car.label}'
                for name, val, lim in (('imbardata', yaw, cp.yaw), ('beccheggio', pitch, cp.pitch), ('rollio', roll, cp.roll)):
                    if lim is not None and abs(val) > lim:
                        sev = 'error' if abs(val) > lim * cp.hard else 'warning'
                        issues.add('aggancio', f'{k}:{name}', sev, val, lim, i, ts,
                                   f'{lab}: {name} {abs(val):.1f}° oltre il limite di {lim:.0f}°.')
                if cp.cone is not None:
                    cone = math.degrees(math.acos(max(-1., min(1., float(rel[0, 0])))))
                    if cone > cp.cone:
                        issues.add('aggancio', f'{k}:cono', 'error' if cone > cp.cone * cp.hard else 'warning', cone, cp.cone, i, ts,
                                   f'{lab}: le due carrozze formano {cone:.1f}° oltre il cono della sfera ({cp.cone:.0f}°).')
                if cp.tilt is not None and math.hypot(pitch, roll) > cp.tilt:
                    tv = math.hypot(pitch, roll)
                    issues.add('aggancio', f'{k}:inclinazione', 'error' if tv > cp.tilt * 1.25 else 'warning', tv, cp.tilt, i, ts,
                               f'{lab}: inclinazione del perno {tv:.1f}° oltre il cono del foro ({cp.tilt:.0f}°).')
                if mis > cp.slack:
                    issues.add('aggancio', f'{k}:gioco', 'error' if mis > 2 * cp.slack else 'warning', mis, cp.slack, i, ts,
                               (f'{lab}: la barra di traino dovrebbe allungarsi di {mis:.2f} mm (gioco {cp.slack:.2f} mm).' if cp.kind == 'bar'
                                else f'{lab}: i due perni del gancio non coincidono di {mis:.2f} mm (gioco {cp.slack:.2f} mm): il gancio tira di traverso.'))

    # -- speed, time, g ----------------------------------------------------------------
    prog.fraction(.7, 'Velocità e accelerazioni')
    gravity = prof['gravity']
    mu = prof['friction'] if req.friction is None else req.friction
    v_const = prof['speed'] if req.speed is None else req.speed
    launch = prof['launch'] if req.launch_speed is None else req.launch_speed
    h = np.array([np.mean([p.world(c.center)[2] for p, c in zip(ps, cars)]) for ps in poses])
    v = np.zeros(n)
    stalled = np.zeros(n, bool)
    crawl = 40.
    for i in range(n):
        if not gravity:
            v[i] = v_const
            continue
        lead_piece = line.meta[int(line.piece_at(poses[i][0].sA)[0])]
        if i == 0:
            vi = launch
        else:
            v2 = v[i - 1] ** 2 + 2 * G * (h[i - 1] - h[i]) - 2 * mu * G * (lead_s[i] - lead_s[i - 1])
            vi = math.sqrt(v2) if v2 > 0 else 0.
        chain = any(_is_chain(line.meta[int(line.piece_at(p.sB)[0])]) for p in poses[i])
        if chain:
            vi = max(vi, prof['chain'])
        if _is_station(lead_piece):
            vi = launch if i == 0 or vi < launch else min(vi, max(launch, prof['brake']))
        elif _is_brake(lead_piece):
            vi = min(vi, prof['brake'])
        if vi < 1e-6:
            # coming to rest on a brake run / pool / buffer is the intended stop
            stalled[i] = not _is_brake(lead_piece)
            vi = crawl
        v[i] = vi
    tt = np.zeros(n)
    for i in range(1, n):
        tt[i] = tt[i - 1] + (lead_s[i] - lead_s[i - 1]) / max((v[i] + v[i - 1]) / 2, 1e-3)
    if stalled.any():
        idx = np.nonzero(stalled)[0]
        runs = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
        for r in runs:
            i = int(r[0])
            issues.add('velocità', f'stallo{i}', 'error', 0., None, i, float(lead_s[i]),
                       (f'Il convoglio si ferma qui: non ha abbastanza energia (attrito {mu:.2f}). '
                       + ('Abbassa la collina / il giro o alza la catena di sollevamento.' if prof['chain'] and fam.id == 'coaster' else 'Aumenta il dislivello prima di questo punto o togli le risalite.')))
            for j in r[1:]:
                issues.add('velocità', f'stallo{i}', 'error', 0., None, int(j), float(lead_s[j]), '')
    g_up = np.zeros(n)
    g_lat = np.zeros(n)
    climb = prof.get('climb')
    for i in range(n):
        gu_min, gl_max = math.inf, 0.
        for k, (pose, car) in enumerate(zip(poses[i], cars)):
            sc = (pose.sA + pose.sB) / 2
            kap = line.curvature(sc)[0]
            _, _, U, Lf = line.eval(sc)
            f = v[i] ** 2 * kap + np.array([0, 0, G])
            gu, gl = float(f @ U[0]) / G, float(f @ Lf[0]) / G
            if gu < gu_min:
                gu_min = gu
            if abs(gl) > abs(gl_max):
                gl_max = gl
            meta = line.meta[int(line.piece_at(sc)[0])]
            if gu < -.02 and not stalled[i]:
                kn = float(kap @ U[0])
                zu = float(U[0][2])
                vreq = math.sqrt(max(0., -G * zu / kn)) if kn > 1e-9 else None
                sev = prof['lift_off']
                if sev == 'info':
                    msg = f'{car.label}: g negativi ({gu:.2f} g): lavorano le ruote antisollevamento.'
                else:
                    msg = (f'{car.label}: si stacca dal binario ({gu:.2f} g)'
                           + (f': servono almeno {vreq:.0f} mm/s (ora {v[i]:.0f} mm/s).' if vreq and vreq > v[i] else '.'))
                issues.add('velocità' if sev == 'info' else 'uscita dal binario', f'{k}:g', sev, gu, 0., i, sc, msg)
            if climb and not _is_tube(meta) and gu > 0:
                ang = math.degrees(math.atan2(abs(gl), gu))
                if ang > climb[0]:
                    sev = 'error' if ang > climb[1] else 'warning'
                    issues.add('uscita dal binario', f'{k}:parete', sev, ang, climb[1] if sev == 'error' else climb[0], i, sc,
                               f'{car.label}: in curva risale la parete di {ang:.0f}°' + (': esce dallo scivolo!' if sev == 'error' else ' (vicino al bordo).'))
        g_up[i], g_lat[i] = gu_min, gl_max

    # -- clearance to the real track and between cars -------------------------------
    min_clear = math.inf
    collision_steps = 0
    if with_coll and mesh is not None and mesh.tree is not None:
        prog.fraction(.75, 'Ingombri con i pezzi reali')
        cache = {}
        base = _baseline(cache, cars, fam, req.connector, req.clearance, req.ties, prof)
        interface = [b < prof['interface'] for b in base]
        channel = prof.get('channel')
        every = max(1, int(round(16. / ds)))
        idxs = list(range(0, n, every))
        if idxs[-1] != n - 1:
            idxs.append(n - 1)
        rolls = np.zeros((len(idxs), len(cars)))
        from scipy.spatial import cKDTree
        # neighbouring cars: points near the facing ends, interfaces excluded at rest
        pair = []
        for k in range(1, len(cars)):
            a, b = cars[k - 1], cars[k]
            # coupler hardware (tongues, tow bars, balls) moves by design: skip 10 mm around the pivots
            pa = a.points if a.rear_pivot is None else a.points[np.linalg.norm(a.points - a.rear_pivot, axis=1) > 10.]
            ta = cKDTree(pa if len(pa) else a.points)
            mb = b.points[:, 0] > b.bbox[1] - 25
            if b.front_pivot is not None:
                mb &= np.linalg.norm(b.points - b.front_pivot, axis=1) > 10.
            d0, _ = ta.query(b.points[mb], distance_upper_bound=3.)
            pair.append((ta, np.nonzero(mb)[0][d0 >= 3.]))
        for c_i, i in enumerate(idxs):
            if c_i % 10 == 0:
                prog.report(c_i, len(idxs), 'Ingombri con i pezzi reali')
            collision_steps += 1
            if channel:
                got = [_settle(pose, car, line, mesh, channel, float(v[i])) for pose, car in zip(poses[i], cars)]
                poses[i] = [g[0] for g in got]
                rolls[c_i] = [g[1] for g in got]
            for k, (pose, car) in enumerate(zip(poses[i], cars)):
                if not len(car.points):
                    continue
                W = _car_points_world(pose, car.points)
                d, who = mesh.query(W, upper=1.)
                free = ~interface[k]
                fin = np.isfinite(d)
                if fin.any():
                    dd = np.where(free & fin, d, np.inf)
                    if np.isfinite(dd).any():
                        min_clear = min(min_clear, float(dd.min()))
                    pen = np.where(fin, -d, -np.inf)     # penetration depth (>0 inside)
                    j = int(np.argmax(pen))
                    tol = .3
                    if pen[j] > tol:
                        piece, label = mesh.owners[who[j]]
                        sp, _, _ = line.project(W[j][None], pose.sB + (car.points[j, 0] - car.rear))
                        issues.add('ingombro', f'{k}:{label}', 'error', -pen[j], 0., i, sp[0],
                                   f'{car.label} urta «{label}»: compenetrazione {pen[j]:.1f} mm.')
                    else:
                        j2 = int(np.argmin(dd))
                        if np.isfinite(dd[j2]) and dd[j2] < prof['min_gap']:
                            piece, label = mesh.owners[who[j2]]
                            sp, _, _ = line.project(W[j2][None], pose.sB + (car.points[j2, 0] - car.rear))
                            issues.add('ingombro', f'{k}:{label}', 'warning', dd[j2], prof['min_gap'], i, sp[0],
                                       f'{car.label} passa a {dd[j2]:.2f} mm da «{label}».')
                if k > 0:
                    ta, sel = pair[k - 1]
                    if len(sel):
                        prev = poses[i][k - 1]
                        Q = prev.local(_car_points_world(pose, car.points[sel]))
                        d2, _ = ta.query(Q, distance_upper_bound=2.)
                        dm = float(d2.min())
                        if dm < .8:
                            ts = float((pose.sA + prev.sB) / 2)
                            issues.add('ingombro', f'{k}:vagoni', 'error' if dm < .4 else 'warning', dm, .8, i, ts,
                                       f'{cars[k - 1].label} e {car.label} si toccano (distanza {dm:.2f} mm): curva o cambio di pendenza troppo stretti.')

    if with_coll and mesh is not None and mesh.tree is not None and channel and len(idxs) > 1:
        # steps between two checked ones: interpolated roll (smooth animation, same envelope)
        checked = set(idxs)
        for i in range(n):
            if i in checked:
                continue
            poses[i] = [_roll_pose(pose, line, channel, float(np.interp(i, idxs, rolls[:, k])))
                        for k, pose in enumerate(poses[i])]

    # -- output -----------------------------------------------------------------------
    prog.fraction(.92, 'Preparazione dell’animazione')
    pick = np.unique(np.linspace(0, n - 1, min(n, req.max_steps)).round().astype(int))
    steps = []
    for i in pick:
        cars_out = []
        for pose in poses[i]:
            q = quat(pose.R)
            cars_out.append([round(float(x), 3) for x in (*pose.o, *q)])
        steps.append(dict(s=round(float(lead_s[i] - s0), 2), t=round(float(tt[i]), 4), v=round(float(v[i]), 1),
                          g=round(float(g_up[i]), 3), gl=round(float(g_lat[i]), 3), cars=cars_out,
                          cpl=[[round(float(x), 2) for x in c] for c in cpl[i][:len(cars) - 1]]))
    # elevation profile of the track (track s) and speed profile (lead position)
    ps_track = np.arange(0, total + 1e-9, max(2., total / 600))
    zt = line.at(ps_track)[:, 2]
    lead_track = np.mod(lead_s, total) if line.closed else lead_s
    order = np.argsort(lead_track)
    v_at = np.interp(ps_track, lead_track[order], v[order]) if n > 1 else np.full(len(ps_track), v[0])
    g_at = np.interp(ps_track, lead_track[order], g_up[order]) if n > 1 else np.full(len(ps_track), g_up[0])
    merged = issues.merged(lead_s - s0, line)
    for it in merged:
        it['track_s_from'] = round(float(line.wrap(it['track_s_from'])), 2)
        it['track_s_to'] = round(float(line.wrap(it['track_s_to'])), 2)
        it['track_s'] = round(float(line.wrap(it['track_s'])), 2)
    # family rule checks of the whole layout (e.g. no trailers in a loop)
    from .sim_kinematics import layout_rules
    rel = lead_s - s0
    vinfo = dict(lead=vcmd.style, module=vcmd.module_style if vcmd.modules else None, modules=len(cars) - 1)
    for sev, k, msg in layout_rules(fam.id, [m['id'] for m in line.meta], len(cars) - 1, vinfo):
        if not 0 <= k < len(line.meta):
            continue
        a, b = float(line.starts[k]), float(line.starts[k] + line.meta[k]['length'])
        inside = np.nonzero((lead_track >= a - 1e-6) & (lead_track <= b + 1e-6))[0]
        s_a, s_b = (float(rel[inside].min()), float(rel[inside].max())) if len(inside) else (0., 0.)
        merged.append(dict(kind='aggancio', key=f'regola:{k}', severity=sev, value=0., limit=None,
                           s_from=round(s_a, 2), s_to=round(s_b, 2), track_s_from=round(a, 2), track_s_to=round(b, 2),
                           track_s=round((a + b) / 2, 2), piece_index=k, piece_label=line.meta[k]['label'],
                           step=int(inside[0]) if len(inside) else 0, message=msg))
    merged.sort(key=lambda i: (-SEV_RANK[i['severity']], i['s_from']))
    counts = {s: sum(1 for i in merged if i['severity'] == s) for s in SEV_RANK}
    car_out = []
    id_of = [o['id'] for o in vobjs]
    for c in cars:
        car_out.append(dict(index=c.index, label=c.label, vid=c.vid, role=c.role, part_ids=[id_of[j] for j in c.parts],
                            front=round(c.front, 2), rear=round(c.rear, 2), hitch_front=c.hitch_front, lane=round(c.lane, 2),
                            contact=round(c.contact, 2), length=round(c.length, 1),
                            bbox=[round(x, 2) for x in c.bbox], axles=[round(x, 2) for x in c.axles],
                            coupler=None if c.coupler is None else dict(kind=c.coupler.kind, cone=c.coupler.cone, yaw=c.coupler.yaw, pitch=c.coupler.pitch,
                                                                        roll=c.coupler.roll, slack=c.coupler.slack)))
    centre = line.at(np.arange(0, total + 1e-9, max(3., total / 900)))
    summary = dict(
        ok=counts['error'] == 0, errors=counts['error'], warnings=counts['warning'], infos=counts['info'],
        min_clearance=None if not math.isfinite(min_clear) else round(min_clear, 2),
        min_underside=None if not math.isfinite(min_under) else round(min_under, 2),
        max_yaw=round(max_angles[0], 2), max_pitch=round(max_angles[1], 2), max_roll=round(max_angles[2], 2),
        max_misalignment=round(float(cpl[:, :, 3].max()) if len(cars) > 1 else 0., 3),
        max_wheel_deviation=round(worst_dev, 3),
        min_speed=round(float(v.min()), 1), max_speed=round(float(v.max()), 1),
        min_g=round(float(g_up.min()), 3), max_g=round(float(g_up.max()), 3), max_lateral_g=round(float(np.abs(g_lat).max()), 3),
        lap_time=round(float(tt[-1]), 2), length=round(total, 1), closed=line.closed,
        swept_left=round(float(lat_ext[:, :, 0].max()), 2), swept_right=round(float(lat_ext[:, :, 1].min()), 2),
        gravity=gravity, friction=mu, collision_checked=with_coll, collision_steps=collision_steps, steps=n,
        seconds=round(time.time() - t0, 2),
    )
    prog.fraction(1., 'Simulazione completata')
    return dict(
        family=fam.id, closed=line.closed, length=round(total, 2), start_s=round(float(s0), 2),
        steps=steps, issues=merged, summary=summary, notes=notes,
        centerline=[[round(float(x), 2) for x in p] for p in centre],
        piece_starts=[round(float(s), 2) for s in line.starts],
        pieces=[dict(index=k, id=m['id'], label=m['label'], start=round(line.starts[k], 2), length=round(m['length'], 2))
                for k, m in enumerate(line.meta)],
        profile=dict(s=[round(float(x), 2) for x in ps_track], z=[round(float(x), 2) for x in zt],
                     v=[round(float(x), 1) for x in v_at], g=[round(float(x), 3) for x in g_at]),
        vehicle=dict(command=vcmd.model_dump(mode='json'), objects=vobjs, cars=car_out),
        track_objects=objects,
    )


# ---------------------------------------------------------------------------
# fit check: one vehicle on one piece
# ---------------------------------------------------------------------------
def _brep_overlap(vpart, pose, track_parts, budget):
    """Exact volume (mm^3) of the overlap of a vehicle part posed by ``pose`` with track parts."""
    import cadquery as cq
    from ..mesh_cache import pose_matrix
    m, d = pose_matrix({'scale': vpart.get('scale', [1, 1, 1]), 'rotation': vpart.get('rotation', [0, 0, 0]),
                        'position': vpart.get('position', [0, 0, 0])})
    Rm = pose.R @ m
    tv = pose.R @ d + pose.o
    mat = cq.Matrix([[*Rm[0], tv[0]], [*Rm[1], tv[1]], [*Rm[2], tv[2]], [0., 0., 0., 1.]])
    vs = vpart['_shape'].transformShape(mat)
    vb = vs.BoundingBox()
    vol = 0.
    for tp in track_parts:
        if time.time() > budget:
            return None
        tm, td = pose_matrix({'scale': [1, 1, 1], 'rotation': tp.get('rotation', [0, 0, 0]), 'position': tp.get('position', [0, 0, 0])})
        ts = tp['_shape'].transformShape(cq.Matrix([[*tm[0], td[0]], [*tm[1], td[1]], [*tm[2], td[2]], [0., 0., 0., 1.]]))
        tb = ts.BoundingBox()
        if tb.xmin > vb.xmax or tb.xmax < vb.xmin or tb.ymin > vb.ymax or tb.ymax < vb.ymin or tb.zmin > vb.zmax or tb.zmax < vb.zmin:
            continue
        try:
            vol += max(0., vs.intersect(ts).Volume())
        except Exception:
            return None
    return vol


def fit_check(req):
    """Place one vehicle (and its modules) on one piece at a few stations."""
    from . import family, run_command, _path
    t0 = time.time()
    prog = _progress()
    fam = family(req.family)
    prof = profile(fam)
    item = TrackLayoutItem(piece=req.piece, path=req.path, options=dict(req.options))
    line, plan = Line.from_layout(fam, [item], 0.)
    line.closed = False
    prog.fraction(.05, 'Pezzo')
    parts, meshes, dump = _piece_parts(fam, item, req.connector, req.clearance, req.ties)
    tm = TrackMesh.build([(v, t, j) for j, (v, t) in enumerate(meshes)], None, None, cell=3., pad=3.)
    tm.owners = [(0, p.get('name', 'parte')) for p in parts]
    prog.fraction(.4, 'Veicolo')
    cars, ctx, vobjs, vcmd = build_train(fam, req.train, req.clearance)
    poser = Poser(line, cars)
    span = cars[0].front - min(c.rear for c in cars)
    L = line.length
    if L >= span + 4:
        lo, hi = span + 2., L - 2.
    else:
        lo = hi = (L + span) / 2
    stations = np.linspace(lo, hi, req.stations) if req.stations > 1 and hi > lo else np.array([(lo + hi) / 2])
    cache = {}
    base = _baseline(cache, cars, fam, req.connector, req.clearance, req.ties, prof)
    budget = t0 + 25.
    out = []
    for n_st, s in enumerate(stations):
        prog.report(n_st, len(stations), f'Posizione {n_st + 1} di {len(stations)}')
        ps = poser.place(float(s))
        st = dict(s=round(float(s), 2), cars=[])
        for k, (car, pose) in enumerate(zip(cars, ps)):
            probes = []
            if car.probes:
                Q = np.array([[p.x, p.u, p.v] for p in car.probes])
                W, _ = _probe_points(line, car, pose, Q)
                sp, du, dv = line.project(W, pose.sB + (Q[:, 0] - car.rear))
                for j, pr in enumerate(car.probes):
                    lat, vert = float(du[j] - pr.u), float(pr.v - dv[j])
                    on = 0 <= sp[j] <= L
                    ok = abs(lat) <= pr.lat and -pr.down <= vert <= pr.up
                    probes.append(dict(label=pr.label, lateral=round(lat, 3), lift=round(vert, 3), lat_tol=None if math.isinf(pr.lat) else pr.lat,
                                       up_tol=None if math.isinf(pr.up) else pr.up, on_piece=bool(on), ok=bool(ok or not on)))
            W = _car_points_world(pose, car.points)
            d, who = tm.query(W, upper=3.)
            fin = np.isfinite(d)
            pen = np.where(fin, -d, 0.)
            inside = pen > .05
            spacing2 = 4.
            approx = float(pen[inside].sum() * spacing2 * .5)
            free = base[k] >= prof['interface']
            dfree = np.where(free & fin, np.abs(d), np.inf)
            touching = sorted({tm.owners[w][1] for w in who[inside & (pen > .3)]})
            exact = None
            if req.exact and inside.any() and pen.max() > .3:
                vol = 0.
                for j in car.parts:
                    vp = ctx.parts[j]
                    if str(vp.get('mechanical_role', '')) in ('wheel', 'axle', 'pin'):
                        continue
                    r = _brep_overlap(vp, pose, parts, budget)
                    if r is None:
                        vol = None
                        break
                    vol += r
                exact = None if vol is None else round(vol, 3)
            st['cars'].append(dict(label=car.label, pose=[round(float(x), 3) for x in (*pose.o, *quat(pose.R))], probes=probes,
                                   wheels_ok=all(p['ok'] for p in probes),
                                   min_clearance=None if not np.isfinite(dfree).any() else round(float(dfree.min()), 3),
                                   max_penetration=round(float(pen.max()), 3) if fin.any() else 0.,
                                   interference_volume_points=round(approx, 2), interference_volume=exact, touching=touching))
        out.append(st)
    ok = all(c['wheels_ok'] and c['max_penetration'] <= .3 for st in out for c in st['cars'])
    msgs = []
    for st in out:
        for c in st['cars']:
            bad = [p for p in c['probes'] if not p['ok']]
            for p in bad:
                msgs.append(f's = {st["s"]:.0f} mm · {c["label"]}: {p["label"]} laterale {p["lateral"]:+.2f} mm, sollevamento {p["lift"]:+.2f} mm.')
            if c['max_penetration'] > .3:
                msgs.append(f's = {st["s"]:.0f} mm · {c["label"]} interferisce con {", ".join(c["touching"]) or "il pezzo"} '
                            f'({c["max_penetration"]:.1f} mm' + (f', {c["interference_volume"]:.1f} mm³' if c['interference_volume'] else '') + ').')
    piece = line.meta[0]
    return dict(family=fam.id, piece=piece['id'], piece_label=piece['label'], length=round(L, 2), ok=ok, stations=out,
                messages=msgs or ['Il veicolo si monta sul pezzo: ruote e guide in sede, nessuna interferenza.'],
                vehicle=dict(command=vcmd.model_dump(mode='json'), objects=vobjs,
                             cars=[dict(index=c.index, label=c.label, part_ids=[vobjs[j]['id'] for j in c.parts]) for c in cars]),
                seconds=round(time.time() - t0, 2))
