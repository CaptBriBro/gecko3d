"""Print splitting of oversized track pieces (command field / piece option ``bed``).

A piece whose deck part does not fit the chosen print volume is cut into segments
by planes perpendicular to its centreline (bounded rectangles around the cross
section, so the other turns of a helix are never touched). The cut faces of two
neighbouring segments are the same plane section, so the running surface stays
continuous (step 0 in the model). Each internal joint gets blind holes on both
sides and printed alignment pins sized with the ``press`` fit (the same fit as the
other pins and dowels of the kits); the faces are glued.

Every segment carries ``print_frame``: the rotation that lays it "flat" on the bed
(deck underside down along the segment's middle frame), used by the print layout
and by the fit check: loops and helices print as gentle arcs lying on their side
instead of tall towers.
"""
from __future__ import annotations

import math
import uuid

import numpy as np
import cadquery as cq

from ...domain.track import TrackPath
from .path import frames as path_frames, plan_length

DEFAULT_BED = (256., 256., 256.)
BED_MARGIN = 4.          # brim / skirt / homing margin on X and Y
PIN_DIAMETERS = (5., 4., 3., 2.5, 1.75)
FILAMENT_D = 1.75       # thinnest sections: a piece of 1.75 mm filament as the pin
PIN_WALL = 1.2           # material around a pin hole
PIN_COLOR = '#c3c9cf'
MAX_SEGMENTS = 12


def parse_bed(value):
    """Print volume: a number (cube edge, mm) or 'XxYxZ' / 'X×Y×Z' (same format as the castle kit).
    None / '' / 0 -> None (no splitting)."""
    if value in (None, '', 0):
        return None
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            dims = [float(value)] * 3
        else:
            dims = [float(t) for t in str(value).lower().replace('×', 'x').replace('*', 'x').split('x')]
            dims = dims * 3 if len(dims) == 1 else dims
        if len(dims) != 3 or min(dims) < 50 or max(dims) > 2000:
            raise ValueError
    except ValueError:
        raise ValueError(f'Piano di stampa «{value}» non valido: usa un numero (mm) o «XxYxZ», es. 256x256x256 '
                         '(da 50 a 2000 mm)') from None
    return tuple(dims)


def bed_label(bed):
    return '×'.join(f'{v:g}' for v in bed)


# ---------------------------------------------------------------------------
# geometry helpers
# ---------------------------------------------------------------------------
def edge_points(shape, deflection=.5):
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    pts = []
    for e in shape.Edges():
        d = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(e.wrapped), deflection)
        if d.IsDone():
            pts += [d.Value(i).Coord() for i in range(1, d.NbPoints() + 1)]
    if not pts:
        bb = shape.BoundingBox()
        pts = [(bb.xmin, bb.ymin, bb.zmin), (bb.xmax, bb.ymax, bb.zmax)]
    return np.array(pts, float)


def frame_matrix(f):
    """Rows (t, l, u): world -> frame-local (x along the path, y lateral, z up the deck)."""
    M = np.array([f.t, f.l, f.u], float)
    if np.linalg.det(M) < 0:        # keep a proper rotation whatever the lateral convention
        M[1] = -M[1]
    return M


def fit_on_bed(P, bed):
    """(fits, (a, b, h)) of a point cloud lying as given (z up) on ``bed``: footprint
    rotated about Z in 1° steps, X/Y usable with the margin."""
    lo, hi = P.min(0), P.max(0)
    h = float(hi[2] - lo[2])
    bx, by = sorted(bed[:2], reverse=True)
    bx, by = bx - BED_MARGIN, by - BED_MARGIN
    xy = P[:, :2] - P[:, :2].mean(0)
    ang = np.radians(np.arange(0., 180., 1.))
    c, s = np.cos(ang), np.sin(ang)
    X = xy[:, :1] * c - xy[:, 1:] * s
    Y = xy[:, :1] * s + xy[:, 1:] * c
    ex, ey = X.max(0) - X.min(0), Y.max(0) - Y.min(0)
    ok = (ex <= bx + 1e-6) & (ey <= by + 1e-6)
    k = int(np.argmax(ok)) if ok.any() else int(np.argmin(np.maximum(ex - bx, ey - by)))
    return bool(ok.any()) and h <= bed[2] + 1e-6, (float(ex[k]), float(ey[k]), h)


def part_fits(shape, bed, R=None):
    P = edge_points(shape)
    if R is not None:
        P = P @ R.T
    return fit_on_bed(P, bed)


