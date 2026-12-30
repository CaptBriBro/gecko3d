"""Caves and tunnels: free section, rock kept around it and the solid that is cut out of the hill.

Cave frame: ``s`` runs inwards from the mouth, ``u`` to the left of it, ``z`` up. Roughness only
makes the hollow larger, so the asked passage is always free.
"""
from __future__ import annotations

import math

import numpy as np

from . import noise as N
from .solids import ring_solid

# Largest half width (from the middle of the track) and height above the table of tracks and
# vehicles of each kit, mm: measured on the solids of cad/track (tests/test_scenery_caves.py
# measures them again). Straight track only: on curves the vehicles swing out.
VEHICLES = {
    'train': dict(half=21., height=72.4, label='Trenino'),
    'car': dict(half=45., height=52.6, label='Macchinine'),
    'coaster': dict(half=31., height=75.7, label='Montagne russe'),
    'waterslide': dict(half=28., height=47.3, label='Scivoli d’acqua'),
}
AIR = 2.                                    # least air around them, mm
STEEP = math.tan(math.radians(48))          # slope of a vault that prints without supports
SKIRT = 2.2                                 # steepest side of the rock heaped over a cave


class Section:
    """Free section: vertical walls, then a vault up to the height."""

    def __init__(self, a, height, vault):
        self.a, self.vault = a, vault
        self.cap = min(4., .22 * a)          # half of the flat strip at the top of a pointed vault: a short bridge
        rise = (a - self.cap) * STEEP if vault == 'pointed' else a
        self.spring = max(height - rise, (.12 if vault == 'pointed' else .3) * height)
        self.H = height
        self.angle = math.degrees(math.atan2(self.H - self.spring, a - self.cap)) if vault == 'pointed' else 0.

    @classmethod
    def around(cls, half, height, vault):
        """Smallest section with ``half`` x ``height`` completely free."""
        a, h = half + AIR + 2, height + AIR
        c = half + AIR
        if vault == 'pointed':
            spring = h - (a - c) * STEEP
            return cls(a, spring + (a - min(4., .22 * a)) * STEEP, vault)
        spring = h - a * math.sqrt(1 - (c / a) ** 2)
        return cls(a, spring + a, vault)

    def scaled(self, a):
        """Same walls, other width: the vault keeps its slope."""
        s = Section.__new__(Section)
        s.a, s.vault, s.spring = a, self.vault, self.spring
        s.cap = min(self.cap, .22 * a)
        if self.vault == 'pointed':
            k = (self.H - self.spring) / (self.a - self.cap)
            s.H = self.spring + (a - s.cap) * k
        else:
            s.H = self.spring + (self.H - self.spring) * a / self.a
        s.angle = self.angle
        return s

    def top(self, u):
        """Height of the vault at ``u``; under the spring outside the walls."""
        u = np.abs(u)
        if self.vault == 'pointed':
            k = (self.H - self.spring) / (self.a - self.cap)
            return np.minimum(self.H, self.spring + (self.a - u) * k)
        q = np.clip(1 - (u / self.a) ** 2, 0, 1)
        return np.where(u <= self.a, self.spring + (self.H - self.spring) * np.sqrt(q), self.spring - (u - self.a) * 1.5)

    def points(self):
        """Right half from the foot of the wall to the top, as (u, z)."""
        w = [(self.a, self.spring * k) for k in (0., .34, .68, 1.)]
        if self.vault == 'pointed':
            r = [(self.a + (self.cap - self.a) * k, self.spring + (self.H - self.spring) * k) for k in (.3, .65, 1.)]
        else:
            r = [(self.a * math.cos(t), self.spring + (self.H - self.spring) * math.sin(t)) for t in (.35, .72, 1.1, 1.4)]
        return w + r


