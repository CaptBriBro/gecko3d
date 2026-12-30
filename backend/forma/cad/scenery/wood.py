"""Trunk and branches grown from numbers: first the skeleton (instant, no solids), then its solid.

``Skeleton`` gives lines with a thickness, already of the asked size, and the places of the tufts:
the plan, the hole in the hill and the solid all read the same one. A tuft sits on an upright peg
at the end of its branch and never touches another tuft or branch.
"""
from __future__ import annotations

import math

import numpy as np

from . import noise as N
from .solids import _checked, ring_solid, single
from ...domain.scenery import Wood

STEEP = 47.                        # least slope of a branch printed without supports, degrees
MAX_BRANCHES = 60
MAX_TUFTS = 24
PEG_SIDES = 12
CROWN_AT_MOST = {'palm': .88}      # share of the height where the one crown may start (.75 for the others)
AIR = .5                           # between a tuft and whatever is near it

# natural wood of every kind, when only trunk and branches or tufts are asked
NATURAL_WOOD = {
    'broadleaf': dict(clear=.3, levels=3, forks=3, angle=36, length=.78),
    'conifer': dict(habit='leader', clear=.14, taper=.8, bend=0., twist=.05, levels=2, forks=5, angle=43, length=.5, lift=0., wild=.2),
    'cypress': dict(habit='leader', clear=.1, taper=.75, bend=0., twist=.1, levels=1, forks=4, angle=20, length=.6, lift=.6, wild=.25),
    'palm': dict(clear=.86, taper=.15, bend=.3, twist=0., levels=0, roots=.4),
    'bare': dict(clear=.28, levels=3, forks=3, angle=34, length=.75),
    'bush': dict(clear=.12, stems=5, roots=.3, levels=2, forks=2, angle=30, length=.8, wild=.5),
}


# fewer and wider branches when every one carries leaves
WITH_TUFTS = {
    'broadleaf': dict(levels=2, forks=4, angle=50, clear=.24, taper=.3, thin=.75, length=.7),
    'conifer': dict(levels=1, forks=4, angle=43, clear=.16),
    'bush': dict(levels=1, forks=2, stems=4),
}


def natural(kind, leaves='none'):
    return Wood(**{**NATURAL_WOOD[kind], **(WITH_TUFTS.get(kind, {}) if leaves == 'tufts' else {})})


def wood_of(t):
    return t.wood if t.custom else natural(t.kind, t.leaves)


def vary(w, r, amount):
    """The same kind of wood, a little different."""
    if not amount:
        return w
    k = lambda v, lo, hi, much=.45: float(np.clip(v * (1 + much * amount * (2 * r.random() - 1)), lo, hi))
    return w.model_copy(update=dict(
        clear=k(w.clear, .03, .9, .3), bend=min(1., k(w.bend, 0, 1) + .25 * amount * r.random()), twist=min(1., k(w.twist, 0, 1) + .2 * amount * r.random()),
        angle=k(w.angle, 10, 80, .3), length=k(w.length, .35, 1.2, .25), wild=min(1., w.wild + .25 * amount * r.random()),
        forks=int(np.clip(w.forks + (r.random() < .5 * amount) - (r.random() < .5 * amount), 2, 6))))


class Branch:
    """Points of the middle line, radius at each point, and the peg at its end (0 = plain tip)."""

    def __init__(self, pts, rad, level, last, parent):
        self.pts, self.rad, self.level, self.last, self.parent, self.peg = np.array(pts, float), np.array(rad, float), level, last, parent, None
        self.start = self.pts[0].copy()


class Tuft:
    def __init__(self, x, y, z, width, height, r):
        self.x, self.y, self.z, self.width, self.height, self.r = x, y, z, width, height, r
        self.peg = min(max(2.4, 2.4 * r), .55 * height)


