"""Watertight moat segments for the castle kit (exact B-rep, mm, Z up).

Every segment is ONE printable solid: a continuous channel (floor + battered
revetment walls of at least ``moat.floor`` mm) between two banks whose top is
the castle ground level (local z = 0; the moat sinks below it). Water flows
along local +X from the start joint (x = 0).

Section (all segments, at each joint face)
    W   water surface width (moat.width), water level z_w = -freeboard
    D   water depth (moat.depth), channel floor z_f = z_w - D
    s   wall batter (horizontal per vertical): stone .2, plain .12, earth .5
    f   floor/wall thickness = max(moat.floor, seal minimum), part bottom z_b = z_f - f
    Wt  total width, rounded to an even number of modules; banks fill the rest
Banks: +Y (left of the flow) = castle side, -Y = outer bank. Under the outer
bank runs the hidden RETURN CHANNEL (silicone tube clipped in from below) at
the same position in every segment, so a pump can recirculate the water.

Joints (same position standard on every segment, connect in any order)
    female at the start, male at the end (options start_role / end_role swap them)
    seal 'groove':  U groove (1.6 x 2.0 mm) around the channel in the female face for a
                    1.5 mm silicone cord / bead, matching 0.8 mm rim on the male face
    seal 'overlap': the outer layer of the male shell (lip 1.0 mm, 4 mm long) slides
                    under/behind the female liner (U slot open to the bottom)
    two Ø2 holes for 1.75 mm filament pins in each face (banks)
"""
import math
import random
from dataclasses import dataclass, field
from math import ceil, cos, sin, radians, sqrt

import numpy as np
import cadquery as cq

from ..brep_kit import Body, Outline, polygon, rounded_rect, print_layout, place, EPS
from ..track.path import Frame
from . import services as S
from ...domain.fits import resolve as resolve_fits

SANDSTONE = '#d2b98c'
EARTH = '#8f7a55'
WATER = '#5aa7c7'

GROOVE_W, GROOVE_D, RIM_H, SEAL_CORD = 1.6, 2.0, .8, 1.5
SEAL_WEB = .8
LIP_T, LIP_L = 1.0, 4.0
PIN_D, PIN_DEPTH = 2.0, 6.
OVERSHOOT = 8.

MOAT = [
    dict(id='moat_straight', label='Fossato dritto', group='Fossato',
         description='Tratto rettilineo a tenuta: fondo continuo, sponde in muratura, canale di ritorno nascosto.',
         defaults=dict(length=96)),
    dict(id='moat_corner', label='Fossato angolo 90°', group='Fossato',
         description="Angolo vivo a 90° (opzione turn: left/right) come i fossati dei castelli quadrati.",
         defaults=dict(options=dict(turn='left'))),
    dict(id='moat_curve', label='Fossato curvo', group='Fossato',
         description='Arco di raggio «raggio» sull’asse e angolo (opzione angle, gradi): pareti coniche esatte.',
         defaults=dict(radius=120, options=dict(angle=45, turn='left'))),
    dict(id='moat_end', label='Fossato chiuso', group='Fossato',
         description='Testata chiusa ad abside: il canale termina con una parete semicircolare.',
         defaults=dict()),
    dict(id='moat_t', label='Fossato a T', group='Fossato',
         description='Diramazione a T (opzione branch: left = verso il castello, right).',
         defaults=dict(options=dict(branch='left'))),
    dict(id='moat_bridge_crossing', label='Fossato con ponte', group='Fossato',
         description='Ponte in pietra ad archi acuti con piloni e rostri, oppure appoggio del ponte levatoio (opzione landing).',
         defaults=dict(length=96, options=dict(landing='arch', bridge_width=32))),
    dict(id='moat_pump_sump', label='Pozzetto pompa', group='Fossato',
         description='Vasca più profonda per una pompa sommersa (opzioni pump_w/pump_l/pump_h), raccordo verso il canale di ritorno e passacavo.',
         defaults=dict(length=96, options=dict(pump_w=26, pump_l=36, pump_h=24))),
    dict(id='moat_inlet_outlet', label='Fossato con raccordi', group='Fossato',
         description='Raccordi a portagomma passaparete (uscita sul fondo, ingresso) collegati al canale di ritorno.',
         defaults=dict(length=96, options=dict(fittings='both'))),
    dict(id='moat_waterfall', label='Cascata a gradoni', group='Fossato',
         description='Salto tra due livelli (opzione drop in corsi) su gradoni di roccia o salto netto con gocciolatoio (opzione style).',
         defaults=dict(length=120, options=dict(drop=2, style='steps'))),
]
_IDS = {d['id'] for d in MOAT}


def _opt(st, key, default):
    v = st.options.get(key, default)
    return type(default)(v) if not isinstance(default, str) else str(v)


# ---------------------------------------------------------------------------
# section
# ---------------------------------------------------------------------------
class Section:
    """Standard moat cross-section (identical at every joint face)."""

    def __init__(self, st):
        m, ms = st.moat, st.masonry
        self.st, self.moat, self.masonry = st, m, ms
        self.W, self.D = float(m.width), float(m.depth)
        self.course, self.module = ms.course, ms.module
        self.fb = float(st.options.get('freeboard', min(max(ms.course, 4.), 10.)))
        S._check(2 <= self.fb <= 40, 'Fossato: franco (freeboard) tra 2 e 40 mm')
        self.style = m.bank
        self.s = float(st.options.get('batter', {'stone': .2, 'earth': .5, 'plain': .12}[m.bank]))
        S._check(0 <= self.s <= 1, 'Fossato: scarpa delle sponde tra 0 e 1')
        self.seal = m.seal
        # fits: g = sliding fit of the overlap lip / seal rim; seat for cover stones; press for filament pins
        self.fits = resolve_fits(st.fits, st.clearance)
        self.g = self.fits.get('sliding')
        self.g_seat = self.fits.get('seat')
        self.pin_fit = self.fits.get('press', legacy=.05)
        # seal rim height from the cord compression (legacy 0.8 mm = 20 % of the Ø1.5 cord)
        self.rim_h = RIM_H if self.fits.legacy else round(GROOVE_D - SEAL_CORD * (1 - self.fits.gasket() / 100), 3)
        need = {'groove': GROOVE_W + 2 * SEAL_WEB, 'overlap': LIP_T + self.g + 1.2, 'none': 1.2}[m.seal]
        self.f = max(float(m.floor), need)
        self.floor_raised = self.f > m.floor + 1e-9
        self.zw = -self.fb
        self.zf = self.zw - self.D
        self.zb = self.zf - self.f
        self.hw_f = self.W / 2 - self.s * self.D
        S._check(self.hw_f >= max(3., self.W * .2), f'Fossato: con scarpa {self.s:g} e profondità {self.D:g} mm il fondo diventa troppo stretto; aumenta la larghezza o riduci la scarpa')
        self.hw_t = self.W / 2 + self.s * self.fb
        b0 = float(st.options.get('bank_width', 2 * ms.module))
        S._check(b0 >= 4, 'Fossato: sponda di almeno 4 mm')
        unit = 2 * ms.module
        self.Wt = unit * ceil((2 * self.hw_t + 2 * b0) / unit - 1e-9)
        self.B = self.Wt / 2 - self.hw_t
        # hidden return channel (open to the bottom: the tube clips in from below)
        self.tube = float(m.tube_diameter)
        self.rg = self.tube / 2 + self.fits.get('snap', legacy=.2)   # the tube snaps in from below
        self.slot = .8 * self.tube
        self.zg = self.zb + 1.6 + self.rg
        zg_top = self.zg + 1.25 * self.rg
        self.y_r = -(self.hw(zg_top) + self.Wt / 2) / 2
        self.flow = m.flow
        self.has_return = m.flow == 'loop'
        if self.has_return:
            clear_in = abs(self.y_r) - self.rg - (self.hw(zg_top) if zg_top > self.zf - S.WEB else 0)
            clear_out = self.Wt / 2 - abs(self.y_r) - self.rg
            S._check(clear_in >= S.WEB and clear_out >= 1.6, f'Fossato: sponda troppo stretta per il canale di ritorno Ø{self.tube:g} (aumenta bank_width o riduci il tubo)')
        self.rb = max(2 * self.tube, 10.)            # tube bend radius
        # filament pins
        self.v_pin = -max(2.4, min(self.fb / 2, 4.))
        hwp = self.hw(self.v_pin)
        self.u_pin = (hwp + self.Wt / 2) / 2
        S._check(self.Wt / 2 - hwp >= PIN_D + 2 * 1.2 + 2.4, 'Fossato: sponda troppo stretta per i perni di allineamento')
        self.jw = ms.joint
        self.jd = ms.joint_depth
        self.seal_top = -min(self.fb / 2, 3.)

    def hw(self, z):
        """Channel half-width at height z (above the floor)."""
        return self.W / 2 + self.s * (z - self.zw)

    def channel_u(self):
        """Channel U polyline in section coords (u lateral, v up), left top -> right top."""
        return [(-self.hw_t, 0.), (-self.hw_f, self.zf), (self.hw_f, self.zf), (self.hw_t, 0.)]

    def section_profile(self, top=0.):
        """Outer section (for previews and checks): envelope minus channel."""
        return polygon([(-self.Wt / 2, self.zb), (self.Wt / 2, self.zb), (self.Wt / 2, top), (self.hw_t, top),
                        (self.hw_f, self.zf), (-self.hw_f, self.zf), (-self.hw_t, top), (-self.Wt / 2, top)])

    def return_section(self, extra=0.):
        """Return channel section: teardrop bore + clip-in slot to the part bottom (``extra`` deeper)."""
        r, sw = self.rg, self.slot
        h0 = self.zg - self.zb + 1. + extra
        yc = sqrt(max(r * r - (sw / 2) ** 2, 0))
        c = r * sqrt(.5)
        flat = 1.25 * r
        d = r * sqrt(2) - flat
        o = Outline((sw / 2, -h0))
        o.line(sw / 2, -yc).arc_to(c, c, (0, 0)).line(d, flat).line(-d, flat).line(-c, c).arc_to(-sw / 2, -yc, (0, 0)).line(-sw / 2, -h0)
        return o.profile()


