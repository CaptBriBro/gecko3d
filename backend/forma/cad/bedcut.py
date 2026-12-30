"""Any finished part larger than the print bed, divided into pieces with their connectors.

A part is cut in the orientation it is printed in (``print_frame``), so every piece still lies
the way the part was designed for: vertical cuts when it is too wide, level cuts when it is too
tall. Each cut is one plane, moved a little when the middle would leave slivers or loose bits.
Where two pieces touch they get

* **dowels** in blind holes, two when there is room, sized on the thickness (``press`` fit);
* or, in sheets too thin for a dowel, a **butterfly key** across the joint (``sliding`` fit).

Dowels and keys are separate printed parts. ``divide`` is the only entry point.
"""
from __future__ import annotations

import math
import uuid

import cadquery as cq
import numpy as np

from .castle.bedsplit import TAN15, _bowtie, _prism
from .track.print_split import BED_MARGIN, FILAMENT_D, PIN_COLOR, _pin_sites, _rotation_angles, edge_points, fit_on_bed

MAX_PIECES = 24          # of one part
SLIVER = 6.              # mm: a piece must not be thinner than this along the cut
SHIFTS = (0., .06, -.06, .12, -.12, .18, -.18, .24, -.24, .3, -.3)
AXES = np.eye(3)
KEYS = (14., 10., 7.)    # lengths of the butterfly keys
WALL = .8                # least material around a dowel hole
TOUCH = 4.               # mm²: smaller contacts need no connector


def _rotation(angles):
    r, p, y = (math.radians(a) for a in angles)
    X = np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
    Y = np.array([[math.cos(p), 0, math.sin(p)], [0, 1, 0], [-math.sin(p), 0, math.cos(p)]])
    Z = np.array([[math.cos(y), -math.sin(y), 0], [math.sin(y), math.cos(y), 0], [0, 0, 1]])
    return Z @ Y @ X


def _turn(shape, R):
    """The shape rotated about the origin."""
    if np.allclose(R, np.eye(3), atol=1e-12):
        return shape
    from OCP.gp import gp_Trsf
    t = gp_Trsf()
    t.SetValues(*R[0], 0., *R[1], 0., *R[2], 0.)
    return shape.moved(cq.Location(t))


def _room(bed):
    """``fit_on_bed`` keeps a margin that finished tiles of the other generators already use up."""
    return bed[0] + BED_MARGIN, bed[1] + BED_MARGIN, bed[2]


def _yaw(P, bed):
    """Turn in degrees on the bed that makes the points fit, or None: straight first, then sideways, then at an angle."""
    size = P.max(0) - P.min(0) - 1e-6
    if size[2] > bed[2]:
        return None
    for yaw, (a, b) in ((0., size[:2]), (90., size[1::-1])):
        if a <= bed[0] and b <= bed[1]:
            return yaw
    if not fit_on_bed(P, _room(bed))[0]:
        return None
    best = None
    for a in np.radians(np.arange(1., 180.)):
        x, y = P[:, 0] * math.cos(a) - P[:, 1] * math.sin(a), P[:, 0] * math.sin(a) + P[:, 1] * math.cos(a)
        spare = min(bed[0] - np.ptp(x), bed[1] - np.ptp(y))
        if spare >= -1e-6 and (best is None or spare > best[0]):
            best = spare, math.degrees(a)
    return best and best[1]


def _halves(shape, axis, at):
    """Solids below and above a plane across one axis, or None when the cut is not clean."""
    bb = shape.BoundingBox()
    lo, hi = np.array([bb.xmin, bb.ymin, bb.zmin]) - 5, np.array([bb.xmax, bb.ymax, bb.zmax]) + 5
    out = []
    for a, b in ((lo[axis], at), (at, hi[axis])):
        p, q = lo.copy(), hi.copy()
        p[axis], q[axis] = a, b
        out.append(list(shape.intersect(cq.Solid.makeBox(*(q - p), cq.Vector(*p))).Solids()))
    whole = shape.Volume()
    if not all(out) or not all(s.isValid() for side in out for s in side) or abs(sum(s.Volume() for side in out for s in side) - whole) > 1e-3 * whole:
        return None
    return out


def _thickness(solid, axis):
    bb = solid.BoundingBox()
    return (bb.xlen, bb.ylen, bb.zlen)[axis]