class Skeleton:
    """``s``: sizes of the tree (r, foot, width). ``leaves``: what the wood has to carry."""

    def __init__(self, t, s, leaves):
        w = wood_of(t)
        self.t, self.s, self.leaves = t, s, leaves
        if leaves == 'one':                                        # the crown sits on the end of one trunk
            w = w.model_copy(update=dict(stems=1, habit='fork', clear=min(w.clear, CROWN_AT_MOST.get(t.kind, .75))))
        elif leaves == 'tufts':                                    # their pegs come from below
            w = w.model_copy(update=dict(printable=True))
        self.w = w
        self.g = N.rng(t.seed, 'wood')
        self.H, self.R = t.height, s.width / 2
        self.thin = max(.75, .0105 * t.height)
        self.branches, self.tufts, self.top_peg, self.full = [], [], None, False
        self.single = w.stems == 1
        self.most = MAX_BRANCHES if self.single else MAX_BRANCHES * 3 // 4      # trunks side by side cross more
        self.tall = self.single and leaves != 'one' and (w.habit == 'leader' or not w.levels)      # the trunk itself reaches the top
        self.z0 = w.clear * self.H
        self.stump = max(.05 * self.H, 1.2 * s.r)
        self.trunk_top = self.H if self.tall else self.z0 if self.single else self.stump
        self.end = max(self.thin, s.r * (1 - w.taper))
        self._middle()
        self.off = float(np.hypot(*self.axis(1.)[:2]))
        if leaves != 'one':
            self._grow()
            self._fit()

    # ------------------------------------------------------------ growth
    def _middle(self):
        """Middle of the trunk at share k of its length: leaning, then winding."""
        w, g = self.w, self.g
        turn, phase = g.random() * 6.28, g.random() * 6.28
        lean = (.42 if self.t.kind != 'palm' or self.leaves != 'one' else .2) * w.bend * self.trunk_top * self.single
        wind = min(.1 * self.trunk_top, 1.6 * self.s.r) * w.twist * self.single
        c, s = math.cos(turn), math.sin(turn)

        def at(k):
            wave, a = wind * min(1., 2.5 * k), phase + 5.2 * k
            return np.array([lean * c * k * k + wave * (math.cos(a) - math.cos(phase)), lean * s * k * k + wave * (math.sin(a) - math.sin(phase)), self.trunk_top * k])
        self.axis = at

    def trunk_r(self, k):
        return self.s.r * 1.08 + (self.end - self.s.r * 1.08) * k ** .8

    def _slope(self, v):
        v = v / np.linalg.norm(v)
        least = math.tan(math.radians(STEEP)) if self.w.printable else -1.2
        h = math.hypot(v[0], v[1])
        if v[2] < h * least:
            v = np.array([v[0], v[1], h * least])
            v = v / np.linalg.norm(v)
        return v

    def _grow(self):
        w, s = self.w, self.s
        self.queue = []                                            # one level at a time: the limit trims the ends, not one side
        if not self.single:
            self._stems()
        elif self.tall:
            if w.levels:
                self._around(self.axis, self.trunk_r, 0., self.H, self.R)
        else:
            self.queue.append((None, self.axis(1.), self.axis(1.) - self.axis(.8), .34 * (self.H - self.z0) + .06 * self.H, self.end, 1, w.forks))
        while self.queue:
            self._divide(*self.queue.pop(0))

    def _stems(self):
        """Several trunks from one stump."""
        w, g, s, n = self.w, self.g, self.s, self.w.stems
        a0, r, up = g.random() * 6.28, max(self.thin * 1.25, 1.2 * s.r / math.sqrt(n)), np.array([0, 0, 1.])
        long = self.H if w.habit == 'leader' or not w.levels else max(self.z0, .1 * self.H)
        for i in range(n):
            a = a0 + 2 * math.pi * i / n + g.normal(0, .12)
            side = np.array([math.cos(a), math.sin(a), 0.])
            tilt = math.radians((12 + 1.6 * n + 14 * w.bend) * (.75 + .5 * g.random()))
            p = up * self.stump * .5 + side * max(0., min(s.r * .5, s.foot - r))
            l = long * (.8 + .3 * g.random())
            b = self._branch(p, self._slope(up * math.cos(tilt) + side * math.sin(tilt)), l, r, max(self.thin, r * (1 - w.taper * .7)), 0, not w.levels, 5)
            if w.habit == 'leader' and w.levels:
                self._around(lambda k: _along(b.pts, k), lambda k: r + (b.rad[-1] - r) * k, b.pts[0][2], l, self.R * .5)
                b.last = True
            elif w.levels:
                self.queue.append((b, b.pts[-1], b.pts[-1] - b.pts[-2], .34 * (self.H - self.z0) + .04 * self.H, b.rad[-1], 1, max(2, w.forks - 1)))

    def _branch(self, p, d, long, r, end, level, last, k=3, parent=None):
        g, w = self.g, self.w
        pts, v = [np.array(p, float)], np.array(d, float)
        for _ in range(k):
            v = self._slope(v / np.linalg.norm(v) + g.normal(0, .03 + .3 * w.wild, 3) * (1 if level else .5) + np.array([0, 0, .34 * w.lift]))
            pts.append(pts[-1] + v * long / k)
        self.branches.append(Branch(pts, np.linspace(r, end, k + 1), level, last, parent))
        return self.branches[-1]

    def _divide(self, parent, p, d, long, r, level, forks):
        """Branches that leave the end of another one."""
        g, w, d = self.g, self.w, d / np.linalg.norm(d)
        n = forks - int(level > 1 and forks > 2 and g.random() < .25 + .45 * w.wild)      # not every fork is complete
        if len(self.branches) + n > self.most:
            self.full = True
            if parent:
                parent.last = True
            return
        x = np.cross(d, [1, 0, 0] if abs(d[0]) < .8 else [0, 1, 0])
        x = x / np.linalg.norm(x)
        y, a0 = np.cross(d, x), g.random() * 6.28
        for i in range(n):
            a = a0 + 2 * math.pi * i / n + g.normal(0, .05 + .35 * w.wild)
            tilt = math.radians(w.angle * (1 + (.15 + .6 * w.wild) * (g.random() - .5)) * (.55 if i == 0 and n > 2 else 1.))
            q = self._slope(math.cos(tilt) * d + math.sin(tilt) * (math.cos(a) * x + math.sin(a) * y))
            rr, last = max(self.thin, r * (w.thin if i else min(.95, w.thin * 1.15))), level >= w.levels
            b = self._branch(p - d * r * .45, q, long * (1 + (.1 + .6 * w.wild) * (g.random() - .6)), rr, max(self.thin, rr * .74), level, last, 3 if level == 1 else 2, parent)
            if not last:
                self.queue.append((b, b.pts[-1], b.pts[-1] - b.pts[-2], long * w.length, b.rad[-1], level + 1, w.forks))

    def _around(self, line, rad, base, long, wide):
        """Branches in a spiral along a trunk that goes on to the top, shorter and shorter."""
        g, w = self.g, self.w
        lo = min(.88, max(0., (self.z0 - base) / long))
        twigs = 2 * (w.levels - 1)
        many = max(3, round(w.forks * (2.2 + 3.2 * (1 - w.clear)) / w.stems ** .5))
        if many * (1 + twigs) > self.most // w.stems:
            many, self.full = max(3, self.most // w.stems // (1 + twigs)), True
        a0, tilt = g.random() * 6.28, math.radians(w.angle)
        for i in range(many):
            u = (i + .35 * w.wild * g.random()) / many
            k, a = lo + (.92 - lo) * u, a0 + i * 2.39996 + g.normal(0, .25 * w.wild)
            d = self._slope(np.array([math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt)]))
            p, r = line(k), rad(k)
            rr = max(self.thin, min(r * .85, r * w.thin))
            l = wide / max(.3, math.hypot(d[0], d[1])) * min(1., w.length / .5) * ((1 - u) ** .8 + .06) * (1 + .5 * w.wild * (g.random() - .5))
            l = max(2.5 * r, min(l, .97 * (base + long - p[2]) / max(d[2], .2)))
            b = self._branch(p, d, l, rr, max(self.thin, rr * .6), 1, True)
            for e in range(twigs):                                 # left and right by turns
                f = a + (.8 if e % 2 else -.8)
                self._branch(_along(b.pts, .35 + .5 * (e + .5) / twigs), self._slope(np.array([math.cos(f), math.sin(f), 1.05])), l * .42 * (1 - .4 * e / twigs), max(self.thin, rr * .7), self.thin, 2, True, 2, parent=b)

    # ------------------------------------------------------------ size and tufts
    def _fit(self):
        """Stretched to the asked size: the branches keep their thickness."""
        tufts = self.leaves == 'tufts'
        self.flat = .82 - .42 * self.t.tuft_flat                   # height / width of a tuft
        n = max(1, min(MAX_TUFTS, sum(b.last for b in self.branches) + bool(self.tall)))
        wide = self.t.tuft or (.75 if n < 3 else .6 if n < 6 else .5) * self.s.width
        high = min(wide * self.flat, .5 * (self.H - (0 if self.tall else self.trunk_top))) if tufts else self.thin
        grown = [(b, b.pts.copy()) for b in self.branches]
        margin = .3 * wide if tufts else self.thin
        for _ in range(3 if tufts else 1):                         # again when the tufts came out smaller
            self.branches = [b for b, _ in grown]
            for b, pts in grown:
                b.pts, b.peg = pts.copy(), None
            if self.branches:
                self._stretch(high, margin)
            if not self.w.printable and self.branches:
                self._off_the_ground()
            if tufts:
                self._place(wide)
                short = self.H - max(q.z + q.height for q in self.tufts)
                over = max(max(abs(q.x), abs(q.y)) + q.width / 2 for q in self.tufts) - self.R
                if self.tall and over < .02 * self.R or max(abs(short), abs(over)) < .02 * self.H:
                    break
                high, margin = high - (0. if self.tall else short), max(margin + over, 0.)
        P = np.vstack([b.pts for b in self.branches] + [[self.axis(1.)]])
        self.reach = float(max([np.abs(P[:, :2]).max() + self.thin] + [max(abs(q.x), abs(q.y)) + q.width * .55 for q in self.tufts]))
        self.top = float(max([P[:, 2].max()] + [q.z + q.height for q in self.tufts]))
        # how far from the foot the weight is
        w = [(q.x, q.y, q.width ** 2 * q.height * .5) for q in self.tufts] + [(*b.pts.mean(axis=0)[:2], 10 * b.rad.mean() ** 2 * self.H * .1) for b in self.branches]
        w = np.array(w + [(*(self.axis(1.)[:2] / 2), 3 * self.s.r ** 2 * self.trunk_top)])
        self.off = float(np.hypot(*(w[:, :2] * w[:, 2:]).sum(axis=0)) / w[:, 2].sum())
        self.low = float(min([b.pts[-1][2] for b in self.branches if b.level] + [q.z for q in self.tufts] + [.6 * self.H]))

    def _stretch(self, high, margin):
        foot = self.axis(1.) * [1, 1, 0] if self.single else np.zeros(3)
        P = np.vstack([b.pts for b in self.branches])
        base = self.trunk_top if self.single else self.stump * .5
        up = 1. if self.tall else (self.H - high - base) / max(P[:, 2].max() - base, 1e-6)
        side = max(self.R - margin, .25 * self.R)
        Q = P[:, :2] - (np.array([self.axis(min(1., z / self.H))[:2] for z in P[:, 2]]) if self.tall else foot[:2])
        out = max(side - (0. if self.tall else np.abs(foot[:2]).max()), .3 * side) / max(np.abs(Q).max(), 1e-6)
        if self.tall:
            out = min(out, 1.)
        elif self.w.printable:
            out = min(out, 1.07 * up)                              # the slope stays above 45 degrees
        for b in self.branches:
            if self.tall:
                c = self.axis(min(1., (b.parent or b).start[2] / self.H))    # twigs move with their branch
                b.pts[:, :2] = c[:2] + (b.pts[:, :2] - c[:2]) * out
            else:
                b.pts = foot + [0, 0, base] + (b.pts - foot - [0, 0, base]) * [out, out, up]

    def _off_the_ground(self):
        """Hanging branches stop above the ground."""
        least, low = max(2., .06 * self.H), min(b.pts[:, 2].min() for b in self.branches)
        for b in self.branches:
            if b.level and low < least:
                k = (self.z0 - least) / max(self.z0 - low, 1e-6)
                b.pts[:, 2] = np.where(b.pts[:, 2] < self.z0, self.z0 - (self.z0 - b.pts[:, 2]) * k, b.pts[:, 2])

    def _place(self, wide):
        """Tufts on the ends that are far enough from each other, then as big as they can grow
        without touching. The twigs left without one are taken away."""
        r0, k = max(.9, self.thin), 1 / (1.38 * self.flat)         # heights stretched so that a tuft becomes a ball
        least = 2 * (r0 + 1.) / .44
        if wide < least:
            raise ValueError(f'Ciuffi troppo piccoli per il loro perno: servono almeno {least:.0f} mm.')
        ends = [(b.pts[-1], b) for b in self.branches if b.last]
        if self.tall:
            ends.append((self.axis(1.), None))
        ends.sort(key=lambda e: -e[0][2])

        def ball(e, w):
            p, b = e
            z = p[2] if b else self.H - w * self.flat
            return np.array([p[0], p[1], (z + .31 * w * self.flat) * k]), z
        C, picked = np.array([ball(e, least)[0] for e in ends]), [0]
        d = np.linalg.norm(C - C[0], axis=1)
        while len(picked) < min(MAX_TUFTS, len(ends)) and d.max() > 1.1 * least + AIR:
            picked.append(int(d.argmax()))
            d = np.minimum(d, np.linalg.norm(C - C[picked[-1]], axis=1))
        ends = [ends[i] for i in picked]

        def around():
            """Twigs without a tuft go, with what only carried them; lines of what stays."""
            while True:
                on, kids = {id(b) for _, b in ends}, {id(b.parent) for b in self.branches}
                keep = [b for b in self.branches if id(b) in on or id(b) in kids or not b.level]
                if len(keep) == len(self.branches):
                    break
                self.branches = keep
            out = [(b, a, c, max(q, r)) for b in self.branches for a, c, q, r in zip(b.pts[:-1], b.pts[1:], b.rad[:-1], b.rad[1:])]
            q = [self.axis(i / 12) for i in range(13)] if self.tall else []
            return out + [(None, a, c, self.trunk_r(i / 12)) for i, (a, c) in enumerate(zip(q[:-1], q[1:]))]

        def fits(i, w):
            c, z = ball(ends[i], w)
            for j, e in enumerate(ends):
                if j != i and np.linalg.norm(c - ball(e, W[j])[0]) < .55 * (w + W[j]) + AIR:
                    return False
            for b, p, q, r in lines:
                if b is not ends[i][1] and max(p[2], q[2]) + r > z:
                    p, q = _above(p, q, z - r)
                    if _far(c, p * [1, 1, k], q * [1, 1, k]) < .55 * w + AIR + r * k:
                        return False
            return True
        while True:                                                # one that has no room gives way, then the others are looked at again
            lines, W = around(), np.full(len(ends), least)
            bad = next((i for i in range(len(ends)) if not fits(i, least)), None)
            if bad is None:
                break
            ends.pop(bad)
        live = list(range(len(ends)))
        growing = set(live)
        while growing:
            for i in sorted(growing):
                w = min(wide, W[i] * 1.07)
                if w <= W[i] or not fits(i, w):
                    growing.discard(i)
                else:
                    W[i] = w
        self.tufts, self.top_peg = [], None
        for i in live:
            p, b = ends[i]
            q = Tuft(float(p[0]), float(p[1]), float(ball(ends[i], W[i])[1]), float(W[i]), float(W[i] * self.flat), r0)
            self.tufts.append(q)
            if b:
                b.peg = q
            else:
                self.top_peg = q
        if not live:
            raise ValueError('I ciuffi non trovano posto: fai l’albero più alto o più largo, oppure con meno rami.')

    # ------------------------------------------------------------ solid
    def solid(self, foot_rings):
        for k in range(4):                                         # a tiny turn is enough when two facets coincide
            try:
                return self._solid(foot_rings, .137 * k)
            except ValueError as e:
                bad = e
        raise bad

    def _solid(self, foot_rings, nudge):
        tubes = [ring_solid(self._tube(b, nudge)) for b in self.branches]
        return single(_fuse(ring_solid(self.trunk_rings(foot_rings)), tubes), 'Albero')

    def trunk_rings(self, foot_rings, crown=None):
        """Foot, spreading roots, trunk with its ridges. ``crown``: (radius, length) of the peg on top."""
        w, s, H = self.w, self.s, self.trunk_top
        n, g = len(foot_rings[0]), N.rng(self.t.seed, 'bark')
        phase, waves = g.random() * 6.28, int(g.integers(3, 6))
        th = np.array([2 * math.pi * i / n for i in range(n)])
        rings, tip = list(foot_rings), self.axis(1.)
        for k in [0., .04, .1, .18, .3, .42, .55, .68, .8, .9, 1.] if self.single else [0., .35, .7, 1.]:
            z = H * k
            flare = max(0., 1 - z / (.05 * self.t.height + 1.6 * s.r)) ** 2
            r = self.trunk_r(k) if self.single else s.r * (1.08 - .3 * k)
            r = min(s.foot, max(r, crown[0] + .5 if crown else 0.) + max(0., s.foot - r) * flare)
            c = self.axis(k)
            deep = (.3 * w.roots * flare + .05 + .13 * w.twist) if 0 < k < 1 or (k and not crown) else 0.
            q = np.maximum(r * (1 - deep * (.5 + .5 * np.cos(waves * th + phase + 4.5 * w.twist * k))), min(r, self.thin))
            rings.append([(c[0] + a * math.cos(b), c[1] + a * math.sin(b), z) for a, b in zip(q, th)])
        ring = lambda r, z: [(tip[0] + r * math.cos(b), tip[1] + r * math.sin(b), z) for b in th]
        if crown:
            return rings + [ring(crown[0], H), ring(crown[0], H + crown[1] - .35), ring(crown[0] - .35, H + crown[1])]
        if self.top_peg:
            q = self.top_peg
            tip, rings = np.array([q.x, q.y, 0]), [x for x in rings if x[0][2] < q.z - .6]
            return rings + [ring(q.r + .5, q.z), ring(q.r, q.z), ring(q.r, q.z + q.peg - .3), ring(q.r - .3, q.z + q.peg)]
        r = max(math.hypot(x - tip[0], y - tip[1]) for x, y, _ in rings[-1])       # rounded end
        if self.tall:
            return [x for x in rings if x[0][2] < H - r] + [ring(r, H - r), ring(r * .72, H - .35 * r), ring(r * .3, H)]
        return rings + [ring(r * .75, H + .4 * r), ring(r * .3, H + .6 * r)]

    def _tube(self, b, nudge):
        if not b.peg:
            n = 9 if b.level == 0 else 7 if b.level == 1 else 6
            tip = b.pts[-1] - b.pts[-2]
            tip = tip / np.linalg.norm(tip)
            pts, rad = [*b.pts], [*b.rad]
            pts.append(pts[-1] + tip * rad[-1] * .6)               # a rounded tip, not a cut
            rad.append(rad[-1] * .45)
            return _rings(pts, rad, n, nudge)
        q, n = b.peg, PEG_SIDES
        drop = .75 * b.rad[-1] + .4
        pts = [*b.pts[:-1], b.pts[-1] - [0, 0, drop]]
        if np.linalg.norm(pts[-1] - pts[-2]) < .3 * np.linalg.norm(b.pts[-1] - b.pts[-2]):
            pts[-2] = pts[-3] + .6 * (pts[-2] - pts[-3])
        rings = _rings(pts, b.rad, n, nudge, up=True)
        ring = lambda r, z: _level(rings[-1], (q.x, q.y, z), r)
        return rings + [ring(q.r + .5, q.z), ring(q.r, q.z), ring(q.r, q.z + q.peg - .3), ring(q.r - .3, q.z + q.peg)]


