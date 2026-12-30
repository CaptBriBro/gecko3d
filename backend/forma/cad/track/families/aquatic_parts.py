"""Percorso acquatico: exact geometry of the printable water channel and its cover.

Cross-section (y lateral to the left, v up; v = 0 = underside of the feet, the
"underside at joints" of the track contract):

    * base / channel, printed floor-down: flat underside at ZB, 10 mm solid floor
      (wetted floor at FT), 4 mm walls up to the rim RT; 45° rim chamfer outside;
      on the rim top a 12 mm seat groove for the cover panels (U gasket); on the
      inner wall above the water line an LED groove with a 45° roof; on the right
      side a cable conduit box with a teardrop duct (no overhang > 45°);
    * every printed segment ends with flange collars: the start (upstream) face
      is FEMALE (open U O-ring groove for a Ø3 cord, ends above the max water
      level), the end face is MALE (flat); 6 × M4 bolts outside the seal, 2 Ø5
      dowels, M3 heat-set inserts on the side faces for the cover frames;
    * cover "half hexagon": regular half hexagon standing on the rim seats
      (2 inclined panels at 60° + 1 top panel, polycarbonate 3 mm). Frames
      (rings) at the module ends and at every kink, ridge rails clamp the panel
      edges with M3 screws; panels are separate REFERENCE parts with a cut list.

Joint planes (``JPlane``) carry a section map: a section point (y, v) lies at
``o + y*Y + v*k*S`` (S = n x Y, k = stretch of mitred planes), so flanges,
bolt holes, frames, rails and panels of two neighbouring spans always coincide.
"""
import math
from contextvars import ContextVar
from dataclasses import dataclass, field

import numpy as np
import cadquery as cq

from ..builder import Body, EPS, Outline, rounded_polygon, polygon, circle, rounded_rect

# --- section constants (mm) ---------------------------------------------------------------
STEP = 40.
W_STD = 100.          # inner channel width
T = 4.                # wall thickness (≥ 2.4 mm = 4+ perimeters with a 0.6 nozzle line)
ZB = 24.              # base underside (feet below)
FT = 34.              # wetted floor (10 mm solid floor)
RT = 90.              # rim top
R_IN = 8.             # inner corner fillet
LEVEL = 70.           # max water level (overflow)
FLM = 20.             # flange half width = W/2 + FLM
FL_T = 10.            # flange collar thickness
SEAT = (4., 16., 4.)  # rim seat groove: y from h+4 to h+16, depth 4
ORING_D = 3.          # O-ring cord Ø
OR_OFF, OR_W, OR_DEPTH = 5.5, 4.0, 2.3     # groove centre offset from channel, width, depth
OR_TOP = 74.          # groove legs end (round end) - above LEVEL
BOLT_D, DOWEL_D, INSERT_D = 4.5, 5.1, 4.0
TAB_GAP = .3
TAB_Z, TAB_X = 76., 4.5                     # frame-tab insert height / distance from the flange face
FOOT_X, FOOT_Y = 28., 44.
PANEL_T, SKIRT_T = 3., 2.
FRAME_END, FRAME_MID = 12., 16.
GROOVE_W, GROOVE_D = 6., 4.
PANEL_GAP = .5

# --- fits (forma.domain.fits) ----------------------------------------------------------------
# The constants above are the legacy values (commands without ``fits``). ``build_piece`` sets the
# piece FitTable here; the helpers below are what the geometry reads.
_FITS: ContextVar = ContextVar('aquatic_fits', default=None)


def _explicit():
    ft = _FITS.get()
    return None if ft is None or ft.legacy else ft


def fit(kind, legacy):
    """Clearance per side of a mating feature; ``legacy`` without explicit fits."""
    ft = _explicit()
    return float(legacy) if ft is None else ft.get(kind)


def dowel_d():
    """Hole of the Ø5 steel dowels (press fit)."""
    ft = _explicit()
    return DOWEL_D if ft is None else 5. + 2 * ft.get('press')


def tab_gap():
    """Frame tabs beside the flange sides (sliding fit)."""
    return fit('sliding', TAB_GAP)


def panel_gap():
    """Polycarbonate panels in their grooves: seat fit + 0.3 mm for hand-cut sheet."""
    ft = _explicit()
    return PANEL_GAP if ft is None else ft.get('seat') + .3


def or_depth():
    """O-ring groove depth for the Ø3 cord from the gasket compression."""
    ft = _explicit()
    return OR_DEPTH if ft is None else round(ORING_D * (1 - ft.gasket() / 100), 3)

BLUE, DARK, CLEAR, OPAL, TPU, STEEL = '#1f5fbf', '#2b2f36', '#cfe8f3', '#eef3f6', '#20232a', '#a9b0b8'


def v3(*a):
    return np.array(a if len(a) == 3 else a[0], float)


def unit(a):
    a = np.asarray(a, float)
    return a / np.linalg.norm(a)


# --- planes ---------------------------------------------------------------------------------
@dataclass
class JPlane:
    """Joint / frame plane. ``n`` points downstream, ``y`` = left; section (y, v) -> o + yY + v k S."""
    o: np.ndarray
    n: np.ndarray
    y: np.ndarray
    k: float = 1.

    @property
    def s(self):
        return np.cross(self.n, self.y)

    def at(self, y, v, off=0.):
        return self.o + y * self.y + v * self.k * self.s + off * self.n

    def tup(self, y, v, off=0.):
        return tuple(map(float, self.at(y, v, off)))

    def offset(self, d):
        return JPlane(self.o + d * self.n, self.n, self.y, self.k)


def miter_plane(o, t0, t1, u0, y):
    """Bisector plane between a span along t0 (up u0) and the next span along t1."""
    n = unit(unit(t0) + unit(t1))
    p = JPlane(v3(o), n, unit(y))
    p.k = 1. / float(np.dot(p.s, u0))
    return p


def line_hit(p0, p1, plane: JPlane, off=0.):
    """Intersection of the line p0-p1 with plane offset by ``off`` along its normal."""
    d = p1 - p0
    q = plane.o + off * plane.n
    t = np.dot(q - p0, plane.n) / np.dot(d, plane.n)
    return p0 + t * d


