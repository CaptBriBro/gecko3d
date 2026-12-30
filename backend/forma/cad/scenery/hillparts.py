"""From a meshed ground to printable pieces: joints, holes for the trees, cave and removable roof."""
from __future__ import annotations

import math

import numpy as np

from .. import progress
from . import trees
from .grove import sites
from .hollow import hollow_cells
from .solids import _bool, circle, common, cut, cylinder, fuse, part, ring_solid, rod

COLORS = {'grass': '#86a955', 'rock': '#9b9488', 'terraces': '#93a95a'}
PIN_COLOR, STONE = '#c9b48a', '#a59f94'


class Pin:
    """Loose dowel across a seam."""

    def __init__(self, axis, x, y, z, r, depth):
        self.axis, self.x, self.y, self.z, self.r, self.depth = axis, x, y, z, r, depth

    def near(self, P, room):
        d = np.abs(P - [self.x, self.y])
        return (d[:, self.axis] < self.depth + room) & (d[:, 1 - self.axis] < self.r + room)

    def touches(self, x0, x1, y0, y1):
        d = [self.r, self.r]
        d[self.axis] = self.depth
        return x0 < self.x + d[0] and x1 > self.x - d[0] and y0 < self.y + d[1] and y1 > self.y - d[1]

    def bore(self, fit):
        a, b, k = [self.x, self.y, self.z], [self.x, self.y, self.z], self.depth + .4
        a[self.axis] -= k
        b[self.axis] += k
        return rod(self.r + fit, a, b)


