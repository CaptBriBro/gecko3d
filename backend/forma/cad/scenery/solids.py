"""Closed B-rep solids from oriented flat facets, and the few exact cuts they need."""
from __future__ import annotations

import math

import cadquery as cq
import numpy as np

from ..castle.relief import _bool


def facet_solid(V, faces):
    """Closed solid from planar faces sharing their edges.

    ``faces``: vertex indices counter-clockwise seen from outside; a face with holes is
    ``(outer, [hole, ...])`` with the holes clockwise."""
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
    from OCP.BRepLib import BRepLib
    from OCP.TopoDS import TopoDS_Shell, TopoDS_Solid, TopoDS_Wire
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
    V = np.asarray(V, float)
    verts, edges, bb = {}, {}, BRep_Builder()

    def vertex(i):
        if i not in verts:
            verts[i] = BRepBuilderAPI_MakeVertex(gp_Pnt(*V[i])).Vertex()
        return verts[i]

    def wire(loop):
        w = TopoDS_Wire()
        bb.MakeWire(w)
        for a, b in zip(loop, loop[1:] + loop[:1]):
            k = (a, b) if a < b else (b, a)
            e = edges.get(k)
            if e is None:
                e = edges[k] = BRepBuilderAPI_MakeEdge(vertex(k[0]), vertex(k[1])).Edge()
            bb.Add(w, e if a < b else e.Reversed())
        w.Closed(True)
        return w
    sh = TopoDS_Shell()
    bb.MakeShell(sh)
    for f in faces:
        outer, holes = f if isinstance(f, tuple) else (f, [])
        outer = [int(i) for i in outer]
        n = normal(V[outer])
        mk = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*V[outer[0]]), gp_Dir(*n)), wire(outer), True)
        for h in holes:
            mk.Add(wire([int(i) for i in h]))
        bb.Add(sh, mk.Face())
    sh.Closed(True)
    so = TopoDS_Solid()
    bb.MakeSolid(so)
    bb.Add(so, sh)
    BRepLib.OrientClosedSolid_s(so)
    return cq.Solid(so)


def normal(P):
    """Newell normal of a planar loop."""
    Q = np.roll(P, -1, axis=0)
    n = np.array([((P[:, 1] - Q[:, 1]) * (P[:, 2] + Q[:, 2])).sum(), ((P[:, 2] - Q[:, 2]) * (P[:, 0] + Q[:, 0])).sum(),
                  ((P[:, 0] - Q[:, 0]) * (P[:, 1] + Q[:, 1])).sum()])
    return n / (np.linalg.norm(n) or 1.)


def loops(tris):
    """Boundary loops of a set of oriented triangles; None when they touch in a single point."""
    seen = {}
    for a, b, c in tris:
        for e in ((a, b), (b, c), (c, a)):
            seen[e] = 1
    nxt = {}
    for a, b in seen:
        if (b, a) not in seen:
            if a in nxt:
                return None
            nxt[a] = b
    out = []
    while nxt:
        start, b = next(iter(nxt.items()))
        loop = [start]
        del nxt[start]
        while b != start:
            loop.append(b)
            b = nxt.pop(b)
        out.append(loop)
    return out


