"""Muratura realistica incisa sulle superfici delle strutture (B-rep esatto).

Le facce visibili di una struttura vengono descritte come:
    PlaneFace  faccia piana verticale o inclinata (scarpa), anche trapezia
    RevFace    fascia di rivoluzione: cilindro (torre tonda) o tronco di cono (scarpa)
    Paving     pavimento orizzontale a lastre (cortili, camminamenti, impalcati)
    Voussoirs  conci di un arco: giunti radiali dal centro dell'arco + estradosso

Regole della muratura (deterministica dal seme):
    * i ricorsi stanno su una griglia assoluta: z = k * corso, quindi i corsi
      proseguono identici da un pezzo all'altro (muro -> torre -> muro);
    * i giunti verticali sono sfalsati rispetto al corso sottostante;
    * le lunghezze delle pietre variano secondo ``size_variation`` ma sono
      sempre le stesse per lo stesso (seme, faccia, corso);
    * agli spigoli le pietre d'angolo (cantonali) alternano lunga/corta;
      ai lati delle aperture si alternano gli stipiti;
    * i giunti sono scanalature a V con smusso della pietra (``bevel``):
      stampabili senza sbalzi.
Tutti gli utensili vengono sottratti con UN solo booleano dal ``Body``.
"""
import math
import random
import cadquery as cq
from ..brep_kit import Outline, polygon, as_profile

TAU = 2 * math.pi


# ---------------------------------------------------------------------------
# vector helpers
# ---------------------------------------------------------------------------
def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def vadd(*terms):
    """vadd(p, (k, v), (k2, v2)...) -> p + k v + k2 v2."""
    p = list(map(float, terms[0]))
    for k, v in terms[1:]:
        for i in range(3):
            p[i] += k * v[i]
    return tuple(p)


def prism_uvw(body, op, origin, u, v, w, profile, height, label=''):
    """Prism of a 2D profile drawn in (u, v) at ``origin``, extruded ``height`` along ``w``.

    u and w must be orthogonal; the profile is mirrored automatically if (u, w) give
    the opposite handedness to ``v`` so the profile always lands where it is drawn.
    """
    u, v, w = unit(u), unit(v), unit(w)
    prof = as_profile(profile)
    if dot(cross(w, u), v) < 0:
        prof = prof.mapped(lambda p: (p[0], -p[1]))
    return body.prism(op, origin, w, u, prof, height, label)


# ---------------------------------------------------------------------------
# arches (exact circular arcs)
# ---------------------------------------------------------------------------
def arch_apex(a, r, spring):
    """Height of the apex of a two-centred arch (r == a: round arch)."""
    c = r - a
    return spring + math.sqrt(max(r * r - c * c, 0.))


def arch_half(a, r, spring, z):
    """Half width of the opening at height z (None above the apex)."""
    if z <= spring:
        return a
    c = r - a
    dz = z - spring
    if dz >= math.sqrt(max(r * r - c * c, 0.)):
        return None
    return math.sqrt(r * r - dz * dz) - c


def arch_profile(cu, a, r, spring, z0):
    """Exact opening outline in face coordinates (u, z): jambs from z0 + arch.

    a = half width, r = arc radius (r == a round arch, r == 2a equilateral pointed),
    centres at (cu +- (r - a), spring). Offsetting by d means (a + d, r + d).
    """
    o = Outline((cu - a, z0))
    o.line(cu + a, z0).line(cu + a, spring)
    c = r - a
    top = arch_apex(a, r, spring)
    if c < 1e-9:
        o.arc_to(cu - a, spring, (cu, spring))
    else:
        o.arc_to(cu, top, (cu - c, spring))
        o.arc_to(cu - a, spring, (cu + c, spring))
    return o.profile()


# ---------------------------------------------------------------------------
# openings (zones the masonry plan must skip)
# ---------------------------------------------------------------------------
class Rect:
    """Rectangular exclusion in face coordinates (u, z).

    ``solid``: no hole there, the wall stays flat because another piece rests on it."""

    def __init__(self, u0, u1, z0, z1, solid=False):
        self.u0, self.u1, self.z0, self.z1, self.solid = min(u0, u1), max(u0, u1), z0, z1, solid

    def intervals(self, z):
        return [(self.u0, self.u1)] if self.z0 - 1e-9 <= z <= self.z1 + 1e-9 else []


