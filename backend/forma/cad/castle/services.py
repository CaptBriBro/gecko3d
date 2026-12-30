"""Castle interiors and utilities: stable primitives API (exact B-rep, mm, Z up).

Structures (walls, towers, keeps, gatehouses, decor) call these functions on their
``Body`` in **structure-local coordinates**. Every primitive:

* adds or cuts exact solids (lines, true circular arcs, planes, cones, tori, helices);
* keeps parts printable upright without supports: horizontal channels use a
  *teardrop* (apex up) or *flat-top arch* section, pockets opening downward get a
  45° gable ceiling, ledges get 45° chamfered undersides;
* validates parameters and raises ``ValueError`` with an Italian message.

SERVICE PORT standard (see docs/CASTLE_KIT.md)
-------------------------------------------------
Every connector face carries the same three openings, centred on the connector
centreline (u = 0) at fixed heights above the structure base (v, on the course grid):

    water  v = 1 * P   (lowest: a leak never drips onto electronics)
    cable  v = 2 * P
    light  v = 3 * P
    P = course * ceil(max(12, largest bore + 4) / course)   (12 mm with default masonry/services)

Bores: water = tube_diameter + 0.6, cable = cable_diameter + 1.0, light = 3.4 (3 mm light pipe).
Male and female faces use the same positions, so a run continues from a wall into
the next tower whatever the order. The opening is coaxial with the structural
connector (dovetail tongue / socket): cut the run through tongue and socket alike.

Main API (all lengths mm)
-------------------------
    port_layout(masonry, services) -> {kind: {'u', 'v', 'diameter'}}
    check_ports_fit(height, thickness, masonry, services, kinds)
    service_port(body, face_origin, normal, x_dir, kinds, role, ...)
    cable_shaft(body, x, y, z0, z1, diameter, label)
    raceway(body, points, diameter | width+height, min_bend_radius, label)
    light_pipe(body, path, diameter), water_passage(body, path, tube_diameter)
    led_seat(body, origin, normal, led_diameter, kind)        kind: window | torch | flicker
    led_strip_channel(body, kind='spiral'|'straight', ...)
    irrigation_channel(body, path, tube_diameter, drip_points)
    irrigation_line(path, tube_diameter, drippers, body=None) -> parts
    planter_trough(length, width, height, ...) -> parts
    torch_sconce(led_diameter) -> parts
    fountain_outlet(kind='spout'|'lip', tube_diameter) -> parts
    barb_fitting(tube_diameter, kind='bulkhead'|'straight'|'elbow', wall) -> parts
    electronics_bay(body, origin, size, battery, usb_port) -> parts
    hollow_interior(body, shape, center, outer, z0, z1, wall)
    floor_ledges(body, shape, center, inner, levels), floor_heights(...)
    floor_level(shape, inner, ...) -> parts      (removable floor + hatch lid)
    spiral_stair(...) -> parts, straight_stair(...) -> parts
    roof_access(body, origin, size, thickness) -> parts
Low-level exact helpers reused by moat.py and other castle modules:
    teardrop(r), arch_section(w, h), tapered(profile, z0, z1, slope), run_solids(...), rock(...)
"""
import math
from math import ceil, cos, sin, radians, degrees, sqrt, pi
from types import SimpleNamespace

import numpy as np
import cadquery as cq

from ..brep_kit import Body, Outline, Profile2D, circle, polygon, rounded_rect, EPS
from ..cable import CableCurve
from ...domain.castle import CastleServices, Masonry

# palette shared with the rest of the kit
STONE = '#d9c59c'
WOOD = '#a8743f'
IRON = '#3d3a38'
BRONZE = '#a8783a'
CLEAR = '#cfe6ee'
GREEN = '#6f8f4a'
TERRACOTTA = '#b8643c'

PORT_KINDS = ('water', 'cable', 'light')
PORT_MIN_PITCH = 12.
PORT_ENTRY = .2                 # mm, radial oversize of the port entry bore over the run bore
LIGHT_PIPE_DIAMETER = 3.
WEB = 1.2              # minimum printed wall around a channel, mm
LEAD = 1.0             # 45° lead-in on female service ports, mm
DRIP_TUBE_CLAMP_SPACING = 40.   # mm, standard pitch of irrigation clips / decor_pipe_clamp
CLAMP_PEG_DIAMETER = 2.0        # mm, peg hole for decorative clamps (1.75 filament or printed peg)

BATTERIES = {   # cell envelope (w, l, h) and contact slots, mm (nominal IEC sizes)
    'none': None,
    'coin_cr2032': dict(w=20.4, l=20.4, h=3.4, cells=1, round=True),
    'aa_2': dict(w=2 * 14.6, l=50.8, h=14.6, cells=2, round=False),
    'aa_3': dict(w=3 * 14.6, l=50.8, h=14.6, cells=3, round=False),
    'li_18650': dict(w=18.8, l=65.5, h=18.8, cells=1, round=False),
}


# ---------------------------------------------------------------------------
# vector helpers
# ---------------------------------------------------------------------------
def _v(a):
    return np.asarray(a, dtype=float)


def _unit(a, what='direzione'):
    a = _v(a)
    n = float(np.linalg.norm(a))
    if n < 1e-9:
        raise ValueError(f'Servizi: {what} nulla')
    return a / n


def _t(a):
    return tuple(float(x) for x in a)


def _perp_up(t):
    """Unit vector perpendicular to ``t`` closest to world up (X if t is vertical)."""
    z = np.array((0., 0., 1.))
    a = z - (z @ t) * t
    if np.linalg.norm(a) < 1e-6:
        a = np.array((1., 0., 0.)) - t[0] * t
    return a / np.linalg.norm(a)


def _rotate(v, k, ang):
    """Rodrigues rotation of v about unit axis k."""
    return v * cos(ang) + np.cross(k, v) * sin(ang) + k * (k @ v) * (1 - cos(ang))


def _check(cond, msg):
    if not cond:
        raise ValueError(msg)


def _pos(name, x, lo=0., hi=1e9):
    _check(x is not None and lo < float(x) <= hi, f'{name} non valido ({x}): ammesso tra {lo:g} e {hi:g} mm')
    return float(x)


def _clr(name, c, hi=1.):
    """Fit clearance per side (mm): validated up front so no derived radius can become <= 0."""
    _check(c is not None and 0. <= float(c) <= hi, f'{name}: gioco {c} mm fuori intervallo (0–{hi:g} mm)')
    return float(c)


def _room(body, points, msg):
    """Up-front room check: every point (just outside a cut, in the material that must remain)
    has to lie inside the body's added solids, otherwise the cut would break through the
    structure (split part / free-floating collar). Raises an Italian ValueError."""
    solids = [a for a, _ in getattr(body, 'adds', [])]
    if not solids:
        return
    for p in points:
        v = cq.Vector(*_t(p))
        if not any(s_.isInside(v) for s_ in solids):
            raise ValueError(msg)


# ---------------------------------------------------------------------------
# exact printable sections
# ---------------------------------------------------------------------------
def teardrop(r, cu=0., cv=0., flat=None):
    """Circle of radius r with a 45° roof to an apex (+v): prints without support.

    ``flat`` truncates the apex at height ``flat`` above the centre (flat-top teardrop).
    """
    c = r * sqrt(.5)
    o = Outline((cu + c, cv + c))
    o.arc_to(cu - c, cv + c, (cu, cv), cw=True)
    apex = r * sqrt(2)
    if flat is not None and r < flat < apex:
        d = apex - flat
        o.line(cu - d, cv + flat).line(cu + d, cv + flat)
    else:
        o.line(cu, cv + apex)
    return o.profile()


def arch_section(w, h, cu=0., cv=0.):
    """Flat-top arch: rectangle w x h (centred) whose top corners are 45° chamfers (<= 2 mm flat)."""
    _check(w > 0 and h > 0, 'Sezione canale: larghezza e altezza devono essere positive')
    c = max(0., min(w / 2 - 1., h / 2))
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c)]
    pts = [(u + cu, v + cv) for u, v in pts]
    clean = [p for i, p in enumerate(pts) if math.dist(p, pts[i - 1]) > 1e-6]
    return polygon(clean)


def _ordered_edges(w):
    from OCP.BRepTools import BRepTools_WireExplorer
    ex = BRepTools_WireExplorer(w.wrapped)
    out = []
    while ex.More():
        out.append(cq.Edge(ex.Current()))
        ex.Next()
    return out


def _wire_at(profile, z):
    return profile.wire(cq.Plane(origin=(0, 0, float(z)), xDir=(1, 0, 0), normal=(0, 0, 1)))


def tapered(profile, z0, z1, slope, grow=0.):
    """Exact battered prism: plan ``profile`` at z0 (offset by ``grow``) widening by ``slope`` per mm up to z1.

    Faces are true planes (straight edges) and true cones (arcs), corners mitred.
    slope > 0 widens upward (moat channels, funnels), slope < 0 narrows (ledges).
    """
    _check(z1 > z0, 'Prisma inclinato: quota finale non superiore a quella iniziale')
    w0 = _wire_at(profile, z0)
    if abs(grow) > 1e-9:
        w0 = w0.offset2D(grow, 'intersection')[0]
    d = slope * (z1 - z0)
    w1 = w0.offset2D(d, 'intersection')[0] if abs(d) > 1e-9 else w0.copy()
    w1 = w1.translate(cq.Vector(0, 0, z1 - z0))
    a, b = _ordered_edges(w0), _ordered_edges(w1)
    if len(a) != len(b):
        raise ValueError('Prisma inclinato: il contorno cambia topologia con questa pendenza')
    up = cq.Vector(0, 0, z1 - z0)
    k = min(range(len(b)), key=lambda i: (b[i].positionAt(.5) - a[0].positionAt(.5) - up).Length)
    b = b[k:] + b[:k]
    faces = [cq.Face.makeFromWires(w0), cq.Face.makeFromWires(w1)]
    from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
    for ea, eb in zip(a, b):
        if ea.geomType() == 'LINE':
            p = [ea.startPoint(), ea.endPoint()]
            q = [eb.startPoint(), eb.endPoint()]
            if (p[0] - q[0]).Length > (p[0] - q[1]).Length:
                q = q[::-1]
            faces.append(cq.Face.makeFromWires(cq.Wire.makePolygon([p[0], p[1], q[1], q[0]], close=True)))
        else:
            ts = BRepOffsetAPI_ThruSections(False, True)
            ts.AddWire(cq.Wire.assembleEdges([ea]).wrapped)
            ts.AddWire(cq.Wire.assembleEdges([eb]).wrapped)
            ts.Build()
            faces += cq.Shape.cast(ts.Shape()).Faces()
    solid = cq.Solid.makeSolid(cq.Shell.makeShell(faces))
    if solid.Volume() < 0:
        solid = cq.Solid(solid.wrapped.Reversed())
    if not solid.isValid():
        solid = solid.fix()
    if not solid.isValid() or solid.Volume() <= 0:
        raise ValueError('Prisma inclinato non valido')
    return solid


