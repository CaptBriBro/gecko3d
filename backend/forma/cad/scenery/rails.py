"""Ground and tracks that suit each other.

A stretch of track over a hill is one of these:
    bed      the ground comes up (embankment) or goes down (cutting) to the underside of the track
    tunnel   there is enough rock above: a printable vault is dug and the hill stays whole
    air      too high for an embankment: the track stands on its own supports, which go through the hill
Where the track lies on the ground it needs no supports: ``rests`` tells the track kit which ones to leave out.
``follow`` does the opposite: it moves the joints of the track up and down so that it follows the ground.
"""
from __future__ import annotations

import math

import numpy as np

from . import noise as N
from .caves import AIR, Section
from .solids import ring_solid

STEP = 3.                                  # distance between the samples of a line, mm
LONG = {'train': 150., 'car': 95., 'coaster': 85., 'waterslide': 65., 'aquatic': 0.}   # longest vehicle, for the swing on curves
CUT = {'rock': 2.6, 'terraces': 2., 'grass': 1.5}       # rise over run beside a cutting
FILL = {'rock': 1.7, 'terraces': 1.4, 'grass': 1.15}    # and beside an embankment
THIN = 2.                                  # a bed thinner than this is left out: the track stands on the table
ARCH, SUNK, PROUD = 5., 2.2, 2.             # width of the stone arch of a portal, in the ground and out of it
NONE, BED, AIR_, TUNNEL = range(4)


class Line:
    """Samples of one track in the frame of the hill."""

    def __init__(self, rail):
        from ..track import _path, family, plan_layout
        from ..track.path import frames, plan_length
        from .props.registry import vehicles
        t = self.track = rail.track
        self.fam, self.at = family(t.family), rail.at
        self.plan = plan_layout(self.fam, t.items, t.elevation)
        self.paths = [_path(self.fam, i.piece, i.path)[1] for i in t.items]
        self.deck, size = self.fam.deck_width / 2, vehicles()[t.family]
        self.high, self.half = size['height'], size['half']
        P, T, L, u, swing = [], [], [], [], []
        for k, (info, path) in enumerate(zip(self.plan['pieces'], self.paths)):
            long = 2 * math.pi * path.loop_radius if path.loop else plan_length(path)
            n = max(8, math.ceil(long / STEP)) + 1
            x, y, z, yaw = info['start']
            fr = frames(path, n)[1 if k else 0:]
            for f in fr:
                P.append(self.world(*_turn(f.p[0], f.p[1], yaw, x, y), z + f.p[2]))
                T.append(_turn(f.t[0], f.t[1], yaw + self.at[3]))
                L.append((f.l[2], f.u[2]))
            u += list(k + np.linspace(0, 1, n)[1 if k else 0:])
            swing += [min(12., LONG[t.family] ** 2 * math.radians(abs(path.turn)) / (8 * max(long, 1)))] * len(fr)
        P, T, L = np.array(P), np.array(T), np.array(L)
        n = np.linalg.norm(T, axis=1)
        self.P, self.u, self.level = P[:, :2], np.array(u), n > .5
        self.T = T / np.maximum(n, 1e-6)[:, None]
        self.n = np.column_stack([-self.T[:, 1], self.T[:, 0]])
        # lowest edge of the leaning deck; on slopes the triangles of the ground stay a little under it
        self.z = P[:, 2] - np.abs(L[:, 0]) * self.deck - np.where(n < .9999, .45, 0.)
        self.w = self.half + AIR + np.array(swing)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.P, axis=0), axis=1))])
        self.kind = np.full(len(P), NONE)

    def world(self, x, y, z=0.):
        X, Y = _turn(x, y, self.at[3], *self.at[:2])
        return X, Y, z + self.at[2]

    def at_side(self, k):
        return self.P + self.n * np.asarray(k)[..., None]

    def section(self, vault='pointed'):
        near = self.kind == TUNNEL
        return Section.around(float((self.w[near] if near.any() else self.w).max()) - AIR, self.high, vault)

    def runs(self, kind):
        """(first, last) sample of each stretch of this kind."""
        on = np.concatenate([[False], self.kind == kind, [False]]).astype(int)
        d = np.diff(on)
        return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1))

    def swap_short(self, kind, least, other, touching=None):
        for a, b in self.runs(kind):
            ends = [self.kind[i] for i in (a - 1, b + 1) if 0 <= i < len(self.kind)]
            if self.s[b] - self.s[a] < least and (touching is None or ends == [touching, touching]):
                self.kind[a:b + 1] = other


