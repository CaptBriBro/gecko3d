"""Geometry helpers of the run simulator: composed centreline and track collision meshes.

Pure numpy / scipy (no CAD calls except the cached tessellation of shapes).

``Line``      the whole circuit as one arc-length parametrised centreline with the
              track frames (T tangent, U deck up, L left), banking/twist/loops included.
``TrackMesh`` triangles of the real track parts (pieces + supports) near the
              centreline, subdivided and indexed by a KD-tree of centroids, with an
              exact point-triangle distance and an inside/outside sign.
"""
from __future__ import annotations

import math
import numpy as np


# ---------------------------------------------------------------------------
# rotations
# ---------------------------------------------------------------------------
def rz(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])


def unit(v, axis=-1):
    n = np.sqrt(np.sum(v * v, axis=axis, keepdims=True))
    return v / np.where(n < 1e-12, 1., n)


def cross3(a, b):
    """Row-wise cross product of (k, 3) arrays (much faster than np.cross for small k)."""
    out = np.empty(np.broadcast_shapes(a.shape, b.shape))
    out[..., 0] = a[..., 1] * b[..., 2] - a[..., 2] * b[..., 1]
    out[..., 1] = a[..., 2] * b[..., 0] - a[..., 0] * b[..., 2]
    out[..., 2] = a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
    return out


def frame_from(x, y_hint):
    """Right-handed rotation matrix with columns X = x, Y ~ y_hint (orthogonalised), Z = X x Y."""
    x = x / np.linalg.norm(x)
    y = y_hint - (y_hint @ x) * x
    n = np.linalg.norm(y)
    if n < 1e-9:  # degenerate hint: any perpendicular
        y = np.cross(x, (0., 0., 1.)) if abs(x[2]) < .9 else np.cross(x, (1., 0., 0.))
        n = np.linalg.norm(y)
    y = y / n
    return np.column_stack([x, y, np.cross(x, y)])