def rock(center, size, seed=1, points=14, squash=.7):
    """Planar-faced boulder (convex hull of seeded points on an ellipsoid): exact polyhedron."""
    from scipy.spatial import ConvexHull
    rnd = np.random.default_rng(int(seed))
    sx, sy, sz = (size, size, size * squash) if np.isscalar(size) else size
    pts = []
    for _ in range(points):
        d = rnd.normal(size=3)
        d /= np.linalg.norm(d)
        k = .78 + .22 * rnd.random()
        pts.append((d[0] * sx / 2 * k, d[1] * sy / 2 * k, d[2] * sz / 2 * k))
    pts = np.array(pts) + _v(center)
    hull = ConvexHull(pts)
    faces = []
    for simplex in hull.simplices:
        tri = [cq.Vector(*pts[i]) for i in simplex]
        faces.append(cq.Face.makeFromWires(cq.Wire.makePolygon(tri, close=True)))
    s = cq.Solid.makeSolid(cq.Shell.makeShell(faces))
    if s.Volume() < 0:
        s = cq.Solid(s.wrapped.Reversed())
    s = s.clean()
    if not s.isValid():
        s = s.fix()
    return s


# ---------------------------------------------------------------------------
# routed runs (cables, tubes, light pipes): exact straight prisms + toroidal bends
# ---------------------------------------------------------------------------
def _curve(points, diameter, radius):
    """Validate a routed polyline with the shared cable bend model (forma.cad.cable)."""
    pts = [tuple(map(float, p)) for p in points]
    _check(len(pts) >= 2, 'Percorso: servono almeno due punti')
    return CableCurve.from_path(SimpleNamespace(points=pts, min_bend_radius=float(radius), diameter=float(diameter), clearance=0.))


def run_solids(points, section, min_bend_radius, extend=0.):
    """Solids of a channel following ``points`` with tangent circular bends of ``min_bend_radius``.

    ``section(apex_up: bool) -> Profile2D`` in (lateral, apex) coordinates centred on the axis.
    Horizontal straights and bends in horizontal planes keep the apex up (printable roof);
    other pieces use the section transported along the path.
    """
    pts = [_v(p) for p in points]
    n = len(pts)
    dirs = [_unit(b - a, 'segmento del percorso') for a, b in zip(pts, pts[1:])]
    lens = [float(np.linalg.norm(b - a)) for a, b in zip(pts, pts[1:])]
    trims, angs = [0.] * n, [0.] * n
    _check(min_bend_radius > 0, 'Percorso: il raggio di curvatura deve essere positivo')
    for i in range(1, n - 1):
        th = math.acos(float(np.clip(dirs[i - 1] @ dirs[i], -1, 1)))
        _check(th < pi - 1e-3, 'Percorso: inversione di 180° non realizzabile, aggiungi un punto intermedio')
        if th > 1e-7:
            angs[i] = th
            trims[i] = min_bend_radius * math.tan(th / 2)
    for i, ln in enumerate(lens):
        _check(trims[i] + trims[i + 1] <= ln + 1e-6,
               f'Percorso: tratto {i + 1} lungo {ln:.1f} mm, troppo corto per curve di raggio {min_bend_radius:.1f} mm')
    solids = []
    apex = _perp_up(dirs[0])

    def horizontal(t):
        return abs(t[2]) < 1e-6

    def prism(a, b, t, apex_v):
        ln = float(np.linalg.norm(b - a))
        if ln < 1e-6:
            return
        if float(t @ np.array((1., 1e-3, 1e-6))) < 0:
            # canonical direction: two runs meeting head-on on the same axis then share the same
            # surface parametrisation (seam), so face unification after the cut stays orientable
            a, b, t = b, a, -t
        lat = np.cross(apex_v, t)
        prof = section(True)
        plane = cq.Plane(origin=_t(a), xDir=_t(lat), normal=_t(t))
        face = cq.Face.makeFromWires(prof.wire(plane))
        solids.append(cq.Solid.extrudeLinear(face, cq.Vector(*_t(t * ln))))

    for i, t in enumerate(dirs):
        a = pts[i] + t * trims[i] - (t * extend if i == 0 else 0)
        b = pts[i + 1] - t * trims[i + 1] + (t * extend if i == n - 2 else 0)
        if horizontal(t):
            apex = _perp_up(t)
        prism(a, b, t, apex)
        j = i + 1
        if j < n - 1 and angs[j]:
            t0, t1, th = dirs[i], dirs[j], angs[j]
            k = _unit(np.cross(t0, t1), 'piano della curva')
            nrm = (t1 - t0 * cos(th)) / sin(th)
            start = pts[j] - t0 * trims[j]
            ctr = start + min_bend_radius * nrm
            rv = -nrm
            if abs(k[2]) > 1 - 1e-6:          # bend in a horizontal plane: apex stays up
                apex = np.array((0., 0., 1.))
            lat = np.cross(apex, t0)
            prof = section(True)
            mapped = prof.mapped(lambda p, lat=lat, apex=apex, rv=rv, k=k: (
                min_bend_radius + float((p[0] * lat + p[1] * apex) @ rv), float((p[0] * lat + p[1] * apex) @ k)))
            normal = np.cross(rv, k)
            plane = cq.Plane(origin=_t(ctr), xDir=_t(rv), normal=_t(normal))
            face = cq.Face.makeFromWires(mapped.wire(plane))
            solids.append(cq.Solid.revolve(face, math.degrees(th), cq.Vector(*_t(ctr)), cq.Vector(*_t(ctr + k))))
            apex = _rotate(apex, k, th)
    return solids


def _section_fn(diameter=None, width=None, height=None, round_only=False):
    if diameter is not None:
        r = diameter / 2
        return (lambda up: circle(r)) if round_only else (lambda up: teardrop(r, flat=r * 1.25))
    return lambda up: arch_section(width, height)


def raceway(body, points, diameter=None, width=None, height=None, min_bend_radius=0., label='Canalina cavi',
            op='cut', extend=0., round_only=False):
    """Cable channel along ``points`` (structure coords) with exact bend fillets.

    Round cables: ``diameter`` = channel bore (teardrop roof). Flat bundles / ribbon:
    ``width`` x ``height`` flat-top arch. ``min_bend_radius`` (centreline) defaults to the
    larger channel size. Returns {'length', 'bends'} from the shared cable model.
    """
    if diameter is None:
        _check(width and height, 'Canalina: indicare diametro oppure larghezza e altezza')
        size = max(_pos('Larghezza canalina', width, 1, 60), _pos('Altezza canalina', height, 1, 60))
    else:
        size = _pos('Diametro canalina', diameter, 1, 60)
    rb_req = float(min_bend_radius or 0.)
    _check(rb_req >= 0, f'{label}: raggio di curvatura negativo')
    rb = rb_req or size
    # the bend is a revolution of the section: its farthest point (teardrop apex / arch corner)
    # must stay clear of the bend axis, so the centreline radius is raised when needed
    reach = section_reach(diameter, width, height, round_only)
    rb_min = reach + .5
    adjusted = rb < rb_min
    rb = max(rb, rb_min)
    try:
        cc = _curve(points, size, rb)
    except ValueError as e:
        raise ValueError(f'{label}: {e}') from e
    for s in run_solids(points, _section_fn(diameter, width, height, round_only), rb, extend):
        body.solid(op, s, label)
    return dict(length=cc.length, bends=cc.bends, bend_radius=rb, adjusted=adjusted)


def section_reach(diameter=None, width=None, height=None, round_only=False):
    """Largest distance of a routed-run section from its axis (teardrop apex, arch corner)."""
    if diameter is not None:
        return diameter / 2 * (1. if round_only else 1.25)
    return math.hypot(width / 2, height / 2)


def cable_shaft(body, x, y, z0, z1, diameter, label='Pozzo cavi', funnel=True):
    """Vertical cable shaft (e.g. tower core). ``funnel`` adds 45° lead-ins at both ends.

    ``diameter`` is the cable bore of the horizontal runs (port_layout 'cable'); the shaft is
    bored 2 mm wider so the cables can turn into it and, above all, so a horizontal run of the
    same bore never meets the shaft as two equal-radius crossing cylinders (degenerate
    intersection -> invalid solid in OCC).
    """
    d = _pos('Diametro pozzo cavi', diameter, 2, 60) + 2.
    _check(z1 - z0 > d / 2, 'Pozzo cavi: altezza insufficiente')
    body.zcyl('cut', x, y, z0 - EPS, d, z1 - z0 + 2 * EPS, label)
    if funnel:
        body.solid('cut', cq.Solid.makeCone(d / 2 + LEAD, d / 2, LEAD, cq.Vector(x, y, z0 - EPS), cq.Vector(0, 0, 1)), label + ' invito')
        body.solid('cut', cq.Solid.makeCone(d / 2 + LEAD, d / 2, LEAD, cq.Vector(x, y, z1 + EPS), cq.Vector(0, 0, -1)), label + ' invito')
    return dict(x=x, y=y, z0=z0, z1=z1, diameter=d)


def light_pipe(body, path, diameter=LIGHT_PIPE_DIAMETER, min_bend_radius=None, label='Guida luce'):
    """Channel for an optical fibre / PMMA light pipe (bend radius >= 5 x diameter by default)."""
    d = _pos('Diametro guida luce', diameter, .5, 12)
    return raceway(body, path, diameter=d + .4, min_bend_radius=min_bend_radius or max(5 * d, d + 1), label=label)


