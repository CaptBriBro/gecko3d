"""Printable trees: a crown with a flat bottom on a trunk with a peg, or one piece when bare.

Every part is a faceted closed solid. Crowns are star-shaped around their centre (one skin,
no booleans); undersides stay steeper than 45 degrees so they print without supports. The
palm crown prints upside down on its flat top. Trunk and branches by numbers, alone or with a
tuft on every branch, come from ``wood.py``.
"""
from __future__ import annotations

import functools
import math
from types import SimpleNamespace

import numpy as np

from . import noise as N
from .solids import add_blind_hole, circle, facet_solid, fuse, merge_flat, part, ring_solid, single
from .wood import CROWN_AT_MOST, Skeleton, vary, wood_of
from ...domain.scenery import Tree

BARK, BARK_DARK, PALM_BARK = '#7a5a3c', '#5f4a38', '#a08258'
GREENS = {'broadleaf': ('#5f9440', '#6fa348', '#7b9c3a'), 'conifer': ('#2f6b45', '#3a7650', '#2b5f48'),
          'cypress': ('#3b6b3c', '#446f35', '#33613d'), 'palm': ('#5d9b43', '#6da445', '#4f8f46'),
          'bush': ('#6c9a45', '#58893f', '#82a04a'), 'bare': (BARK_DARK, '#6a5442', '#574a40')}
LABELS = {'broadleaf': 'Latifoglia', 'conifer': 'Conifera', 'cypress': 'Cipresso', 'palm': 'Palma', 'bare': 'Albero spoglio', 'bush': 'Cespuglio'}
NATURAL = {'broadleaf': .72, 'conifer': .5, 'cypress': .24, 'palm': .8, 'bare': .7, 'bush': 1.25}    # crown width / height
CROWN_FROM = {'broadleaf': .3, 'conifer': .16, 'cypress': .1, 'bush': 0.}                             # crown bottom / height
SHAPES = {'natural': 1., 'tall': .78, 'wide': 1.28}
PEG = .6                                   # room left at the end of a peg, mm


class Sizes:
    """Every measure of one tree, shared by the solid, the hole in the hill and the plan."""

    def __init__(self, t, balance=True):
        self.t, H = t, t.height
        self.wooden = grown(t)                                           # branches instead of one crown
        self.kind = 'bare' if self.wooden else t.kind
        self.low = t.kind == 'bush' and not self.wooden                  # lies on the ground, without a trunk
        self.width = t.crown or H * NATURAL[t.kind] * SHAPES[t.shape]
        auto = {'broadleaf': .1, 'conifer': .085, 'cypress': .07, 'palm': .075, 'bare': .12, 'bush': .16 if self.low else .2}[t.kind] * H
        self.r = max(1.3, (t.trunk or auto) / 2)                         # trunk at mid height
        self.foot = max(1.8, self.r * (1. if self.low else 1.08 + .74 * t.wood.roots if t.custom else 1.45))  # at the ground, and of its peg
        self.peg = max(3.5, min(9., 1.6 * self.foot))                    # below the ground
        self.disc = max(self.foot * 2.1, .2 * min(H, 1.4 * self.width)) if not self.low else 0.
        self.disc_h = max(1.6, .035 * H)
        if balance and not self.low and (t.custom or self.wooden):       # a leaning tree does not tip over
            self.disc = max(self.disc, 1.5 * self.skeleton.off + self.foot)

    @property
    def skeleton(self):
        return _skeleton(_key(self.t))

    @property
    def reach(self):
        return max(self.skeleton.reach if self.wooden else self.width / 2, self.foot)

    @property
    def under(self):
        """Free height between the ground and the lowest leaves or branch ends."""
        if self.wooden:
            return .8 * self.skeleton.low
        return _joint(self.t, self)['z'] * {'palm': .55, 'bare': .55}.get(self.t.kind, 1.)


def leaves_of(t):
    """What this kind really carries: palms and cypresses have no tufts, a bare tree has nothing."""
    return 'none' if t.kind == 'bare' else 'one' if t.leaves == 'tufts' and t.kind in ('palm', 'cypress') else t.leaves


