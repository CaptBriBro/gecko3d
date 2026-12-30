"""Fast exact interference for recipe parts (``track_part``: tracks, castles).

The exact boolean of two parts depends only on their two local B-reps and on the
pose of one relative to the other, so each pair is a cached task of the shared CAD
pool (``forma.cad.parallel``): key = (recipe A, recipe B, relative pose, clearance)
+ the generator code salt. Moving the whole scene, or any edit that does not
change a pair, re-uses the result; the remaining exact checks run in parallel,
with progress, cancellation and crash isolation. Broad phase: world AABB from the
cached local bounding box of each shape (8 transformed corners, conservative).
"""
from __future__ import annotations

import threading

import numpy as np

_bbox_lock = threading.Lock()
_bboxes: dict[int, tuple] = {}     # id(shape) -> (shape, corners (8, 3))


def eligible(o) -> bool:
    return (o.get('type') == 'track_part' and isinstance(o.get('track_recipe'), dict)
            and not o.get('cuts') and all(abs(v - 1) <= 1e-8 for v in o['scale']))


def local_shape(o):
    from .track.store import shape_for
    return shape_for(o['track_recipe'])


def _corners(shape):
    with _bbox_lock:
        hit = _bboxes.get(id(shape))
        if hit is not None and hit[0] is shape:
            return hit[1]
    b = shape.BoundingBox()
    c = np.array([(x, y, z) for x in (b.xmin, b.xmax) for y in (b.ymin, b.ymax) for z in (b.zmin, b.zmax)])
    with _bbox_lock:
        if len(_bboxes) > 4000:
            _bboxes.clear()
        _bboxes[id(shape)] = (shape, c)
    return c


def world_aabb(o, shape):
    """(min (3,), max (3,)) enclosing ``shape`` posed like ``o`` (never smaller than the exact box)."""
    from .mesh_cache import pose_matrix
    m, d = pose_matrix(o)
    w = _corners(shape) @ m.T + d
    return w.min(0), w.max(0)


def relative_pose(oa, ob):
    """B's pose in A's local frame: 3x4 [R | t], rounded (cache key and exact op input)."""
    from .mesh_cache import pose_matrix
    ra, da = pose_matrix(oa)
    rb, db = pose_matrix(ob)
    r = ra.T @ rb
    t = ra.T @ (db - da)
    return [[round(float(r[i][j]), 12) for j in range(3)] + [round(float(t[i]), 9)] for i in range(3)]


def _recipe(o):
    r = o['track_recipe']
    out = dict(command=r['command'], index=r['index'])
    if r.get('explicit'):
        out['explicit'] = r['explicit']
    return out


def pair_spec(oa, ob, clearance, tolerance):
    rec_a, rec_b = _recipe(oa), _recipe(ob)
    spec = dict(a=rec_a, b=rec_b, pose=relative_pose(oa, ob), clearance=float(clearance), tolerance=float(tolerance))
    fams = sorted({r['command'].get('family') for r in (rec_a, rec_b) if isinstance(r['command'].get('family'), str)})
    if len(fams) == 1:
        spec['family'] = fams[0]   # per-family code salt (shape_cache.key_for)
    elif fams:
        spec['families'] = fams
    return spec


def pair_task(spec):
    """Exact check in A's local frame -> ([], {'volume', 'distance'})."""
    import cadquery as cq
    from OCP.gp import gp_Trsf
    from .track.store import shape_for
    a = shape_for(spec['a'])
    b = shape_for(spec['b'])
    p = spec['pose']
    tr = gp_Trsf()
    tr.SetValues(*p[0], *p[1], *p[2])
    b = b.moved(cq.Location(tr))
    volume = sum(x.intersect(y).Volume() for x in a.Solids() for y in b.Solids())
    distance = None
    if spec['clearance'] and volume <= spec['tolerance']:
        distance = min(x.distance(y) for x in a.Solids() for y in b.Solids())
    return [], dict(volume=volume, distance=distance)


def check_pairs(pairs, labels):
    """``pairs``: list of (oa, ob, clearance, tolerance). -> list of {'volume', 'distance'}."""
    from . import parallel, shape_cache
    fn = 'forma.cad.interference_fast:pair_task'
    specs = [pair_spec(*p) for p in pairs]
    if shape_cache._disk_dir() is None:
        # workers would have to regenerate whole recipes: check here, still cached in memory
        from . import progress
        out = []
        for i, (spec, lab) in enumerate(zip(specs, labels)):
            progress.report(i, len(specs), lab)
            out.append(shape_cache.cached('task:' + fn, spec, lambda spec=spec: pair_task(spec))[1])
        return out
    return [extra for _, extra in parallel.run([(fn, s) for s in specs], labels)]
