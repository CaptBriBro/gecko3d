"""Exact B-rep builder shared by every track family (OpenCascade via CadQuery).

No polygonal approximations: circles are true circles, rounded corners are true
tangent arcs, rails are circles swept along splines, non-circular sections are
swept with an auxiliary spine so they follow banking and twist exactly.

Coordinates used by families:
    section plane  (u, v)  u = left lateral, v = up of the deck   (frame.l, frame.u)
    deck plane     (w, u)  w = along track,  u = left lateral     (frame.t, frame.l)
    local piece    (x, y, z) world-like coordinates of the part
A ``Body`` collects added and removed solids and fuses them once at the end.
"""
import math
from math import cos, sin, radians
import cadquery as cq
from .path import Frame
from .. import progress as _progress

EPS = .02


# ---------------------------------------------------------------------------
# 2D profiles
# ---------------------------------------------------------------------------
class Profile2D:
    """Closed planar contour: circle, polygon or segments + circular arcs."""

    def __init__(self, kind, data):
        self.kind, self.data = kind, data

    def wire(self, plane: cq.Plane) -> cq.Wire:
        w = plane.toWorldCoords
        if self.kind == 'circle':
            cu, cv, r = self.data
            return cq.Wire.assembleEdges([cq.Edge.makeCircle(r, w((cu, cv)), plane.zDir)])
        if self.kind == 'polygon':
            pts = [w(p) for p in self.data]
            return cq.Wire.makePolygon(pts + [pts[0]])
        edges = []
        for e in self.data:
            if e[0] == 'line':
                edges.append(cq.Edge.makeLine(w(e[1]), w(e[2])))
            else:
                _, a, m, b = e
                edges.append(cq.Edge.makeThreePointArc(w(a), w(m), w(b)))
        return cq.Wire.assembleEdges(edges)

    def mapped(self, fn):
        """Apply a 2D point map (used for reflections / offsets)."""
        if self.kind == 'circle':
            cu, cv, r = self.data
            u, v = fn((cu, cv))
            return Profile2D('circle', (u, v, r))
        if self.kind == 'polygon':
            return Profile2D('polygon', [fn(p) for p in self.data])
        out = []
        for e in self.data:
            out.append((e[0], *[fn(p) for p in e[1:]]))
        return Profile2D('outline', out)


def _check_size(part, label, **dims):
    """Clear Italian error instead of an OpenCascade construction error for non-positive sizes."""
    for k, v in dims.items():
        if not float(v) > 1e-6:
            what = {'diameter': 'diametro', 'radius': 'raggio', 'height': 'lunghezza'}.get(k, k)
            raise ValueError(f'{part}: «{label or "elemento"}» ha {what} non valido ({float(v):.3f} mm): '
                             'le misure scelte non lasciano spazio (riduci lo spessore o aumenta la dimensione)')


def circle(r, cu=0., cv=0.):
    if not r > 1e-6:
        raise ValueError(f'Foro o profilo circolare con raggio non valido ({float(r):.3f} mm): '
                         'le misure scelte non lasciano spazio (riduci lo spessore o aumenta la dimensione)')
    return Profile2D('circle', (float(cu), float(cv), float(r)))


def polygon(pts):
    pts = [(float(u), float(v)) for u, v in pts]
    if len(pts) < 3:
        raise ValueError('Profilo poligonale con meno di 3 punti')
    return Profile2D('polygon', pts)


def as_profile(shape):
    return shape if isinstance(shape, Profile2D) else polygon(shape)


