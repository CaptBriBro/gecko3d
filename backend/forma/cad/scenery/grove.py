"""Where the trees of a hill can stand: distances, slopes and places to keep free."""
from __future__ import annotations

import math

import numpy as np

from . import noise as N
from .trees import Sizes, grown
from .wood import vary, wood_of
from ...domain.scenery import Tree, Wood

FLOOR = 1.2                        # material left under a hole, mm
STEEPEST = 1.15                    # rise over run where a tree still looks planted
VARIANTS = 3                       # different trees of each kind: the others are the same ones, turned


class Site:
    def __init__(self, tree, sizes, x, y, low, high, turn):
        self.tree, self.sizes, self.x, self.y, self.low, self.high, self.turn = tree, sizes, x, y, low, high, turn


def variants(g, seed, wood=None):
    """The few different trees of the grove."""
    out = []
    for kind in dict.fromkeys(g.kinds):
        r = N.rng(seed, 'grove', kind)
        for i in range(VARIANTS):
            k = 1 + g.variation * (2 * r.random() - 1) if i else 1 + .5 * g.variation
            h = g.height * k * (.38 if kind == 'bush' else 1.)
            t = Tree(kind=kind, height=round(min(max(h, 12), 400), 1), density=g.density, stand='peg', seed=int(r.integers(1, 99999)), leaves=g.leaves, custom=bool(wood), wood=wood or Wood())
            if i and grown(t):                                     # the wood differs too, not only the height
                t = t.model_copy(update=dict(custom=True, wood=vary(wood_of(t), r, g.variation)))
            out.append(t)
    return out


def _rise(ground, p, ring, s):
    """Highest ground under the crown."""
    return float(ground(np.vstack([p + ring * k * s.reach for k in (.35, .7, 1.05)])).max())


def sites(g, terrain, pins, fits, wood=None):
    """Free places by trial: the same seed always plants the same wood."""
    if not g.count:
        return []
    trees = variants(g, terrain.h.seed, wood)
    sizes = [Sizes(t) for t in trees]
    rng, ground = N.rng(terrain.h.seed, 'sites'), terrain.surface()
    ring = np.array([(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, 13)[:-1]])
    done = []
    for _ in range(260 + 90 * g.count):
        if len(done) >= g.count:
            break
        k = int(rng.integers(len(trees)))
        x, y = (2 * rng.random(2) - 1) * [terrain.a, terrain.b]
        s, turn = sizes[k], rng.random() * 360
        hole = s.foot + fits.get('press')
        p = np.array([[x, y]])
        if terrain.inside(p)[0] < hole + 2.5:
            continue
        if any(math.hypot(x - q.x, y - q.y) < max(g.distance, s.reach + q.sizes.reach + 1) for q in done):
            continue
        if any(r.dist(p)[0] < max(s.reach, hole) + 1.5 for r in terrain.pads):
            continue
        if terrain.trail and terrain.path_dist(p)[0][0] < terrain.trail['w'] / 2 + max(hole + 1, .7 * s.reach):
            continue
        if terrain.cave and terrain.cave.near(np.array([x]), np.array([y]), hole + 1.5)[0]:
            continue
        if terrain.rails and terrain.rails.near(p, max(s.reach, hole) + 2)[0]:
            continue
        if any(abs(x - v) < hole + 1.6 for v in terrain.tiles_x[1:-1]) or any(abs(y - v) < hole + 1.6 for v in terrain.tiles_y[1:-1]):
            continue
        if any(q.near(p, hole + 1.5)[0] for q in pins):
            continue
        z = ground(np.vstack([p, p + ring * (hole + .4)]))
        low, high = float(z.min()), float(z.max())
        if low - s.peg - .3 < FLOOR or high - low > STEEPEST * 2 * hole + .6:
            continue
        rise = _rise(ground, p, ring, s) - low
        if rise > (s.under - .4 if not s.low else .8 if terrain.h.hollow else .4 * trees[k].height):
            continue                                       # the crown would sink into the slope
        done.append(Site(trees[k], s, float(x), float(y), low, high, float(turn)))
    return done