def _cut_once(shape, bed):
    """(axis, position, lower solids, upper solids) of the best single cut."""
    bb = shape.BoundingBox()
    size, lo = np.array([bb.xlen, bb.ylen, bb.zlen]), np.array([bb.xmin, bb.ymin, bb.zmin])
    # the long side goes along the long side of the bed
    flat = sorted(bed[:2]) if size[0] < size[1] else sorted(bed[:2], reverse=True)
    use = np.array([flat[0] - BED_MARGIN, flat[1] - BED_MARGIN, bed[2]])
    order = sorted((i for i in range(3) if size[i] > use[i] + 1e-6), key=lambda i: -size[i] / use[i]) or [int(np.argmax(size[:2]))]
    best = None
    for axis in order:
        n = max(2, math.ceil(size[axis] / use[axis] - 1e-9))
        k = n // 2
        for s in SHIFTS:
            at = size[axis] * k / n + s * size[axis] / n
            if s and (at > k * use[axis] or size[axis] - at > (n - k) * use[axis]):       # one more piece only as a last resort
                extra = 1
            else:
                extra = 0
            got = _halves(shape, axis, lo[axis] + at)
            if got is None:
                continue
            bits = got[0] + got[1]
            bad = sum(_thickness(b, axis) < SLIVER for b in bits)
            score = (bad, extra + len(bits) - 2, abs(s))
            if best is None or score < best[0]:
                best = score, axis, float(lo[axis] + at), got
            if score[:2] == (0, 0):
                break
        if best and best[0][0] == 0:
            break
    if best is None:
        raise ValueError('non si riesce a tagliarlo in modo pulito')
    return best[1], best[2], best[3]


def _pieces(shape, bed):
    """Pieces fitting the bed and the cuts between them: [solid], {(axis, position)}."""
    todo, done, cuts = [shape], [], []
    while todo:
        s = todo.pop()
        if _yaw(edge_points(s), bed) is not None:
            done.append(s)
            continue
        if len(done) + len(todo) >= MAX_PIECES:
            raise ValueError(f'servono più di {MAX_PIECES} pezzi')
        axis, at, (a, b) = _cut_once(s, bed)
        if (axis, at) not in cuts:
            cuts.append((axis, at))
        todo += a + b
    done.sort(key=lambda s: tuple(round(v, 1) for v in (s.BoundingBox().zmin, s.BoundingBox().ymin, s.BoundingBox().xmin)))
    return done, cuts


def _frame(axis):
    """Rows (along the cut's normal, two directions in its plane); the last one is up for a vertical cut."""
    return np.array([AXES[axis], AXES[(axis + 1) % 3], AXES[(axis + 2) % 3]]) if axis != 1 else np.array([AXES[1], -AXES[0], AXES[2]])


def _section(solid, axis, at, side, M):
    """Outline of the faces of a piece on the plane of a cut, seen in the plane; ``side`` = which way they look."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    out = []
    for f in solid.Faces():
        if f.geomType() != 'PLANE':
            continue
        n, c = np.array(f.normalAt().toTuple()), np.array(f.Center().toTuple())
        if n[axis] * side < 1 - 1e-6 or abs(c[axis] - at) > 1e-4:
            continue
        V, tris = f.tessellate(.05)
        P = np.array([v.toTuple() for v in V]) @ M[1:].T
        out += [q for q in (Polygon(P[list(t)]) for t in tris) if q.area > 1e-9]
    return unary_union(out).buffer(.01, join_style='mitre').buffer(-.01, join_style='mitre')       # neighbouring faces become one


def _loops(area):
    return [np.array(r.coords)[:-1] for g in getattr(area, 'geoms', [area]) if g.geom_type == 'Polygon' and g.area > .5 for r in (g.exterior, *g.interiors)]


def _triangles(solid):
    """Corners of the triangles of the surface, (n, 3, 3)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopLoc import TopLoc_Location
    BRepMesh_IncrementalMesh(solid.wrapped, .1, False, .4, False)
    out = []
    for f in solid.Faces():
        at = TopLoc_Location()
        mesh = BRep_Tool.Triangulation_s(f.wrapped, at)
        if mesh is None:
            continue
        move = at.Transformation()
        V = np.array([mesh.Node(i).Transformed(move).Coord() for i in range(1, mesh.NbNodes() + 1)])
        out.append(V[np.array([mesh.Triangle(i).Get() for i in range(1, mesh.NbTriangles() + 1)]) - 1])
    return np.concatenate(out)


def _distance(P, T):
    """Least distance of the points from the triangles."""
    P = P[:, None]
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    best, inside = np.full(np.broadcast_shapes(P.shape[:2], (1, len(T))), np.inf), True
    for p, q in ((a, b), (b, c), (c, a)):
        e, w = q - p, P - p
        t = np.clip((w * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-12), 0, 1)
        best = np.minimum(best, np.linalg.norm(w - t[..., None] * e, axis=-1))
        inside &= (np.cross(e, w) * n).sum(-1) >= 0
    return np.where(inside, np.abs(((P - a) * n).sum(-1)), best).min()