def _offset_u(pts, d, v_top):
    """Offset an open polyline by d to its right (outside of the channel), ends clipped at v = v_top."""
    lines = []
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        nx, ny = dy / n, -dx / n
        lines.append(((a[0] + nx * d, a[1] + ny * d), (dx / n, dy / n)))

    def inter(l1, l2):
        (p, u), (q, v) = l1, l2
        den = u[0] * v[1] - u[1] * v[0]
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        return (p[0] + u[0] * t, p[1] + u[1] * t)
    out = []
    for i, ln in enumerate(lines):
        if i == 0:
            out.append(inter(((0., v_top), (1., 0.)), ln))
        else:
            out.append(inter(lines[i - 1], ln))
    out.append(inter(lines[-1], ((0., v_top), (1., 0.))))
    return out


def _u_band(sec, d0, d1, v0, v1):
    """U-shaped band around the channel between offsets d0 < d1, top ends at v0 (inner) / v1 (outer)."""
    outer = _offset_u(sec.channel_u(), d1, v1)
    inner = _offset_u(sec.channel_u(), d0, v0)
    return polygon(outer + inner[::-1])


# ---------------------------------------------------------------------------
# spec of a segment
# ---------------------------------------------------------------------------
@dataclass
class Spec:
    sec: Section
    name: str
    env: list = field(default_factory=list)        # (profile, z_bottom, z_top)
    cavities: list = field(default_factory=list)   # dict(prof, z0, ztop, zw, carve)
    ends: list = field(default_factory=list)       # (Frame, role)
    groove: list = field(default_factory=list)     # return channel solids
    cuts: list = field(default_factory=list)       # (solid, label) extra stage-1 cuts
    post: list = field(default_factory=list)       # callables(body) stage-2 (adds after the channel cut)
    openings: list = field(default_factory=list)   # declared through-openings below water (fittings)
    obstacles: list = field(default_factory=list)  # solids standing in the water (piers, rocks)
    parts: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    probes: list = field(default_factory=list)     # points that must lie in the water (outside the solid)
    info: dict = field(default_factory=dict)


def _frame(x, y, z, yaw_deg):
    a = radians(yaw_deg)
    t = (cos(a), sin(a), 0.)
    return Frame((float(x), float(y), float(z)), t, (0., 0., 1.), (-sin(a), cos(a), 0.), 0.)


def _rect(x0, y0, x1, y1):
    return polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def _roles(st, n_out=1):
    first = _opt(st, 'start_role', 'female')
    last = _opt(st, 'end_role', 'male')
    S._check(first in ('male', 'female', 'none') and last in ('male', 'female', 'none'), 'Fossato: ruoli giunto maschio, femmina o nessuno')
    return first, last


def _straight_return(spec, x0, x1, level=0.):
    sec = spec.sec
    if not sec.has_return:
        return
    pts = [(x0 - 1., sec.y_r, sec.zg + level), (x1 + 1., sec.y_r, sec.zg + level)]
    spec.groove += S.run_solids(pts, lambda up: sec.return_section(), sec.rb)


def _prism(prof, z0, z1):
    face = cq.Face.makeFromWires(S._wire_at(prof, z0))
    return cq.Solid.extrudeLinear(face, cq.Vector(0, 0, z1 - z0))


