"""Exact geometric helpers for castle decor and habitat pieces (no meshes, no polygons for curves).

Conventions (mm, Z up):
    wall-mounted pieces: wall surface on the plane y = 0, the piece projects toward -Y
    (the viewer side); 'xz' profiles are drawn as (x, z) and extruded along Y.
Every helper returns CadQuery solids or ``Profile2D`` contours made of lines and true
circular arcs, ready for ``Body.solid`` / ``Body.prism``.
"""
import math
from math import cos, sin, radians, sqrt, pi
import random

import cadquery as cq

from ..brep_kit import Outline, Profile2D, circle, polygon, rounded_rect, rounded_polygon, EPS
from ..track.builder import _spline, _pipe

# Palette (one colour per printable part)
STONE = '#d9c59c'
STONE_DARK = '#b9a27a'
TILE = '#a8382b'
WOOD = '#a8743f'
WOOD_DARK = '#7c5230'
IRON = '#3d3a38'
GOLD = '#c9a227'
BRONZE = '#a8783a'
CLEAR = '#cfe6ee'
CLOTH = '#8e1f22'
ROCK = '#8f8473'
GREEN = '#6f8f4a'
WATER = '#5aa7c7'
WARM = '#ffd27a'


# ---------------------------------------------------------------------------
# options
# ---------------------------------------------------------------------------
class Opts:
    """Typed access to ``settings.options`` merged over the piece defaults."""

    def __init__(self, defaults, given):
        self.d = {**defaults, **(given or {})}

    def num(self, key, default, lo=None, hi=None, label=None):
        v = self.d.get(key, default)
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise ValueError(f'Opzione «{label or key}»: valore numerico richiesto')
        v = float(v)
        if (lo is not None and v < lo - 1e-9) or (hi is not None and v > hi + 1e-9):
            raise ValueError(f'Opzione «{label or key}» = {v:g} fuori intervallo [{lo:g}, {hi:g}]')
        return v

    def int(self, key, default, lo=None, hi=None, label=None):
        return int(round(self.num(key, default, lo, hi, label)))

    def flag(self, key, default):
        v = self.d.get(key, default)
        if isinstance(v, str):
            return v.strip().lower() in ('1', 'true', 'si', 'sì', 'yes', 'on')
        return bool(v)

    def choice(self, key, default, allowed, label=None):
        v = str(self.d.get(key, default))
        if v not in allowed:
            raise ValueError(f'Opzione «{label or key}» = «{v}» non valida (ammessi: {", ".join(allowed)})')
        return v


# ---------------------------------------------------------------------------
# solids
# ---------------------------------------------------------------------------
def V(p):
    return cq.Vector(float(p[0]), float(p[1]), float(p[2]))


def rot(shape, axis, deg, center=(0, 0, 0)):
    if abs(deg) < 1e-12:
        return shape
    return shape.rotate(V(center), V(center) + V(axis), deg)


def mv(shape, d):
    return shape.translate(V(d))


def cyl(a, b, d):
    """Exact cylinder of diameter d between points a and b."""
    ax = [b[i] - a[i] for i in range(3)]
    h = math.sqrt(sum(x * x for x in ax))
    return cq.Solid.makeCylinder(d / 2, h, V(a), V([x / h for x in ax]))


def sphere(c, d):
    return cq.Solid.makeSphere(d / 2, V(c), angleDegrees1=-90, angleDegrees2=90)


def torus(R, r, c=(0, 0, 0), axis=(0, 0, 1)):
    return cq.Solid.makeTorus(R, r, V(c), V(axis))


def box(x0, y0, z0, x1, y1, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V((x0, y0, z0)))


def rbox(x0, y0, z0, x1, y1, z1, r):
    """Box with every edge rounded by an exact fillet of radius r."""
    s = box(x0, y0, z0, x1, y1, z1)
    r = min(r, (abs(x1 - x0)) / 2.05, abs(y1 - y0) / 2.05, abs(z1 - z0) / 2.05)
    if r <= 1e-3:
        return s
    try:
        out = s.fillet(r, s.Edges())
        return out if out.isValid() else s
    except Exception:
        return s