def _print_rotation(sol, mid, bed):
    """Rotation (world -> bed) of a segment: deck underside down along its middle frame
    ("flat"), as built, or lying on its side (loops, helices: the arc flat on the bed) when
    that is much lower. None if no orientation fits."""
    flat = frame_matrix(mid)
    side = np.array([mid.t, mid.u, -np.array(mid.l, float)], float)
    P = edge_points(sol)
    got = [(R, *fit_on_bed(P @ R.T, bed)) for R in (flat, np.eye(3), side)]
    h_side = got[2][2][2] if got[2][1] else math.inf
    for R, ok, dims in got[:2]:
        if ok and dims[2] <= 2 * h_side:
            return R
    for R, ok, _ in got:
        if ok:
            return R
    return None


def _rotation_angles(R):
    """(roll, pitch, yaw) degrees of R = Rz(yaw) Ry(pitch) Rx(roll) (scene convention of ``place``)."""
    pitch = -math.asin(max(-1., min(1., R[2, 0])))
    roll = math.atan2(R[2, 1], R[2, 2])
    yaw = math.atan2(R[1, 0], R[0, 0])
    return math.degrees(roll), math.degrees(pitch), math.degrees(yaw)


def _polygon_inside(pts, polys):
    """Even-odd test of 2D points against a list of closed polylines (outer + holes)."""
    inside = np.zeros(len(pts), bool)
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    for poly in polys:
        a, b = poly, np.roll(poly, -1, axis=0)
        ya, yb = a[:, 1][None], b[:, 1][None]
        xa, xb = a[:, 0][None], b[:, 0][None]
        cond = (ya > y) != (yb > y)
        xi = xa + (y - ya) * (xb - xa) / np.where(yb == ya, 1e-12, yb - ya)
        inside ^= (cond & (x < xi)).sum(1) % 2 == 1
    return inside


def _boundary_distance(pts, polys):
    best = np.full(len(pts), np.inf)
    for poly in polys:
        a, b = poly, np.roll(poly, -1, axis=0)
        ab = b - a
        L2 = np.maximum((ab ** 2).sum(1), 1e-12)
        ap = pts[:, None, :] - a[None]
        t = np.clip((ap * ab[None]).sum(2) / L2[None], 0, 1)
        d = np.linalg.norm(ap - t[..., None] * ab[None], axis=2).min(1)
        best = np.minimum(best, d)
    return best


