"""Reusable stone-surface toolkit for the castle kit (exact B-rep, deterministic).

Stable public API (also meant for ``structures.py``):

Randomness
    stone_rng(*keys) -> random.Random          deterministic stream from any keys
    MixRng(common_keys, variant_keys, randomness)
        two lock-step streams; ``randomness`` = 0 gives the same draws on every
        variant, 1 fully independent draws per variant.

Exact profiles (no polygonal circles)
    soft_outline(points, radii=0, arcs=None) -> Profile2D
        closed CCW contour of lines and circular arcs (``arcs[i] = (center, ccw)``
        makes edge i->i+1 an arc); every corner gets an exact tangent fillet of
        its radius (convex and concave corners).
    sector_outline(r_in, r_out, a0, a1, gap=0, radii=0) -> Profile2D
        annular sector (angles in radians); ``gap`` offsets both side lines by
        gap/2 parallel to the radius (constant mortar joint).
    extrude(profile, origin, normal, x_dir, height) -> cq.Solid
    revolve_z(profile_rz) -> cq.Solid           (r, z) profile revolved about Z

Stone blanks and modifiers
    Blank(solid, contact=[(point, normal)], front=(0,-1,0), ...)
        exact core of one stone plus metadata: grid contact planes (never moved),
        main visible direction, interlock sites, print orientation.
    apply_modifiers(blank, modifiers, seed, variant) -> (cq.Solid, notes)
        applies a list of ``StoneModifier`` IN ORDER; a failing modifier is
        skipped with an Italian note naming it, the stone is never lost.
    default_modifiers(masonry) -> list[StoneModifier]   style-derived stack
    preset_modifiers(preset_id, masonry=None) -> list[StoneModifier]
    MODIFIERS          UI descriptions (Italian)
    MODIFIER_PRESETS   ready-made stacks ('fiabesco', 'squadrato', ...)

Low level helpers
    halfspace(point, normal, size) -> cq.Solid   cube lying beyond a plane
    chamfer_edges / fillet_edges(shape, [(edge, size)])  per-edge exact blends
    stone_color(seed, variant, base)             subtle per-variant tint

All modifiers only remove material inside the stone envelope (bossage carves the
margin around a pad that stays flush with the original face), so the stone never
grows beyond its grid cell and contact planes stay where the grid wants them.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import cadquery as cq

from ..track.builder import Profile2D, Outline, as_profile
from ...domain.castle import StoneModifier

V = cq.Vector
Z = (0., 0., 1.)


# ---------------------------------------------------------------------------
# randomness
# ---------------------------------------------------------------------------
def stone_rng(*keys) -> random.Random:
    """Deterministic RNG (str seeds use SHA-512 in CPython: stable across runs)."""
    return random.Random('|'.join(str(k) for k in keys))


class MixRng:
    """Lock-step common/variant streams mixed by ``randomness`` (0 = identical variants)."""

    def __init__(self, common_keys, variant_keys, randomness):
        self.c = stone_rng(*common_keys)
        self.v = stone_rng(*variant_keys)
        self.k = max(0., min(1., float(randomness)))

    def u(self):
        a, b = self.c.random(), self.v.random()
        return a + (b - a) * self.k

    def uniform(self, a, b):
        return a + (b - a) * self.u()

    def sign(self):
        return 1 if self.u() >= .5 else -1

    def pick(self, seq):
        seq = list(seq)
        return seq[min(len(seq) - 1, int(self.u() * len(seq)))]

    def sample(self, seq, k):
        keyed = [(self.u(), i, s) for i, s in enumerate(seq)]
        keyed.sort(key=lambda t: (t[0], t[1]))
        return [s for _, _, s in keyed[:max(0, k)]]


def stone_color(seed, variant, base='#d9c3a0'):
    """Small deterministic tint per variant (warm sandstone family)."""
    r = stone_rng('color', seed, variant)
    c = base.lstrip('#')
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    light = r.uniform(-14, 10)
    warm = r.uniform(-6, 6)
    out = [rgb[0] + light + warm, rgb[1] + light, rgb[2] + light - warm]
    return '#' + ''.join(f'{int(max(0, min(255, v))):02x}' for v in out)


# ---------------------------------------------------------------------------
# small vector helpers
# ---------------------------------------------------------------------------
def _v(a):
    if isinstance(a, V):
        return V(a.x, a.y, a.z)
    return V(float(a[0]), float(a[1]), float(a[2]))


def face_point(face):
    """A point on the face at the centre of its UV box (safe for closed surfaces)."""
    from OCP.BRep import BRep_Tool
    u0, u1, v0, v1 = face._uvBounds()
    p = BRep_Tool.Surface_s(face.wrapped).Value((u0 + u1) / 2, (v0 + v1) / 2)
    return V(p.X(), p.Y(), p.Z())


def _unit(a):
    a = _v(a)
    n = a.Length
    return a / n if n > 1e-12 else V(0, 0, 1)


def _frame_of(normal):
    """(U, Vv) tangent axes for an outward normal: U horizontal when possible."""
    n = _unit(normal)
    if abs(n.z) < .95:
        u = V(0, 0, 1).cross(n).normalized()
    else:
        u = V(1, 0, 0)
        u = (u - n * u.dot(n)).normalized()
    return u, n.cross(u).normalized()


def place_local(shape, origin, normal, x_dir):
    """Map a shape built in a local frame (Z = normal) into world coordinates."""
    from OCP.gp import gp_Ax3, gp_Pnt, gp_Dir, gp_Trsf
    ax = gp_Ax3(gp_Pnt(*_v(origin).toTuple()), gp_Dir(*_unit(normal).toTuple()), gp_Dir(*_unit(x_dir).toTuple()))
    t = gp_Trsf()
    t.SetTransformation(ax)
    t.Invert()
    return shape._apply_transform(t)


def halfspace(point, normal, size):
    """Cube of edge ``size`` lying on the +normal side of the plane through ``point``."""
    s = float(size)
    box = cq.Solid.makeBox(s, s, s, V(-s / 2, -s / 2, 0))
    u, _ = _frame_of(normal)
    return place_local(box, point, normal, u)


# ---------------------------------------------------------------------------
# exact profiles
# ---------------------------------------------------------------------------
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _add(a, b, k=1.):
    return (a[0] + b[0] * k, a[1] + b[1] * k)


def _len(a):
    return math.hypot(a[0], a[1])


def _nrm(a):
    n = _len(a)
    return (a[0] / n, a[1] / n) if n > 1e-12 else (1., 0.)


def _crs(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _left(d):
    return (-d[1], d[0])


class _Elem:
    """A contour edge: straight segment or circular arc (with travel sense)."""

    def __init__(self, a, b, arc=None):
        self.a, self.b = a, b
        self.arc = arc          # (center, ccw) or None
        if arc:
            self.c, self.ccw = arc[0], bool(arc[1])
            self.r = _len(_sub(a, self.c))

    def tangent(self, p):
        if not self.arc:
            return _nrm(_sub(self.b, self.a))
        rad = _nrm(_sub(p, self.c))
        t = _left(rad)
        return t if self.ccw else (-t[0], -t[1])

    def offset(self, s):
        """Element offset by signed distance s to the left of travel."""
        if not self.arc:
            n = _left(_nrm(_sub(self.b, self.a)))
            return ('line', _add(self.a, n, s), _nrm(_sub(self.b, self.a)))
        return ('circle', self.c, self.r - s if self.ccw else self.r + s)

    def foot(self, q):
        if not self.arc:
            d = _nrm(_sub(self.b, self.a))
            return _add(self.a, d, _dot(_sub(q, self.a), d))
        return _add(self.c, _nrm(_sub(q, self.c)), self.r)

    def length(self):
        if not self.arc:
            return _len(_sub(self.b, self.a))
        a0 = math.atan2(self.a[1] - self.c[1], self.a[0] - self.c[0])
        a1 = math.atan2(self.b[1] - self.c[1], self.b[0] - self.c[0])
        sw = (a1 - a0) % (2 * math.pi) if self.ccw else (a0 - a1) % (2 * math.pi)
        return self.r * sw


def _intersect(o1, o2, near):
    """Intersection of two offset curves closest to ``near``."""
    cands = []
    if o1[0] == 'line' and o2[0] == 'line':
        p, d = o1[1], o1[2]
        q, e = o2[1], o2[2]
        den = _crs(d, e)
        if abs(den) > 1e-12:
            t = _crs(_sub(q, p), e) / den
            cands.append(_add(p, d, t))
    elif o1[0] == 'circle' and o2[0] == 'circle':
        c1, r1, c2, r2 = o1[1], o1[2], o2[1], o2[2]
        dd = _len(_sub(c2, c1))
        if 1e-12 < dd <= r1 + r2 + 1e-9 and dd >= abs(r1 - r2) - 1e-9:
            a = (r1 * r1 - r2 * r2 + dd * dd) / (2 * dd)
            h = math.sqrt(max(0., r1 * r1 - a * a))
            ex = _nrm(_sub(c2, c1))
            m = _add(c1, ex, a)
            cands += [_add(m, _left(ex), h), _add(m, _left(ex), -h)]
    else:
        ln, ci = (o1, o2) if o1[0] == 'line' else (o2, o1)
        p, d = ln[1], ln[2]
        c, r = ci[1], ci[2]
        f = _sub(p, c)
        b = _dot(f, d)
        disc = b * b - (_dot(f, f) - r * r)
        if disc >= -1e-12:
            s = math.sqrt(max(0., disc))
            cands += [_add(p, d, -b + s), _add(p, d, -b - s)]
    if not cands:
        return None
    return min(cands, key=lambda q: _len(_sub(q, near)))


def soft_outline(points, radii=0., arcs=None) -> Profile2D:
    """Closed CCW contour with exact fillets.

    ``points``  vertices (CCW).  ``arcs``  {edge index: (center, ccw)}: edge i goes
    from points[i] to points[i+1] along that circle.  ``radii``  scalar or per-vertex
    fillet radius; clamped so a fillet never eats more than ~45 % of an edge.
    """
    pts = [(float(x), float(y)) for x, y in points]
    n = len(pts)
    if n < 3:
        raise ValueError('Contorno con meno di 3 vertici')
    arcs = arcs or {}
    rs = list(radii) if isinstance(radii, (list, tuple)) else [float(radii)] * n
    els = [_Elem(pts[i], pts[(i + 1) % n], arcs.get(i)) for i in range(n)]
    t_in, t_out, fil = [None] * n, [None] * n, [None] * n
    for i in range(n):
        e_in, e_out = els[i - 1], els[i]
        p = pts[i]
        r = max(0., rs[i])
        ti, to = e_in.tangent(p), e_out.tangent(p)
        turn = _crs(ti, to)
        cosang = max(-1., min(1., _dot(ti, to)))
        if r > 1e-6 and abs(turn) > 1e-6:
            half = (math.pi - math.acos(cosang)) / 2   # half interior angle
            lim = .45 * min(e_in.length(), e_out.length())
            r = min(r, lim * math.tan(max(half, 1e-3)))
        if r <= 1e-6 or abs(turn) < 1e-6:
            t_in[i] = t_out[i] = p
            continue
        side = 1. if turn > 0 else -1.
        ctr = _intersect(e_in.offset(side * r), e_out.offset(side * r), p)
        if ctr is None:
            t_in[i] = t_out[i] = p
            continue
        t_in[i], t_out[i] = e_in.foot(ctr), e_out.foot(ctr)
        fil[i] = (ctr, turn < 0)
    o = Outline(t_out[0])
    for i in range(n):
        e = els[i]
        j = (i + 1) % n
        end = t_in[j]
        if e.arc:
            if math.dist(o.cur, end) > 1e-7:
                o.arc_to(*end, e.c, cw=not e.ccw)
        else:
            o.line(*end)
        if fil[j] is not None and math.dist(o.cur, t_out[j]) > 1e-7:
            o.arc_to(*t_out[j], fil[j][0], cw=fil[j][1])
    return Profile2D('outline', list(o.edges))


def polygon_area(pts):
    return .5 * sum(_crs(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))


def sector_outline(r_in, r_out, a0, a1, gap=0., radii=0.) -> Profile2D:
    """Annular sector a0..a1 (rad, CCW) with side lines offset by gap/2 (parallel joints)."""
    h = gap / 2

    def side(a, sgn):
        d = (math.cos(a), math.sin(a))
        nrm = _left(d)
        off = (nrm[0] * h * sgn, nrm[1] * h * sgn)
        # point on offset line at radius r: off + t d with |.| = r
        def at(r):
            t = math.sqrt(max(0., r * r - h * h))
            return (off[0] + d[0] * t, off[1] + d[1] * t)
        return at
    s0, s1 = side(a0, 1), side(a1, -1)
    pts = [s0(r_in), s0(r_out), s1(r_out), s1(r_in)]
    return soft_outline(pts, radii, {1: ((0., 0.), True), 3: ((0., 0.), False)})


def extrude(profile, origin, normal, x_dir, height) -> cq.Solid:
    normal, x_dir = _unit(normal), _unit(x_dir)
    plane = cq.Plane(origin=tuple(map(float, origin)), xDir=x_dir.toTuple(), normal=normal.toTuple())
    face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
    return cq.Solid.extrudeLinear(face, normal * float(height))


def revolve_z(profile_rz) -> cq.Solid:
    """Revolve an (r, z) profile 360 degrees about the world Z axis."""
    plane = cq.Plane(origin=(0, 0, 0), xDir=(1, 0, 0), normal=(0, -1, 0))
    face = cq.Face.makeFromWires(as_profile(profile_rz).wire(plane))
    return cq.Solid.revolve(face, 360, V(0, 0, 0), V(0, 0, 1))


# ---------------------------------------------------------------------------
# exact edge blends with per-edge sizes
# ---------------------------------------------------------------------------
def _blend(shape, items, chamfer):
    from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet, BRepFilletAPI_MakeChamfer
    mk = (BRepFilletAPI_MakeChamfer if chamfer else BRepFilletAPI_MakeFillet)(shape.wrapped)
    for e, size in items:
        if size > 1e-4:
            mk.Add(float(size), e.wrapped)     # edges of an already added chain are ignored
    mk.Build()
    if not mk.IsDone():
        raise ValueError('raccordo non riuscito')
    out = cq.Shape.cast(mk.Shape())
    return _one(out)


def chamfer_edges(shape, items):
    return _blend(shape, items, True)


def fillet_edges(shape, items):
    return _blend(shape, items, False)


def _one(shape):
    solids = shape.Solids() if hasattr(shape, 'Solids') else []
    if len(solids) != 1 or not solids[0].isValid() or solids[0].Volume() <= 1e-6:
        raise ValueError('geometria non valida o divisa')
    return solids[0]


# ---------------------------------------------------------------------------
# blank
# ---------------------------------------------------------------------------
@dataclass
class Blank:
    """Exact stone core + metadata.

    solid       core solid in assembly orientation (Z up; z = 0 = bed of the course)
    contact     grid contact planes [(point, outward normal)]: faces lying on them are
                never re-surfaced by modifiers (unless faces='all')
    front       outward direction of the main visible face (None = every visible face)
    depth_limit maximum depth of surface cuts (keeps material behind thin parts)
    sites       interlock sites, see bricks.py (keys: top, bottom, tongue, radial)
    print_rot   list of (axis, degrees) applied for the print layout
    """
    solid: cq.Solid
    contact: list = field(default_factory=list)
    front: tuple | None = (0., -1., 0.)
    depth_limit: float = 2.
    sites: dict = field(default_factory=dict)
    print_rot: list = field(default_factory=list)
    name: str = 'Pietra'
    height: float = 0.
    extra: dict = field(default_factory=dict)
    _faces: list | None = None

    # -- face roles on the core ----------------------------------------
    def is_contact(self, face):
        if face.geomType() != 'PLANE':
            return False
        c = face.Center()
        n = face.normalAt(c)
        for p, pn in self.contact:
            pn = _unit(pn)
            if n.dot(pn) > .999 and abs((c - _v(p)).dot(pn)) < 1e-4:
                return True
        return False

    def faces(self):
        """[(face, role, is_front)] for the core; role in contact/visible."""
        if self._faces is None:
            out = []
            for f in self.solid.Faces():
                role = 'contact' if self.is_contact(f) else 'visible'
                n = f.normalAt()
                front = self.front is None or n.dot(_unit(self.front)) > .7
                out.append((f, role, front and role == 'visible'))
            self._faces = out
        return self._faces

    def face_ok(self, f, which):
        """Is a face (of the core or of a modified shape) addressed by ``which``?

        Contact faces are only addressed by 'all'; faces created by earlier
        modifiers count as visible.
        """
        if which == 'all':
            return True
        if self.is_contact(f):
            return False
        try:
            n = f.normalAt()
        except Exception:
            return which == 'visible'
        if which == 'front':
            return self.front is None or n.dot(_unit(self.front)) > .7
        if which == 'top':
            return n.z > .7
        return True

    def select(self, which, allow_contact=False):
        """Core faces addressed by a modifier ``faces`` value (area >= 1 mm2)."""
        if allow_contact is False and which == 'all':
            which = 'visible'
        return [f for f in self.solid.Faces() if f.Area() >= 1. and self.face_ok(f, which)]


# ---------------------------------------------------------------------------
# topology helpers on the current shape
# ---------------------------------------------------------------------------
def _edge_faces(shape):
    m = {}
    for f in shape.Faces():
        for e in f.Edges():
            m.setdefault(e, []).append(f)
    return m


def _on_faces(face, ref_faces):
    """Does a face of the current shape lie on (a surface of) one of ``ref_faces``?"""
    c = face.Center()
    for rf in ref_faces:
        try:
            if rf.geomType() != face.geomType():
                continue
            if rf.geomType() == 'PLANE':
                n = rf.normalAt()
                if face.normalAt(c).dot(n) > .999 and abs((c - rf.Center()).dot(n)) < 1e-4:
                    return True
            else:
                if cq.Vertex.makeVertex(*c.toTuple()).distance(rf) < 1e-4:
                    return True
        except Exception:
            continue
    return False


def convex_edges(shape, pred):
    """Convex, non-tangent edges of ``shape`` with at least one adjacent face passing ``pred``."""
    out = []
    for e, fs in _edge_faces(shape).items():
        if len(fs) != 2 or e.Length() < .05:
            continue
        if not (pred(fs[0]) or pred(fs[1])):
            continue
        p = e.positionAt(.5)
        n1, n2 = fs[0].normalAt(p), fs[1].normalAt(p)
        if n1.dot(n2) > .995:
            continue
        if shape.isInside(p + (n1 - n2) * .03, 1e-5):
            continue      # concave
        out.append(e)
    out.sort(key=lambda e: tuple(round(c, 4) for c in e.positionAt(.5).toTuple()))
    return out


def _uv_inside(face, u, v):
    from OCP.BRepTopAdaptor import BRepTopAdaptor_FClass2d
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN
    cls = getattr(face, '_fclass', None)
    if cls is None:
        cls = BRepTopAdaptor_FClass2d(face.wrapped, 1e-6)
        face._fclass = cls
    return cls.Perform(gp_Pnt2d(u, v)) == TopAbs_IN


def face_samples(face, rng, n, margin=0., tries=40):
    """Up to n random points on a face, at least ``margin`` from its edges.

    Returns [(point, normal, U, V)] with U horizontal tangent when possible.
    """
    from OCP.BRep import BRep_Tool
    surf = BRep_Tool.Surface_s(face.wrapped)
    u0, u1, v0, v1 = face._uvBounds()
    edges = cq.Compound.makeCompound(face.Edges())
    out = []
    for _ in range(n):
        for _t in range(tries):
            u, v = rng.uniform(u0, u1), rng.uniform(v0, v1)
            if not _uv_inside(face, u, v):
                continue
            p = surf.Value(u, v)
            pt = V(p.X(), p.Y(), p.Z())
            if margin > 0 and cq.Vertex.makeVertex(*pt.toTuple()).distance(edges) < margin:
                continue
            nrm = face.normalAt(pt)
            uu, vv = _frame_of(nrm)
            out.append((pt, nrm, uu, vv))
            break
    return out


def face_frame(face):
    """Planar face: (origin, n, U, V, (umin, umax, vmin, vmax)) from its boundary."""
    n = face.normalAt()
    u, vv = _frame_of(n)
    o = face.Center()
    us, vs = [], []
    for e in face.Edges():
        for t in (0, .25, .5, .75, 1):
            p = e.positionAt(t) - o
            us.append(p.dot(u))
            vs.append(p.dot(vv))
    return o, n, u, vv, (min(us), max(us), min(vs), max(vs))


def _rect_prism(o, n, u, vv, u0, u1, v0, v1, h0, h1):
    """Box in a face frame: u in [u0,u1], v in [v0,v1], height along n in [h0,h1]."""
    poly = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    return _poly_prism(o, n, u, vv, poly, h0, h1)


def _poly_prism(o, n, u, vv, poly, h0, h1):
    pts = [o + u * a + vv * b + n * h0 for a, b in poly]
    face = cq.Face.makeFromWires(cq.Wire.makePolygon(pts, close=True))
    return cq.Solid.extrudeLinear(face, n * (h1 - h0))


def _cyl_info(face):
    """(axis point, axis dir, radius, convex) for a cylindrical face, or None."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAdaptor import GeomAdaptor_Surface
    ad = GeomAdaptor_Surface(BRep_Tool.Surface_s(face.wrapped))
    cy = ad.Cylinder()
    ax = cy.Axis()
    p0 = V(ax.Location().X(), ax.Location().Y(), ax.Location().Z())
    d = V(ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z())
    c = face_point(face)
    radial = (c - p0) - d * (c - p0).dot(d)
    convex = face.normalAt().dot(radial) > 0
    return p0, d.normalized(), cy.Radius(), convex