def merge_flat(V, tris, flat):
    """Replace the coplanar triangles ``flat`` (mask) with one face per connected patch."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    tris, keep = np.asarray(tris), []
    idx = np.nonzero(flat)[0]
    faces = [list(map(int, t)) for t in tris[~flat]]
    if not len(idx):
        return faces
    owner, rows, cols = {}, [], []
    for i in idx:
        t = tris[i]
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            j = owner.pop((b, a), None)
            if j is None:
                owner[(a, b)] = i
            else:
                rows.append(i)
                cols.append(j)
    n = len(tris)
    _, lab = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n)), directed=False)
    for k in np.unique(lab[idx]):
        patch = tris[idx[lab[idx] == k]]
        ls = loops(patch.tolist()) if len(patch) > 1 else None
        if not ls:
            faces += [list(map(int, t)) for t in patch]
            continue
        area = [_area(V[l]) for l in ls]
        o = int(np.argmax(np.abs(area)))
        holes = [l for i, l in enumerate(ls) if i != o]
        faces.append((ls[o], holes) if holes else ls[o])
    return faces


def _area(P):
    Q = np.roll(P, -1, axis=0)
    c = np.cross(P, Q).sum(axis=0) / 2
    return float(np.linalg.norm(c))


def ring_solid(rings, hole=None):
    """Solid from closed rings of the same number of points, bottom to top (or along an axis).

    Side quads are split along their shorter diagonal; both ends are flat faces. ``hole`` =
    (points of a ring in the first end, depth, direction): blind hole."""
    n, k = len(rings[0]), len(rings)
    V = [p for r in rings for p in r]
    P = np.asarray(V, float)
    faces = []
    for i in range(k - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            c, d = b + n, a + n
            if np.linalg.norm(P[a] - P[c]) <= np.linalg.norm(P[b] - P[d]):
                faces += [[a, b, c], [a, c, d]]
            else:
                faces += [[a, b, d], [b, c, d]]
    first, last = list(range(n))[::-1], [(k - 1) * n + j for j in range(n)]
    faces.append(last)
    if hole is None:
        faces.append(first)
    else:
        faces = add_blind_hole(V, faces, first, *hole)
    return facet_solid(V, faces)


def add_blind_hole(V, faces, face, circle, depth):
    """Blind polygonal hole of ``depth`` upwards in a flat bottom face; ``circle`` counter-clockwise from above."""
    m, o = len(circle), len(V)
    V += [tuple(p) for p in circle] + [(p[0], p[1], p[2] + depth) for p in circle]
    outer, holes = face if isinstance(face, tuple) else (face, [])
    lo, hi = [o + i for i in range(m)], [o + m + i for i in range(m)]
    faces = faces + [(outer, holes + [lo])]
    for i in range(m):
        j = (i + 1) % m
        faces.append([lo[j], lo[i], hi[i], hi[j]])          # seen from inside the hole
    return faces + [hi[::-1]]


def circle(r, z, n=20, c=(0., 0.), phase=0., outside=False):
    """Regular polygon: inscribed in the radius, or circumscribed (``outside``: never smaller than the circle)."""
    r = r / math.cos(math.pi / n) if outside else r
    return [(c[0] + r * math.cos(phase + 2 * math.pi * i / n), c[1] + r * math.sin(phase + 2 * math.pi * i / n), z) for i in range(n)]


def cylinder(r, z0, z1, c=(0., 0.)):
    return cq.Solid.makeCylinder(r, z1 - z0, cq.Vector(c[0], c[1], z0))


def rod(r, a, b):
    d = cq.Vector(*b) - cq.Vector(*a)
    return cq.Solid.makeCylinder(r, d.Length, cq.Vector(*a), d)


def cut(shape, tools, what='foro'):
    return _checked(_bool('cut', shape, tools), what) if tools else shape


def fuse(shape, tools, what='unione'):
    return _checked(_bool('fuse', shape, tools), what) if tools else shape


def common(shape, tool, what='taglio'):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    o = BRepAlgoAPI_Common(shape.wrapped, tool.wrapped)
    if not o.IsDone():
        raise ValueError(f'Operazione non riuscita ({what}): prova un’altra forma')
    return _checked(cq.Shape.cast(o.Shape()), what)


def _checked(s, what):
    got = s.Solids()
    if not got or not s.isValid():
        raise ValueError(f'Operazione non riuscita ({what}): prova un’altra forma')
    return got[0] if len(got) == 1 else s


def single(shape, what):
    got = shape.Solids()
    if len(got) != 1:
        raise ValueError(f'{what}: il pezzo si divide in {len(got)} parti staccate, cambia misure o forma')
    return got[0]


CLEAR = {'scenery_glass': .55, 'scenery_water': .7}


def part(name, shape, color, role, position=(0., 0., 0.), print_frame=None):
    from ..model import create
    o = create('track_part', {}, tuple(float(v) for v in position), name)
    o.update(color=color, mechanical_role=role, assembly_pose={'position': [float(v) for v in position], 'rotation': [0, 0, 0]})
    if print_frame:
        o['print_frame'] = print_frame
    if role in CLEAR:
        o['see_through'] = CLEAR[role]
    o['_shape'] = shape
    return o