def water_passage(body, path, tube_diameter=6., min_bend_radius=None, label='Passaggio tubo acqua'):
    """Channel for silicone tubing (outer diameter ``tube_diameter``), bend radius >= 2 x OD by default."""
    d = _pos('Diametro tubo', tube_diameter, 2, 20)
    return raceway(body, path, diameter=d + .6, min_bend_radius=min_bend_radius or 2 * d, label=label)


# ---------------------------------------------------------------------------
# SERVICE PORT standard
# ---------------------------------------------------------------------------
def port_bores(services=None):
    s = services or CastleServices()
    return dict(water=s.tube_diameter + .6, cable=s.cable_diameter + 1., light=LIGHT_PIPE_DIAMETER + .4)


def port_pitch(masonry=None, services=None):
    m = masonry or Masonry()
    big = max(port_bores(services).values())
    return m.course * ceil(max(PORT_MIN_PITCH, big + 4) / m.course - 1e-9)


def port_layout(masonry=None, services=None):
    """Standard openings on a connector face: {kind: {'u', 'v', 'diameter'}} (u lateral, v above base)."""
    p = port_pitch(masonry, services)
    b = port_bores(services)
    return {k: dict(u=0., v=(i + 1) * p, diameter=b[k]) for i, k in enumerate(PORT_KINDS)}


def check_ports_fit(height, thickness, masonry=None, services=None, kinds=PORT_KINDS):
    """Raise if a connector face of ``height`` x ``thickness`` mm cannot carry the requested ports."""
    lay = port_layout(masonry, services)
    for k in kinds:
        _check(k in lay, f'Porta servizi sconosciuta: {k}')
        d, v = lay[k]['diameter'], lay[k]['v']
        _check(v + d * .75 + WEB <= height, f'Porta {k}: la struttura è alta {height:g} mm, servono almeno {v + d * .75 + WEB:.1f} mm (quota standard {v:g} mm)')
        _check(d + 2 * WEB <= thickness, f'Porta {k}: spessore {thickness:g} mm insufficiente per un foro da {d:g} mm (min {d + 2 * WEB:.1f})')
    return lay


def service_port(body, face_origin, normal, x_dir, kinds=PORT_KINDS, role='female', services=None, masonry=None,
                 depth=None, sleeve=False, clearance=.2, label='Porta servizi'):
    """Cut the standard service openings on a connector face.

    face_origin: connector centre at the structure base (v = 0) on the face;
    normal: outward face normal (horizontal); x_dir: lateral axis on the face (horizontal).
    The face's up axis is normal x x_dir and must be world +Z.
    female: bore + 45° lead-in funnel (the run arrives from the mating piece);
    male: bore + 0.4 mm chamfer. ``sleeve`` (pin connectors only, NOT with vertically
    sliding dovetails) adds a 3 mm alignment collar on the male and a counterbore on the female.
    Returns {kind: (x, y, z)} of the port centres.
    """
    _check(role in ('male', 'female'), 'Porta servizi: ruolo maschio o femmina')
    clearance = _clr('Porta servizi', clearance)
    n = _unit(normal, 'normale faccia')
    xd = _unit(x_dir, 'asse laterale')
    up = np.cross(n, xd)
    _check(abs(n @ xd) < 1e-6 and up[2] > 1 - 1e-6, 'Porta servizi: la faccia del connettore deve essere verticale, con asse laterale orizzontale e normale × asse = +Z')
    lay = port_layout(masonry, services)
    dep = depth or port_pitch(masonry, services)
    o = _v(face_origin)
    out = {}
    inward = -n
    for k in kinds:
        _check(k in lay, f'Porta servizi sconosciuta: {k}')
        d = lay[k]['diameter']
        p = o + lay[k]['u'] * xd + lay[k]['v'] * up
        # entry bore 0.4 mm over the run bore: tolerance for the joint and, above all, never the
        # same coaxial surface as the run that continues inside (coincident coaxial cylinders make
        # OCC booleans fail or return invalid solids)
        r = d / 2 + PORT_ENTRY
        lat = np.cross(up, inward)
        wall = 1.2 + (1.2 + clearance if sleeve else 0.)
        _room(body, [p - n * .5 + up * (r * 1.25 + wall), p - n * .5 - up * (r + wall), p - n * .5 + xd * (r + wall),
                     p - n * .5 - xd * (r + wall), p - n * (dep - .5)],
              f'Porta servizi «{k}»: non c\'è spazio nella faccia (quota {lay[k]["v"]:.0f} mm, foro Ø{d:.1f}): struttura troppo bassa, sottile o servizi troppo grandi')
        body.prism('cut', _t(p + n * EPS), _t(inward), _t(lat), teardrop(r, flat=r * 1.25), dep + EPS, f'{label} {k}')
        ch = LEAD if role == 'female' else .4
        body.solid('cut', cq.Solid.makeCone(r + ch + EPS, r, ch + EPS, cq.Vector(*_t(p + n * EPS)), cq.Vector(*_t(inward))), f'{label} {k} invito')
        if sleeve:
            od = d + 2.4
            if role == 'male':
                body.cylinder('add', _t(p - n * 1.), _t(n), od, 3. + 1., f'{label} {k} colletto')
                body.cylinder('cut', _t(p - n * 2), _t(n), d, 3. + 2 + EPS, f'{label} {k} foro colletto')
            else:
                body.cylinder('cut', _t(p + n * EPS), _t(inward), od + 2 * clearance, 3. + clearance + EPS, f'{label} {k} sede colletto')
        out[k] = _t(p)
    return out


# ---------------------------------------------------------------------------
# lights
# ---------------------------------------------------------------------------
LED_BODY = {3: (3.2, 5.3, 3.9), 5: (5.2, 8.6, 5.9)}   # diameter: (body Ø, body length, rim Ø)


def _led_dims(d, seat=None):
    """(body Ø, body length, rim Ø) of the pocket; ``seat`` = seat fit per side (None = legacy .1 / .15)."""
    d = _pos('Diametro LED', d, 2.5, 10)
    key = 3 if d < 4 else 5
    bd, bl, rim = LED_BODY[key]
    scale = d / key
    gb, gr = (.1, .15) if seat is None else (_clr('Sede LED', seat),) * 2
    return bd * scale + 2 * gb, bl * scale, rim * scale + 2 * gr


def _axis_cut(body, origin, axis, profile_r, length, label, op='cut'):
    """Round hole of radius ``profile_r`` from origin along axis: teardrop if the axis is not vertical."""
    a = _unit(axis)
    if abs(a[2]) > .7:
        body.cylinder(op, _t(origin), _t(a), 2 * profile_r, length, label)
    else:
        up = _perp_up(a)
        body.prism(op, _t(origin), _t(a), _t(np.cross(up, a)), teardrop(profile_r, flat=profile_r * 1.25), length, label)


def led_seat(body, origin, normal, led_diameter=5., kind='window', wire_length=12., wire_diameter=3., label='Sede LED', seat=None):
    """LED pocket at ``origin`` shining along ``normal`` (out of the surface), inserted from behind.

    kind 'window': LED behind a window opening, with a 60° glow cone toward the face;
    'torch': LED pointing up into a translucent flame/cap recess (Ø LED+2, 2 mm);
    'flicker': as torch with a deeper diffuser recess for candle-flicker LEDs.
    The legs leave through a wire channel of ``wire_length`` behind the rim.
    Returns {'seat', 'wire_end'}.
    """
    _check(kind in ('window', 'torch', 'flicker'), 'Sede LED: tipo finestra, torcia o fiamma tremolante')
    n = _unit(normal, 'direzione LED')
    bd, bl, rim = _led_dims(led_diameter, seat)
    o = _v(origin)
    back = o - n * bl
    _axis_cut(body, o + n * EPS, -n, bd / 2, bl + EPS, f'{label} corpo')
    _axis_cut(body, back + n * 1.2, -n, rim / 2, 1.2 + EPS, f'{label} collarino')
    _axis_cut(body, back + n * EPS, -n, _pos('Diametro canale fili LED', wire_diameter, 1, 10) / 2, wire_length + EPS, f'{label} fili')
    if kind == 'window':
        body.solid('cut', cq.Solid.makeCone(bd / 2, bd / 2 + 3 * math.tan(radians(30)), 3., cq.Vector(*_t(o - n * EPS)), cq.Vector(*_t(n))), f'{label} cono luce')
    else:
        depth = 2. if kind == 'torch' else 3.5
        body.cylinder('cut', _t(o - n * depth), _t(n), bd + 2, depth + 2 * EPS, f'{label} sede fiamma')
    return dict(seat=_t(o), wire_end=_t(back - n * wire_length))