# ---------------------------------------------------------------------------
# modifiers
# ---------------------------------------------------------------------------
class _Ctx:
    def __init__(self, blank, shape, mod, rng, notes):
        self.blank, self.shape, self.mod, self.rng, self.notes = blank, shape, mod, rng, notes
        self.a = float(mod.amount)

    def faces(self, allow_contact=True):
        """Core faces addressed by this modifier (contact faces only with faces='all')."""
        return self.blank.select(self.mod.faces, allow_contact)

    def pred(self, face):
        return self.blank.face_ok(face, self.mod.faces)

    def size(self, lo=.6, hi=1.):
        return self.a * self.rng.uniform(lo, hi)

    def cut(self, tools):
        """Cut all tools at once; if that fails, one by one skipping the bad ones."""
        tools = [t for t in tools if t is not None]
        if not tools:
            return self.shape
        try:
            return _one(self.shape.cut(*tools).clean())
        except Exception:
            pass
        shape, bad = self.shape, 0
        for t in tools:
            try:
                shape = _one(shape.cut(t).clean())
            except Exception:
                bad += 1
        if bad == len(tools):
            raise ValueError('nessun taglio applicabile')
        return shape


def _edge_sizes(ctx, edges, lo, hi):
    """One size for all edges of a call (uniform blends are far more robust in OCC)."""
    size = min(ctx.blank.depth_limit * .9, ctx.size(lo, hi))
    return [(e, size) for e in edges]


