"""Stackable supports shared by every family: foot + (levels-1) risers + head.

Height rule: foot_height + head_height = step, riser = step, so a support of
``levels`` levels lifts the deck underside to exactly ``levels * step``.
Every module has a male tenon on top and a female socket below; the head ends in
a cradle that hugs the deck of the joint between two pieces.

Local frame of a support: X along the track, Y lateral, Z up, origin on the floor.
"""
from dataclasses import dataclass, field
from .builder import Body, EPS, Outline, rounded_rect, circle, place
from ...domain.fits import resolve

STYLES = ('lattice', 'trestle', 'tower', 'pillar')


@dataclass(frozen=True)
class SupportSpec:
    step: float = 25.                 # height of one level, mm
    cradle_width: float = 40.         # deck width the cradle hugs (without clearance)
    cradle_length: float = 34.        # cradle length along the track
    lip: float = 6.                   # side lips height above the cradle floor
    lip_thickness: float = 2.4
    floor: float = 3.                 # cradle floor thickness
    column: float = 16.               # column size (square side / diameter / leg spacing ref)
    foot: float = 60.                 # foot plate size
    foot_thickness: float = 3.5
    tenon: float = 7.                 # tenon side
    tenon_height: float = 6.
    style: str = 'lattice'
    color: str = '#7d8a99'
    extra: dict = field(default_factory=dict)

    @property
    def head_height(self):
        return self.step / 2

    @property
    def foot_height(self):
        return self.step - self.head_height


def _legs(spec: SupportSpec):
    """Lateral positions of the vertical members carrying tenons."""
    if spec.style == 'trestle':
        g = spec.cradle_width / 2 - spec.column / 4
        return [(0., -g), (0., g)]
    return [(0., 0.)]


def _leg_size(spec: SupportSpec):
    return spec.column / 2 if spec.style == 'trestle' else spec.column