def _free(T, c, axis, sign, r, depth):
    """A hole of this radius stays inside the solid: ``T`` = its triangles, without those on the face of the cut."""
    T = T[np.abs(T[:, :, axis] - c[axis]).max(axis=1) > 1e-3]
    return _distance(c + np.arange(0., depth + 1., 1.)[:, None] * AXES[axis] * sign, T) > r + WALL


def _bore(solid, c, axis, sign, r, depth):
    """Blind hole from ``c`` across a cut; None if the solid does not come out sound."""
    hole = cq.Solid.makeCylinder(r, depth, cq.Vector(*c), cq.Vector(*(AXES[axis] * sign)))
    out = solid.cut(hole).Solids()
    return out[0] if len(out) == 1 and out[0].isValid() else None


def _dowels(pieces, i, j, axis, at, area, M, press):
    """Drills the two pieces; [(diameter, length, centre)]."""
    from shapely.geometry import Point
    out, o = [], AXES[axis] * at
    skin = _triangles(pieces[i]), _triangles(pieces[j])
    for _ in range(12):
        sites = _pin_sites(_loops(area), press)
        if not sites:
            break
        d, (u, v) = sites[-1] if out and len(sites) > 1 else sites[0]
        c = o + u * M[1] + v * M[2]
        for depth in (max(6., 2 * d), 1.5 * d + 1, d + 1.5):
            if not (_free(skin[0], c, axis, -1, d / 2 + press, depth + .3) and _free(skin[1], c, axis, 1, d / 2 + press, depth + .3)):
                continue
            a, b = _bore(pieces[i], c, axis, -1, d / 2 + press, depth + .3), _bore(pieces[j], c, axis, 1, d / 2 + press, depth + .3)
            if a is not None and b is not None:
                pieces[i], pieces[j] = a, b
                skin = _triangles(a), _triangles(b)
                out.append((d, 2 * depth - .6, c))
                break
        area = area.difference(Point(u, v).buffer(3 * d if out and out[-1][2] is c else d))
        if len(out) == 2:
            break
    return out


def _keys(pieces, i, j, axis, at, area, M, slide):
    """Butterfly keys through a thin sheet, across a vertical cut: solids of the keys."""
    parts = sorted((g for g in getattr(area, 'geoms', [area]) if g.geom_type == 'Polygon'), key=lambda g: -g.area)[:1]
    if axis == 2 or not parts:
        return []
    u0, _, u1, _ = parts[0].bounds
    for length in KEYS:                                   # the largest that leaves enough sheet around it
        neck = .36 * length
        wide = neck + length * TAN15
        if u1 - u0 < wide + 2 * max(1.2, .18 * length):
            continue
        out = []
        for f in ((.25, .75) if u1 - u0 > 4 * length else (.5,)):
            key = _key(pieces, i, j, AXES[axis] * at + (u0 + f * (u1 - u0)) * M[1], u0 + f * (u1 - u0), parts[0], M, length / 2, neck, wide, slide)
            out += [key] if key else []
        if out:
            return out
    return []


def _key(pieces, i, j, c, u, sheet, M, a, neck, wide, slide):
    from shapely.geometry import LineString
    z0, height = sheet.bounds[1], []
    for q in (u - wide / 2, u, u + wide / 2):
        hit = LineString([(q, z0 - 1), (q, z0 + 500)]).intersection(sheet)
        height.append(hit.length if hit.geom_type == 'LineString' and abs(hit.bounds[1] - z0) < .05 else 0.)
    h = min(height)
    if h < 1.:
        return None

    def prism(grow, z, tall):
        return _prism([tuple((c + x * M[0] + y * M[1])[:2]) for x, y in _bowtie(a + grow, neck + 2 * grow, wide + 2 * grow)], z, tall)
    key, pocket = prism(0., z0, h), prism(slide, z0 - 1, 500.)
    got = [pieces[k].cut(pocket) for k in (i, j)]
    if sum(key.intersect(pieces[k]).Volume() for k in (i, j)) < .97 * key.Volume() or any(len(s.Solids()) != 1 or not s.isValid() for s in got):
        return None
    pieces[i], pieces[j] = (s.Solids()[0] for s in got)
    return key


def _dowel(d, length, c, axis):
    pin = cq.Workplane('XY').circle(d / 2).extrude(length).edges().chamfer(min(.4, d / 8)).val().translate(cq.Vector(0, 0, -length / 2))
    R = np.eye(3) if axis == 2 else _rotation((0, 90, 0)) if axis == 0 else _rotation((-90, 0, 0))
    return _turn(pin, R).translate(cq.Vector(*c)), R


