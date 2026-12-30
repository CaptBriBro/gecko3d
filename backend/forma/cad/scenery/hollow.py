"""Hollow underside of a hill: rooms opened from below that print without supports."""
from __future__ import annotations

import math

import numpy as np

from .solids import ring_solid

ROOF = math.tan(math.radians(47))          # slope of the ceilings
CELL = 30.                                 # largest room, mm


def hollow_cells(T, x0, x1, y0, y1, holes, pins):
    """Solids to cut from the tile: each room has its own 47 degree roof, at least ``wall`` from any surface."""
    from scipy.ndimage import grey_erosion
    w = T.h.wall
    q = max(.8, min(1.5, w / 2.5))
    xs, ys = np.arange(x0 - w - q, x1 + w + 2 * q, q), np.arange(y0 - w - q, y1 + w + 2 * q, q)
    X, Y = np.meshgrid(xs, ys)
    P = np.column_stack([X.ravel(), Y.ravel()])
    z = T.surface()(P)
    for h in holes:                                                      # the peg holes come down into the hill
        z = np.where(np.hypot(P[:, 0] - h.x, P[:, 1] - h.y) < h.sizes.foot + 1., np.minimum(z, h.low - h.sizes.peg - .3), z)
    for p in pins:
        z = np.where(p.near(P, 1.), 0., z)
    if T.cave:
        z = np.where(T.cave.near(P[:, 0], P[:, 1], .5), 0., z)
    if T.rails:
        z = np.where(T.rails.near(P, .5), 0., z)
    k = int(math.ceil(w / q))
    b = np.hypot(*np.meshgrid(np.arange(-k, k + 1) * q, np.arange(-k, k + 1) * q))
    free = grey_erosion(z.reshape(X.shape), footprint=b <= w, structure=np.sqrt(np.clip(w * w - b * b, 0, None)), mode='constant', cval=0.) - .35 * q
    out, rib = [], max(1.2, .6 * w)

    def cell(a0, a1, b0, b1, level):
        i0, i1 = np.searchsorted(xs, [a0, a1])
        j0, j1 = np.searchsorted(ys, [b0, b1])
        rows, cols = slice(max(j0 - 1, 0), j1 + 1), slice(max(i0 - 1, 0), i1 + 1)
        f = free[rows, cols]
        gx, gy = np.meshgrid(xs[cols], ys[rows])
        half = min(a1 - a0, b1 - b0) / 2
        d = np.clip(np.minimum(np.minimum(gx - a0, a1 - gx), np.minimum(gy - b0, b1 - gy)), 0, half - .6)
        rise = float((f - ROOF * d).min()) if f.size else 0.
        if rise < 1.5 and level < 2 and half > 7:                        # smaller rooms fit near the edge
            mx, my = (a0 + a1) / 2, (b0 + b1) / 2
            for u0, u1 in ((a0, mx - rib / 2), (mx + rib / 2, a1)):
                for v0, v1 in ((b0, my - rib / 2), (my + rib / 2, b1)):
                    cell(u0, u1, v0, v1, level + 1)
        elif rise >= 1.5:
            i = half - .6

            def ring(e, h):
                return [(a0 + e, b0 + e, h), (a1 - e, b0 + e, h), (a1 - e, b1 - e, h), (a0 + e, b1 - e, h)]
            out.append(ring_solid([ring(0, -1.), ring(0, rise), ring(i, rise + ROOF * i)]))
    lo, hi = T.edge_line.min(axis=0), T.edge_line.max(axis=0)
    u0, u1, v0, v1 = max(x0, lo[0]) + w, min(x1, hi[0]) - w, max(y0, lo[1]) + w, min(y1, hi[1]) - w
    nx, ny = max(1, math.ceil((u1 - u0) / (CELL + rib))), max(1, math.ceil((v1 - v0) / (CELL + rib)))
    dx, dy = (u1 - u0 + rib) / nx, (v1 - v0 + rib) / ny
    if min(dx, dy) > 6 + rib:
        for i in range(nx):
            for j in range(ny):
                cell(u0 + i * dx, u0 + (i + 1) * dx - rib, v0 + j * dy, v0 + (j + 1) * dy - rib, 0)
    return out