def _fuse(shape, tools):
    """Many tubes at once, on all the processors."""
    import cadquery as cq
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
    from OCP.TopTools import TopTools_ListOfShape
    if not tools:
        return shape
    o, a, t = BRepAlgoAPI_Fuse(), TopTools_ListOfShape(), TopTools_ListOfShape()
    a.Append(shape.wrapped)
    for x in tools:
        t.Append(x.wrapped)
    o.SetArguments(a)
    o.SetTools(t)
    o.SetRunParallel(True)
    o.SetUseOBB(True)
    o.Build()
    if not o.IsDone():
        raise ValueError('Rami non riusciti: prova un’altra forma')
    return _checked(cq.Shape.cast(o.Shape()), 'rami')


def _along(pts, k):
    x = k * (len(pts) - 1)
    i = min(int(x), len(pts) - 2)
    return pts[i] + (pts[i + 1] - pts[i]) * (x - i)


def _above(a, c, z):
    """The piece of a segment above a height."""
    if a[2] > c[2]:
        a, c = c, a
    if a[2] < z < c[2]:
        a = a + (c - a) * (z - a[2]) / (c[2] - a[2])
    return a, c


def _far(p, a, b):
    d = b - a
    t = float(np.clip((p - a) @ d / max(d @ d, 1e-12), 0, 1))
    return float(np.linalg.norm(p - a - t * d))


def _level(like, c, r):
    """Flat ring whose points face the same way as those of another ring."""
    P = np.asarray(like)
    m = P.mean(axis=0)
    a = math.atan2(P[0][1] - m[1], P[0][0] - m[0])
    n = len(like)
    return [(c[0] + r * math.cos(a + 2 * math.pi * i / n), c[1] + r * math.sin(a + 2 * math.pi * i / n), c[2]) for i in range(n)]


def _rings(pts, rad, n, phase, up=False):
    """Rings square to the line, without twisting; ``up``: the last one lies flat."""
    pts = [np.array(p, float) for p in pts]
    out, x = [], None
    for i, (p, r) in enumerate(zip(pts, rad)):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        if up and i == len(pts) - 1:
            d = np.array([0, 0, 1.])
        d = d / np.linalg.norm(d)
        x = (np.cross(d, [0, 1, .1]) if abs(d[1]) < .9 else np.cross(d, [1, 0, .1])) if x is None else x - (x @ d) * d
        x = x / np.linalg.norm(x)
        y = np.cross(d, x)
        out.append([tuple(p + r * (math.cos(phase + 2 * math.pi * j / n) * x + math.sin(phase + 2 * math.pi * j / n) * y)) for j in range(n)])
    return out