# --- 2D profiles ----------------------------------------------------------------------------
def teardrop(cy, cv, r):
    """Circle with a 45° roof (printable horizontal hole / duct)."""
    c45 = r / math.sqrt(2)
    o = Outline((cy + c45, cv + c45))
    o.arc_to(cy - c45, cv + c45, (cy, cv), cw=True)
    o.line(cy, cv + r * math.sqrt(2))
    return o.profile()


def _top_and_channel(o, h, k=1., e=0., leds=True, seat=True):
    """Right rim top from y=h+16, LED notch, U channel, mirrored left rim top up to y=-(h+16).

    ``o`` must stand at (h+16, RT*k). ``e`` enlarges the U (collars on curved / mitred ends)."""
    s0, s1, sd = SEAT
    if seat:
        o.line(h + s1, (RT - sd) * k).line(h + s0, (RT - sd) * k).line(h + s0, RT * k)
    o.line(h + e, RT * k)
    if leds:
        o.line(h + e, 87 * k).line(h + 3, 84 * k).line(h + 3, 76 * k).line(h + e, 76 * k)
    cv = FT * k - e + R_IN
    o.line(h + e, cv)
    o.arc_to(h + e - R_IN, cv - R_IN, (h + e - R_IN, cv), cw=True)
    o.line(-(h + e - R_IN), cv - R_IN)
    o.arc_to(-(h + e), cv, (-(h + e - R_IN), cv), cw=True)
    if leds:
        o.line(-(h + e), 76 * k).line(-(h + 3), 76 * k).line(-(h + 3), 84 * k).line(-(h + e), 87 * k)
    o.line(-(h + e), RT * k)
    o.line(-(h + s0), RT * k)
    if seat:
        o.line(-(h + s0), (RT - sd) * k).line(-(h + s1), (RT - sd) * k).line(-(h + s1), RT * k)
    return o


def body_section(W, leds=True, duct=True):
    """Channel cross-section (single closed contour, exact arcs) in (y, v)."""
    h = W / 2
    o = Outline((0, ZB))
    o.line(h + T, ZB).line(h + T, 70).line(h + FLM, 86).line(h + FLM, RT).line(h + SEAT[1], RT)
    _top_and_channel(o, h, leds=leds)
    o.line(-(h + FLM), RT).line(-(h + FLM), 86).line(-(h + T), 70)
    if duct:
        o.line(-(h + T), 54).line(-(h + FLM), 54).line(-(h + FLM), 40).line(-(h + T), ZB)
    else:
        o.line(-(h + T), ZB)
    return o.profile()


def duct_profile(W):
    return teardrop(-(W / 2 + 14), 44., 3.5)


def flange_outline(W, k=1., e=0., leds=True, notch=True):
    """Flange collar outline in plane coordinates (w = v*k). ``notch=False``: closed end wall."""
    h = W / 2
    hw = h + FLM
    o = Outline((-hw, ZB * k))
    o.line(hw, ZB * k).line(hw, RT * k - 4).arc_to(hw - 4, RT * k, (hw - 4, RT * k - 4))
    if notch:
        o.line(h + SEAT[1], RT * k)
        _top_and_channel(o, h, k, e, leds)
    o.line(-(hw - 4), RT * k).arc_to(-hw, RT * k - 4, (-(hw - 4), RT * k - 4))
    return o.profile()


def oring_band(W, k=1., w=OR_W):
    """Open U groove (plane coords) for the O-ring cord: legs end in round ends at OR_TOP."""
    h = W / 2
    wc = FT * k + R_IN
    ri, ro = R_IN + OR_OFF - w / 2, R_IN + OR_OFF + w / 2
    yi, yo = h - R_IN + ri, h - R_IN + ro
    wt = OR_TOP * k - OR_W / 2
    ym = (yi + yo) / 2
    o = Outline((yi, wt))
    o.line(yi, wc).arc_to(h - R_IN, wc - ri, (h - R_IN, wc), cw=True)
    o.line(-(h - R_IN), wc - ri).arc_to(-yi, wc, (-(h - R_IN), wc), cw=True)
    o.line(-yi, wt).arc_to(-yo, wt, (-ym, wt))
    o.line(-yo, wc).arc_to(-(h - R_IN), wc - ro, (-(h - R_IN), wc))
    o.line(h - R_IN, wc - ro).arc_to(yo, wc, (h - R_IN, wc))
    o.line(yo, wt).arc_to(yi, wt, (ym, wt))
    return o.profile()


def oring_length(W, k=1.):
    h = W / 2
    r = R_IN + OR_OFF
    legs = 2 * (OR_TOP * k - OR_W / 2 - (FT * k + R_IN))
    return legs + math.pi * r + 2 * (h - R_IN) + math.pi * OR_W / 2


def bolt_points(W):
    h = W / 2
    return [(s * (h + 11), 30.) for s in (1, -1)] + [(s * (h + 11), 58.) for s in (1, -1)] + [(s * (h + 10), 82.) for s in (1, -1)]


def dowel_points(W):
    h = W / 2
    return [(h + 14, 66.), (-(h + 14), 66.)]


def square(r=320.):
    return polygon([(-r, -r), (r, -r), (r, r), (-r, r)])


def prism_on(body, op, plane: JPlane, profile, off, depth, label=''):
    """Prism of a plane-coordinate profile, from offset ``off`` along +n by ``depth`` (negative = -n)."""
    if depth < 0:
        off, depth = off + depth, -depth
    return body.prism(op, plane.tup(0, 0, off), plane.n, plane.y, profile, depth, label)


def solid_on(plane: JPlane, profile, off, depth):
    if depth < 0:
        off, depth = off + depth, -depth
    pl = cq.Plane(origin=plane.tup(0, 0, off), xDir=tuple(plane.y), normal=tuple(plane.n))
    face = cq.Face.makeFromWires(profile.wire(pl))
    return cq.Solid.extrudeLinear(face, cq.Vector(*plane.n) * float(depth))