class Arch:
    """Arched opening (jambs + arch) whose voussoir ring is ``vd`` deep."""

    def __init__(self, cu, a, r, spring, z0, vd=0.):
        self.cu, self.a, self.r, self.spring, self.z0, self.vd = cu, a, r, spring, z0, vd

    def intervals(self, z):
        if z < self.z0 - 1e-9:
            return []
        if z <= self.spring:
            return [(self.cu - self.a, self.cu + self.a)]
        h = arch_half(self.a + self.vd, self.r + self.vd, self.spring, z)
        return [] if h is None else [(self.cu - h, self.cu + h)]


def _merge(iv):
    iv = sorted(i for i in iv if i[1] > i[0])
    out = []
    for a, b in iv:
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _subtract(span, holes, end_types):
    """Span minus holes -> [(s0, s1, t0, t1)] with end types ('end' kinds or 'jamb')."""
    s0, s1 = span
    segs, cur, t = [], s0, end_types[0]
    for a, b in holes:
        if b <= s0 or a >= s1:
            continue
        if a > cur + 1e-6:
            segs.append((cur, a, t, 'jamb'))
        cur, t = max(cur, b), 'jamb'
    if s1 > cur + 1e-6:
        segs.append((cur, s1, t, end_types[1]))
    return segs


# ---------------------------------------------------------------------------
# faces
# ---------------------------------------------------------------------------
class PlaneFace:
    """Planar face, vertical or battered, described in (u, z).

    origin: 3D point at u = 0, z = z0 on the face; u_dir horizontal along the face;
    normal outward; up = in-plane direction going up (default +Z).
    urange(z) -> (u0, u1) usable width at height z (default (0, width)).
    ext: extend course grooves past the u ends (convex corners) so they wrap.
    quoin: (parity or None) at the u0 / u1 ends: alternating long/short corner stones.
    """
    kind = 'plane'

    def __init__(self, key, origin, u_dir, normal, z0, z1, width=None, urange=None, up=(0, 0, 1),
                 ext=(False, False), ext_z=(True, True), quoin=(None, None), outer=True, depth=0.,
                 edge_lines=(False, False)):
        self.key, self.origin = key, tuple(map(float, origin))
        self.u, self.n, self.v = unit(u_dir), unit(normal), unit(up)
        self.z0, self.z1 = float(z0), float(z1)
        self.urange = urange or (lambda z, w=float(width): (0., w))
        self.ext, self.ext_z, self.quoin = ext, ext_z, quoin
        self.outer, self.depth, self.edge_lines = outer, depth, edge_lines
        self.openings = []
        self.arches = []

    def point(self, u, z):
        return vadd(self.origin, (u, self.u), ((z - self.z0) / self.v[2], self.v))

    def span(self, zl, zh):
        a0, a1 = self.urange(zl + 1e-4)
        b0, b1 = self.urange(zh - 1e-4)
        return max(a0, b0), min(a1, b1)


class RevFace:
    """Band of a surface of revolution about a vertical axis: r(z) linear (cylinder or cone)."""
    kind = 'rev'

    def __init__(self, key, center, r0, r1, z0, z1, a0=0., a1=TAU, inward=False, ext_z=(True, True),
                 outer=True, depth=0., edge_lines=(False, False)):
        self.key, self.c = key, (float(center[0]), float(center[1]))
        self.r0, self.r1, self.z0, self.z1 = float(r0), float(r1), float(z0), float(z1)
        self.a0, self.a1 = float(a0), float(a1)
        self.closed = abs(self.a1 - self.a0 - TAU) < 1e-9
        self.inward, self.ext_z, self.outer, self.depth = inward, ext_z, outer, depth
        self.edge_lines = edge_lines
        self.rref = (self.r0 + self.r1) / 2
        self.length = (self.a1 - self.a0) * self.rref
        self.openings = []
        self.quoin = (None, None)
        self.ext = (False, False)
        self.urange = lambda z: (0., self.length)
        dz, dr = self.z1 - self.z0, self.r1 - self.r0
        ln = math.hypot(dz, dr)
        self.t = (dr / ln, dz / ln)               # surface tangent in (r, z), going up
        n = (self.t[1], -self.t[0])               # outward normal in (r, z)
        self.nrm = (-n[0], -n[1]) if inward else n

    def r(self, z):
        return self.r0 + (self.r1 - self.r0) * (z - self.z0) / (self.z1 - self.z0)

    def angle(self, u):
        return self.a0 + u / self.rref

    def u_of(self, angle):
        """Arc-length coordinate of an absolute angle (wrapped into the band)."""
        d = (angle - self.a0) % TAU
        return d * self.rref

    def span(self, zl, zh):
        return 0., self.length