def _column(b: Body, spec: SupportSpec, z0, h, label, windows=True):
    """Vertical member(s) from z0 to z0+h in the chosen style."""
    c = _leg_size(spec)
    r = min(c * .18, 2.5)
    legs = _legs(spec)
    if spec.style == 'trestle':
        # Leg, transoms, second leg: keeps one connected solid at every step.
        (_, y0), (_, y1) = legs
        tb = min(3., h / 3)
        x0 = legs[0][0]
        b.prism('add', (x0, y0, z0), (0, 0, 1), (1, 0, 0), rounded_rect(-c / 2, -c / 2, c / 2, c / 2, r), h, f'{label} gamba 1')
        for zz in ((z0, z0 + h - tb) if h > 2 * tb + 2 else (z0,)):
            b.prism('add', (x0, 0, zz), (0, 0, 1), (1, 0, 0), rounded_rect(-c / 2, y0, c / 2, y1, 0), tb, f'{label} traverso')
        b.prism('add', (x0, y1, z0), (0, 0, 1), (1, 0, 0), rounded_rect(-c / 2, -c / 2, c / 2, c / 2, r), h, f'{label} gamba 2')
        legs = []
    for i, (x, y) in enumerate(legs):
        if spec.style == 'pillar':
            b.prism('add', (x, y, z0), (0, 0, 1), (1, 0, 0), circle(c / 2), h, f'{label} fusto')
        else:
            b.prism('add', (x, y, z0), (0, 0, 1), (1, 0, 0), rounded_rect(-c / 2, -c / 2, c / 2, c / 2, r), h, f'{label} montante {i + 1}')
    if not windows or h < 10:
        return
    if spec.style == 'lattice':
        # Diamond windows through both axes: a truss look that also saves material.
        wall = max(1.6, c * .16)
        d = min(c - 2 * wall, h - 2 * wall) / 2
        n = max(1, int(h // (2 * d + wall)))
        pitch = h / n
        for k in range(n):
            zc = z0 + pitch * (k + .5)
            dia = [(0, -d), (d, 0), (0, d), (-d, 0)]
            for ax, (nx, xd) in enumerate((((1, 0, 0), (0, 1, 0)), ((0, 1, 0), (-1, 0, 0)))):
                o = tuple(-c / 2 - 1 if a else 0 for a in nx)
                o = (o[0], o[1], zc)
                # plane: normal nx, x_dir xd, y = nx x xd = +Z
                b.prism('cut', o, nx, xd, dia, c + 2, f'{label} finestra {k + 1}{"xy"[ax]}')
    elif spec.style == 'tower':
        # Corner posts with rectangular windows on the four faces.
        wall = max(1.8, c * .14)
        win_h = min(h - 2 * wall, 2.2 * c)
        n = max(1, int(h // (win_h + wall)))
        pitch = h / n
        hh = pitch - wall
        for k in range(n):
            z = z0 + wall / 2 + pitch * k
            w = c - 2 * wall
            for ax, (nx, xd) in enumerate((((1, 0, 0), (0, 1, 0)), ((0, 1, 0), (-1, 0, 0)))):
                o = tuple(-c / 2 - 1 if a else 0 for a in nx)
                b.prism('cut', (o[0], o[1], z), nx, xd, rounded_rect(-w / 2, 0, w / 2, hh, min(2, w / 4)), c + 2, f'{label} finestra {k + 1}{"xy"[ax]}')
    elif spec.style == 'trestle':
        # Cross brace between the two legs (an X in the YZ plane).
        (_, y0), (_, y1) = _legs(spec)
        t = max(1.6, c * .35)
        zc, half = z0 + h / 2, h / 2 - t
        for sgn in (1, -1):
            pts = [(y0, zc - sgn * half - t / 2), (y0, zc - sgn * half + t / 2), (y1, zc + sgn * half + t / 2), (y1, zc + sgn * half - t / 2)]
            if sgn < 0:
                pts = list(reversed(pts))
            b.prism('add', (-t / 2, 0, 0), (1, 0, 0), (0, 1, 0), pts, t, f'{label} crociera')


def _tenons(b: Body, spec: SupportSpec, z):
    for i, (x, y) in enumerate(_legs(spec)):
        t = spec.tenon if spec.style != 'trestle' else min(spec.tenon, _leg_size(spec) - 2)
        b.prism('add', (x, y, z - EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-t / 2, -t / 2, t / 2, t / 2, .8), spec.tenon_height + EPS, f'Tenone {i + 1}')


def _sockets(b: Body, spec: SupportSpec, clearance):
    """Female sockets for the tenons below; ``clearance`` = stacking fit per side."""
    for i, (x, y) in enumerate(_legs(spec)):
        t = (spec.tenon if spec.style != 'trestle' else min(spec.tenon, _leg_size(spec) - 2)) + 2 * clearance
        b.prism('cut', (x, y, -EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-t / 2, -t / 2, t / 2, t / 2, .8 + clearance), spec.tenon_height + clearance + EPS, f'Sede tenone {i + 1}')


def _base_rect(spec: SupportSpec):
    x, y = _legs(spec)[0]
    s = _leg_size(spec) * .5
    return (x, y, s, s)


def foot(spec: SupportSpec, clearance=.25, fits=None):
    f = spec.foot
    b = Body('Piede sostegno', spec.color, 'support_foot')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-f / 2, -f / 2, f / 2, f / 2, f * .18), spec.foot_thickness, 'Piastra di base')
    # Fillet-like plinth between plate and column.
    p = _leg_size(spec) + 6
    if spec.style == 'trestle':
        p = spec.cradle_width + 6
        b.prism('add', (0, 0, spec.foot_thickness - EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-_leg_size(spec) / 2 - 3, -p / 2, _leg_size(spec) / 2 + 3, p / 2, 2), 2.5, 'Zoccolo')
    else:
        b.prism('add', (0, 0, spec.foot_thickness - EPS), (0, 0, 1), (1, 0, 0), circle(p / 2) if spec.style == 'pillar' else rounded_rect(-p / 2, -p / 2, p / 2, p / 2, 3), 2.5, 'Zoccolo')
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cylinder('cut', (sx * f * .34, sy * f * .34, -EPS), (0, 0, 1), 3.4, spec.foot_thickness + 2 * EPS, 'Foro fissaggio a terra')
    _column(b, spec, 0, spec.foot_height, 'Piede', windows=spec.foot_height > 14)
    _tenons(b, spec, spec.foot_height)
    return b.part()


def riser(spec: SupportSpec, index=1, clearance=.25, fits=None, height=None):
    """One riser of ``spec.step`` (or an exact ``height`` filler, see support_plan.stack_parts)."""
    fits = resolve(fits, clearance)
    h = spec.step if height is None else float(height)
    name = f'Prolunga sostegno {index}' if height is None else f'Spessore di compensazione {h:g} mm'
    b = Body(name, spec.color, 'support_riser')
    _column(b, spec, 0, h, 'Prolunga')
    if spec.style == 'pillar':
        c = spec.column
        for z in (0, h - 2):
            b.prism('add', (0, 0, z), (0, 0, 1), (1, 0, 0), circle(c / 2 + 1.2), 2, 'Collare')
    _tenons(b, spec, h)
    _sockets(b, spec, fits.get('stacking'))
    return b.part()


def head(spec: SupportSpec, clearance=.25, fits=None):
    fits = resolve(fits, clearance)
    hh = spec.head_height
    b = Body('Testa sostegno (culla)', spec.color, 'support_head')
    _column(b, spec, 0, hh - spec.floor + EPS, 'Testa', windows=False)
    cw = spec.cradle_width + 2 * fits.get('seat')          # cradle hugs the deck: seat fit
    lt, L = spec.lip_thickness, spec.cradle_length
    half = cw / 2 + lt
    # Cradle floor, rounded in plan.
    b.prism('add', (0, 0, hh - spec.floor), (0, 0, 1), (1, 0, 0), rounded_rect(-L / 2, -half, L / 2, half, min(4, L / 4)), spec.floor, 'Fondo culla')
    # Side lips with a rounded top and an inner lead-in chamfer, extruded along X.
    top = hh + spec.lip
    for sgn in (-1, 1):
        y_in, y_out = sgn * cw / 2, sgn * half
        r = lt / 2
        lo, hi = sorted((y_in, y_out))
        o = Outline((lo, hh - EPS))
        o.line(hi, hh - EPS).line(hi, top - r)
        o.arc_to(lo, top - r, ((lo + hi) / 2, top - r))
        prof = o.profile()
        # plane normal +X, x_dir +Y, so section coords (y, z)
        b.prism('add', (-L / 2, 0, 0), (1, 0, 0), (0, 1, 0), prof, L, 'Sponda culla')
    # Gusset under the cradle so the floor does not bend.
    if spec.style != 'trestle':
        g = min(spec.column, L)
        b.prism('add', (-g / 2, 0, 0), (1, 0, 0), (0, 1, 0), [(-half + 1, hh - spec.floor + EPS), (-spec.column / 2, hh * .35), (spec.column / 2, hh * .35), (half - 1, hh - spec.floor + EPS)], g, 'Mensola')
    _sockets(b, spec, fits.get('stacking'))
    return b.part()


def support_parts(spec: SupportSpec, levels: int, clearance=.25, x=0., y=0., yaw=0., z0=0., fits=None):
    """All modules of one support, stacked in assembly pose (``fits``: FitTable / Fits, None = legacy clearance)."""
    fits = resolve(fits, clearance)
    if levels < 1:
        raise ValueError('Il sostegno deve avere almeno un livello')
    import math
    a = math.radians(yaw)
    def at(z):
        return x, y, z0 + z
    parts = [place(foot(spec, clearance, fits), *at(0), yaw)]
    z = spec.foot_height
    for i in range(levels - 1):
        parts.append(place(riser(spec, i + 1, clearance, fits), *at(z), yaw))
        z += spec.step
    parts.append(place(head(spec, clearance, fits), *at(z), yaw))
    return parts


def levels_for(height, step):
    """Number of levels for a deck underside at ``height``; raises if off-grid."""
    n = round(height / step)
    if abs(n * step - height) > .05:
        raise ValueError(f'Quota {height:g} mm non multipla del passo sostegni ({step:g} mm)')
    return n