def _turn(x, y, deg, dx=0., dy=0.):
    a = math.radians(deg)
    return dx + x * math.cos(a) - y * math.sin(a), dy + x * math.sin(a) + y * math.cos(a)


class Rails:
    def __init__(self, rails, rule):
        self.lines, self.rule = [Line(r) for r in rails], rule
        self.ready = False

    # -- what happens where ---------------------------------------------------
    def fit(self, T):
        """Decide every stretch from the ground without tracks."""
        self.T, h = T, T.h
        self.cs, self.fs, self.seed = CUT[h.surface], FILL[h.surface], h.seed
        self.wall = 3.5 + 2 * h.roughness * (h.surface == 'rock')
        ground = lambda P: np.where(T.inside(P) > 0, T.height(P), 0.)
        for l in self.lines:
            l.inside = T.inside(l.P)
            l.ground = ground(l.P)
            l.kind = np.where(l.inside < -l.w - 60, NONE, np.where((l.inside > 0) & l.level & (l.z - l.ground <= self.rule.fill), BED, AIR_))
            if T.cave:                                               # inside a cave the passage is already free
                s, u = T.cave.frame(*l.P.T)
                l.kind[(np.abs(u) < T.cave.sec.a) & (s > -T.cave.yard - 5) & (s < T.cave.length + (T.cave.yard + 5) * T.cave.c.through) & (l.z < T.cave.floor + T.cave.sec.H * .6)] = NONE
        self._crossings()
        for l in self.lines:
            l.swap_short(AIR_, 34, BED, touching=BED)
            l.swap_short(BED, 14, AIR_, touching=AIR_)
        if self.rule.tunnel:
            for l in self.lines:
                l.kind[(l.kind == BED) & self._roofed(l, ground)] = TUNNEL
                self._tidy(l)
            for _ in range(5):                                       # a cutting beside it may take away the roof
                again = False
                for l in self.lines:
                    bad = (l.kind == TUNNEL) & ~self._roofed(l, lambda P: self.shape(P, ground(P)))
                    if bad.any():
                        l.kind[bad] = BED
                        self._tidy(l)
                        again = True
                if not again:
                    break
            else:
                for l in self.lines:
                    l.kind[l.kind == TUNNEL] = BED
        self.ready = True

    @staticmethod
    def _tidy(l):
        l.swap_short(TUNNEL, max(24., .6 * l.half), BED)

    def _roofed(self, l, ground):
        sec = Section.around(float(l.w.max()) - AIR, l.high, 'pointed')
        ok = l.inside > sec.a
        for k in (-1, -.5, 0, .5, 1):
            ok &= ground(l.at_side(np.full(len(l.P), k * sec.a))) >= l.z + float(sec.top(k * sec.a)) + self.wall
        for k in (-1, 1):
            ok &= ground(l.at_side(np.full(len(l.P), k * (sec.a + self.wall)))) >= l.z + .7 * sec.spring
        return ok

    def _roof(self, l):
        return Section.around(float(l.w.max()) - AIR, l.high, 'pointed').H + self.wall + 3

    def _crossings(self):
        """No embankment over another stretch that passes below."""
        from scipy.spatial import cKDTree
        for l in self.lines:
            up = np.nonzero((l.kind == BED) & (l.z > l.ground + 1))[0]
            for m in self.lines:
                low = np.nonzero(m.kind != NONE)[0]
                if not len(up) or not len(low):
                    continue
                for i, near in zip(up, cKDTree(m.P[low]).query_ball_point(l.P[up], float(l.w.max() + m.w.max()) + 40)):
                    j = low[near]
                    far = m.z[j] < l.z[i] - 8
                    if m is l:
                        far &= np.abs(l.s[j] - l.s[i]) > 3 * l.w[i]
                    j = j[far]
                    if len(j) and (np.linalg.norm(m.P[j] - l.P[i], axis=1) < l.w[i] + m.w[j] + (l.z[i] - m.z[j]) / self.fs).any():
                        l.kind[i] = AIR_

    # -- shape of the ground ----------------------------------------------------
    def shape(self, P, z):
        """Ground ``z`` at ``P`` brought to the tracks: first the embankments, then the cuttings."""
        P, z = np.asarray(P, float), np.array(z, float)
        low, high = np.full(len(P), -np.inf), np.full(len(P), np.inf)
        rough = 1 + (.3 if self.T.h.surface == 'rock' else .12) * N.fbm(P[:, 0] / 11, P[:, 1] / 11, self.seed + 71)
        for l in self.lines:
            for part in range(0, len(P), 3000):
                here = slice(part, part + 3000)
                self._shape(l, P[here], rough[here], low[here], high[here])
        return np.minimum(np.maximum(z, low), high)

    def _shape(self, l, P, rough, low, high):
        lo, hi, reach = P.min(axis=0), P.max(axis=0), l.w.max() + 220
        use = np.nonzero(np.maximum(lo - l.P, l.P - hi).max(axis=1) < reach)[0]            # a long track is mostly elsewhere
        if not len(use) or (l.kind[use] == NONE).all():
            return
        near, kind = l.P[use], l.kind[use]
        D = np.hypot(P[:, :1] - near[:, 0], P[:, 1:] - near[:, 1])
        far = np.full((len(P), 1), np.inf)
        for a, b in self._changes(l):                                # the slope leans back over a portal, like a real one
            if TUNNEL in (l.kind[a], l.kind[b]):
                top, off = self._roof(l) + .5 * (l.z[a] + l.z[b]), np.hypot(*(P - (l.P[a] + l.P[b]) / 2).T)
                np.minimum(high, top + np.maximum(off - l.w[a], 0) * self.cs * rough, out=high)
        best = (D <= np.hstack([far, D[:, :-1]])) & (D < np.hstack([D[:, 1:], far])) & np.isin(kind, (BED, AIR_))
        n, j = np.nonzero(best)
        if not len(n):
            return
        dist, j = D[n, j], use[j]
        v = P[n] - l.P[j]
        along = np.clip((v * l.T[j]).sum(axis=1), -STEP, STEP)
        slope = np.gradient(l.z, np.maximum(l.s, np.arange(len(l.s)) * 1e-6))[j]
        end = (j == 0) | (j == len(l.P) - 1)
        level = l.z[j] + np.where(end, 0., along * np.clip(slope, -1, 1))
        over = np.maximum(np.where(end, dist, np.abs((v * l.n[j]).sum(axis=1)) + np.maximum(np.abs((v * l.T[j]).sum(axis=1)) - STEP, 0)) - l.w[j], 0) * rough[n]
        air = l.kind[j] == AIR_
        np.minimum.at(high, n, level - 1.5 * air + over * self.cs)
        k = ~air
        np.maximum.at(low, n[k], level[k] - over[k] * self.fs)

    def touched(self, P, z):
        return np.abs(self.shape(P, z) - z) > 1e-6

    def near(self, P, room=0.):
        """True close to a track, a tunnel or the hole of a support."""
        P, out = np.asarray(P, float), np.zeros(len(P), bool)
        for l in self.lines:
            use = l.kind != NONE
            if use.any():
                from scipy.spatial import cKDTree
                d, i = cKDTree(l.P[use]).query(P)
                out |= d < l.w[use][i] + room + (self.wall + 2) * (l.kind[use][i] == TUNNEL)
        for x, y, _, r, *_ in self.feet():
            out |= np.hypot(P[:, 0] - x, P[:, 1] - y) < r + room
        return out

    def on_bed(self, P, room=0.):
        from scipy.spatial import cKDTree
        out = np.zeros(len(P), bool)
        for l in self.lines:
            use = (l.kind == BED) | (l.kind == AIR_)
            if use.any():
                d, i = cKDTree(l.P[use]).query(P)
                out |= d < l.w[use][i] + room
        return out

    def mesh_lines(self, step):
        """Points the ground must have: edges and middle of the beds, both sides of every portal and abutment."""
        out = []
        for l in self.lines:
            k = max(1, round(step / STEP))
            for q in (-1, 1, 0):
                out.append(l.at_side(q * l.w)[l.kind == BED][::k])
            for a, b in self._changes(l):
                deep = self._roof(l) / self.cs if TUNNEL in (l.kind[a], l.kind[b]) else self.rule.fill / self.fs
                us = np.arange(0, l.w[a] + min(deep, 60) + 4, step)
                m, t, n = (l.P[a] + l.P[b]) / 2, l.T[a], l.n[a]
                for d in (-.5, .5):
                    out.append(m + d * t + np.concatenate([-us[:0:-1], us])[:, None] * n)
        return np.vstack(out) if out else np.empty((0, 2))

    @staticmethod
    def _changes(l):
        i = np.nonzero(np.diff(l.kind))[0]
        return [(k, k + 1) for k in i if NONE not in (l.kind[k], l.kind[k + 1])]

    # -- supports -------------------------------------------------------------------
    def rests(self, l):
        """Stretches of the track that lie on the ground, in pieces: 1.5 = half way along the second one."""
        surface = self.T.surface()
        flat = np.min([surface(l.at_side(np.full(len(l.P), k * l.deck * .7))) for k in (-1, 0, 1)], axis=0)
        on = ((l.kind == BED) & (flat > l.z - 1.) | (l.kind == TUNNEL)) & (l.z >= THIN)
        out, d = [], np.diff(np.concatenate([[0], on.astype(int), [0]]))
        for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1):
            if l.s[b] - l.s[a] < 12:
                continue
            room = self._spec(l).cradle_length / 2 + 2              # a support right beside it would hit the ground
            a, b = np.searchsorted(l.s, l.s[a] - room), min(np.searchsorted(l.s, l.s[b] + room), len(l.s) - 1)
            if out and a <= out[-1][1]:
                out[-1][1] = b
            else:
                out.append([a, b])
        return [(round(float(l.u[a]), 2), round(float(l.u[b]), 2)) for a, b in out]

    @staticmethod
    def _spec(l):
        return l.fam.support_spec()

    def feet(self):
        """(x, y, turn, radius, base, deck, line) of the supports that stand inside the outline."""
        if not self.ready or not hasattr(self.T, 'z'):
            return []
        if hasattr(self, '_feet'):
            return self._feet
        from ..track import resting, support_spots
        self._feet, out = [], []
        for l in self.lines:
            r = self._spec(l).foot * .71 + 1.5
            stay = self.rests(l)
            for u, x, y, z, yaw in support_spots(l.fam, l.track, l.plan, l.paths) if l.track.supports else []:
                if resting(u, stay, l.plan['closed'], len(l.paths)):
                    continue
                X, Y, Z = l.world(x, y, z)
                if self.T.inside(np.array([[X, Y]]))[0] > -r:
                    out.append((X, Y, yaw + l.at[3], r, l.at[2] + l.track.support_base, Z, l))
        self._feet = out
        return out

    # -- solids -----------------------------------------------------------------------
    def tools(self):
        """(places of the stone arches, what to take away as closed solids)."""
        if hasattr(self, '_tools'):
            return self._tools
        add, take = [], []
        for i, l in enumerate(self.lines):
            sec = l.section()
            for a, b in l.runs(TUNNEL):
                g = N.rng(self.seed, 'rail', i, int(a))
                rough = .9 * self.T.h.roughness if self.T.h.surface == 'rock' else 0.
                ks = np.unique(np.round(np.linspace(a, b, max(3, math.ceil((l.s[b] - l.s[a]) / 7) + 1))).astype(int))
                # some samples more at each end: the face of the portal leans out a little
                first, last = [k for k in range(a - 6, a, 2) if k >= 0], [k for k in range(b + 2, b + 7, 2) if k < len(l.P)]
                s = [(l.P[k], l.n[k], l.z[k]) for k in (*first, *ks, *last)]
                take.append(ring_solid([_ring(p, n, z, sec, rough, g) for p, n, z in s]))
                if self.rule.portal and self.T.h.surface != 'rock':      # room for a stone arch at each mouth
                    for k, out in ((a, -1), (b, 1)):
                        edge, z = l.P[k] + out * l.T[k] * STEP / 2, l.z[k] if l.z[k] >= THIN else 0.
                        big = sec.scaled(sec.a + ARCH + .3)
                        two = [edge + out * l.T[k] * d for d in (-SUNK, PROUD + 2)]
                        take.append(ring_solid([_ring(p, l.n[k], l.z[k], big, 0., g, z if z else -1.) for p in (two if out > 0 else two[::-1])]))
                        add.append((edge - out * l.T[k] * (SUNK - .1), math.degrees(math.atan2(*(out * l.T[k])[::-1])) - 90, z, l.z[k] - z, sec))
        take += self._slots() + self._wells()
        self._tools = add, take
        return self._tools

    def _slots(self):
        """Where the track is on the table the hill opens completely."""
        import cadquery as cq
        import shapely
        area = []
        for l in self.lines:
            on = np.isin(l.kind, (BED, AIR_)) & (l.z < THIN) & (l.inside > -l.w - 6)
            d = np.diff(np.concatenate([[0], on.astype(int), [0]]))
            for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                if b - a > 1:
                    w = float(l.w[a:b].max())
                    area.append(shapely.LineString(l.P[a:b]).buffer(w - .05, cap_style='flat'))
        out = []
        for q in getattr(shapely.union_all(area).simplify(.15), 'geoms', None) or ([shapely.union_all(area).simplify(.15)] if area else []):
            if q.geom_type != 'Polygon' or q.is_empty:
                continue
            wire = lambda r: cq.Wire.makePolygon([cq.Vector(x, y, -1) for x, y in list(r.coords)[:-1]], close=True)
            out.append(cq.Solid.extrudeLinear(wire(q.exterior), [wire(r) for r in q.interiors], cq.Vector(0, 0, 1 + THIN + .6)))
        return out

    def _wells(self):
        """Room for each support: its foot under the hill, its column through it."""
        from ..track.supports import _leg_size, _legs
        out, top = [], float(self.T.z.max()) + 40
        for X, Y, turn, _, base, deck, l in self.feet():
            sp = self._spec(l)
            f, c = sp.foot / 2 + 1.2, _leg_size(sp) / 2
            hx, hy = c + 1.2, max(abs(y) for _, y in _legs(sp)) + c + 1.2

            def ring(x, y, z):
                return [(*_turn(a, b, turn, X, Y), z) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
            low = min(base, 0.) - 1
            if deck - base < 2 * sp.step + 2:                          # one short piece: it comes down from above
                out.append(ring_solid([ring(f, f, low), ring(f, f, top)]))
                continue
            z = base + sp.foot_thickness + 1
            peak = z + max(f - hx, f - hy, 1.)
            out.append(ring_solid([ring(f, f, low), ring(f, f, z), ring(hx, hy, max(peak, base + sp.foot_height * .5 + 3)), ring(hx, hy, top)]))
            head = deck - sp.head_height - 1.5
            if head < top:
                out.append(ring_solid([ring(sp.cradle_length / 2 + 1.5, sp.cradle_width / 2 + sp.lip_thickness + 2, k) for k in (head, top)]))
        return out

    def map(self, line):
        return [dict(line=line(l.P[a:b + 1][::4]), width=round(2 * l.deck, 1), tunnel=k == TUNNEL)
                for l in self.lines for k in (BED, AIR_, TUNNEL) for a, b in l.runs(k) if b - a > 4 and (l.inside[a:b + 1] > -20).any()]

    # -- words ------------------------------------------------------------------------
    def notes(self):
        out = []
        for l in self.lines:
            on = l.inside > 0
            long = lambda m: float(np.diff(l.s, append=l.s[-1])[m & on].sum())
            cut, fill = (l.kind == BED) & (l.z < l.ground - 2), (l.kind == BED) & (l.z > l.ground + 2)
            said = [f'{long(m):.0f} mm {t}' for m, t in ((l.kind == TUNNEL, 'in galleria'), (cut, 'in trincea'), (fill, 'su un terrapieno')) if long(m) > 5]
            if said:
                out.append(f'{_name(l)}: il terreno si è adattato, {", ".join(said)}.')
        if self.feet():
            out.append(f'{len(self.feet())} sostegni della pista passano nel terreno: i piedi stanno sotto, in una sede.')
        return out


def arch(sec, lift):
    """Stone arch of a portal: stands on z = 0, its back on y = 0; ``lift`` = height of the passage over its feet."""
    import cadquery as cq
    from .solids import fuse

    def line(q):
        half = [(u, h + lift * (h > 0)) for u, h in q.points()] + [(0., q.H + lift)]
        return np.array(half + [(-u, h) for u, h in half[-2::-1]])

    def cut_up(P, n):
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        t = np.linspace(0, L[-1], n + 1)
        return np.column_stack([np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1])])

    def slab(P, deep):
        wire = cq.Wire.makePolygon([cq.Vector(u, 0, h) for u, h in P], close=True)
        return cq.Solid.extrudeLinear(wire, [], cq.Vector(0, deep, 0))
    inner, outer = line(sec), line(sec.scaled(sec.a + ARCH))
    n = 2 * max(5, round(sec.H / 11)) + 1
    I, O = cut_up(inner, n), cut_up(outer, n)
    I[[0, -1], 1] = O[[0, -1], 1] = 0.
    ring = slab(np.vstack([outer, inner[::-1]]), SUNK + PROUD - .7)
    return fuse(ring, [slab([I[i] * .96 + O[i] * .04, O[i] * .96 + I[i] * .04, O[i + 1] * .96 + I[i + 1] * .04, I[i + 1] * .96 + O[i + 1] * .04], SUNK + PROUD) for i in range(0, n, 2)], 'arco della galleria')