# ---------------------------------------------------------------------------
# segment geometry
# ---------------------------------------------------------------------------
def _straight(st, sec, L=None, name='Fossato dritto'):
    L = float(L or st.length)
    S._check(L >= 2 * sec.module + 2 * max(LIP_L, GROOVE_D) + 4, f'Fossato: lunghezza minima {2 * sec.module + 2 * max(LIP_L, GROOVE_D) + 4:g} mm')
    sp = Spec(sec, name)
    sp.env.append((_rect(0, -sec.Wt / 2, L, sec.Wt / 2), sec.zb, 0.))
    sp.cavities.append(dict(prof=_rect(-OVERSHOOT, -sec.hw_f, L + OVERSHOOT, sec.hw_f), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    a, b = _roles(st)
    sp.ends += [(_frame(0, 0, 0, 0), a), (_frame(L, 0, 0, 0), b)]
    _straight_return(sp, 0, L)
    sp.probes.append((L / 2, 0, sec.zf + 1))
    sp.info.update(length=L, end_pose=dict(x=L, y=0, z=0, yaw=0))
    return sp


def _corner(st, sec):
    sg = 1 if _opt(st, 'turn', 'left') == 'left' else -1
    a = sec.Wt / 2
    if sec.has_return:
        a = max(a, abs(sec.y_r) + sec.rb + 1)
    a = sec.module * ceil(a / sec.module - 1e-9)
    sp = Spec(sec, 'Fossato angolo')
    ylo, yhi = (-sec.Wt / 2, a) if sg > 0 else (-a, sec.Wt / 2)
    sp.env.append((_rect(0, ylo, a + sec.Wt / 2, yhi), sec.zb, 0.))
    h = sec.hw_f
    pts = [(-OVERSHOOT, -h), (a + h, -h), (a + h, a + OVERSHOOT), (a - h, a + OVERSHOOT), (a - h, h), (-OVERSHOOT, h)]
    if sg < 0:
        pts = [(x, -y) for x, y in pts][::-1]
    sp.cavities.append(dict(prof=polygon(pts), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    r0, r1 = _roles(st)
    sp.ends += [(_frame(0, 0, 0, 0), r0), (_frame(a, sg * a, 0, 90 * sg), r1)]
    if sec.has_return:
        xr = a - sg * sec.y_r
        pts = [(-1., sec.y_r, sec.zg), (xr, sec.y_r, sec.zg), (xr, sg * (a + 1.), sec.zg)]
        sp.groove += S.run_solids(pts, lambda up: sec.return_section(), sec.rb)
    sp.probes += [(a / 2, 0, sec.zf + 1), (a, sg * a / 2, sec.zf + 1)]
    sp.info.update(arm=a, end_pose=dict(x=a, y=sg * a, z=0, yaw=90 * sg))
    return sp


def _arc_outline(sg, R, th, r_out, r_in, ext=0.):
    """Annular sector (centre (0, sg*R)) between radii r_in < r_out over [0, th], optional tangent extensions."""
    C = (0., sg * R)

    def P(r, ph):
        return (C[0] + r * sin(ph), C[1] - sg * r * cos(ph))
    t0 = (1., 0.)
    t1 = (cos(th), sg * sin(th))
    o = Outline((P(r_out, 0)[0] - t0[0] * ext, P(r_out, 0)[1] - t0[1] * ext)) if ext else Outline(P(r_out, 0))
    if ext:
        o.line(*P(r_out, 0))
    o.arc_to(*P(r_out, th), C, cw=sg < 0)
    if ext:
        e = P(r_out, th)
        o.line(e[0] + t1[0] * ext, e[1] + t1[1] * ext)
        e = P(r_in, th)
        o.line(e[0] + t1[0] * ext, e[1] + t1[1] * ext)
    o.line(*P(r_in, th))
    o.arc_to(*P(r_in, 0), C, cw=sg > 0)
    if ext:
        s0 = P(r_in, 0)
        o.line(s0[0] - ext, s0[1])
    return o.profile()


def _curve(st, sec):
    sg = 1 if _opt(st, 'turn', 'left') == 'left' else -1
    R = float(st.radius)
    th_deg = _opt(st, 'angle', 45.)
    S._check(5 <= th_deg <= 180, 'Fossato curvo: angolo tra 5° e 180°')
    th = radians(th_deg)
    S._check(R - sec.Wt / 2 >= sec.module, f'Fossato curvo: raggio {R:g} mm troppo piccolo per una larghezza totale di {sec.Wt:g} mm (minimo {sec.Wt / 2 + sec.module:g})')
    sp = Spec(sec, 'Fossato curvo')
    sp.env.append((_arc_outline(sg, R, th, R + sec.Wt / 2, R - sec.Wt / 2), sec.zb, 0.))
    sp.cavities.append(dict(prof=_arc_outline(sg, R, th, R + sec.hw_f, R - sec.hw_f, OVERSHOOT), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    end = (R * sin(th), sg * R * (1 - cos(th)))
    r0, r1 = _roles(st)
    sp.ends += [(_frame(0, 0, 0, 0), r0), (_frame(end[0], end[1], 0, sg * th_deg), r1)]
    if sec.has_return:
        rho = R - sg * sec.y_r
        S._check(rho - sec.rg > 0, 'Fossato curvo: raggio troppo piccolo per il canale di ritorno')
        C = cq.Vector(0, sg * R, 0)
        e = cq.Vector(0, -sg, 0)
        prof = sec.return_section().mapped(lambda p: (rho + p[0], sec.zg + p[1]))
        plane = cq.Plane(origin=C.toTuple(), xDir=e.toTuple(), normal=e.cross(cq.Vector(0, 0, 1)).toTuple())
        face = cq.Face.makeFromWires(prof.wire(plane))
        axis_end = C + cq.Vector(0, 0, 1 if sg > 0 else -1)
        sp.groove.append(cq.Solid.revolve(face, th_deg, C, axis_end))
        # 1 mm straight extensions through both end faces
        for fr, sgn in ((_frame(0, 0, 0, 0), -1), (_frame(end[0], end[1], 0, sg * th_deg), 1)):
            p0 = np.array(fr.at(u=sec.y_r, v=sec.zg))
            t = np.array(fr.t)
            a = p0 if sgn > 0 else p0 - t * 1.
            sp.groove += S.run_solids([a, a + t * 1.], lambda up: sec.return_section(), sec.rb)
    mid = th / 2
    sp.probes.append((R * sin(mid), sg * R * (1 - cos(mid)), sec.zf + 1))
    sp.info.update(radius=R, angle=th_deg, end_pose=dict(x=end[0], y=end[1], z=0, yaw=sg * th_deg))
    return sp


def _end(st, sec):
    h = sec.hw_f
    back = h + sec.s * (0 - sec.zf) + sec.B
    Le = sec.module * ceil((4 + back) / sec.module - 1e-9)
    xe = Le - back
    sp = Spec(sec, 'Fossato chiuso')
    sp.env.append((_rect(0, -sec.Wt / 2, Le, sec.Wt / 2), sec.zb, 0.))
    o = Outline((-OVERSHOOT, -h)).line(xe, -h).arc_to(xe, h, (xe, 0.)).line(-OVERSHOOT, h)
    sp.cavities.append(dict(prof=o.profile(), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    r0, _ = _roles(st)
    sp.ends.append((_frame(0, 0, 0, 0), r0))
    _straight_return(sp, 0, Le)
    sp.probes.append((xe / 2, 0, sec.zf + 1))
    sp.info.update(length=Le)
    return sp


def _tee(st, sec):
    sb = 1 if _opt(st, 'branch', 'left') == 'left' else -1
    L = sec.Wt
    xc = L / 2
    ab = sec.Wt / 2 + 2 * sec.module
    sp = Spec(sec, 'Fossato a T')
    ylo, yhi = (-sec.Wt / 2, ab) if sb > 0 else (-ab, sec.Wt / 2)
    sp.env.append((_rect(0, ylo, L, yhi), sec.zb, 0.))
    h = sec.hw_f
    pts = [(-OVERSHOOT, -h), (L + OVERSHOOT, -h), (L + OVERSHOOT, h), (xc + h, h), (xc + h, ab + OVERSHOOT), (xc - h, ab + OVERSHOOT), (xc - h, h), (-OVERSHOOT, h)]
    if sb < 0:
        pts = [(x, -y) for x, y in pts][::-1]
    sp.cavities.append(dict(prof=polygon(pts), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    r0, r1 = _roles(st)
    r2 = _opt(st, 'branch_role', 'male')
    sp.ends += [(_frame(0, 0, 0, 0), r0), (_frame(L, 0, 0, 0), r1), (_frame(xc, sb * ab, 0, 90 * sb), r2)]
    if sb > 0:
        _straight_return(sp, 0, L)
    elif sec.has_return:
        sp.notes.append('Diramazione verso l’esterno: il canale di ritorno sotto la sponda esterna è interrotto, porta il tubo all’esterno o usa branch=left.')
    sp.probes += [(xc / 2, 0, sec.zf + 1), (xc, sb * ab / 2 + sb * 4, sec.zf + 1)]
    sp.info.update(length=L, branch_pose=dict(x=xc, y=sb * ab, z=0, yaw=90 * sb), end_pose=dict(x=L, y=0, z=0, yaw=0))
    return sp


def _pointed_arch_outline(sec, Y, zf, ztop, arches):
    """Bridge elevation (y, z): rectangle from the floor to the deck minus pointed arches."""
    o = Outline((-Y, zf))
    for (y1, y2, zs, ha) in arches:
        sp = y2 - y1
        r = (sp * sp / 4 + ha * ha) / sp
        o.line(y1, zf)
        if zs > zf + 1e-6:
            o.line(y1, zs)
        apex = ((y1 + y2) / 2, zs + ha)
        o.arc_to(*apex, (y1 + r, zs), cw=True)
        o.arc_to(y2, zs, (y2 - r, zs), cw=True)
        if zs > zf + 1e-6:
            o.line(y2, zf)
    o.line(Y, zf).line(Y, ztop).line(-Y, ztop)
    return o.profile()


def _bridge(st, sec):
    sp = _straight(st, sec, name='Fossato con ponte')
    L = sp.info['length']
    bw = _opt(st, 'bridge_width', 4 * sec.module)
    landing = _opt(st, 'landing', 'arch')
    S._check(landing in ('arch', 'drawbridge'), 'Ponte: appoggio «arch» (ponte in pietra) o «drawbridge» (ponte levatoio)')
    S._check(2 * sec.module <= bw <= L - 2 * max(LIP_L, GROOVE_D) - 4, 'Ponte: larghezza non compatibile con la lunghezza del tratto')
    x0, x1 = L / 2 - bw / 2, L / 2 + bw / 2
    c = sec.course
    if landing == 'drawbridge':
        td = _opt(st, 'drawbridge_thickness', 2.4)
        lw = min(2 * sec.module, sec.B - 3)
        S._check(lw >= 4 and 1 <= td <= -sec.zw - 1, 'Ponte levatoio: appoggio non compatibile con la sponda/franco')
        sp.cuts.append((_prism(_rect(x0, -(sec.hw_t + lw), x1, -sec.hw_t + 2), -td, 1.), 'appoggio ponte levatoio'))

        def posts(b):
            for x in (x0 - 3.2, x1 + 3.2):
                y = -(sec.hw_t + lw / 2)
                b.box('add', x, y, -EPS, 4.4, 4.4, 2 * c + EPS, 'colonnina')
                b.solid('add', S.tapered(_rect(x - 2.6, y - 2.6, x + 2.6, y + 2.6), 2 * c, 2 * c + 2.4, -1.), 'cappello colonnina')
        sp.post.append(posts)
        sp.info.update(landing=dict(x=L / 2, y=-(sec.hw_t + lw / 2), z=-td, width=bw, depth=lw))
        sp.notes.append(f'Appoggio ponte levatoio al centro del tratto (x = {L / 2:g} mm), sponda esterna: incasso {bw:g} x {lw:g} x {td:g} mm. Allinea l’asse del corpo di guardia con il centro del tratto.')
        return sp
    deck = max(2.4, c / 2)
    H = (0 - deck) - sec.zf
    span = 2 * sec.hw_f
    pw = max(sec.module * .75, 4.)
    n = 1
    while True:
        spn = (span - (n - 1) * pw) / n
        S._check(spn > 4, 'Ponte: fossato troppo poco profondo per archi stampabili; usa landing=drawbridge')
        if .6 * spn <= H:
            break
        n += 1
    ha = min(.8 * spn, H)
    zs = sec.zf + (H - ha)
    arches, piers = [], []
    y = -sec.hw_f
    for i in range(n):
        arches.append((y, y + spn, zs, ha))
        y += spn
        if i < n - 1:
            piers.append(y + pw / 2)
            y += pw
    Y = sec.hw_t + 1.
    prof = _pointed_arch_outline(sec, Y, sec.zf, 0., arches)
    jd, jw = max(sec.jd, .4), max(sec.jw, .5)

    def bridge(b):
        b.prism('add', (x0, 0, 0), (1, 0, 0), (0, 1, 0), prof, bw, 'ponte')
        zc = min(sec.zw + 1.5, zs + ha * .3)
        for yp in piers:
            nose = pw * .6
            cw = polygon([(x0 - nose, yp), (x0 + EPS, yp - pw / 2), (x1 - EPS, yp - pw / 2), (x1 + nose, yp), (x1 - EPS, yp + pw / 2), (x0 + EPS, yp + pw / 2)])
            b.prism('add', (0, 0, sec.zf - EPS), (0, 0, 1), (1, 0, 0), cw, zc - sec.zf + EPS, 'rostro')
            b.solid('add', S.tapered(cw, zc - EPS, zc + nose * .8, -1.), 'cappello rostro')
        pt = 2.4
        for xa in (x0, x1 - pt):
            b.box('add', xa + pt / 2, 0, -EPS, pt, 2 * (sec.hw_t + 2), c + EPS, 'parapetto')
        for xa in (x0 + pt / 2, x1 - pt / 2):
            for yy in (-(sec.hw_t + 2), sec.hw_t + 2):
                b.box('add', xa, yy, -EPS, pt + 1.6, pt + 1.6, c + 1.6 + EPS, 'pilastrino')
        if sec.style == 'stone' and jw > 0:
            final, b = b, Body('tmp')          # collect facing joints, then clip them to the channel
            ring = 1.6 * sec.module / 2 + 2
            for (y1, y2, zs_, ha_) in arches:
                spn_ = y2 - y1
                r = (spn_ * spn_ / 4 + ha_ * ha_) / spn_
                for side in (0, 1):
                    cy = y1 + r if side == 0 else y2 - r
                    a_ap = math.atan2(ha_, (y1 + y2) / 2 - cy)
                    a0, a1 = (math.pi, a_ap) if side == 0 else (0., a_ap)
                    k = max(2, int(abs(a1 - a0) * r / 3.2))
                    for i in range(1, k + (1 if side == 1 else 0)):
                        ang = a0 + (a1 - a0) * i / k
                        u = (cos(ang), sin(ang))
                        q = (-u[1] * jw / 2, u[0] * jw / 2)
                        p0 = (cy + u[0] * (r - .2), zs_ + u[1] * (r - .2))
                        p1 = (cy + u[0] * (r + ring), zs_ + u[1] * (r + ring))
                        quad = polygon([(p0[0] - q[0], p0[1] - q[1]), (p1[0] - q[0], p1[1] - q[1]), (p1[0] + q[0], p1[1] + q[1]), (p0[0] + q[0], p0[1] + q[1])])
                        for xf, dirn in ((x0 - EPS, 1), (x1 + EPS, -1)):
                            b.prism('cut', (xf, 0, 0), (dirn, 0, 0), (0, dirn, 0), quad if dirn > 0 else quad.mapped(lambda p: (-p[0], p[1])), jd + EPS, 'concio')
            zj = -c
            while zj > zs + .5:
                for xf, dirn in ((x0 - EPS, 1), (x1 + EPS, -1)):
                    b.box('cut', xf + dirn * jd / 2, 0, zj - jw / 2, jd + 2 * EPS, 2 * Y, jw, 'corso ponte')
                zj -= c
            clip = S.tapered(_rect(x0 - 5, -sec.hw_f, x1 + 5, sec.hw_f), sec.zf, 1., sec.s)
            for tool, label in b.cuts:
                t_ = tool.intersect(clip)
                if t_.Volume() > 1e-6:
                    final.solid('cut', t_, label)
    sp.post.append(bridge)
    sp.obstacles.append(_bridge_obstacle(prof, x0, bw, piers, pw, sec, zs, ha))
    sp.probes = [(x0 / 2, 0, sec.zf + 1), ((x0 + x1) / 2, (arches[0][0] + arches[0][1]) / 2, sec.zf + 1)]
    sp.info.update(bridge=dict(x=L / 2, width=bw, arches=n, span=spn, rise=ha))
    sp.notes.append(f'Ponte in pietra: {n} arch{"i" if n > 1 else "o"} acut{"i" if n > 1 else "o"} (luce {spn:.1f} mm, freccia {ha:.1f} mm, stampabili senza supporti), impalcato al livello del terreno.')
    return sp


def _bridge_obstacle(prof, x0, bw, piers, pw, sec, zs, ha):
    face = cq.Face.makeFromWires(prof.wire(cq.Plane(origin=(x0, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0))))
    s = cq.Solid.extrudeLinear(face, cq.Vector(bw, 0, 0))
    zc = min(sec.zw + 1.5, zs + ha * .3)
    for yp in piers:
        nose = pw * .6
        cw = polygon([(x0 - nose, yp), (x0, yp - pw / 2), (x0 + bw, yp - pw / 2), (x0 + bw + nose, yp), (x0 + bw, yp + pw / 2), (x0, yp + pw / 2)])
        s = s.fuse(_prism(cw, sec.zf, zc))
    return s


def _chamber(spec, x, y_in, y_out, z_top, half_len=None, label='camera raccordo', bank_top=0.):
    """Service chamber open to the bottom under the outer bank (tube + barb room), gable roof (printable)."""
    sec = spec.sec
    hl = half_len or (sec.rb + sec.tube / 2 + 1)
    y0, y1 = sorted((y_in, y_out))
    wy = y1 - y0
    rise_max = (bank_top - 1.6) - z_top
    S._check(rise_max >= 0, 'Raccordo troppo vicino alla sommità della sponda')
    flat = max(2., wy - 2 * rise_max)
    rise = (wy - flat) / 2
    prof = polygon([(y0, sec.zb - 1.), (y1, sec.zb - 1.), (y1, z_top), (y1 - rise, z_top + rise), (y0 + rise, z_top + rise), (y0, z_top)])
    face = cq.Face.makeFromWires(prof.wire(cq.Plane(origin=(x - hl, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0))))
    spec.cuts.append((cq.Solid.extrudeLinear(face, cq.Vector(2 * hl, 0, 0)), label))
    return flat


def _fitting(spec, x, z, level=0., label='raccordo', wall=None, floor=None):
    """Bulkhead barbed fitting through the outer (-Y) wall into a chamber that joins the return channel.

    wall(z) -> |y| of the wall surface at height z (default: channel wall); floor: floor z of that basin.
    """
    sec = spec.sec
    d = S.barb_dims(sec.tube)
    R = d['body'] / 2 + 1.2
    wall = wall or (lambda zz: sec.hw(zz - level))
    floor = sec.zf + level if floor is None else floor
    S._check(z - R >= floor + .3, f'{label}: flangia sotto il fondo (aumenta la profondità dell’acqua)')
    y_seat = -wall(z + R)
    tw = 4.
    y_ch = y_seat - 1.6 - tw
    S._check(-y_ch < sec.Wt / 2 - 1.6 - 6, f'{label}: sponda troppo stretta per raccordo e camera')
    bore_body = S.Body('tmp')
    bore = S.bulkhead_seat(bore_body, (x, y_seat, z), (0, -1, 0), sec.tube, wall=abs(y_ch - y_seat) + 2, clearance=sec.fits.get('seat', legacy=.2))
    for s_, l_ in bore_body.cuts:
        spec.cuts.append((s_, l_))
    spec.openings.append(bore)
    flat = _chamber(spec, x, y_ch, -sec.Wt / 2 + 1.6, z + d['body'] / 2 + 2.5, label=f'{label} camera', bank_top=level)
    parts = S.barb_fitting(sec.tube, 'bulkhead', wall=abs(y_ch - y_seat) - 1.6, clearance=sec.fits.get('seat', legacy=.2))
    for p in parts:
        place(p, x, y_seat if p is parts[0] else y_seat - 1.6 - (abs(y_ch - y_seat) - 1.6) - .1, z, 0.)
        p['rotation'] = [math.pi / 2, 0., 0.]
    parts[0]['moat_fitting'] = dict(x=x, y=y_seat, z=z, axis=(0, -1, 0))
    spec.parts += parts
    return flat


def _pump_sump(st, sec):
    pw = _opt(st, 'pump_w', 26.)
    pl = _opt(st, 'pump_l', 36.)
    ph = _opt(st, 'pump_h', 24.)
    S._check(8 <= pw <= 120 and 8 <= pl <= 160 and 8 <= ph <= 120, 'Pozzetto: dimensioni pompa fuori intervallo (8–160 mm)')
    cl = 2.
    zp = min(sec.zw - ph - 2., sec.zf - 4.)
    hx, hy = pl / 2 + cl, pw / 2 + cl
    top = sec.s * (0 - zp)
    Lmin = 2 * (hx + top) + 2 * sec.B
    L = max(float(st.length), sec.module * ceil(Lmin / sec.module - 1e-9))
    sp = _straight(st, sec, L, 'Pozzetto pompa')
    xc = L / 2

    def hyz(z):
        return hy + sec.s * (z - zp)
    lo = []
    if sec.has_return:
        zg_top = sec.zg + 1.25 * sec.rg
        lo.append(sec.y_r + sec.rg + 6 + hyz(sec.zg + S.barb_dims(sec.tube)['body'] / 2 + 2))
        lo.append(sec.y_r + sec.rg + 1.2 + hyz(zg_top))
    lo.append(-sec.Wt / 2 + 3 + hyz(0))
    yc = max([0.] + lo)
    y_min = (sec.y_r + sec.rg + 1.2) if sec.has_return else -sec.Wt / 2
    yc = max(yc, y_min + sec.f + hyz(sec.zb))
    ymax = max(sec.Wt / 2, yc + hyz(0) + 6)
    basin = rounded_rect(xc - hx, yc - hy, xc + hx, yc + hy, 3.)
    blk = _rect(xc - hx - top - sec.f - 2, y_min, xc + hx + top + sec.f + 2, ymax)
    sp.env.append((blk, zp - sec.f, 0.))
    if ymax > sec.Wt / 2:
        sp.env.append((_rect(xc - hx - top - 6, sec.Wt / 2 - 1, xc + hx + top + 6, ymax), sec.zb, 0.))
    sp.cavities.append(dict(prof=basin, z0=zp, ztop=0., zw=sec.zw, carve=False, chamfer=True))
    # cable notch over the castle-side crest, above the water line, with a removable cover stone
    cw = 3.4
    zn = sec.zw + 1.2
    S._check(-zn >= 3.0, 'Pozzetto: franco troppo basso per il passacavo pompa')
    sp.cuts.append((_prism(_rect(xc - cw / 2, yc, xc + cw / 2, ymax + 1), zn, 1.), 'passacavo pompa'))
    reb = 1.6
    y_in = yc + hyz(0) - 1.
    sp.cuts.append((_prism(_rect(xc - cw / 2 - 1.2, y_in, xc + cw / 2 + 1.2, ymax + 1), -reb, 1.), 'sede copertina'))
    cov = Body('Copertina passacavo', SANDSTONE, 'castle_moat')
    g = sec.g_seat                              # cover stone in its seat
    clen = ymax + 1 - y_in - 1 - g
    cov.box('add', 0, 0, 0, cw + 2.4 - 2 * g, clen, reb - g, 'copertina')
    cov.box('add', 0, 0, -1.0, cw - 2 * g, clen, 1.0 + EPS, 'tassello')
    sp.parts.append(place(cov.part(), xc, y_in + g + clen / 2, -reb + g))
    if sec.has_return:
        _fitting(sp, xc, sec.zg, label='Raccordo pompa', wall=lambda zz: -(yc - hyz(zz)), floor=zp)
        sp.notes.append('Collega l’uscita della pompa al raccordo passaparete con 2–4 cm di tubo; dal lato asciutto il tubo prosegue nel canale di ritorno sotto la sponda esterna.')
    sp.probes = [(xc, yc, zp + 1.), (4., 0, sec.zf + 1)]
    sp.info.update(pump=dict(x=xc, y=yc, z=zp, w=pw, l=pl, h=ph), protrusion=sec.zb - (zp - sec.f))
    sp.notes.append(f'Pozzetto: la vasca scende a {zp:.1f} mm (sporge {sec.zb - (zp - sec.f):.1f} mm sotto il fondo degli altri tratti): incassala nella basetta o rialza gli altri tratti con spessori.')
    sp.notes.append(f'Pompa prevista {pw:g} x {pl:g} x {ph:g} mm (verifica la tua pompa): resta sommersa di 2 mm sotto il pelo dell’acqua.')
    return sp


def _inlet_outlet(st, sec):
    S._check(sec.has_return, 'Raccordi: richiedono il canale di ritorno (flow = loop)')
    sp = _straight(st, sec, name='Fossato con raccordi')
    L = sp.info['length']
    which = _opt(st, 'fittings', 'both')
    S._check(which in ('both', 'inlet', 'outlet'), 'Raccordi: both, inlet o outlet')
    d = S.barb_dims(sec.tube)
    R = d['body'] / 2 + 2
    zo = sec.zf + R + .4
    zi = max(zo, sec.zw - R - .6)
    if which in ('both', 'outlet'):
        _fitting(sp, L / 3 if which == 'both' else L / 2, zo, label='Uscita fondo')
    if which in ('both', 'inlet'):
        _fitting(sp, 2 * L / 3 if which == 'both' else L / 2, zi, label='Ingresso')
    sp.notes.append('Raccordi passaparete: flangia sul lato acqua in sede con silicone o O-ring, clip sul lato asciutto; il tubo esce nella camera aperta sotto la sponda e segue il canale di ritorno.')
    return sp


def _waterfall(st, sec):
    c = sec.course
    drop = _opt(st, 'drop', 2)
    S._check(1 <= drop <= 12, 'Cascata: dislivello tra 1 e 12 corsi')
    h = drop * c
    style = _opt(st, 'style', 'steps')
    S._check(style in ('steps', 'fall'), 'Cascata: stile steps (gradoni di roccia) o fall (salto con gocciolatoio)')
    L = float(st.length)
    S._check(L >= 6 * sec.module + h, f'Cascata: lunghezza minima {6 * sec.module + h:g} mm')
    sp = Spec(sec, 'Cascata')
    zc = sec.zw + h
    tc = max(2 * sec.f, 4.)
    xw = L * .38
    x0 = xw + sec.s * (zc - (sec.zf + h)) + tc            # crest downstream edge (at crest level)
    ns = max(1, int(round(h / max(c, 3.)))) if style == 'steps' else 1
    dh = h / ns
    tread = max(1.6 * dh, 4.)
    pool_x = x0 + (ns - 1) * tread + sec.s * (zc - (ns - 1) * dh - sec.zf) if ns > 1 else x0 + sec.s * (zc - sec.zf)
    S._check(pool_x + 3 * sec.module < L, 'Cascata: troppo corta per i gradoni richiesti')
    xb = min(pool_x, L - 2 * sec.module)
    sp.env.append((_rect(0, -sec.Wt / 2, xb, sec.Wt / 2), sec.zb, h))
    sp.env.append((_rect(xb - EPS, -sec.Wt / 2, L, sec.Wt / 2), sec.zb, 0.))
    hwf = sec.hw_f
    rnd = random.Random(sec.masonry.seed * 7919 + 17)

    def hwd(z):
        """Floor half-width of a downstream region starting at z (its walls lie on the pool wall planes)."""
        return hwf + sec.s * (z - sec.zf)

    def jag(xf, hw):
        """Rock-like ragged front edge across the channel (plan); region extends downstream."""
        k = 5
        ys = [-hw + 2 * hw * i / k for i in range(k + 1)]
        xs = [xf] + [xf + rnd.uniform(-1.8, 1.8) for _ in range(k - 1)] + [xf]
        pts = [(L + OVERSHOOT, -hw), (L + OVERSHOOT, hw)] + [(x, y) for x, y in zip(xs[::-1], ys[::-1])]
        return polygon(pts)
    up = _rect(-OVERSHOOT, -hwf, xw, hwf)
    sp.cavities.append(dict(prof=up, z0=sec.zf + h, ztop=h, zw=zc, carve=True))
    sp.cavities.append(dict(prof=_rect(-OVERSHOOT, -hwf, x0 + 1., hwf), z0=zc, ztop=h, zw=None, carve=False))
    steps = []
    for k in range(1, ns):
        zk = zc - k * dh
        xk = x0 + (k - 1) * tread
        steps.append((xk, zk))
        hk = hwd(zk)
        sp.cavities.append(dict(prof=jag(xk, hk) if style == 'steps' else _rect(xk, -hk, L + OVERSHOOT, hk), z0=zk, ztop=h, zw=None, carve=False))
    sp.cavities.append(dict(prof=jag(pool_x, hwf) if style == 'steps' else _rect(pool_x, -hwf, L + OVERSHOOT, hwf), z0=sec.zf, ztop=0., zw=sec.zw, carve=True))
    r0, r1 = _roles(st)
    sp.ends += [(_frame(0, 0, h, 0), r0), (_frame(L, 0, 0, 0), r1)]
    if sec.has_return:
        x1 = min(xw * .45, L * .2)
        x2 = x1 + max(3 * h, 2 * sec.rb + h)
        pts = [(-1., sec.y_r, sec.zg + h), (x1, sec.y_r, sec.zg + h), (x2, sec.y_r, sec.zg), (L + 1., sec.y_r, sec.zg)]
        # bore follows the ramp with tangent bends; the clip-in slot is a vertical-plane prism under it
        sp.groove += S.run_solids(pts, lambda up_: S.teardrop(sec.rg, flat=1.25 * sec.rg), sec.rb)
        slot = polygon([(-1., sec.zb - 1.), (L + 1., sec.zb - 1.), (L + 1., sec.zg), (x2, sec.zg), (x1, sec.zg + h), (-1., sec.zg + h)])
        face = cq.Face.makeFromWires(slot.wire(cq.Plane(origin=(0, sec.y_r + sec.slot / 2, 0), xDir=(1, 0, 0), normal=(0, -1, 0))))
        sp.groove.append(cq.Solid.extrudeLinear(face, cq.Vector(0, -sec.slot, 0)))
    if style == 'fall':
        def nose(b):
            y = sec.hw(zc - h) + 1.
            prof = polygon([(x0 - 2., zc - 2.6), (x0 + 1.6, zc - 1.), (x0 + 1.6, zc), (x0 - 2., zc)])
            b.prism('add', (0, y, 0), (0, -1, 0), (1, 0, 0), prof, 2 * y, 'gocciolatoio')
        sp.post.append(nose)
    else:
        rocks = []
        ledges = steps + [(pool_x - sec.s * (sec.zw - sec.zf), sec.zw)]
        rs = max(1.6 * dh, 4.5)
        for k, (xk, zk) in enumerate(ledges):
            hk = hwd(zk) + sec.s * (zk - zk)
            for f in (-.7, -.1, .5) if k % 2 else (-.45, .2, .75):
                size = rnd.uniform(.85, 1.25) * rs
                y = f * hk + rnd.uniform(-1, 1)
                zr = zk - size * .2 if k < len(ledges) - 1 else sec.zf + size * .3
                rocks.append(S.rock((xk + rnd.uniform(.2, .5) * size, y, zr), (size * 1.1, size, size * .75), seed=rnd.randrange(1 << 30)))
            for side in (-1, 1):
                size = rnd.uniform(1., 1.4) * rs
                zr = zk + size * .05 if k < len(ledges) - 1 else sec.zf + size * .35
                yr = side * (hwd(zk) + sec.s * dh) if k < len(ledges) - 1 else side * (sec.hw(zr) - size * .1)
                rocks.append(S.rock((xk + tread * .5, yr, zr), (size, size * .9, size * .8), seed=rnd.randrange(1 << 30)))
        for side in (-1, 1):
            size = 1.4 * max(c, 4.)
            rocks.append(S.rock((x0 - tc * .5, side * (sec.hw(zc) - size * .1), zc + size * .1), (size, size, size * .6), seed=rnd.randrange(1 << 30)))
        for i in range(3):
            size = rnd.uniform(1.4, 2.) * max(c, 4.)
            rocks.append(S.rock((xb + rnd.uniform(1, 3 * sec.module), rnd.choice((-1, 1)) * (sec.hw_t + sec.B * rnd.uniform(.35, .7)), size * .15), (size, size * .9, size * .65), seed=rnd.randrange(1 << 30)))

        def add_rocks(b):
            base = b.adds[0][0]
            kept = []
            for r in rocks:
                bb = r.BoundingBox()
                for _ in range(4):           # seat each boulder: it must bite into the masonry
                    if base.intersect(r).Volume() > .05 * bb.xlen * bb.ylen * bb.zlen * .1:
                        kept.append(r)
                        b.solid('add', r, 'roccia')
                        break
                    r = r.translate(cq.Vector(0, 0, -bb.zlen * .2))
            sp.obstacles[:] = [o for o in sp.obstacles if not any(o is r for r in rocks)] + kept
        sp.post.append(add_rocks)
        sp.obstacles += rocks
    if sec.has_return and _opt(st, 'inlet', True):
        d = S.barb_dims(sec.tube)
        R = d['body'] / 2 + 2
        zi = max(sec.zf + h + R + .4, zc - R - .6)
        _fitting(sp, xw * .5, zi, level=h, label='Ingresso cascata')
        # the upstream chamber must reach the raised return channel: it is open to the part bottom
    sp.probes = [(xw / 2, 0, sec.zf + h + 1), (L - 2 * sec.module, 0, sec.zf + 1)]
    sp.info.update(length=L, drop=h, steps=ns, weir=dict(x=x0, z=zc), end_pose=dict(x=L, y=0, z=-h, yaw=0))
    sp.notes.append(f'Cascata: dislivello {h:g} mm ({drop} corsi), la sponda e il pelo d’acqua a monte sono {h:g} mm più in alto (il tratto a monte va rialzato di {h:g} mm).')
    return sp


BUILDERS = dict(moat_straight=_straight, moat_corner=_corner, moat_curve=_curve, moat_end=_end, moat_t=_tee,
                moat_bridge_crossing=_bridge, moat_pump_sump=_pump_sump, moat_inlet_outlet=_inlet_outlet,
                moat_waterfall=_waterfall)


# ---------------------------------------------------------------------------
# masonry carving (exact): course joints, staggered vertical joints, coping
# ---------------------------------------------------------------------------
def _edges(prof):
    """Plan edges of a profile: dicts with point(t), tangent(t), length (t in [0, 1])."""
    data = prof.data
    if prof.kind == 'polygon':
        data = [('line', a, b) for a, b in zip(data, data[1:] + data[:1])]
    out = []
    for e in data:
        if e[0] == 'line':
            a, b = np.array(e[1]), np.array(e[2])
            L = float(np.linalg.norm(b - a))
            if L < 1e-6:
                continue
            t = (b - a) / L
            out.append(dict(L=L, P=lambda s, a=a, b=b: a + (b - a) * s, T=lambda s, t=t: t))
        else:
            a, m, b = (np.array(p) for p in e[1:])
            # circle through three points
            ax, ay = a
            bx, by = m
            cx, cy = b
            d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
            ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
            uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
            C = np.array((ux, uy))
            r = float(np.linalg.norm(a - C))
            a0 = math.atan2(*(a - C)[::-1])
            am = math.atan2(*(m - C)[::-1])
            a1 = math.atan2(*(b - C)[::-1])
            sw = (a1 - a0) % (2 * math.pi)
            if not ((am - a0) % (2 * math.pi)) < sw:
                sw -= 2 * math.pi
            out.append(dict(L=abs(sw) * r,
                            P=lambda s, C=C, r=r, a0=a0, sw=sw: C + r * np.array((cos(a0 + sw * s), sin(a0 + sw * s))),
                            T=lambda s, a0=a0, sw=sw: np.sign(sw) * np.array((-sin(a0 + sw * s), cos(a0 + sw * s)))))
    # orientation: signed area of sampled points
    pts = [e['P'](s) for e in out for s in (0, .5)]
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    sign = 1 if area > 0 else -1
    for e in out:
        e['N'] = lambda s, T=e['T'], sign=sign: sign * np.array((T(s)[1], -T(s)[0]))   # outward (into the bank)
    return out


def _carving(spec):
    """Masonry joint cutters for stone banks (list of solids)."""
    sec = spec.sec
    if sec.style != 'stone' or sec.jw <= 0 or sec.jd <= 0:
        return []
    jw, jd = max(sec.jw, .4), max(sec.jd, .4)
    c = sec.course
    tools = []
    envs = [_prism(p, -1., 1.) for p, _, _ in spec.env]
    rnd = random.Random(sec.masonry.seed * 104729 + 3)
    lo, hi = 1.4 * sec.module, 2.6 * sec.module
    hi = lo + (hi - lo) * (.3 + .7 * sec.masonry.size_variation)

    def inside(p):
        v = cq.Vector(float(p[0]), float(p[1]), 0)
        return any(e.isInside(v, .01) for e in envs)
    for cav in spec.cavities:
        if not cav['carve']:
            continue
        prof, z0, ztop = cav['prof'], cav['z0'], cav['ztop']
        base = ztop
        zs = []
        z = base - c
        while z > z0 + .6:
            zs.append(z)
            z -= c
        # horizontal course joints (thin battered slabs around the whole cavity)
        for zk in zs:
            tools.append(S.tapered(prof, zk - jw / 2, zk + jw / 2, sec.s, grow=sec.s * (zk - jw / 2 - z0) + jd))
        bands = [z0] + zs[::-1] + [ztop]
        edges = _edges(prof)
        for ei, e in enumerate(edges):
            if e['L'] < 3 * sec.module / 2:
                continue
            for bi, (za, zb_) in enumerate(zip(bands, bands[1:])):
                if zb_ - za < .8:
                    continue
                s = (lo + hi) / 4 * (bi % 2)
                s += 1.6 + rnd.uniform(0, lo * .5)
                while s < e['L'] - 1.6:
                    t = s / e['L']
                    P, T, N = e['P'](t), e['T'](t), e['N'](t)
                    if inside(P + N * (sec.s * (zb_ - z0) + 1.)):
                        w0 = sec.s * (za - z0) + jd
                        w1 = sec.s * (zb_ - z0) + jd
                        prof2 = [(-2., za - EPS), (w0, za - EPS), (w1, zb_ + EPS), (-2., zb_ + EPS)]
                        up = np.cross(np.append(T, 0), np.append(N, 0))[2]
                        pts = [(u, v if up > 0 else -v) for u, v in prof2]
                        if up < 0:
                            pts = pts[::-1]
                        plane = cq.Plane(origin=(float(P[0] - T[0] * jw / 2), float(P[1] - T[1] * jw / 2), 0.), xDir=(float(N[0]), float(N[1]), 0.), normal=(float(T[0]), float(T[1]), 0.))
                        face = cq.Face.makeFromWires(polygon(pts).wire(plane))
                        tools.append(cq.Solid.extrudeLinear(face, cq.Vector(float(T[0] * jw), float(T[1] * jw), 0)))
                    s += rnd.uniform(lo, hi)
        # coping: longitudinal joint behind the coping course + transverse joints on the bank top,
        # only where the bank top is at this cavity's level (stepped banks: waterfall)
        top_env = None
        for p_, z0_, z1_ in spec.env:
            if abs(z1_ - ztop) < 1e-6:
                e_ = _prism(p_, ztop - 5., ztop + 2.)
                top_env = e_ if top_env is None else top_env.fuse(e_)
        n_before = len(tools)
        cw = min(sec.B * .5, 1.5 * sec.module)
        g0 = sec.s * (ztop - z0)
        band = S.tapered(prof, ztop - jd, ztop + 1., 0., grow=g0 + cw + jw / 2).cut(S.tapered(prof, ztop - jd - EPS, ztop + 1. + EPS, 0., grow=g0 + cw - jw / 2))
        tools.append(band)
        for e in edges:
            if e['L'] < 2 * sec.module:
                continue
            k = max(1, int(e['L'] // (2.2 * sec.module)))
            for i in range(k + 1):
                t = (i + .5) / (k + 1)
                P, T, N = e['P'](t), e['T'](t), e['N'](t)
                Q = P + N * g0
                if not inside(Q + N * 1.):
                    continue
                plane = cq.Plane(origin=(float(Q[0] - T[0] * jw / 2), float(Q[1] - T[1] * jw / 2), 0.), xDir=(float(N[0]), float(N[1]), 0.), normal=(float(T[0]), float(T[1]), 0.))
                up = np.cross(np.append(T, 0), np.append(N, 0))[2]
                v0, v1 = (ztop - jd, ztop + 1.) if up > 0 else (-(ztop + 1.), -(ztop - jd))
                face = cq.Face.makeFromWires(polygon([(-1., v0), (cw, v0), (cw, v1), (-1., v1)]).wire(plane))
                tools.append(cq.Solid.extrudeLinear(face, cq.Vector(float(T[0] * jw), float(T[1] * jw), 0)))
        if top_env is not None and len(spec.env) > 1:
            tools[n_before:] = [t_.intersect(top_env) for t_ in tools[n_before:]]
    return tools


def _exclusions(spec):
    """Zones near the joint faces where no decorative cut may weaken the seal."""
    sec = spec.sec
    ex = max(GROOVE_D, LIP_L) + 1.6
    out = []
    for fr, role in spec.ends:
        prof = polygon([(-sec.Wt, sec.zb - 5), (sec.Wt, sec.zb - 5), (sec.Wt, 60), (-sec.Wt, 60)])
        t = np.array(fr.t)
        o = np.array(fr.p) - t * (LIP_L + 2)
        face = cq.Face.makeFromWires(prof.wire(cq.Plane(origin=S._t(o), xDir=fr.l, normal=fr.t)))
        out.append(cq.Solid.extrudeLinear(face, cq.Vector(*S._t(t * (ex + LIP_L + 2)))))
    return out


def _bb_hit(a, b):
    A, B = a.BoundingBox(), b.BoundingBox()
    return not (A.xmax < B.xmin or B.xmax < A.xmin or A.ymax < B.ymin or B.ymax < A.ymin or A.zmax < B.zmin or B.zmax < A.zmin)


# ---------------------------------------------------------------------------
# joints
# ---------------------------------------------------------------------------
def _end_prism(body, op, fr, profile, w0, length, direction, label):
    """Prism on an end frame: section (u, v) from w0 for ``length`` along direction*T."""
    t = np.array(fr.t) * direction
    lft = np.array(fr.l) * direction
    prof = profile if direction > 0 else profile.mapped(lambda p: (-p[0], p[1]))
    if direction < 0 and prof.kind == 'polygon':
        prof = polygon(prof.data[::-1])
    o = np.array(fr.at(w=w0))
    body.prism(op, S._t(o), S._t(t), S._t(lft), prof, length, label)


def _joint(body, spec, fr, role, inward):
    """Seal + pins on an end frame; inward = +1 at the start (material along +T), -1 at the end."""
    sec = spec.sec
    if role == 'none':
        return
    female = role == 'female'
    # pins (both roles: filament dowels), teardrop holes
    for su in (-1, 1):
        o = np.array(fr.at(u=su * sec.u_pin, v=sec.v_pin, w=-inward * EPS))
        t = np.array(fr.t) * inward
        up = np.array((0., 0., 1.))
        body.prism('cut', S._t(o), S._t(t), S._t(np.cross(up, t)), S.teardrop(PIN_D / 2 + sec.pin_fit, flat=(PIN_D / 2) * 1.25), PIN_DEPTH + EPS, f'foro perno {"femmina" if female else "maschio"}')
    if sec.seal == 'groove':
        o = sec.f / 2
        if female:
            band = _u_band(sec, o - GROOVE_W / 2, o + GROOVE_W / 2, sec.seal_top, sec.seal_top)
            _end_prism(body, 'cut', fr, band, -inward * EPS, GROOVE_D + EPS, inward, 'gola guarnizione')
        else:
            hw = GROOVE_W / 2 - sec.g
            band = _u_band(sec, o - hw, o + hw, sec.seal_top - sec.g, sec.seal_top - sec.g)
            _end_prism(body, 'add', fr, band, inward * 1., 1. + sec.rim_h, -inward, 'bordino guarnizione')
    elif sec.seal == 'overlap':
        if female:
            band = _u_band(sec, sec.f - LIP_T - sec.g, sec.f + 1., 1., 1.)
            _end_prism(body, 'cut', fr, band, -inward * EPS, LIP_L + EPS, inward, 'sede labbro')
        else:
            band = _u_band(sec, sec.f - LIP_T, sec.f, 0., 0.)
            _end_prism(body, 'add', fr, band, inward * 1., 1. + LIP_L - sec.g, -inward, 'labbro sovrapposizione')


# ---------------------------------------------------------------------------
# assembly of a segment
# ---------------------------------------------------------------------------
def _cavity_tool(sec, cav):
    return S.tapered(cav['prof'], cav['z0'], cav['ztop'] + 2., sec.s)


def build_spec(st):
    S._check(st.structure in BUILDERS, f'Segmento fossato sconosciuto: {st.structure}')
    sec = Section(st)
    return BUILDERS[st.structure](st, sec)


def _shape_ok(shape, spec):
    return all(not shape.isInside(cq.Vector(*p), .01) for p in spec.probes)


def build_segment(st, spec=None):
    """Main solid of a moat segment (+ spec)."""
    spec = spec or build_spec(st)
    sec = spec.sec
    color = {'stone': SANDSTONE, 'earth': EARTH, 'plain': '#c9bda3'}[sec.style]
    b = Body(spec.name, color, 'castle_moat')
    for prof, z0, z1 in spec.env:
        b.prism('add', (0, 0, z0), (0, 0, 1), (1, 0, 0), prof, z1 - z0, 'sponde')
    for cav in spec.cavities:
        b.solid('cut', _cavity_tool(sec, cav), 'canale')
        if cav['carve'] or cav.get('chamfer'):
            ch = .8
            b.solid('cut', S.tapered(cav['prof'], cav['ztop'] - ch, cav['ztop'] + 1., 1., grow=sec.s * (cav['ztop'] - ch - cav['z0'])), 'smusso ciglio')
    excl = _exclusions(spec)
    for tool in _carving(spec):
        for e in excl:
            if tool.Volume() > 1e-6 and _bb_hit(tool, e):
                tool = tool.cut(e)
        if tool.Volume() > 1e-6:
            b.solid('cut', tool, 'giunto muratura')
    for s_ in spec.groove:
        b.solid('cut', s_, 'canale di ritorno')
    for s_, l_ in spec.cuts:
        b.solid('cut', s_, l_)
    for i, (fr, role) in enumerate(spec.ends):
        _joint(b, spec, fr, role, 1 if i == 0 else -1)
    shape = b.shape()
    if not _shape_ok(shape, spec):
        shape = b._fuse_stepwise().Solids()[0]
        S._check(_shape_ok(shape, spec), f'{spec.name}: canale non ricavato correttamente')
    if spec.post:
        b2 = Body(spec.name, color, 'castle_moat')
        b2.solid('add', shape)
        for fn in spec.post:
            fn(b2)
        shape = b2.shape()
    b._shape = shape
    return b, spec


def water_solid(st, spec=None):
    """Water volume up to the water level of each basin (for checks and previews)."""
    spec = spec or build_spec(st)
    sec = spec.sec
    env = None
    for prof, z0, z1 in spec.env:
        p = _prism(prof, z0 - 1, z1)
        env = p if env is None else env.fuse(p)
    w = None
    for cav in spec.cavities:
        if cav.get('zw') is None:
            continue
        s_ = S.tapered(cav['prof'], cav['z0'], cav['zw'], sec.s)
        w = s_ if w is None else w.fuse(s_)
    w = w.intersect(env)
    for ob in spec.obstacles:
        w = w.cut(ob)
    return w.clean()


def seal_band(st, d0, d1, spec=None):
    """Thin shell around every basin at offsets [d0, d1] mm from the wetted surface, up to the water level.

    It is clipped to the part plan and kept away from the joint faces (seal grooves / lips are
    the designed joint). A watertight segment contains this band entirely in material, except
    for the declared fitting openings.
    """
    spec = spec or build_spec(st)
    sec = spec.sec
    env = None
    for prof, z0, z1 in spec.env:
        p = _prism(prof, z0 - 5, z1)
        env = p if env is None else env.fuse(p)
    outer = inner = None
    for cav in spec.cavities:
        if cav.get('zw') is None:
            continue
        a = S.tapered(cav['prof'], cav['z0'] - d1, cav['zw'], sec.s, grow=d1)
        b_ = S.tapered(cav['prof'], cav['z0'] - d0, cav['zw'] + EPS, sec.s, grow=d0)
        outer = a if outer is None else outer.fuse(a)
        inner = b_ if inner is None else inner.fuse(b_)
    band = outer.cut(inner).intersect(env)
    for cav in spec.cavities:          # spillways / cascade steps are open by design
        if cav.get('zw') is None:
            band = band.cut(_cavity_tool(sec, cav))
    for e in _exclusions(spec):
        band = band.cut(e)
    return band.clean()


def build_moat(st):
    """(parts, notes) for a ``moat_*`` structure."""
    b, spec = build_segment(st)
    sec = spec.sec
    main = b.part()
    main['moat'] = dict(segment=st.structure, section=dict(width=sec.W, depth=sec.D, freeboard=sec.fb, floor=sec.f, batter=sec.s,
                        total_width=sec.Wt, water_level=sec.zw, floor_z=sec.zf, bottom_z=sec.zb, return_channel=sec.has_return,
                        return_y=sec.y_r, return_z=sec.zg),
                        ends=[dict(x=f.p[0], y=f.p[1], z=f.p[2], yaw=math.degrees(math.atan2(f.t[1], f.t[0])), role=r) for f, r in spec.ends],
                        **{k: v for k, v in spec.info.items()})
    parts = [main] + spec.parts
    water_l = None
    try:
        water_l = water_solid(st, spec).Volume() / 1e6
    except Exception:
        pass
    notes = [f'{spec.name}: acqua larga {sec.W:g} mm e profonda {sec.D:g} mm, pelo libero {sec.fb:g} mm sotto il ciglio, larghezza totale {sec.Wt:g} mm.' +
             (f' Contiene circa {water_l * 1000:.0f} ml.' if water_l else '')]
    if sec.floor_raised:
        notes.append(f'Fondo/pareti portati a {sec.f:g} mm (minimo per la tenuta «{sec.seal}»).')
    if sec.seal == 'groove':
        notes.append(f'Giunti: cordino O-ring Ø{SEAL_CORD:g} mm in silicone (o cordolo di silicone neutro) nella gola della faccia femmina; il bordino maschio lo comprime di ~0,3 mm. Perni: filamento 1,75 mm lungo {2 * PIN_DEPTH - 1:g} mm.')
    elif sec.seal == 'overlap':
        notes.append(f'Giunti a sovrapposizione: stendi silicone neutro nella sede a U della faccia femmina e infila il labbro maschio ({LIP_L:g} mm, sbalzo stampabile). Perni in filamento 1,75 mm.')
    else:
        notes.append('Giunti senza guarnizione: sigilla le facce con silicone neutro o resina dopo il montaggio.')
    if sec.has_return:
        notes.append(f'Canale di ritorno nascosto sotto la sponda esterna (y = {sec.y_r:.1f} mm): il tubo Ø{sec.tube:g} si inserisce a scatto dal basso.')
    notes.append('Stampa: PETG/ASA, 4 perimetri, 6 strati sopra/sotto, nessun supporto, ugello 0,4 mm; per l’acqua vera sigilla l’interno con resina epossidica bicomponente (2 mani) o vernice impermeabilizzante, poi prova di tenuta di 24 h prima di montare l’elettronica.')
    notes += spec.notes
    if st.layout == 'print':
        print_layout(parts)
    elif st.layout == 'exploded':
        for i, p in enumerate(parts[1:]):
            pos = p.get('position', [0, 0, 0])
            place(p, pos[0], pos[1], pos[2] + 20 + 6 * i)
    return parts, notes