def seam_pins(T):
    """Up to two dowels on each side shared by two tiles, where the ground is thick enough."""
    ground, out, bare = T.surface(), [], 0
    for axis, seams, cross in ((0, T.tiles_x, T.tiles_y), (1, T.tiles_y, T.tiles_x)):
        for v in seams[1:-1]:
            for lo, hi in zip(cross, cross[1:]):
                q = np.arange(lo + 10, hi - 10 + 1e-6, 1.5)
                if not len(q):
                    continue
                for r, depth in ((2., 8.), (1.5, 6.)):
                    ok, z = _seats(T, ground, axis, v, q, r, depth)
                    if ok.any():
                        break
                if not ok.any():
                    P = np.zeros((len(q), 2))
                    P[:, axis], P[:, 1 - axis] = v, q
                    bare += bool((ground(P) > 0).any())
                    continue
                c, hz = q[ok], z[ok]
                pick = [int(len(c) * .15), int(len(c) * .85)] if c[-1] - c[0] > 6 * r else [len(c) // 2]
                for i in dict.fromkeys(min(k, len(c) - 1) for k in pick):
                    x, y = (v, c[i]) if axis == 0 else (c[i], v)
                    out.append(Pin(axis, float(x), float(y), float(hz[i]), r, depth))
    if bare:
        T.notes.append(f'In {bare} giunzion{"e" if bare == 1 else "i"} il bordo è troppo sottile per le spine: unisci le tessere con la colla.')
    return out


def _seats(T, ground, axis, v, q, r, depth):
    low, ok = np.full(len(q), np.inf), np.ones(len(q), bool)
    for d in np.linspace(-depth - 1.5, depth + 1.5, 7):
        for e in (-r - 1.4, 0, r + 1.4):
            P = np.empty((len(q), 2))
            P[:, axis], P[:, 1 - axis] = v + d, q + e
            low = np.minimum(low, ground(P))
            if T.cave:
                ok &= ~T.cave.near(P[:, 0], P[:, 1], .5)
            if T.rails:
                ok &= ~T.rails.near(P, .5)
    return ok & (low >= 2 * r + 3.2), np.minimum(low / 2, 14.)


class HillParts:
    """Everything decided before any solid: joints and trees. ``build`` makes the pieces."""

    def __init__(self, T, grove, fits, wood=None):
        self.T, self.fits = T, fits
        self.nx, self.ny = len(T.tiles_x) - 1, len(T.tiles_y) - 1
        if T.cave and T.cave.c.lid and self.nx * self.ny > 1:
            raise ValueError('Il tetto sollevabile funziona se la grotta sta in un pezzo solo: riducila, usa un piatto più grande o togli la divisione in tessere.')
        if T.rails and T.cave and T.cave.c.lid:
            raise ValueError('Con i binari sopra la collina il tetto sollevabile non si può fare: toglilo.')
        self.pins = seam_pins(T)
        self.sites = sites(grove, T, self.pins, fits, wood)
        if len(self.sites) < grove.count:
            T.notes.append(f'Ci stanno {len(self.sites)} alberi su {grove.count}: riduci distanza o altezza, oppure allarga la collina.')

    def build(self, what):
        T, out, n = self.T, [], self.nx * self.ny
        color, press = COLORS[T.h.surface], self.fits.get('press')
        for i in range(self.nx):
            for j in range(self.ny):
                k = i * self.ny + j
                progress.report(k, n, f'{what}: pezzo {k + 1} di {n}')
                box = T.tiles_x[i], T.tiles_x[i + 1], T.tiles_y[j], T.tiles_y[j + 1]
                s = T.tile_solid(i, j)
                if s is None:
                    continue
                if T.cave:
                    s = self._cave(s, *box)
                if T.rails:
                    s = self._rails(s, *box)
                    if s is None:                                       # the track takes the whole tile
                        continue
                cuts = [q.bore(press) for q in self.pins if q.touches(*box)]
                here = [q for q in self.sites if box[0] < q.x < box[1] and box[2] < q.y < box[3]]
                cuts += [cylinder(q.sizes.foot + press, q.low - q.sizes.peg - .3, q.high + 30, (q.x, q.y)) for q in here]
                # bushes grow from the ground: each one gets a level seat in the slope
                cuts += [cylinder(q.sizes.reach + .5, q.low, q.high + 30, (q.x, q.y)) for q in here if q.sizes.low]
                if T.h.hollow:
                    cuts += hollow_cells(T, *box, here, self.pins)
                s = cut(s, cuts, 'fori e vuoti della collina')
                for m, q in enumerate(sorted(s.Solids(), key=lambda q: -q.Volume())):
                    if m and q.Volume() < 60:                               # crumbs left by the cave
                        continue
                    out.append(part(what + (f' · {len(out) + 1}' if n > 1 or m else ''), q, color, 'scenery_ground'))
        if not out:
            raise ValueError('La pista copre tutta la collina: falla più grande o spostala.')
        self._surfaces(out)
        if T.cave and T.cave.c.lid:
            out = self._lid(out, what, color)
        return out + self._dowels() + self._portals() + self._trees()

    def _cave(self, s, x0, x1, y0, y1):
        """Rocks of the mouth, then the free passage through everything, then what grows inside it."""
        c = self.T.cave
        if not hasattr(self, '_tools'):
            self._tools = c.boulders(), c.cutter(max(self.T.a, self.T.b) + 20), c.spikes()

        def inside(q):
            b = q.BoundingBox()
            return b.xmin > x0 + .01 and b.xmax < x1 - .01 and b.ymin > y0 + .01 and b.ymax < y1 - .01
        rocks, hollow, spikes = self._tools
        b = hollow.BoundingBox()
        if b.xmax > x0 and b.xmin < x1 and b.ymax > y0 and b.ymin < y1:
            s = cut(fuse(s, [r for r in rocks if inside(r)], 'rocce dell’ingresso'), [hollow], 'grotta')
        return fuse(s, [k for k in spikes if inside(k)], 'stalagmiti')

    def _rails(self, s, x0, x1, y0, y1):
        """Tunnels, passages and room for the supports."""
        def over(q):
            b = q.BoundingBox()
            return b.xmax > x0 and b.xmin < x1 and b.ymax > y0 and b.ymin < y1
        tools = [q for q in self.T.rails.tools()[1] if over(q)]
        if tools and not _bool('cut', s, tools).Solids():
            return None
        return cut(s, tools, 'passaggio dei binari')

    def _portals(self):
        from .rails import arch
        out, made = [], {}
        for p, turn, z, lift, sec in self.T.rails.tools()[0] if self.T.rails else []:
            key = round(sec.a, 2), round(sec.H, 2), round(lift, 2)
            if key not in made:
                made[key] = arch(sec, lift)
            q = part('Portale della galleria', made[key], STONE, 'scenery_portal', (*p, z), [90, 0, 0])
            q['rotation'] = [0, 0, math.radians(turn)]
            q['assembly_pose']['rotation'] = list(q['rotation'])
            out.append(q)
        return out

    def _surfaces(self, out):
        """Pads and cave floor offered to «Appoggia»: rectangles in the frame of the piece that holds them."""
        T, c = self.T, self.T.cave
        flat = [(r.label, r.c, *((r.w / 2 ** .5,) * 2 if r.shape == 'round' else _upright(r)), r.z) for r in T.pads
                if not T._moved(r, np.vstack([r.outline(3.), [r.c]])).any()]
        if c and c.floor > 0 and not c.c.lid:
            a = c.half_max * .7
            flat.append(('Dentro la grotta', c.world(c.centre(), 0.), 2 * a, 2 * a, c.floor))
        for label, q, w, d, z in flat:
            for p in out:
                b = p['_shape'].BoundingBox()
                if b.xmin <= q[0] <= b.xmax and b.ymin <= q[1] <= b.ymax:
                    area = (q[0] - w / 2, q[0] + w / 2, q[1] - d / 2, q[1] + d / 2)
                    p.setdefault('snap_faces', []).append(dict(face='+Z', label=label, inset=0., area=[round(float(v), 3) for v in area], level=round(float(z), 3)))
                    break
        for p in out:
            p['ground'] = True                                                  # anything can be laid on it, slopes included

    def _lid(self, out, what, color):
        """Cut level with the top of the walls; the vault lifts off, centred by its pins."""
        import cadquery as cq
        T, c = self.T, self.T.cave
        z = round(c.floor + max(c.sec.spring, .25 * c.sec.H), 3)
        s, r, up = out[0]['_shape'], 2., min(5., z - 1.6)
        q = np.arange(-1, 1.001, .02)
        X, Y = np.meshgrid(q * T.a, q * T.b)
        P = np.column_stack([X.ravel(), Y.ravel()])
        ok = np.ones(len(P), bool)
        for a in np.linspace(0, 2 * math.pi, 9)[:-1]:
            e = P + (r + 1.6) * np.array([math.cos(a), math.sin(a)])
            su, uu = c.frame(e[:, 0], e[:, 1])
            ok &= (T.surface()(e) > z + up + 1.6) & (su > .5) & ((np.abs(uu) > c.half(np.clip(su, 0, c.length)) + c.rough + .4) | (su > c.length + .5))
        P = P[ok]
        if len(P) < 2 or up < 2.5:
            raise ValueError('Per il tetto sollevabile serve più roccia intorno alla grotta: aumenta lo spessore minimo (8 mm o più) o l’altezza dell’ingresso.')
        pick = [P[np.argmax(np.hypot(*P.T))]]
        for _ in range(3):
            d = np.min([np.hypot(*(P - k).T) for k in pick], axis=0)
            if d.max() < 12:
                break
            pick.append(P[np.argmax(d)])
        big = 4 * max(T.a, T.b) + 100
        low = common(s, cq.Solid.makeBox(big, big, z + 50, cq.Vector(-big / 2, -big / 2, -50)), 'base della grotta')
        top = common(s, cq.Solid.makeBox(big, big, 900, cq.Vector(-big / 2, -big / 2, z)), 'tetto della grotta')
        keep = max(top.Solids(), key=lambda k: k.Volume())
        if sum(k.Volume() for k in top.Solids()) > 1.02 * keep.Volume():
            raise ValueError('Il tetto si dividerebbe in più pezzi: usa una sola cima e meno rugosità.')
        press, slide = self.fits.get('press'), self.fits.get('stacking')
        low = cut(low, [cylinder(r + press, z - up - .4, z + 1, k) for k in pick], 'spine del tetto')
        keep = cut(keep, [cylinder(r + slide, z - 1, z + up + .4, k) for k in pick], 'spine del tetto')
        pin = _dowel(r, 2 * up)
        parts = [part(what, max(low.Solids(), key=lambda k: k.Volume()), color, 'scenery_ground'), part('Tetto sollevabile', keep, color, 'scenery_lid')]
        for p in parts:
            p['ground'] = True
        T.notes.append('Il tetto si toglie sollevandolo: incolla le spine solo nella base.')
        return parts + [part('Spina del tetto', pin, PIN_COLOR, 'scenery_pin', (float(k[0]), float(k[1]), z)) for k in pick]

    def _dowels(self):
        made, out = {}, []
        for q in self.pins:
            key = (q.r, q.depth)
            if key not in made:
                made[key] = _dowel(q.r, 2 * q.depth)
            p = part('Spina', made[key], PIN_COLOR, 'scenery_pin', (q.x, q.y, q.z))
            p['rotation'] = [0, math.pi / 2, 0] if q.axis == 0 else [math.pi / 2, 0, 0]
            p['assembly_pose']['rotation'] = list(p['rotation'])
            out.append(p)
        return out

    def _trees(self):
        made, out = {}, []
        for i, q in enumerate(self.sites):
            progress.report(i, len(self.sites), f'Albero {i + 1} di {len(self.sites)}')
            key = q.tree.model_dump_json()
            if key not in made:
                made[key] = trees.build(q.tree, self.fits)
            a = math.radians(q.turn)
            for p in made[key]:
                x, y, _ = p['position']
                pos = (q.x + x * math.cos(a) - y * math.sin(a), q.y + x * math.sin(a) + y * math.cos(a), q.low)
                n = part(p['name'], p['_shape'], p['color'], p['mechanical_role'], pos, p.get('print_frame'))
                n['rotation'] = [0, 0, a]
                n['assembly_pose']['rotation'] = [0, 0, a]
                out.append(n)
        return out


def _upright(r):
    """Largest upright rectangle with the same shape inside a turned one."""
    c, s = abs(r.ax[0][0]), abs(r.ax[0][1])
    k = min(r.w / (r.w * c + r.d * s), r.d / (r.w * s + r.d * c))
    return r.w * k, r.d * k


def _dowel(r, length):
    c, h = .4, length / 2
    return ring_solid([circle(r - c, -h, 24), circle(r, -h + c, 24), circle(r, h - c, 24), circle(r - c, h, 24)])