def halfspace_cut(body, plane: JPlane, side, label='Rifilatura'):
    """Remove everything beyond ``plane`` on ``side`` (+1 downstream, -1 upstream)."""
    prism_on(body, 'cut', plane, square(), 0, side * 600, label)


def loft_planes(pa: JPlane, pb: JPlane, pts_a, pts_b=None):
    """Ruled solid between the same section polygon mapped on two planes (exact prism / frustum)."""
    pts_b = pts_b or pts_a
    wa = cq.Wire.makePolygon([cq.Vector(*pa.at(y, v)) for y, v in pts_a], close=True)
    wb = cq.Wire.makePolygon([cq.Vector(*pb.at(y, v)) for y, v in pts_b], close=True)
    return cq.Solid.makeLoft([wa, wb], ruled=True)


def loft_profiles(pa: JPlane, pb: JPlane, prof_a, prof_b):
    """Ruled loft between two exact plane-coordinate profiles (same edge structure)."""
    wa = prof_a.wire(cq.Plane(origin=tuple(pa.o), xDir=tuple(pa.y), normal=tuple(pa.n)))
    wb = prof_b.wire(cq.Plane(origin=tuple(pb.o), xDir=tuple(pb.y), normal=tuple(pb.n)))
    return cq.Solid.makeLoft([wa, wb], ruled=True)


def slab(plane: JPlane, off, depth):
    return solid_on(plane, square(), off, depth)


# --- spans ----------------------------------------------------------------------------------
@dataclass
class Span:
    """One printed base segment between joint planes ``a`` and ``b``."""
    kind: str                       # 'line' | 'arc'
    a: JPlane
    b: JPlane
    W0: float = W_STD
    W1: float = W_STD
    t: np.ndarray = None            # line: axis
    u: np.ndarray = None            # line: up of the section
    center: np.ndarray = None       # arc
    radius: float = 0.
    sign: int = 1                   # arc: +1 left, -1 right
    phi0: float = 0.                # arc: start turn angle (rad)
    phi1: float = 0.

    @property
    def Wmax(self):
        return max(self.W0, self.W1)

    def cover_dir(self):
        return unit(self.b.o - self.a.o)


def arc_plane(center, R, sign, phi):
    r = v3(math.sin(phi), -sign * math.cos(phi), 0)
    t = v3(math.cos(phi), sign * math.sin(phi), 0)
    return JPlane(center + R * r, t, -sign * r, 1.)


def print_frame_line(sp: Span):
    """Rotation rows (x', y', z') of a line segment lying on its underside."""
    return [list(map(float, sp.t)), list(map(float, sp.a.y)), list(map(float, sp.u))]


def print_frame_arc(sp: Span):
    m = (sp.phi0 + sp.phi1) / 2
    p = arc_plane(sp.center, sp.radius, sp.sign, m)
    return [list(map(float, p.n)), list(map(float, p.y)), [0., 0., 1.]]


def segment_extent(sp: Span):
    """(length, width) of the print footprint of a base segment (analytic, before building)."""
    hw = sp.Wmax / 2 + FLM
    if sp.kind == 'arc':
        d = abs(sp.phi1 - sp.phi0)
        ro, ri = sp.radius + hw, sp.radius - hw
        return 2 * ro * math.sin(d / 2), ro - ri * math.cos(d / 2)
    vals = []
    for pl, sg in ((sp.a, -1), (sp.b, 1)):
        for v in (ZB, RT):
            p0 = sp.a.o + v * sp.u
            q = line_hit(p0, p0 + sp.t, pl)
            vals.append(float(np.dot(q - sp.a.o, sp.t)))
    return max(vals) - min(vals), 2 * hw


# --- base segment ---------------------------------------------------------------------------
def build_base(sp: Span, name, start='female', end='male', leds=True, duct=True, color=BLUE, extra=None):
    """Printed channel segment. start/end: 'female' | 'male' | 'wall' (closed end)."""
    b = Body(name, color, 'track')
    if sp.kind == 'arc':
        _arc_body(b, sp, leds, duct)
    elif abs(sp.W0 - sp.W1) > 1e-6:
        b.solid('add', loft_profiles(sp.a, sp.b, body_section(sp.W0, leds, duct), body_section(sp.W1, leds, duct)), 'Canale (raccordo)')
        if duct:
            b.solid('cut', loft_profiles(sp.a, sp.b, duct_profile(sp.W0), duct_profile(sp.W1)), 'Condotto cavi')
    else:
        _line_body(b, sp, body_section(sp.W0, leds, duct), 'Canale')
        if duct:
            _line_body(b, sp, duct_profile(sp.W0), 'Condotto cavi', 'cut')
    for plane, kind, side, W in ((sp.a, start, 1, sp.W0), (sp.b, end, -1, sp.W1)):
        _end(b, sp, plane, kind, side, W, leds)
    if sp.kind == 'line' and (abs(abs(np.dot(sp.a.n, sp.t)) - 1) > 1e-9 or abs(abs(np.dot(sp.b.n, sp.t)) - 1) > 1e-9):
        halfspace_cut(b, sp.a, -1)
        halfspace_cut(b, sp.b, 1)
    if extra:
        extra(b)
    return b


def _line_body(b, sp, profile, label, op='add'):
    ext = 0. if _square_ends(sp) else 80.
    L = float(np.dot(sp.b.o - sp.a.o, sp.t))
    b.prism(op, tuple(sp.a.o - ext * sp.t), sp.t, sp.a.y, profile, L + 2 * ext, label)


def _square_ends(sp):
    return abs(np.dot(sp.a.n, sp.t) - 1) < 1e-9 and abs(np.dot(sp.b.n, sp.t) - 1) < 1e-9


def _revolve_arc(b, op, sp, phi_a, phi_b, outline, label):
    """Revolve a section outline (x = lateral, + left; y = up) along the arc from phi_a to phi_b.

    Always about +Z so the section's up stays up: a right turn (sign -1) starts from the far
    end (phi_b) and sweeps back, instead of revolving about -Z (which would mirror Z)."""
    R, s = sp.radius, sp.sign
    phi0 = phi_a if s > 0 else phi_b
    r0 = v3(math.sin(phi0), -s * math.cos(phi0), 0)
    prof = outline.mapped(lambda p: (R - s * p[0], p[1]))
    b.revolve(op, tuple(sp.center), (0, 0, 1), tuple(r0), prof, math.degrees(phi_b - phi_a), label)