class Outline:
    """Pen-style exact contour of segments and circular arcs."""

    def __init__(self, start):
        self.start = self.cur = (float(start[0]), float(start[1]))
        self.edges = []

    def line(self, u, v):
        end = (float(u), float(v))
        if math.dist(end, self.cur) > 1e-7:
            self.edges.append(('line', self.cur, end))
        self.cur = end
        return self

    def arc_to(self, u, v, center, cw=False):
        """Circular arc to (u, v) around ``center`` (CCW unless ``cw``)."""
        cu, cv = center
        r = math.dist(self.cur, center)
        if abs(math.dist((u, v), center) - r) > 1e-5 * max(1, r):
            raise ValueError('Arco: estremi non equidistanti dal centro')
        a0 = math.atan2(self.cur[1] - cv, self.cur[0] - cu)
        a1 = math.atan2(v - cv, u - cu)
        sw = (a1 - a0) % (2 * math.pi)
        if cw:
            sw -= 2 * math.pi
        am = a0 + sw / 2
        mid = (cu + r * cos(am), cv + r * sin(am))
        end = (float(u), float(v))
        self.edges.append(('arc', self.cur, mid, end))
        self.cur = end
        return self

    def fillet_to(self, corner, end, r):
        """Line toward ``corner`` then turn toward ``end`` with a tangent arc of radius r."""
        p0, c, p1 = self.cur, corner, end
        d0 = math.dist(p0, c)
        d1 = math.dist(c, p1)
        a = ((p0[0] - c[0]) / d0, (p0[1] - c[1]) / d0)
        b = ((p1[0] - c[0]) / d1, (p1[1] - c[1]) / d1)
        cosang = max(-1, min(1, a[0] * b[0] + a[1] * b[1]))
        half = math.acos(cosang) / 2
        if r <= 1e-6 or half < 1e-4 or abs(half - math.pi / 2) < 1e-6:
            return self.line(*c)
        t = r / math.tan(half)
        if t > min(d0, d1) + 1e-9:
            raise ValueError('Raccordo troppo grande per il profilo')
        s = (c[0] + a[0] * t, c[1] + a[1] * t)
        e = (c[0] + b[0] * t, c[1] + b[1] * t)
        bis = (a[0] + b[0], a[1] + b[1])
        n = math.hypot(*bis)
        k = r / math.sin(half)
        ctr = (c[0] + bis[0] / n * k, c[1] + bis[1] / n * k)
        cross = a[0] * b[1] - a[1] * b[0]
        self.line(*s)
        self.arc_to(*e, ctr, cw=cross > 0)  # a, b point away from the corner: travel turn = -cross(a, b)
        return self

    def profile(self):
        if math.dist(self.cur, self.start) > 1e-7:
            self.line(*self.start)
        return Profile2D('outline', list(self.edges))


