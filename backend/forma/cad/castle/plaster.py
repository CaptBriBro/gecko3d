"""Intonaco scrostato: macchie irregolari dove l'intonaco è caduto e si vede la muratura."""
from __future__ import annotations

import math

from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from . import cells as CL


class Bare:
    """One bare patch of wall, outline in face coordinates (u, z)."""

    def __init__(self, shape, period=0.):
        self.shape, self.period, self.halo = shape, period, None      # halo = wider area where only the top coat is gone

    def touches(self, poly):
        shifts = (0., self.period, -self.period) if self.period else (0.,)
        for s in shifts:
            p = Polygon([(u + s, z) for u, z in poly])
            if self.shape.intersection(p).area > .06 * p.area:
                return True
        return False


def _blob(rng, c, rx, rz):
    """Star-shaped ragged outline: slow waves for the shape, small ones for the broken edge."""
    n = max(18, min(64, round(2 * math.pi * max(rx, rz) / 1.5)))
    a1, a2, a3 = (rng.random() * 2 * math.pi for _ in range(3))
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        k = 1 + .22 * math.sin(2 * t + a1) + .16 * math.sin(3 * t + a2) + .08 * math.sin(5 * t + a3) + .1 * (rng.random() - .5)
        pts.append((c[0] + rx * k * math.cos(t), c[1] + rz * k * math.sin(t)))
    return Polygon(pts)


def patches(fc, f, holes):
    """Bare patches covering about ``1 - plaster`` of the visible face."""
    lost = 1 - fc.plaster
    if lost <= .005:
        return []
    rng = fc.mason.rng('intonaco', f.key)
    closed = getattr(f, 'closed', False)
    dom = Polygon(fc.domain(f))
    if dom.area <= 0:
        return []
    voids = [Polygon(h) for h in holes]
    flat = [Polygon(h).buffer(.2) for h, o in zip(holes, f.openings) if getattr(o, 'solid', False)]
    seen = dom.difference(unary_union(voids)) if voids else dom
    u0, z0, u1, z1 = dom.bounds
    allowed = Polygon(fc.spread(f, fc.skin + fc.D, .6)) if f.kind == 'plane' else (
        box(u0 - (u1 - u0) * closed, z0 - (.6 if z0 < 1e-6 else 0), u1 + (u1 - u0) * closed, z1 + (.6 if z1 >= f.z1 - 1e-9 else 0)))
    if flat:
        allowed = allowed.difference(unary_union(flat))
    size = 1.25 * fc.ctx.C * (1 + .6 * lost)
    out, bare = [], None
    for _ in range(90):
        if bare is not None and bare.intersection(seen).area >= lost * seen.area:
            break
        # weather bites first at the foot, at the edges and around the openings
        z = z0 + (z1 - z0) * (rng.random() ** 1.5 if rng.random() < .6 else rng.random())
        c = (u0 + (u1 - u0) * rng.random(), z)
        r = size * (.7 + 1.3 * rng.random())
        b = _blob(rng, c, r * 1.25, r).intersection(allowed)
        if b.geom_type != 'Polygon':
            b = max(getattr(b, 'geoms', []), key=lambda g: g.area if g.geom_type == 'Polygon' else 0, default=None)
        if b is None or b.geom_type != 'Polygon' or b.intersection(seen).area < size * size * .5:
            continue
        b = Polygon(b.exterior).simplify(.12)
        if any(b.covers(v.buffer(.3)) for v in voids) and flat:
            continue
        if bare is not None and b.difference(bare).area < .35 * b.area:
            continue
        if bare is not None and lost < .9 and unary_union([bare, b]).intersection(seen).area > (lost + .06) * seen.area:
            continue
        bare_one = Bare(b, (u1 - u0) if closed else 0.)
        if fc.skin >= .6:
            wide = b.buffer(.42 * fc.ctx.C).union(_blob(rng, c, r * 1.4, r * 1.1)).intersection(allowed)
            wide = max(getattr(wide, 'geoms', [wide]), key=lambda g: g.area if g.geom_type == 'Polygon' else 0)
            bare_one.halo = Bare(Polygon(wide.exterior).simplify(.12), bare_one.period)
        out.append(bare_one)
        parts = [b] + ([_shift(b, s * (u1 - u0)) for s in (-1, 1)] if closed else [])
        bare = unary_union(parts + ([bare] if bare is not None else []))
    return out


def _shift(p, du):
    return Polygon([(u + du, z) for u, z in p.exterior.coords])


def pocket(fc, f, blob, depth):
    """Cutting solids of a bare patch (narrow strips follow the curve of a round tower)."""
    from .relief import Patch
    ring = list(blob.shape.exterior.coords)[:-1]
    if f.kind == 'plane':
        ring = ring if CL.area(ring) > 0 else ring[::-1]
        return [fc.slab(Patch(f, *blob.shape.exterior.coords[0]), ring, depth, .6)]
    u0, z0, u1, z1 = blob.shape.bounds
    n = max(1, math.ceil((u1 - u0) / f.rref / math.radians(9)))
    out = []
    for i in range(n):
        a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
        got = blob.shape.intersection(box(a - .02, z0 - 1, b + .02, z1 + 1))
        for g in getattr(got, 'geoms', [got]):
            if g.geom_type == 'Polygon' and g.area > .02:
                out.append(fc.slab(Patch(f, (a + b) / 2, (z0 + z1) / 2), list(g.exterior.coords)[:-1], depth, .6))
    return out
