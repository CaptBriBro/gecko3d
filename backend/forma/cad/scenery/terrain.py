"""Hills: a height field over an outline, meshed with its features and closed into printable tiles.

The edges of pads, path, terraces, cave mouths, outline and tile seams are points of the
mesh, so pads are exactly flat and two neighbouring tiles share exactly the same edge.
"""
from __future__ import annotations

import math

import numpy as np

from . import noise as N
from .solids import facet_solid

MARGIN = 2.5                      # least ground between a pad and the edge of the hill, mm
SIDE = 2.6                        # steepest slope allowed next to the edge


class Region:
    """Flat place: signed distance and outline."""

    def __init__(self, x, y, shape, w, d, turn, z, label):
        self.c, self.shape, self.w, self.d, self.z, self.label = np.array([x, y], float), shape, w, d, z, label
        a = math.radians(turn)
        self.ax = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])

    def dist(self, P):
        q = (P - self.c) @ self.ax.T
        if self.shape == 'round':
            return np.hypot(q[:, 0], q[:, 1]) - self.w / 2
        e = np.abs(q) - [self.w / 2, self.d / 2]
        return np.hypot(*np.maximum(e, 0).T) + np.minimum(e.max(axis=1), 0)

    def outline(self, step):
        if self.shape == 'round':
            n = max(16, math.ceil(math.pi * self.w / step))
            t = 2 * np.pi * np.arange(n) / n
            q = np.column_stack([np.cos(t), np.sin(t)]) * self.w / 2
        else:
            w, d = self.w / 2, self.d / 2
            q = _dense([(-w, -d), (w, -d), (w, d), (-w, d)], step)
        return q @ self.ax + self.c


def _dense(corners, step):
    out = []
    for a, b in zip(corners, corners[1:] + corners[:1]):
        a, b = np.array(a, float), np.array(b, float)
        n = max(1, math.ceil(np.linalg.norm(b - a) / step))
        out += [a + (b - a) * i / n for i in range(n)]
    return np.array(out)