def led_strip_channel(body, kind='spiral', center=(0, 0), radius=20., z0=0., z1=60., turns=2., strip_width=8.,
                      strip_depth=1.6, outside=True, exit_holes=True, origin=None, direction=(0, 0, 1), normal=None,
                      length=None, label='Canale striscia LED'):
    """Groove for an adhesive LED strip (5/8/10 mm wide).

    spiral: helical groove on a cylinder of ``radius`` (outer surface if ``outside``,
    e.g. a clear tower section; inner otherwise) from z0 to z1 with ``turns``; section is
    a trapezoid with a 45° upper flank so it prints without support.
    straight: groove on a planar face from ``origin`` along ``direction`` for ``length``,
    ``normal`` pointing out of the face.
    ``exit_holes`` drill Ø3.2 wire exits through to the other side at both ends.
    Returns {'length'}.
    """
    w = _pos('Larghezza striscia LED', strip_width, 2, 20) + .4
    dep = _pos('Profondità canale LED', strip_depth, .4, 5)
    if kind == 'straight':
        _check(origin is not None and normal is not None and length, 'Canale LED dritto: origine, normale e lunghezza obbligatorie')
        t = _unit(direction)
        nn = _unit(normal)
        _check(abs(t @ nn) < 1e-6, 'Canale LED dritto: direzione deve giacere sulla faccia')
        lat = np.cross(nn, t)
        o = _v(origin)
        body.prism('cut', _t(o + nn * EPS), _t(-nn), _t(lat), polygon([(-w / 2, 0), (w / 2, 0), (w / 2, length), (-w / 2, length)]), dep + EPS, label)
        if exit_holes:
            for p in (o + t * 3, o + t * (length - 3)):
                _axis_cut(body, p + nn * EPS, -nn, 1.6, 40, label + ' uscita fili')
        return dict(length=float(length))
    _check(kind == 'spiral', 'Canale LED: tipo spirale o dritto')
    r = _pos('Raggio torre per striscia LED', radius, 3, 400)
    h = z1 - z0
    _check(h > w and turns > 0, 'Canale LED a spirale: altezza o giri non validi')
    pitch = h / turns
    _check(pitch >= w + 2 * WEB, f'Canale LED a spirale: passo {pitch:.1f} mm troppo stretto per una striscia da {w:.1f} mm')
    cx, cy = center
    helix = cq.Wire.makeHelix(pitch, h - w, r, center=cq.Vector(cx, cy, z0 + w / 2), dir=cq.Vector(0, 0, 1))
    s = 1 if outside else -1
    # section in the (radial, z) plane at the helix start (angle 0 -> +X)
    # the 45° upper flank crosses the cylinder surface (no edge lies on it: robust booleans)
    ri = r - s * dep
    sec = [(r + s * 1.5, -w / 2), (ri, -w / 2), (ri, w / 2 - dep), (r + s * 1.5, w / 2 + 1.5)]
    pts = [cq.Vector(cx + u, cy, z0 + w / 2 + v) for u, v in sec]
    prof = cq.Wire.makePolygon(pts, close=True)
    groove = cq.Solid.sweep(prof, [], helix, makeSolid=True, isFrenet=True)
    if not groove.isValid():
        groove = groove.fix()
    body.solid('cut', groove, label)
    L = turns * math.hypot(2 * pi * r, pitch)
    if exit_holes:
        for z, ang in ((z0 + w / 2, 0.), (z1 - w / 2, 2 * pi * turns)):
            d = np.array((cos(ang), sin(ang), 0.))
            p = np.array((cx, cy, z)) + d * (r + s * 2.)
            body.cylinder('cut', _t(p), _t(-s * d), 3.2, 14., label + ' uscita fili')
    return dict(length=L)


def torch_sconce(led_diameter=5., arm=9., peg_diameter=None, peg_length=6., wire_diameter=1.8, label='Torcia a muro', seat=None):
    """Wall torch: back plate + upward bracket + revolved cup with LED pocket and an internal wire channel.

    Local coordinates: wall plane y = 0, the sconce projects toward -Y; the peg (Ø
    ``peg_diameter``, default = LED wire channel 3 mm + 0.0) enters the wall along +Y, so pair it
    with ``led_seat(..., kind='torch')`` or a Ø3 hole in the wall. Prints upright as modelled.
    """
    bd, bl, rim = _led_dims(led_diameter, seat)
    peg = peg_diameter or 3.
    _check(peg >= wire_diameter + 1.2, 'Torcia: perno troppo sottile per il canale fili')
    b = Body(label, IRON, 'castle_light')
    pw, ph, pt = max(8., peg + 4), 16., 2.
    b.prism('add', (0, 0, 0), (0, -1, 0), (1, 0, 0), rounded_rect(-pw / 2, -ph / 2, pw / 2, ph / 2, 2.), pt, 'piastra')
    b.cylinder('add', (0, -EPS, 0), (0, 1, 0), peg, peg_length + EPS, 'perno a muro')
    # bracket: rod Ø5 from the plate out and up at 45° to the cup
    rod = 5.
    p0 = np.array((0., -pt + .5, 0.))
    p1 = np.array((0., -pt - arm * .45, arm * .45))
    p2 = np.array((0., -pt - arm, arm * .9))
    pts = [p0, p1, p2]
    cup_z = p2[2]
    for s in run_solids([p0 + np.array((0, 1.5, 0)), p1, p2], lambda up: circle(rod / 2), 3.):
        b.solid('add', s, 'braccio')
    # cup: revolved basket, outer flare 40° (printable), LED pocket from the top
    cr = bd / 2 + 2.2
    r0 = rod / 2 + .4
    hf = cr - r0                      # 45° flare from the arm to the full cup radius (printable)
    ch = hf + bl * .8                 # the LED pocket (0.8 bl deep) starts above the flare: wall >= 2.2 mm
    o = Outline((0, 0))
    o.line(r0, 0).line(cr, hf).line(cr + .8, ch).line(0, ch)
    b.revolve('add', _t(p2 + np.array((0, 0, -1.))), (0, 0, 1), (1, 0, 0), o.profile(), 360, 'coppa')
    b.cylinder('add', _t(p2 + np.array((0, 0, ch - 1.))), (0, 0, 1), cr * 2 + 1.6, 1.2, 'anello coppa')
    top = p2[2] - 1 + ch + 1.2
    b.cylinder('cut', (p2[0], p2[1], top - bl * .8), (0, 0, 1), bd, bl * .8 + EPS, 'sede LED')
    b.cylinder('cut', (p2[0], p2[1], top - 1.2), (0, 0, 1), bd + 2, 1.2 + EPS, 'sede fiamma')
    # wire channel: from the peg tip through plate, arm and into the LED pocket
    wp = [np.array((0., peg_length + .1, 0.)), p0, p1, p2 + np.array((0, 0, ch * .5))]
    for s in run_solids(wp, lambda up: circle(wire_diameter / 2), 3.5):
        b.solid('cut', s, 'canale fili')
    return [b.part()]


# ---------------------------------------------------------------------------
# water
# ---------------------------------------------------------------------------
def barb_dims(tube_diameter, tube_wall=1.):
    od = _pos('Diametro esterno tubo', tube_diameter, 2.5, 20)
    idia = od - 2 * _pos('Parete tubo', tube_wall, .3, 4)
    _check(idia >= 1.5, 'Raccordo: diametro interno del tubo troppo piccolo')
    tip = idia * .9
    return dict(tip=tip, ridge=idia * 1.22, bore=max(1., min(idia - 1.6, tip - 2 * 1.)), body=idia * 1.22 + 2.4)   # >= 1 mm barb wall


def _barb_profile(x0, length, dims, direction=1, ridges=3):
    """(radial, axial) outline of a barbed spigot starting at axial x0 going ``direction``."""
    seg = length / ridges
    pts = [(dims['bore'] / 2, x0)]
    a = x0
    for _ in range(ridges):
        pts += [(dims['ridge'] / 2, a), (dims['tip'] / 2, a + direction * seg)]
        a += direction * seg
    pts += [(dims['bore'] / 2, a)]
    return pts