def _name(l):
    return {'train': 'Trenino', 'car': 'Macchinine', 'coaster': 'Montagne russe', 'waterslide': 'Scivolo d’acqua', 'aquatic': 'Percorso acquatico'}[l.track.family]


def _ring(p, n, z, sec, rough, g, low=None):
    half = sec.points() + [(0., sec.H)]
    out = []
    for u, h in half + [(-u, h) for u, h in half[-2::-1]]:
        if rough:
            d = rough * g.random()
            u, h = u + math.copysign(d, u) * (abs(u) > 1e-9), h + d * (h > sec.spring)
        foot = h < 1e-9
        out.append((p[0] + u * n[0], p[1] + u * n[1], (low if low is not None else z if z >= THIN else -1.) if foot else z + h))
    return out


# ------------------------------------------------------------------ loose rocks
def carve(parts, rails, rule):
    """Themed rocks dug out around the tracks: a vault where they are taller than the vehicles, else an open passage."""
    from .solids import cut, part
    out, lines = [], [Line(r) for r in rails]
    for p in parts:
        s, at, turn = p['_shape'], p['position'], [math.degrees(a) for a in p['rotation']]
        b, tools = s.BoundingBox(), []
        reach = max(abs(v) for v in (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax)) * 1.8
        for l in lines:
            sec = l.section()
            on = np.hypot(*(l.P - at[:2]).T) < reach + 2 * l.w
            on &= l.z < at[2] + reach
            d = np.diff(np.concatenate([[0], on.astype(int), [0]]))
            for i, j in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                if j - i < 4:
                    continue
                ks = np.unique(np.round(np.linspace(i, j - 1, max(3, (j - i) // 3))).astype(int))
                vault = rule.tunnel and at[2] + b.zmax > l.z[ks].max() + sec.H + 3
                tools.append(ring_solid([_ring(l.P[k], l.n[k], l.z[k], sec, 0., None) if vault else _open(l, k, at[2] + reach) for k in ks]))
        if not tools:
            out.append(p)
            continue
        tools = [_back(q, at, turn) for q in tools]                     # in the frame of the part
        before, got = s.Volume(), cut(s, tools, 'passaggio dei binari')
        if before - got.Volume() < 1:
            out.append(p)
            continue
        keep = [q for q in sorted(got.Solids(), key=lambda q: -q.Volume()) if q.Volume() > max(80., .01 * before)]
        for i, q in enumerate(keep):
            n = part(p['name'] + (f' · parte {i + 1}' if len(keep) > 1 else ''), q, p['color'], p['mechanical_role'], at, p.get('print_frame'))
            n['rotation'] = list(p['rotation'])
            n['assembly_pose']['rotation'] = list(p['rotation'])
            out.append(n)
    if not out:
        raise ValueError('La pista passa dove c’è tutta la roccia: spostala o falla più grande.')
    return out


def _open(l, k, top):
    low, w = l.z[k] if l.z[k] >= THIN else -1., l.w[k]
    top = max(top, l.z[k] + 10)
    right = [(w, low), (w, l.z[k] + 5), (w + (top - l.z[k] - 5) / 3.5, top)]
    return [(l.P[k][0] + u * l.n[k][0], l.P[k][1] + u * l.n[k][1], h) for u, h in right + [(-u, h) for u, h in right[::-1]]]


def _back(shape, at, turn):
    s = shape.translate((-at[0], -at[1], -at[2]))
    for axis, a in zip(((0, 0, 1), (0, 1, 0), (1, 0, 0)), turn[::-1]):
        s = s.rotate((0, 0, 0), axis, -a) if a else s
    return s


# ------------------------------------------------------------------ the track follows the ground
MOVES = {'Rettilinei', 'Curve', 'Salite e discese', 'Discese'}      # groups whose pieces may change slope


def follow(track, at, grounds):
    """The same track with the joints at the height of the ground. ``grounds``: functions (P in the scene) -> (height, inside)."""
    from ..track import _path, family, plan_layout
    from ..track.heights import apply_heights, joint_heights, max_grade, rising_curves
    from ..track.path import plan_length
    fam = family(track.family)
    if fam.id == 'aquatic':
        raise ValueError('Il percorso acquatico non può cambiare pendenza da solo: scegli «Si adatta il terreno».')
    step, base, items = fam.height_step, track.support_base, track.items
    old = joint_heights(fam, items, track.elevation)
    if any(abs(z / step - round(z / step)) > 1e-6 for z in old):
        raise ValueError('Questa pista ha quote fuori dai livelli del suo kit: scegli «Si adatta il terreno».')
    plan = plan_layout(fam, items, track.elevation)
    n, L = len(items), 1 + int(max(max(old), 300) // step) + 4

    def under(P):
        """Height of the ground over the table of the track; nan outside."""
        best = np.full(len(P), np.nan)
        Q = np.array([_turn(x, y, at[3], at[0], at[1]) for x, y in P])
        for g in grounds:
            z, inside = g(Q)
            best = np.where(inside > 0, np.fmax(best, z - at[2]), best)
        return best
    joints = [p['start'][:2] for p in plan['pieces']] + [plan['pieces'][-1]['end'][:2]]
    here, half = under(np.array(joints)), []
    for p in plan['pieces']:
        half.append(under(np.array(p['points'])[8:25, :2]))
    if np.isnan(here).all() and all(np.isnan(h).all() for h in half):
        return track
    rises = []
    for k, it in enumerate(items):
        piece, path = _path(fam, it.piece, it.path)
        now = round((old[k + 1] - old[k]) / step)
        most = int(max_grade(fam) * plan_length(path) / step + 1e-9) if piece.group in MOVES and not path.loop and not (path.turn and not rising_curves(fam)) else 0
        on = not (np.isnan(here[k]) and np.isnan(here[k + 1]) and np.isnan(half[k]).all())
        free = piece.group in MOVES and not path.loop
        rises.append(sorted({now} | set(range(-most, most + 1)) if free and (on or most) else {now}))
    z = np.arange(L) * step
    cost = np.empty((n + 1, L))
    for j in range(n + 1):
        cost[j] = 3 * np.abs(z - old[j]) if np.isnan(here[j]) else np.abs(z - max(here[j], base)) + 1e-3 * np.abs(z - old[j])
        cost[j][z < base - 1e-6] = 1e9
    mid = [np.zeros(1) if np.isnan(h).all() else h[~np.isnan(h)] for h in half]
    has = [not np.isnan(h).all() for h in half]

    def best(first=None):
        C = cost[0].copy()
        if first is not None:
            C[np.arange(L) != first] = 1e9
        back = []
        for k in range(n):
            new, src = np.full(L, 1e9), np.zeros(L, int)
            for r in rises[k]:
                a = np.arange(max(0, -r), min(L, L - r))
                extra = np.abs((z[a] + z[a + r]) / 2 - mid[k].mean()) if has[k] else 0.
                c = C[a] + cost[k + 1][a + r] + extra + 1e-2 * abs(r)
                win = c < new[a + r] - 1e-9
                new[(a + r)[win]], src[(a + r)[win]] = c[win], a[win]
            C = new
            back.append(src)
        last = int(np.argmin(C)) if first is None else first
        path = [last]
        for src in back[::-1]:
            path.append(int(src[path[-1]]))
        return C[last], path[::-1]
    found = min((best(i) for i in range(L) if z[i] >= base - 1e-6), key=lambda q: q[0]) if plan['closed'] else best()
    if found[0] >= 1e9:
        raise ValueError('Questa pista non riesce a seguire il terreno con le pendenze del suo kit: scegli «Si adatta il terreno».')
    target = [float(i * step) for i in found[1]]
    if all(abs(a - b) < 1e-6 for a, b in zip(target, old)):
        return track
    made, elevation, _ = apply_heights(fam, items, track.elevation, target, plan['closed'], base)
    return track.model_copy(update=dict(items=made, elevation=elevation))