def _arc_body(b, sp, leds, duct):
    _revolve_arc(b, 'add', sp, sp.phi0, sp.phi1, body_section(sp.W0, leds, duct), 'Canale curvo')
    if duct:
        _revolve_arc(b, 'cut', sp, sp.phi0, sp.phi1, duct_profile(sp.W0), 'Condotto cavi')


def _collar(b, sp, plane, side, W, outline):
    """Flange collar: the channel's own prism (or revolve) limited to FL_T from the joint plane."""
    if sp.kind == 'arc':
        dphi = FL_T / (sp.radius - W / 2 - FLM)
        phi = sp.phi0 if side > 0 else sp.phi1 - dphi
        _revolve_arc(b, 'add', sp, phi, phi + dphi, outline, 'Flangia')
        return
    t = sp.t
    L = float(np.dot(sp.b.o - sp.a.o, t))
    prism = cq.Solid.extrudeLinear(cq.Face.makeFromWires(outline.wire(
        cq.Plane(origin=tuple(sp.a.o - 80 * t), xDir=tuple(sp.a.y), normal=tuple(t)))), cq.Vector(*t) * (L + 160))
    col = prism.intersect(slab(plane, 0, side * FL_T))
    b.solid('add', col.Solids()[0] if col.Solids() else col, 'Flangia')


def _end(b, sp, plane, kind, side, W, leds):
    """Flange (female: O-ring groove) or closed wall at one end of a segment."""
    k = plane.k
    if kind == 'wall':
        _collar(b, sp, plane, side, W, flange_outline(W, notch=False, leds=leds))
    else:
        _collar(b, sp, plane, side, W, flange_outline(W, leds=leds))
    for sy in (1, -1):
        y0 = sy * (W / 2 + FLM + EPS)
        b.cylinder('cut', plane.tup(y0, TAB_Z, side * TAB_X), tuple(-sy * plane.y), INSERT_D, 6 + EPS, 'Sede inserto M3 telaio')
    if kind == 'wall':
        return
    if kind == 'female':
        prism_on(b, 'cut', plane, oring_band(W, k), -side * EPS, side * (or_depth() + EPS), 'Sede O-ring')
    for i, (y, v) in enumerate(bolt_points(W)):
        b.cylinder('cut', plane.tup(y, v, -side * 1), tuple(side * plane.n), BOLT_D, FL_T + 2, f'Foro bullone M4 {i + 1}')
    for i, (y, v) in enumerate(dowel_points(W)):
        b.cylinder('cut', plane.tup(y, v, -side * EPS), tuple(side * plane.n), dowel_d(), 6 + EPS, f'Sede spina Ø5 {i + 1}')


def foot_inserts(b, plane: JPlane, t, side=1):
    """Blind M3 insert seats in the floor underside for two feet near ``plane``."""
    for sy in (1, -1):
        for dx in (-9, 9):
            p = plane.o + (side * FOOT_X + dx) * t + sy * FOOT_Y * plane.y + ZB * v3(0, 0, 1)
            b.cylinder('cut', tuple(p - v3(0, 0, EPS)), (0, 0, 1), INSERT_D, 6 + EPS, 'Sede inserto M3 piedino')


# --- feet -----------------------------------------------------------------------------------
def feet(plane: JPlane, t, side=1, tpu_pads=True, label=''):
    """Two adjustable feet (PETG body + M4 insert) and their anti-vibration pads under ``plane``."""
    out = []
    t = unit(v3(t[0], t[1], 0))
    yv = unit(v3(-t[1], t[0], 0))
    yaw = math.atan2(t[1], t[0])
    for sy, nm in ((1, 'sinistro'), (-1, 'destro')):
        c = plane.o + side * FOOT_X * t + sy * FOOT_Y * yv
        c[2] = plane.o[2]
        f = Body(f'Piedino regolabile {nm}{label}', DARK, 'foot')
        f.prism('add', tuple(c + v3(0, 0, 20)), (0, 0, 1), tuple(t), rounded_rect(-15, -13, 15, 13, 3), 4, 'Piastra')
        f.prism('add', tuple(c + v3(0, 0, 8)), (0, 0, 1), tuple(t), rounded_rect(-10, -10, 10, 10, 2.5), 12 + EPS, 'Colonna')
        for dx in (-9, 9):
            p = c + dx * t
            f.cylinder('cut', tuple(p + v3(0, 0, 19)), (0, 0, 1), 3.4, 5.5, 'Foro M3')
            f.cylinder('cut', tuple(p + v3(0, 0, 19)), (0, 0, 1), 6.2, 1.2, 'Lamatura')
        f.cylinder('cut', tuple(c + v3(0, 0, 8 - EPS)), (0, 0, 1), 5.6, 8, 'Sede inserto M4')
        part = f.part()
        part['aquatic_meta'] = dict(kind='foot', material='PETG', print_frame=[[1, 0, 0], [0, -1, 0], [0, 0, -1]],
                                    orientation='Capovolto (piastra sul piatto), nessun supporto',
                                    bom={} if tpu_pads else {'Tampone antivibrante in gomma Ø26×6 con sede M4 (commerciale)': 1})
        out.append(part)
        if not tpu_pads:
            continue
        pd = Body(f'Tampone antivibrante {nm}{label}', TPU, 'gasket')
        pd.prism('add', tuple(c), (0, 0, 1), tuple(t), circle(13), 6, 'Tampone')
        pd.cylinder('cut', tuple(c - v3(0, 0, EPS)), (0, 0, 1), 4.5, 6 + 2 * EPS, 'Foro M4')
        pd.prism('cut', tuple(c + v3(0, 0, 3)), (0, 0, 1), tuple(t), _hexagon(7.2), 3 + EPS, 'Sede testa M4')
        part = pd.part()
        part['aquatic_meta'] = dict(kind='pad', material='TPU 95A' if tpu_pads else 'Gomma (commerciale)',
                                    print_frame=[[1, 0, 0], [0, 1, 0], [0, 0, 1]], orientation='In piano', printable=tpu_pads)
        out.append(part)
    return out