def grown(t):
    """Trunk and branches from the skeleton: always when there is not one crown."""
    return t.custom if t.kind == 'bare' else leaves_of(t) != 'one'


def _key(t):
    return t.model_dump_json(exclude={'copies', 'variation'})


@functools.lru_cache(maxsize=128)
def _skeleton(tree):
    t = Tree.model_validate_json(tree)
    s = Sizes(t, balance=False)
    return Skeleton(t, s, leaves_of(t))


# ---------------------------------------------------------------- different trees of the same kind
def varied(t, r, amount, height=True):
    """A brother of ``t``: other seed, a little taller or thinner, wood a little different."""
    if not amount:
        return t.model_copy(update=dict(seed=int(r.integers(1, 99999))))
    k = 1 + .45 * amount * (2 * r.random() - 1) if height else 1.
    more = dict(seed=int(r.integers(1, 99999)), height=round(min(400., max(12., t.height * k)), 1), density=round(min(1., max(0., t.density + .5 * amount * (r.random() - .5))), 2))
    more.update({f: round(v * k * (1 + .3 * amount * (r.random() - .5)), 1) for f, v in (('crown', t.crown), ('trunk', t.trunk)) if v})
    if t.custom or grown(t):
        more.update(custom=True, wood=vary(wood_of(t), r, amount))
    return t.model_copy(update=more)


