"""Pietre in rilievo: sassi irregolari, inserti, ghiere di mattoni e intonaco scrostato.

``masonry.Mason`` incide fughe diritte; qui invece la faccia viene abbassata fino al fondo
della malta e ogni pietra è un piccolo poliedro bombato fuso al muro. Sui muri piani l'ingombro
non cresce: le pietre più alte arrivano al filo. Sulle torri tonde gli spigoli delle pietre larghe
sporgono di qualche decimo; dove appoggia un altro pezzo la faccia resta liscia, quindi incastri,
sedi e battute non cambiano.

Ordine: volumi pieni -> malta ribassata -> pietre -> aperture e incastri del corpo. Porte,
finestre e fori tagliano anche le pietre, quindi restano liberi per costruzione.

Quello che ha un altro colore (mattoni, pietre sotto l'intonaco) può uscire come pezzo a sé,
già al suo posto: sul muro resta la sede esatta (stampa a due colori).
"""
from __future__ import annotations

import math

import cadquery as cq

from . import cells as CL
from ..brep_kit import Body
from .masonry import Arch, arch_apex

ORGANIC = ('fieldstone', 'drystone', 'worn')
BRICK = '#a9573c'
EMBED = .45            # how deep a stone is rooted in the wall, mm
MIN_TRIM = 2.4         # smallest half width of an arch that gets its ring of bricks, mm


class Look:
    """Shape of the stones of one masonry style: size, bedding and rounding."""

    def __init__(self, width, height, corner, rows, rings, sink=0., variety=1., smooth=False):
        self.width, self.height, self.corner, self.rows = width, height, corner, rows   # width, height in courses
        self.rings, self.sink, self.variety, self.smooth = rings, sink, variety, smooth


# rings = (inset as a fraction of the stone radius, height as a fraction of the relief)
LOOKS = {
    'fieldstone': Look(1.8, 1.45, .21, 0., ((0, 0), (.07, .5), (.24, .86), (.56, 1)), .35, smooth=True),
    'drystone': Look(2.7, .8, .14, .72, ((0, 0), (.09, .7), (.28, 1)), .6, 1.),
    'worn': Look(2.1, 1.3, .17, .62, ((0, 0), (.07, .56), (.2, .87), (.46, 1)), .5, .95, smooth=True),
}
CHIP = Look(0, 0, .2, 0., ((0, 0), (.3, .9)), .5)               # small wedges between the stones
CUT_STONE = Look(0, 0, .04, 1., ((0, 0), (.16, 1)), .12)      # squared stones and bricks


def needed(ctx, faces):
    """True when the structure needs raised stones instead of the straight carved joints."""
    m = ctx.m
    if m.style in ORGANIC or m.plaster > 0 or (m.two_tone and m.style != 'smooth'):
        return True
    if m.inserts > 0 and m.style != 'smooth':
        return True
    return trim_kind(ctx) != 'none' and any(_ringed(ctx, f) for f in faces)


def trim_kind(ctx):
    v = str(ctx.opt('arch_trim', 'none'))
    return v if v in ('brick', 'stone') else 'none'


def _ringed(ctx, f):
    if f.kind == 'paving' or not (getattr(f, 'outer', False) or getattr(f, 'ringed', False)):
        return []
    return [o for o in f.openings if isinstance(o, Arch) and o.a >= max(MIN_TRIM, .4 * ctx.M)]