def m_bevel(ctx, rounded=False):
    edges = convex_edges(ctx.shape, ctx.pred)
    if not edges:
        return ctx.shape
    items = _edge_sizes(ctx, edges, .7, 1.)
    blend = fillet_edges if rounded else chamfer_edges
    try:
        return blend(ctx.shape, items)
    except Exception:
        pass
    uni = min(s for _, s in items)
    for k in (.8, .5, .3):
        try:
            out = blend(ctx.shape, [(e, uni * k) for e, _ in items])
            ctx.notes.append(f'{ctx.blank.name}: {"arrotondamento" if rounded else "smusso"} ridotto a {uni * k:.2f} mm')
            return out
        except Exception:
            continue
    raise ValueError('spigoli troppo piccoli per questa misura')


def m_round(ctx):
    return m_bevel(ctx, rounded=True)


def _corner_list(ctx):
    """Convex corners of the core on the selected faces: [(point, outward)]."""
    core = ctx.blank.solid
    vf = {}
    for f in core.Faces():
        for v in f.Vertices():
            vf.setdefault(v, []).append(f)
    out = []
    for v, fs in vf.items():
        if not any(ctx.pred(f) for f in fs):
            continue
        p = V(*v.toTuple())
        normals = []
        for f in fs:
            nf = f.normalAt(p)
            if all(nf.dot(q) < .99 for q in normals):
                normals.append(nf)
        if len(normals) < 3:
            continue          # tangent junction of a fillet, not a real corner
        out_dir = V(0, 0, 0)
        for nf in normals:
            out_dir = out_dir + nf
        if out_dir.Length < 1e-6:
            continue
        out_dir = out_dir.normalized()
        if core.isInside(p + out_dir * .05, 1e-5) or not core.isInside(p - out_dir * .3, 1e-5):
            continue
        out.append((p, out_dir))
    out.sort(key=lambda t: (round(t[0].x, 4), round(t[0].y, 4), round(t[0].z, 4)))
    return out


