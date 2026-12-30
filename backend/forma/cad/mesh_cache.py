"""Preview meshes of recipe parts, computed once per local shape and posed with numpy.

``track_part`` objects (tracks, castles) share one local B-rep per recipe entry,
and identical copies (4 equal towers, 6 equal curves) share the same shape
object. Their triangulation is computed once in local coordinates (exactly what
OpenCascade does for a located shape) and only the vertices are moved for each
object, so a repeated ``/cad/mesh`` call (every scene edit) does no meshing.
"""
from __future__ import annotations

import math
import threading
from collections import OrderedDict

import numpy as np

from .occ_fast import tessellate

# Viewport (display) tessellation: deflection relative to each edge's size and ~17° of
# angular deflection (≥ 21 segments on a full circle). The old .06 / .18 rad gave ~95 MB of
# JSON for a 6-piece train oval with its vehicles; this is ~3x lighter and still smooth.
# Clearance / collision meshes ask for an explicit absolute tolerance (sim_space: 0.05 mm)
# and keep the finer ACCURATE_ANGULAR; STL / STEP exports never use these meshes.
TOLERANCE, ANGULAR = .1, .3
ACCURATE_ANGULAR = .18
DISPLAY_PARAMS = (TOLERANCE, ANGULAR)   # stored with disk-cached meshes (shape_cache)
MAX_TRIANGLES = 4_000_000          # memory bound (~150 MB of arrays)

_lock = threading.Lock()
_meshes: 'OrderedDict[int, tuple]' = OrderedDict()   # id(shape) -> (shape, verts, tris)
_total = 0


def local_mesh(shape, tolerance=None, relative=True):
    """(vertices (n, 3), triangles (m, 3)) of ``shape`` in its own coordinates, cached.

    Default: the display tessellation. ``tolerance=0.05, relative=False`` gives an accurate
    absolute-deflection mesh for clearance/collision checks (separate cache entry)."""
    global _total
    key = id(shape) if tolerance is None and relative else (id(shape), tolerance, relative)
    with _lock:
        hit = _meshes.get(key)
        if hit is not None and hit[0] is shape:
            _meshes.move_to_end(key)
            return hit[1], hit[2]
    v, t = (tessellate(shape, TOLERANCE, ANGULAR) if tolerance is None and relative
            else tessellate(shape, tolerance if tolerance is not None else TOLERANCE, ACCURATE_ANGULAR, relative=relative))
    # drop the triangulation from the shared B-rep: BoundingBox() uses it when present, and
    # generators measure cached shapes (print layouts…): results must not depend on meshing history
    from OCP.BRepTools import BRepTools
    BRepTools.Clean_s(getattr(shape, 'wrapped', shape))
    with _lock:
        old = _meshes.pop(key, None)
        if old is not None:
            _total -= len(old[2])
        _meshes[key] = (shape, v, t)   # the reference keeps id(shape) unique while cached
        _total += len(t)
        while _total > MAX_TRIANGLES and len(_meshes) > 1:
            _, (_, _, tt) = _meshes.popitem(last=False)
            _total -= len(tt)
    return v, t


def peek(shape):
    """Cached mesh of ``shape`` or None (never meshes)."""
    with _lock:
        hit = _meshes.get(id(shape))
        return (hit[1], hit[2]) if hit is not None and hit[0] is shape else None


def put(shape, v, t):
    """Register a mesh computed elsewhere (a worker process, the disk cache)."""
    global _total
    with _lock:
        old = _meshes.pop(id(shape), None)
        if old is not None:
            _total -= len(old[2])
        _meshes[id(shape)] = (shape, v, t)
        _total += len(t)
        while _total > MAX_TRIANGLES and len(_meshes) > 1:
            _, (_, _, tt) = _meshes.popitem(last=False)
            _total -= len(tt)


def clear():
    global _total
    with _lock:
        _meshes.clear()
        _total = 0


def pose_matrix(o):
    """3x3 matrix + translation equivalent to ``geometry.transform`` (scale, rot X, Y, Z, move)."""
    m = np.diag([float(x) for x in o['scale']])
    for angle, axis in zip(o['rotation'], range(3)):
        if abs(angle) > 1e-8:
            c, s = math.cos(angle), math.sin(angle)
            r = np.eye(3)
            i, j = [(1, 2), (2, 0), (0, 1)][axis]
            r[i, i] = r[j, j] = c
            r[i, j], r[j, i] = -s, s
            m = r @ m
    return m, np.array([float(x) for x in o['position']])


def posed_arrays(shape, o):
    """(vertices (n, 3) float64, triangles (m, 3)) of ``shape`` placed like scene object ``o``."""
    v, t = local_mesh(shape)
    m, d = pose_matrix(o)
    if not np.allclose(m, np.eye(3), rtol=0, atol=1e-15):
        v = v @ m.T
    w = v + d
    if np.linalg.det(m) < 0:   # mirrored: keep outward winding
        t = t[:, (0, 2, 1)]
    return w, t


def posed_mesh(shape, o):
    """JSON-ready (vertices, triangles) of ``shape`` placed like scene object ``o``."""
    w, t = posed_arrays(shape, o)
    return w.tolist(), t.tolist()


def encode_arrays(v, t) -> dict:
    """Compact mesh fields: little-endian float32 vertices / uint32 triangles in base64
    (about 3x smaller than JSON number arrays and much faster to parse in the browser)."""
    import base64
    vb = np.ascontiguousarray(np.asarray(v, dtype=np.float64).reshape(-1, 3), '<f4').tobytes()
    tb = np.ascontiguousarray(np.asarray(t).reshape(-1, 3), '<u4').tobytes()
    return dict(vertices_b64=base64.b64encode(vb).decode('ascii'),
                triangles_b64=base64.b64encode(tb).decode('ascii'))