# ---------------------------------------------------------------- solids
def polyhedron(rings):
    """Closed solid from rings of n points (first = base, last = cap), edges shared by its faces.

    Consecutive rings must be parallel and similar, so every side face is planar."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeVertex
    from OCP.BRepLib import BRepLib
    from OCP.TopoDS import TopoDS_Shell, TopoDS_Solid, TopoDS_Wire
    from OCP.gp import gp_Pnt
    n = len(rings[0])
    V = [[BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex() for p in r] for r in rings]
    H = [[BRepBuilderAPI_MakeEdge(r[i], r[(i + 1) % n]).Edge() for i in range(n)] for r in V]
    S = [[BRepBuilderAPI_MakeEdge(a[i], b[i]).Edge() for i in range(n)] for a, b in zip(V, V[1:])]
    bb = BRep_Builder()

    def face(es):
        w = TopoDS_Wire()
        bb.MakeWire(w)
        for e in es:
            bb.Add(w, e)
        w.Closed(True)
        return BRepBuilderAPI_MakeFace(w, True).Face()
    faces = [face([e.Reversed() for e in reversed(H[0])]), face(H[-1])]
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append(face([H[k][i], S[k][j], H[k + 1][i].Reversed(), S[k][i].Reversed()]))
    sh = TopoDS_Shell()
    bb.MakeShell(sh)
    for f in faces:
        bb.Add(sh, f)
    sh.Closed(True)
    so = TopoDS_Solid()
    bb.MakeSolid(so)
    bb.Add(so, sh)
    BRepLib.OrientClosedSolid_s(so)
    return cq.Solid(so)


def _bool(op, shape, tools):
    """One multi-tool boolean (oriented boxes, arguments untouched)."""
    if not tools:
        return shape
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
    from OCP.TopTools import TopTools_ListOfShape
    o = BRepAlgoAPI_Cut() if op == 'cut' else BRepAlgoAPI_Fuse()
    a, t = TopTools_ListOfShape(), TopTools_ListOfShape()
    a.Append(shape.wrapped)
    for x in tools:
        t.Append(x.wrapped)
    o.SetArguments(a)
    o.SetTools(t)
    o.SetNonDestructive(True)
    o.SetUseOBB(True)
    o.Build()
    if not o.IsDone():
        raise ValueError('operazione sulle pietre non riuscita')
    return cq.Shape.cast(o.Shape())


# ---------------------------------------------------------------- where a face is in space
class Patch:
    """Local flat frame of a face: planar faces have one, curved faces one per stone."""

    def __init__(self, f, u, z):
        self.u, self.z = u, z
        if f.kind == 'plane':
            self.o, self.x, self.y, self.n = f.point(u, z), f.u, f.v, f.n
            self.kx, self.ky, self.R = 1., 1 / f.v[2], None
        else:
            a, r = f.angle(u), f.r(z)
            c, s = math.cos(a), math.sin(a)
            tr, tz = f.t
            nr, nz = f.nrm
            self.o = (f.c[0] + r * c, f.c[1] + r * s, z)
            self.x, self.y, self.n = (-s, c, 0.), (tr * c, tr * s, tz), (nr * c, nr * s, nz)
            self.kx, self.ky, self.R = r / f.rref, 1 / tz, r

    def at(self, u, z, h):
        a, b = (u - self.u) * self.kx, (z - self.z) * self.ky
        return tuple(self.o[i] + a * self.x[i] + b * self.y[i] + h * self.n[i] for i in range(3))


class Facing:
    """Stones, recesses and coloured inserts of one structure item."""

    def __init__(self, ctx):
        self.ctx, self.m, self.mason = ctx, ctx.m, ctx.mason
        m, C = self.m, ctx.C
        self.organic = m.style in ORGANIC
        self.look = LOOKS.get(m.style, CUT_STONE)
        self.joint = max(m.joint, .3)
        self.plaster = m.plaster
        top = max(.45, .2 * ctx.p)                       # never thin a merlon by more than 40 %
        self.D = min(max(m.joint_depth, .3) * (1.25 if m.style == 'fieldstone' else 1.), top)
        self.skin = min(m.plaster_depth, top * .6) if m.plaster > 0 else 0.
        if self.skin:
            self.D = min(self.D, max(.4, top - self.skin))
        self.trim = trim_kind(ctx)
        self.vd = min(max(.95 * C, 2.), 24.)
        self.round = min(max(m.bevel / .6, .5), 1.6)
        self.cuts, self.solids = [], {'stone': [], 'dark': [], 'insert': [], 'trim': []}

    # -- plan ----------------------------------------------------------
    def recipe(self, f):
        lk, C, k = self.look, self.ctx.C, self.ctx.M / (4 / 3 * self.ctx.C)
        w, h = lk.width * C * min(max(k, .6), 1.8), lk.height * C
        if f.kind == 'rev':
            w = min(w, .75 * f.rref)
        return CL.Recipe(w, h, min(1., self.m.size_variation * lk.variety), self.joint,
                         min(.34, lk.corner * (.6 + .4 * self.round)), lk.rows, lk.smooth and self.m.roughness > .05)

    def domain(self, f, pad=0.):
        """Usable part of the face in (u, z), counter-clockwise."""
        top = getattr(f, 'stone_top', None)
        z0, z1 = f.z0, min(f.z1, top) if top is not None else f.z1
        zs = [z0, z1]
        a, b, c = (f.urange(z) for z in (z0 + 1e-4, (z0 + z1) / 2, z1 - 1e-4))
        if max(abs(a[i] + c[i] - 2 * b[i]) for i in (0, 1)) > 1e-3:      # sloped or arched outline
            zs = [z0 + (z1 - z0) * i / 12 for i in range(13)]
        sp = [f.urange(min(max(z, z0 + 1e-4), z1 - 1e-4)) for z in zs]
        p = [(s[1] - pad, z) for s, z in zip(sp, zs)] + [(s[0] + pad, z) for s, z in zip(sp[::-1], zs[::-1])]
        return p if CL.area(p) > 0 else p[::-1]

    def hole(self, o, ring=0.):
        """Convex outline of an opening, with room for its ring of bricks."""
        g = .15
        if not isinstance(o, Arch):
            return [(o.u0 - g, o.z0 - g), (o.u1 + g, o.z0 - g), (o.u1 + g, o.z1 + g), (o.u0 - g, o.z1 + g)]
        a, r = o.a + ring + g, o.r + ring + g
        top = arch_apex(a, r, o.spring)
        c = r - a
        right = []
        n = 8
        for i in range(n + 1):
            z = o.spring + (top - o.spring) * math.sin(math.pi / 2 * i / n)
            right.append((math.sqrt(max(r * r - (z - o.spring) ** 2, 0)) - c, z))
        right = [(max(x, 0.), z) for x, z in right]
        z0 = o.z0 - g
        p = [(o.cu - a, z0), (o.cu + a, z0)] + [(o.cu + x, z) for x, z in right]
        return p + [(o.cu - x, z) for x, z in right[::-1] if x > 1e-6]

    def ring_cells(self, f, o):
        """Wedge bricks of the arch and flat bricks of its jambs."""
        out, j = [], min(self.joint, .8) / 2
        brick = self.trim == 'brick'
        step = (.52 if brick else 1.05) * self.ctx.C
        c = o.r - o.a
        end = math.acos(max(-1., min(1., c / o.r))) if c > 1e-9 else math.pi / 2
        n = max(2, round((o.r * end + self.vd * .5) / step))
        r0, r1 = o.r, o.r + self.vd
        for sg in (1, -1):
            cx = o.cu - sg * c
            for i in range(n + 1):
                a0, a1 = end * i / (n + .5), end * (i + 1) / (n + .5)
                if i == n:           # keystone, shared by the two sides
                    if sg < 0:
                        continue
                    h = o.spring + r0 * math.sin(end), o.spring + r1 * math.sin(math.acos(min(1., c / r1)))
                    w0, w1 = abs(cx + r0 * math.cos(a0) - o.cu), abs(cx + r1 * math.cos(a0) - o.cu)
                    zb0, zb1 = o.spring + r0 * math.sin(a0), o.spring + r1 * math.sin(a0)
                    q = [(o.cu - w0, zb0), (o.cu + w0, zb0), (o.cu + w1, zb1), (o.cu, max(h[1], zb1 + .01)), (o.cu - w1, zb1)]
                else:
                    q = [(cx + sg * r * math.cos(a), o.spring + r * math.sin(a)) for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
                    q = q if sg > 0 else q[::-1]
                out.append(q)
        z0 = max(o.z0, f.z0)
        rows = max(0, round((o.spring - z0) / step))
        for k in range(rows):
            za, zb = z0 + (o.spring - z0) * k / rows, z0 + (o.spring - z0) * (k + 1) / rows
            out += [[(u, za), (u + self.vd, za), (u + self.vd, zb), (u, zb)] for u in (o.cu + o.a, o.cu - o.a - self.vd)]
        dom = self.domain(f)
        cells = []
        for q in out:
            q = CL.inset(CL.intersect(q, dom), j)
            if len(q) >= 3 and CL.area(q) > .25 * step * self.vd:
                cells.append(CL.Cell(CL.tidy(q, .25), 'trim', q))
        return cells

    def coursed(self, f):
        """The straight stones of ``Mason.plan`` as cells (squared masonry with inserts or plaster)."""
        bands, _ = self.mason.plan(f)
        out = []
        for zl, zh, _, segs, joints in bands:
            for s0, s1, t0, _ in segs:
                js = sorted(joints)
                if t0 == 'ring':
                    cuts = js + [js[0] + s1 - s0] if js else [s0, s1]
                else:
                    if getattr(f, 'closed', False):
                        js = sorted(x for j in js for x in (j, j + f.length))
                    cuts = [s0] + [j for j in js if s0 + 1e-6 < j < s1 - 1e-6] + [s1]
                out += [[(a, zl), (b, zl), (b, zh), (a, zh)] for a, b in zip(cuts, cuts[1:]) if b - a > .8]
        return out

    def cells(self, f):
        m, rng = self.m, self.mason.rng('pietre', f.key)
        ring = _ringed(self.ctx, f) if self.trim != 'none' else []
        trims, holes = [], []
        for o in f.openings + getattr(f, 'voids', []):
            if o in ring:
                trims += self.ring_cells(f, o)
            holes.append(self.hole(o, self.vd if o in ring else 0.))
        cells, rc = [], None
        if m.style != 'smooth' or self.plaster > 0:
            dom = self.domain(f)
            if self.organic:
                rc = self.recipe(f)
                raw = CL.irregular(rng, dom, holes, rc, getattr(f, 'closed', False))
            else:
                brick = m.style == 'brick'
                rc = CL.Recipe(self.mason.stone, self.mason.row, 0., self.joint, .02 if brick else .05, 1.)
                raw = []
                for p in self.coursed(f):
                    p = CL.intersect(p, dom) if not getattr(f, 'closed', False) else p
                    for h in holes:
                        p = CL.outside(p, h) if p else p
                    if p:
                        raw.append(p)
            rough = m.roughness if self.organic else 0.
            for p in raw:
                if m.inserts > 0 and rng.random() < m.inserts:
                    cells += self.insert(rng, p, rc, rough)
                else:
                    c = CL.dress(rng, p, rc, rough)
                    if c:
                        cells.append(c)
            if self.organic and m.roughness > .15:
                cells += CL.chips(rng, raw, cells, dom, holes, rc, getattr(f, 'closed', False))
        return cells, trims, holes

    def insert(self, rng, raw, rc, rough):
        """A stone replaced by one to three courses of bricks, or by a stone of another colour."""
        if self.m.insert_kind == 'stone':
            c = CL.dress(rng, raw, rc, rough, 'insert')
            return [c] if c else []
        z0, z1 = min(z for _, z in raw), max(z for _, z in raw)
        j, high = min(rc.joint, .7), max(.52 * self.ctx.C, 1.9)
        n = min(4, int((z1 - z0) / high))
        out, lo = [], (z0 + z1 - n * high) / 2
        for k in range(n):                       # whole bricks only: as long as the cell allows, never cut to a point
            a, b = lo + k * high, lo + (k + 1) * high
            s0, s1 = CL.span(raw, a + 1e-6), CL.span(raw, b - 1e-6)
            if s0 is None or s1 is None:
                continue
            u0, u1 = max(s0[0], s1[0]), min(s0[1], s1[1])
            if u1 - u0 < 1.25 * high:
                continue
            m = max(1, round((u1 - u0) / (2.6 * high)))
            for i in range(m):
                q = [(u0 + (u1 - u0) * i / m, a), (u0 + (u1 - u0) * (i + 1) / m, a), (u0 + (u1 - u0) * (i + 1) / m, b), (u0 + (u1 - u0) * i / m, b)]
                p = CL.inset(q, j / 2)
                if len(p) >= 3:
                    out.append(CL.Cell(p, 'insert', q))
        if not out:
            c = CL.dress(rng, raw, rc, rough)
            return [c] if c else []
        return out

    # -- 3D ------------------------------------------------------------
    def stone(self, f, cell, rng, top=0., look=None, embed=EMBED):
        """Domed polyhedron of one cell; ``top`` = level of its cap from the face (<= 0)."""
        lk = look or self.look
        p = cell.poly
        c = CL.centroid(p)
        pl = Patch(f, *c)
        floor = top - self.D
        half = max(abs(u - c[0]) for u, _ in p) * pl.kx
        sag = half * half / (2 * pl.R) if pl.R else 0.
        up = -.35 * sag if not getattr(f, 'inward', False) else .5 * sag
        cap = self.D * (1 - lk.sink * self.m.roughness * rng.random())
        rin = CL.inradius(p, c)
        k = self.round
        if lk is CUT_STONE:       # same small bevel on long bricks and on big blocks
            k = min(max(.4 * self.m.bevel, .12), .28 * rin) / (.16 * rin)
        rings = [[pl.at(u, z, floor + up - embed - sag) for u, z in p]]
        a, drift = rng.random() * 2 * math.pi, 0. if lk is CUT_STONE else .45 * self.m.roughness * rng.random()
        for ins, h in lk.rings:       # the crown leans to one side: no two stones look alike
            s = 1 - min(ins * k, .75)
            d = drift * (1 - s) * rin
            rings.append([pl.at(c[0] + s * (u - c[0]) + d * math.cos(a), c[1] + s * (z - c[1]) + d * math.sin(a),
                                floor + up + h * cap) for u, z in p])
        return polyhedron(rings)

    def recess(self, f, depth):
        """Lower the whole face by ``depth``, except where another piece rests on it."""
        E = .6
        solid = [o for o in f.openings if getattr(o, 'solid', False)]
        if f.kind == 'plane':
            tools = [self.slab(Patch(f, 0., f.z0), self.spread(f, depth, E), depth, E)]
        else:
            top = getattr(f, 'stone_top', None)
            z0, z1 = f.z0, min(f.z1, top) if top is not None else f.z1
            sg = -1 if f.inward else 1
            k = 1 / abs(f.nrm[0])
            pts = []
            lo, hi = (E if f.ext_z[0] and z0 < 1e-6 else 0.), (E if f.ext_z[1] and z1 >= f.z1 - 1e-9 else 0.)
            for z, zz in ((z0, z0 - lo), (z1, z1 + hi)):
                r = f.r(z)
                pts.append(((r - sg * depth * k, zz), (r + sg * E, zz)))
            prof = [pts[0][0], pts[0][1], pts[1][1], pts[1][0]]
            a0 = 0. if f.closed else f.a0
            x = (math.cos(a0), math.sin(a0), 0)
            w = cq.Wire.makePolygon([cq.Vector(f.c[0] + r * x[0], f.c[1] + r * x[1], z) for r, z in prof], close=True)
            ax = cq.Vector(f.c[0], f.c[1], 0)
            deg = 360. if f.closed else math.degrees(f.a1 - f.a0)
            tools = [cq.Solid.revolve(cq.Face.makeFromWires(w), deg, ax, ax + cq.Vector(0, 0, 1))]
        for o in solid:
            keep = self._pad(f, o, depth)
            tools = [s for t in tools for s in _bool('cut', t, [keep]).Solids()]
        self.cuts += tools

    def spread(self, f, depth, E):
        """Outline of the face, carried past its free edges (convex corners, foot and top)."""
        p = self.domain(f)
        n = len(p) // 2
        right, left = p[:n], p[n:][::-1]
        if CL.area(p[:n] + p[n:]) < 0 or right[0][0] < left[0][0]:
            right, left = left, right
        side = depth + E
        right = [(u + (side if f.ext[1] else 0.), z) for u, z in right]
        left = [(u - (side if f.ext[0] else 0.), z) for u, z in left]
        tilt = depth * abs(f.n[2])
        lo = E if f.ext_z[0] and f.z0 < 1e-6 else tilt
        hi = E if f.ext_z[1] and right[-1][1] >= f.z1 - 1e-9 else (tilt + .02 if tilt > 1e-6 else 0.)
        for q in (right, left):
            q[0], q[-1] = (q[0][0], q[0][1] - lo), (q[-1][0], q[-1][1] + hi)
        return right + left[::-1]

    @staticmethod
    def slab(pl, poly, depth, out):
        """Prism of a (u, z) polygon from ``depth`` under the surface to ``out`` above it."""
        w = cq.Wire.makePolygon([cq.Vector(*pl.at(u, z, -depth)) for u, z in poly], close=True)
        return cq.Solid.extrudeLinear(cq.Face.makeFromWires(w), cq.Vector(*pl.n) * (depth + out))

    def _pad(self, f, o, depth):
        """Block kept at the original level behind a neighbouring wall."""
        cu, cz, w = (o.u0 + o.u1) / 2, (o.z0 + o.z1) / 2, (o.u1 - o.u0)
        pl = Patch(f, cu, min(max(cz, f.z0), f.z1))
        half = w / 2 if pl.R is None else pl.R * math.sin(min(w / 2 / f.rref, 1.5))
        h = o.z1 - o.z0 + 2
        base = tuple(pl.o[i] - (half * pl.x[i]) - (depth + 3 + (half if pl.R else 0)) * pl.n[i] for i in range(3))
        pts = [(base[0], base[1]), (base[0] + 2 * half * pl.x[0], base[1] + 2 * half * pl.x[1])]
        ln = depth + 6 + (half if pl.R else 0)
        pts += [(p[0] + ln * pl.n[0], p[1] + ln * pl.n[1]) for p in pts[::-1]]
        w = cq.Wire.makePolygon([cq.Vector(x, y, o.z0 - 1) for x, y in pts], close=True)
        return cq.Solid.extrudeLinear(cq.Face.makeFromWires(w), cq.Vector(0, 0, h - 1))

    def face(self, f):
        cells, trims, holes = self.cells(f)
        rng, tone = self.mason.rng('rilievo', f.key), self.mason.rng('toni', f.key)
        if self.plaster > 0:
            from .plaster import patches, pocket
            blobs = patches(self, f, holes)
            for b in blobs:
                self.cuts += pocket(self, f, b, self.skin + self.D)
                if b.halo is not None:         # the finish coat falls further than the coarse one under it
                    self.cuts += pocket(self, f, b.halo, .45 * self.skin)
            cells = [c for c in cells if any(b.touches(c.poly) for b in blobs)]
            top = -self.skin
        else:
            top = 0.
            if cells:
                self.recess(f, self.D)
        for c in cells:
            lk = CHIP if c.kind == 'chip' else self.look if c.kind == 'stone' or self.m.insert_kind == 'stone' else CUT_STONE
            kind = 'stone' if c.kind == 'chip' else c.kind
            dark = kind == 'stone' and self.m.two_tone and tone.random() < .3
            self.solids['dark' if dark else kind].append(self.stone(f, c, rng, top, lk))
        if trims and (self.plaster > 0 or not cells):       # flush ring let into the plaster
            self.cuts += [self._socket(f, c) for c in trims]
        for c in trims:
            self.solids['trim'].append(self.stone(f, c, rng, 0., CUT_STONE))

    def _socket(self, f, cell):
        """Pocket (joint included) of one brick of an arch let into a plain surface."""
        c = CL.centroid(cell.raw)
        pl = Patch(f, *c)
        half = max(abs(u - c[0]) for u, _ in cell.raw) * pl.kx
        sag = half * half / (2 * pl.R) if pl.R else 0.
        grow = 1 + min(self.joint, .8) / 2 / max(CL.inradius(cell.raw, c), .3) + .01
        r = [(c[0] + grow * (u - c[0]), c[1] + grow * (z - c[1])) for u, z in cell.raw]
        return polyhedron([[pl.at(u, z, -self.D - .35 * sag) for u, z in r], [pl.at(u, z, .5 + sag) for u, z in r]])


def dressed(ctx, it, split):
    """-> (wall solid, {kind: shape}) of an item with raised stones.

    ``split``: bricks (and the stones under the plaster) come back as separate coloured shapes."""
    fc = Facing(ctx)
    body, floors = it.body, Body('lastricato')
    ctx.mason.carve(floors, [f for f in it.faces if f.kind == 'paving'])
    for f in it.faces:
        if f.kind != 'paving':
            fc.face(f)
    adds = [a for a, _ in body.adds]
    core = adds[0].fuse(*adds[1:]).clean() if len(adds) > 1 else adds[0]
    core = _bool('cut', core, fc.cuts)
    apart = {}
    if split:
        kinds = [('trim', 'insert')] + ([('stone',), ('dark',)] if fc.plaster > 0 or fc.m.two_tone else [])
        apart = {k[-1]: [s for q in k for s in fc.solids[q]] for k in kinds}
        apart = {k: v for k, v in apart.items() if v}
    gone = {id(s) for v in apart.values() for s in v}
    core = _bool('fuse', core, [s for v in fc.solids.values() for s in v if id(s) not in gone])
    holes = [c for c, _ in body.cuts + floors.cuts]
    core = _bool('cut', core, holes + [s for v in apart.values() for s in v])
    for fn in body.post:
        core = fn(core)
    sol = sorted(core.Solids(), key=lambda s: -s.Volume())
    # a stone left hanging in a gap is dropped; anything bigger means the wall itself broke
    if not sol or sum(s.Volume() for s in sol[1:]) > .02 * sol[0].Volume():
        raise ValueError(f'risultato diviso in {len(sol)} solidi')
    extra = {}
    for k, v in apart.items():
        got = _bool('cut', cq.Compound.makeCompound(v), holes).Solids()
        got = [s for s in got if s.Volume() > .25]
        if got:
            extra[k] = cq.Compound.makeCompound(got)
    return sol[0], extra


PLASTER, MORTAR = '#e6dccb', '#a69c8a'
EXTRA_NAMES = {'insert': 'inserti', 'stone': 'pietre', 'dark': 'pietre scure'}


def color_of(ctx, kind):
    """Generator colour of a coloured inlay (``styles.recolor`` repaints it with the style)."""
    if kind == 'stone':
        return '#d2bd96'
    if kind == 'dark':
        return '#b5a07c'
    bricks = trim_kind(ctx) != 'stone' if trim_kind(ctx) != 'none' and not ctx.m.inserts else ctx.m.insert_kind == 'brick'
    return BRICK if bricks else '#b5a07c'