def _hexagon(af):
    r = af / math.sqrt(3)
    return polygon([(r * math.cos(math.radians(30 + 60 * i)), r * math.sin(math.radians(30 + 60 * i))) for i in range(6)])


# --- cover geometry -------------------------------------------------------------------------
class Hex:
    """Half-hexagon cover of a channel of inner width W (section coordinates)."""

    def __init__(self, W):
        self.W = W
        self.h = W / 2
        self.ys = self.h + 10.                       # panel seat (rim groove centre)
        self.s = self.ys                             # regular half hexagon: side = base half width
        self.A = np.array((self.ys, 87.))
        self.d = np.array((-.5, math.sqrt(3) / 2))   # up the inclined panel (right side)
        self.n1 = np.array((math.sqrt(3) / 2, .5))   # outward normal of the right inclined panel
        self.C = self.A + self.s * self.d

    def mirror(self, p, side):
        return (p[0] * side, p[1])

    def polyline(self):
        A, C = self.A, self.C
        return [tuple(A), tuple(C), (-C[0], C[1]), (-A[0], A[1])]

    def offset_line(self, off, zcut):
        """Polyline offset by ``off`` (outward +), cut at v = zcut at both ends."""
        A, C, d, n1 = self.A, self.C, self.d, self.n1
        p0 = A + off * n1
        t = (zcut - p0[1]) / d[1]
        bot = p0 + t * d
        corner = C + off * np.array((1 / math.sqrt(3), 1.))
        return [tuple(bot), tuple(corner), (-corner[0], corner[1]), (-bot[0], bot[1])]

    def band(self, outer, inner, zcut):
        o = self.offset_line(outer, zcut)
        i = self.offset_line(inner, zcut)
        return o + list(reversed(i))

    # rail ---------------------------------------------------------------
    def rail_poly(self, side=1):
        """Ridge rail section (convex polygon) at the right (side=+1) or left corner."""
        A, C, d, n1, s = self.A, self.C, self.d, self.n1, self.s
        pts = []
        for a in (s - 13, s + 4):
            for c in (-8, 11):
                pts.append(A + a * d + c * n1)
        for q in (-4, 13):
            for c in (-8, 11):
                pts.append(C + np.array((-q, c)))
        hull = _hull(pts)
        return [(p[0] * side, p[1]) for p in (hull if side > 0 else list(reversed(hull)))]

    def rail_slots(self, side=1):
        A, C, d, n1, s = self.A, self.C, self.d, self.n1, self.s
        sl = [A + a * d + c * n1 for a, c in ((s - 22, -3), (s - 3, -3), (s - 3, 3), (s - 22, 3))]
        st = [C + np.array((-q, c)) for q, c in ((3, -3), (22, -3), (22, 3), (3, 3))]
        f = (lambda p: (p[0] * side, p[1]))
        out = []
        for poly in (sl, st):
            pp = [f(p) for p in poly]
            out.append(pp if side > 0 else list(reversed(pp)))
        return out

    def rail_screw(self, which, side=1):
        """P1 (top clamp, used at rail END) / P2 (inclined clamp, used at rail START)."""
        if which == 1:
            p = self.C + np.array((-9., 7.))
        else:
            p = self.A + (self.s - 9) * self.d + 7 * self.n1
        return (p[0] * side, p[1])

    # panels -------------------------------------------------------------
    def panel_quads(self):
        """(name, midline p0, p1, normal, clamped edge index) per panel, section coordinates."""
        A, C, d, n1, s = self.A, self.C, self.d, self.n1, self.s
        out = []
        for side, nm in ((1, 'destro'), (-1, 'sinistro')):
            p0 = A
            p1 = A + (s - 3.5) * d
            nn = n1
            f = (lambda p, side=side: np.array((p[0] * side, p[1])))
            out.append((f'Pannello inclinato {nm}', f(p0), f(p1), f(nn), (False, True)))
        out.append(('Pannello superiore', np.array((C[0] - 3.5, C[1])), np.array((-C[0] + 3.5, C[1])), np.array((0., 1.)), (True, True)))
        return out

    def frame_bolts(self):
        A, d, n1, s, C = self.A, self.d, self.n1, self.s, self.C
        p = A + s / 2 * d + 7 * n1
        return [(p[0], p[1]), (-p[0], p[1]), (0., C[1] + 7)]