def rot_between(a, b):
    """Minimal rotation taking unit vector a onto unit vector b (Rodrigues)."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(a @ b)
    s = np.linalg.norm(v)
    if s < 1e-12:
        if c > 0:
            return np.eye(3)
        p = np.cross(a, (1., 0., 0.)) if abs(a[0]) < .9 else np.cross(a, (0., 1., 0.))
        p /= np.linalg.norm(p)
        return 2 * np.outer(p, p) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * ((1 - c) / (s * s))


def axis_angle(axis, ang):
    axis = axis / np.linalg.norm(axis)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + math.sin(ang) * k + (1 - math.cos(ang)) * (k @ k)


def quat(m):
    """Unit quaternion (x, y, z, w) of a rotation matrix (Three.js order)."""
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = .5 / math.sqrt(t + 1)
        return [(m[2, 1] - m[1, 2]) * s, (m[0, 2] - m[2, 0]) * s, (m[1, 0] - m[0, 1]) * s, .25 / s]
    if m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = 2 * math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2])
        return [.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    if m[1, 1] > m[2, 2]:
        s = 2 * math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2])
        return [(m[0, 1] + m[1, 0]) / s, .25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    s = 2 * math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1])
    return [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, .25 * s, (m[1, 0] - m[0, 1]) / s]


def euler_zyx(m):
    """(yaw, pitch, roll) in degrees of a relative rotation (Z, then Y, then X)."""
    yaw = math.degrees(math.atan2(m[1, 0], m[0, 0]))
    pitch = math.degrees(math.asin(max(-1., min(1., -m[2, 0]))))
    roll = math.degrees(math.atan2(m[2, 1], m[2, 2]))
    return yaw, pitch, roll


# ---------------------------------------------------------------------------
# composed centreline
# ---------------------------------------------------------------------------
class Line:
    """Centreline of a whole layout, parametrised by arc length ``s`` (mm).

    Arrays (n, 3): P points, T tangents, U deck up, L left; S (n) arc length;
    piece (n) index of the layout item each sample belongs to. ``closed`` lines wrap
    ``s`` modulo the length; open lines continue straight beyond both ends (used to
    rest a vehicle partly off a single piece).
    """

    def __init__(self, P, T, U, L, S, piece, closed, starts, items_meta):
        self.P, self.T, self.U, self.L = (np.asarray(a, float) for a in (P, T, U, L))
        self.S = np.asarray(S, float)
        self.piece = np.asarray(piece, int)
        self.closed = bool(closed)
        self.starts = list(starts)            # s at the start of each piece
        self.meta = items_meta                # per piece: dict(id, label, options, path)
        self.length = float(self.S[-1])
        self.K = np.gradient(self.T, self.S, axis=0)   # curvature vector dT/ds

    @classmethod
    def from_layout(cls, fam, items, elevation=0.):
        from . import _path, plan_layout
        from .path import frames as path_frames
        from .sim_kinematics import family_hooks
        hooks = family_hooks(fam.id)
        frames_hook = getattr(hooks, 'frames', None)
        plan = plan_layout(fam, items, elevation)
        P, T, U, L, S, pc, starts, meta = [], [], [], [], [], [], [], []
        s0 = 0.
        for k, (item, info) in enumerate(zip(items, plan['pieces'])):
            piece, path = _path(fam, item.piece, item.path)
            fr = path_frames(path)
            if frames_hook is not None:   # the family's real running surface (heartline, banking pivot)
                fr = frames_hook(piece, path, {**piece.options, **item.options}, fr)
            x, y, z, yaw = info['start']
            r = rz(yaw)
            d = np.array([x, y, z])
            arr = lambda name: np.array([getattr(f, name) for f in fr])
            p, t, u, l = arr('p') @ r.T + d, arr('t') @ r.T, arr('u') @ r.T, arr('l') @ r.T
            s = np.array([f.s for f in fr]) + s0
            first = 0 if k == 0 else 1          # joint sample shared with the previous piece
            P.append(p[first:]); T.append(t[first:]); U.append(u[first:]); L.append(l[first:])
            S.append(s[first:]); pc.append(np.full(len(fr) - first, k))
            starts.append(s0)
            meta.append(dict(id=piece.id, label=piece.label, options={**piece.options, **item.options},
                             length=float(fr[-1].s), path=path))
            s0 = float(s[-1])
        return cls(np.concatenate(P), np.concatenate(T), np.concatenate(U), np.concatenate(L),
                   np.concatenate(S), np.concatenate(pc), plan['closed'], starts, meta), plan

    # -- evaluation ------------------------------------------------------------
    def wrap(self, s):
        s = np.asarray(s, float)
        return np.mod(s, self.length) if self.closed else s

    def _locate(self, s):
        s = self.wrap(s)
        i = np.clip(np.searchsorted(self.S, s, 'right') - 1, 0, len(self.S) - 2)
        f = (s - self.S[i]) / (self.S[i + 1] - self.S[i])
        return i, f

    def eval(self, s):
        """(p, t, u, l) arrays (k, 3) at arc lengths ``s`` (array-like)."""
        s1 = np.atleast_1d(np.asarray(s, float))
        i, f = self._locate(s1)
        fc = np.clip(f, 0, 1)[:, None]
        fp = f[:, None]
        p = self.P[i] * (1 - fp) + self.P[i + 1] * fp
        t = unit(self.T[i] * (1 - fc) + self.T[i + 1] * fc)
        u = self.U[i] * (1 - fc) + self.U[i + 1] * fc
        u = unit(u - np.sum(u * t, 1)[:, None] * t)
        l = cross3(u, t)
        if not self.closed:   # straight continuation beyond the ends
            lo, hi = s1 < 0, s1 > self.length
            if lo.any():
                p[lo] = self.P[0] + s1[lo, None] * self.T[0]
            if hi.any():
                p[hi] = self.P[-1] + (s1[hi, None] - self.length) * self.T[-1]
        return p, t, u, l

    def at(self, s, u=0., v=0.):
        p, _, uu, ll = self.eval(s)
        return p + np.asarray(u, float).reshape(-1, 1) * ll + np.asarray(v, float).reshape(-1, 1) * uu

    def curvature(self, s):
        i, f = self._locate(np.atleast_1d(np.asarray(s, float)))
        fc = np.clip(f, 0, 1)[:, None]
        return self.K[i] * (1 - fc) + self.K[i + 1] * fc

    def piece_at(self, s):
        s = np.atleast_1d(self.wrap(s))
        k = np.searchsorted(np.asarray(self.starts), s, 'right') - 1
        return np.clip(k, 0, len(self.starts) - 1)

    def project(self, W, s0, iters=4):
        """Arc length of the centreline points nearest to ``W`` (k, 3), starting from ``s0``.

        Returns (s, du, dv): track-frame coordinates of ``W`` (lateral, vertical).
        """
        W = np.atleast_2d(W)
        s = np.broadcast_to(np.asarray(s0, float), (len(W),)).copy()
        for _ in range(iters):
            p, t, u, l = self.eval(s)
            ds = np.sum((W - p) * t, 1)
            s += ds
            if np.max(np.abs(ds)) < 1e-4:
                break
        p, t, u, l = self.eval(s)
        d = W - p
        return s, np.sum(d * l, 1), np.sum(d * u, 1)


# ---------------------------------------------------------------------------
# meshes
# ---------------------------------------------------------------------------
def part_mesh(part):
    """(vertices, triangles) of a generated part (with ``_shape``) in its placed coordinates."""
    from ..mesh_cache import local_mesh, pose_matrix
    v, t = local_mesh(part['_shape'], tolerance=.05, relative=False)  # accurate: clearance checks
    o = {'scale': part.get('scale', [1, 1, 1]), 'rotation': part.get('rotation', [0, 0, 0]), 'position': part.get('position', [0, 0, 0])}
    m, d = pose_matrix(o)
    return v @ m.T + d, t


def sample_surface(v, t, spacing, cap=None, seed=7):
    """Roughly uniform surface samples (points, normals) of a triangle mesh."""
    if not len(t):
        return np.zeros((0, 3)), np.zeros((0, 3))
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    cr = np.cross(b - a, c - a)
    area = .5 * np.linalg.norm(cr, axis=1)
    total = float(area.sum())
    n = int(total / (spacing * spacing)) + 1
    if cap:
        n = min(n, cap)
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(t), size=n, p=area / total) if total > 0 else rng.integers(0, len(t), n)
    r1, r2 = rng.random(n), rng.random(n)
    sq = np.sqrt(r1)
    w0, w1, w2 = 1 - sq, sq * (1 - r2), sq * r2
    pts = a[idx] * w0[:, None] + b[idx] * w1[:, None] + c[idx] * w2[:, None]
    return pts, unit(cr[idx])


def subdivide(v, t, max_edge):
    """Split triangles until no edge exceeds ``max_edge`` (numpy, no trimesh dependency)."""
    tris = v[t]
    for _ in range(10):
        e = np.max(np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2), axis=1)
        big = e > max_edge
        if not big.any():
            break
        b = tris[big]
        m01, m12, m20 = (b[:, 0] + b[:, 1]) / 2, (b[:, 1] + b[:, 2]) / 2, (b[:, 2] + b[:, 0]) / 2
        new = np.concatenate([np.stack([b[:, 0], m01, m20], 1), np.stack([m01, b[:, 1], m12], 1),
                              np.stack([m20, m12, b[:, 2]], 1), np.stack([m01, m12, m20], 1)])
        tris = np.concatenate([tris[~big], new])
        if len(tris) > 3_000_000:
            break
    return tris


def closest_on_triangles(p, a, b, c):
    """Closest points on triangles (a, b, c) to points p (all (k, 3)), Ericson's method."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = np.sum(ab * ap, 1), np.sum(ac * ap, 1)
    bp = p - b
    d3, d4 = np.sum(ab * bp, 1), np.sum(ac * bp, 1)
    cp = p - c
    d5, d6 = np.sum(ab * cp, 1), np.sum(ac * cp, 1)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    denom = va + vb + vc
    denom = np.where(np.abs(denom) < 1e-18, 1e-18, denom)
    v = vb / denom
    w = vc / denom
    res = a + ab * v[:, None] + ac * w[:, None]          # interior
    # edges
    with np.errstate(divide='ignore', invalid='ignore'):
        m = (vc <= 0) & (d1 >= 0) & (d3 <= 0)
        t = np.clip(d1 / np.where(d1 - d3 == 0, 1, d1 - d3), 0, 1)
        res[m] = (a + ab * t[:, None])[m]
        m = (vb <= 0) & (d2 >= 0) & (d6 <= 0)
        t = np.clip(d2 / np.where(d2 - d6 == 0, 1, d2 - d6), 0, 1)
        res[m] = (a + ac * t[:, None])[m]
        m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0)
        t = np.clip((d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1, (d4 - d3) + (d5 - d6)), 0, 1)
        res[m] = (b + (c - b) * t[:, None])[m]
    # vertices
    m = (d1 <= 0) & (d2 <= 0)
    res[m] = a[m]
    m = (d3 >= 0) & (d4 <= d3)
    res[m] = b[m]
    m = (d6 >= 0) & (d5 <= d6)
    res[m] = c[m]
    return res