class Terrain:
    def __init__(self, h, cave=None, bed=None, shell=None, rails=None):
        """``h``: Hill settings; ``cave``: CaveShape or None; ``bed``: (x, y) of the tiles or None.

        ``shell``: outline of a rock made for its cave, already placed in it; ``rails``: tracks the ground adapts to."""
        self.rails = None
        self.h, self.cave, self.notes = h, cave, []
        self.a, self.b = h.width / 2, h.depth / 2
        self.shell = None
        if shell is not None:                                          # radius of the outline at every angle, a little uneven
            q = np.vstack([shell, shell[:1]])
            L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
            t = np.linspace(0, L[-1], 1500)[:-1]
            x, y = np.interp(t, L, q[:, 0]), np.interp(t, L, q[:, 1])
            th, r = np.arctan2(y, x), np.hypot(x, y)
            r = r * (1 + h.irregularity * .06 * (1 + N.ring(th, h.seed + 5, 7)))
            i = np.argsort(th)
            self.shell = th[i], r[i]
            self.a, self.b = float(np.abs(r * np.cos(th)).max()), float(np.abs(r * np.sin(th)).max())
        self._outline()
        area = _area2(self.edge_line)
        n = float(np.clip(area / 5.5, 2600, 9000))
        self.step = max(1.05, math.sqrt(area / n / .87))
        self.H = h.height
        if cave:
            if shell is None:
                cave.place(self._reach, max(4., .07 * min(h.width, h.depth)))
                self._room_for_cave()
        self._regions()
        self._scale()
        self._path()
        if rails:
            rails.fit(self)
            self.rails = rails
        self.tiles_x, self.tiles_y = self._tiles(bed)
        self._mesh()

    # -- outline -----------------------------------------------------------
    def radius(self, th):
        h = self.h
        if self.shell:
            return np.interp(np.mod(np.asarray(th) + np.pi, 2 * np.pi) - np.pi, *self.shell, period=2 * np.pi)
        c, s = np.cos(th), np.sin(th)
        if h.outline == 'rect':
            return 1 / np.maximum(np.abs(c) / self.a, np.abs(s) / self.b)
        e = 1 / np.hypot(c / self.a, s / self.b)
        k = h.irregularity * (.16 * N.ring(th, h.seed + 5, 5) + .05 * N.ring(th, h.seed + 6, 13))
        return e * (1 + k) * self.fit

    def _outline(self):
        self.fit = 1.
        t = np.linspace(0, 2 * np.pi, 1441)[:-1]
        if self.h.outline != 'rect' and not self.shell:                # never larger than asked
            r = self.radius(t)
            self.fit = min(self.a / np.abs(r * np.cos(t)).max(), self.b / np.abs(r * np.sin(t)).max())
        r = self.radius(t)
        self.edge_line = np.column_stack([r * np.cos(t), r * np.sin(t)])
        if self.h.outline == 'rect':
            self.edge_line = _dense([(-self.a, -self.b), (self.a, -self.b), (self.a, self.b), (-self.a, self.b)], 1.)

    def _reach(self, angle, offset, l):
        """Distance from the centre line of the cave to the outline, towards ``angle``."""
        d = np.array([math.cos(angle), math.sin(angle)])
        P = self.edge_line
        u, v = P @ l - offset, P @ d
        ok = v > 0
        w = np.abs(u) < max(2., .01 * self.h.width)
        if not (ok & w).any():
            raise ValueError('L’ingresso è fuori dalla collina: riduci lo spostamento laterale.')
        return float(v[ok & w].min())

    def inside(self, P):
        """How far inside the outline, about (mm)."""
        if self.h.outline == 'rect':
            return np.minimum(self.a - np.abs(P[:, 0]), self.b - np.abs(P[:, 1]))
        from scipy.spatial import cKDTree
        if not hasattr(self, '_tree'):
            self._tree = cKDTree(self.edge_line)
        d = self._tree.query(P)[0]
        return np.where(np.hypot(P[:, 0], P[:, 1]) < self.radius(np.arctan2(P[:, 1], P[:, 0])), d, -d)

    def _cave_room(self):
        """Room left between the rock the cave needs and the outline; negative = it sticks out."""
        c = self.cave
        s = np.linspace(0, c.length, 25)
        need = np.maximum(c.half(s), .35 * c.sec.a) + c.W + max(4., .12 * c.cover_height())
        return float(self.inside(np.vstack([np.array(c.world(s, k * need)).T for k in (-1, 1)])).min())

    def _large_enough(self):
        """The smallest hill (width, depth) that holds this cave: wider first, then larger all around."""
        for deeper in (False, True):
            for i in range(1, 24):
                k = 1.06 ** i
                w, d = self.h.width * k, self.h.depth * (k if deeper else 1.)
                if max(w, d) > 1200:
                    break
                t = Terrain.__new__(Terrain)
                t.h, t.cave, t.shell, t.a, t.b = self.h.model_copy(update=dict(width=w, depth=d)), self.cave, None, w / 2, d / 2
                t._outline()
                try:
                    t.cave.place(t._reach, max(4., .07 * min(w, d)))
                except ValueError:
                    continue
                if t._cave_room() >= 0:
                    return math.ceil(w / 5) * 5, math.ceil(d / 5) * 5 if deeper else round(d)
        return None

    def _room_for_cave(self):
        c = self.cave
        if self._cave_room() < 0:
            q = self._large_enough()
            raise ValueError('La collina è troppo stretta per questa grotta: ' + (f'portala ad almeno {q[0]} × {q[1]} mm (larghezza × profondità), oppure ' if q else '')
                             + 'riduci ingresso, camera o spostamento.')
        if c.cover_height() > self.h.height:
            self.notes.append(f'Sopra la grotta la roccia arriva a {c.cover_height():.0f} mm, più dei {self.h.height:g} mm chiesti: servono per lasciare {c.c.wall:g} mm di spessore.')

    # -- flat places ---------------------------------------------------------
    def _regions(self):
        h = self.h
        self.top = Region(0, 0, h.top_shape, h.top, h.top_depth or h.top, 0, h.height, 'Cima piana') if h.top > 0 else None
        self.pads = [self.top] if self.top else []
        for i, p in enumerate(h.pads):
            self.pads.append(Region(p.x, p.y, p.shape, p.width, p.depth, p.turn, p.height, f'Piazzola {i + 1}'))
        for r in self.pads:
            room = self.inside(r.outline(3.)).min()
            if room < MARGIN:
                raise ValueError(f'{r.label}: esce dalla collina. Riducila, spostala verso il centro o allarga la collina.')
        for i, r in enumerate(self.pads):
            for q in self.pads[:i]:
                if q.dist(r.outline(3.)).min() < 3 or r.dist(q.outline(3.)).min() < 3:
                    raise ValueError(f'{r.label} e {q.label} si toccano: allontanale di almeno 3 mm.')

    # -- heights ---------------------------------------------------------------
    def _raw(self, P):
        """Shape of the hill from 0 to about 1, before scaling."""
        h, x, y = self.h, P[:, 0], P[:, 1]
        th, r = np.arctan2(y, x), np.hypot(x, y)
        g = N.rng(h.seed, 'peaks')
        rho = r / self.radius(th) if h.outline == 'organic' else np.minimum(((np.abs(x) / self.a) ** 4 + (np.abs(y) / self.b) ** 4) ** .25, 1.)
        if self.top:
            din = np.maximum(self.top.dist(P), 0)
            dout = np.maximum(self.inside(P), 0)
            q = din / np.maximum(din + dout, 1e-6)
            return _profile(q, h.steepness)
        o = .16 * (g.random(2) - .5) * 2                                 # the summit is never exactly in the middle
        warp = np.clip(rho + (1 - rho) * rho * 2 * (o[0] * np.cos(th) + o[1] * np.sin(th)), 0, 1)
        env = _profile(warp, h.steepness)
        if h.peaks == 1:
            return env
        n, a0 = h.peaks, g.random() * 6.28
        bumps = np.zeros(len(P))
        soft = 7.
        for i in range(n):
            a = a0 + 2 * math.pi * i / n + .5 * (g.random() - .5)
            d = (.34 + .16 * g.random()) if n > 2 else .42
            px, py = d * math.cos(a) * self.a, d * math.sin(a) * self.b
            w = (.30 if n < 4 else .24) * (.85 + .3 * g.random())
            top = 1. if i == 0 else .6 + .35 * g.random()
            bumps += np.exp(soft * top * np.exp(-(((x - px) / self.a) ** 2 + ((y - py) / self.b) ** 2) / (2 * w * w))) - 1
        bumps = np.log1p(bumps) / soft                                   # rounded valleys between the peaks
        return np.minimum(env * 1.6, 1) * (.42 * env + .62 * bumps)

    def _natural(self, P, terraces=True, free_top=False):
        """Ground without pads, path and caves."""
        h, x, y = self.h, P[:, 0], P[:, 1]
        H, size = h.height - h.edge, min(h.width, h.depth)
        z = self._raw(P) * self.k
        free = np.clip(1 - np.abs(2 * z - .9), .3, 1) * np.clip(z * 6, 0, 1)
        if self.top:
            free = free * np.clip(self.top.dist(P) / (.06 * size), 0, 1)
        rock = h.surface == 'rock'
        z = z + h.roughness * .3 * free * N.fbm(x / (.3 * size), y / (.3 * size), h.seed + 11)
        if rock:
            m = N.fbm(x / (.13 * size), y / (.13 * size), h.seed + 23)
            z = z + h.roughness * .16 * free * (.45 - np.abs(m) * 1.6)
        z = np.maximum(z, 0) * H
        if rock:                                                          # beds of rock: ledges and short cliffs
            s = max(2.5, H / 7)
            t = z / s + .35 * N.fbm(x / (.3 * size), y / (.3 * size), h.seed + 31, 2)
            z = z + min(1., .35 + h.roughness) * .75 * s * (np.floor(t) + N.smoothstep(.45, .95, t - np.floor(t)) - t) * np.clip(z / s, 0, 1)
        elif h.surface == 'terraces' and terraces:
            z = self._terrace(z)
        if free_top:
            return z
        return np.clip(z, 0, H) + h.edge

    def _terrace(self, z):
        s = self.riser
        t = z / s
        return s * (np.floor(t + 1e-9) + N.smoothstep(.74, 1., t - np.floor(t + 1e-9)))

    def _scale(self):
        """Highest point exactly at the asked height; levels of the automatic pads."""
        h = self.h
        self.k = 1.
        q = self.step * 1.5
        X, Y = np.meshgrid(np.arange(-self.a, self.a + q, q), np.arange(-self.b, self.b + q, q))
        G = np.column_stack([X.ravel(), Y.ravel()])
        G = G[self.inside(G) > 0]
        self.riser = (h.height - h.edge) / max(1, round((h.height - h.edge) / h.terrace_height))
        if not self.top:
            top = self._raw(G).max()
            self.k = 1 / top
            for _ in range(6):                                             # noise moves the summit a little
                got = self._natural(G, False, free_top=True).max() / (h.height - h.edge)
                if abs(got - 1) < .002:
                    break
                self.k /= max(got, .3)
        else:
            self.k = 1.
        for r in self.pads:
            if r.z <= 0:
                z = self._natural(r.outline(self.step * 2)).mean()
                r.z = round(max(z, h.edge), 1)
            r.z = float(max(r.z, h.edge))
        self.grid = G

    def _path(self):
        """Centre line that climbs evenly: at every step it stands where the hill has that height."""
        self.trail = None
        p = self.h.path
        if not p.enabled:
            return
        h, n = self.h, 160
        end = self.top or None
        zt = h.height if end else h.edge + .93 * (h.height - h.edge)
        th = np.radians(p.start + p.sweep * np.linspace(0, 1, n))
        R, rho = self.radius(th), np.linspace(1, 0, 201)
        fr = np.empty(n)
        for i in range(n):
            P = np.outer(rho * R[i], [math.cos(th[i]), math.sin(th[i])])
            z = self._natural(P, False)
            want = h.edge + (zt - h.edge) * i / (n - 1)
            hit = np.nonzero(z >= want)[0]
            fr[i] = rho[hit[0]] if len(hit) else rho[int(np.argmax(z))]
        k = np.ones(25) / 25
        fr = np.convolve(np.pad(fr, 12, mode='edge'), k, 'valid')
        fr[0:3] = [1.02, 1.0, max(fr[2], .97)]
        r = fr * R
        # keeps its width inside the hill, except at the start
        lim = R - p.width / 2 - 2
        r = np.where(np.arange(n) > 14, np.minimum(r, lim), r)
        C = np.column_stack([r * np.cos(th), r * np.sin(th)])
        if end:                                                              # arrives on the flat top
            stop = np.nonzero(end.dist(C) < p.width * .2)[0]
            if len(stop):
                C = C[:stop[0] + 1]
        C = np.vstack([np.convolve(np.pad(C[:, i], 4, mode='edge'), np.ones(9) / 9, 'valid') for i in (0, 1)]).T
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        m = max(8, int(L[-1] / max(.5, self.step * .5)))
        t = np.linspace(0, L[-1], m)
        C = np.column_stack([np.interp(t, L, C[:, 0]), np.interp(t, L, C[:, 1])])
        z = h.edge + (zt - h.edge) * t / L[-1]
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        self.trail = dict(C=C, z=z, n=np.column_stack([-T[:, 1], T[:, 0]]), length=float(L[-1]), slope=math.degrees(math.atan2(zt - h.edge, L[-1])), w=p.width)
        for r in self.pads:
            if r is not self.top and r.dist(C).min() < p.width / 2 + 2:
                raise ValueError(f'Il sentiero passa su {r.label}: cambia il punto di partenza, il giro o la posizione della piazzola.')

    def path_dist(self, P):
        from scipy.spatial import cKDTree
        t = self.trail
        if 'tree' not in t:
            t['tree'] = cKDTree(t['C'])
        return t['tree'].query(P)

    def height(self, P):
        """Final ground height."""
        z = self._natural(P)
        if self.trail:
            d, i = self.path_dist(P)
            want = self.trail['z'][i]
            w = np.maximum(2.5, np.abs(z - want) * .95)
            z = want + (z - want) * N.smoothstep(0, 1, (d - self.trail['w'] / 2) / w)
        for r in self.pads:
            d = r.dist(P)
            w = np.maximum(3., np.abs(z - r.z) * .95)
            z = np.where(d <= 1e-6, r.z, r.z + (z - r.z) * N.smoothstep(0, 1, d / w))
        if self.rails:
            z = self.rails.shape(P, z)
        c = self.cave
        if c:
            z = _smax(z, c.cover(P[:, 0], P[:, 1], self.h.seed), 5.)
        inside = np.maximum(self.inside(P), 0)
        rag = 1 - .22 * (1 + N.fbm(P[:, 0] / 9, P[:, 1] / 9, self.h.seed + 61)) if c else 1.
        limit = self.h.edge + inside * SIDE * rag
        if c:                                                                # the rock over the cave comes first
            limit = np.maximum(limit, c.cover(P[:, 0], P[:, 1]))
        z = np.minimum(z, limit)
        if c:
            z = np.minimum(z, c.yard_top(P[:, 0], P[:, 1]))
        return np.maximum(z, .8)

    def _moved(self, r, P):
        """Points of a pad that a track lowers or raises."""
        return self.rails.touched(P, np.full(len(P), r.z)) if self.rails else np.zeros(len(P), bool)

    # -- tiles -------------------------------------------------------------------
    def _tiles(self, bed):
        lo, hi = self.edge_line.min(axis=0), self.edge_line.max(axis=0)
        out = []
        for k in (0, 1):
            n = max(1, math.ceil((hi[k] - lo[k]) / (bed[k] - 2) - 1e-9)) if bed else 1
            out.append([float(lo[k] + (hi[k] - lo[k]) * i / n) for i in range(n + 1)])
        if (len(out[0]) - 1) * (len(out[1]) - 1) > 24:
            raise ValueError('Troppe tessere: al massimo 24. Riduci la collina o usa un piatto di stampa più grande.')
        return out

    # -- mesh ----------------------------------------------------------------------
    def _mesh(self):
        from scipy.spatial import Delaunay, cKDTree
        s, h = self.step, self.h
        X, Y = self.tiles_x[1:-1], self.tiles_y[1:-1]
        fine = s * .7
        # 1. outline, with the crossings of the seams as exact points
        E = self._resample(self.edge_line, fine)
        cross = self._crossings(E, X, Y)
        layers = [np.vstack([cross, self._apart(E, cross, .5 * fine)]) if len(cross) else E]
        rim = len(layers[0])
        rim_tree = cKDTree(layers[0])
        # 2. seams
        sm = []
        for x in X:
            sm.append(np.column_stack([np.full(1, x), [0.]])[:0])
            sm += self._seam_points(0, x, cross, Y, fine)
        for y in Y:
            sm += self._seam_points(1, y, cross, X, fine)
        sm = [q for q in sm if len(q)]
        if sm:
            q = np.unique(np.round(np.vstack(sm), 9), axis=0)
            q = q[rim_tree.query(q)[0] > 1e-6]
            layers.append(q)
        fixed = np.vstack(layers)
        self.n_rim = rim
        # 3. features: pads, mouths, path, terraces; the first ones win
        feats = [r.outline(fine) for r in self.pads]
        if self.rails:
            feats.append(self.rails.mesh_lines(fine))
        if self.cave:
            feats.append(self.cave.mouth_lines(min(fine, self.cave.sec.a / 4)))
        if self.trail:
            t = self.trail
            k = max(1, int(round(fine / max(t['length'] / len(t['C']), 1e-6))))
            for q in (-.5, .5, 0.):
                line = t['C'][::k] + t['n'][::k] * q * t['w']
                feats.append(line[self.path_dist(line)[0] >= abs(q) * t['w'] - .3])
        if h.surface == 'terraces':
            feats.append(self._contours())
        for f in feats:
            if not len(f):
                continue
            f = f[self.inside(f) > .45 * s]
            f = self._apart(f, fixed, .3 * s)
            f = self._thin(f, .3 * s)
            fixed = np.vstack([fixed, f])
        # 4. the rest: shaken triangles, coarser and more shaken on rock
        g = N.rng(h.seed, 'mesh')
        lo, hi = self.edge_line.min(axis=0), self.edge_line.max(axis=0)
        rows = np.arange(lo[1], hi[1], s * .87)
        q = np.vstack([np.column_stack([np.arange(lo[0] + (i % 2) * s / 2, hi[0], s), np.full(len(np.arange(lo[0] + (i % 2) * s / 2, hi[0], s)), y)]) for i, y in enumerate(rows)])
        q = q + g.uniform(-1, 1, q.shape) * s * (.3 if h.surface == 'rock' else .16)
        q = q[self.inside(q) > .5 * s]
        for r in self.pads:                                                      # pads are one flat face
            q = q[(r.dist(q) > .4 * s) | self._moved(r, q)]
        q = self._apart(q, fixed, .52 * s)
        P = np.vstack([fixed, q])
        z = self.height(P)
        z[:rim] = np.minimum(z[:rim], h.edge)
        for r in self.pads:                                                       # exactly flat
            z[(np.abs(r.dist(P)) < 1e-6) & ~self._moved(r, P)] = r.z
        self._check_pads(P, z)
        if h.surface == 'rock':
            free = np.arange(len(P)) >= len(fixed)
            if self.rails:
                free &= ~self.rails.on_bed(P, 1.)
            z = z + np.where(free & (z > h.edge + 1), g.uniform(-1, 1, len(P)) * h.roughness * .22 * s, 0)
            if self.cave:                                                         # shaking never thins the rock over the cave
                z = np.maximum(z, np.minimum(self.height(P), self.cave.cover(P[:, 0], P[:, 1])))
        T = Delaunay(P).simplices
        A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        ar = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0])
        T[ar < 0] = T[ar < 0][:, ::-1]
        G = (A + B + C) / 3
        keep = (np.abs(ar) > 1e-7) & self._in_outline(G, P[self.rim_order(P)])
        self.P, self.z, self.T = P, z, T[keep]
        self.G = G[keep]
        self.V = np.column_stack([P, z])

    def rim_order(self, P):
        r = P[:self.n_rim]
        return np.argsort(np.arctan2(r[:, 1], r[:, 0]), kind='stable')

    def _in_outline(self, Q, ring):
        import shapely
        return shapely.contains_xy(shapely.Polygon(ring), Q[:, 0], Q[:, 1])

    def _resample(self, line, step):
        if self.h.outline == 'rect':
            return _dense([(-self.a, -self.b), (self.a, -self.b), (self.a, self.b), (-self.a, self.b)], step)
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([line, line[:1]]), axis=0), axis=1))])
        n = max(24, int(L[-1] / step))
        t = np.linspace(0, L[-1], n + 1)[:-1]
        Q = np.vstack([line, line[:1]])
        return np.column_stack([np.interp(t, L, Q[:, 0]), np.interp(t, L, Q[:, 1])])

    @staticmethod
    def _crossings(E, X, Y):
        out, F = [], np.roll(E, -1, axis=0)
        for k, vals in ((0, X), (1, Y)):
            for v in vals:
                a, b = E[:, k] - v, F[:, k] - v
                for i in np.nonzero((a <= 0) != (b <= 0))[0]:
                    t = a[i] / (a[i] - b[i])
                    p = E[i] + t * (F[i] - E[i])
                    p[k] = v
                    out.append(p)
        return np.unique(np.round(np.array(out), 9), axis=0) if out else np.empty((0, 2))

    def _seam_points(self, k, v, cross, others, step):
        c = np.sort(cross[np.abs(cross[:, k] - v) < 1e-9][:, 1 - k])
        if len(c) != 2:
            raise ValueError('Il bordo della collina attraversa più volte una giunzione tra tessere: riduci l’irregolarità o cambia forma.')
        stops = [c[0]] + [o for o in others if c[0] + 1 < o < c[1] - 1] + [c[1]]
        out = []
        for a, b in zip(stops, stops[1:]):
            n = max(1, math.ceil((b - a) / step))
            q = np.empty((n + 1, 2))
            q[:, k], q[:, 1 - k] = v, np.linspace(a, b, n + 1)
            out.append(q)
        return out

    @staticmethod
    def _apart(Q, fixed, d):
        from scipy.spatial import cKDTree
        return Q[cKDTree(fixed).query(Q)[0] > d] if len(Q) and len(fixed) else Q

    @staticmethod
    def _thin(Q, d):
        """Drop the points closer than ``d`` to an earlier one."""
        from scipy.spatial import cKDTree
        if len(Q) < 2:
            return Q
        gone = np.zeros(len(Q), bool)
        for i, j in sorted(map(tuple, cKDTree(Q).query_pairs(d))):
            if not gone[i]:
                gone[j] = True
        return Q[~gone]

    def _contours(self):
        """Foot and top edge of every terrace."""
        from skimage.measure import find_contours
        q = max(.8, self.step * .5)
        xs, ys = np.arange(-self.a - q, self.a + 2 * q, q), np.arange(-self.b - q, self.b + 2 * q, q)
        X, Y = np.meshgrid(xs, ys)
        z = self._natural(np.column_stack([X.ravel(), Y.ravel()]), False).reshape(X.shape) - self.h.edge
        out = []
        for i in range(int(round((self.h.height - self.h.edge) / self.riser)) + 1):
            for f in (.74, .995):
                lv = (i + f) * self.riser
                for c in find_contours(z, lv) if z.min() < lv < z.max() else []:
                    p = np.column_stack([xs[0] + c[:, 1] * q, ys[0] + c[:, 0] * q])
                    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
                    if L[-1] > 4 * self.step:
                        t = np.arange(0, L[-1], self.step * .62)
                        out.append(np.column_stack([np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1])]))
        return np.vstack(out) if out else np.empty((0, 2))

    def _check_pads(self, P, z):
        for r in self.pads:
            ring = r.outline(self.step * .7)
            ring = ring[~self._moved(r, ring + (r.c - ring) * 1e-6)]
            if not len(ring):
                continue
            if np.abs(self.height(ring + (r.c - ring) * 1e-6) - r.z).max() > 1e-6:
                c = self.cave
                if c and (c.cover(*ring.T).max() > r.z or c.yard_top(*ring.T).min() < r.z):
                    raise ValueError(f'{r.label}: è troppo bassa o troppo vicina alla grotta. Alzala ad almeno {math.ceil(c.cover_height())} mm, spostala o gira l’ingresso.')
                raise ValueError(f'{r.label}: è troppo vicina al bordo per essere alta {r.z:g} mm. Riducila o allarga la collina.')
        if self.trail and self.cave:
            C = self.trail['C'][3:-1]
            if (np.abs(self.height(C) - self.trail['z'][3:-1]) > 1.5).any():
                raise ValueError('Il sentiero incontra la grotta: cambia il punto di partenza o il giro del sentiero.')

    # -- solids ------------------------------------------------------------------------
    def surface(self):
        """Interpolator of the meshed ground (0 outside)."""
        from scipy.interpolate import LinearNDInterpolator
        if not hasattr(self, '_surf'):
            f = LinearNDInterpolator(self.P, self.z, fill_value=0.)
            self._surf = lambda Q: np.where(self.inside(np.asarray(Q, float)) > 0, f(Q), 0.)
        return self._surf

    def tile_index(self):
        i = np.searchsorted(self.tiles_x[1:-1], self.G[:, 0])
        j = np.searchsorted(self.tiles_y[1:-1], self.G[:, 1])
        return i, j

    def tile_solid(self, i, j):
        """Closed solid of one tile; None when nothing of the hill falls in it."""
        from .solids import loops, merge_flat
        a, b = self.tile_index()
        T = self.T[(a == i) & (b == j)]
        if not len(T):
            return None
        flat = np.zeros(len(T), bool)
        for r in self.pads:
            flat |= (np.abs(self.z[T] - r.z).max(axis=1) < 1e-9) & (r.dist(self.P[T].mean(axis=1)) < 0)
        ls = loops(T.tolist())
        if not ls:
            raise ValueError('Forma troppo frastagliata in una tessera: cambia l’irregolarità o la forma.')
        ls.sort(key=lambda l: -abs(_area2(self.P[l])))
        if len(ls) > 1:
            raise ValueError('Il bordo della collina taglia una tessera in due: riduci l’irregolarità o cambia forma.')
        faces, V = merge_flat(self.V, T, flat), [tuple(v) for v in self.V]
        self._skirt(V, faces, ls[0])
        used = {}                                                               # only the vertices of this tile
        def m(k):
            return used.setdefault(k, len(used))
        faces = [([m(k) for k in f[0]], [[m(k) for k in q] for q in f[1]]) if isinstance(f, tuple) else [m(k) for k in f] for f in faces]
        order = sorted(used, key=used.get)
        return facet_solid([V[k] for k in order], faces)

    def _skirt(self, V, faces, loop):
        """Vertical sides (one face per straight run) and flat underside."""
        P, n = self.P, len(loop)
        d = P[np.roll(loop, -1)] - P[loop]
        d /= np.linalg.norm(d, axis=1)[:, None]
        turn = np.abs(d[:, 0] * np.roll(d, 1, axis=0)[:, 1] - d[:, 1] * np.roll(d, 1, axis=0)[:, 0]) > 1e-7
        corners = np.nonzero(turn)[0]
        low = {}
        for c in corners:
            low[c] = len(V)
            V.append((P[loop[c]][0], P[loop[c]][1], 0.))
        for a, b in zip(corners, np.roll(corners, -1)):
            run = [loop[k % n] for k in range(a, (b if b > a else b + n) + 1)]
            faces.append([low[a], low[b]] + run[::-1])
        faces.append([low[c] for c in corners][::-1])


def _profile(q, steep):
    """Side of a hill from the summit (0) to the foot (1): gentle and rounded, or a steep mound."""
    return (1 - np.clip(q, 0, 1) ** (1.55 + 3.2 * steep)) ** (1.75 - .75 * steep)


def _smax(a, b, k):
    """Largest of two grounds with a rounded valley between them: never below either."""
    h = np.maximum(k - np.abs(a - b), 0)
    return np.where(b < -500, a, np.maximum(a, b) + h * h / (4 * k))


def _area2(P):
    Q = np.roll(P, -1, axis=0)
    return float((P[:, 0] * Q[:, 1] - Q[:, 0] * P[:, 1]).sum() / 2)