def _tilted(rng, d, deg):
    u, vv = _frame_of(d)
    a = math.radians(rng.uniform(-deg, deg))
    b = math.radians(rng.uniform(-deg, deg))
    return (d + u * math.tan(a) + vv * math.tan(b)).normalized()


def m_chip_corners(ctx):
    corners = _corner_list(ctx)
    if not corners:
        return ctx.shape
    k = min(len(corners), ctx.mod.count)
    tools = []
    lim = ctx.blank.depth_limit
    for p, d in ctx.rng.sample(corners, k):
        size = min(ctx.size(.55, 1.), lim * .8)
        dirn = _tilted(ctx.rng, d, 22)
        if ctx.rng.u() < .55:     # conchoidal scoop (rounded wedge)
            R = size * ctx.rng.uniform(1.1, 1.6)
            tools.append(cq.Solid.makeSphere(R, p + dirn * (R - size), angleDegrees1=-90, angleDegrees2=90))
        else:                     # flat broken facet
            tools.append(halfspace(p - dirn * size * .75, dirn, size * 6))
    return ctx.cut(tools)


def _edge_list(ctx):
    """Convex straight/arc edges of the core on the selected faces: [(edge, f1, f2)]."""
    out = []
    core = ctx.blank.solid
    for e, fs in _edge_faces(core).items():
        if len(fs) != 2 or e.Length() < 1.:
            continue
        if not any(ctx.pred(f) for f in fs):
            continue
        p = e.positionAt(.5)
        n1, n2 = fs[0].normalAt(p), fs[1].normalAt(p)
        if n1.dot(n2) > .995 or core.isInside(p + (n1 - n2) * .03, 1e-5):
            continue
        out.append((e, fs[0], fs[1]))
    out.sort(key=lambda t: tuple(round(c, 4) for c in t[0].positionAt(.5).toTuple()))
    return out


def m_chip_edges(ctx):
    edges = _edge_list(ctx)
    if not edges:
        return ctx.shape
    tot = sum(e.Length() for e, _, _ in edges)
    tools = []
    for _ in range(ctx.mod.count):
        x = ctx.rng.u() * tot
        for e, f1, f2 in edges:
            if x <= e.Length():
                break
            x -= e.Length()
        t = ctx.rng.uniform(.12, .88)
        p = e.positionAt(t)
        b = (f1.normalAt(p) + f2.normalAt(p)).normalized()
        b = _tilted(ctx.rng, b, 18)
        d = min(ctx.size(.45, .9), ctx.blank.depth_limit)
        if ctx.rng.u() < .6:   # flake scar: flat fracture bounded by a sphere
            R = ctx.size(1.4, 2.4) + d
            ball = cq.Solid.makeSphere(R, p, angleDegrees1=-90, angleDegrees2=90)
            tools.append(_one(ball.intersect(halfspace(p - b * d, _tilted(ctx.rng, b, 25), 4 * R)).clean()))
        else:
            R = ctx.size(.9, 1.6) + d
            tools.append(cq.Solid.makeSphere(R, p + b * (R - d), angleDegrees1=-90, angleDegrees2=90))
    return ctx.cut(tools)


def _planar_visible(ctx):
    return [f for f in ctx.blank.select(ctx.mod.faces if ctx.mod.faces != 'all' else 'visible', False)
            if f.geomType() == 'PLANE']