class TrackMesh:
    """Triangles of the real track parts near the centreline, for clearance queries.

    Spatial hash: every triangle is registered in the cubic cells (``cell`` mm)
    overlapped by its bounding box grown by ``pad``; a query point tests the exact
    point-triangle distance against the triangles of its cell only.
    """
    OFF = 1 << 19

    def __init__(self, tris, owner, owners, cell=2., pad=1.):
        self.tris = np.asarray(tris, float).reshape(-1, 3, 3)
        self.owner = np.asarray(owner, int)
        self.owners = owners
        self.cell, self.pad = float(cell), float(pad)
        n = np.cross(self.tris[:, 1] - self.tris[:, 0], self.tris[:, 2] - self.tris[:, 0])
        self.normal = unit(n)
        self.tree = None
        if not len(self.tris):
            self.keys = np.zeros(0, np.int64)
            self.reg = np.zeros(0, np.int64)
            return
        lo = np.floor((self.tris.min(axis=1) - pad) / cell).astype(np.int64)
        hi = np.floor((self.tris.max(axis=1) + pad) / cell).astype(np.int64)
        ext = hi - lo + 1
        cnt = ext.prod(axis=1)
        tri_id = np.repeat(np.arange(len(self.tris)), cnt)
        start = np.repeat(np.cumsum(cnt) - cnt, cnt)
        local = np.arange(int(cnt.sum())) - start
        e = ext[tri_id]
        ix = local % e[:, 0]
        iy = (local // e[:, 0]) % e[:, 1]
        iz = local // (e[:, 0] * e[:, 1])
        c = lo[tri_id] + np.stack([ix, iy, iz], 1)
        # keep only the cells really near the triangle (not its whole bounding box)
        keep = np.ones(len(c), bool)
        reach = pad + cell * .8661
        for a in range(0, len(c), 400_000):
            b = min(len(c), a + 400_000)
            cc = (c[a:b] + .5) * cell
            t = self.tris[tri_id[a:b]]
            q = closest_on_triangles(cc, t[:, 0], t[:, 1], t[:, 2])
            keep[a:b] = np.sum((cc - q) ** 2, 1) <= reach * reach
        c, tri_id = c[keep], tri_id[keep]
        keys = self._key(c)
        order = np.argsort(keys, kind='stable')
        self.keys, self.reg = keys[order], tri_id[order]
        self.tree = True

    def _key(self, c):
        o = self.OFF
        return ((c[:, 0] + o) << 40) | ((c[:, 1] + o) << 20) | (c[:, 2] + o)

    @classmethod
    def build(cls, chunks, line: "Line | None" = None, corridor=None, cell=2., pad=1.):
        """``chunks`` = [(vertices, triangles, owner_index)]; keep triangles within ``corridor`` mm of the line."""
        from scipy.spatial import cKDTree
        tris_all, own_all = [], []
        ltree = None
        if line is not None and corridor:
            ss = np.arange(0, line.length, 2.)
            pts = line.at(ss)
            if not line.closed:   # straight continuations used by open lines
                ext = np.arange(2., corridor + 60, 4.)
                pts = np.concatenate([pts, line.at(-ext), line.at(line.length + ext)])
            ltree = cKDTree(pts)
        for v, t, ow in chunks:
            if not len(t):
                continue
            tri = v[t]
            if ltree is not None:
                c = tri.mean(axis=1)
                rad = np.max(np.linalg.norm(tri - c[:, None], axis=2), axis=1)
                d, _ = ltree.query(c, distance_upper_bound=corridor + float(rad.max()) + 2)
                tri = tri[d - rad <= corridor]
            if not len(tri):
                continue
            tris_all.append(tri)
            own_all.append(np.full(len(tri), ow))
        if not tris_all:
            return cls(np.zeros((0, 3, 3)), np.zeros(0, int), [], cell, pad)
        return cls(np.concatenate(tris_all), np.concatenate(own_all), [], cell, pad)

    def query(self, pts, upper=1., chunk=200_000):
        """Signed distance (negative inside material) and owner of the nearest triangle.

        Points farther than ``upper`` (at most ``pad``) get +inf and owner -1.
        """
        pts = np.asarray(pts, float)
        n = len(pts)
        out = np.full(n, np.inf)
        who = np.full(n, -1)
        if self.tree is None or not n:
            return out, who
        upper = min(upper, self.pad)
        c = np.floor(pts / self.cell).astype(np.int64)
        k = self._key(c)
        a = np.searchsorted(self.keys, k, 'left')
        b = np.searchsorted(self.keys, k, 'right')
        cnt = b - a
        has = np.nonzero(cnt)[0]
        if not len(has):
            return out, who
        # process in chunks of candidate pairs
        cum = np.cumsum(cnt[has])
        bounds = [0]
        while bounds[-1] < len(has):
            base = cum[bounds[-1] - 1] if bounds[-1] else 0
            j = int(np.searchsorted(cum, base + chunk, 'right'))
            bounds.append(max(j, bounds[-1] + 1))
        for b0, b1 in zip(bounds[:-1], bounds[1:]):
            pi = has[b0:b1]
            cn = cnt[pi]
            rep = np.repeat(np.arange(len(pi)), cn)
            st = np.repeat(np.cumsum(cn) - cn, cn)
            ti = self.reg[a[pi][rep] + (np.arange(int(cn.sum())) - st)]
            P = pts[pi][rep]
            # cheap reject: a triangle farther than its plane distance cannot be within ``upper``
            pd = np.abs(np.einsum('ij,ij->i', P - self.tris[ti, 0], self.normal[ti]))
            near = pd <= upper
            if not near.all():
                rep, ti, P = rep[near], ti[near], P[near]
                if not len(ti):
                    continue
            tri = self.tris[ti]
            q = closest_on_triangles(P, tri[:, 0], tri[:, 1], tri[:, 2])
            dv = P - q
            dist = np.linalg.norm(dv, axis=1)
            dot = np.sum(dv * self.normal[ti], 1) / np.maximum(dist, 1e-12)
            # nearest triangle; on ties (shared edge / vertex) the one most aligned with the offset
            score = np.round(dist, 6) - 1e-7 * np.abs(dot)
            order = np.lexsort((score, rep))
            first = np.ones(len(order), bool)
            first[1:] = rep[order][1:] != rep[order][:-1]
            sel = order[first]
            d = dist[sel] * np.where(dot[sel] < 0, -1., 1.)
            far = dist[sel] > upper
            d[far] = np.inf
            out[pi[rep[sel]]] = d
            who[pi[rep[sel]]] = np.where(far, -1, self.owner[ti[sel]])
        return out, who
