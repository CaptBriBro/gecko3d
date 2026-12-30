"""Speed fixes for CadQuery/OCP hot paths (same results, much less Python overhead).

Iterating an OCP ``NCollection`` container from Python (``for x in shape_map``,
``for t in poly.Triangles()``) costs ~3 ms per loop whatever its size (pybind11
iterator set-up), so CadQuery's ``Shape.Edges()/Faces()/Solids()`` and
``Shape.tessellate`` spend most of their time there. Indexed access
(``FindKey(i)``, ``Triangle(i)``) returns the same items in the same order
about 100x faster.

``install()`` (called when ``forma.cad`` is imported) patches
``cadquery.Shape._entities``; :func:`tessellate` is a drop-in for
``Shape.tessellate`` returning plain lists / numpy arrays with identical
vertices, triangles and winding.
"""
from __future__ import annotations

import numpy as np

_INSTALLED = False


def _entities(self, topo_type):
    from OCP.TopExp import TopExp
    from OCP.TopTools import TopTools_IndexedMapOfShape
    from cadquery.occ_impl.shapes import inverse_shape_LUT
    shape_set = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(self.wrapped, inverse_shape_LUT[topo_type], shape_set)
    find = shape_set.FindKey
    return [find(i) for i in range(1, shape_set.Extent() + 1)]


def install():
    """Patch CadQuery once per process (idempotent)."""
    global _INSTALLED
    if _INSTALLED:
        return
    try:
        from cadquery.occ_impl.shapes import Shape
    except Exception:  # pragma: no cover - CadQuery missing: nothing to speed up
        return
    Shape._entities = _entities
    _INSTALLED = True


def mesh_shape(wrapped, tolerance: float, angular: float, parallel: bool = True, relative: bool = True):
    """Same triangulation rule as ``cq.Shape.mesh`` (relative deflection), optionally multi-threaded.

    ``relative=False`` uses an absolute chordal deflection in mm (needed for clearance checks:
    relative deflection lets long swept faces drift ~0.7 mm off the true surface); it always
    re-meshes, because an existing coarser triangulation would otherwise be reused."""
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.BRepTools import BRepTools
    if not relative:
        BRepTools.Clean_s(wrapped)
        BRepMesh_IncrementalMesh(wrapped, tolerance, False, angular, parallel)
    elif not BRepTools.Triangulation_s(wrapped, tolerance):
        BRepMesh_IncrementalMesh(wrapped, tolerance, True, angular, parallel)


def tessellate(shape, tolerance: float, angular: float = .1, parallel: bool = True, relative: bool = True):
    """-> (vertices float64 (n, 3), triangles int64 (m, 3)) exactly like ``shape.tessellate``.

    ``shape`` is a cadquery Shape or a TopoDS_Shape.
    """
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    from OCP.TopTools import TopTools_IndexedMapOfShape
    wrapped = getattr(shape, 'wrapped', shape)
    mesh_shape(wrapped, tolerance, angular, parallel, relative)
    faces = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(wrapped, TopAbs_FACE, faces)
    verts, tris, offset = [], [], 0
    for k in range(1, faces.Extent() + 1):
        f = TopoDS.Face_s(faces.FindKey(k))
        loc = TopLoc_Location()
        poly = BRep_Tool.Triangulation_s(f, loc)
        if poly is None:
            continue
        n, m = poly.NbNodes(), poly.NbTriangles()
        node = poly.Node
        if loc.IsIdentity():
            pts = [node(i).Coord() for i in range(1, n + 1)]
        else:
            tr = loc.Transformation()
            pts = [node(i).Transformed(tr).Coord() for i in range(1, n + 1)]
        tri = poly.Triangle
        t = np.array([tri(i).Get() for i in range(1, m + 1)], dtype=np.int64).reshape(-1, 3) + (offset - 1)
        if f.Orientation() == TopAbs_REVERSED:
            t = t[:, (0, 2, 1)]
        verts.append(np.array(pts, dtype=np.float64).reshape(-1, 3))
        tris.append(t)
        offset += n
    if not verts:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64)
    return np.concatenate(verts), np.concatenate(tris)
