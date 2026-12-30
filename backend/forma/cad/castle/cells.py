"""Pietre irregolari di una faccia, nel piano (u, z): celle convesse senza corsi orizzontali.

Diagramma di potenza (Voronoi pesato) con semi sparsi dal seme della muratura e rilassati:
    * misura media e varietà vengono da ``Recipe`` (modulo, corso, ``size_variation``);
    * le aperture sono poligoni convessi: ogni cella che le tocca viene tagliata con un
      semipiano, quindi resta convessa e non entra mai nell'apertura;
    * le facce chiuse (torri tonde) sono periodiche lungo u.
Solo geometria piana, senza CAD: ``relief.py`` trasforma le celle in pietre.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


# ---------------------------------------------------------------- convex polygons
def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def centroid(p):
    a = area(p)
    if abs(a) < 1e-12:
        return sum(x for x, _ in p) / len(p), sum(y for _, y in p) / len(p)
    cx = cy = 0.
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        k = x0 * y1 - x1 * y0
        cx += (x0 + x1) * k
        cy += (y0 + y1) * k
    return cx / (6 * a), cy / (6 * a)


def clip(p, nx, ny, d):
    """Part of the convex polygon with nx*x + ny*y <= d."""
    out = []
    n = len(p)
    s = [nx * x + ny * y - d for x, y in p]
    for i in range(n):
        j = (i + 1) % n
        if s[i] <= 0:
            out.append(p[i])
        if (s[i] < 0 < s[j]) or (s[j] < 0 < s[i]):
            t = s[i] / (s[i] - s[j])
            out.append((p[i][0] + t * (p[j][0] - p[i][0]), p[i][1] + t * (p[j][1] - p[i][1])))
    return out


def edges(p):
    """(nx, ny, d) outward half planes of a counter-clockwise convex polygon."""
    out = []
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln > 1e-9:
            nx, ny = (y1 - y0) / ln, -(x1 - x0) / ln
            out.append((nx, ny, nx * x0 + ny * y0))
    return out


def inset(p, d):
    q = p
    for nx, ny, k in edges(p):
        q = clip(q, nx, ny, k - d)
        if len(q) < 3:
            return []
    return q


def intersect(p, q):
    for nx, ny, k in edges(q):
        p = clip(p, nx, ny, k)
        if len(p) < 3:
            return []
    return p


def outside(p, hole):
    """Largest convex piece of ``p`` that stays out of the convex polygon ``hole``."""
    if len(intersect(p, hole)) < 3:
        return p
    best = []
    for nx, ny, k in edges(hole):
        q = clip(p, -nx, -ny, -k)
        if len(q) >= 3 and (not best or area(q) > area(best)):
            best = q
    return best


def tidy(p, tol):
    """Drop the corners of edges shorter than ``tol`` (no sliver faces on the stones)."""
    p = list(p)
    while len(p) > 3:
        ln = [math.dist(a, b) for a, b in zip(p, p[1:] + p[:1])]
        i = min(range(len(p)), key=lambda k: ln[k])
        if ln[i] >= tol:
            break
        j = (i + 1) % len(p)
        # keep the corner that loses less area
        a = area([q for k, q in enumerate(p) if k != i])
        b = area([q for k, q in enumerate(p) if k != j])
        p.pop(i if a >= b else j)
    return p


def soften(p, k):
    """Cut every corner at the fraction ``k`` of its edges (always inside the polygon)."""
    if k <= .02:
        return list(p)
    out = []
    for (x0, y0), (x1, y1) in zip(p, p[1:] + p[:1]):
        out += [(x0 + k * (x1 - x0), y0 + k * (y1 - y0)), (x1 - k * (x1 - x0), y1 - k * (y1 - y0))]
    return out


def inradius(p, c):
    return min(k - nx * c[0] - ny * c[1] for nx, ny, k in edges(p))


# ---------------------------------------------------------------- recipe and cells
@dataclass
class Recipe:
    width: float            # mean stone width, mm
    height: float           # mean stone height, mm
    variety: float = .4     # 0 = all alike, 1 = big and small stones mixed
    joint: float = .6       # mortar width at the foot of the stones
    corner: float = .28     # corner softening
    rows: float = 0.        # 0 = scattered, 1 = roughly bedded in rows
    smooth: bool = False    # second rounding pass on the outline of big stones


@dataclass
class Cell:
    poly: list                                   # convex, counter-clockwise, (u, z)
    kind: str = 'stone'                          # 'stone' | 'chip' | 'insert' | 'trim'
    raw: list = field(default_factory=list)      # cell before joint and rounding


def _seeds(rng, box, rc, closed):
    """Seeds (x, y, weight) in the space where the mean stone is round (x = u * h / w)."""
    u0, u1, z0, z1 = box
    k = rc.height / rc.width
    X, Y, h = (u1 - u0) * k, z1 - z0, rc.height
    pts = []
    if rc.rows > 0:
        ny = max(1, round(Y / h))
        dy = Y / ny
        for j in range(ny):
            nx = max(1 if not closed else 3, round(X / h * (1 + .15 * (rng.random() - .5))))
            dx = X / nx
            o = (.5 if j % 2 else 0.) + .3 * rng.random()
            for i in range(nx):
                x = ((i + .25 + .5 * o + (rng.random() - .5) * .7 * rc.variety) * dx)
                x = x % X if closed else min(max(x, .1 * dx), X - .1 * dx)
                y = (j + .5 + (rng.random() - .5) * (1 - rc.rows) * .9) * dy
                f = 1 + rc.variety * .5 * (2 * rng.random() - 1)
                pts.append((x, y, (h * f / 2) ** 2))
        return pts, k
    tries = int(26 * X * Y / (h * h)) + 40
    grid, g = {}, h * 1.9
    nxg = max(1, int(X / g))
    for _ in range(tries):
        x, y = rng.random() * X, rng.random() * Y
        f = 1 - .5 * rc.variety + rc.variety * 1.35 * rng.random() ** 1.8
        d = h * f
        gx, gy = int(x / X * nxg) if X else 0, int(y / g)
        near = False
        for ix in range(gx - 1, gx + 2):
            for iy in range(gy - 1, gy + 2):
                for (px, py, pd) in grid.get((ix % nxg if closed else ix, iy), ()):
                    dx = abs(px - x)
                    dx = min(dx, X - dx) if closed else dx
                    if dx * dx + (py - y) ** 2 < (.41 * (d + pd)) ** 2:
                        near = True
                        break
                if near:
                    break
            if near:
                break
        if not near:
            grid.setdefault((gx, gy), []).append((x, y, d))
            pts.append((x, y, (d / 2) ** 2))
    return pts, k


def _diagram(pts, X, Y, reach, closed):
    """Power cells in seed space, one convex polygon per seed ([] when the seed is swallowed)."""
    g = reach
    grid = {}
    src = [(x, y, w, i) for i, (x, y, w) in enumerate(pts)]
    if closed:
        src += [(x + s * X, y, w, -1) for x, y, w in pts for s in (-1, 1) if -reach <= x + s * X <= X + reach]
    for q in src:
        grid.setdefault((math.floor(q[0] / g), math.floor(q[1] / g)), []).append(q)
    out = []
    for i, (x, y, w) in enumerate(pts):
        p = [(x - g, y - g), (x + g, y - g), (x + g, y + g), (x - g, y + g)]
        gx, gy = math.floor(x / g), math.floor(y / g)
        near = [q for ix in (gx - 1, gx, gx + 1) for iy in (gy - 1, gy, gy + 1) for q in grid.get((ix, iy), ())
                if q[3] != i and abs(q[0] - x) < g and abs(q[1] - y) < g]
        near.sort(key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2)
        for qx, qy, qw, _ in near:
            dx, dy = qx - x, qy - y
            d2 = dx * dx + dy * dy
            if d2 < 1e-12:
                continue
            p = clip(p, dx, dy, (qx * qx + qy * qy - x * x - y * y + w - qw) / 2)
            if len(p) < 3:
                p = []
                break
        out.append(p)
    return out


def irregular(rng, domain, holes, rc, closed=False, relax=3):
    """Cells filling the convex ``domain`` (counter-clockwise) around the convex ``holes``.

    closed: u is periodic with period = width of the domain (cells may cross the seam)."""
    us, zs = [p[0] for p in domain], [p[1] for p in domain]
    box = (min(us), max(us), min(zs), max(zs))
    if box[1] - box[0] < 1e-6 or box[3] - box[2] < 1e-6:
        return []
    pts, k = _seeds(rng, box, rc, closed)
    X, Y = (box[1] - box[0]) * k, box[3] - box[2]
    reach = rc.height * (2.6 + rc.variety)
    period = box[1] - box[0]
    if closed:    # only the heights bound a ring
        domain = [(box[0] - period, box[2]), (box[1] + period, box[2]), (box[1] + period, box[3]), (box[0] - period, box[3])]
        holes = [[(u + s * period, z) for u, z in h] for h in holes for s in (-1, 0, 1)]
    boxes = [(min(u for u, _ in h), max(u for u, _ in h), min(z for _, z in h), max(z for _, z in h)) for h in holes]
    raw = []
    for step in range(relax + 1):
        raw = []
        for p in _diagram(pts, X, Y, reach, closed):
            if p:
                p = intersect([(box[0] + x / k, box[2] + y) for x, y in p], domain)
            if p:
                a0, a1 = min(u for u, _ in p), max(u for u, _ in p)
                b0, b1 = min(z for _, z in p), max(z for _, z in p)
                for h, hb in zip(holes, boxes):
                    if p and hb[0] < a1 and hb[1] > a0 and hb[2] < b1 and hb[3] > b0:
                        p = outside(p, h)
            raw.append(p if len(p) >= 3 else [])
        if step == relax:
            break
        pull = .75 if rc.rows <= 0 else .35
        nxt = []
        for (x, y, w), p in zip(pts, raw):
            if not p:
                continue     # swallowed by a neighbour or by an opening
            c = centroid(p)
            cx, cy = (c[0] - box[0]) * k, c[1] - box[2]
            x, y = x + pull * (cx - x), y + pull * (cy - y)
            nxt.append((x % X if closed else x, y, w))
        pts = nxt
    return [p for p in raw if p]


def span(p, z):
    """(u0, u1) of a convex polygon at the level ``z``, None when it does not reach it."""
    us = [a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) for a, b in zip(p, p[1:] + p[:1]) if min(a[1], b[1]) <= z <= max(a[1], b[1]) and abs(a[1] - b[1]) > 1e-9]
    return (min(us), max(us)) if len(us) > 1 else None


def chips(rng, raws, cells, domain, holes, rc, closed=False):
    """Small stones wedged where three or more stones leave a gap."""
    from shapely.geometry import Polygon
    from shapely.strtree import STRtree
    small = min(rc.width, rc.height)
    if not cells:
        return []
    us = [u for u, _ in domain]
    period = max(us) - min(us)
    polys = [c.poly for c in cells]
    if closed:
        polys += [[(u + s * period, z) for u, z in p] for p in polys for s in (-1, 1)]
    polys += holes
    tree = STRtree([Polygon(p) for p in polys])
    seen, out = set(), []
    half = .5 * small
    for raw in raws:
        for u, z in raw:
            key = round(u / (.3 * small)), round(z / (.3 * small))
            if key in seen:
                continue
            seen.add(key)
            q = [(u - half, z - half), (u + half, z - half), (u + half, z + half), (u - half, z + half)]
            q = intersect(q, domain) if not closed else clip(clip(q, 0, -1, -min(z for _, z in domain)), 0, 1, max(z for _, z in domain))
            for i in tree.query(Polygon(q)) if len(q) >= 3 else ():
                q = outside(q, polys[i]) if len(q) >= 3 else q
            for c in out[-40:]:
                q = outside(q, c.poly) if len(q) >= 3 else q
            if len(q) < 3:
                continue
            q = tidy(inset(q, .7 * rc.joint), .12 * small)
            if len(q) < 3 or area(q) < 1e-3 or inradius(q, centroid(q)) < max(.5, .11 * small):
                continue
            out.append(Cell(tidy(soften(q, .22), .08 * small), 'chip', q))
    return out


def dress(rng, raw, rc, rough=.5, kind='stone'):
    """Joint, uneven outline and soft corners -> finished Cell (None when the stone is a chip)."""
    p = inset(raw, rc.joint / 2)
    small = min(rc.width, rc.height)
    if len(p) < 3 or area(p) < .1 * rc.width * rc.height:
        return None
    if rough > 0:      # shave some corners: still convex, still inside its cell
        c = centroid(p)
        for _ in range(2):
            a = rng.random() * 2 * math.pi
            nx, ny = math.cos(a), math.sin(a)
            far = max(nx * x + ny * y for x, y in p)
            mid = nx * c[0] + ny * c[1]
            q = clip(p, nx, ny, mid + (far - mid) * (1 - .22 * rough * rng.random()))
            if len(q) >= 3:
                p = q
    p = soften(tidy(p, .16 * small), rc.corner)
    p = tidy(p, .05 * small)
    c = centroid(p)
    if rc.smooth and len(p) >= 3 and inradius(p, c) > 1.6:      # big stones get a really round outline
        p = tidy(soften(p, .25), .085 * small)
        c = centroid(p)
    if len(p) < 3 or inradius(p, c) < max(.35, .12 * small):
        return None
    return Cell(p, kind, raw)