def _face_polys(face, origin, M):
    """Closed polylines (frame-local y, z) of the wires of a planar cut face."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.BRepTools import BRepTools_WireExplorer
    from OCP.GCPnts import GCPnts_QuasiUniformDeflection
    from OCP.TopAbs import TopAbs_REVERSED
    out = []
    for w in face.Wires():
        pts = []
        walk = BRepTools_WireExplorer(w.wrapped)          # edges one after the other, each with its direction
        while walk.More():
            e = walk.Current()
            d = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(e), .1)
            back = e.Orientation() == TopAbs_REVERSED
            walk.Next()
            if d.IsDone():
                q = [d.Value(i).Coord() for i in range(1, d.NbPoints() + 1)][::-1 if back else 1]
                pts += q[:-1] if len(q) > 1 else q
        if len(pts) >= 3:
            L = (np.array(pts) - origin) @ M.T
            out.append(L[:, 1:3])
    return out


def _pin_sites(polys, press):
    """[(diameter, (y, z)), ...] of the alignment pins of a cut section: the largest pin where
    the section is thickest, then a second pin (largest that fits) as far from it as possible."""
    if not polys:
        return []
    allp = np.concatenate(polys)
    lo, hi = allp.min(0), allp.max(0)
    step = max(.25, min(.6, float(max(hi - lo)) / 160))
    gy, gz = np.meshgrid(np.arange(lo[0], hi[0] + step, step), np.arange(lo[1], hi[1] + step, step))
    G = np.stack([gy.ravel(), gz.ravel()], 1)
    G = G[_polygon_inside(G, polys)]
    if not len(G):
        return []
    dist = _boundary_distance(G, polys)
    need = {d: d / 2 + press + (PIN_WALL if d > FILAMENT_D else .8) for d in PIN_DIAMETERS}
    first = next((d for d in PIN_DIAMETERS if (dist >= need[d]).any()), None)
    if first is None:
        return []
    ok = dist >= need[first]
    C = G[ok]
    # first pin: the thickest place, preferring the lateral extreme (widest pin spacing)
    a = C[int(np.argmax(np.abs(C[:, 0] - (lo[0] + hi[0]) / 2) + 1e-3 * dist[ok]))]
    out = [(first, tuple(a))]
    for d in PIN_DIAMETERS:
        if d > first:
            continue
        C2 = G[dist >= need[d]]
        if not len(C2):
            continue
        far = np.linalg.norm(C2 - a, axis=1)
        j = int(np.argmax(far))
        if far[j] >= first / 2 + d / 2 + 3 and far[j] >= 2 * first:
            out.append((d, tuple(C2[j])))
            break
    return out


def _pin_part(d, length, origin, axis, name, track_piece):
    """Printed alignment pin: cylinder with 0.4 mm chamfers, centred on ``origin`` along ``axis``."""
    from .builder import place
    pin = cq.Workplane('XY').circle(d / 2).extrude(length).edges().chamfer(min(.4, d / 8)).val()
    pin = pin.translate(cq.Vector(0, 0, -length / 2))
    z = cq.Vector(*axis)
    xref = cq.Vector(0, 0, 1) if abs(axis[2]) < .9 else cq.Vector(1, 0, 0)
    x = xref.cross(z).normalized()
    pl = cq.Plane(origin=cq.Vector(*origin), xDir=x, normal=z)
    pin = pin.moved(cq.Location(pl))
    part = dict(id=str(uuid.uuid4()), name=name, type='track_part', params={}, position=[0, 0, 0], rotation=[0, 0, 0],
                scale=[1, 1, 1], color=PIN_COLOR, visible=True, cuts=[], mechanical_role='pin', _shape=pin,
                track_piece=track_piece)
    place(part)
    return part


# ---------------------------------------------------------------------------
# splitting
# ---------------------------------------------------------------------------
def _envelope(P, F, Fp):
    """Frame-local lateral / vertical extent of the material around the centreline."""
    from scipy.spatial import cKDTree
    _, idx = cKDTree(Fp).query(P)
    loc = np.einsum('nij,nj->ni', F[idx], P - Fp[idx])
    return loc[:, 1].min(), loc[:, 1].max(), loc[:, 2].min(), loc[:, 2].max()


def _cutter(f, env, margin=3.):
    y0, y1, z0, z1 = env
    o = np.array(f.p, float)
    t, l, u = (np.array(v, float) for v in (f.t, f.l, f.u))
    corners = [o + (y0 - margin) * l + (z0 - margin) * u, o + (y1 + margin) * l + (z0 - margin) * u,
               o + (y1 + margin) * l + (z1 + margin) * u, o + (y0 - margin) * l + (z1 + margin) * u]
    w = cq.Wire.makePolygon([cq.Vector(*c) for c in corners], close=True)
    return cq.Face.makeFromWires(w)


def _solids(shape):
    return list(shape.Solids()) if shape.ShapeType() in ('Compound', 'CompSolid') else [shape]


def _segment_frames(path: TrackPath):
    n = int(min(800, max(40, plan_length(path) / 2)))
    fr = path_frames(path.model_copy(update=dict(samples=0)), n)
    s = np.array([f.s for f in fr])
    return fr, s


def split_shape(shape, path: TrackPath, bed, press=.1):
    """Segments of ``shape`` fitting ``bed`` lying flat (``print_frame``), or None if the shape
    already fits. Returns dict(segments=[(solid, R)], cuts=[dict(s, frame, sites, d)])."""
    P = edge_points(shape)
    if fit_on_bed(P, bed)[0]:
        return None
    fr, S = _segment_frames(path)
    F = np.array([frame_matrix(f) for f in fr])
    Fp = np.array([f.p for f in fr], float)
    env = _envelope(P, F, Fp)
    L = float(S[-1])
    from scipy.spatial import cKDTree
    tree = cKDTree(Fp)
    for n in range(2, MAX_SEGMENTS + 1):
        cuts_s = [L * k / n for k in range(1, n)]
        cut_fr = [fr[int(np.argmin(np.abs(S - s)))] for s in cuts_s]
        res = shape.split(*[_cutter(f, env) for f in cut_fr])
        groups = [[] for _ in range(n)]
        cut_at = np.array([f.s for f in cut_fr])
        for sol in _solids(res):
            c = np.array(sol.Center().toTuple())
            k = int(np.searchsorted(cut_at, S[tree.query(c)[1]]))
            groups[min(k, n - 1)].append(sol)
        if any(not g for g in groups):
            continue
        segs, ok = [], True
        for k, g in enumerate(groups):
            sol = g[0] if len(g) == 1 else g[0].fuse(*g[1:]).clean()
            a = 0 if k == 0 else cut_at[k - 1]
            b = L if k == n - 1 else cut_at[k]
            mid = fr[int(np.argmin(np.abs(S - (a + b) / 2)))]
            R = _print_rotation(sol, mid, bed)
            if R is None:
                ok = False
                break
            segs.append((sol, R))
        if not ok:
            continue
        cuts = []
        for k, f in enumerate(cut_fr):
            M = frame_matrix(f)
            o = np.array(f.p, float)
            polys = []
            for face in segs[k][0].Faces():
                if face.geomType() != 'PLANE':
                    continue
                nrm = np.array(face.normalAt().toTuple())
                cen = np.array(face.Center().toTuple())
                if abs(abs(nrm @ M[0]) - 1) < 1e-6 and abs((cen - o) @ M[0]) < 1e-4:
                    polys += _face_polys(face, o, M)
            cuts.append(dict(s=float(f.s), frame=f, sites=_pin_sites(polys, press)))
        return dict(segments=segs, cuts=cuts, n=n)
    raise ValueError(f'Il pezzo non si divide in tratti da {bed_label(bed)} mm (massimo {MAX_SEGMENTS} tratti): '
                     'scegli un piatto più grande.')


def _drill(seg, origin, axis, d, depth, press):
    """Blind hole in ``seg`` from ``origin`` along ``axis``; None if it would break out."""
    hole = cq.Solid.makeCylinder(d / 2 + press, depth + .3, cq.Vector(*(origin - .01 * axis)), cq.Vector(*axis))
    v0 = seg.Volume()
    out = seg.cut(hole).clean()
    if abs((v0 - out.Volume()) - hole.Volume()) > .02 * hole.Volume():
        return None
    return out


def split_parts(parts, path: TrackPath, bed, fits=None):
    """Split the oversized deck parts (role 'track', piece-local) of a piece for ``bed``.
    Returns (parts, info) with info = [dict(name, n, pins, d)] for the notes."""
    press = float(fits.get('press', .1)) if fits is not None else .1
    out, info = [], []
    for p in parts:
        shp = p.get('_shape')
        if (p.get('mechanical_role') != 'track' or shp is None or any(abs(v) > 1e-9 for v in p['position'])
                or any(abs(v) > 1e-9 for v in p['rotation'])):
            out.append(p)
            continue
        res = split_shape(shp, path, bed, press)
        if res is None:
            out.append(p)
            continue
        segs = [list(sr) for sr in res['segments']]
        pins = []
        for k, cut in enumerate(res['cuts']):
            f = cut['frame']
            t = np.array(f.t, float)
            for d, (y, z) in cut['sites']:
                o = np.array(f.p, float) + y * np.array(f.l, float) + z * np.array(f.u, float)
                for depth in (max(6., 2 * d), 1.5 * d + 1, d + 1.5):
                    a = _drill(segs[k][0], o, -t, d, depth, press)
                    b = _drill(segs[k + 1][0], o, t, d, depth, press) if a is not None else None
                    if a is not None and b is not None:
                        segs[k][0], segs[k + 1][0] = a, b
                        pins.append((d, 2 * depth - .6, o, t))
                        break
        n = len(segs)
        for k, (sol, R) in enumerate(segs):
            q = {kk: v for kk, v in p.items() if kk != '_shape'}
            q.update(id=str(uuid.uuid4()), name=f'{p["name"]} · tratto {k + 1}/{n}', _shape=sol,
                     print_frame=list(_rotation_angles(R)), print_segment=dict(index=k + 1, of=n, bed=list(bed)))
            out.append(q)
        for j, (d, ln, o, t) in enumerate(pins):
            if d <= FILAMENT_D:
                q = _pin_part(d, ln, tuple(o), tuple(t), f'{p["name"]} · spezzone di filamento Ø{d:g}×{ln:.0f} {j + 1}',
                              p.get('track_piece'))
                q['mechanical_role'] = 'reference'      # cut from the spool, not printed
                q['manufacturing_reference'] = True
            else:
                q = _pin_part(d, ln, tuple(o), tuple(t), f'{p["name"]} · spina Ø{d:g}×{ln:.0f} {j + 1}', p.get('track_piece'))
            out.append(q)
        info.append(dict(name=p['name'], n=n, pins=len(pins), d=sorted({d for d, *_ in pins}),
                         joints=len(res['cuts']), press=press, bed=list(bed),
                         filament=sum(1 for d, *_ in pins if d <= FILAMENT_D)))
        out[-n - len(pins)]['print_split'] = info[-1]     # first segment carries the summary (notes)
    return out, info


def split_notes(info):
    out = []
    for i in info:
        pins = (f'{i["pins"]} spine Ø{"/".join(f"{d:g}" for d in i["d"])} mm (incastro a pressione '
                f'{i["press"]:+.2f} mm' + (f', {i["filament"]} di filamento' if i.get('filament') else '') + ')'
                if i['pins'] else 'nessuna spina (sezione troppo sottile)')
        joints = '1 giunto interno' if i['joints'] == 1 else f'{i["joints"]} giunti interni'
        out.append(f'Stampa: «{i["name"]}» diviso in {i["n"]} tratti per il piatto {bed_label(i["bed"])} mm, '
                   f'{joints} con {pins}; incolla le facce di taglio: il piano di corsa resta '
                   'continuo. Nella disposizione di stampa ogni tratto è già orientato (disteso sul fondo o sul fianco).')
    return out