def plane_prism(profile, origin, normal, x_dir, height, grow=0.):
    """Extrude a 2D profile drawn in (x_dir, normal x x_dir) along ``normal``.
    ``grow`` > 0 offsets the outline outward first (exact: arcs stay arcs, corners rounded)."""
    n = _norm(normal); x = _norm(x_dir)
    pl = cq.Plane(origin=tuple(map(float, origin)), xDir=x, normal=n)
    w = profile.wire(pl)
    if grow:
        try:
            w = w.offset2D(grow, 'arc')[0]
        except Exception:       # OCCT fails 'arc' on some all-G1 arc loops; with no corners 'tangent' is the same offset
            w = w.offset2D(grow, 'tangent')[0]
    face = cq.Face.makeFromWires(w)
    return cq.Solid.extrudeLinear(face, V(n) * float(height))


def xz(profile, y0, y1, grow=0.):
    """Profile drawn as (x, z), extruded between y0 and y1 (any order)."""
    y0, y1 = sorted((y0, y1))
    return plane_prism(profile, (0, y1, 0), (0, -1, 0), (1, 0, 0), y1 - y0, grow)


def xy(profile, z0, z1):
    """Plan profile (x, y) extruded between z0 and z1."""
    z0, z1 = sorted((z0, z1))
    return plane_prism(profile, (0, 0, z0), (0, 0, 1), (1, 0, 0), z1 - z0)


def yz(profile, x0, x1):
    """Profile drawn as (y, z), extruded between x0 and x1."""
    x0, x1 = sorted((x0, x1))
    return plane_prism(profile, (x0, 0, 0), (1, 0, 0), (0, 1, 0), x1 - x0)


def revolve(profile, angle=360, center=(0, 0, 0), axis=(0, 0, 1), x_dir=(1, 0, 0)):
    """Revolve a (radial, axial) profile around ``axis``."""
    ax = _norm(axis); xd = _norm(x_dir)
    nrm = _norm(_cross(xd, ax))
    pl = cq.Plane(origin=tuple(map(float, center)), xDir=xd, normal=nrm)
    face = cq.Face.makeFromWires(profile.wire(pl))
    return cq.Solid.revolve(face, angle, V(center), V(center) + V(ax))


def loft_polys(polys, ruled=True):
    """Ruled loft through planar 3D polygons (lists of points), e.g. pyramid courses."""
    wires = [cq.Wire.makePolygon([V(p) for p in poly] + [V(poly[0])]) for poly in polys]
    return cq.Solid.makeLoft(wires, ruled)


def pipe(points, d, t0=None, t1=None):
    """Circular tube of diameter d along a smooth spline through ``points`` (exact radius)."""
    path = _spline([tuple(map(float, p)) for p in points], t0, t1)
    e = path.Edges()[0]
    start = e.startPoint(); tan = e.tangentAt(0)
    prof = cq.Wire.assembleEdges([cq.Edge.makeCircle(d / 2, start, tan)])
    return _pipe(path, cq.Face.makeFromWires(prof))


def compound(shapes):
    return cq.Compound.makeCompound([s for s in shapes if s is not None])