def several(t):
    """The trees made together: [(tree, x, y)], far enough to stand side by side."""
    made = [t] + [varied(t, N.rng(t.seed, 'copy', i), t.variation) for i in range(1, t.copies)]
    if len(made) == 1:
        return [(t, 0., 0.)]
    cell = 2 * max(max(s.reach * 1.06, s.disc * 1.06) for s in map(Sizes, made)) + 3
    across = len(made) if len(made) < 4 else math.ceil(math.sqrt(len(made)))
    down = math.ceil(len(made) / across)
    return [(q, (i % across - (across - 1) / 2) * cell, ((down - 1) / 2 - i // across) * cell) for i, q in enumerate(made)]


def build(t, fits, position=(0., 0., 0.), turn=0., name=None):
    """Parts of a tree standing with its ground level at ``position``."""
    label, parts = name or LABELS[t.kind], []
    for tail, shape, color, role, at, frame in _pieces(_key(t), fits.get('press')):
        parts.append(part(label + tail, shape, color, role, at, list(frame) if frame else None))
    a = math.radians(turn)
    for p in parts:
        x, y, z0 = p['position']
        q = [position[0] + x * math.cos(a) - y * math.sin(a), position[1] + x * math.sin(a) + y * math.cos(a), position[2] + z0]
        p['position'], p['rotation'] = q, [0, 0, a]
        p['assembly_pose'] = {'position': list(q), 'rotation': [0, 0, a]}
    return parts


@functools.lru_cache(maxsize=48)
def _pieces(tree, press):
    """(name after the kind, solid, colour, role, position, print frame) of every part; equal trees share their solids."""
    t = Tree.model_validate_json(tree)
    s, green = Sizes(t), GREENS[t.kind][t.seed % 3]
    if s.wooden:
        return _grown(t, s, press)
    if t.kind == 'bare':
        return [('', _bare(t, s), green, 'scenery_tree', (0, 0, 0), None)]
    if t.kind == 'bush':
        crown = _lobed(t, s, 0., t.height, s.foot * .8 + press, min(s.peg, .5 * t.height))
        out = [('', crown, green, 'scenery_crown', (0, 0, 0), None)]
        return out + ([(' · piolo', _pin(s, t), BARK, 'scenery_trunk', (0, 0, 0), None)] if t.stand == 'peg' else [])
    z = _joint(t, s)
    trunk, tip = _trunk(t, s, z) if not t.custom else _own_trunk(t, s, z)
    hole = (z['r'] + press, z['peg'] + PEG)
    crown = {'broadleaf': lambda: _lobed(t, s, z['z'], t.height, *hole), 'conifer': lambda: _conifer(t, s, z['z'], *hole),
             'cypress': lambda: _cypress(t, s, z['z'], *hole), 'palm': lambda: _palm(t, s, z['z'], *hole)}[t.kind]()
    return [(' · tronco', trunk, _bark(t), 'scenery_trunk', (0, 0, 0), None),
            (' · chioma', crown, green, 'scenery_crown', (tip[0], tip[1], 0.), (180, 0, 0) if t.kind == 'palm' else None)]


def _bark(t):
    return PALM_BARK if t.kind == 'palm' else BARK_DARK if t.kind == 'conifer' else BARK


def _grown(t, s, press):
    """Trunk and branches in one piece, and a tuft on the peg of every branch that carries one."""
    k = s.skeleton
    dark = GREENS['bare'][t.seed % 3] if t.kind == 'bare' else _bark(t)
    out = [(' · tronco e rami' if k.tufts else '', k.solid(_foot(t, s, 14)), dark, 'scenery_trunk' if k.tufts else 'scenery_tree', (0, 0, 0), None)]
    for i, q in enumerate(k.tufts):
        look = SimpleNamespace(seed=t.seed + 131 * i, density=.25 + .5 * t.density, kind='tuft', height=q.z + q.height)
        crown = _lobed(look, SimpleNamespace(width=q.width), q.z, q.z + q.height, q.r + press, q.peg + .4)
        out.append((f' · ciuffo {i + 1}', crown, GREENS[t.kind][(t.seed + i) % 3], 'scenery_crown', (q.x, q.y, 0.), None))
    return out


def _own_trunk(t, s, j):
    return ring_solid(s.skeleton.trunk_rings(_foot(t, s, 14), (j['r'], j['peg']))), s.skeleton.axis(1.)


def _joint(t, s):
    """Where the crown sits and the peg that holds it."""
    z = t.height * (CROWN_FROM.get(t.kind, .4) if t.kind != 'palm' else .86)
    if t.custom and t.kind != 'bush':
        z = t.height * min(t.wood.clear, CROWN_AT_MOST.get(t.kind, .75))
    r = max(1., (.62 if t.kind != 'palm' else .8) * s.r)
    room = {'broadleaf': .45, 'conifer': .3, 'cypress': .35}.get(t.kind)
    peg = min(max(3., 3.2 * r), room * (t.height - z)) if room else max(2.4, .06 * t.height)
    return dict(z=z, r=r, peg=peg)


# ---------------------------------------------------------------- trunks
def _trunk(t, s, j):
    """Tapered trunk with spreading roots: foot (peg or disc), stem, shoulder and top peg."""
    g, n, H = N.rng(t.seed, 'trunk'), 14, j['z']
    phase, waves = g.random() * 6.28, int(g.integers(3, 6))
    lean = (.09 if t.kind == 'palm' else .025 if t.kind == 'broadleaf' else 0.) * t.height
    turn = g.random() * 6.28
    th = [2 * math.pi * i / n for i in range(n)]
    axis = lambda k: (lean * math.cos(turn) * k * k, lean * math.sin(turn) * k * k)
    top = max(s.r * (.82 if t.kind != 'palm' else .9), j['r'] + .5)
    rings = _foot(t, s, n)
    ks = [0., .06, .14, .3, .55, .8, 1.]
    if t.kind == 'palm':                                           # overlapping rings of old leaves
        m = max(5, min(14, round(H / (1.5 * s.r))))
        ks = [0.]
        for i in range(m):
            ks += [(i + .82) / m, (i + 1) / m] if i < m - 1 else [1.]
    for i, k in enumerate(ks):
        flare = max(0., 1 - k / .16) ** 2
        r = top + (s.r * 1.08 - top) * (1 - k) + (s.foot - s.r * 1.08) * flare
        if t.kind == 'palm' and 0 < k < 1:
            r *= 1.1 if i % 2 else .92
        cx, cy = axis(k)
        r = min(r, s.foot)
        rings.append([(cx + q * math.cos(a), cy + q * math.sin(a), H * k) for a in th
                      for q in [r * (1 - (.16 * flare + .05) * (.5 + .5 * math.cos(waves * a + phase)) * (k > 0))]])
    tip = axis(1.)
    zp = H + j['peg']
    c = .35
    rings += [circle(j['r'], H, n, tip), circle(j['r'], zp - c, n, tip), circle(j['r'] - c, zp, n, tip)]
    return ring_solid(rings), tip


def _foot(t, s, n):
    """Below (peg) or at (disc) the ground: the rings under the stem."""
    if t.stand == 'peg':
        c = .4
        return [circle(s.foot - c, -s.peg, n), circle(s.foot, -s.peg + c, n)]
    g = N.rng(t.seed, 'disc')
    k = [s.disc * (.9 + .16 * g.random()) for _ in range(n)]
    ring = lambda f, z: [(f * r * math.cos(2 * math.pi * i / n), f * r * math.sin(2 * math.pi * i / n), z) for i, r in enumerate(k)]
    # the disc lies on the table and the stem starts from its top: same ground level for both feet
    return [ring(1., -s.disc_h), ring(1., -.45 * s.disc_h), ring(.86, 0.)]


def _pin(s, t):
    r, up = s.foot * .8, min(s.peg, .5 * t.height) - PEG
    c = .4
    return ring_solid([circle(s.foot - c, -s.peg), circle(s.foot, -s.peg + c), circle(s.foot, 0.), circle(r, 0.), circle(r, up - c), circle(r - c, up)])


# ---------------------------------------------------------------- crowns
def _sphere(n):
    """Even directions on the sphere and their triangles, outwards."""
    from scipy.spatial import ConvexHull
    i = np.arange(n) + .5
    z, a = 1 - 2 * i / n, math.pi * (1 + 5 ** .5) * i
    r = np.sqrt(1 - z * z)
    D = np.column_stack([r * np.cos(a), r * np.sin(a), z])
    T = ConvexHull(D).simplices
    m = np.einsum('ij,ij->i', np.cross(D[T[:, 1]] - D[T[:, 0]], D[T[:, 2]] - D[T[:, 0]]), D[T[:, 0]]) < 0
    T[m] = T[m][:, ::-1]
    return D, T


def _lobed(t, s, z0, z1, hole_r, hole_d):
    """Crown made of round tufts: farthest point of overlapping balls seen from the centre."""
    g = N.rng(t.seed, 'crown')
    H, bush = z1 - z0, t.kind == 'bush'
    n = int(min(1500, max(420, 9 * (s.width + H) + 260))) if t.kind != 'tuft' else int(min(420, 120 + 9 * s.width))
    D, T = _sphere(n)
    low = .3 if bush else .62 if t.kind != 'tuft' else .35                                       # centre above the flat bottom, in radii
    rz = H / (1 + low)
    # tufts: many small ones when thick, few and deep when sparse
    m = int(round((9 if t.kind != 'tuft' else 6) + 20 * t.density))
    i = np.arange(m) + .5
    cz, a = 1 - (1.75 if not bush else 1.35) * i / m, math.pi * (1 + 5 ** .5) * i + g.random() * 6.28
    q = np.sqrt(np.clip(1 - cz * cz, 0, 1))
    C = np.column_stack([q * np.cos(a), q * np.sin(a), cz]) + g.normal(0, .1, (m, 3))
    C /= np.linalg.norm(C, axis=1)[:, None]
    b = (.5 - .16 * t.density) * (.85 + .35 * g.random(m))            # radius of the tufts
    d = (1 - b) * (.9 + .16 * g.random(m))                          # their distance from the centre
    cosw = D @ C.T
    under = b * b - d * d * (1 - cosw ** 2)
    far = np.where(under > 0, d * cosw + np.sqrt(np.clip(under, 0, None)), 0)
    r = np.maximum(far.max(axis=1), .7 if t.kind != 'tuft' else .78)
    r *= 1 + .035 * N.fbm(D[:, 0] * 5 + 7, D[:, 1] * 5 + D[:, 2] * 4, t.seed, 2)
    P = D * r[:, None]
    P /= np.abs(P[:, :2]).max()                                       # as wide as asked
    P[:, 2] /= max(P[:, 2].max(), 1e-6)
    P[:, 0] *= s.width / 2
    P[:, 1] *= s.width / 2 * (.9 + .1 * g.random())
    P[:, 2] *= rz
    c = z0 + low * rz
    below = P[:, 2] < z0 - c + .02 * rz
    P[below] *= ((z0 - c) / P[below, 2])[:, None]                     # flat bottom, still seen from the centre
    # facets that would overhang too much lean in: narrower next to the bottom
    P[:, 2] += c
    P[below, 2] = z0
    return _with_hole(P, T, below, hole_r, hole_d, z0, 1.2 if t.kind != 'tuft' else .6)


def _with_hole(P, T, below, r, d, z0, wall=1.2):
    V = [tuple(p) for p in P]
    faces = merge_flat(P, T, below[T].all(axis=1))
    k = max(range(len(faces)), key=lambda i: len(faces[i][0] if isinstance(faces[i], tuple) else faces[i]))
    bottom = faces.pop(k)
    outer = bottom[0] if isinstance(bottom, tuple) else bottom
    if min(np.hypot(P[outer, 0], P[outer, 1])) < r + wall:
        raise ValueError('Chioma troppo stretta per questo tronco: allarga la chioma o assottiglia il tronco.')
    return facet_solid(*_v(V, add_blind_hole(V, faces, bottom, circle(r, z0, 20, outside=True), d)))


def _v(V, faces):
    return V, faces


def _conifer(t, s, z0, hole_r, hole_d):
    """Tiers of drooping branches; the underside of each tier slopes like its 45 degree overhang."""
    g = N.rng(t.seed, 'crown')
    H, R = t.height - z0, s.width / 2
    tiers = max(3, min(9, round(3.5 + 3.5 * t.density + H / 60)))
    n = 2 * max(9, min(18, round(8 + R / 4 + 3 * t.density)))
    th = 2 * np.pi * np.arange(n) / n
    steps = np.linspace(0, 1, tiers + 1) ** .92
    rings, tip = [], .03 * H
    core = lambda k: R * (1 - k) ** .9                                # outline of the whole tree
    for i in range(tiers):
        za, zb = z0 + (H - tip) * steps[i], z0 + (H - tip) * steps[i + 1]
        ro = max(core(steps[i] * .96), .05 * R)
        ri = max(.56 * core(steps[i + 1]), .035 * R) if i < tiers - 1 else .045 * R
        turn = i * np.pi / n * 2 * .5 + g.random() * .4
        cut = (.2 + .1 * (1 - t.density)) * (.8 + .4 * g.random(n))
        rag = np.where(np.arange(n) % 2 == 0, 1 - .07 * g.random(n), 1 - cut)     # tips and gaps between branches
        c, q = np.cos(th + turn), np.sin(th + turn)
        ro_ = ro * rag
        lip = min(.16 * (zb - za), .9 + .012 * H)
        if i:
            under = max(ro - prev, .2)                                # 45 degrees out from the tier below
            rings.append(np.column_stack([ro_ * c, ro_ * q, np.minimum(za + under * .72 * rag ** 2 - .72 * under * .55, zb - 1.6 * lip)]))
        else:
            rings.append(np.column_stack([ro_ * c, ro_ * q, np.full(n, z0)]))
        z_ = rings[-1][:, 2]
        rings.append(np.column_stack([ro_ * .97 * c, ro_ * .97 * q, z_ + lip]))
        mid = .5 * (ro + ri) * (.5 + .5 * rag)
        rings.append(np.column_stack([mid * c, mid * q, z_ + lip + .45 * (zb - z_ - lip)]))
        rings.append(np.column_stack([ri * c, ri * q, np.full(n, zb)]))
        prev = ri
    rings.append(np.column_stack([.018 * R * np.cos(th), .018 * R * np.sin(th), np.full(n, t.height)]))
    return ring_solid([list(map(tuple, r)) for r in rings], (circle(hole_r, z0, 20, outside=True), hole_d))


def _cypress(t, s, z0, hole_r, hole_d):
    g = N.rng(t.seed, 'crown')
    H, R, n, m = t.height - z0, s.width / 2, 22, max(12, min(26, int(t.height / 4)))
    th = 2 * np.pi * np.arange(n) / n
    phase, folds = g.random() * 6.28, int(g.integers(5, 8))
    rings = []
    for i in range(m + 1):
        k = i / m
        body = (min(1., .52 + 2.1 * k)) * (1 - k ** 2.1) ** .8 if k < 1 else 0.
        r = R * max(body, .035)
        flute = .1 * np.sin(folds * th + phase + 2.6 * k) + (.07 + .09 * (1 - t.density)) * N.value(th * 3 / np.pi * 2, np.full(n, k * m * .55), t.seed)
        flute = flute * min(1., (1 - k) * 4)
        q = r * (1 + flute - .13)
        if i == 0:
            q = np.maximum(q, hole_r + 1.)
        rings.append([(q[j] * math.cos(a), q[j] * math.sin(a), z0 + H * k) for j, a in enumerate(th)])
    return ring_solid(rings, (circle(hole_r, z0, 20, outside=True), hole_d))


def _palm(t, s, z0, hole_r, hole_d):
    """Fronds that leave flat, then droop at 45 and more: upside down they print without supports."""
    g = N.rng(t.seed, 'crown')
    R, n = s.width / 2, int(round(7 + 5 * t.density))
    top, hub = t.height, max(hole_r + 1.6, .13 * R)
    thick = max(1.2, .035 * R)
    body = ring_solid([circle(hub * .92, z0, 16), circle(hub, z0 + .4 * (top - z0), 16), circle(hub, top - .3 * (top - z0), 16), circle(hub * .8, top, 16)],
                      (circle(hole_r, z0, 16, outside=True), min(hole_d, top - z0 - 1.2)))
    fronds = []
    turn = g.random() * 6.28
    for i in range(n):
        a = turn + 2 * math.pi * (i + .22 * (g.random() - .5)) / n
        long = R * (1. if i % 2 == 0 else .86) * (.95 + .05 * g.random())
        w = min(.3 * R, 1.25 * math.pi * R / n) * (.9 + .2 * g.random())
        fronds.append(_frond(a, long, w, thick, top, .34 if i % 2 == 0 else .22, 47 + 4 * g.random(), 62 + 8 * g.random()))
    return single(fuse(body, fronds, 'foglie della palma'), 'Palma')


def _frond(a, long, w, thick, top, flat, a1, a2):
    m = 13
    pts, r, z = [], 0., top
    ks = np.linspace(0, 1, m)
    for i, k in enumerate(ks):
        if i:
            dr = long / (m - 1)
            ang = 0. if ks[i - 1] < flat - 1e-9 else math.radians(a1 if k < .72 else a2)
            r, z = r + dr, z - dr * math.tan(ang)
        pts.append((r, z))
    c, s = math.cos(a), math.sin(a)
    rings = []
    for i, (r, z) in enumerate(pts):
        k = ks[i]
        leaf = min(1., .42 + 2.6 * k) * (1 - .86 * k ** 2.4)
        half = max(.5 * w * leaf * (1. if i % 2 or i == 0 else .7), .55)          # toothed edge
        rib = min(half * .55, max(.5, .07 * w * 2))
        # flat above, a thicker rib below; vertical slices keep the slope constant
        t1, t2 = thick * .75 if k < 1 else thick * .7, thick * (1.7 - .8 * k)
        if i > 0 and pts[i][1] < top - 1e-9 or (i + 1 < m and pts[i + 1][1] < top - 1e-9):
            t1, t2 = 1.45 * t1, 1.35 * t2
        sec = [(-half, 0.), (-half, -t1), (-rib, -t2), (rib, -t2), (half, -t1), (half, 0.)]
        rings.append([(r * c - u * s, r * s + u * c, z + h) for u, h in sec])
    return ring_solid([list(r) for r in rings])


# ---------------------------------------------------------------- bare tree
def _bare(t, s):
    """Trunk that forks into thinner and thinner branches, never flatter than 45 degrees."""
    g = N.rng(t.seed, 'branches')
    H, R, z0 = t.height, s.width / 2, t.height * .28
    thin, levels = max(.75, .0105 * H), 2 if t.density < .35 else 3
    lines = []                                                       # (points, radius at both ends, sides, phase)

    def grow(p, d, length, r, level):
        k, end = 3, max(thin, r * (.72 if level else .8))
        pts, v = [np.array(p, float)], np.array(d, float)
        for _ in range(k):
            v = _steep(v / np.linalg.norm(v) + g.normal(0, .13, 3) + np.array([0, 0, .06]))
            pts.append(pts[-1] + v * length / k)
        lines.append((pts, r, end, 9 if level == 0 else 6, g.random() * 6.28))
        if level >= levels:
            return
        kids = 2 + int(g.random() < .3 + .6 * t.density) + (level == 0)
        a0 = g.random() * 6.28
        for i in range(kids):
            a = a0 + 2 * math.pi * i / kids + g.normal(0, .25)
            side = np.array([math.cos(a), math.sin(a), 0.])
            tilt = math.radians(26 + 16 * g.random())
            nd = _steep(math.cos(tilt) * v + math.sin(tilt) * side)
            # the lower branches leave a little before the end: no two forks alike
            at = pts[-1] if i == 0 or level else pts[2] + (pts[3] - pts[2]) * (.2 + .8 * g.random())
            grow(at - v * end * .4, nd, length * (.62 + .3 * g.random()), max(thin, end * (.8 if i == 0 else .62)), level + 1)
    grow((0, 0, z0), (0, 0, 1), H * .16, s.r * .92, 0)
    # stretched to the asked size: the branches keep their thickness
    P = np.vstack([np.vstack(q[0]) for q in lines])
    up = (H - z0 - thin) / (P[:, 2].max() - z0)
    out = min((R - thin) / np.abs(P[:, :2]).max(), 1.1 * up)
    m = np.array([out, out, up])
    solids = [ring_solid(_tube([np.array([0, 0, z0]) + (q - [0, 0, z0]) * m for q in pts], np.linspace(r0, r1, len(pts)), n, a)) for pts, r0, r1, n, a in lines]
    n, phase = 14, g.random() * 6.28
    rings = _foot(t, s, n)
    for q in (0., .05, .12, .2, .3):
        fl = max(0., 1 - q / .16) ** 2
        r = min(s.foot, s.r * (1.1 - .5 * q) + (s.foot - s.r * 1.1) * fl)
        rings.append([(k * math.cos(a), k * math.sin(a), H * q) for a in [2 * math.pi * i / n for i in range(n)]
                      for k in [r * (1 - .14 * fl * (q > 0) * (.5 + .5 * math.cos(4 * a + phase)))]])
    return single(fuse(ring_solid(rings), solids, 'rami'), 'Albero spoglio')


def _steep(v):
    """Raise a direction to at least 47 degrees above the horizontal."""
    v = v / np.linalg.norm(v)
    h = math.hypot(v[0], v[1])
    m = math.tan(math.radians(47))
    if v[2] < h * m:
        v = np.array([v[0], v[1], h * m])
        v /= np.linalg.norm(v)
    return v


def _tube(pts, rad, n, phase):
    pts = [np.array(p) for p in pts]
    out, x = [], None
    for i, (p, r) in enumerate(zip(pts, rad)):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        x = np.cross(d, [0, 1, .1]) if x is None else x - (x @ d) * d
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        out.append([tuple(p + r * (math.cos(phase + 2 * math.pi * j / n) * x + math.sin(phase + 2 * math.pi * j / n) * y)) for j in range(n)])
    return out