def _cyl_visible(ctx):
    out = []
    for f in ctx.blank.select(ctx.mod.faces if ctx.mod.faces != 'all' else 'visible', False):
        if f.geomType() == 'CYLINDER':
            info = _cyl_info(f)
            if abs(info[1].z) > .999:
                out.append((f, info))
    return out


def _pad_planar(ctx, f, depth):
    o, n, u, vv, (u0, u1, v0, v1) = face_frame(f)
    w, h = u1 - u0, v1 - v0
    if min(w, h) < 2.5:
        return None, None
    m = min(max(.35, depth * .5), .15 * min(w, h)) * ctx.rng.uniform(.8, 1.25)
    slab = cq.Solid.extrudeLinear(f.outerWire().translate(n * .05), [w_.translate(n * .05) for w_ in f.innerWires()], n * -(depth + .05))
    try:
        cands = []
        for dd in (-m, m):
            ws = f.outerWire().offset2D(dd, 'arc')
            if len(ws) == 1:
                cands.append((cq.Face.makeFromWires(ws[0]).Area(), ws[0]))
        if not cands:
            return None, None
        area, base = min(cands, key=lambda t: t[0])
        if area >= f.Area():
            return None, None
    except Exception:
        return None, None
    shift = u * ctx.rng.uniform(-.25, .25) * m + vv * ctx.rng.uniform(-.25, .25) * m
    base = base.translate(n * -(depth + .05) + shift)
    taper = ctx.rng.uniform(40, 55)
    if 2 * (depth + .05) * math.tan(math.radians(taper)) > .7 * (min(w, h) - 2 * m):
        taper = 25
    pad = None
    for tp in (taper, -taper):      # the taper sign depends on the wire orientation: keep the shrinking one
        cand = cq.Solid.extrudeLinear(base, [], n * (depth + .05), taper=tp)
        tops = [fc for fc in cand.Faces() if fc.geomType() == 'PLANE' and abs((fc.Center() - o).dot(n)) < 1e-3]
        if cand.isValid() and tops and tops[0].Area() < cq.Face.makeFromWires(base).Area():
            pad = cand
            break
    if pad is None:
        return None, None
    top = [e for e in pad.Edges() if abs((e.positionAt(.5) - o).dot(n)) < 1e-3]
    r = min(depth * ctx.rng.uniform(1.2, 2.), .18 * min(w, h))
    try:
        pad = fillet_edges(pad, [(e, r) for e in top])
    except Exception:
        pass
    pad = _one(pad.intersect(_face_slab(f, depth + .5, 0.)).clean())   # never beyond the face
    return slab, pad


def _sector_solid(r0, r1, a0, a1, z0, z1):
    return extrude(sector_outline(r0, r1, a0, a1), (0, 0, z0), (0, 0, 1), (1, 0, 0), z1 - z0)


