"""Rock made of upright blocks, like basalt: used by walls, islets, nests of crystals, waterfalls and caves."""
from __future__ import annotations

import math

import numpy as np
from shapely.geometry import MultiPoint, Point, Polygon, box
from shapely.ops import voronoi_diagram

from ..shapes import cq
from ..solids import fuse, ring_solid, single

ROCK, DARK = '#5d5a60', '#46434b'
MANY = 110                # blocks in one pile: more are slow to join


def blob(rx, ry, g, rough=.4, n=28):
    """Uneven closed outline as large as asked."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    r = 1 + rough * .22 * sum(g.normal() * np.cos(m * a + g.random() * 6.28) / m for m in (2, 3, 4, 5))
    P = np.column_stack([r * np.cos(a), r * np.sin(a)])
    P /= np.abs(P).max(axis=0)
    return Polygon(P * [rx, ry]).buffer(0)


def cells(area, size, g):
    """Uneven blocks about ``size`` wide that cover ``area`` (shapely polygon)."""
    x0, y0, x1, y1 = area.bounds
    nx, ny = max(1, round((x1 - x0) / size)), max(1, round((y1 - y0) / (size * .87)))
    pts = [(x0 + (i + .5 + .5 * (j % 2) - .25 + .5 * (g.random() - .5)) * (x1 - x0) / nx, y0 + (j + .5 + .5 * (g.random() - .5)) * (y1 - y0) / ny) for j in range(ny) for i in range(nx)]
    pts = [p for p in pts if area.buffer(.1 * size).contains(Point(p))] or [(area.centroid.x, area.centroid.y)]
    if len(pts) < 3:
        return [area]
    out = []
    for q in voronoi_diagram(MultiPoint(pts), envelope=box(x0 - size, y0 - size, x1 + size, y1 + size)).geoms:
        q = q.intersection(area)
        for q in getattr(q, 'geoms', [q]):
            if q.geom_type == 'Polygon' and q.area > .06 * size * size:
                out.append(q.convex_hull)
    return out


def block(q, z0, z1, g, lean=.05, bevel=.12, edge=None):
    """One block: a convex outline that narrows upwards and ends with worn edges and a sloping top.

    ``edge``: outline of the whole pile. Away from it the sides stay glued to the next blocks almost up to
    the top, so tall blocks do not stand alone; grooves show on the outside."""
    P = np.array(q.simplify(.3).exterior.coords)[:-1]
    if Polygon(P).exterior.is_ccw is False:
        P = P[::-1]
    c, w = P.mean(axis=0), math.sqrt(q.area)
    b = min(bevel * w * (.7 + .6 * g.random()), .3 * (z1 - z0))
    tilt = (g.random(2) - .5) * .22
    top = lambda Q, z: [(x, y, z + (x - c[0]) * tilt[0] + (y - c[1]) * tilt[1]) for x, y in Q]
    s = 1 - lean * (.6 + .8 * g.random())
    Q, R = c + (P - c) * s, c + (P - c) * (s - 1.6 * b / w)
    # the plane top stays plane: all its points lie on the same tilted plane
    low = z1 - b - .11 * w * 2
    low = max(low, z0 + .3 * (z1 - z0))
    rings = [[(x, y, z0) for x, y in c + (P - c) * 1.012], top(Q, low), top(R, low + b)]
    bond = low - max(.5 * w, .1 * (z1 - z0))
    if edge is not None and bond > z0 + 3:
        out = np.array([edge.distance(Point(p)) < .08 * w for p in P])[:, None]
        rings.insert(1, [(x, y, bond) for x, y in np.where(out, Q, c + (P - c) * 1.03)])
    return ring_solid(rings)


def pile(area, height, size, g, what='roccia', base=1.6):
    """One solid of blocks over ``area``; ``height(x, y)`` gives the top of each block, 0 = none there.

    Large areas get larger blocks (about ``MANY`` at most). The union may come out broken: then they grow a little more."""
    size = max(size, math.sqrt(area.area / MANY))
    for more in (1., 1.13, 1.27, 1.45, 1.7, 2.):
        try:
            rock = _pile(area, height, size * more, g, what, base)
            if rock.translate(cq.Vector(0, 0, 0)).isValid():      # a copy shows defects that the original hides
                return rock
        except ArithmeticError:
            pass
    raise ValueError(f'{what}: con queste misure la roccia non viene bene, cambia la grandezza dei blocchi.')


def _pile(area, height, size, g, what, base):
    lo = [(q, float(height(q.centroid.x, q.centroid.y))) for q in cells(area, size, g)]
    solids = [block(q, 0., max(h, base + .8), g, edge=area.boundary) for q, h in lo if h > 0]
    if not solids:
        raise ValueError(f'{what}: troppo piccola per questi blocchi, allargala o riduci i blocchi.')
    P = np.array(area.simplify(.4).exterior.coords)[:-1]
    P = P if Polygon(P).exterior.is_ccw else P[::-1]
    slab = cq.Solid.extrudeLinear(cq.Wire.makePolygon([cq.Vector(x, y, 0) for x, y in P], close=True), [], cq.Vector(0, 0, base))
    try:
        return single(fuse(slab, solids, what), what)
    except ValueError as e:
        raise ArithmeticError(str(e)) from None