def divide(parts, bed, press=.1, slide=.2, skip=()):
    """(parts, notes): the ones larger than ``bed`` = (x, y, z) mm become pieces with their connectors.

    ``skip``: roles that are not printed."""
    out, said = [], []
    for p in parts:
        shape = p.get('_shape')
        if shape is None or p.get('mechanical_role') in skip or p.get('manufacturing_reference'):
            out.append(p)
            continue
        bb = shape.BoundingBox()
        R = _rotation(p.get('print_frame') or (0, 0, 0))
        if not p.get('print_frame') and bb.xlen <= bed[0] and bb.ylen <= bed[1] and bb.zlen <= bed[2]:
            out.append(p)
            continue
        lying = _turn(shape, R)
        yaw = _yaw(edge_points(lying), bed)
        if yaw is not None:
            if yaw:
                p['print_frame'] = list(_rotation_angles(_rotation((0, 0, yaw)) @ R))
            out.append(p)
            continue
        try:
            got, joints = _split(lying, bed, press, slide)
        except ValueError as e:
            raise ValueError(f'«{p["name"]}» è più grande del piatto ({bed[0]:g} × {bed[1]:g} × {bed[2]:g} mm) e {e}: riduci le misure o usa un piatto più grande.') from None
        out += _finished(p, got, joints, R, bed)
        said.append(_note(p['name'], got, joints, bed))
    return out, said


def _split(lying, bed, press, slide):
    pieces, cuts = _pieces(lying, bed)
    joints = dict(pins=[], keys=[], bare=0)
    for axis, at in cuts:
        M = _frame(axis)
        faces = [(_section(s, axis, at, 1, M), _section(s, axis, at, -1, M)) for s in pieces]
        for i, (below, _) in enumerate(faces):
            for j, (_, above) in enumerate(faces):
                if i == j or below.is_empty or above.is_empty:
                    continue
                area = below.intersection(above)
                if area.area < TOUCH:
                    continue
                pins = _dowels(pieces, i, j, axis, at, area, M, press)
                keys = [] if pins else _keys(pieces, i, j, axis, at, area, M, slide)
                joints['pins'] += [(*q, axis) for q in pins]
                joints['keys'] += keys
                joints['bare'] += not pins and not keys
    from OCP.BRepTools import BRepTools
    for s in pieces:
        BRepTools.Clean_s(s.wrapped)                      # rough triangles left behind would make sizes and pictures inexact
    return pieces, joints


def _finished(p, pieces, joints, R, bed):
    def like(name, shape, turn, **more):
        q = {k: v for k, v in p.items() if k not in ('_shape', 'snap_faces', 'print_frame')}
        q.update(id=str(uuid.uuid4()), name=name, _shape=_turn(shape, R.T), **more)
        if not np.allclose(turn, np.eye(3), atol=1e-9):
            q['print_frame'] = list(_rotation_angles(turn))
        return q
    out, n = [], len(pieces)
    for k, s in enumerate(pieces):
        yaw = _yaw(edge_points(s), bed) or 0.
        out.append(like(f'{p["name"]} · pezzo {k + 1}/{n}', s, _rotation((0, 0, yaw)) @ R, print_segment=dict(index=k + 1, of=n, bed=list(bed))))
    if p.get('snap_faces'):
        out[0]['snap_faces'] = p['snap_faces']
    for d, length, c, axis in joints['pins']:
        shape, turn = _dowel(d, length, c, axis)
        what = 'spezzone di filamento' if d <= FILAMENT_D else 'spina'
        q = like(f'{p["name"]} · {what} Ø{d:g} × {length:.0f} mm', shape, turn.T @ R, color=PIN_COLOR, mechanical_role='scenery_pin' if d > FILAMENT_D else 'reference')
        q.pop('see_through', None)
        if d <= FILAMENT_D:
            q['manufacturing_reference'] = True                    # cut from the spool, not printed
        out.append(q)
    return out + [like(f'{p["name"]} · chiave a farfalla', s, R) for s in joints['keys']]


def _note(name, pieces, joints, bed):
    from collections import Counter
    pins = Counter((d, round(length)) for d, length, *_ in joints['pins'])
    has = [f'{n} {"spezzoni di filamento" if d <= FILAMENT_D else "spine" if n > 1 else "spina"} Ø{d:g} × {length} mm' for (d, length), n in sorted(pins.items(), reverse=True)]
    if joints['keys']:
        has.append(f'{len(joints["keys"])} chiav{"i" if len(joints["keys"]) > 1 else "e"} a farfalla')
    text = f'«{name}» è più grande del piatto ({bed[0]:g} × {bed[1]:g} × {bed[2]:g} mm): diviso in {len(pieces)} pezzi' + (f', uniti con {" e ".join(has)}. Infila i connettori e incolla.' if has else '.')
    if joints['bare']:
        text += ' ⚠ Un giunto è troppo sottile per un connettore: va solo incollato.' if joints['bare'] == 1 else f' ⚠ {joints["bare"]} giunti sono troppo sottili per un connettore: vanno solo incollati.'
    return text