def rounded_rect(u0, v0, u1, v1, r):
    """Rectangle with exact tangent-arc corners."""
    u0, u1 = sorted((u0, u1))
    v0, v1 = sorted((v0, v1))
    if r <= 1e-6:
        return polygon([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    r = min(r, (u1 - u0) / 2 - 1e-4, (v1 - v0) / 2 - 1e-4)
    o = Outline((u0 + r, v0))
    o.line(u1 - r, v0).arc_to(u1, v0 + r, (u1 - r, v0 + r))
    o.line(u1, v1 - r).arc_to(u1 - r, v1, (u1 - r, v1 - r))
    o.line(u0 + r, v1).arc_to(u0, v1 - r, (u0 + r, v1 - r))
    o.line(u0, v0 + r).arc_to(u0 + r, v0, (u0 + r, v0 + r))
    return o.profile()


def rounded_polygon(pts, r):
    """Closed polygon with every corner replaced by a tangent arc of radius r."""
    n = len(pts)
    rs = r if isinstance(r, (list, tuple)) else [r] * n
    # start in the middle of the last edge so every corner can be filleted
    first = ((pts[-1][0] + pts[0][0]) / 2, (pts[-1][1] + pts[0][1]) / 2)
    o = Outline(first)
    for i in range(n):
        o.fillet_to(pts[i], pts[(i + 1) % n], rs[i])
    return o.profile()


def mirror_u(profile):
    return as_profile(profile).mapped(lambda p: (-p[0], p[1]))


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _vec(a):
    return cq.Vector(float(a[0]), float(a[1]), float(a[2]))


def _norm(a):
    n = math.sqrt(sum(x * x for x in a))
    return tuple(x / n for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def section_plane(frame: Frame, du=0., dv=0., dw=0.):
    return cq.Plane(origin=frame.at(du, dv, dw), xDir=frame.l, normal=frame.t)


def _spline(points, t0=None, t1=None):
    """Exact path through ``points``.

    Collinear points give a true line segment. Otherwise an interpolating
    B-spline parametrised by chord length with unit end tangents: no overshoot,
    and the end tangents are exactly the (level) frame tangents.
    """
    a, b = points[0], points[-1]
    d = math.dist(a, b)
    if d > 1e-9:
        ax = tuple((q - p) / d for p, q in zip(a, b))
        dev = max(math.dist(p, tuple(a[i] + ax[i] * sum((p[j] - a[j]) * ax[j] for j in range(3)) for i in range(3))) for p in points)
        if dev < 1e-7:
            return cq.Wire.assembleEdges([cq.Edge.makeLine(_vec(a), _vec(b))])
    par = [0.]
    for p, q in zip(points, points[1:]):
        par.append(par[-1] + math.dist(p, q))
    vs = [_vec(p) for p in points]
    if t0 is not None:
        edge = cq.Edge.makeSpline(vs, tangents=[_vec(_norm(t0)), _vec(_norm(t1))], parameters=par, scale=False)
    else:
        edge = cq.Edge.makeSpline(vs, parameters=par)
    return cq.Wire.assembleEdges([edge])


TOL = .01  # mm, max distance between swept paths and the analytic track curve


def _fit(frames, point, tol=TOL):
    """Smallest uniform subset of stations whose spline stays within ``tol`` of every station.

    Returns (wire, chosen_frames). ``point(frame)`` gives the 3D point to follow.
    """
    n = len(frames)
    pts = [point(f) for f in frames]
    k = min(n, 6)
    best = None
    while True:
        idx = sorted({round(i * (n - 1) / (k - 1)) for i in range(k)})
        sub = [frames[i] for i in idx]
        wire = _spline([pts[i] for i in idx], sub[0].t, sub[-1].t)
        if len(idx) == n:
            return wire, sub
        dev = max(cq.Vertex.makeVertex(*pts[i]).distance(wire) for i in range(n) if i not in idx)
        if dev <= tol:
            return wire, sub
        best = (wire, sub)
        if k >= n:
            return best
        k = min(n, int(k * 1.5) + 1)


def _pipe(path, face):
    """Circular pipe along a path (corrected Frenet): light, exact-radius canal surface.

    On nearly straight stretches the Frenet frame is undefined and the pipe can fold
    (a valid solid with the wrong volume): the result must hold area x length of
    material, else the discrete trihedron is used instead.
    """
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
    from OCP.GeomFill import GeomFill_Trihedron
    want = face.Area() * path.Length()
    for mode in (GeomFill_Trihedron.GeomFill_IsCorrectedFrenet, GeomFill_Trihedron.GeomFill_IsDiscreteTrihedron):
        try:
            mp = BRepOffsetAPI_MakePipe(path.wrapped, face.wrapped, mode, True)
            mp.Build()
            if not mp.IsDone():
                continue
            solids = cq.Shape.cast(mp.Shape()).Solids()
            if len(solids) == 1 and solids[0].isValid() and abs(solids[0].Volume() - want) <= .01 * want:
                return solids[0]
        except Exception:
            continue
    raise ValueError('Tubo non costruibile lungo il percorso')


def _single(shape, what):
    solids = shape.Solids()
    if not shape.isValid() or not solids:
        raise ValueError(f'{what}: geometria non valida')
    if len(solids) > 1:
        raise ValueError(f'{what}: il pezzo risulta diviso in {len(solids)} solidi separati')
    return solids[0]


# ---------------------------------------------------------------------------
# Body
# ---------------------------------------------------------------------------
class Body:
    """One printable part. Collect solids with add/cut helpers, fuse once."""

    def __init__(self, name, color='#c8c8c8', role='track', glue=False, verify_cuts=False, check_tools=True):
        """``glue=True`` speeds up fusing solids that only touch / share faces (OCCT glue mode).
        ``verify_cuts=True`` checks that every cut really removed its material (OCCT can silently
        drop a cut whose tool edges lie on the host surface) and retries / reports the failing one.
        ``check_tools=False`` skips the BRepCheck validity test (and fix) of every collected solid:
        use it when the tools are known good (it costs seconds on feature-heavy parts); the final
        part is still checked. Exact primitives made here (box, cylinder, sphere) are never checked."""
        self.name, self.color, self.role, self.glue = name, color, role, glue
        self.verify_cuts = verify_cuts
        self.check_tools = check_tools
        self.adds, self.cuts = [], []
        self.post = []          # callables(shape) -> shape (e.g. fillets)
        self._shape = None

    # -- raw ------------------------------------------------------------
    def solid(self, op, shape, label='', check=None):
        if shape is None:
            return
        if (self.check_tools if check is None else check) and not shape.isValid():
            shape = shape.fix()
        (self.adds if op == 'add' else self.cuts).append((shape, label))
        self._shape = None
        return shape

    # -- primitives -----------------------------------------------------
    def prism(self, op, origin, normal, x_dir, profile, height, label=''):
        """Extrude ``profile`` (plane coords: x_dir, normal x x_dir) along normal."""
        normal, x_dir = _norm(normal), _norm(x_dir)
        plane = cq.Plane(origin=tuple(map(float, origin)), xDir=x_dir, normal=normal)
        face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
        s = cq.Solid.extrudeLinear(face, _vec(normal) * float(height))
        return self.solid(op, s, label)

    def cylinder(self, op, origin, axis, diameter, height, label=''):
        axis = _norm(axis)
        _check_size(self.name, label, diameter=diameter, height=height)
        s = cq.Solid.makeCylinder(diameter / 2, height, _vec(origin), _vec(axis))
        return self.solid(op, s, label, check=False)

    def sphere(self, op, center, diameter, label=''):
        _check_size(self.name, label, diameter=diameter)
        s = cq.Solid.makeSphere(diameter / 2, _vec(center), angleDegrees1=-90, angleDegrees2=90)
        return self.solid(op, s, label, check=False)

    def box(self, op, x, y, z, w, l, h, label=''):
        """Axis-aligned box centred on (x, y) in plan, from z to z+h."""
        s = cq.Solid.makeBox(w, l, h, cq.Vector(x - w / 2, y - l / 2, z))
        return self.solid(op, s, label, check=False)

    def zcyl(self, op, x, y, z, d, h, label=''):
        return self.cylinder(op, (x, y, z), (0, 0, 1), d, h, label)

    def revolve(self, op, origin, axis, x_dir, profile, angle=360, label=''):
        """Revolve a profile drawn in the plane (x_dir, axis) around ``axis`` through origin.

        Profile coordinates: first = radial distance along x_dir, second = along axis.
        """
        axis, x_dir = _norm(axis), _norm(x_dir)
        normal = _norm(_cross(x_dir, axis))
        plane = cq.Plane(origin=tuple(map(float, origin)), xDir=x_dir, normal=normal)
        face = cq.Face.makeFromWires(as_profile(profile).wire(plane))
        s = cq.Solid.revolve(face, angle, _vec(origin), _vec(origin) + _vec(axis))
        return self.solid(op, s, label)

    # -- track level ----------------------------------------------------
    def tube(self, op, frames: list[Frame], radius, u=0., v=0., label='', extend=0.):
        """Round rail of ``radius`` following the curve p + u*L + v*U exactly.

        ``extend`` prolongs both ends straight along the end tangents (mm).
        """
        path, _ = _fit(frames, lambda f: f.at(u, v))
        t0, t1 = frames[0].t, frames[-1].t
        start = frames[0].at(u, v)
        _check_size(self.name, label, radius=radius)
        prof = cq.Wire.assembleEdges([cq.Edge.makeCircle(radius, _vec(start), _vec(t0))])
        s = _pipe(path, cq.Face.makeFromWires(prof))
        if extend:
            for f, sg in ((frames[0], -1), (frames[-1], 1)):
                p = f.at(u, v)
                o = p if sg > 0 else tuple(p[i] - extend * f.t[i] for i in range(3))
                self.cylinder(op, o, f.t, 2 * radius, extend + EPS, label + ' prolunga')
        return self.solid(op, s, label)

    def sweep(self, op, frames: list[Frame], profile, label='', du=0., dv=0.):
        """Sweep a section profile (u, v) along the centreline, rolling exactly with the frames.

        An auxiliary spine through p + L keeps the profile's u axis on the frame's L axis
        (banking, twist, loops). OCC takes the auxiliary point in the plane normal to
        the centreline (not by curvilinear equivalence, which pairs the two curves by
        arc-length fraction and skews the section by degrees on S curves and helices),
        so the section is exact at every station.
        """
        prof = as_profile(profile)
        path, sub = _fit(frames, lambda f: f.at(du, dv))
        aux, _ = _fit(frames, lambda f: f.at(du + 25., dv))
        wire = prof.mapped(lambda p: (p[0] - du, p[1] - dv)).wire(section_plane(frames[0], du, dv))
        try:
            from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
            from OCP.BRepBuilderAPI import BRepBuilderAPI_RightCorner
            mk = BRepOffsetAPI_MakePipeShell(path.wrapped)
            mk.SetMode(aux.wrapped, False)          # CurvilinearEquivalence = False
            mk.SetTransitionMode(BRepBuilderAPI_RightCorner)
            mk.Add(wire.wrapped, False, False)
            mk.Build()
            mk.MakeSolid()
            s = cq.Shape.cast(mk.Shape())
            if not s.isValid() or s.Volume() <= 0:
                raise ValueError
        except Exception:
            try:   # previous behaviour (curvilinear equivalence) before giving up on the sweep
                s = cq.Solid.sweep(wire, [], path, makeSolid=True, isFrenet=False, mode=aux, transitionMode='right')
                if not s.isValid() or s.Volume() <= 0:
                    raise ValueError
            except Exception:
                return self.loft(op, frames, profile, label)
        return self.solid(op, s, label)

    def loft(self, op, frames: list[Frame], profile, label='', scale=None):
        """Smooth loft of the section through every frame (optionally tapered)."""
        prof = as_profile(profile)
        wires = []
        for i, f in enumerate(frames):
            p = prof
            if scale:
                su, sv = scale(i)
                p = prof.mapped(lambda q, su=su, sv=sv: (q[0] * su, q[1] * sv))
            wires.append(p.wire(section_plane(f)))
        s = cq.Solid.makeLoft(wires, ruled=False)
        return self.solid(op, s, label)

    def cross(self, op, frame: Frame, profile, thickness, label='', centered=True, dw=0.):
        """Section-plane prism (u, v) with ``thickness`` along the track."""
        w0 = dw - thickness / 2 if centered else dw
        return self.prism(op, frame.at(w=w0), frame.t, frame.l, profile, thickness, label)

    def deck_prism(self, op, frame: Frame, profile, v0, height, label=''):
        """Deck-plane prism: profile in (w, u), from v0 up by ``height`` along frame.u."""
        return self.prism(op, frame.at(v=v0), frame.u, frame.t, profile, height, label)

    def fillet_edges(self, radius, selector):
        """Post-process: fillet edges chosen by ``selector(edge) -> bool`` (best effort)."""
        def f(shape):
            edges = [e for e in shape.Edges() if selector(e)]
            if not edges:
                return shape
            try:
                out = shape.fillet(radius, edges)
                return out if out.isValid() else shape
            except Exception:
                return shape
        self.post.append(f)

    # -- result ---------------------------------------------------------
    def shape(self):
        if self._shape is not None:
            return self._shape
        if not self.adds:
            raise ValueError(f'{self.name}: nessun solido')
        _progress.heartbeat()  # before the (possibly long) booleans: keeps the client's stall timer fresh
        try:
            s = self._fuse_all()
            self._shape = _single(s, self.name)
        except Exception:
            self._shape = _single(self._fuse_stepwise(), self.name)
        return self._shape

    def _fuse_all(self):
        first, rest = self.adds[0][0], [a for a, _ in self.adds[1:]]
        s = _safe_clean(first.fuse(*rest, glue=self.glue)) if rest else first
        if self.cuts:
            s = _safe_clean(s.cut(*[c for c, _ in self.cuts]))
            if self.verify_cuts:
                s = self._check_cuts(s)
        for fn in self.post:
            s = fn(s)
        return s

    def _check_cuts(self, s, tol=1e-3):
        """Re-cut any tool that still overlaps the result; raise if OCCT keeps ignoring it."""
        for tool, label in self.cuts:
            try:
                left = s.intersect(tool).Volume()
            except Exception:
                continue
            if left > tol:
                s = _safe_clean(s.cut(tool, tol=1e-4))  # fuzzy retry
                if s.intersect(tool).Volume() > tol:
                    raise ValueError(f'{self.name}: taglio «{label or "elemento"}» ignorato dal kernel '
                                     f'({left:.3f} mm³ di materiale rimasto): sposta leggermente l’utensile')
        return s

    def _fuse_stepwise(self):
        """Slow path: one boolean at a time, naming the element that breaks the part."""
        s = self.adds[0][0]
        for op, items in (('unione', self.adds[1:]), ('taglio', self.cuts)):
            for tool, label in items:
                nxt = _safe_clean(s.fuse(tool) if op == 'unione' else s.cut(tool))
                if not nxt.isValid() or not nxt.Solids():
                    raise ValueError(f'{self.name}: {op} con «{label or "elemento"}» non riuscita')
                s = nxt
        for fn in self.post:
            s = fn(s)
        return s

    def part(self, position=(0, 0, 0)):
        from ..model import create
        o = create('track_part', {}, position, self.name)
        o.update(color=self.color, mechanical_role=self.role,
                 assembly_pose={'position': list(map(float, position)), 'rotation': [0, 0, 0]})
        o['_shape'] = self.shape()
        return o


def _safe_clean(shape):
    """ShapeUpgrade clean on a copy, kept only if valid: OCCT's clean can throw
    («Courbes non jointives»), return an invalid shape or damage its input."""
    try:
        c = shape.copy().clean()
        if c.isValid() and c.Solids():
            return c
    except Exception:
        pass
    return shape


def place(part, x=0., y=0., z=0., yaw=0., pitch=0., roll=0.):
    """Rigidly move a generated part (degrees; scene convention of ``geometry.transform``:
    rotate ``roll`` about X, then ``pitch`` about Y, then ``yaw`` about Z, all about the
    local origin, then translate). Pitch / roll avoid baking rotations into the B-rep."""
    part['position'] = [float(x), float(y), float(z)]
    part['rotation'] = [radians(roll), radians(pitch), radians(yaw)]
    part['assembly_pose'] = {'position': part['position'], 'rotation': part['rotation']}
    return part


def _print_oriented(p):
    """(bounding box, (roll, pitch, yaw)) of a part in its print orientation: ``print_frame``
    (degrees, set on segments of pieces split for the bed, see print_split) or as built."""
    ang = p.get('print_frame')
    if not ang:
        return p['_shape'].BoundingBox(), (0., 0., 0.)
    from OCP.gp import gp_Trsf, gp_Ax1, gp_Pnt, gp_Dir
    roll, pitch, yaw = ang
    tr = gp_Trsf()
    for axis, a in (((0, 0, 1), yaw), ((0, 1, 0), pitch), ((1, 0, 0), roll)):   # Rz . Ry . Rx
        r = gp_Trsf()
        r.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*axis)), radians(a))
        tr.Multiply(r)
    return p['_shape'].moved(cq.Location(tr)).BoundingBox(), (roll, pitch, yaw)


def print_layout(parts, gap=10.):
    """Spread parts on a print bed grid (yaw reset, resting on Z=0; split segments lie in
    their ``print_frame`` orientation)."""
    x = y = row = 0.
    for p in parts:
        bb, (roll, pitch, yaw) = _print_oriented(p)
        if x and x + bb.xlen > 600:
            x, y, row = 0., y + row + gap, 0.
        place(p, x - bb.xmin, y - bb.ymin, -bb.zmin, yaw, pitch, roll)
        x += bb.xlen + gap
        row = max(row, bb.ylen)
    return parts