def _hull(pts):
    pts = sorted(set((round(float(p[0]), 6), round(float(p[1]), 6)) for p in pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def map_poly(plane: JPlane, pts):
    """Section polygon -> plane coordinates (y, v*k)."""
    return [(y, v * plane.k) for y, v in pts]


# --- cover: frames, ridge rails, panels -------------------------------------------------------
FRAME_SPAN = {'start': (0., FRAME_END), 'end': (-FRAME_END, 0.), 'mid': (-FRAME_MID / 2, FRAME_MID / 2)}


def _oblique(pl: JPlane, pts, t, reach=40.):
    """Prism of a plane-coordinate polygon swept along ``t`` (not the plane normal)."""
    t = unit(t)
    wire = cq.Wire.makePolygon([cq.Vector(*(pl.o + y * pl.y + w * pl.s - reach * t)) for y, w in pts], close=True)
    return cq.Solid.extrudeLinear(cq.Face.makeFromWires(wire), cq.Vector(*t) * (2 * reach))


@dataclass
class CoverPlane:
    plane: JPlane
    W: float
    kind: str = 'mid'          # 'start' | 'end' | 'mid' (frame occupies FRAME_SPAN[kind] along n)
    closed: bool = False       # end plate (caps)
    module_joint: bool = False  # frame-to-frame bolts toward the neighbouring module
    tabs: tuple = (1,)         # flange-insert sides along n (+1 / -1) under this frame
    dirs: tuple = None         # (upstream, downstream) span directions, needed at kinks
    tab_gap: float = field(default_factory=tab_gap)   # clearance between tabs and the flange sides

    @property
    def lo(self):
        return FRAME_SPAN[self.kind][0]

    @property
    def hi(self):
        return FRAME_SPAN[self.kind][1]

    def faces(self):
        """Offsets of faces that look at panels, with the direction into the frame."""
        if self.kind == 'start':
            return [(self.hi, -1)]
        if self.kind == 'end':
            return [(self.lo, 1)]
        return [(self.lo, 1), (self.hi, -1)]


def _meta(part, **kw):
    part['aquatic_meta'] = kw
    return part


def build_frame(cp: CoverPlane, name, full_hex=False, screws=()):
    """Printed ring (half hexagon arch, optionally a closed hexagonal ring around the base)."""
    hx, pl, k = Hex(cp.W), cp.plane, cp.plane.k
    h = cp.W / 2
    b = Body(name, DARK, 'cover_frame')
    lo, hi = cp.lo, cp.hi
    th = hi - lo
    band = map_poly(pl, hx.band(12., -8., RT))
    radii = [0, 6, 6, 0, 0, 4, 4, 0]
    prism_on(b, 'add', pl, rounded_polygon(band, radii), lo, th, 'Arco esagonale')
    mitred = abs(k - 1) > 1e-9
    if cp.closed:
        inner = map_poly(pl, hx.offset_line(-7., RT))
        prism_on(b, 'add', pl, polygon([inner[3], inner[2], inner[1], inner[0]][::-1]), lo, th, 'Testata chiusa')
    hf = h + FLM + cp.tab_gap          # clearance to the flange side (curved collars bulge ≤ 0.2 mm)
    for sy in (1, -1):
        if full_hex:
            leg = [(hf, 94), (hf + 7, 94), (hf + 7, 30), (h + 9, 12), (0, 12), (0, 22), (hf, 22)]
            leg = [(sy * y, v) for y, v in leg]
            if sy < 0:
                leg = leg[::-1]
            prism_on(b, 'add', pl, polygon(map_poly(pl, leg)), lo, th, 'Gamba anello')
        else:
            tab = [(hf, 66), (hf + 6, 66), (hf + 6, 94), (hf, 94)]
            tab = [(sy * y, v) for y, v in tab]
            if sy < 0:
                tab = tab[::-1]
            prism_on(b, 'add', pl, polygon(map_poly(pl, tab)), lo, th, 'Linguetta')
    # panel seats (U gasket) on the faces looking at panels
    groove = map_poly(pl, hx.band(GROOVE_W / 2, -GROOVE_W / 2, RT - 2))
    for off, into in cp.faces():
        if mitred:
            # kink frame: seat and underside follow the panels / rim of the span on this side
            t = cp.dirs[0 if into > 0 else 1]
            sl = slab(pl, off - into * EPS, into * (GROOVE_D + EPS))
            b.solid('cut', _oblique(pl, groove, t).intersect(sl), 'Sede pannelli')
            hw = h + FLM + tab_gap()
            under = map_poly(pl, [(-hw, -200), (hw, -200), (hw, RT), (-hw, RT)])
            b.solid('cut', _oblique(pl, under, t).intersect(slab(pl, 0, -into * 40)), 'Appoggio sul bordo')
        else:
            prism_on(b, 'cut', pl, polygon(groove), off - into * EPS, into * (GROOVE_D + EPS), 'Sede pannelli')
        if full_hex:
            for sy in (1, -1):
                yy = sorted((sy * (h + 22.5), sy * (h + 25.5)))
                g = polygon(map_poly(pl, [(yy[0], 26), (yy[1], 26), (yy[1], 72), (yy[0], 72)]))
                prism_on(b, 'cut', pl, g, off - into * EPS, into * (GROOVE_D + EPS), 'Sede pannello laterale')
    # tab screws into the flange inserts
    n_tab = 0
    for sy in (1, -1):
        for side in cp.tabs:
            p = pl.at(sy * (hf + 7), TAB_Z, side * TAB_X)
            b.cylinder('cut', tuple(p), tuple(-sy * pl.y), 3.4, 8, 'Foro vite M3 linguetta')
            b.cylinder('cut', tuple(p), tuple(-sy * pl.y), 6.4, 3, 'Lamatura')
            n_tab += 1
    # rail screws (points supplied in 3D with the counterbore side)
    for q, cb_dir in screws:
        start = q - cb_dir * (th + 2)
        b.cylinder('cut', tuple(q - cb_dir * (th + 1)), tuple(cb_dir), 3.4, th + 2, 'Foro vite M3 profilo')
        face = q - cb_dir * th
        b.cylinder('cut', tuple(face - cb_dir * 1), tuple(cb_dir), 6.2, 3.5 + 1, 'Lamatura')
    n_ff = 0
    if cp.module_joint:
        for y, v in hx.frame_bolts():
            b.cylinder('cut', pl.tup(y, v, lo - 1), tuple(pl.n), BOLT_D, th + 2, 'Foro bullone M4 tra telai')
            n_ff += 1
    part = b.part()
    zrow = list(map(float, pl.n))
    return _meta(part, kind='frame', material='PETG', print_frame=[list(map(float, pl.y)), list(map(float, pl.s)), zrow],
                 orientation='Di piatto (faccia sul piatto), nessun supporto',
                 bom={'Vite M3×12 (telaio-flangia)': n_tab, 'Inserto filettato M3 (flangia)': n_tab,
                      'Vite M3×16 (profilo-telaio)': len(screws), 'Bullone M4×35 + dado + 2 rondelle (telaio-telaio)': n_ff / 2})


def _rail_lines(ca: CoverPlane, cb: CoverPlane, pa_sec, pb_sec):
    return ca.plane.at(*pa_sec), cb.plane.at(*pb_sec)


def build_section(ca: CoverPlane, cb: CoverPlane, tag, usable, full_hex=False, panels=True):
    """Ridge rails and panels between two cover planes; returns (parts, screws_a, screws_b)."""
    ha, hb = Hex(ca.W), Hex(cb.W)
    pa, pb = ca.plane, cb.plane
    parts, scr_a, scr_b = [], [], []
    ra, rb = ca.hi, cb.lo                                     # rail ends at the frame faces
    pg = panel_gap()
    xa, xb = ca.hi - GROOVE_D + pg, cb.lo + GROOVE_D - pg
    cdir = unit(pb.o - pa.o)
    for side, nm in ((1, 'destro'), (-1, 'sinistro')):
        poly_a, poly_b = ha.rail_poly(side), hb.rail_poly(side)
        q_a = line_hit(pa.at(*ha.rail_screw(2, side)), pb.at(*hb.rail_screw(2, side)), pa, ra)
        q_b = line_hit(pa.at(*ha.rail_screw(1, side)), pb.at(*hb.rail_screw(1, side)), pb, rb)
        scr_a.append((q_a, -pa.n))     # head on the upstream face of frame a
        scr_b.append((q_b, pb.n))      # head on the downstream face of frame b
        e0 = line_hit(pa.at(*ha.C * [side, 1]), pb.at(*hb.C * [side, 1]), pa, ra)
        e1 = line_hit(pa.at(*ha.C * [side, 1]), pb.at(*hb.C * [side, 1]), pb, rb)
        length = float(np.linalg.norm(e1 - e0))
        n = max(1, math.ceil((length + 2) / usable))
        splits = [ra + 0]  # placeholders for offsets along cdir from e0
        cuts = [i * length / n for i in range(1, n)]
        holes = _panel_holes(ha, hb, pa, pb, xa, xb, side, cuts, e0, cdir)
        for j in range(n):
            b = Body(f'Profilo di chiusura {nm} {tag}' + (f' ({j + 1}/{n})' if n > 1 else ''), DARK, 'cover_rail')
            b.solid('add', loft_planes(pa, pb, poly_a, poly_b), 'Profilo')
            for sa, sb in zip(ha.rail_slots(side), hb.rail_slots(side)):
                b.solid('cut', loft_planes(pa, pb, sa, sb), 'Sede pannello')
            halfspace_cut(b, pa.offset(ra), -1)
            halfspace_cut(b, pb.offset(rb), 1)
            core_a = np.array(ha.C) + 6 * np.array((.5, math.sqrt(3) / 2))
            core_b = np.array(hb.C) + 6 * np.array((.5, math.sqrt(3) / 2))
            core0 = pa.at(core_a[0] * side, core_a[1])
            core1 = pb.at(core_b[0] * side, core_b[1])
            if j > 0:
                sp = JPlane(e0 + cuts[j - 1] * cdir, cdir, pa.y)
                halfspace_cut(b, sp, -1)
                c = line_hit(core0, core1, sp)
                g = fit('sliding', .2)
                b.solid('cut', _block(c, cdir, pa.y, 7. + 2 * g, -EPS, 14.3 + g), 'Sede tenone')
            if j < n - 1:
                sp = JPlane(e0 + cuts[j] * cdir, cdir, pa.y)
                halfspace_cut(b, sp, 1)
                c = line_hit(core0, core1, sp)
                ten = _block(c, cdir, pa.y, 7., -1., 14.)
                b.post.append(lambda s, ten=ten: s.fuse(ten).clean())
            if j == 0:
                b.cylinder('cut', tuple(q_a - pa.n * EPS), tuple(pa.n), INSERT_D, 7, 'Sede inserto M3')
            if j == n - 1:
                b.cylinder('cut', tuple(q_b + pb.n * EPS), tuple(-pb.n), INSERT_D, 7, 'Sede inserto M3')
            nh = 0
            for p, nrm, s_along in holes:
                if (j and s_along < cuts[j - 1]) or (j < n - 1 and s_along > cuts[j]):
                    continue
                b.cylinder('cut', tuple(p + nrm * 13), tuple(-nrm), 3.4, 10.5, 'Foro vite M3 pannello')
                b.cylinder('cut', tuple(p + nrm * 13), tuple(-nrm), 6.2, 2.5, 'Lamatura')
                b.cylinder('cut', tuple(p - nrm * 7), tuple(nrm), INSERT_D, 4 + EPS, 'Sede inserto M3 corto')
                nh += 1
            part = b.part()
            u_sec = np.cross(cdir, pa.y)
            _meta(part, kind='rail', material='PETG', length=round(length / n, 1),
                  print_frame=[list(map(float, cdir)), list(map(float, -pa.y)), list(map(float, -u_sec))],
                  orientation='Capovolto (faccia superiore sul piatto), ponte 6 mm sulla sede orizzontale',
                  bom={'Vite M3×16 (pannello)': nh, 'Inserto filettato M3×4 corto (pannello)': nh,
                       'Inserto filettato M3 (profilo)': (j == 0) + (j == n - 1)})
            parts.append(part)
    if panels:
        parts += _panels(ha, hb, pa, pb, xa, xb, tag, full_hex)
    return parts, scr_a, scr_b


def _block(c, t, y, size, a, b_):
    u = np.cross(t, y)
    pl = cq.Plane(origin=tuple(c + a * t), xDir=tuple(y), normal=tuple(t))
    face = cq.Face.makeFromWires(rounded_rect(-size / 2, -size / 2, size / 2, size / 2, 0).wire(pl))
    return cq.Solid.extrudeLinear(face, cq.Vector(*t) * (b_ - a))


def _panel_frames(ha, hb, pa, pb, xa, xb):
    """3D data of each panel: name, 4 midplane corners, unit normal, section data for holes."""
    out = []
    for (nm, p0a, p1a, nna, clamp), (_, p0b, p1b, nnb, _) in zip(ha.panel_quads(), hb.panel_quads()):
        c = [line_hit(pa.at(*p), pb.at(*q), pl, off) for p, q in ((p0a, p0b), (p1a, p1b)) for pl, off in ((pa, xa), (pb, xb))]
        c00, c01, c10, c11 = c          # (p0,start) (p0,end) (p1,start) (p1,end)
        nrm = unit(np.cross(c10 - c00, c01 - c00))
        ref = pa.at(*(p0a + nna)) - pa.at(*p0a)
        if np.dot(nrm, ref) < 0:
            nrm = -nrm
        out.append((nm, (c00, c01, c10, c11), nrm, (p0a, p1a, p0b, p1b), clamp))
    return out


def _panel_holes(ha, hb, pa, pb, xa, xb, side, cuts, e0, cdir):
    """Clamp-screw points (3D, normal, position along the rail) on the rail of ``side``."""
    out = []
    for nm, cs, nrm, (p0a, p1a, p0b, p1b), clamp in _panel_frames(ha, hb, pa, pb, xa, xb):
        for ei, on in enumerate(clamp):
            if not on:
                continue
            pa_ = p1a if ei else p0a
            pb_ = p1b if ei else p0b
            oa = p0a if ei else p1a
            ob = p0b if ei else p1b
            qa = pa_ + 6 * unit(oa - pa_)
            qb = pb_ + 6 * unit(ob - pb_)
            if np.sign(qa[0]) != side:
                continue
            s0 = line_hit(pa.at(*qa), pb.at(*qb), pa, xa)
            s1 = line_hit(pa.at(*qa), pb.at(*qb), pb, xb)
            L = float(np.linalg.norm(s1 - s0))
            for t in hole_stations(L, [float(np.dot(e0 + c * cdir - s0, unit(s1 - s0))) for c in cuts]):
                p = s0 + t * unit(s1 - s0)
                out.append((p, nrm, float(np.dot(p - e0, cdir))))
    return out


def hole_stations(L, avoid=()):
    n = max(2, math.ceil((L - 50) / 150) + 1)
    pts = [25 + i * (L - 50) / (n - 1) for i in range(n)] if L > 60 else [L / 2]
    out = []
    for p in pts:
        for a in avoid:
            if abs(p - a) < 14:
                p = a + (14 if p >= a else -14)
        out.append(p)
    return out


def _panels(ha, hb, pa, pb, xa, xb, tag, full_hex):
    parts = []
    for nm, (c00, c01, c10, c11), nrm, (p0a, p1a, p0b, p1b), clamp in _panel_frames(ha, hb, pa, pb, xa, xb):
        holes3 = []
        for ei, on in enumerate(clamp):
            if not on:
                continue
            a0, b0 = (c10, c11) if ei else (c00, c01)
            a1, b1 = (c00, c01) if ei else (c10, c11)
            sa = a0 + 6 * unit(a1 - a0)
            sb = b0 + 6 * unit(b1 - b0)
            L = float(np.linalg.norm(sb - sa))
            for t in hole_stations(L):
                holes3.append(sa + t * unit(sb - sa))
        parts.append(_plate(f'{nm} {tag}', (c00, c01, c11, c10), nrm, PANEL_T, holes3, CLEAR, 'Policarbonato compatto trasparente 3 mm'))
    if full_hex:
        for sy, nm in ((1, 'sinistro'), (-1, 'destro')):
            ya, yb = sy * (ha.h + 24), sy * (hb.h + 24)
            cs = [line_hit(pa.at(y, v), pb.at(y2, v), pl, off) for (y, y2, v) in ((ya, yb, 27.), (ya, yb, 71.)) for pl, off in ((pa, xa), (pb, xb))]
            nrm = unit(np.cross(cs[2] - cs[0], cs[1] - cs[0]))
            if np.dot(nrm, pa.y * sy) < 0:
                nrm = -nrm
            parts.append(_plate(f'Pannello laterale opalino {nm} {tag}', (cs[0], cs[1], cs[3], cs[2]), nrm, SKIRT_T, [], OPAL,
                                'Policarbonato opalino (diffusore LED) 2 mm'))
    return parts


def _plate(name, quad, nrm, th, holes3, color, material):
    """Flat panel (REFERENCE part, not printed) + its cut-list entry in local 2D coordinates."""
    q = [np.asarray(p, float) for p in quad]
    pts = [cq.Vector(*(p - nrm * th / 2)) for p in q]
    face = cq.Face.makeFromWires(cq.Wire.makePolygon(pts, close=True))
    s = cq.Solid.extrudeLinear(face, cq.Vector(*nrm) * th)
    for p in holes3:
        s = s.cut(cq.Solid.makeCylinder(1.75, th + 2, cq.Vector(*(p - nrm * (th / 2 + 1))), cq.Vector(*nrm)))
    s = s.Solids()[0]
    ex = unit(q[1] - q[0])
    ey = unit(np.cross(nrm, ex))
    if np.dot(q[3] - q[0], ey) < 0:
        ey = -ey
    xy = [(float(np.dot(p - q[0], ex)), float(np.dot(p - q[0], ey))) for p in q]
    hx = [(round(float(np.dot(p - q[0], ex)), 1), round(float(np.dot(p - q[0], ey)), 1)) for p in holes3]
    from ..builder import Body as _B
    b = _B(name, color, 'reference')
    b.solid('add', s, name)
    part = b.part()
    part['manufacturing_reference'] = True
    part['opacity'] = .35
    rect = all(abs(np.dot(unit(q[(i + 1) % 4] - q[i]), unit(q[(i + 2) % 4] - q[(i + 1) % 4]))) < 1e-4 for i in range(4))
    L = max(x for x, _ in xy) - min(x for x, _ in xy)
    Wd = max(y for _, y in xy) - min(y for _, y in xy)
    return _meta(part, kind='panel', material=material, printable=False,
                 cut=dict(shape='rettangolo' if rect else 'trapezio', length=round(L, 1), width=round(Wd, 1), thickness=th,
                          corners=[(round(x, 1), round(y, 1)) for x, y in xy], holes=hx, hole_d=3.5,
                          gasket=round(float(sum(np.linalg.norm(q[(i + 1) % 4] - q[i]) for i in range(4))), 1)))


def channel_void(W, top=RT + 2):
    """Wetted U (inside of the channel) up to ``top``: used to open side ports and sump ends."""
    h = W / 2
    o = Outline((h, top))
    o.line(h, FT + R_IN).arc_to(h - R_IN, FT, (h - R_IN, FT + R_IN), cw=True)
    o.line(-(h - R_IN), FT).arc_to(-h, FT + R_IN, (-(h - R_IN), FT + R_IN), cw=True)
    o.line(-h, top)
    return o.profile()