def barb_fitting(tube_diameter=6., kind='bulkhead', wall=4., tube_wall=1., clearance=.2, label=None):
    """Printable barbed fittings for silicone tubing (print upright, PETG/resin, seal with silicone).

    bulkhead: through a wall of ``wall`` mm: water-side flange (sits in a counterbore with
    sealant/O-ring), body, barbs both sides, plus a C-clip that locks it on the dry side.
    straight: tube-tube joiner. elbow: 90° joiner.
    Returns parts; parts[0] carries 'fitting' = {'body_diameter', 'flange_diameter', 'flange', 'length'}.
    """
    d = barb_dims(tube_diameter, tube_wall)
    clearance = _clr('Raccordo', clearance, .6)
    L = max(6., 1.6 * d['ridge'])
    name = label or {'bulkhead': 'Raccordo passaparete', 'straight': 'Raccordo dritto', 'elbow': 'Raccordo a gomito'}.get(kind)
    _check(name, 'Raccordo: tipo passaparete, dritto o gomito')
    b = Body(name, BRONZE, 'castle_water')
    info = dict(body_diameter=d['body'], bore=d['bore'])
    if kind in ('bulkhead', 'straight'):
        fl = d['body'] + 2.4 if kind == 'bulkhead' else d['body']
        ft = 1.6
        mid = _pos('Spessore parete raccordo', wall, 1, 40) + 2.4 if kind == 'bulkhead' else 2.
        # axial profile: barb down | flange | body | groove | barb up
        o = [(d['bore'] / 2, -L)]
        a = -L
        seg = L / 3
        for _ in range(3):
            o += [(d['tip'] / 2, a), (d['ridge'] / 2, a + seg)]
            a += seg
        o += [(fl / 2, 0.), (fl / 2, ft), (d['body'] / 2, ft), (d['body'] / 2, ft + mid)]
        a = ft + mid
        for _ in range(3):
            o += [(d['ridge'] / 2, a), (d['tip'] / 2, a + seg)]
            a += seg
        o += [(d['bore'] / 2, a)]
        b.revolve('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), polygon(o), 360, 'raccordo')
        if kind == 'bulkhead':
            gz = ft + wall + .1
            ring = Outline((d['body'] / 2 - .6, gz)).line(d['body'] / 2 + EPS, gz).line(d['body'] / 2 + EPS, gz + 1.).line(d['body'] / 2 - .6, gz + 1.).profile()
            b.revolve('cut', (0, 0, 0), (0, 0, 1), (1, 0, 0), ring, 360, 'gola clip')
        info.update(flange_diameter=fl, flange=ft, length=ft + mid, wall=wall)
        parts = [b.part()]
        if kind == 'bulkhead':
            c = Body(f'{name} clip', BRONZE, 'castle_water')
            ri = d['body'] / 2 - .6 + clearance / 2
            ro = ri + 2.2
            c.zcyl('add', 0, 0, 0, 2 * ro, 1. - clearance, 'clip')
            c.zcyl('cut', 0, 0, -EPS, 2 * ri, 1.2, 'foro clip')
            c.box('cut', 0, -ro, -EPS, 2 * ri * .8, 2 * ro, 1.2, 'apertura clip')
            parts.append(c.part())
        parts[0]['fitting'] = info
        return parts
    # elbow: two barbed spigots on a hub, bores meeting at the hub centre
    hub = d['body'] + 1.
    b.sphere('add', (0, 0, 0), hub, 'mozzo')
    for axis, nm in (((0, 0, 1), 'verticale'), ((1, 0, 0), 'orizzontale')):
        a = _v(axis)
        z = hub / 2 - .5
        o = [(0., 0.), (d['ridge'] / 2, 0.)]   # spigot rooted at the hub centre: stays joined for any bore
        seg = L / 3
        for _ in range(3):
            o += [(d['ridge'] / 2, z), (d['tip'] / 2, z + seg)]
            z += seg
        o += [(0., z)]
        xd = (1, 0, 0) if a[2] else (0, 0, 1)
        b.revolve('add', (0, 0, 0), _t(a), xd, polygon(o), 360, f'spina {nm}')
        b.cylinder('cut', (0, 0, 0), _t(a), d['bore'], z + EPS, f'foro {nm}')
    b.sphere('cut', (0, 0, 0), d['bore'], 'incrocio fori')
    info.update(length=hub / 2 + L)
    p = b.part()
    p['fitting'] = info
    return [p]


def bulkhead_seat(body, origin, axis, tube_diameter=6., wall=None, clearance=.2, label='Sede raccordo'):
    """Through bore + water-side counterbore for ``barb_fitting(kind='bulkhead')``.

    origin: point on the water-side surface; axis: from water side into the wall (dry side).
    Returns the bore solid (declared opening) for watertightness checks.
    """
    clearance = _clr('Sede raccordo', clearance)
    d = barb_dims(tube_diameter)
    a = _unit(axis)
    o = _v(origin)
    L = wall or 40.
    bore = cq.Solid.makeCylinder(d['body'] / 2 + clearance, L + 6, cq.Vector(*_t(o - a * 3)), cq.Vector(*_t(a)))
    cb = cq.Solid.makeCylinder(d['body'] / 2 + 1.2 + clearance, 1.6 + 3, cq.Vector(*_t(o - a * 3)), cq.Vector(*_t(a)))
    body.solid('cut', bore, label)
    body.solid('cut', cb, label + ' svasatura flangia')
    return bore.fuse(cb)


def fountain_outlet(kind='spout', tube_diameter=6., width=30., label=None):
    """Water outlets that plug onto a ``water_passage`` port (tube pushed through the socket).

    spout: stone spout projecting 12 mm with an open half-round runnel and a tube socket at the back;
    lip: waterfall lip of ``width`` that spreads the flow into a thin sheet: rear tube socket,
    internal teardrop manifold, 1.2 mm slot and a drip edge (45° undercut: prints upright).
    Local coordinates: wall plane y = 0, the outlet projects toward -Y, socket along +Y.
    """
    d = _pos('Diametro tubo', tube_diameter, 2, 20)
    if kind == 'spout':
        b = Body(label or 'Doccione fontana', STONE, 'castle_water')
        w, h, L = d + 5, d + 5, 12.
        prof = polygon([(0, 0), (L, h * .35), (L, h), (0, h)])  # (proj, z) side profile, 45°-ish underside
        b.prism('add', (w / 2, 0, -h / 2), (-1, 0, 0), (0, -1, 0), prof, w, 'doccione')
        b.box('add', 0, 1., -h / 2, w + 2, 2., h + 2, 'piastra')
        # runnel: half-round open channel on top, sloping down 3° toward the tip
        b.cylinder('cut', (0, 2., h / 2 - .2), (0, -1, -.05), d * .8, L + 4, 'canaletta')
        b.cylinder('cut', (0, 8., 0), (0, -1, 0), d + .5, 8. + 1.5, 'innesto tubo')
        b.cylinder('cut', (0, 2., 0), (0, -1, .35), d * .55, L, 'uscita')
        return [b.part()]
    _check(kind == 'lip', 'Uscita acqua: tipo doccione o labbro cascata')
    W = _pos('Larghezza labbro', width, d + 8, 300)
    b = Body(label or 'Labbro cascata', STONE, 'castle_water')
    D, H = 14., d + 6
    b.box('add', 0, -D / 2, 0, W, D, H, 'labbro')
    # drip edge: nose 2 mm out with 45° undercut
    b.prism('add', (W / 2, -D, 0), (-1, 0, 0), (0, -1, 0), polygon([(-EPS, H - 3), (2, H - 1.), (2, H), (-EPS, H)]), W, 'gocciolatoio')
    zc = H / 2 + .5
    b.prism('cut', (W / 2 - 3, -D * .55, zc), (-1, 0, 0), (0, -1, 0), teardrop(d * .45, flat=d * .55), W - 6, 'collettore')
    b.cylinder('cut', (0, EPS, zc), (0, -1, 0), d + .5, D * .45, 'innesto tubo')
    # sheet slot from the manifold top to the lip top surface (vertical: printable)
    b.box('cut', 0, -D * .55 - .6, zc, W - 8, 1.2, H - zc + EPS, 'fessura lama')
    return [b.part()]


def irrigation_channel(body, path, tube_diameter=4., drip_points=(), drip_diameter=1.2, drip_dir=(0, 0, -1), drip_length=10.,
                       min_bend_radius=None, label='Canale irrigazione'):
    """Embedded micro-drip tube channel with drip holes leaving at ``drip_points`` along ``drip_dir``."""
    res = water_passage(body, path, tube_diameter, min_bend_radius, label)
    dd = _pos('Diametro foro gocciolatore', drip_diameter, .4, 4)
    for i, p in enumerate(drip_points):
        _axis_cut(body, p, drip_dir, dd / 2, drip_length, f'{label} goccia {i + 1}')
    res['drips'] = len(drip_points)
    return res


def _clip_ring(b, center, axis, tube, wall=1.6, opening=.78, op_dir=(0, -1, 0), length=4., label='clip', fit=.15):
    """Snap ring around a tube of OD ``tube`` along ``axis``, open toward ``op_dir`` (opening = 78 % OD); ``fit`` = snap fit."""
    a = _unit(axis)
    c = _v(center)
    ri = tube / 2 + fit
    b.cylinder('add', _t(c - a * length / 2), _t(a), 2 * (ri + wall), length, label)
    b.cylinder('cut', _t(c - a * (length / 2 + 1)), _t(a), 2 * ri, length + 2, label + ' foro')
    od = _unit(op_dir)
    lat = np.cross(a, od)
    w = tube * opening
    # plane y = a x lat = -od, so negative v points toward the opening direction
    b.prism('cut', _t(c - a * (length / 2 + 1)), _t(a), _t(lat), polygon([(-w / 2, 0), (-w / 2, -(ri + wall + 1)), (w / 2, -(ri + wall + 1)), (w / 2, 0)]), length + 2, label + ' apertura')


def irrigation_line(path, tube_diameter=4., drippers=(), body=None, wall_normal=(0, -1, 0), standoff=None,
                    clamp_spacing=DRIP_TUBE_CLAMP_SPACING, dripper_stem=4., label='Linea irrigazione'):
    """Visible micro-drip line along a wall (real 4-6 mm tube), as in an irrigated niche.

    path: tube centreline points (structure coords), in front of the wall whose outward
    normal is ``wall_normal``; ``standoff`` = distance of the tube axis from the wall
    (default OD/2 + 1.6). drippers: points on the path where a dripper hangs.
    (a) clips every ``clamp_spacing`` mm (standard 40 mm): fused to ``body`` if given
        (snap rings on a bracket, opening away from the wall) plus a Ø2 peg hole
        above each clip for ``decor_pipe_clamp`` shields; otherwise separate clip parts;
    (b) dripper holders: snap ring + downward socket Ø ``dripper_stem`` (+0.2) for a real
        dripper stake or a printed bronze nozzle cap;
    Returns {'parts': [...], 'clips': [(x,y,z)...], 'peg_holes': [...], 'length'}.
    """
    od = _pos('Diametro tubo irrigazione', tube_diameter, 3, 8)
    n = _unit(wall_normal, 'normale parete')
    so = standoff or od / 2 + 1.6
    pts = [_v(p) for p in path]
    cc = _curve(pts, od, max(2 * od, 6.))
    # stations along the polyline every clamp_spacing (straight runs only)
    clips = []
    for a, bpt in zip(pts, pts[1:]):
        seg = bpt - a
        L = float(np.linalg.norm(seg))
        t = seg / L
        k = int((L - 2 * od) // clamp_spacing)
        start = (L - k * clamp_spacing) / 2
        for i in range(k + 1):
            clips.append((a + t * (start + i * clamp_spacing), t))
    parts, pegs = [], []
    if body is not None:
        for i, (c, t) in enumerate(clips):
            wall_pt = c - n * so
            lat = np.cross(n, t)
            # bracket from the wall to the ring
            body.solid('add', _bracket(wall_pt, n, t, od, so), f'{label} staffa {i + 1}')
            _clip_ring(body, c, t, od, op_dir=n, label=f'{label} clip {i + 1}')
            up = np.array((0., 0., 1.))
            peg = wall_pt + up * (od / 2 + 4.)
            body.cylinder('cut', _t(peg + n * EPS), _t(-n), CLAMP_PEG_DIAMETER + .1, 5., f'{label} foro fascetta {i + 1}')
            pegs.append(_t(peg))
    else:
        for i, (c, t) in enumerate(clips[:1]):
            b = Body(f'{label} clip', BRONZE, 'castle_water')
            b.solid('add', _bracket(np.zeros(3), np.array((0, -1., 0)), np.array((1., 0, 0)), od, so), 'staffa')
            _clip_ring(b, np.array((0, -so, 0.)), (1, 0, 0), od, op_dir=(0, -1, 0), label='clip')
            b.cylinder('add', (0, -EPS, 0), (0, 1, 0), CLAMP_PEG_DIAMETER, 4., 'perno a muro')
            p = b.part()
            p['quantity'] = len(clips)
            parts.append(p)
    for i, dp in enumerate(drippers):
        b = Body(f'Portagocciolatore {i + 1}', BRONZE, 'castle_water')
        t = np.array((1., 0, 0))
        _clip_ring(b, np.zeros(3), t, od, wall=1.4, op_dir=(0, 0, 1), length=5., label='anello')
        ri = od / 2 + .15 + 1.4
        sd = _pos('Gambo gocciolatore', dripper_stem, 1, 8)
        b.zcyl('add', 0, 0, -ri - 5., sd + 2.4, 5. + ri * .5, 'bocchettone')
        b.zcyl('cut', 0, 0, -ri - 5. - EPS, sd + .2, 5. + ri * .5 - .8, 'sede gambo')
        b.zcyl('cut', 0, 0, -ri - 1., 1.2, ri, 'foro passaggio')
        p = b.part()
        p['dripper_at'] = _t(dp)
        parts.append(p)
    return dict(parts=parts, clips=[_t(c) for c, _ in clips], peg_holes=pegs, length=cc.length)


def _bracket(wall_pt, n, t, od, so):
    """Solid bracket from the wall plane to a tube ring: 45° chamfered underside (printable)."""
    lat = np.cross(n, t)
    h = od + 3.2
    prof = polygon([(-1., -h / 2), (so - od / 2, -h / 2 + 1.), (so - od / 2, h / 2), (-1., h / 2)])
    up = np.cross(t, n)
    if up[2] < 0:
        prof = prof.mapped(lambda p: (p[0], -p[1]))
        prof = polygon(list(reversed(prof.data)))
    plane = cq.Plane(origin=_t(wall_pt - t * 1.6), xDir=_t(n), normal=_t(t))
    face = cq.Face.makeFromWires(prof.wire(plane))
    return cq.Solid.extrudeLinear(face, cq.Vector(*_t(t * 3.2)))


def planter_trough(length=60., width=24., height=18., wall=2.4, drainage=5., overflow=True, tube_diameter=4.,
                   masonry=None, label='Fioriera'):
    """Watertight stone-edged planter trough for an irrigated niche.

    Inside: a drainage layer recess of ``drainage`` mm (clay pebbles) under a ledge that
    carries the perforated separator plate (second part); ``overflow`` adds an overflow
    spill at the top of the drainage layer to a rear barbed spigot, so excess water returns
    to the moat/sump through a tube. Rim carved as coping stones on the masonry grid.
    """
    m = masonry or Masonry()
    L = _pos('Lunghezza fioriera', length, 20, 400)
    W = _pos('Larghezza fioriera', width, 14, 200)
    H = _pos('Altezza fioriera', height, 10, 200)
    t = _pos('Parete fioriera', wall, 1.6, 10)
    dr = _pos('Strato drenante', drainage, 2, H - t - 4)
    b = Body(label, STONE, 'castle_planter')
    b.box('add', 0, 0, 0, L, W, H, 'vasca')
    b.box('cut', 0, 0, t, L - 2 * t, W - 2 * t, H, 'interno')
    # coping stones: rim band 1.2 mm proud, with joints every ~2 modules
    b.box('add', 0, 0, H - m.course * .6, L + 1.2, W + 1.2, m.course * .6, 'bordo pietra')
    b.box('cut', 0, 0, H - m.course, L - 2 * t, W - 2 * t, m.course + 1, 'interno bordo')
    step = 2 * m.module
    k = max(1, int(L // step))
    for i in range(1, k):
        x = -L / 2 + i * L / k
        for y in (-W / 2 - .6, W / 2 + .6):
            b.box('cut', x, y, H - m.course * .6 - EPS, m.joint, 2.4, m.course * .6 + 2 * EPS, 'giunto bordo')
    # stone courses on the outer faces
    z = m.course
    while z < H - m.course * .6 - .5:
        for y in (-W / 2, W / 2):
            b.box('cut', 0, y, z - m.joint / 2, L + 2, m.joint_depth * 2, m.joint, 'corso')
        for x in (-L / 2, L / 2):
            b.box('cut', x, 0, z - m.joint / 2, m.joint_depth * 2, W + 2, m.joint, 'corso')
        z += m.course
    # separator ledge (45° underside) at the top of the drainage layer
    zl = t + dr
    inner = rounded_rect(-(L / 2 - t), -(W / 2 - t), L / 2 - t, W / 2 - t, 0)
    ring = tapered(rounded_rect(-(L / 2 - t) - .6, -(W / 2 - t) - .6, L / 2 - t + .6, W / 2 - t + .6, 0), zl - 1.6, zl, 0.)
    cut = tapered(inner, zl - 1.6 - EPS, zl - 1.0, -1.).fuse(tapered(rounded_rect(-(L / 2 - t) + 1.2, -(W / 2 - t) + 1.2, L / 2 - t - 1.2, W / 2 - t - 1.2, 0), zl - 1.0 - EPS, zl + EPS, 0.))
    b.solid('add', ring.cut(cut), 'battuta separatore')
    parts = []
    if overflow:
        dd = barb_dims(tube_diameter)
        zo = zl - dd['body'] / 2 - .3
        _check(zo - dd['bore'] / 2 > t + .4, 'Fioriera: strato drenante troppo basso per lo sfioro')
        b.cylinder('add', (0, W / 2 - EPS, zo), (0, 1, 0), dd['ridge'] + EPS, 2. + EPS, 'base spigot')
        y = W / 2 + 2.
        seg = 2.
        for i in range(3):
            b.revolve('add', (0, y + i * seg - (EPS if i else 0), zo), (0, 1, 0), (1, 0, 0), polygon([(0, 0), (dd['ridge'] / 2, 0), (dd['tip'] / 2, seg), (0, seg)]), 360, 'spigot sfioro')
        b.prism('cut', (0, W / 2 - t - 1, zo), (0, 1, 0), (-1, 0, 0), teardrop(dd['bore'] / 2, flat=dd['bore'] * .62), t + 1 + 2 + 3 * seg + EPS, 'canale sfioro')
    parts.insert(0, b.part())
    # perforated separator plate
    s = Body(f'{label} separatore', TERRACOTTA, 'castle_planter')
    pl, pw = L - 2 * t - 2 * .25, W - 2 * t - 2 * .25
    s.box('add', 0, 0, 0, pl, pw, 1.0, 'piastra')
    nx, ny = max(1, int(pl // 4)), max(1, int(pw // 4))
    for i in range(nx):
        for j in range(ny):
            s.zcyl('cut', -pl / 2 + (i + .5) * pl / nx, -pw / 2 + (j + .5) * pw / ny, -EPS, 1.4, 1.2, 'foro drenaggio')
    parts.append(s.part((0, 0, zl)))
    return parts


# ---------------------------------------------------------------------------
# electronics bay
# ---------------------------------------------------------------------------
def electronics_bay(body, origin, size=(40, 25, 12), battery='none', usb_port=False, x_dir=(1, 0, 0), clearance=.25,
                    standoff=4., usb_side=1, label='Vano elettronica'):
    """Pocket opening downward from ``origin`` (centre of the bay on the underside of ``body``).

    Cut: board envelope ``size`` (W x L x H, user-confirmed) on standoffs, plus a battery
    compartment beside the board along x_dir x Z; 45° gable ceiling (prints upright);
    two M2 pilot holes (Ø1.8, 8 mm) for the hatch screws beyond the pocket ends; USB
    opening (13 x 7, rounded) through the side wall facing ``usb_side`` * x_dir at board level.
    Returns parts: removable tray/hatch with 4 board standoffs (Ø4, pilot Ø1.8 for M2 at
    board corners inset 3 mm - check your board), battery cradle with contact slots.
    The caller must leave >= 4 mm of material around the pocket footprint for the screws.
    """
    w, l, h = (float(v) for v in size)
    _check(10 <= w <= 160 and 10 <= l <= 160 and 3 <= h <= 60, 'Vano elettronica: dimensioni scheda fuori intervallo (10–160 mm, altezza 3–60 mm)')
    _check(battery in BATTERIES, f'Batteria non supportata: {battery}')
    clearance = _clr('Vano elettronica', clearance)
    bat = BATTERIES[battery]
    xd = _unit(x_dir)
    _check(abs(xd[2]) < 1e-6, 'Vano elettronica: asse x orizzontale')
    yd = np.cross((0, 0, 1.), xd)
    o = _v(origin)
    m = 2.
    W_in = max(w, bat['w'] if bat else 0) + 2 * m
    L_board = l + 2 * m
    L_bat = (bat['l'] + 2 * 2.5 + 2 if bat else 0.)
    L_in = L_board + L_bat
    H_in = standoff + h + 1.5
    if bat:
        H_in = max(H_in, bat['h'] + 2.5)
    ang = math.atan2(xd[1], xd[0])
    rot = lambda p: o + xd * p[0] + yd * p[1] + np.array((0, 0, p[2]))
    wl = 1.6                                 # minimum material around the pocket
    hx, hy = L_in / 2 + 4 + clearance + wl, W_in / 2 + clearance + wl
    top = H_in + max(0., W_in / 2 + clearance - 1.) + wl
    pts = [rot((sx * hx, sy * hy, .5)) for sx in (-1, 1) for sy in (-1, 1)] + \
          [rot((sx * (L_in / 2 + clearance + wl), sy * hy, H_in)) for sx in (-1, 1) for sy in (-1, 1)] + \
          [rot((sx * (L_in / 2 + clearance + wl), 0, top)) for sx in (-1, 1)]
    _room(body, pts, f'Vano elettronica: non entra nella base ({L_in + 8:.0f} x {W_in:.0f} x {top:.0f} mm con la batteria scelta): '
                     'riduci scheda/batteria o ingrandisci la struttura')
    # pocket (box + gable) in bay coordinates: x along x_dir (board length axis = L), y across
    pocket = cq.Solid.makeBox(L_in + 2 * clearance, W_in + 2 * clearance, H_in, cq.Vector(-(L_in / 2 + clearance), -(W_in / 2 + clearance), -EPS))
    gw = W_in / 2 + clearance
    gable_h = max(0., gw - 1.)
    gable = cq.Solid.extrudeLinear(cq.Face.makeFromWires(cq.Wire.makePolygon([
        cq.Vector(-(L_in / 2 + clearance), -gw, H_in - EPS), cq.Vector(-(L_in / 2 + clearance), gw, H_in - EPS),
        cq.Vector(-(L_in / 2 + clearance), 1., H_in + gable_h), cq.Vector(-(L_in / 2 + clearance), -1., H_in + gable_h)], close=True)),
        cq.Vector(L_in + 2 * clearance, 0, 0))
    hatch_t = 2.
    rebate = cq.Solid.makeBox(L_in + 8 + 2 * clearance, W_in + 2 * clearance, hatch_t, cq.Vector(-(L_in / 2 + 4 + clearance), -(W_in / 2 + clearance), -EPS))
    tool = pocket.fuse(gable).fuse(rebate)
    for sx in (-1, 1):
        tool = tool.fuse(cq.Solid.makeCylinder(.9, 8 + hatch_t, cq.Vector(sx * (L_in / 2 + 2), 0, -EPS), cq.Vector(0, 0, 1)))
    if usb_port:
        bz = hatch_t + standoff + 1.6 + 3.5
        x_end = usb_side * (L_in / 2 + clearance)
        usb = cq.Solid.extrudeLinear(cq.Face.makeFromWires(rounded_rect(-6.5, bz - 3.5, 6.5, bz + 3.5, 2.).wire(
            cq.Plane(origin=(x_end - usb_side * 1., 0, 0), xDir=(0, usb_side, 0), normal=(usb_side, 0, 0)))), cq.Vector(usb_side * 60., 0, 0))
        tool = tool.fuse(usb)
    tool = tool.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), math.degrees(ang)).translate(cq.Vector(*_t(o)))
    body.solid('cut', tool, label)
    # tray / hatch (print flat, standoffs up)
    t = Body(f'{label} sportello', '#5b6770', 'castle_electronics')
    t.box('add', 0, 0, 0, L_in + 8, W_in, hatch_t - clearance, 'sportello')
    t.box('add', 0, 0, hatch_t - clearance - EPS, L_in - 2 * clearance, W_in - 2 * clearance, 1.6, 'bordo centraggio')
    for sx in (-1, 1):
        t.zcyl('cut', sx * (L_in / 2 + 2), 0, -EPS, 2.4, hatch_t + 1, 'foro vite M2')
    z0 = hatch_t - clearance
    bx = -L_in / 2 + L_board / 2
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = bx + sx * (l / 2 - 3), sy * (w / 2 - 3)
            t.zcyl('add', x, y, z0 - EPS, 4., standoff + EPS, 'distanziale scheda')
            t.zcyl('cut', x, y, z0 + .8, 1.8, standoff, 'foro M2 scheda')
    if bat:
        cx = L_in / 2 - L_bat / 2
        if bat.get('round'):
            t.zcyl('add', cx, 0, z0 - EPS, bat['w'] + 3.2, 2.4 + EPS, 'culla moneta')
            t.zcyl('cut', cx, 0, z0 + .8, bat['w'] + .4, 3., 'sede moneta')
            t.box('cut', cx + bat['w'] / 2, 0, z0 + .8, 5., 6., 3., 'fessura contatto')
        else:
            cl, cw = bat['l'] + 2 * 2.5, bat['w'] + .6
            t.box('add', cx, 0, z0 - EPS, cl + 2.4, cw + 2.4, bat['h'] * .55 + EPS, 'culla batterie')
            t.box('cut', cx, 0, z0 + .8, cl, cw, bat['h'], 'sede batterie')
            for sx in (-1, 1):
                t.box('cut', cx + sx * (cl / 2 + .2), 0, z0 + .8, 1.0, cw * .8, bat['h'], 'fessura contatto molla')
            t.box('cut', cx - cl / 2 - 1.2, 0, z0 + .8, 2.4, 2.4, bat['h'], 'passaggio fili')
    tp = t.part()
    tp['bay'] = dict(inner=(L_in, W_in, H_in), origin=_t(o), rotation=math.degrees(ang))
    return [tp]


# ---------------------------------------------------------------------------
# interiors
# ---------------------------------------------------------------------------
def _shape_profile(shape, inner, center=(0, 0)):
    cx, cy = center
    if shape == 'round':
        return circle(_pos('Raggio interno', inner, 2, 800), cx, cy)
    _check(shape == 'square', 'Forma interna: rotonda o quadrata')
    a, b = (inner, inner) if np.isscalar(inner) else inner
    return polygon([(cx - a / 2, cy - b / 2), (cx + a / 2, cy - b / 2), (cx + a / 2, cy + b / 2), (cx - a / 2, cy + b / 2)])


def hollow_interior(body, shape='round', center=(0, 0), outer=30., z0=2., z1=100., wall=4., ceiling='open', label='Interno cavo'):
    """Hollow a tower/keep: interior = outer - 2*wall (``outer`` = radius for round, side or (w, l) for square).

    ceiling 'open' (up to z1, for roof access) or 'cone' (closed with a 45° cone/pyramid: printable).
    Returns {'shape', 'inner', 'z0', 'z1'}.
    """
    t = _pos('Spessore parete', wall, 1.2 - 1e-9, 100)
    _check(z1 - z0 > 2, 'Interno cavo: altezza insufficiente')
    if shape == 'round':
        ri = _pos('Raggio esterno', outer, 3, 800) - t
        _check(ri >= 2, 'Interno cavo: parete troppo spessa per il raggio')
        inner = ri
    else:
        a, b = (outer, outer) if np.isscalar(outer) else outer
        inner = (a - 2 * t, b - 2 * t)
        _check(min(inner) >= 4, 'Interno cavo: parete troppo spessa per la pianta')
    prof = _shape_profile(shape, inner, center)
    body.prism('cut', (0, 0, z0), (0, 0, 1), (1, 0, 0), prof, z1 - z0 + (EPS if ceiling == 'open' else 0), label)
    if ceiling == 'cone':
        body.solid('cut', tapered(prof, z1 - EPS, z1 + (inner if shape == 'round' else min(inner) / 2) - .5, -1.), label + ' volta')
    return dict(shape=shape, inner=inner, z0=z0, z1=z1)


def floor_heights(height_courses, floors, course, base_courses=1):
    """Floor ledge tops (z, mm) at course multiples, evenly spread over the structure height."""
    _check(floors >= 0, 'Numero piani non valido')
    if floors == 0:
        return []
    usable = height_courses - base_courses
    step = usable // (floors + 1)
    _check(step >= 2, f'Troppi piani ({floors}) per {height_courses} corsi: servono almeno 2 corsi per piano')
    return [(base_courses + step * (i + 1)) * course for i in range(floors)]


BAYONET_TABS = 3          # round floors: ledge tabs / plate notches (bayonet), see floor_ledges / floor_level
BAYONET_TAB_DEG = 40.     # angular width of one ledge tab


def bayonet_notch_deg(inner, clearance=.25):
    """Angular width of a plate notch that lets a ledge tab of BAYONET_TAB_DEG pass (radial clearance)."""
    return BAYONET_TAB_DEG + 2 * degrees((clearance + .3) / max(float(inner) - 2., 1.)) + 4.


def floor_ledges(body, shape='round', center=(0, 0), inner=24., levels=(), ledge=2., label='Battuta solaio',
                 tabs=0, phase=0.):
    """Ledges inside a hollow interior whose tops are at ``levels`` (z): 45° chamfered underside.

    ``tabs`` > 0 (round only): the ledge is ``tabs`` separate tabs of BAYONET_TAB_DEG (bayonet), the
    first centred at ``phase`` degrees (a number, or one value per level). A floor plate made with
    ``floor_level(notches=tabs)`` passes the tabs from below with its notches on them, then turns
    by 180/tabs degrees and rests on them: the floors can be fitted through the open bottom of a
    monolithic hollow tower (a continuous ring would stop them).
    """
    lg = _pos('Larghezza battuta', ledge, .8, 10)
    if shape == 'round':
        _check(float(inner) - lg >= 4, f'Battuta solaio: interno troppo piccolo (raggio {float(inner):.1f} mm)')
    else:
        a_, b_ = (inner, inner) if np.isscalar(inner) else inner
        _check(min(a_, b_) - 2 * lg >= 8, 'Battuta solaio: interno troppo piccolo')
    # the ledges are fused AFTER the body's cuts (Body.post): added like any other solid they were
    # removed again by the interior cut of the hollow tower, so the floors had nothing to rest on
    tmp = Body(label)
    for i, z in enumerate(levels):
        prof = _shape_profile(shape, inner, center)
        if shape == 'round':
            ri = float(inner)
            cx, cy = center
            o = polygon([(ri + .6, z - lg - .8), (ri + .6, z), (ri - lg, z), (ri - lg, z - .8), (ri, z - lg - .8)])
            if tabs and tabs > 0:
                ph = phase[i] if isinstance(phase, (list, tuple)) else phase
                for k in range(int(tabs)):
                    a0 = radians(ph + k * 360. / tabs - BAYONET_TAB_DEG / 2)
                    tmp.revolve('add', (cx, cy, 0), (0, 0, 1), (cos(a0), sin(a0), 0), o, BAYONET_TAB_DEG,
                                 f'{label} {i + 1} dente {k + 1}')
            else:
                tmp.revolve('add', (cx, cy, 0), (0, 0, 1), (1, 0, 0), o, 360, f'{label} {i + 1}')
        else:
            a, b = (inner, inner) if np.isscalar(inner) else inner
            ring = tapered(_shape_profile('square', (a + 1.2, b + 1.2), center), z - lg - .8, z, 0.)
            cut = tapered(prof, z - lg - .8 - EPS, z - .8, -1.).fuse(tapered(_shape_profile('square', (a - 2 * lg, b - 2 * lg), center), z - .8 - EPS, z + EPS, 0.))
            tmp.solid('add', ring.cut(cut), f'{label} {i + 1}')
    ledges = [sh for sh, _ in tmp.adds]
    if ledges:
        def fuse_ledges(sh, ledges=ledges):
            out = sh.fuse(*ledges).clean()
            sol = out.Solids()
            if len(sol) != 1 or not out.isValid():
                raise ValueError(f'{label}: le battute dei solai non si uniscono alle pareti')
            return sol[0]
        body.post.append(fuse_ledges)
    return list(levels)


def _hatch_lid(name, shape, size, thickness, clearance):
    """Lid for a stepped (rebated) opening: upper plate + plug + grip bar; planks on top."""
    b = Body(name, WOOD, 'castle_interior')
    hw, hl = size
    top = thickness / 2
    b.box('add', 0, 0, thickness - top, hw - 2 * clearance, hl - 2 * clearance, top, 'coperchio')
    b.box('add', 0, 0, 0, hw - 2 * 1.2 - 2 * clearance, hl - 2 * 1.2 - 2 * clearance, thickness - top + EPS, 'tappo')
    b.box('add', 0, 0, thickness - EPS, min(hw * .5, 8.), 1.6, 1.4, 'maniglia')
    for i in range(1, int(hw // 4)):
        b.box('cut', -hw / 2 + i * 4, 0, thickness - .35, .5, hl, 1., 'giunto tavole')
    return b


def _stepped_opening(body, x, y, z_top, size, thickness, label):
    hw, hl = size
    body.box('cut', x, y, z_top - thickness / 2, hw, hl, thickness / 2 + EPS, label + ' battuta')
    body.box('cut', x, y, z_top - thickness - EPS, hw - 2.4, hl - 2.4, thickness + 2 * EPS, label)


def floor_level(shape='round', inner=24., thickness=2.4, clearance=.25, hatch=(10, 10), hatch_at=None, stair='none',
                stair_radius=None, newel=None, stair_size=None, shaft=None, label='Solaio', notches=0, ledge=2.):
    """Removable floor plate resting on ``floor_ledges`` (+ hatch lid), wooden planks on top.

    inner: interior radius (round) or side / (w, l) (square). hatch: (w, l) or None.
    stair 'spiral': annular-sector opening (120°) from the newel to ``stair_radius``; the plate
    keeps a ring around the newel post. stair 'straight': rectangular opening ``stair_size``.
    shaft: (x, y, d) cable shaft hole. Local z = 0 at the underside (place on the ledge top).
    notches (round): rim notches for bayonet ledge tabs (``floor_ledges(tabs=...)``), centred at
    0, 360/n… degrees; the plate rests turned by 180/n so the tabs sit under solid rim.
    spiral: the plate also has a hole for the newel post and its knob (the stair passes through).
    """
    t = _pos('Spessore solaio', thickness, 1.2, 10)
    clearance = _clr('Solaio', clearance)
    b = Body(label, WOOD, 'castle_interior')
    if shape == 'round':
        _check(float(inner) - clearance >= 6, f'Solaio: interno troppo piccolo (raggio {float(inner):.1f} mm, minimo {6 + clearance:.1f})')
        r = float(inner) - clearance
        b.zcyl('add', 0, 0, 0, 2 * r, t, 'solaio')
        span = r
    else:
        a, c = (inner, inner) if np.isscalar(inner) else inner
        _check(min(a, c) - 2 * clearance >= 12, f'Solaio: interno troppo piccolo ({a:.1f} x {c:.1f} mm, minimo 12 mm per lato)')
        b.box('add', 0, 0, 0, a - 2 * clearance, c - 2 * clearance, t, 'solaio')
        r = max(a, c) / 2
        span = min(a, c) / 2
    for i in range(-int(r // 4), int(r // 4) + 1):
        b.box('cut', i * 4., 0, t - .35, .5, 2 * r + 2, 1., 'giunto tavole')
    parts = []
    if stair == 'spiral':
        rs = stair_radius or span - 1
        rn = newel or 3.
        _check(rs - rn > 6, 'Solaio: apertura scala a chiocciola troppo stretta')
        a0, a1 = radians(-60), radians(60)
        o = Outline((rn * cos(a0) + 0, rn * sin(a0)))
        o.line(rs * cos(a0), rs * sin(a0)).arc_to(rs * cos(a1), rs * sin(a1), (0, 0)).line(rn * cos(a1), rn * sin(a1)).arc_to(rn * cos(a0), rn * sin(a0), (0, 0), cw=True)
        b.prism('cut', (0, 0, -EPS), (0, 0, 1), (1, 0, 0), o.profile(), t + 2 * EPS, 'apertura scala')
        # the newel post (and its knob, rn + 0.8) goes through every floor
        b.zcyl('cut', 0, 0, -EPS, 2 * (rn + .8 + clearance), t + 2 * EPS, 'foro colonna')
    elif stair == 'straight':
        sw, sl = stair_size or (span * .6, span)
        b.box('cut', span * .2, 0, -EPS, sl, sw, t + 2 * EPS, 'apertura scala')
    elif stair != 'none':
        raise ValueError('Solaio: scala nessuna, chiocciola o dritta')
    if hatch:
        hw, hl = hatch
        hx, hy = hatch_at or (-span * .45, 0)
        _check(hw >= 6 and hl >= 6, 'Botola: minimo 6 x 6 mm')
        _check(abs(hx) + hw / 2 + 1.2 <= span and abs(hy) + hl / 2 + 1.2 <= span, 'Botola: non entra nel solaio, riduci la botola o spostala')
        _stepped_opening(b, hx, hy, t, (hw, hl), t, 'botola')
        parts.append(_hatch_lid(f'{label} botola', 'square', (hw, hl), t, clearance).part((hx, hy, 0)))
    if shaft:
        x, y, d = shaft
        _check(d > 0, 'Solaio: diametro pozzo cavi non valido')
        b.zcyl('cut', x, y, -EPS, d + 1., t + 2 * EPS, 'passaggio pozzo cavi')
    if notches and notches > 0:
        _check(shape == 'round', 'Solaio: tacche a baionetta solo per i solai tondi')
        nd = bayonet_notch_deg(inner, clearance)
        r_in = float(inner) - float(ledge) - .5
        _check(r_in > 4 and nd * notches < 300, 'Solaio: troppo piccolo per le tacche a baionetta')
        for k in range(int(notches)):
            a0, a1 = radians(k * 360. / notches - nd / 2), radians(k * 360. / notches + nd / 2)
            ro = float(inner) + 1.
            o = Outline((r_in * cos(a0), r_in * sin(a0)))
            o.line(ro * cos(a0), ro * sin(a0)).arc_to(ro * cos(a1), ro * sin(a1), (0, 0)).line(r_in * cos(a1), r_in * sin(a1)).arc_to(r_in * cos(a0), r_in * sin(a0), (0, 0), cw=True)
            b.prism('cut', (0, 0, -EPS), (0, 0, 1), (1, 0, 0), o.profile(), t + 2 * EPS, f'tacca baionetta {k + 1}')
    parts.insert(0, b.part())
    return parts


def spiral_stair(radius, z0, z1, newel=3., step_rise=None, steps_per_turn=None, handed='ccw', start_angle=0., masonry=None,
                 label='Scala a chiocciola'):
    """Spiral stair part fitting a round interior of ``radius`` (pass interior radius - clearance).

    Newel post + wedge steps (rise = one course by default). Each step overlaps the step below by
    half a tread and steps_per_turn keeps the free tread edge <= 8 mm, so it prints upright
    without supports. Returns parts (one solid).
    """
    m = masonry or Masonry()
    r = _pos('Raggio scala', radius, 6, 300)
    rn = _pos('Raggio colonna', newel, 1, r - 4)
    rise = step_rise or m.course
    _check(2 <= rise <= 20 and z1 - z0 >= 2 * rise, 'Scala a chiocciola: alzata o altezza non valide')
    spt = steps_per_turn or max(8, ceil(2 * pi * r / 8.))
    n = int((z1 - z0) // rise)
    da = 2 * pi / spt
    sg = 1 if handed == 'ccw' else -1
    b = Body(label, STONE, 'castle_interior')
    b.zcyl('add', 0, 0, z0, 2 * rn, n * rise + 2.4, 'colonna')
    for k in range(n):
        a0 = radians(start_angle) + sg * (k * da - da * .5)
        a1 = radians(start_angle) + sg * ((k + 1) * da)
        if sg < 0:
            a0, a1 = a1, a0
        ztop = z0 + (k + 1) * rise
        o = Outline((rn * .5 * cos(a0), rn * .5 * sin(a0)))
        o.line(r * cos(a0), r * sin(a0)).arc_to(r * cos(a1), r * sin(a1), (0, 0)).line(rn * .5 * cos(a1), rn * .5 * sin(a1))
        b.prism('add', (0, 0, ztop - rise - (EPS if k else 0)), (0, 0, 1), (1, 0, 0), o.profile(), rise + (EPS if k else 0), f'gradino {k + 1}')
    b.revolve('add', (0, 0, z0 + n * rise + 2.4 - EPS), (0, 0, 1), (1, 0, 0), polygon([(0, 0), (rn + .8, 0), (0, rn + .8)]), 360, 'pomo colonna')
    p = b.part()
    p['stair'] = dict(steps=n, steps_per_turn=spt, rise=rise, top=z0 + n * rise)
    return [p]


def straight_stair(width=12., rise=None, run=None, steps=6, masonry=None, label='Scala dritta'):
    """Straight stair, solid underneath (prints with no overhang). Local: climbs along +X from x=0, width along Y."""
    m = masonry or Masonry()
    h = rise or m.course
    g = run or max(h, 1.2 * h)
    _check(1 <= steps <= 60 and _pos('Larghezza scala', width, 4, 200) > 0, 'Scala dritta: numero di gradini o larghezza non validi')
    pts = [(0, 0)]
    for k in range(steps):
        pts += [(k * g, (k + 1) * h), ((k + 1) * g, (k + 1) * h)]
    pts += [(steps * g, 0)]
    b = Body(label, STONE, 'castle_interior')
    b.prism('add', (0, width / 2, 0), (0, -1, 0), (1, 0, 0), polygon(pts), width, 'scala')
    return [b.part()]


def roof_access(body, origin, size=(12, 12), thickness=3., clearance=.25, label='Botola tetto'):
    """Stepped hatch opening through a roof/platform whose top is at origin z; returns the lid part."""
    x, y, z = origin
    w, l = size
    _check(w >= 6 and l >= 6 and thickness >= 1.6, 'Botola tetto: almeno 6 x 6 mm e spessore 1,6 mm')
    clearance = _clr('Botola tetto', clearance)
    _stepped_opening(body, x, y, z, (w, l), thickness, label)
    return [_hatch_lid(f'{label} coperchio', 'square', (w, l), thickness, clearance).part((x, y, z - thickness))]