def _cyl_range(f, p0=None):
    """(a0, a1, z0, z1) of a Z-axis cylindrical face, angles in world radians (a1 - a0 = span)."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAdaptor import GeomAdaptor_Surface
    cy = GeomAdaptor_Surface(BRep_Tool.Surface_s(f.wrapped)).Cylinder()
    loc = cy.Position().Location()
    u0, u1, v0, v1 = f._uvBounds()
    fp = face_point(f)
    mid = math.atan2(fp.y - loc.Y(), fp.x - loc.X())
    bb = f.BoundingBox()
    return mid - (u1 - u0) / 2, mid + (u1 - u0) / 2, bb.zmin, bb.zmax


def m_bossage(ctx):
    shape = ctx.shape
    depth = min(ctx.size(.75, 1.), ctx.blank.depth_limit)
    done = False
    for f in _planar_visible(ctx):
        slab, pad = _pad_planar(ctx, f, depth)
        if slab is None:
            continue
        shape = _one(shape.cut(slab).clean())
        shape = _one(shape.fuse(pad).clean())
        done = True
    for f, (p0, d, R, convex) in _cyl_visible(ctx):
        if not convex or abs(p0.x) + abs(p0.y) > 1e-6:
            continue
        a0, a1, z0, z1 = _cyl_range(f, p0)
        if a1 - a0 > 1.9 * math.pi:
            continue
        h = z1 - z0
        m = min(max(.55, depth * 1.1), .22 * min(h, R * (a1 - a0)))
        ring = _sector_solid(R - depth, R + 1, a0 - .3, a1 + .3, z0 - 1, z1 + 1)
        pad = _sector_solid(R - depth - .05, R, a0 + m / R, a1 - m / R, z0 + m, z1 - m)
        outer = [e for e in pad.Edges() if abs(math.hypot(e.positionAt(.5).x, e.positionAt(.5).y) - R) < 1e-3]
        try:
            pad = fillet_edges(pad, [(e, min(depth * .7, .2 * h)) for e in outer])
        except Exception:
            pass
        shape = _one(shape.cut(ring).clean())
        shape = _one(shape.fuse(pad).clean())
        done = True
    if not done:
        ctx.notes.append('bugnato: nessuna faccia piana o cilindrica adatta')
    return shape


def _face_slab(f, back, front=.5):
    """Prism over a planar face footprint, from ``back`` inside to ``front`` outside."""
    n = f.normalAt()
    outer = f.outerWire().translate(n * -back)
    inner = [w.translate(n * -back) for w in f.innerWires()]
    return cq.Solid.extrudeLinear(outer, inner, n * (back + front))


def _localize(tool, f, back):
    """Restrict a (halfspace-like) tool to the footprint of face f; None if empty."""
    if f.geomType() != 'PLANE':
        return tool
    try:
        out = tool.intersect(_face_slab(f, back)).clean()
        solids = out.Solids()
        if not solids or sum(x.Volume() for x in solids) < 1e-6:
            return None
        return out
    except Exception:
        return None


def _dome_tool(f, sag, rng):
    """Tool that turns a face into a gently domed (spherical) surface.

    The sphere touches the original face near its centre, so the stone never grows;
    the face edges recede by about ``sag`` (corners slightly more). The tool is
    limited to the face footprint, so other parts of the stone are untouched.
    """
    back = 1.6 * sag + .2
    if f.geomType() == 'PLANE':
        o, n, u, vv, (u0, u1, v0, v1) = face_frame(f)
        c = .5 * math.hypot(u1 - u0, v1 - v0)
        o = o + u * (rng.uniform(-.12, .12) * (u1 - u0)) + vv * (rng.uniform(-.12, .12) * (v1 - v0))
        region = _face_slab(f, back)
    else:
        p0, d, R, convex = _cyl_info(f)
        if not convex or abs(d.z) < .999 or abs(p0.x) + abs(p0.y) > 1e-6:
            return None
        a0, a1, z0, z1 = _cyl_range(f, p0)
        if a1 - a0 > 1.9 * math.pi:
            return None
        o = face_point(f)
        n = f.normalAt()
        c = .5 * math.hypot(R * (a1 - a0), z1 - z0)
        region = _sector_solid(R - back, R + .5, a0, a1, z0, z1)
    if c < 1.:
        return None
    Rs = (c * c + sag * sag) / (2 * sag)
    return region.cut(cq.Solid.makeSphere(Rs, o - n * Rs, angleDegrees1=-90, angleDegrees2=90))


def m_erode(ctx):
    """Weathered stone: rounded edges, domed faces, a few shallow hollows."""
    shape = ctx.shape
    edges = convex_edges(shape, ctx.pred)
    r = min(ctx.blank.depth_limit * .8, ctx.size(.75, 1.))
    if edges:
        for k in (1., .6, .35):
            try:
                shape = fillet_edges(shape, [(e, r * k) for e in edges])
                break
            except Exception:
                continue
    sag = min(ctx.size(.6, 1.), ctx.blank.depth_limit * .5)
    faces = _major(_clean_faces(ctx, [f for f in ctx.faces(False) if f.geomType() in ('PLANE', 'CYLINDER')]), 4, .3)
    tools = [t for t in (_dome_tool(f, sag, ctx.rng) for f in faces) if t is not None]
    ctx.shape = shape
    shape = ctx.cut(tools) if tools else shape
    ctx.shape = shape
    tools = []
    for f in ctx.faces(False):
        for p, n, u, vv in face_samples(f, ctx.rng, ctx.mod.count // 3, margin=ctx.a):
            R = ctx.a * ctx.rng.uniform(4, 7)
            d = min(ctx.a * ctx.rng.uniform(.08, .2), ctx.blank.depth_limit * .3)
            tools.append(cq.Solid.makeSphere(R, p + n * (R - d), angleDegrees1=-90, angleDegrees2=90))
    return ctx.cut(tools)


def m_pits(ctx):
    tools = []
    faces = [f for f in ctx.faces(False)]
    if not faces:
        return ctx.shape
    for _ in range(ctx.mod.count):
        f = ctx.rng.pick(faces)
        d = ctx.size(.55, 1.)
        for p, n, u, vv in face_samples(f, ctx.rng, 1, margin=d * .7):
            r = d / 2
            if ctx.rng.u() < .75:
                tools.append(cq.Solid.makeSphere(r, p + n * (r * ctx.rng.uniform(.2, .55)), angleDegrees1=-90, angleDegrees2=90))
            else:
                depth = min(r * 1.2, ctx.blank.depth_limit * .6)
                tools.append(cq.Solid.makeCylinder(r * .8, depth + .2, p + n * .2, n * -1))
    return ctx.cut(tools)


def m_tool_marks(ctx):
    tools = []
    depth = min(max(ctx.a, .05), ctx.blank.depth_limit * .4)
    for f in ctx.faces(False):
        cyl = f.geomType() == 'CYLINDER'
        if f.geomType() not in ('PLANE', 'CYLINDER'):
            continue
        theta = math.radians(ctx.rng.uniform(25, 65) * ctx.rng.sign())
        for p, n, u, vv in face_samples(f, ctx.rng, ctx.mod.count, margin=.4):
            if cyl:
                d = vv
            else:
                th = theta + math.radians(ctx.rng.uniform(-6, 6))
                d = u * math.cos(th) + vv * math.sin(th)
            r = max(.35, depth * ctx.rng.uniform(3, 5))
            ln = ctx.rng.uniform(1.5, 4.) * max(1., r)
            c = p + n * (r - depth * ctx.rng.uniform(.7, 1.))
            a = c - d * (ln / 2)
            stroke = cq.Solid.makeCylinder(r, ln, a, d)
            caps = [cq.Solid.makeSphere(r, a, angleDegrees1=-90, angleDegrees2=90),
                    cq.Solid.makeSphere(r, a + d * ln, angleDegrees1=-90, angleDegrees2=90)]
            tools.append(stroke.fuse(*caps).clean())
    return ctx.cut(tools)


def m_crack(ctx):
    tools = []
    faces = [f for f in ctx.faces(False) if f.geomType() in ('PLANE', 'CYLINDER')]
    if not faces:
        return ctx.shape
    depth = min(max(ctx.a, .2), ctx.blank.depth_limit * .7)
    for _ in range(ctx.mod.count):
        f = ctx.rng.pick(faces)
        smp = face_samples(f, ctx.rng, 1, margin=.8)
        if not smp:
            continue
        p, n, u, vv = smp[0]
        size = math.sqrt(f.Area())
        if f.geomType() == 'CYLINDER':
            size = min(size, 2 * math.sqrt(depth * 2 * _cyl_info(f)[2]))
        total = size * ctx.rng.uniform(.35, .7)
        nseg = 3
        ang = ctx.rng.uniform(0, 2 * math.pi)
        pts2 = [(0., 0.)]
        for _k in range(nseg):
            ang += math.radians(ctx.rng.uniform(-40, 40))
            step = total / nseg * ctx.rng.uniform(.7, 1.3)
            x, y = pts2[-1]
            pts2.append((x + step * math.cos(ang), y + step * math.sin(ang)))
        cx = sum(q[0] for q in pts2) / len(pts2)
        cy = sum(q[1] for q in pts2) / len(pts2)
        pts2 = [(q[0] - cx, q[1] - cy) for q in pts2]
        o = Outline(pts2[0])
        for k in range(1, len(pts2) - 1):
            seg = min(math.dist(pts2[k - 1], pts2[k]), math.dist(pts2[k], pts2[k + 1]))
            try:
                o.fillet_to(pts2[k], pts2[k + 1], seg * .35)
            except ValueError:
                o.line(*pts2[k])
        o.line(*pts2[-1])
        plane = cq.Plane(origin=p.toTuple(), xDir=u.toTuple(), normal=n.toTuple())
        path = Profile2D('outline', o.edges).wire(plane)
        w = depth * ctx.rng.uniform(.5, .8)

        def tri(t, sc):
            q = path.positionAt(t)
            T = path.tangentAt(t).normalized()
            B = n.cross(T).normalized()
            pts = [q + B * (w * sc / 2) + n * .15, q - B * (w * sc / 2) + n * .15, q - n * (depth * sc)]
            return cq.Wire.makePolygon(pts, close=True)
        try:
            sw = cq.Solid.sweep_multi([tri(0, .12), tri(.35, 1.), tri(.7, .7), tri(1, .12)], path, True, False, None)
            sw = _one(sw)
            if sw.Volume() <= 0:
                continue
            tools.append(sw)
        except Exception:
            continue
    return ctx.cut(tools)


def _side_wedge(o, n, u, vv, bounds, side, w_bot, w_top, k=1.6):
    """Halfspace removing a wedge along a lateral edge of a planar face.

    On the face the edge moves inward by w_bot (bottom) .. w_top (top); the cut
    closes to nothing at depth k * width, so it reads as a wider, deeper joint.
    """
    u0, u1, v0, v1 = bounds
    ue = u0 if side < 0 else u1
    s_ = -side
    p1 = o + u * (ue + s_ * w_bot) + vv * v0
    p2 = o + u * (ue + s_ * w_top) + vv * v1
    p3 = o + u * ue + vv * v0 - n * (k * max((w_bot + w_top) / 2, .05))
    nn = (p2 - p1).cross(p3 - p1)
    if nn.dot(u * side) < 0:
        nn = nn * -1
    span = max(u1 - u0, v1 - v0)
    return halfspace(p1, nn.normalized(), 3 * span + 10)


def m_taper(ctx):
    tools = []
    for f in _planar_visible(ctx):
        o, n, u, vv, bd = face_frame(f)
        u0, u1, v0, v1 = bd
        if abs(n.z) > .3 or v1 - v0 < 1.5 or u1 - u0 < 2.5:
            continue
        for side in (-1, 1):
            a = min(ctx.size(.5, 1.), (u1 - u0) * .15)
            top = ctx.rng.u() < .8          # usually narrower at the top
            base = a * ctx.rng.uniform(0., .25)
            tools.append(_localize(_side_wedge(o, n, u, vv, bd, side, base if top else a, a if top else base), f, 2 * a + .5))
    return ctx.cut(tools)


def _major(faces, k=4, frac=.25):
    """Largest faces only (at most k, each >= frac of the largest)."""
    if not faces:
        return []
    big = max(f.Area() for f in faces)
    faces = sorted((f for f in faces if f.Area() >= frac * big), key=lambda f: -f.Area())
    return faces[:k]


def m_warp(ctx):
    tools = []
    faces = _major(_clean_faces(ctx, _planar_visible(ctx)))
    n_planes = max(1, min(4, ctx.mod.count, 5 // max(1, len(faces))))
    for f in faces:
        o, n, u, vv, (u0, u1, v0, v1) = face_frame(f)
        span = max(u1 - u0, v1 - v0)
        for _k in range(n_planes):
            ang = ctx.rng.uniform(0, 2 * math.pi)
            g = u * math.cos(ang) + vv * math.sin(ang)
            corners = [o + u * a + vv * b for a in (u0, u1) for b in (v0, v1)]
            ss = [(c - o).dot(g) for c in corners]
            smin, smax = min(ss), max(ss)
            S = smax - smin
            start = smin + S * ctx.rng.uniform(.15, .55) * (0 if n_planes == 1 else 1)
            q = o + g * start
            amt = min(ctx.size(.5, 1.), ctx.blank.depth_limit * .6)
            N = (n + g * (amt / max(1e-6, smax - start))).normalized()
            tools.append(_localize(halfspace(q, N, span * 3 + 10), f, amt * 2 + .5))
    for f, (p0, d, R, convex) in _cyl_visible(ctx):
        amt = min(ctx.size(.5, 1.), ctx.blank.depth_limit * .6)
        a0, a1, z0, z1 = _cyl_range(f, p0)
        mid = (a0 + a1) / 2 + ctx.rng.uniform(-.5, .5) * (a1 - a0)
        off = V(math.cos(mid), math.sin(mid), 0) * (-amt if convex else amt)
        if convex:
            ring = cq.Solid.makeCylinder(R + 50, z1 - z0 + 2, p0 + off + V(0, 0, z0 - 1)).cut(
                cq.Solid.makeCylinder(R, z1 - z0 + 2, p0 + off + V(0, 0, z0 - 1)))
        else:
            ring = cq.Solid.makeCylinder(R, z1 - z0 + 2, p0 + off + V(0, 0, z0 - 1))
        tools.append(_one(ring) if hasattr(ring, 'Solids') else ring)
    return ctx.cut(tools)


def _clean_faces(ctx, faces):
    """Faces whose visible neighbours meet them at >= ~80 deg (an inset leaves no ledge)."""
    em = _edge_faces(ctx.blank.solid)
    out = []
    for f in faces:
        n = f.normalAt()
        ok = True
        for e in f.Edges():
            for g in em.get(e, []):
                if g.isSame(f) or ctx.blank.is_contact(g):
                    continue
                if g.normalAt(e.positionAt(.5)).dot(n) > .2:
                    ok = False
        if ok:
            out.append(f)
    return out


def m_size_jitter(ctx):
    tools = []
    for f in _clean_faces(ctx, _planar_visible(ctx)):
        o, n, u, vv, bd = face_frame(f)
        u0, u1, v0, v1 = bd
        d = min(ctx.size(.3, 1.), ctx.blank.depth_limit * .5)
        tools.append(_localize(halfspace(o - n * d, n, 3 * max(u1 - u0, v1 - v0) + 10), f, d + .5))
    for f, (p0, d, R, convex) in _cyl_visible(ctx):
        a0, a1, z0, z1 = _cyl_range(f, p0)
        dd = min(ctx.size(.3, 1.), ctx.blank.depth_limit * .5)
        if a1 - a0 > 1.9 * math.pi:
            ring = cq.Solid.makeCylinder(R + 1, z1 - z0 + 2, p0 + V(0, 0, z0 - 1)).cut(
                cq.Solid.makeCylinder(R - dd, z1 - z0 + 2, p0 + V(0, 0, z0 - 1))) if convex else \
                cq.Solid.makeCylinder(R + dd, z1 - z0 + 2, p0 + V(0, 0, z0 - 1))
            tools.append(ring)
            continue
        if convex:
            tools.append(_sector_solid(R - dd, R + 1, a0 - .3, a1 + .3, z0 - 1, z1 + 1))
        else:
            tools.append(_sector_solid(max(.1, R - 1), R + dd, a0 - .3, a1 + .3, z0 - 1, z1 + 1))
    return ctx.cut(tools)


_FUNCS = {
    'bevel': m_bevel, 'round_edges': m_round, 'chip_corners': m_chip_corners,
    'chip_edges': m_chip_edges, 'bossage': m_bossage, 'erode': m_erode, 'crack': m_crack,
    'tool_marks': m_tool_marks, 'pits': m_pits, 'taper': m_taper, 'warp': m_warp,
    'size_jitter': m_size_jitter,
}


def apply_modifiers(blank: Blank, modifiers, seed, variant):
    """Apply the modifier stack in order; failures are skipped with a note."""
    shape = blank.solid
    notes = []
    for k, mod in enumerate(modifiers or []):
        if isinstance(mod, dict):
            mod = StoneModifier.model_validate(mod)
        if not mod.enabled or mod.amount <= 0:
            continue
        rng = MixRng(('mod', seed, k, mod.kind, mod.seed_offset),
                     ('mod', seed, 'v', variant, k, mod.kind, mod.seed_offset), mod.randomness)
        ctx = _Ctx(blank, shape, mod, rng, notes)
        label = MODIFIER_LABELS.get(mod.kind, mod.kind)
        try:
            out = _one(_FUNCS[mod.kind](ctx))
            if mod.kind not in ('bossage',) and out.Volume() < .7 * shape.Volume():
                raise ValueError('toglierebbe troppo materiale')
            shape = out
        except Exception as e:  # never lose the stone for one effect
            notes.append(f'{blank.name}: modificatore «{label}» saltato ({str(e)[:60] or type(e).__name__})')
    return shape, notes


# ---------------------------------------------------------------------------
# UI catalogue and presets
# ---------------------------------------------------------------------------
MODIFIERS = [
    dict(kind='bevel', label='Smusso degli spigoli', count=False,
         description='Taglia gli spigoli a 45°: crea la fuga fra le pietre.',
         amount=dict(min=0, max=3, step=.1, unit='mm', default=.6)),
    dict(kind='round_edges', label='Spigoli arrotondati', count=False,
         description='Arrotonda gli spigoli come una pietra consumata dal tempo.',
         amount=dict(min=0, max=3, step=.1, unit='mm', default=.8)),
    dict(kind='chip_corners', label='Angoli scheggiati', count=True,
         description='Rompe alcuni angoli con schegge tonde o piatte.',
         amount=dict(min=0, max=4, step=.1, unit='mm', default=1.2)),
    dict(kind='chip_edges', label='Tacche sugli spigoli', count=True,
         description='Piccole scheggiature lungo gli spigoli in vista.',
         amount=dict(min=0, max=3, step=.1, unit='mm', default=.7)),
    dict(kind='bossage', label='Bugnato (faccia bombata)', count=False,
         description='Faccia in rilievo e bombata, con una cornice ribassata attorno.',
         amount=dict(min=0, max=3, step=.1, unit='mm', default=.8)),
    dict(kind='erode', label='Erosione', count=True,
         description='Ammorbidisce la sagoma e scava leggere conche: pietra antica.',
         amount=dict(min=0, max=3, step=.1, unit='mm', default=.8)),
    dict(kind='crack', label='Crepe', count=True,
         description='Crepe sottili che si assottigliano alle estremità.',
         amount=dict(min=0, max=2, step=.05, unit='mm (profondità)', default=.5)),
    dict(kind='tool_marks', label='Segni di scalpello', count=True,
         description='Solchi leggeri lasciati dallo scalpello sulla faccia.',
         amount=dict(min=0, max=1, step=.02, unit='mm (profondità)', default=.15)),
    dict(kind='pits', label='Buchi e porosità', count=True,
         description='Piccoli buchi tondi come nel tufo o nell\'arenaria.',
         amount=dict(min=0, max=3, step=.1, unit='mm (diametro)', default=.8)),
    dict(kind='taper', label='Pietra un po\' trapezia', count=False,
         description='Restringe la faccia in vista verso l\'alto (fughe irregolari).',
         amount=dict(min=0, max=2, step=.05, unit='mm per lato', default=.3)),
    dict(kind='warp', label='Faccia a spacco (sfaccettata)', count=True,
         description='Faccia non piana, divisa in piccole sfaccettature come la pietra spaccata.',
         amount=dict(min=0, max=2, step=.05, unit='mm', default=.35)),
    dict(kind='size_jitter', label='Misure leggermente diverse', count=False,
         description='Ogni pietra appare un po\' più piccola o più grande (solo la faccia in vista).',
         amount=dict(min=0, max=1.5, step=.05, unit='mm', default=.3)),
]
MODIFIER_LABELS = {m['kind']: m['label'] for m in MODIFIERS}


def _m(kind, amount, count=3, randomness=.6, faces='visible', seed_offset=0):
    return dict(kind=kind, amount=round(float(amount), 3), count=int(count), randomness=randomness,
                faces=faces, seed_offset=seed_offset)


def _preset_stack(pid, bevel=.6, rough=.5, scale=1.):
    b = max(.2, bevel) * scale
    r = max(0., min(1., rough))
    if pid == 'liscio':
        return [_m('bevel', b, randomness=.2)]
    if pid == 'squadrato':
        return [_m('bevel', b), _m('size_jitter', .15 + .2 * r), _m('warp', .1 + .25 * r, count=1),
                _m('chip_corners', (1. + 1.2 * r) * scale, count=round(1 + 2 * r)),
                _m('tool_marks', .1 + .08 * r, count=round(2 + 4 * r))]
    if pid == 'bugnato':
        return [_m('bossage', (.6 + .6 * r) * scale, randomness=.4), _m('round_edges', b * .8),
                _m('chip_corners', (.9 + 1. * r) * scale, count=round(1 + 2 * r)),
                _m('chip_edges', (.5 + .5 * r) * scale, count=round(1 + 3 * r))]
    if pid == 'rustico':
        return [_m('erode', (.7 + .6 * r) * scale + b * .3, count=3), _m('warp', (.25 + .35 * r) * scale, count=3),
                _m('chip_corners', (1. + 1. * r) * scale, count=round(1 + 2 * r)),
                _m('chip_edges', (.6 + .5 * r) * scale, count=round(2 + 3 * r)),
                _m('pits', (.6 + .5 * r) * scale, count=round(1 + 4 * r))]
    if pid == 'mattone':
        return [_m('round_edges', b * .6, randomness=.3), _m('size_jitter', .15 + .15 * r),
                _m('chip_edges', (.4 + .4 * r) * scale, count=round(1 + 2 * r)),
                _m('pits', (.4 + .3 * r) * scale, count=round(1 + 3 * r))]
    # 'fiabesco': tumbled sandstone of the reference dioramas
    return [_m('erode', (.6 + .6 * r) * scale + b * .3, count=0, randomness=.5),
            _m('warp', (.18 + .25 * r) * scale, count=2),
            _m('size_jitter', (.12 + .2 * r) * scale),
            _m('chip_corners', (1. + 1.2 * r) * scale, count=round(1 + 2.5 * r)),
            _m('chip_edges', (.5 + .5 * r) * scale, count=round(1 + 2 * r)),
            _m('pits', (.5 + .4 * r) * scale, count=round(r * 3))]


MODIFIER_PRESETS = [
    dict(id='fiabesco', label='Castello fiabesco',
         description='Arenaria «burattata»: faccia bombata e spaccata, spigoli morbidi, angoli scheggiati, ogni pietra un po\' diversa.'),
    dict(id='squadrato', label='Conci squadrati',
         description='Pietra tagliata a squadra con smusso netto, segni di scalpello e qualche scheggia.'),
    dict(id='bugnato', label='Bugnato',
         description='Faccia in rilievo bombata con cornice: stile rinascimentale e rocche.'),
    dict(id='rustico', label='Pietra rustica',
         description='Pietra grezza, sfaccettata e consumata, con buchi e scheggiature.'),
    dict(id='mattone', label='Mattone antico',
         description='Spigoli leggermente arrotondati, piccole tacche e porosità.'),
    dict(id='liscio', label='Liscio',
         description='Solo smusso degli spigoli: pulito e veloce da stampare.'),
]
_STYLE_PRESET = {'ashlar': 'fiabesco', 'smooth': 'liscio', 'rusticated': 'bugnato',
                 'rubble': 'rustico', 'brick': 'mattone', 'fieldstone': 'rustico', 'drystone': 'rustico', 'worn': 'fiabesco'}


def preset_modifiers(preset_id, masonry=None):
    bevel = masonry.bevel if masonry else .6
    rough = masonry.roughness if masonry else .5
    scale = (masonry.module / 8.) ** .5 if masonry else 1.
    if preset_id not in {p['id'] for p in MODIFIER_PRESETS}:
        raise ValueError(f'Preset modificatori sconosciuto: {preset_id}')
    return [StoneModifier.model_validate(d) for d in _preset_stack(preset_id, bevel, rough, scale)]


def default_modifiers(masonry):
    """Modifier stack derived from the masonry style (used when modifiers is None)."""
    return preset_modifiers(_STYLE_PRESET.get(masonry.style, 'fiabesco'), masonry)


for _p in MODIFIER_PRESETS:
    _p['modifiers'] = _preset_stack(_p['id'])