def _norm(a):
    n = math.sqrt(sum(x * x for x in a))
    return tuple(float(x) / n for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


# ---------------------------------------------------------------------------
# exact 2D profiles
# ---------------------------------------------------------------------------
def round_arch(w, hs, y0=0., grow=0.):
    """Opening of width w: straight jambs up to spring height hs, semicircular head.

    ``grow`` offsets the whole contour outward (exact parallel offset)."""
    r = w / 2 + grow
    o = Outline((-r, y0 - grow))
    o.line(r, y0 - grow).line(r, hs).arc_to(-r, hs, (0, hs))
    return o.profile()


def round_arch_top(w, hs, grow=0.):
    """Apex height of ``round_arch``."""
    return hs + w / 2 + grow


def pointed_arch(w, hs, k=1., y0=0., grow=0.):
    """Gothic (two-centred) arch, radius k*w (k=1: equilateral), centres on the spring line.

    ``grow`` > 0 offsets outward exactly (same centres, radius + grow)."""
    R = k * w
    c = R - w / 2               # |x| of the centres
    Rg = R + grow
    apex = hs + sqrt(Rg * Rg - c * c)
    xs = w / 2 + grow
    o = Outline((-xs, y0 - grow))
    o.line(xs, y0 - grow).line(xs, hs)
    o.arc_to(0, apex, (-c, hs))
    o.arc_to(-xs, hs, (c, hs))
    return o.profile()


def pointed_apex(w, hs, k=1., grow=0.):
    R = k * w; c = R - w / 2
    return hs + sqrt((R + grow) ** 2 - c * c)


def segment_arch(span, rise, y0, thick=None):
    """Segmental arch soffit radius and centre height for ``span`` and ``rise``."""
    R = (span * span / 4 + rise * rise) / (2 * rise)
    return R, y0 + rise - R


def heater(W, H, s=.36, b=0.):
    """Heater shield (flat top, straight upper sides, arcs to the point), offset inward by b."""
    hs = H * (1 - s)                     # where the arcs start (tangent to the sides)
    R = ((W / 2) ** 2 + hs ** 2) / W     # arc through the bottom point (0, 0)
    cx = W / 2 - R
    Rb = R - b
    yb = hs - sqrt(Rb * Rb - cx * cx)    # inner bottom point
    xs = W / 2 - b
    top = H - b
    rc = min(2.0, xs * .2)
    o = Outline((0, top))
    o.fillet_to((xs, top), (xs, hs), rc)
    o.line(xs, hs)
    o.arc_to(0, yb, (cx, hs), cw=True)
    o.arc_to(-xs, hs, (-cx, hs), cw=True)
    o.fillet_to((-xs, top), (0, top), rc)
    return o.profile()


def capsule(p0, p1, r):
    """Stadium shape between two points (exact semicircles)."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    a = (p0[0] + nx * r, p0[1] + ny * r)
    b = (p1[0] + nx * r, p1[1] + ny * r)
    c = (p1[0] - nx * r, p1[1] - ny * r)
    d = (p0[0] - nx * r, p0[1] - ny * r)
    o = Outline(d)
    o.line(*c).arc_to(*b, p1).line(*a).arc_to(*d, p0)
    return o.profile()


def arc_band(c, r0, r1, a0, a1, grow=0.):
    """Annular sector between radii r0<r1 from angle a0 to a1 (degrees, CCW) whose ends are
    concave half circles (fish-tail ends). ``grow`` > 0 gives the exact outward offset:
    radii r1+g / r0-g, end arcs of radius hw-g on the same centres, corners rounded with radius g."""
    a0, a1 = radians(a0), radians(a1)
    rm, hw = (r0 + r1) / 2, (r1 - r0) / 2
    P = lambda r, a: (c[0] + r * cos(a), c[1] + r * sin(a))
    g = min(grow, hw * .8)
    if g <= 0:
        o = Outline(P(r1, a0))
        o.arc_to(*P(r1, a1), c)
        o.arc_to(*P(r0, a1), P(rm, a1), cw=True)
        o.arc_to(*P(r0, a0), c, cw=True)
        o.arc_to(*P(r1, a0), P(rm, a0), cw=True)
        return o.profile()

    def toward(k, m, d):            # point at distance d from k toward m
        return (k[0] + (m[0] - k[0]) * d / hw, k[1] + (m[1] - k[1]) * d / hw)
    K1, J1, M1 = P(r1, a1), P(r0, a1), P(rm, a1)
    K0, J0, M0 = P(r1, a0), P(r0, a0), P(rm, a0)
    o = Outline(P(r1 + g, a0))
    o.arc_to(*P(r1 + g, a1), c)
    o.arc_to(*toward(K1, M1, g), K1)
    o.arc_to(*toward(J1, M1, g), M1, cw=True)
    o.arc_to(*P(r0 - g, a1), J1)
    o.arc_to(*P(r0 - g, a0), c, cw=True)
    o.arc_to(*toward(J0, M0, g), J0)
    o.arc_to(*toward(K0, M0, g), M0, cw=True)
    o.arc_to(*P(r1 + g, a0), K0)
    return o.profile()


def arcs_profile(start, segments):
    """Closed exact contour from ``start`` through segments ('line', p) / ('arc', mid, end)."""
    edges = []
    cur = (float(start[0]), float(start[1]))
    for seg in segments:
        if seg[0] == 'line':
            end = tuple(map(float, seg[1]))
            edges.append(('line', cur, end))
        else:
            mid, end = tuple(map(float, seg[1])), tuple(map(float, seg[2]))
            edges.append(('arc', cur, mid, end))
        cur = end
    if math.dist(cur, start) > 1e-9:
        edges.append(('line', cur, tuple(map(float, start))))
    return Profile2D('outline', edges)


def fleur_de_lis(s=1.):
    """Fleur-de-lis (height s, width ~ .9 s, base y = 0) from exact three-point arcs: lancet
    centre petal, hooked side petals, band and three-lobed foot. Returns closed profiles."""
    k = s
    P = lambda x, y: (x * k, y * k)
    M = lambda pts: [(-x, y) for x, y in pts]
    out = []
    # central petal
    out.append(arcs_profile(P(-.09, .35), [
        ('arc', P(-.165, .55), P(-.115, .75)), ('arc', P(-.065, .89), P(0, 1.0)),
        ('arc', P(.065, .89), P(.115, .75)), ('arc', P(.165, .55), P(.09, .35))]))
    # side petals (lunes curling outward and down) and side feet
    for sg in (1, -1):
        f = (lambda x, y: P(x * sg, y))
        pet = [f(.07, .35), ('arc', f(.3, .7), f(.45, .41)), ('arc', f(.25, .52), f(.07, .35))]
        foot = [f(.05, .28), ('arc', f(.24, .27), f(.28, .1)), ('arc', f(.14, .17), f(.05, .28))]
        for shp in (pet, foot):
            st = shp[0]; segs = [('arc', shp[1][1], shp[1][2]), ('arc', shp[2][1], shp[2][2])]
            if sg < 0:   # keep CCW orientation after mirroring
                st = shp[0]; segs = [('arc', shp[2][1], shp[1][2]), ('arc', shp[1][1], shp[0])]
                prof = arcs_profile(shp[0], [('arc', shp[1][1], shp[1][2]), ('arc', shp[2][1], shp[2][2])])
            else:
                prof = arcs_profile(st, segs)
            out.append(prof)
    # band
    out.append(rounded_rect(-.25 * k, .27 * k, .25 * k, .36 * k, .035 * k))
    # central foot (lancet pointing down)
    out.append(arcs_profile(P(-.075, .28), [('arc', P(-.06, .14), P(0, .02)), ('arc', P(.06, .14), P(.075, .28))]))
    return out


def lion_shapes(s=1., grow=0.):
    """Stylised rampant lion facing the viewer's left, about .9 s wide x 1.0 s tall (base y = 0).

    Union of exact contours (circles, stadiums, annular bands): scalloped mane, head with
    open jaw, arched body, raised clawed fore paws, hind legs with thigh, S tail with tuft."""
    k = s
    P = lambda x, y: (x * k, y * k)
    g = grow                                    # exact outward offset: every contour grows by g
    C = lambda r, x, y: circle(r * k + g, x * k, y * k)
    S = lambda a, b, r: capsule(P(*a), P(*b), r * k + g)
    out = [
        S((.06, .2), (.14, .52), .12),           # haunch -> chest
        S((.14, .52), (.08, .7), .11),           # chest, leaning forward
        C(.13, .17, .3),                         # thigh
        C(.135, .1, .79),                        # mane core
        C(.085, -.02, .84),                      # head
        S((-.06, .86), (-.17, .85), .035),       # upper jaw
        S((-.06, .8), (-.15, .76), .03),         # lower jaw (open mouth)
        S((.02, .92), (.0, .99), .025),          # ear
        # fore legs, raised
        S((.06, .66), (-.13, .68), .04), S((-.13, .68), (-.2, .8), .035),
        S((.06, .56), (-.12, .52), .04), S((-.12, .52), (-.21, .6), .035),
        # hind legs
        S((.12, .24), (-.06, .1), .05), S((-.06, .1), (-.16, .1), .035),
        S((.22, .22), (.24, .02), .045), S((.24, .02), (.34, .0), .035),
        # tail: S curve of two bands + tuft
        arc_band(P(.36, .26), .1 * k, .14 * k, -100, 80, g),
        arc_band(P(.36, .5), .1 * k, .14 * k, 100, 260, g),
        C(.05, .32, .63), C(.035, .38, .66),
        S((.25, .21), (.34, .145), .022),        # tail root from the haunch (one connected figure)
    ]
    # scalloped mane: ring of small circles
    for i in range(9):
        a = radians(40 + i * 30)
        out.append(C(.045, .1 + .14 * cos(a), .79 + .14 * sin(a)))
    # claws on the raised paws
    for (x, y) in ((-.2, .8), (-.21, .6)):
        for d in (-.03, 0, .03):
            out.append(S((x, y), (x - .05, y + d + .02), .014))
    return out


# ---------------------------------------------------------------------------
# relief / texture tools
# ---------------------------------------------------------------------------
def emblem_solids(kind, cx, cz, size, y_face, depth, y_dir=-1, grow=0.):
    """Raised emblem on a vertical face at y = y_face, rising ``depth`` toward y_dir.

    kind: 'lion' | 'chevron' | 'cross' | 'fleur' | 'none'.  Returns a list of solids.
    ``grow`` offsets every contour outward (recess for a separate inlaid emblem)."""
    if kind == 'none':
        return []
    y0 = y_face - y_dir * .3          # anchor slightly inside the face (solid fuse)
    y1 = y_face + y_dir * depth
    out = []
    if kind == 'lion':
        for p in lion_shapes(size, grow):       # grown exactly (offset2D is unreliable on its arc bands)
            out.append(mv(xz(p, y0, y1), (cx - .03 * size, 0, cz - .45 * size)))
    elif kind == 'fleur':
        for p in fleur_de_lis(size):
            out.append(mv(xz(p, y0, y1, grow), (cx, 0, cz - .5 * size)))
    elif kind == 'cross':
        a = size * .5; t = size * .11
        out.append(xz(rounded_rect(cx - t, cz - a, cx + t, cz + a, t * .3), y0, y1, grow))
        out.append(xz(rounded_rect(cx - a * .75, cz + a * .25 - t, cx + a * .75, cz + a * .25 + t, t * .3), y0, y1, grow))
    elif kind == 'chevron':
        w = size * .55; t = size * .16; h = size * .45
        pts = [(cx - w, cz - h * .55), (cx, cz + h * .55), (cx + w, cz - h * .55),
               (cx + w - t * 1.1, cz - h * .55), (cx, cz + h * .55 - t * 1.5), (cx - w + t * 1.1, cz - h * .55)]
        out.append(xz(rounded_polygon(pts, [t * .2, t * .25, t * .2, t * .15, t * .2, t * .15]), y0, y1, grow))
    else:
        raise ValueError(f'Emblema «{kind}» non disponibile (lion, chevron, cross, fleur, none)')
    return out


def wave_band(width, thick, amp, waves, x0=0., y_mid=0., extra_front=0.):
    """Plan (x, y) band following a sine-like wave made of tangent circular arcs.

    Each half wave is one arc (radius rho, turning 2*theta), alternating sides, so the two
    offset edges are concentric arcs: an exact parallel band of ``thick`` (+ ``extra_front``
    toward -Y). Spans x0 - lambda/4 .. beyond x0 + width (trim afterwards)."""
    lam = width / max(waves, .25)
    half = lam / 2
    if amp < 1e-3:
        return rounded_rect(x0 - 1, y_mid - thick / 2 - extra_front, x0 + width + 1, y_mid + thick / 2, 0)
    th = 2 * math.atan(4 * amp / lam)
    rho = (lam / 4) / sin(th)
    h_l, h_r = thick / 2, thick / 2 + extra_front
    if rho - max(h_l, h_r) < .2:
        raise ValueError('Onda troppo stretta per lo spessore del tessuto')
    n = int(math.ceil((width + half / 2) / half)) + 1
    xs = x0 - half / 2
    arcs = []  # (centre, a_start, a_end, cw)
    for i in range(n):
        xa = xs + i * half
        sgn = 1 if i % 2 == 0 else -1          # +1: bump up (CW, centre below)
        cx = xa + half / 2
        cy = y_mid - sgn * rho * cos(th) + sgn * 0  # chord on y_mid
        cy = y_mid - sgn * rho * cos(th)
        if sgn > 0:
            arcs.append(((cx, cy), pi / 2 + th, pi / 2 - th, True))
        else:
            arcs.append(((cx, cy), -pi / 2 - th, -pi / 2 + th, False))
    P = lambda c, r, a: (c[0] + r * cos(a), c[1] + r * sin(a))

    def side_r(cw, left):
        # left (+Y) offset: CW arcs (centre below) -> rho + h ; CCW (centre above) -> rho - h
        if left:
            return rho + h_l if cw else rho - h_l
        return rho - h_r if cw else rho + h_r
    c0, a0, _, cw0 = arcs[0]
    o = Outline(P(c0, side_r(cw0, True), a0))
    for c, a, b, cw in arcs:
        o.arc_to(*P(c, side_r(cw, True), b), c, cw=cw)
    c, a, b, cw = arcs[-1]
    o.line(*P(c, side_r(cw, False), b))
    for c, a, b, cw in reversed(arcs):
        o.arc_to(*P(c, side_r(cw, False), a), c, cw=not cw)
    return o.profile()


def wavy_slab(width, height, thick, amp, waves, x0=0., z0=0., y_mid=0., extra_front=0.):
    """Vertical cloth slab (width along X, height along Z) waving in Y; exact arcs, extruded."""
    return xy(wave_band(width, thick, amp, waves, x0, y_mid, extra_front), z0, z0 + height)


def wave_y(x, width, amp, waves, x0=0.):
    return amp * sin(2 * pi * waves * (x - x0) / width)


def joint_grooves_face(x0, x1, z0, z1, y_face, course, unit, joint, depth, seed, stagger=.5, y_dir=-1, keep=None):
    """Ashlar joint grooves on a vertical face (y = y_face, material behind toward -y_dir).

    Returns thin box solids to CUT: horizontal bed joints every ``course`` and staggered
    head joints with seeded lengths (unit +/-). ``keep(x, z)`` -> False skips a joint."""
    rnd = random.Random(seed)
    cuts = []
    ya = y_face - y_dir * depth
    yb = y_face + y_dir * 1.0
    n = max(1, int(round((z1 - z0) / course)))
    h = (z1 - z0) / n
    for i in range(1, n):
        z = z0 + i * h
        cuts.append(box(x0 - 1, ya, z - joint / 2, x1 + 1, yb, z + joint / 2))
    for i in range(n):
        za, zb = z0 + i * h, z0 + (i + 1) * h
        x = x0 + (stagger * unit if i % 2 else 0) + unit * (.6 + .8 * rnd.random())
        while x < x1 - unit * .45:
            if keep is None or keep(x, (za + zb) / 2):
                cuts.append(box(x - joint / 2, ya, za, x + joint / 2, yb, zb))
            x += unit * (.75 + .6 * rnd.random())
    return cuts


def voussoir_grooves(cx, cz, r0, r1, a0, a1, count, y0, y1, joint):
    """Radial joint slots between arch stones (centre (cx, cz) in XZ), cut between y0..y1."""
    cuts = []
    for i in range(1, count):
        a = radians(a0 + (a1 - a0) * i / count)
        ux, uz = cos(a), sin(a)
        nx, nz = -uz, ux
        p = [(cx + ux * (r0 - .5) + nx * joint / 2, cz + uz * (r0 - .5) + nz * joint / 2),
             (cx + ux * (r1 + .5) + nx * joint / 2, cz + uz * (r1 + .5) + nz * joint / 2),
             (cx + ux * (r1 + .5) - nx * joint / 2, cz + uz * (r1 + .5) - nz * joint / 2),
             (cx + ux * (r0 - .5) - nx * joint / 2, cz + uz * (r0 - .5) - nz * joint / 2)]
        cuts.append(xz(polygon(p), y0, y1))
    return cuts


def tumbled_block(x0, y0, z0, x1, y1, z1, r, rnd, jitter=.25):
    """A rounded 'tumbled stone' block with seeded size jitter (exact fillets)."""
    j = lambda: (rnd.random() - .5) * 2 * jitter
    return rbox(x0 + j(), y0 + j(), z0 + j() * .5, x1 - j(), y1 - j(), z1 - j() * .5, r * (.8 + .4 * rnd.random()))


def boulder(c, size, rnd, flat=.75):
    """Seeded rounded rock: filleted box with random proportions and orientation."""
    a = size * (.75 + .5 * rnd.random()); b = size * (.6 + .5 * rnd.random()); h = size * flat * (.6 + .5 * rnd.random())
    s = rbox(-a / 2, -b / 2, -h / 2, a / 2, b / 2, h / 2, min(a, b, h) * (.28 + .12 * rnd.random()))
    s = rot(s, (0, 0, 1), rnd.uniform(0, 180))
    s = rot(s, (1, 0, 0), rnd.uniform(-18, 18))
    s = rot(s, (0, 1, 0), rnd.uniform(-18, 18))
    return mv(s, c)


def course_tools(ab, at, za, zb, t, w, joints, groove=.5):
    """Scalloped-tile cut tools for one roof course on the face whose outward normal lies in XZ.

    The course outer line runs from (ab, za) (tile butt, thickness t) to (at, zb). Each tile
    of width w has a semicircular lower end: between tiles a cusp (line + two tangent arcs)
    is removed, plus a head-joint groove up the course. ``joints``: tangential (y) positions."""
    dr, dz = at - ab, zb - za
    L = math.hypot(dr, dz)
    sx, sz = dr / L, dz / L
    n = (sz, 0., -sx)
    if n[0] < 0:
        n = (-n[0], 0., -n[2])
    org = (ab - n[0] * t, 0, za - n[2] * t)
    tools = []
    r = w / 2
    g = min(groove, r * .5)
    ag = math.acos((r - g / 2) / r)          # where the groove leaves each tile arc
    yg = r - r * sin(ag)
    for j in joints:
        o = Outline((j - r, -1.5))
        o.line(j - r, 0)
        if L > r + .5:
            o.arc_to(j - g / 2, yg, (j - r, r)).line(j - g / 2, L + 1).line(j + g / 2, L + 1).line(j + g / 2, yg)
            o.arc_to(j + r, 0, (j + r, r))
        else:
            o.arc_to(j, r, (j - r, r)).arc_to(j + r, 0, (j + r, r))
        o.line(j + r, -1.5)
        tools.append(plane_prism(o.profile(), org, n, (0, 1, 0), t + 2))
    return tools


def bent_path(points, bend):
    """G1 wire through 3D ``points``: straight segments joined by exact circular arcs of radius ``bend``."""
    import numpy as np
    P = [np.array(p, float) for p in points]
    edges = []
    cur = P[0]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        u = (a - b) / np.linalg.norm(a - b); w = (c - b) / np.linalg.norm(c - b)
        cosang = float(np.clip(u @ w, -1, 1))
        half = math.acos(cosang) / 2
        if half < 1e-6 or abs(half - pi / 2) < 1e-6 or bend <= 0:
            edges.append(cq.Edge.makeLine(V(cur), V(b))); cur = b
            continue
        t = bend / math.tan(half)
        if t > min(np.linalg.norm(a - b), np.linalg.norm(c - b)) + 1e-9:
            raise ValueError('Curva troppo stretta per i segmenti del percorso')
        s, e = b + u * t, b + w * t
        bis = (u + w) / np.linalg.norm(u + w)
        ctr = b + bis * (bend / math.sin(half))
        mid = ctr + (b - ctr) / np.linalg.norm(b - ctr) * bend
        if np.linalg.norm(s - cur) > 1e-7:
            edges.append(cq.Edge.makeLine(V(cur), V(s)))
        edges.append(cq.Edge.makeThreePointArc(V(s), V(mid), V(e)))
        cur = e
    edges.append(cq.Edge.makeLine(V(cur), V(P[-1])))
    return cq.Wire.assembleEdges(edges)


def rod(points, d, bend):
    """Round rod of diameter d along a polyline with exact arc bends (single swept solid)."""
    path = bent_path(points, bend)
    e = path.Edges()[0]
    prof = cq.Wire.assembleEdges([cq.Edge.makeCircle(d / 2, e.startPoint(), e.tangentAt(0))])
    return _pipe(path, cq.Face.makeFromWires(prof))


def offset_polygon(pts, d):
    """Exact inward offset of a simple CCW polygon by d (intersection of offset edge lines)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    if area < 0:
        pts = pts[::-1]
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L          # left normal = inward for CCW
        lines.append(((x0 + nx * d, y0 + ny * d), (x1 - x0, y1 - y0)))
    out = []
    for i in range(n):
        (p, u), (q, v) = lines[i - 1], lines[i]
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-12:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        out.append((p[0] + u[0] * t, p[1] + u[1] * t))
    return out