class CaveShape:
    def __init__(self, c, seed):
        self.c, self.seed = c, seed
        if c.fits_for != 'none':
            v = VEHICLES[c.fits_for]
            self.sec = Section.around(v['half'], v['height'], c.vault)
        else:
            self.sec = Section(c.width / 2, c.height, c.vault)
        self.floor = c.floor
        self.A = max(c.chamber / 2, 0.)
        if self.A and self.A <= self.sec.a + 1:
            raise ValueError(f'La camera interna deve essere più larga dell’ingresso (oltre {2 * self.sec.a + 2:.0f} mm), oppure 0.')
        self.rough = 0. if c.smooth else c.rockiness * min(2.6, .09 * self.sec.a + .3)
        self.W = c.wall + self.rough
        self.length = c.depth
        if not c.through:
            need = 2 * self.A + 6 if self.A else self.sec.a * 1.2
            if c.depth < need:
                raise ValueError(f'La grotta è troppo poco profonda per la sua larghezza: servono almeno {math.ceil(need)} mm.')

    # -- size of the rock it needs --------------------------------------
    @property
    def half_max(self):
        return max(self.sec.a, self.A)

    @property
    def height_max(self):
        return self.floor + (self.sec.scaled(self.A).H if self.A else self.sec.H)

    def cover_height(self):
        return self.height_max + 1.2 * self.W

    # -- position --------------------------------------------------------
    def place(self, reach, yard):
        """Put the mouth ``yard`` inside the outline; ``reach(angle, offset)`` = distance of the outline from the centre."""
        a = math.radians(self.c.angle)
        self.d = np.array([-math.cos(a), -math.sin(a)])                 # inwards
        self.l = np.array([-self.d[1], self.d[0]])
        front, back = reach(a, self.c.offset, self.l), reach(a + math.pi, self.c.offset, self.l)
        self.o = self.l * self.c.offset - self.d * (front - yard)
        self.yard = yard
        if self.c.through:
            self.length = front + back - 2 * yard
            if self.length < 8:
                raise ValueError('La collina è troppo stretta per una galleria passante: allargala.')
        elif self.c.depth > front + back - 2 * yard - self.W:
            raise ValueError(f'La grotta è più profonda della collina: al massimo {max(0, math.floor(front + back - 2 * yard - self.W))} mm, oppure falla passante.')

    def shell(self):
        """Outline of a rock that just holds the cave, which is placed inside it: mouth in front, centred."""
        import shapely
        yard, L, room = max(4., .09 * self.sec.a + 3), self.length, self.W + .3 * self.cover_height()
        self.d, self.l, self.o, self.yard = np.array([0., 1.]), np.array([-1., 0.]), np.array([0., 0.]), yard
        s = np.linspace(0, L, 60)
        a = self.half(s) + self.W + .3 * self.cover_height()
        side = np.column_stack([a, s])
        back = L + (yard if self.c.through else room)
        w = a[0] * .8
        P = np.vstack([side, side * [-1, 1], [(w, -yard), (-w, -yard)], [(a[-1] * .6, back), (-a[-1] * .6, back)]])
        hull = np.array(shapely.MultiPoint(P).convex_hull.buffer(6, quad_segs=6).buffer(-6).exterior.coords)[::-1]
        mid = (hull.min(axis=0) + hull.max(axis=0)) / 2
        self.o = -mid
        return hull - mid

    def frame(self, x, y):
        X, Y = x - self.o[0], y - self.o[1]
        return X * self.d[0] + Y * self.d[1], X * self.l[0] + Y * self.l[1]

    def world(self, s, u):
        return self.o[0] + s * self.d[0] + u * self.l[0], self.o[1] + s * self.d[1] + u * self.l[1]

    def half(self, s):
        """Half width of the free section along the cave (nan = solid rock)."""
        s = np.asarray(s, float)
        a, L = self.sec.a, self.length
        sc = L / 2 if self.c.through else L - (self.A or a)
        out = np.where(s <= (L if self.c.through else sc), a, 0.)
        r = self.A or a
        if self.A or not self.c.through:
            out = np.maximum(out, r * np.sqrt(np.clip(1 - ((s - sc) / r) ** 2, 0, 1)))
        return out

    def centre(self):
        return self.length / 2 if self.c.through else self.length - (self.A or self.sec.a)

    # -- what the ground does --------------------------------------------
    def cover(self, x, y, seed=None):
        """Least height of the ground so that ``wall`` of rock stays over and beside the cave."""
        s, u = self.frame(x, y)
        L, W = self.length, self.W
        q = np.clip(s, 0, L)
        a = np.maximum.reduce([self.half(np.clip(q + k * W, 0, L)) for k in (-1, -.6, -.3, 0, .3, .6, 1)])
        a = np.maximum(a, .35 * self.sec.a)
        H = self.sec.H - self.sec.spring
        k = H / (self.sec.a - self.sec.cap) if self.sec.vault == 'pointed' else H / self.sec.a * 1.05
        au = np.abs(u)
        ridge = self.sec.spring + np.maximum(a - self.sec.cap * (self.sec.vault == 'pointed'), 0) * k
        roof = self.sec.spring + np.minimum((a - au) * k if self.sec.vault == 'pointed' else H * np.sqrt(np.clip(1.0 - (au / np.maximum(a + W, 1)) ** 2, 0, 1)) * a / self.sec.a * 1.12, ridge - self.sec.spring)
        z = np.where(au <= a + W, np.minimum(roof + W * math.hypot(1, k), ridge + 1.2 * W), 0)
        edge = self.sec.spring + W * (math.hypot(1, k) - k) if self.sec.vault == 'pointed' else self.sec.spring + .5 * W
        z = np.where(au <= a + W, np.maximum(z, edge), edge - (au - a - W) * SKIRT)
        # a mound around it, not a roof: rounded, uneven, always at least as thick
        if seed is not None:
            top = ridge + 1.2 * W
            foot = a + W + top / 1.25
            z = np.maximum(z, 1.04 * top * np.clip(1 - np.clip(au / foot, 0, 1) ** 2.3, 0, 1) ** .8)
            z = z + (1 + N.fbm(x / 21, y / 21, seed + 47)) * .045 * top * (z > 0)
        out = np.maximum(-s, s - L)                                     # beyond the ends
        z = z - np.maximum(out - (0 if self.c.through else W), 0) * SKIRT
        z = np.where(s < -.01, -1e3, z)
        if self.c.through:
            z = np.where(s > L + .01, -1e3, z)
        return self.floor + z

    def yard_top(self, x, y):
        """Highest ground in front of the mouths: a small open place, with sloping sides."""
        s, u = self.frame(x, y)
        level = max(self.floor - .3, .8)
        z = level + np.maximum(np.abs(u) - self.sec.a - 1.5, 0) * 1.3
        front = s < -.01 if not self.c.through else (s < -.01) | (s > self.length + .01)
        return np.where(front, z, np.inf)

    def near(self, x, y, room=0.):
        """True where the cave, its rock or its yard are."""
        s, u = self.frame(x, y)
        end = self.length + (400 if self.c.through else self.W)
        return (np.abs(u) < np.where(s < 0, self.sec.a, self.half_max) + self.W + room) & (s < end + room)

    def mouth_lines(self, step):
        """Two rows of ground points per mouth, at the foot and at the top of its rock face."""
        w = self.sec.a + self.W + 3
        us = np.arange(-w, w + step / 2, step)
        rows = []
        for k, s0 in enumerate([0.] + ([self.length] if self.c.through else [])):
            for ds in (-.5, .5):
                s = s0 + ds
                rows.append(np.column_stack(self.world(s, us)))
        return np.vstack(rows)

    # -- the hollow -------------------------------------------------------
    def cutter(self, far):
        """Closed solid of the free space; ``far`` = how much it goes beyond the mouths."""
        g, L, a = N.rng(self.seed, 'cave'), self.length, self.sec.a
        step = max(3., min(7., a / 3.5)) if not self.c.smooth else max(3., a / 5)
        lead = far if self.floor <= 0 else 1.6
        s = [-lead] + list(np.linspace(0, L, max(5, int(round(L / step))) + 1))
        if self.c.through:
            s.append(L + lead)
        else:                                                           # rounded end: closer rings, then a small upright face
            r, sc = (self.A or a), self.centre()
            s = [v for v in s if v < sc + .05 * r]
            s += [sc + r * math.sin(t) for t in np.linspace(.25, 1.25, 6)]
        rings = []
        for i, si in enumerate(s):
            sec = self.sec.scaled(float(max(self.half(np.clip(si, 0, L)), .2 * a)))
            pts = sec.points()
            right = pts + [(0., sec.H)]
            left = [(-u, z) for u, z in pts[::-1]]
            low = -1. if self.floor <= 0 else self.floor
            ring = []
            for j, (u, z) in enumerate(right + left):
                foot = z < 1e-9
                if self.rough and not foot:
                    d = self.rough * g.random()
                    m = math.hypot(u, max(z - sec.spring, 0)) or 1.
                    u, z = u + d * u / m * (1 if abs(u) > 1e-9 else 0), z + d * max(z - sec.spring, 0) / m
                elif self.rough:
                    u += math.copysign(self.rough * g.random(), u)
                x, y = self.world(si, u)
                ring.append((x, y, low if foot else max(self.floor, 0) + z))
            rings.append(ring)
        return ring_solid(rings)

    def boulders(self):
        """Rough stones heaped around the mouths, outside the free passage."""
        g, out = N.rng(self.seed, 'boulders'), []
        size = max(2.4, min(self.W * 1.05, .2 * self.sec.a + 2))             # how far they reach around the passage
        half = self.sec.points() + [(0., self.sec.H)]
        line = np.array(half + [(-u, z) for u, z in half[-2::-1]])
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        side = np.diff(line, axis=0)
        side = np.column_stack([side[:, 1], -side[:, 0]]) / np.linalg.norm(side, axis=1)[:, None]
        nv = np.vstack([side[:1], side[:-1] + side[1:], side[-1:]])
        nv /= np.linalg.norm(nv, axis=1)[:, None]

        def at(t, k):
            u, z = (np.interp(t, L, line[:, i]) + k * np.interp(t, L, nv[:, i]) for i in (0, 1))
            return u, z
        for s0, inwards in [(0., 1)] + ([(self.length, -1)] if self.c.through else []):
            cuts, t = [0.], 0.
            while t < L[-1] - .7 * size:
                t += size * (.75 + .6 * g.random())
                cuts.append(min(t, L[-1]))
            cuts[-1] = L[-1]
            for t0, t1 in zip(cuts, cuts[1:]):
                near, deep, proud = .25 + self.rough, size * (.75 + .45 * g.random()), size * (.12 + .33 * g.random())
                q = []
                for f, k in ((.0, .3), (.0, .75), (.22, 1.), (.75, 1.), (1., .7), (1., .25), (.72, 0.), (.2, 0.)):
                    j = g.uniform(-.09, .09, 2)
                    q.append(at(t0 - .25 + (t1 - t0 + .5) * min(max(f + j[0] * (0 < f < 1), 0), 1), near + (deep - near) * min(max(k + j[1] * (k > 0), 0), 1)))
                q = np.array(q)
                if _signed(q) < 0:
                    q = q[::-1]
                c, rings = q.mean(axis=0), []
                for f, s in ((1., -size * .9), (1., proud * .45), (.86, proud * .85), (.55, proud)):
                    r = c + (q - c) * f
                    rings.append([(*self.world(s0 - inwards * s, u), max(self.floor + z, .4)) for u, z in r])
                if inwards < 0:
                    rings = rings[::-1]                                       # always along the axis
                out.append(ring_solid(rings[::-1]))
        return out

    def spikes(self):
        """Stalagmites and stalactites, rooted in floor and vault."""
        c, g = self.c, N.rng(self.seed, 'spikes')
        if not (c.stalagmites or c.stalactites):
            return []
        if c.stalagmites and self.floor < 1.2:
            raise ValueError('Per le stalagmiti la grotta ha bisogno di un pavimento di almeno 1,2 mm.')
        out, used = [], []
        for up, count in ((True, c.stalagmites), (False, c.stalactites)):
            for _ in range(count):
                for _ in range(60):
                    s = self.length * (.12 + .83 * g.random())
                    a = float(self.half(s))
                    u = (2 * g.random() - 1) * .8 * a
                    r = max(1.3, (.07 + .06 * g.random()) * self.sec.a)
                    if a > 2 * r and all(math.hypot(s - q[0], u - q[1]) > r + q[2] + 1 for q in used if q[3] == up):
                        break
                else:
                    continue
                used.append((s, u, r, up))
                sec = self.sec.scaled(a)
                roof = float(sec.top(u))
                h = (.25 + .3 * g.random()) * roof
                x, y = self.world(s, u)
                n, t = 7, g.random() * 6.28
                ring = lambda k, z: [(x + r * k * math.cos(t + 2 * math.pi * i / n), y + r * k * math.sin(t + 2 * math.pi * i / n), z) for i in range(n)]
                if up:
                    z = self.floor
                    out.append(ring_solid([ring(1.15, z - min(.8, .6 * z)), ring(1.15, z), ring(.6, z + .45 * h), ring(.18, z + h)]))
                else:
                    z = self.floor + roof
                    k = .55 + r * 1.1                               # deep enough to be rooted on a sloping vault
                    out.append(ring_solid([ring(.18, z - h), ring(.6, z - .45 * h), ring(1.05, z), ring(1.05, z + min(k, self.W - 1))]))
        return out


def _signed(q):
    r = np.roll(q, -1, axis=0)
    return float((q[:, 0] * r[:, 1] - r[:, 0] * q[:, 1]).sum())