class Paving:
    """Horizontal flagstone floor on the rectangle [x0, x1] x [y0, y1] at height z (rows along X)."""
    kind = 'paving'

    def __init__(self, key, x0, y0, x1, y1, z, row=None, outer=False):
        self.key = key
        self.x0, self.y0, self.x1, self.y1, self.z = x0, y0, x1, y1, z
        self.row, self.outer = row, outer
        self.openings = []


class Voussoirs:
    """Voussoir joints of an arch on a vertical PlaneFace (radiating from the arch centres)."""
    kind = 'voussoirs'

    def __init__(self, face, cu, a, r, spring, vd, stones=None):
        self.face, self.cu, self.a, self.r, self.spring, self.vd, self.stones = face, cu, a, r, spring, vd, stones


# ---------------------------------------------------------------------------
# the mason: plans stones and carves them
# ---------------------------------------------------------------------------
class Mason:
    """Deterministic stone planner + groove carver for one ``Masonry`` recipe."""

    def __init__(self, masonry, stone_length=None):
        m = self.m = masonry
        st = m.style
        self.enabled = st != 'smooth' and m.joint > 0 and m.joint_depth > 0
        self.row = m.course / 2 if st == 'brick' else m.course
        self.stone = stone_length or (m.module * (1.0 if st == 'brick' else 1.5))
        var = m.size_variation
        self.var = {'brick': .04, 'rubble': max(var, .7), 'fieldstone': max(var, .7)}.get(st, var)
        k = 1.7 if st == 'rusticated' else 1.0
        self.A = m.joint / 2 + m.bevel * .55 * k          # half width at the surface
        self.B = max(m.joint * .22, .06)                   # half width at the bottom
        self.D = m.joint_depth * (1.4 if st == 'rusticated' else 1.0)
        self.E = .25                                       # tool clearance outside the surface
        self.long = self.stone * 1.25
        self.short = self.stone * .7
        self.min = max(self.stone * .4, 2.2 * self.A + .6)
        self.rough = m.roughness

    # -- randomness ---------------------------------------------------
    def rng(self, *key):
        return random.Random('|'.join(map(str, (self.m.seed,) + key)))

    # -- planning -----------------------------------------------------
    def rows(self, z0, z1):
        k0 = math.floor(z0 / self.row + 1e-6) + 1
        out = []
        k = k0
        while k * self.row < z1 - 1e-6:
            if k * self.row > z0 + 1e-6:
                out.append(k * self.row)
            k += 1
        return out

    def _end(self, t, k, start, room):
        if t in (None, 'free'):
            return 0.
        if t == 'jamb':
            longp = (k % 2 == 0) == start
        else:
            longp = (k + t) % 2 == 0
        ln = self.long if longp else self.short
        return min(ln, room * .45)

    def _fill(self, rng, s0, s1, t0, t1, k, prev):
        L = s1 - s0
        if L < self.min * 1.6:
            return []
        first = self._end(t0, k, True, L)
        last = self._end(t1, k, False, L)
        best, best_score = [], -1.
        for attempt in range(6):
            i0, i1 = s0 + first, s1 - last
            js = [i0] if first else []
            span = i1 - i0
            if span >= self.min:
                n = max(1, round(span / (self.stone * (1 + .25 * (rng.random() - .5)))))
                w = [max(.4, 1 + self.var * .85 * (2 * rng.random() - 1)) for _ in range(n)]
                acc, tot = 0., sum(w)
                for x in w[:-1]:
                    acc += x
                    js.append(i0 + span * acc / tot)
            if last:
                js.append(i1)
            js = [j for j in js if s0 + self.min * .8 < j < s1 - self.min * .8]
            score = min((abs(j - p) for j in js for p in prev), default=1e9)
            if score > best_score:
                best, best_score = js, score
            if score > .3 * self.stone:
                break
        return best

    def _holes(self, face, zl, zh):
        iv = []
        for i in range(7):
            z = zl + (zh - zl) * (i + .5) / 7 if 0 < i < 6 else (zl + 1e-3 if i == 0 else zh - 1e-3)
            for o in face.openings:
                iv += o.intervals(z)
        return _merge(iv)

    def plan(self, face):
        """-> (bands, lines): bands = [(zl, zh, k, segs, joints)], lines = [(z, [(u0,u1,end0,end1)])]."""
        rows = self.rows(face.z0, face.z1)
        bounds = [face.z0] + rows + [face.z1]
        bands, prev = [], []
        closed = getattr(face, 'closed', False)
        for zl, zh in zip(bounds, bounds[1:]):
            k = math.floor(zl / self.row + 1e-6)
            rng = self.rng(face.key, k)
            holes = self._holes(face, zl, zh)
            joints, segs = [], []
            if closed and not holes:
                C = face.length
                o = rng.random() * self.stone
                n = max(3, round(C / self.stone))
                w = [max(.4, 1 + self.var * .85 * (2 * rng.random() - 1)) for _ in range(n)]
                tot, acc = sum(w), 0.
                js = []
                for x in w:
                    js.append((o + C * acc / tot) % C)
                    acc += x
                if prev:  # rotate the ring to stagger against the course below
                    best, bs = 0., -1
                    for t in range(8):
                        sh = self.stone * t / 8
                        sc = min(abs(((j + sh) - p + C / 2) % C - C / 2) for j in js for p in prev)
                        if sc > bs:
                            best, bs = sh, sc
                    js = [(j + best) % C for j in js]
                joints = sorted(js)
                segs = [(0., C, 'ring', 'ring')]
            elif closed:
                C = face.length
                start = holes[0][0]
                unwrapped = [(a - start, b - start) for a, b in holes] + [(C, C)]
                cur = holes[0][1] - start
                for a, b in unwrapped[1:]:
                    if a > cur + 1e-6:
                        s0, s1 = cur + start, a + start
                        segs.append((s0, s1, 'jamb', 'jamb'))
                        joints += [j % C for j in self._fill(rng, s0, s1, 'jamb', 'jamb', k,
                                                             [p + (C if p < start else 0) for p in prev])]
                    cur = max(cur, b)
            else:
                span = face.span(zl, zh)
                segs = _subtract(span, holes, face.quoin)
                for s0, s1, t0, t1 in segs:
                    joints += self._fill(rng, s0, s1, t0, t1, k, prev)
            bands.append((zl, zh, k, segs, joints))
            prev = joints
        lines = []
        zs = list(rows)
        if face.edge_lines[0]:
            zs.insert(0, face.z0)
        if face.edge_lines[1]:
            zs.append(face.z1)
        for z in zs:
            holes = _merge([iv for o in face.openings for iv in o.intervals(z)])
            if closed:
                if not holes:
                    lines.append((z, [(0., face.length, True, True)]))
                else:
                    C = face.length
                    start = holes[0][0]
                    cur = holes[0][1]
                    segs = []
                    for a, b in holes[1:] + [(start + C, start + C)]:
                        if a > cur + 1e-6:
                            segs.append((cur, a, False, False))
                        cur = max(cur, b)
                    lines.append((z, segs))
            else:
                u0, u1 = face.urange(z + 1e-4)
                lines.append((z, [(a, b, a <= u0 + 1e-9, b >= u1 - 1e-9) for a, b, _, _ in _subtract((u0, u1), holes, (None, None))]))
        return bands, lines

    # -- stones (bill of materials) ------------------------------------
    def stones(self, face):
        """Visible stones of a face: [(length_mm, height_mm, radius_mm)]."""
        out = []
        bands, _ = self.plan(face)
        rad = face.rref if face.kind == 'rev' else 0.
        for zl, zh, k, segs, joints in bands:
            if getattr(face, 'closed', False) and segs and segs[0][2] == 'ring':
                js = sorted(joints)
                C = face.length
                for a, b in zip(js, js[1:] + [js[0] + C]):
                    out.append((b - a, zh - zl, rad))
                continue
            for s0, s1, _, _ in segs:
                cuts = [s0] + sorted(j for j in joints if s0 < j < s1) + [s1]
                out += [(b - a, zh - zl, rad) for a, b in zip(cuts, cuts[1:])]
        return out

    # -- carving -------------------------------------------------------
    def _vprofile(self, scale=1.):
        A, B, D, E = self.A * scale, self.B * scale, self.D, self.E
        return polygon([(-A - E * .8, E), (A + E * .8, E), (A, 0), (B, -D), (-B, -D), (-A, 0)])

    def _tri(self, scale=1.):
        """Sharp V (3 corners, 5 faces instead of 8): same width A at the surface and same depth D
        as the trapezoid joint, ~1.5x faster booleans with hundreds of joints."""
        A, D, E = self.A * scale, self.D, self.E
        top = A * (1 + E / D) if D > 0 else A
        return [(-top, E), (top, E), (0., -D)]

    def _vpoints(self, scale=1.):
        A, B, D, E = self.A * scale, self.B * scale, self.D, self.E
        return [(-A - E * .8, E), (A + E * .8, E), (A, 0), (B, -D), (-B, -D), (-A, 0)]

    def groove(self, body, origin, along, across, out, length, label='giunto', scale=1., tri=True):
        """V groove: profile drawn in (across, out) at ``origin``, extruded ``length`` along ``along``.

        Built straight from 3D points (always a valid convex prism, no validation pass):
        thousands of grooves per structure, this is the hot path."""
        if length <= 1e-3:
            return
        u, v, w = unit(across), unit(out), unit(along)
        o = origin
        pts = [cq.Vector(o[0] + x * u[0] + y * v[0], o[1] + x * u[1] + y * v[1], o[2] + x * u[2] + y * v[2])
               for x, y in (self._tri(scale) if tri else self._vpoints(scale))]
        face = cq.Face.makeFromWires(cq.Wire.makePolygon(pts, close=True))
        body.cuts.append((cq.Solid.extrudeLinear(face, cq.Vector(*w) * float(length)), label))
        body._shape = None

    def carve(self, body, faces):
        if not self.enabled:
            return 0
        n0 = len(body.cuts)
        for f in faces:
            getattr(self, '_carve_' + f.kind)(body, f)
        return len(body.cuts) - n0

    def _jitter(self, rng):
        return 1 + self.rough * .35 * (2 * rng.random() - 1)

    def _carve_plane(self, body, f):
        bands, lines = self.plan(f)
        ext = self.A + self.D + self.E
        across_h = f.v
        for z, segs in lines:
            for u0, u1, at0, at1 in segs:
                if at0 and f.ext[0]:
                    u0 -= ext
                if at1 and f.ext[1]:
                    u1 += ext
                self.groove(body, f.point(u0, z), f.u, across_h, f.n, u1 - u0, 'ricorso')
        for zl, zh, k, segs, joints in bands:
            rng = self.rng(f.key, 'j', k)
            a = zl - (.4 if (zl <= f.z0 + 1e-9 and f.ext_z[0]) else 0.)
            b = zh + (.4 if (zh >= f.z1 - 1e-9 and f.ext_z[1]) else 0.)
            for j in joints:
                self.groove(body, f.point(j, a), f.v, f.u, f.n, (b - a) / f.v[2], 'giunto', self._jitter(rng))
        for arch in f.arches:
            self._carve_voussoirs(body, arch)

    def _ring_profile(self, f, z):
        r = f.r(z)
        tr, tz = f.t
        nr, nz = f.nrm
        A, B, D, E = self.A, self.B, self.D, self.E
        pts = [(-A - E * .8, E), (A + E * .8, E), (A, 0), (B, -D), (-B, -D), (-A, 0)]
        return polygon([(r + s * tr + q * nr, z + s * tz + q * nz) for s, q in pts])

    def _carve_rev(self, body, f):
        bands, lines = self.plan(f)
        cx, cy = f.c
        for z, segs in lines:
            prof = self._ring_profile(f, z)
            for u0, u1, _, _ in segs:
                a0 = f.angle(u0)
                ang = math.degrees((u1 - u0) / f.rref)
                body.revolve('cut', (cx, cy, 0), (0, 0, 1), (math.cos(a0), math.sin(a0), 0), prof,
                             min(ang, 360.), 'ricorso')
        tr, tz = f.t
        nr, nz = f.nrm
        for zl, zh, k, segs, joints in bands:
            rng = self.rng(f.key, 'j', k)
            # joints stop at the lip of the course grooves (curved faces): the two grooves never
            # intersect, so no plane/cone intersection curves -> ~5x faster boolean, same look
            gap = self.A + .03
            a = zl - .4 if (zl <= f.z0 + 1e-9 and f.ext_z[0]) else (zl if zl <= f.z0 + 1e-9 else zl + gap)
            b = zh + .4 if (zh >= f.z1 - 1e-9 and f.ext_z[1]) else (zh if zh >= f.z1 - 1e-9 else zh - gap)
            if b - a <= .2:
                continue
            for j in joints:
                p = f.angle(j)
                c, s = math.cos(p), math.sin(p)
                r = f.r(a)
                origin = (cx + r * c, cy + r * s, a)
                along = (tr * c, tr * s, tz)
                across = (-s, c, 0.)
                out = (nr * c, nr * s, nz)
                self.groove(body, origin, along, across, out, (b - a) / tz, 'giunto', self._jitter(rng))

    def _carve_paving(self, body, f):
        row = f.row or self.stone * 1.3
        face = PlaneFace(f.key, (f.x0, f.y0, f.z), (1, 0, 0), (0, 0, 1), f.y0, f.y1, width=f.x1 - f.x0)
        face.openings = f.openings
        saved = self.row
        self.row = row
        try:
            bands, lines = self.plan(face)
        finally:
            self.row = saved
        # plan in (u = x - x0, "z" = y): map to the horizontal plane
        for y, segs in lines:
            for u0, u1, _, _ in segs:
                self.groove(body, (f.x0 + u0, y, f.z), (1, 0, 0), (0, 1, 0), (0, 0, 1), u1 - u0, 'lastra')
        for yl, yh, k, segs, joints in bands:
            for j in joints:
                self.groove(body, (f.x0 + j, yl, f.z), (0, 1, 0), (1, 0, 0), (0, 0, 1), yh - yl, 'lastra')

    def _carve_voussoirs(self, body, v):
        f = v.face
        A, D, E = self.A, self.D, self.E
        c = v.r - v.a
        apex_ang = math.acos(max(-1., min(1., c / v.r))) if c > 1e-9 else math.pi / 2
        outer = v.r + v.vd
        # number of voussoirs per side (keystone shared at the apex)
        arc_len = v.r * apex_ang + v.vd * .5
        per_side = v.stones or max(2, round(arc_len / (self.m.course * 1.05)))
        sides = ((+1, (v.cu - c, v.spring)), (-1, (v.cu + c, v.spring)))
        for sg, ctr in sides:
            if c < 1e-9 and sg < 0:
                pass
            # half-keystone: the top stone straddles the apex
            angs = [apex_ang * j / (per_side + .5) for j in range(0, per_side + 1)]
            for th in angs:
                dx, dz = math.cos(th) * sg, math.sin(th)
                r0, r1 = v.r - .4, outer + A * .5
                p = f.point(ctr[0] + r0 * dx, ctr[1] + r0 * dz)
                along = vadd((0, 0, 0), (dx, f.u), (dz, (0, 0, 1)))
                across = vadd((0, 0, 0), (-dz, f.u), (dx, (0, 0, 1)))
                self.groove(body, p, along, across, f.n, r1 - r0, 'concio')
            # extrados groove: annular sector at the outer radius
            w = A + .05
            a1 = apex_ang
            o = Outline((ctr[0] + sg * (outer - w), ctr[1]))
            o.line(ctr[0] + sg * (outer + w), ctr[1])
            pe = (ctr[0] + sg * (outer + w) * math.cos(a1), ctr[1] + (outer + w) * math.sin(a1))
            pi_ = (ctr[0] + sg * (outer - w) * math.cos(a1), ctr[1] + (outer - w) * math.sin(a1))
            o.arc_to(*pe, ctr, cw=sg < 0)
            o.line(*pi_)
            o.arc_to(ctr[0] + sg * (outer - w), ctr[1], ctr, cw=sg > 0)
            origin = vadd(f.point(0, 0), (E, f.n))
            prism_uvw(body, 'cut', origin, f.u, (0, 0, 1), tuple(-x for x in f.n), o.profile(), E + D, 'estradosso')
