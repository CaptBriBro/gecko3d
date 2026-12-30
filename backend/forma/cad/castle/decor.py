"""Castle decor and hamster-habitat pieces (structure ids 'decor_*' and 'habitat_*').

Every piece is an exact B-rep generator: true circles/arcs/cones/tori, tangent fillets,
revolved and swept profiles; one printable part = one solid. Parts are built in their
assembly pose (wall-mounted pieces: wall plane y = 0, projecting toward -Y).

Habitat notes are geometric advice for small rodents; nothing here is a safety
certification. Measurable rules (tube/tunnel bore, gaps between 6 and 12 mm that can
trap paws or heads, wheel diameter) raise errors or warnings explicitly.
"""
import math
import random

import cadquery as cq
from math import pi, sin, cos, radians, sqrt, atan2, degrees, tan

from ...domain.fits import resolve as resolve_fits
from ..brep_kit import Body, Outline, circle, polygon, rounded_rect, rounded_polygon, place, print_layout, EPS
from ..track.path import Frame
from . import decor_parts as D
from .decor_parts import (Opts, V, rot, mv, cyl, sphere, torus, box, rbox, xz, xy, yz, revolve, loft_polys,
                          pipe, round_arch, round_arch_top, pointed_arch, pointed_apex, heater, capsule,
                          emblem_solids, wavy_slab, joint_grooves_face, voussoir_grooves, tumbled_block,
                          boulder, course_tools)

# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------
_BUILDERS = {}
DECOR = []
GROUPS = ('Tetti e bandiere', 'Porte e finestre', 'Luci', 'Araldica', 'Legno e balconi',
          'Giardino e acqua', 'Irrigazione', 'Habitat e tunnel')


def piece(id, label, group, description, **defaults):
    """Register a builder. ``defaults``: length/width/radius/height + options dict."""
    assert group in GROUPS, group

    def deco(fn):
        _BUILDERS[id] = fn
        DECOR.append(dict(id=id, label=label, group=group, description=description,
                          defaults={k: (dict(v) if isinstance(v, dict) else v) for k, v in defaults.items()}))
        return fn
    return deco


SYRIAN_MIN_BORE = 50.0     # mm, smallest comfortable passage for Syrian hamsters (advice)
DWARF_MIN_BORE = 40.0      # mm, dwarf species
TRAP_GAP = (6.0, 12.0)     # mm, gaps in this range can trap paws / heads


class Ctx:
    """Resolved parameters of one decor command."""

    def __init__(self, s, spec):
        self.s = s
        d = spec['defaults']
        given = s.model_fields_set
        pick = lambda f: getattr(s, f) if (f in given or f not in d) else d[f]
        self.L = float(pick('length'))
        self.W = float(pick('width'))
        self.R = float(pick('radius'))
        self.H = int(pick('height'))
        self.o = Opts(d.get('options', {}), s.options)
        self.m = s.masonry
        self.course = s.masonry.course
        self.module = s.masonry.module
        # fits: ``cl`` = seat fit (most decor mates are inserts: LEDs, glass, inlays, sockets);
        # doors/hinges/rods read ctx.fit('loose'), roof spigots 'stacking', tunnels 'sliding'/'snap'
        self.fits = resolve_fits(s.fits, s.clearance)
        self.cl = self.fits.get('seat')
        self.sv = s.services
        self.notes = []
        self.rnd = random.Random(s.masonry.seed * 7919 + 17)
        self.habitat = spec['group'] == 'Habitat e tunnel' or self.o.flag('habitat', False)

    def fit(self, kind, legacy=None):
        """Clearance per side of a mating feature of type ``kind`` (forma.domain.fits)."""
        return self.fits.get(kind, legacy)

    def dia(self, kind, legacy=None):
        """Clearance on a diameter: 2 × fit; legacy: ``legacy`` or ``clearance``."""
        return self.fits.diametral(kind, legacy)

    def note(self, msg):
        self.notes.append(msg)

    def warn(self, msg):
        self.notes.append('⚠ ' + msg)

    def gap(self, g, what):
        """Animal-safety rule: no free gap between 6 and 12 mm (paw / head traps)."""
        if self.o.flag('animal_safe', True) and TRAP_GAP[0] - 1e-6 <= g <= TRAP_GAP[1] + 1e-6:
            raise ValueError(f'{what}: luce di {g:.1f} mm fra 6 e 12 mm può intrappolare zampe o testa; '
                             f'scegli ≤ 5,5 mm o ≥ 12,5 mm (oppure animal_safe=false per pezzi solo decorativi)')

    def bore(self, d, what, dwarf_ok=True):
        if d < DWARF_MIN_BORE:
            self.warn(f'{what}: passaggio {d:.0f} mm troppo stretto anche per specie nane (consigliati ≥ 40 mm, ≥ 50 mm per il criceto dorato)')
        elif d < SYRIAN_MIN_BORE:
            self.warn(f'{what}: passaggio {d:.0f} mm adatto solo a specie nane; per il criceto dorato servono ≥ 50 mm')


def mk(name, color, adds, cuts=(), role='decor', explode=(0, 0, 0), print_rot=None, post=None, checked=None):
    """Make one printable part from solids: one fuse + one batch cut (core Body, clean on a copy
    kept only if valid). Tools here are exact B-rep primitives / sweeps / extrusions built by
    decor_parts, so the per-tool BRepCheck is skipped; the finished part is checked once (_single)."""
    b = Body(name, color, role, check_tools=False)
    for a in adds:
        if a is not None:
            b.solid('add', a)
    for c in cuts:
        if c is not None:
            b.solid('cut', c)
    if post:
        b.post.append(post)
    if checked is not None:          # a single solid the caller has already validated
        b.solid('add', checked)
        b._shape = checked
    p = b.part()
    p['decor_ports'] = []
    p['_explode'] = explode
    p['_print_rot'] = print_rot or []
    return p


def _finish(parts, ctx):
    mode = ctx.s.layout
    if mode == 'print':
        return _print_bed(parts)
    for p in parts:
        ex = p.pop('_explode', (0, 0, 0))
        p.pop('_print_rot', None)
        if mode == 'exploded':
            pos = p['position']
            place(p, pos[0] + ex[0], pos[1] + ex[1], pos[2] + ex[2])
    return parts


def _print_bed(parts, gap=10.):
    """Print orientation as a pose (roll/pitch about X/Y, applied by geometry.transform) instead of
    rotating the B-rep; the bed grid matches builder.print_layout (resting on Z=0, 600 mm rows)."""
    x = y = row = 0.
    for p in parts:
        p.pop('_explode', None)
        roll = pitch = 0.
        for axis, deg in p.pop('_print_rot', []):
            if tuple(axis) == (1, 0, 0) and not pitch:
                roll += deg
            elif tuple(axis) == (0, 1, 0):
                pitch += deg
            else:
                raise ValueError('orientamento di stampa non supportato')
        sh = p['_shape']
        if roll or pitch:      # bbox of the posed shape: a located view, no geometry copy
            loc = cq.Location(cq.Vector(0, 0, 0), cq.Vector(0, 1, 0), pitch) * cq.Location(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), roll)
            sh = sh.moved(loc)
        bb = sh.BoundingBox()
        if x and x + bb.xlen > 600:
            x, y, row = 0., y + row + gap, 0.
        place(p, x - bb.xmin, y - bb.ymin, -bb.zmin, 0., pitch, roll)
        x += bb.xlen + gap
        row = max(row, bb.ylen)
    return parts


def build_decor(settings):
    sid = settings.structure
    fn = _BUILDERS.get(sid)
    if fn is None:
        raise ValueError(f'Pezzo decorativo «{sid}» non presente nel catalogo')
    spec = next(d for d in DECOR if d['id'] == sid)
    ctx = Ctx(settings, spec)
    parts = fn(ctx)
    for p in parts:
        p.setdefault('decor_ports', [])
        p.setdefault('_explode', (0, 0, 0))
        p.setdefault('_print_rot', [])
        if len(p['_shape'].Solids()) != 1:          # validity already checked once by Body (_single)
            raise ValueError(f'{p["name"]}: solido non valido')
    if ctx.habitat:
        ctx.note('Habitat: bordi arrotondati, nessuna luce libera fra 6 e 12 mm, nessun pezzo piccolo staccabile accessibile. '
                 'Sono criteri geometrici di progetto, non una certificazione di sicurezza: stampare in materiale adatto (es. PETG), '
                 'senza fili sporgenti, levigare le sbavature e controllare l\'usura regolarmente.')
    return _finish(parts, ctx), ctx.notes


# ===========================================================================
# Tetti e bandiere
# ===========================================================================
def _roof_profile_fn(Re, H, flare=True):
    """Roof surface radius/apothem r(z): straight cone with a flatter bell-cast eave."""
    if not flare:
        return lambda z: Re * (1 - z / H), Re
    e = .1 * Re
    Rv = Re - e
    zk = .16 * H
    rk = Rv * (1 - zk / H)

    def r(z):
        if z <= zk:
            return Re + (rk - Re) * z / zk
        return Rv * (1 - z / H)
    return r, Rv


def _courses(z_end, tile_len):
    n = max(3, int(round(z_end / tile_len)))
    return [z_end * i / n for i in range(n + 1)]


def _finial(z0, r0, ball, pole_d=0., spike=True):
    """(r, z) points of collar + ball + spike above z0, starting at radius r0."""
    pts = []
    rc = r0 + .7
    pts += [(r0, z0), (rc, z0), (rc, z0 + 1.4), (rc * .55, z0 + 1.4)]
    rn = max(rc * .55, pole_d / 2 + 1.0)
    rb = ball / 2
    rn = min(rn, rb * .7)
    zc = z0 + 1.4 + 1.2 + sqrt(rb * rb - rn * rn)
    pts[-1] = (rn, z0 + 1.4)
    pts.append((rn, zc - sqrt(rb * rb - rn * rn)))
    return pts, zc, rb, rn


def tiled_roof(name, sides, Re, H, tile, t, flare, ball, pole_d, seat, fit, cl, wall=2.2, color=D.TILE, rot_deg=0.):
    """Conical (sides=0) or N-sided tiled roof with finial; returns the Body solids lists.

    seat: (kind, size) of the tower top the roof sits on: ('round', bore radius) or
    ('poly', bore apothem); fit 'spigot' adds a locating ring into the tower bore."""
    rz, Rv = _roof_profile_fn(Re, H, flare)
    r_end = max(ball * .55, 3.2)
    z_end = H * (1 - r_end / Rv)
    zs = _courses(z_end, tile)
    adds, cuts = [], []
    cosn = cos(pi / sides) if sides else 1.
    # ---- outer stepped profile --------------------------------------------
    fin, zc, rb, rn = _finial(z_end, rz(z_end), ball, pole_d)
    rs = rn * .8
    tip = zc + rb + (ball * 1.1 if not pole_d else 0)
    def course_solid(za, zb):
        if sides == 0:
            return revolve(polygon([(0, za), (rz(za) + t, za), (rz(zb), zb), (0, zb)]))
        return loft_polys([_poly(sides, cosn, rz(za) + t, za), _poly(sides, cosn, rz(zb), zb)])

    courses = []
    for i in range(len(zs) - 1):
        za, zb = zs[i], zs[i + 1]
        cs = course_solid(za, zb)
        ab, at = rz(za) + t, rz(zb)
        if sides == 0:
            n = max(6, int(round(2 * pi * ab / tile)))
            w = 2 * pi * ab / n
            tools0 = course_tools(ab, at, za, zb, t, w, [0.])
            ph = .5 * (i % 2)
            tools = [rot(tl, (0, 0, 1), (k + ph) * 360. / n) for k in range(n) for tl in tools0]
        else:
            half = ab * tan(pi / sides)
            n = max(2, int(round(2 * half / tile)))
            w = 2 * half / n
            js = [-half + w * (k + (.5 if i % 2 else 0)) for k in range(n + 1)]
            ht = at * tan(pi / sides)
            js = [j for j in js if abs(j) < ht - w * .25]
            tools0 = course_tools(ab, at, za, zb, t, w, js)
            tools = [rot(tl, (0, 0, 1), k * 360. / sides) for k in range(sides) for tl in tools0]
        if tools and at > 2.5:
            cs = cs.cut(D.compound(tools))
        courses.append(cs)
    # stacked courses only touch on planes: glued fuse is exact and much faster
    adds.append(courses[0].fuse(*courses[1:], glue=True).clean() if len(courses) > 1 else courses[0])
    # finial on top (revolved, overlapping the last course a little)
    o = Outline((0, z_end - 1.5))
    o.line(min(rz(z_end) * .9, rz(z_end) - .2), z_end - 1.5)
    for p in fin:
        o.line(*p)
    if pole_d:
        o.arc_to(0, zc + rb, (0, zc))
    else:
        o.arc_to(rs * .5, zc + sqrt(rb * rb - (rs * .5) ** 2), (0, zc))
        o.line(0, tip)
    o.line(0, z_end - 1.5)
    adds.append(revolve(o.profile()))
    if sides:
        # hip rolls along the corners (exact cylinders + spheres at the knee)
        hr = t * .9 + .5
        knots = [0., .16 * H if flare else None, z_end - 1.]
        knots = [k for k in knots if k is not None]
        for k in range(sides):
            ang = (k + .5) * 2 * pi / sides
            P = lambda z: (((rz(z) + t * .35) / cosn) * cos(ang), ((rz(z) + t * .35) / cosn) * sin(ang), z + t * .3)
            for za, zb in zip(knots, knots[1:]):
                adds.append(cyl(P(za), P(zb), 2 * hr))
            for zk in knots[1:-1]:
                adds.append(sphere(P(zk), 2 * hr))
            adds.append(sphere(P(0), 2 * hr * 1.15))
    # ---- underside: seat, spigot, hollow, pole bore -------------------------
    kind, size = seat
    wh = wall / sin(atan2(H, Rv))
    r_ci = size - (1.6 + cl if fit == 'spigot' else 0)
    if r_ci <= 2:
        raise ValueError(f'{name}: sede torre troppo piccola')
    sp_h = 5.
    zlo = -sp_h - 1 if fit == 'spigot' else -1
    zin_apex = min(H * (1 - wh / Rv), z_end - 2.5)
    z_meet = max(.0, H * (1 - (r_ci / cosn + wh) / Rv)) if sides else max(0., H * (1 - (r_ci + wh) / Rv))
    if sides == 0 or kind == 'round':
        cav = Outline((0, zlo)).line(r_ci, zlo).line(r_ci, min(z_meet, zin_apex - .5)).line(0, zin_apex).profile()
        cuts.append(revolve(cav))
        if fit == 'spigot':
            adds.append(revolve(polygon([(r_ci, -sp_h), (size - cl, -sp_h), (size - cl, EPS), (r_ci, EPS)])))
    else:
        a_in = r_ci
        prof_in = rounded_rect(-a_in, -a_in, a_in, a_in, 2)
        cuts.append(xy(prof_in, zlo, min(z_meet, zin_apex - .5) + EPS))
        apx = zin_apex
        cuts.append(loft_polys([[(x, y, min(z_meet, apx - .5)) for x, y in ((-a_in, -a_in), (a_in, -a_in), (a_in, a_in), (-a_in, a_in))],
                                [(x, y, apx) for x, y in ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))]]))
        if fit == 'spigot':
            so = size - cl
            ring = xy(rounded_rect(-so, -so, so, so, 2.5), -sp_h, EPS)
            adds.append(ring)
    if pole_d:
        cuts.append(cyl((0, 0, zc - rb - 6), (0, 0, zc + rb + 1), pole_d + 2 * cl))
    return adds, cuts, dict(apex=zc + rb, z_end=z_end, ball_center=zc, pole_seat=zc - rb - 6)


def _poly(sides, cosn, a, z):
    Rc = a / cosn
    return [(Rc * cos((k + .5) * 2 * pi / sides), Rc * sin((k + .5) * 2 * pi / sides), z) for k in range(sides)]


def _pennant_part(ctx, name, x, y, z0, pole_len, pole_d, flag_w, shape='swallow', emblem='none'):
    """Flag pole (ball top) with a waving pennant: one solid."""
    adds = [cyl((x, y, z0), (x, y, z0 + pole_len), pole_d),
            sphere((x, y, z0 + pole_len + pole_d * .6), pole_d * 1.9)]
    fh = flag_w * .42
    ztop = z0 + pole_len - pole_d * .6
    zb = ztop - fh
    th = 1.2
    slab = wavy_slab(flag_w + 1, fh + 2, th, min(1.6, flag_w * .05), 1.25, x0=x, z0=zb - 1, y_mid=y)
    if shape == 'swallow':
        out = Outline((x, zb)).line(x + flag_w, zb).line(x + flag_w * .72, zb + fh / 2).line(x + flag_w, ztop).line(x, ztop).profile()
    elif shape == 'pointed':
        out = Outline((x, zb)).line(x + flag_w * .6, zb + fh * .1).line(x + flag_w, zb + fh / 2).line(x + flag_w * .6, ztop - fh * .1).line(x, ztop).profile()
    else:
        out = rounded_rect(x, zb, x + flag_w, ztop, .5)
    adds.append(slab.intersect(xz(out, y - 10, y + 10)))
    # tie collars on the pole
    for zz in (zb + 1.2, ztop - 1.2):
        adds.append(cyl((x, y, zz - .9), (x, y, zz + .9), pole_d + 1.2))
    return mk(name, D.CLOTH, adds, role='flag', explode=(0, 0, 25), print_rot=[((1, 0, 0), 90)])


@piece('decor_cone_roof', 'Tetto conico a coppi', 'Tetti e bandiere',
       'Tetto conico in coppi rossi a file sfalsate con estremità smerlate, gronda svasata, pinnacolo a sfera e '
       'asta con bandierina a coda di rondine (pezzo separato). Si appoggia sulla torre tonda di raggio «radius».',
       radius=30, options=dict(overhang=6, pitch=1.45, tile=5.5, tile_thickness=1.1, flare=True, flag=True,
                               flag_shape='swallow', fit='spigot', tower_wall=0, pole_diameter=2.5))
def _cone_roof(ctx):
    o = ctx.o
    R = ctx.R
    Re = R + o.num('overhang', 6, 0, 60)
    H = Re * o.num('pitch', 1.45, .4, 4)
    tile = o.num('tile', 5.5, 2.5, 30)
    t = o.num('tile_thickness', 1.1, .5, 4)
    flag = o.flag('flag', True)
    pd = o.num('pole_diameter', 2.5, 1.5, 8) if flag else 0.
    tw = o.num('tower_wall', 0, 0, 200) or ctx.s.thickness * ctx.module
    fit = o.choice('fit', 'spigot', ('spigot', 'flat'))
    bore = max(R - tw, 4.)
    ball = max(5., .15 * Re)
    adds, cuts, info = tiled_roof('Tetto conico', 0, Re, H, tile, t, o.flag('flare', True), ball, pd,
                                  ('round', bore if fit == 'spigot' else R - 2), fit, ctx.fit('stacking'))
    parts = [mk('Tetto conico a coppi', D.TILE, adds, cuts, role='roof', explode=(0, 0, 30))]
    if flag:
        L = max(14., .55 * H)
        parts.append(_pennant_part(ctx, 'Asta con bandierina', 0, 0, info['pole_seat'] + .3, L + 6 + (info['apex'] - info['pole_seat']),
                                   pd, max(14., .75 * Re), o.choice('flag_shape', 'swallow', ('swallow', 'pointed', 'square'))))
    ctx.note(f'Gronda Ø {2 * (Re + t):.1f} mm, altezza al pinnacolo {info["apex"]:.1f} mm; '
             + (f'anello di centraggio nel vano torre Ø {2 * (bore - ctx.fit("stacking")):.1f} mm.' if fit == 'spigot' else 'appoggio piano.'))
    return parts


@piece('decor_pyramid_roof', 'Tetto a piramide', 'Tetti e bandiere',
       'Tetto a padiglione (4, 6 o 8 falde) in coppi sfalsati con cordoli sugli spigoli, gronda svasata e '
       'pinnacolo; per torri quadrate di lato «width».',
       width=48, options=dict(sides=4, overhang=5, pitch=1.3, tile=5.5, tile_thickness=1.1, flare=True,
                              flag=False, fit='spigot', tower_wall=0, pole_diameter=2.5))
def _pyramid_roof(ctx):
    o = ctx.o
    sides = o.int('sides', 4, 3, 12)
    a = ctx.W / 2
    ae = a + o.num('overhang', 5, 0, 60)
    H = ae * o.num('pitch', 1.3, .3, 4)
    tile = o.num('tile', 5.5, 2.5, 30)
    t = o.num('tile_thickness', 1.1, .5, 4)
    flag = o.flag('flag', False)
    pd = o.num('pole_diameter', 2.5, 1.5, 8) if flag else 0.
    tw = o.num('tower_wall', 0, 0, 200) or ctx.s.thickness * ctx.module
    fit = o.choice('fit', 'spigot', ('spigot', 'flat'))
    bore = max(a - tw, 4.)
    ball = max(4.5, .13 * ae)
    seat = ('poly' if sides == 4 else 'round', bore if fit == 'spigot' else a - 2)
    adds, cuts, info = tiled_roof('Tetto a piramide', sides, ae, H, tile, t, o.flag('flare', True), ball, pd, seat, fit, ctx.fit('stacking'))
    parts = [mk('Tetto a piramide', D.TILE, adds, cuts, role='roof', explode=(0, 0, 30))]
    if flag:
        parts.append(_pennant_part(ctx, 'Asta con bandierina', 0, 0, info['pole_seat'] + .3,
                                   max(14., .5 * H) + 6 + info['apex'] - info['pole_seat'], pd, max(14., .7 * ae)))
    return parts


@piece('decor_flag_pole', 'Asta con bandiera', 'Tetti e bandiere',
       'Asta con sfera, base a innesto e bandiera ondulata (coda di rondine, a punta o rettangolare) con stemma in rilievo.',
       height=12, options=dict(pole_diameter=3, flag_width=34, flag_shape='swallow', emblem='lion', base=True))
def _flag_pole(ctx):
    o = ctx.o
    pd = o.num('pole_diameter', 3, 1.5, 10)
    fw = o.num('flag_width', 34, 10, 200)
    Lp = ctx.H * ctx.course
    shape = o.choice('flag_shape', 'swallow', ('swallow', 'pointed', 'square'))
    p = _pennant_part(ctx, 'Asta con bandiera', 0, 0, 0, Lp, pd, fw, shape)
    sh = p['_shape']
    fh = fw * .42
    ztop = Lp - pd * .6
    extra = []
    em = o.choice('emblem', 'lion', ('lion', 'fleur', 'cross', 'chevron', 'none'))
    if em != 'none':
        # emblem follows the cloth wave: thick wavy slab intersected with the emblem prisms
        slab = wavy_slab(fw + 1, fh + 2, 2.0, min(1.6, fw * .05), 1.25, x0=0, z0=ztop - fh - 1, y_mid=0)
        cx = fw * .32
        ems = emblem_solids(em, cx, ztop - fh / 2, fh * .62, 0, 5, -1)
        e = ems[0].fuse(*ems[1:]).clean() if len(ems) > 1 else ems[0]     # one intersect, not one per element
        extra.append(e.intersect(slab))
    if o.flag('base', True):
        extra.append(revolve(polygon([(0, -8), (pd / 2 + 1.6, -8), (pd / 2 + 1.6, -1.5), (pd / 2 + 3.5, -1.5), (pd / 2 + 3.5, 0), (0, 0)])))
    if extra:
        p = mk('Asta con bandiera', D.CLOTH, [sh] + extra, role='flag', print_rot=[((1, 0, 0), 90)])
    return [p]


# ===========================================================================
# Porte e finestre
# ===========================================================================
def _arch(style, w, hs, grow=0., y0=0., k=.9):
    """(profile in XZ, apex z) for 'round' / 'pointed' openings of width w, spring hs."""
    if style == 'round':
        return round_arch(w, hs, y0, grow), round_arch_top(w, hs, grow)
    return pointed_arch(w, hs, k, y0, grow), pointed_apex(w, hs, k, grow)


def _studs(y_face, pts, d, y_dir=-1):
    """Hemispherical studs (sphere centred slightly in front of the face)."""
    return [sphere((x, y_face + y_dir * d * .12, z), d) for x, z in pts]


@piece('decor_double_door', 'Portone a due ante', 'Porte e finestre',
       'Telaio ad arco con architrave a conci da inserire nell\'apertura del corpo di guardia e due ante separate '
       'in tavole con bandelle di ferro, borchie e battenti ad anello; ante su perni.',
       options=dict(opening_width=48, opening_height=74, arch='round', frame=2.4, insert_depth=6, plank=6,
                    straps=3, studs=True, handles=True))
def _double_door(ctx):
    o = ctx.o
    Wg = o.num('opening_width', 48, 16, 400)
    Hg = o.num('opening_height', 74, 20, 600)
    style = o.choice('arch', 'round', ('round', 'pointed'))
    f = o.num('frame', 2.4, 1.2, 12)
    dep = o.num('insert_depth', 6, 3, 60)
    cl = ctx.cl
    hs_g = Hg - (Wg / 2 if style == 'round' else pointed_apex(Wg, 0, .9))
    if hs_g < 4:
        raise ValueError('Portone: apertura troppo bassa per l\'arco richiesto')
    # ---- frame --------------------------------------------------------------
    Wd = Wg - 2 * f - 2 * cl                 # clear door opening
    sill = 2.
    ring_out, apex_out = _arch(style, Wg - 2 * cl, hs_g, 0, 0)
    ring_in, apex_in = _arch(style, Wd, hs_g, 0, sill)
    adds = [xz(ring_out, 0, dep)]
    flange, _ = _arch(style, Wg, hs_g, 3.5, 0)
    adds.append(xz(flange, -1.8, EPS))
    cuts = [xz(ring_in, -3, dep + 1)]
    # keep a sill (threshold) at the bottom of the frame
    adds.append(box(-Wd / 2 - .1, -1.8, 0, Wd / 2 + .1, dep, sill))
    # voussoir joints on the flange arch + jamb joints
    if style == 'round':
        cuts += voussoir_grooves(0, hs_g, Wg / 2 - .2, Wg / 2 + 3.5 + .5, 0, 180, 11, -2.2, -1.4, .5)
    else:
        R = .9 * Wg; c = R - Wg / 2
        cuts += voussoir_grooves(-c, hs_g, R - .2, R + 4, 0, degrees(math.acos(c / (R + 3.5))), 5, -2.2, -1.4, .5)
        cuts += voussoir_grooves(c, hs_g, R - .2, R + 4, 180 - degrees(math.acos(c / (R + 3.5))), 180, 5, -2.2, -1.4, .5)
    for sg in (1, -1):
        for zz in [hs_g * k / 4 for k in range(1, 4)]:
            cuts.append(box(sg * (Wg / 2 - .3), -2.2, zz - .25, sg * (Wg / 2 + 4), -1.4, zz + .25))
    # pivot holes for the leaves (sill and arch soffit, hinge side)
    pin = 2.0
    piv_x = Wd / 2 - 2.2
    for sg in (1, -1):
        cuts.append(cyl((sg * piv_x, 2.0, sill - 3), (sg * piv_x, 2.0, sill + EPS), pin + 2 * ctx.fit('loose')))   # door pivots turn
        cuts.append(cyl((sg * piv_x, 2.0, hs_g - .5), (sg * piv_x, 2.0, hs_g + 4), pin + 2 * ctx.fit('loose')))
    frame = mk('Telaio portone', D.STONE, adds, cuts, role='door_frame', print_rot=[((1, 0, 0), -90)])
    # ---- leaves -------------------------------------------------------------
    g = .5                                   # gap to frame and between leaves
    lt = 3.2                                 # leaf thickness (y 0.4 .. 3.6)
    y0, y1 = .4, .4 + lt
    full, _ = _arch(style, Wd - 2 * g, hs_g, 0, sill + g)
    plank = o.num('plank', 6, 2, 30)
    nst = o.int('straps', 3, 0, 6)
    leaves = []
    for sg, nm in ((-1, 'Anta sinistra'), (1, 'Anta destra')):
        xa, xb = (sg * g / 2, sg * (Wd / 2 - g))
        xa, xb = sorted((xa, xb))
        body = xz(full, y0, y1).intersect(box(xa, y0 - 1, 0, xb, y1 + 1, Hg + 10))
        adds = [body]
        cuts = []
        # plank grooves (front face y = y0)
        x = -Wd / 2 + plank
        while x < Wd / 2 - 1:
            if abs(x) > 1 and xa + .8 < x < xb - .8:
                cuts.append(box(x - .3, y0 - 1, 0, x + .3, y0 + .55, Hg + 10))
            x += plank
        # iron straps with rounded ends, studs on top
        hz = hs_g + sill
        for k in range(nst):
            zz = sill + g + 4 + (hz - 10) * k / max(1, nst - 1) if nst > 1 else sill + hz / 2
            x_out = sg * (Wd / 2 - g - 1.6)
            x_in = sg * (g / 2 + 3.5)
            strap = xz(capsule((x_out, zz), (x_in, zz), 2.0), y0 - 1.0, y0 + .3)
            adds.append(strap.intersect(body.translate(V((0, -1.2, 0))).fuse(body)))
            if o.flag('studs', True):
                n = max(2, int(abs(x_out - x_in) / 5))
                pts = [(x_out + (x_in - x_out) * i / (n - 1), zz) for i in range(n)]
                adds += _studs(y0 - 1.0, pts, 1.5)
        # handle: backplate rose + ring (torus in the door plane)
        if o.flag('handles', True):
            hx = sg * (g / 2 + 4.2)
            hz2 = sill + hz * .45
            adds.append(cyl((hx, y0 + .2, hz2), (hx, y0 - 1.2, hz2), 4.6))
            adds.append(sphere((hx, y0 - 1.2, hz2), 2.2))
            ring = torus(3.0, .75, (hx, y0 - 1.0, hz2 - 3.0), (0, 1, 0))
            adds.append(ring)
        # pivot pins (top and bottom, hinge side)
        px = sg * piv_x
        adds.append(cyl((px, 2.0, sill + g + .5), (px, 2.0, sill - 2.6), pin))
        ztop = hs_g - .4 + (0 if style == 'round' else 0)
        adds.append(cyl((px, 2.0, ztop - 3), (px, 2.0, hs_g + 3.6), pin))
        leaves.append(mk(nm, D.WOOD, adds, cuts, role='door_leaf', explode=(sg * 20, -20, 0), print_rot=[((1, 0, 0), 90)]))
    ctx.note(f'Telaio per apertura {Wg:.1f} × {Hg:.1f} mm (gioco {cl} mm); luce di passaggio {Wd:.1f} mm. '
             'Ante su perni Ø 2 mm: inserire il perno inferiore nella soglia, poi il superiore nel foro dell\'arco flettendo appena l\'anta.')
    if Wd < SYRIAN_MIN_BORE:
        ctx.note(f'Per l\'habitat la luce di {Wd:.0f} mm è sotto i 50 mm consigliati per il criceto dorato: usare il portone come decorazione chiusa o allargare l\'apertura.')
    return [frame] + leaves


@piece('decor_portcullis', 'Saracinesca', 'Porte e finestre',
       'Grata a barre squadrate con traverse arretrate, punte a piramide e montanti di guida per le scanalature del corpo di guardia; '
       'sommità rettangolare o ad arco.',
       options=dict(opening_width=44, opening_height=56, bar=2.4, gap=5, guide=2.5, shape='rect', spikes=True))
def _portcullis(ctx):
    o = ctx.o
    Wo = o.num('opening_width', 44, 12, 400)
    Ho = o.num('opening_height', 56, 12, 600)
    bar = o.num('bar', 2.4, 1.2, 8)
    gap = o.num('gap', 5, 1.5, 40)
    guide = o.num('guide', 2.5, 0, 10)
    ctx.gap(gap, 'Saracinesca')
    shape = o.choice('shape', 'rect', ('rect', 'arch'))
    W = Wo + 2 * guide
    n = max(2, int(math.floor((W - bar) / (bar + gap))) + 1)
    pitch = (W - bar) / (n - 1)
    real_gap = pitch - bar
    ctx.gap(real_gap, 'Saracinesca')
    adds, cuts = [], []
    tip = 4.0 if o.flag('spikes', True) else 0.
    z0 = tip
    ht = Ho + guide
    # vertical bars (front layer y in [-bar, 0])
    for i in range(n):
        x = -W / 2 + bar / 2 + i * pitch
        adds.append(xy(rounded_rect(x - bar / 2, -bar, x + bar / 2, 0, .35), z0, ht))
        if tip:
            s = bar / 2
            adds.append(loft_polys([[(x - s, -bar, z0 + EPS), (x + s, -bar, z0 + EPS), (x + s, 0, z0 + EPS), (x - s, 0, z0 + EPS)],
                                    [(x - .15, -bar / 2 - .15, 0), (x + .15, -bar / 2 - .15, 0), (x + .15, -bar / 2 + .15, 0), (x - .15, -bar / 2 + .15, 0)]]))
    # horizontal bars (rear layer, overlapping half a bar so it is one solid)
    hb = bar * .85
    m = max(2, int(math.floor((ht - z0 - hb) / (hb + gap))) + 1)
    hp = (ht - z0 - 4 - hb) / (m - 1)
    for j in range(m):
        z = z0 + 2 + j * hp
        adds.append(yz(rounded_rect(-bar * .45, z, bar * .45, z + hb, .3), -W / 2, W / 2))
    ctx.gap(hp - hb, 'Saracinesca (traverse)')
    shape_solid = None
    if shape == 'arch':
        prof, apex = _arch('round', W, ht - W / 2, 0, -1)
        shape_solid = xz(prof, -10, 10)
    p = mk('Saracinesca', D.IRON, adds, role='portcullis', print_rot=[((1, 0, 0), 90)])
    if shape_solid is not None:
        p['_shape'] = p['_shape'].intersect(shape_solid).Solids()[0]
    ctx.note(f'{n} barre, luce fra le barre {real_gap:.1f} mm, traverse ogni {hp:.1f} mm; larghezza con guide {W:.1f} mm '
             f'(scanalature del corpo di guardia: {bar + 2 * ctx.fit("sliding"):.1f} mm di spessore).')
    return [p]


@piece('decor_gothic_window', 'Bifora gotica', 'Porte e finestre',
       'Finestra ad arco acuto con doppia ghiera, colonnina centrale con due lancette e oculo; inserto separato a grata '
       'a rombi (stampabile traslucido) e cassonetto posteriore con sede LED per la luce interna.',
       width=18, height=6, options=dict(mullion=True, frame=3, depth=4, lattice=2.6, bar=.8, light_box=True))
def _gothic_window(ctx):
    o = ctx.o
    w = ctx.W
    hs = ctx.H * ctx.course
    fr = o.num('frame', 3, 1.5, 15)
    dep = o.num('depth', 4, 2.5, 30)
    k = .9
    apex = pointed_apex(w, hs, k)
    outer, _ = _arch('pointed', w, hs, fr, 0, k)
    order2, _ = _arch('pointed', w, hs, fr * .45, 0, k)
    opening, _ = _arch('pointed', w, hs, 0, 0, k)
    adds = [xz(outer, -1.2, dep)]
    cuts = [xz(order2, -2, -.4)]                        # recessed second order
    rebate = 1.6
    reb, _ = _arch('pointed', w, hs, 1.2, 0, k)
    cuts.append(xz(reb, dep - rebate, dep + 1))         # back rebate for the lattice insert
    if o.flag('mullion', True) and w >= 10:
        m = max(1.4, w * .1)
        lw = (w - m) / 2
        for sg in (-1, 1):
            lp, la = _arch('pointed', lw, hs, 0, 0, k)
            cuts.append(mv(xz(lp, -3, dep + 1), (sg * (lw + m) / 2, 0, 0)))
        la = pointed_apex(lw, hs, k)
        rc = (apex - la) * .42
        zc = (apex + la) / 2 - rc * .1
        cuts.append(cyl((0, -3, zc), (0, dep + 1, zc), 2 * min(rc, w * .22)))
        # colonnette capital on the mullion
        adds.append(xz(rounded_rect(-m / 2 - .5, hs - 1.2, m / 2 + .5, hs, .3), -1.1, dep - rebate))
    else:
        cuts.append(xz(opening, -3, dep + 1))
    # sill
    adds.append(xz(rounded_rect(-w / 2 - fr - 1, -1.2, w / 2 + fr + 1, 0, .4), -2.6, dep))
    frame = mk('Bifora gotica', D.STONE, adds, cuts, role='window', print_rot=[((1, 0, 0), -90)])
    # ---- lattice insert -----------------------------------------------------
    ip, _ = _arch('pointed', w, hs, 1.2 - ctx.cl, 0, k)
    it = rebate - .2
    yi0, yi1 = dep - rebate + .1, dep - rebate + .1 + it
    plate = xz(ip, yi0, yi1)
    lat = o.num('lattice', 2.6, 1.2, 12)
    bw = o.num('bar', .8, .5, 3)
    holes = []
    s = lat / sqrt(2) - bw / sqrt(2)
    z = 0.
    rows = int((apex + lat) / (lat / 2)) + 2
    for j in range(rows):
        zz = j * lat / 2
        off = (lat / 2) if j % 2 else 0.
        x = -w / 2 - lat + off
        while x < w / 2 + lat:
            holes.append(xz(polygon([(x, zz - s), (x + s, zz), (x, zz + s), (x - s, zz)]), yi0 - 1, yi1 + 1))
            x += lat
    inner, _ = _arch('pointed', w, hs, -.4, .4, k)
    clip = xz(inner, yi0 - 1, yi1 + 1)
    insert = mk('Grata a rombi', D.CLEAR, [plate], [D.compound(holes).intersect(clip)], role='window_insert',
                explode=(0, 12, 0), print_rot=[((1, 0, 0), -90)])
    parts = [frame, insert]
    if o.flag('light_box', True):
        parts.append(_light_box(ctx, 'Cassonetto luce', w + 2.4 + 2 * ctx.cl, hs, apex + 1.2, dep, k, 'pointed'))
    return parts


def _light_box(ctx, name, w, hs, apex, y0, k, style):
    """Hood behind a window: arch-shaped shell with a rear LED seat and wire exit."""
    t = 1.4
    depth = max(8., ctx.sv.led_diameter * 1.6)
    led = ctx.sv.led_diameter + 2 * ctx.cl
    outer, _ = _arch(style, w, hs - 1.2, t, -1.2, k) if style == 'pointed' else _arch(style, w, hs - 1.2, t, -1.2)
    inner, _ = _arch(style, w, hs - 1.2, 0, -1.2 + t, k) if style == 'pointed' else _arch(style, w, hs - 1.2, 0, -1.2 + t)
    y1 = y0 + .2
    adds = [xz(outer, y1, y1 + depth + t)]
    cuts = [xz(inner, y1 - 1, y1 + depth)]
    zc = (apex - 1.2) * .45
    cuts.append(cyl((0, y1 + depth - 1, zc), (0, y1 + depth + t + 1, zc), led))
    adds.append(cyl((0, y1 + depth + t - .1, zc), (0, y1 + depth + t + 3, zc), led + 2.4))
    cuts.append(cyl((0, y1 + depth - 1, zc), (0, y1 + depth + t + 4, zc), led))
    ctx.note(f'{name}: sede LED Ø {led:.2f} mm (LED {ctx.sv.led_diameter:g} mm + gioco), luce diffusa attraverso l\'inserto.')
    return mk(name, D.STONE_DARK, adds, cuts, role='light_box', explode=(0, 25, 0), print_rot=[((1, 0, 0), 90)])


@piece('decor_rose_window', 'Rosone', 'Porte e finestre',
       'Rosone circolare con cornice modanata, mozzo, petali e quadrilobi traforati; diffusore posteriore separato.',
       radius=16, options=dict(petals=8, depth=4, diffuser=True))
def _rose_window(ctx):
    o = ctx.o
    R = ctx.R
    n = o.int('petals', 8, 5, 16)
    dep = o.num('depth', 4, 2, 30)
    zc = R + 2
    rim = max(2.2, R * .14)
    # body: revolved moulded rim (axis along Y) + flat tracery disc
    prof = Outline((0, -1.2)).line(R + 1.2, -1.2).arc_to(R + 1.2 + 1.2, 0, (R + 1.2, 0), cw=False) if False else None
    prof = polygon([(0, -1.0), (R - rim, -1.0), (R - rim, -1.8), (R, -1.8), (R + 1.4, -1.0), (R + 1.4, dep), (0, dep)])
    body = revolve(prof, center=(0, 0, zc), axis=(0, 1, 0), x_dir=(1, 0, 0))
    adds = [body, torus(R - rim * .5, rim * .32, (0, -1.8, zc), (0, 1, 0))]
    cuts = []
    ri = R - rim
    hub = ri * .2
    rp = ri * .52
    pr = min(rp * sin(pi / n) * .86, (ri - rp) * .9)
    cuts.append(cyl((0, -3, zc), (0, dep + 1, zc), 2 * hub * .6))
    for i in range(n):
        a = 2 * pi * i / n
        # petal: capsule from inner ring to outer ring along the radius
        p0 = (hub + pr * .9, 0); p1 = (ri - pr * .95, 0)
        pet = xz(capsule((p0[0], 0), (p1[0], 0), pr * .78), -3, dep + 1)
        cuts.append(rot(mv(pet, (0, 0, zc)), (0, 1, 0), -degrees(a), (0, 0, zc)))
        b = a + pi / n
        rq = ri * .86
        cuts.append(cyl((rq * cos(b), -3, zc + rq * sin(b)), (rq * cos(b), dep + 1, zc + rq * sin(b)), 2 * min(ri - rq - .9, pr * .5)))
    cuts.append(cyl((0, dep - 1.2, zc), (0, dep + 1, zc), 2 * (ri + .6)))   # rebate for the diffuser
    # stone joints on the rim
    cuts += [rot(box(-.25, -2.4, zc + R - rim - .2, .25, -1.2, zc + R + 2), (0, 1, 0), 360 * i / (2 * n), (0, 0, zc)) for i in range(2 * n)]
    parts = [mk('Rosone', D.STONE, adds, cuts, role='window', print_rot=[((1, 0, 0), -90)])]
    if o.flag('diffuser', True):
        parts.append(mk('Diffusore rosone', D.CLEAR, [cyl((0, dep - 1.1, zc), (0, dep, zc), 2 * (ri + .6 - ctx.cl))],
                        role='window_insert', explode=(0, 10, 0), print_rot=[((1, 0, 0), -90)]))
    return parts


@piece('decor_arrow_slit_insert', 'Feritoia a croce', 'Porte e finestre',
       'Tassello da inserire in una feritoia del muro: balestriera a croce con occhielli, strombatura posteriore '
       'e sede LED opzionale per il bagliore notturno.',
       width=9, height=5, options=dict(depth=8, slit=2.2, flange=1.5, led=True))
def _arrow_slit(ctx):
    o = ctx.o
    W = ctx.W
    Hs = ctx.H * ctx.course
    dep = o.num('depth', 8, 3, 60)
    sw = o.num('slit', 2.2, .8, 10)
    fl = o.num('flange', 1.5, 0, 6)
    cl = ctx.cl
    w, h = W - 2 * cl, Hs - 2 * cl
    adds = [xz(rounded_rect(-w / 2, 0, w / 2, h, .6), 0, dep)]
    if fl:
        adds.append(xz(rounded_rect(-w / 2 - fl, -fl, w / 2 + fl, h + fl, .8), -1.2, EPS))
    cuts = []
    zt, zb = h - max(2.5, sw * 1.2), max(2.5, sw * 1.2)
    cuts.append(xz(capsule((0, zb), (0, zt), sw / 2), -2, dep * .45))
    zx = zb + (zt - zb) * .62
    cuts.append(xz(capsule((-w * .28, zx), (w * .28, zx), sw / 2), -2, dep * .45))
    for zz in (zb, zt):
        cuts.append(cyl((0, -2, zz), (0, dep * .45, zz), sw * 2.0))
    # embrasure: ruled splay widening toward the back
    yb = dep * .45 - .01
    s0 = [(-w * .3, yb, zb - sw), (w * .3, yb, zb - sw), (w * .3, yb, zt + sw), (-w * .3, yb, zt + sw)]
    s1 = [(-w / 2 + 1, dep + .01, 1), (w / 2 - 1, dep + .01, 1), (w / 2 - 1, dep + .01, h - 1), (-w / 2 + 1, dep + .01, h - 1)]
    cuts.append(loft_polys([s0, s1]))
    parts = [mk('Feritoia a croce', D.STONE, adds, cuts, role='window', print_rot=[((1, 0, 0), -90)])]
    if o.flag('led', True):
        led = ctx.sv.led_diameter + 2 * cl
        cw, ch = w + 2.8, h + 2.8
        cap = [xz(rounded_rect(-cw / 2, -1.4, cw / 2, ch - 1.4, 1), dep + .2, dep + 1.8)]
        ring = [cyl((0, dep + 1.7, h / 2), (0, dep + 5.5, h / 2), led + 2.4)]
        cuts2 = [cyl((0, dep, h / 2), (0, dep + 6, h / 2), led)]
        parts.append(mk('Tappo LED feritoia', D.STONE_DARK, cap + ring, cuts2, role='light_box', explode=(0, 15, 0)))
        ctx.note(f'Tappo posteriore con sede LED Ø {led:.2f} mm.')
    ctx.note(f'Tassello {w:.1f} × {h:.1f} mm per feritoia {W:g} × {Hs:g} mm (gioco {cl} mm per lato).')
    return parts


# ===========================================================================
# Luci
# ===========================================================================
def _port(part, kind, diameter, center, axis, depth=0., **extra):
    """Declare a functional seat (LED, wire, tube) in assembly coordinates (tests / UI)."""
    part['decor_ports'].append(dict(kind=kind, diameter=float(diameter), center=[float(c) for c in center],
                                    axis=[float(a) for a in axis], depth=float(depth), **extra))
    return part


def _quarter_torus(c, R, r, start_dir, axis, angle=90.):
    """Torus segment of tube radius r, bend radius R, centred at c, starting at c + R*start_dir."""
    return revolve(circle(r, R, 0), angle, c, axis, start_dir)


def _hexagon(a, z, n=6, rot0=0.):
    return [(a * cos(rot0 + 2 * pi * k / n), a * sin(rot0 + 2 * pi * k / n), z) for k in range(n)]


@piece('decor_lantern', 'Lanterna a muro', 'Luci',
       'Lanterna esagonale con staffa a voluta, tetto a piramide e pinnacolo, gabbia con montanti e vetri '
       'separati (traslucidi). Sede per LED da 5 mm nel tetto, rivolto verso il basso, e canale cavi dentro la staffa fino al muro.',
       options=dict(size=26, reach=0, wire=2.0, glass=True, sides=6))
def _lantern(ctx):
    o = ctx.o
    Hl = o.num('size', 26, 14, 120)
    n = o.int('sides', 6, 4, 8)
    led_d = ctx.sv.led_diameter
    led = led_d + 2 * ctx.cl
    wire = o.num('wire', 2.0, 1.2, 4)
    arm_d = max(wire + 2.4, Hl * .16)
    a = max(Hl * .3, led_d / 2 + 3.2)                 # cage circumradius
    reach = o.num('reach', 0, 0, 200) or a + arm_d + 3
    yc = -reach                                       # lantern axis
    rot0 = pi / n
    # heights (z = 0 at the cage bottom)
    zb = 0.; base_t = max(1.6, Hl * .07)
    zt = Hl * .62                                     # cage top
    ring_t = 1.6
    z_eave = zt + ring_t
    Hr = Hl * .26
    z_apex = z_eave + Hr
    ball = arm_d * 1.25
    z_arm = z_apex + ball * .5 + arm_d * .2
    Rb = min(reach * .45, Hl * .25, (z_arm - (zt + led_d * 1.1)) * .8)
    # ---- part 1: bracket + roof ---------------------------------------------
    adds, cuts = [], []
    plate_h = Hl * .55
    adds.append(xz(rounded_rect(-arm_d * 1.25, z_arm - plate_h * .6, arm_d * 1.25, z_arm + plate_h * .4, arm_d * .5), -1.8, 0))
    adds.append(cyl((0, 0, z_arm), (0, -2.6, z_arm), arm_d * 1.5))
    adds.append(torus(arm_d * .75, .5, (0, -2.6, z_arm), (0, 1, 0)))
    arm_pts = [(0, -1.5, z_arm), (0, yc, z_arm), (0, yc, min(z_apex - .5, z_arm - Rb - .5))]
    adds.append(D.rod(arm_pts, arm_d, Rb))
    # scroll brace under the arm: quarter torus from the plate to the arm (decorative curl)
    rs = min(Rb, (reach - Rb) * .8)
    if rs > arm_d:
        adds.append(_quarter_torus((0, -1.2 - rs, z_arm - rs * .15 - rs + rs), rs, arm_d * .28, (0, 1, 0), (1, 0, 0), 90).translate(V((0, 0, -rs))))
    # roof: eave slab + ruled pyramid + finial ball
    ae = a + 1.8
    adds.append(loft_polys([[(x, y + yc, z_eave) for x, y, _ in _hexagon(ae, 0, n, rot0)],
                            [(x, y + yc, z_eave + .9) for x, y, _ in _hexagon(ae, 0, n, rot0)]]))
    adds.append(loft_polys([[(x, y + yc, z_eave + .9 - EPS) for x, y, _ in _hexagon(ae * .96, 0, n, rot0)],
                            [(x, y + yc, z_apex) for x, y, _ in _hexagon(arm_d * .45, 0, n, rot0)]]))
    adds.append(sphere((0, yc, z_apex + ball * .15), ball))
    # boss under the roof: the cage top ring slips over it
    boss_d = led + 3.0
    adds.append(cyl((0, yc, z_eave + EPS), (0, yc, zt - 1.4), boss_d))
    # LED seat (dome down) and wire channel up through finial, arm, to the wall
    seat_top = zt - 1.4 + led_d * 1.1
    cuts.append(cyl((0, yc, zt - 1.4 - 1), (0, yc, seat_top), led))
    cuts.append(D.rod([(0, 1, z_arm), (0, yc, z_arm), (0, yc, seat_top - .1)], wire, Rb))
    br = mk('Staffa e tetto lanterna', D.IRON, adds, cuts, role='lantern_bracket')
    _port(br, 'led', led, (0, yc, zt - 1.4), (0, 0, 1), seat_top - (zt - 1.4), led=led_d)
    _port(br, 'wire', wire, (0, 0, z_arm), (0, -1, 0), reach)
    # ---- part 2: cage ---------------------------------------------------------
    post = max(1.2, Hl * .055)
    adds, cuts = [], []
    hexa = lambda r, z: [(x, y + yc, z) for x, y, _ in _hexagon(r, z, n, rot0)]
    adds.append(loft_polys([hexa(a + .9, zb), hexa(a + .9, zb + base_t)]))
    adds.append(loft_polys([hexa(a * .7, zb - Hl * .12), hexa(a + .9, zb + EPS)]))
    adds.append(sphere((0, yc, zb - Hl * .12 - ball * .2), ball * .8))
    adds.append(loft_polys([hexa(a + .9, zt), hexa(a + .9, zt + ring_t - .2)]))
    for k in range(n):
        ang = rot0 + 2 * pi * k / n
        px, py = a * cos(ang), a * sin(ang) + yc
        adds.append(cyl((px, py, zb + base_t - EPS), (px, py, zt + EPS), post))
    # cross muntins on every face (in front of the glass)
    for k in range(n):
        a0 = rot0 + 2 * pi * k / n; a1 = rot0 + 2 * pi * (k + 1) / n
        p0 = (a * cos(a0), a * sin(a0) + yc); p1 = (a * cos(a1), a * sin(a1) + yc)
        zm = (zb + base_t + zt) / 2
        adds.append(cyl((p0[0], p0[1], zm), (p1[0], p1[1], zm), post * .55))
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        adds.append(cyl((mx, my, zb + base_t - EPS), (mx, my, zt + EPS), post * .55))
    cuts.append(cyl((0, yc, zt - 1), (0, yc, zt + ring_t + 1), boss_d + 2 * ctx.cl))
    glass_r = a - post / 2 - .35
    cuts.append(loft_polys([hexa(glass_r + .2 / cos(pi / n) + ctx.cl, zb + base_t - .8), hexa(glass_r + .2 / cos(pi / n) + ctx.cl, zb + base_t + EPS)]))
    cage = mk('Gabbia lanterna', D.IRON, adds, cuts, role='lantern_cage', explode=(0, 0, -20))
    parts = [br, cage]
    if o.flag('glass', True):
        gt = .8
        outer = loft_polys([hexa(glass_r + .2 / cos(pi / n), zb + base_t - .7), hexa(glass_r + .2 / cos(pi / n), zt - .3)])
        inner = loft_polys([hexa(glass_r + .2 / cos(pi / n) - gt / cos(pi / n), zb + base_t - .8), hexa(glass_r + .2 / cos(pi / n) - gt / cos(pi / n), zt)])
        parts.append(mk('Vetri lanterna', D.WARM, [outer], [inner], role='lantern_glass', explode=(0, 0, -40)))
    ctx.note(f'LED {led_d:g} mm nella sede Ø {led:.2f} mm sotto il tetto (cupola verso il basso); canale cavi Ø {wire:g} mm '
             f'dal foro sul retro della piastra al LED. Gabbia a innesto sul mozzo Ø {boss_d:.1f} mm.')
    return parts


@piece('decor_torch_sconce', 'Torcia a muro', 'Luci',
       'Portatorcia con piastra a scudo, braccio curvo, coppa con anelli e fiamma separata stampabile traslucida; '
       'LED da 5 mm nella coppa e canale cavi nel braccio.',
       options=dict(size=30, wire=2.0, flame=True))
def _torch(ctx):
    o = ctx.o
    S = o.num('size', 30, 16, 120)
    led_d = ctx.sv.led_diameter
    led = led_d + 2 * ctx.cl
    wire = o.num('wire', 2.0, 1.2, 4)
    arm_d = max(wire + 2.4, S * .13)
    Rb = S * .28
    s0 = S * .12
    z0 = S * .3
    adds, cuts = [], []
    adds.append(xz(heater(S * .38, S * .6, .4), -1.8, 0).translate(V((0, 0, z0 - S * .3))))
    xt, zt0 = -s0 - Rb, z0 + Rb
    cup_h = S * .22
    cup_r = max(led / 2 + 2.2, S * .14)
    zc = zt0 + S * .05
    adds.append(D.rod([(0, -1.5, z0), (0, xt, z0), (0, xt, zc + .3)], arm_d, Rb))
    prof = Outline((0, zc)).line(arm_d * .55, zc).line(cup_r, zc + cup_h * .8).line(cup_r + .8, zc + cup_h * .8).line(cup_r + .8, zc + cup_h).line(0, zc + cup_h).profile()
    adds.append(revolve(prof, center=(0, xt, 0)))
    for zz in (zc + cup_h * .35, zc + cup_h * .6):
        rr = arm_d * .55 + (cup_r - arm_d * .55) * (zz - zc) / (cup_h * .8)
        adds.append(torus(rr, .45, (0, xt, zz)))
    seat_bot = zc + cup_h - led_d * .9
    cuts.append(cyl((0, xt, seat_bot), (0, xt, zc + cup_h + 1), led))
    cuts.append(cyl((0, xt, zc + cup_h - 1.2), (0, xt, zc + cup_h + 1), 2 * cup_r - 1.0))
    cuts.append(D.rod([(0, 1, z0), (0, xt, z0), (0, xt, seat_bot + .1)], wire, Rb))
    p = mk('Portatorcia', D.IRON, adds, cuts, role='torch')
    _port(p, 'led', led, (0, xt, seat_bot), (0, 0, 1), zc + cup_h - seat_bot, led=led_d)
    _port(p, 'wire', wire, (0, 0, z0), (0, -1, 0), s0 + Rb)
    parts = [p]
    if o.flag('flame', True):
        fr = cup_r - .5 - ctx.cl
        fh = S * .42
        zf = zc + cup_h - 1.2
        # teardrop: tangent arcs from the rim to the tip
        Rf = (fh ** 2 + fr ** 2) / (2 * fr) * .9
        fl = Outline((0, zf)).line(fr, zf).line(fr, zf + fh * .18)
        cx = fr - Rf
        zt = zf + fh * .18 + sqrt(max(Rf * Rf - cx * cx, 0))
        fl.arc_to(0, zt, (cx, zf + fh * .18))
        fl.line(0, zf)
        flame = revolve(fl.profile(), center=(0, xt, 0))
        inner = cyl((0, xt, zf - 1), (0, xt, zf + led_d * .9 + 1.2), led + .6)
        f = mk('Fiamma', D.WARM, [flame, cyl((0, xt, zf - 1.1), (0, xt, zf + EPS), 2 * cup_r - 1.0 - 2 * ctx.cl)], [inner],
               role='flame', explode=(0, 0, 18))
        parts.append(f)
    ctx.note(f'LED {led_d:g} mm in sede Ø {led:.2f} mm, cupola dentro la fiamma; canale cavi Ø {wire:g} mm dal retro della piastra.')
    return parts


@piece('decor_light_column', 'Colonna luminosa (tubo trasparente)', 'Luci',
       'Sezione di torre trasparente: anelli di base e sommità in pietra con gola per un tubo acrilico, anima centrale '
       'con canale elicoidale per striscia LED o filo di microled, foro passacavi assiale e uscita radiale.',
       radius=26, options=dict(tube_wall=3, tube_height=90, groove_depth=4, strip_width=5.4, strip_depth=1.6,
                               pitch=22, core_diameter=16, stack=True))
def _light_column(ctx):
    o = ctx.o
    od = 2 * ctx.R
    tw = o.num('tube_wall', 3, 1, 10)
    Ht = o.num('tube_height', 90, 20, 600)
    gd = o.num('groove_depth', 4, 2, 15)
    sw = o.num('strip_width', 5.4, 1.5, 14)
    sd = o.num('strip_depth', 1.6, .6, 4)
    pitch = o.num('pitch', 22, sw + 3, 200)
    dc = o.num('core_diameter', 16, 8, od - 2 * tw - 6)
    cl = ctx.cl
    ring_h = gd + 4.
    rout = od / 2 + 5
    g_in, g_out = od / 2 - tw - cl, od / 2 + cl
    sock = 4.
    parts = []
    for top, name in ((False, 'Anello base'), (True, 'Anello sommità')):
        # moulded ring profile (r, z) with z = 0 at the outer face, growing toward the tube
        prof = Outline((0, 0)).line(rout, 0).line(rout, ring_h * .35).line(rout - .8, ring_h * .5).line(rout - .8, ring_h * .75)
        prof.line(rout - 1.6, ring_h).line(0, ring_h)
        ring = revolve(prof.profile())
        cuts = [revolve(polygon([(g_in, ring_h - gd), (g_out, ring_h - gd), (g_out, ring_h + 1), (g_in, ring_h + 1)])),
                cyl((0, 0, ring_h - sock), (0, 0, ring_h + 1), dc + 2 * cl),
                cyl((0, 0, -1), (0, 0, ring_h + 1), 3.2)]
        # stone block joints on the ring side
        for k in range(16):
            cuts.append(rot(box(rout - .5, -.25, -1, rout + 1, .25, ring_h * .35), (0, 0, 1), 360 * k / 16 + (11.25 if top else 0)))
        adds = [ring]
        if not top:
            cuts.append(box(-1.6, 0, -.1, 1.6, rout + 1, 2.2))       # radial cable exit under the base
        if top and o.flag('stack', True):
            adds.append(revolve(polygon([(g_in + 1.6, -4), (g_in + 3.2, -4), (g_in + 3.2, EPS), (g_in + 1.6, EPS)])))
        sh = adds
        part = mk(name, D.STONE, sh, cuts, role='column_ring', explode=(0, 0, 30 if top else -30))
        if top:
            part['_shape'] = rot(part['_shape'], (1, 0, 0), 180).translate(V((0, 0, 2 * ring_h + Ht - 2 * gd)))
        parts.append(part)
    z_in0 = ring_h - gd                     # tube bottom
    # core with helical strip channel
    zc0 = ring_h - sock + cl
    Lc = Ht - 2 * gd + 2 * sock - 2 * cl
    core = cyl((0, 0, zc0), (0, 0, zc0 + Lc), dc)
    import cadquery as cq
    hel_h = Lc - 2 * sock - 2
    helix = cq.Wire.makeHelix(pitch, hel_h, dc / 2, center=V((0, 0, zc0 + sock + 1)))
    e0 = helix.Edges()[0]
    p0 = e0.startPoint(); t0 = e0.tangentAt(0)
    pl = cq.Plane(origin=p0, xDir=V((1, 0, 0)), normal=t0)
    prof = rounded_rect(-sd, -sw / 2, sd, sw / 2, .4).wire(pl)
    groove = cq.Solid.sweep(prof, [], helix, makeSolid=True, isFrenet=True)
    cuts = [groove, cyl((0, 0, zc0 - 1), (0, 0, zc0 + Lc + 1), 3.2)]
    for zz in (zc0 + sock + 1, zc0 + sock + 1 + hel_h):
        cuts.append(cyl((0, 0, zz), (dc / 2 + 1, 0, zz), 2.4))
    parts.append(mk('Anima con spirale LED', D.STONE_DARK, [core], cuts, role='column_core', explode=(60, 0, 0)))
    if o.flag('show_tube', False):
        parts.append(mk('Tubo acrilico (riferimento)', D.CLEAR, [cyl((0, 0, z_in0), (0, 0, z_in0 + Ht), od)], [cyl((0, 0, z_in0 - 1), (0, 0, z_in0 + Ht + 1), od - 2 * tw)], role='reference'))
    _port(parts[0], 'tube_groove', od, (0, 0, ring_h - gd), (0, 0, 1), gd, inner=od - 2 * tw, width=g_out - g_in)
    ctx.note(f'Tubo acrilico Ø est. {od:g} × parete {tw:g} × altezza {Ht:g} mm nelle gole (larghezza {g_out - g_in:.2f} mm, profondità {gd:g} mm). '
             f'Canale elicoidale {sw:g} × {sd:g} mm, passo {pitch:g} mm sull\'anima Ø {dc:g} mm; cavo di ritorno nel foro assiale Ø 3,2 mm.')
    if ctx.habitat or o.flag('habitat', False):
        ctx.note('Nell\'habitat: l\'anima e la striscia LED devono restare fuori dalla portata (tubo chiuso), nessun cavo accessibile.')
    return parts


# ===========================================================================
# Araldica
# ===========================================================================
EMBLEMS = ('lion', 'fleur', 'cross', 'chevron', 'none')


@piece('decor_shield', 'Scudo araldico', 'Araldica',
       'Scudo a mandorla (heater) bombato con bordo rilevato, campo ribassato e stemma in rilievo che segue la bombatura '
       '(leone rampante stilizzato, giglio, croce o scaglione); asola a buco di serratura sul retro.',
       width=34, options=dict(emblem='lion', border=2.4, relief=1.0, keyhole=True))
def _shield(ctx):
    o = ctx.o
    W = ctx.W
    H = W * o.num('ratio', 1.2, .9, 1.6)
    b = o.num('border', 2.4, .8, W * .2)
    rel = o.num('relief', 1.0, .4, 4)
    em = o.choice('emblem', 'lion', EMBLEMS)
    T = max(4.5, W * .13)
    Rc = W * 1.6
    ay = -T + Rc                                       # dome axis (vertical, behind the shield)
    dome = lambda r: cyl((0, ay, -5), (0, ay, H + 5), 2 * r)
    blank = xz(heater(W, H), 0, -T - 3).intersect(dome(Rc))
    rec = .9
    field = xz(heater(W, H, b=b), 1, -T - 4).cut(dome(Rc - rec))
    adds = [blank.cut(field)]
    cuts = []
    # thin inner bead along the border
    bead = xz(heater(W, H, b=b - .45), 0, -T - 4).cut(xz(heater(W, H, b=b), 2, -T - 5)).intersect(dome(Rc - rec + .45))
    adds.append(bead)
    if em != 'none':
        cz = H * .55
        size = (W - 2 * b) * (.72 if em in ('lion', 'fleur') else .9)
        ems = emblem_solids(em, 0, cz, size, -T + 2, T + 2, -1)
        e = ems[0].fuse(*ems[1:]).clean() if len(ems) > 1 else ems[0]
        adds.append(e.intersect(dome(Rc - rec + rel).intersect(xz(heater(W, H, b=b + .6), 2, -T - 6))))
    if o.flag('keyhole', True):
        zk = H * .72
        cuts.append(cyl((0, .1, zk), (0, -2.8, zk), 4.6))
        cuts.append(xz(capsule((0, zk), (0, zk + 4.5), 1.1), .1, -1.4))
        cuts.append(xz(capsule((0, zk), (0, zk + 4.5), 2.3), -1.3, -2.8))
    p = mk('Scudo araldico', D.CLOTH, adds, cuts, role='shield', print_rot=[((1, 0, 0), 90)])
    ctx.note(f'Scudo {W:g} × {H:.1f} mm, spessore al centro {T:.1f} mm; asola per chiodino/vite con testa Ø ≤ 4 mm.')
    return [p]


def _banner_outline(W, z_top, z_bot, end):
    tail = W * .45
    if end == 'swallow':
        return [(-W / 2, z_bot), (0, z_bot + tail), (W / 2, z_bot), (W / 2, z_top), (-W / 2, z_top)]
    if end == 'pointed':
        return [(-W / 2, z_bot + tail), (0, z_bot), (W / 2, z_bot + tail), (W / 2, z_top), (-W / 2, z_top)]
    return [(-W / 2, z_bot), (W / 2, z_bot), (W / 2, z_top), (-W / 2, z_top)]


def _hook_dims(ctx, rod_d, y_axis):
    """Hook sizes scaled with the rod: wire radius t, eye radius, arm bend radius and arm drop.
    The bend radius stays > wire radius (valid sweep) and fits the wall standoff |y_axis| - 1.5."""
    eye = rod_d / 2 + ctx.fit('loose')             # the rod turns in the hook eye
    t = max(1.0, rod_d * .35)
    reach = abs(y_axis) - 1.5                       # straight run from the wall plate to the bend
    bend = min(max(t * 1.6, t + .6), 3. + rod_d * .25, reach - .2)
    if bend < t + .3:
        raise ValueError(f'Gancio: distanza dal muro {abs(y_axis):.1f} mm troppo piccola per asta Ø {rod_d:g} mm '
                         f'(serve ≥ {1.5 + t + .5:.1f} mm)')
    drop = eye + t + bend + 1.5                     # arm height below the rod axis: room for the bend
    return eye, t, bend, drop


def _hook_side_gap(ctx, rod_d):
    """Distance from a sleeve / cloth edge to the hook axis (clears the hook wire)."""
    return max(3.5, max(1.0, rod_d * .35) + 1.5)


def _rod_hooks(ctx, rod_d, xs, z, y_axis, name='Gancio'):
    """Open wall hooks (C-shaped tori, opening upward) the rod drops into; all sizes follow rod_d."""
    parts = []
    eye, t, bend, drop = _hook_dims(ctx, rod_d, y_axis)
    za = z - drop                                   # height of the horizontal arm
    hw = max(3.2, 1.3 * t + .8)                     # wall plate half width
    for i, x in enumerate(xs):
        # (the arm's straight run is part of the swept rod: no coincident extra cylinder)
        adds = [xz(rounded_rect(x - hw, za - max(3.5, 1.4 * t), x + hw, z + 2.5, 1.6), -1.6, 0)]
        # arm rising to the hook: J-shaped exact bend
        hook = revolve(circle(t, eye + t, 0), 250, (x, y_axis, z), (1, 0, 0), (0, 0, -1))
        hook = rot(hook, (1, 0, 0), -55, (x, y_axis, z))
        # the arm ends at the hook tube's centre with a 3 % thinner wire: its end disc lies strictly
        # inside the torus tube (an equal-radius disc there is tangent to it and the fuse can fail)
        adds.append(D.rod([(x, -1.5, za), (x, y_axis, za), (x, y_axis, z - eye - t)], 2 * t * .97, bend))
        adds.append(hook)
        adds.append(sphere((x, -1.6, za), 2.4 * t))
        p = mk(f'{name} {i + 1}', D.IRON, adds, [cyl((x, .1, z - 1), (x, -3, z - 1), 1.6)], role='bracket', explode=(0, 6, 0),
               print_rot=[((1, 0, 0), 90)])
        _port(p, 'rod_seat', 2 * eye, (x, y_axis, z), (1, 0, 0), 2 * t, rod=rod_d)
        parts.append(p)
    return parts


def relief_depth(width):
    """Emblem relief for a banner of this width: grows with size, clamped to 0.6 … 1.6 mm."""
    return min(1.6, max(.6, .5 + .018 * width))


def _rod_part(ctx, L, rod_d, z, y_axis, color=D.GOLD, name='Asta con pomoli'):
    ball = rod_d * 2.1
    adds = [cyl((-L / 2, y_axis, z), (L / 2, y_axis, z), rod_d)]
    for sg in (-1, 1):
        x = sg * L / 2
        adds.append(cyl((x - sg * 1.2, y_axis, z), (x + sg * .6, y_axis, z), rod_d + 1.4))
        adds.append(sphere((x + sg * (.6 + ball * .45), y_axis, z), ball))
        adds.append(cyl((x + sg * (.6 + ball * .9), y_axis, z), (x + sg * (.6 + ball * 1.25), y_axis, z), ball * .35))
    return mk(name, color, adds, role='rod', explode=(0, 0, 10), print_rot=[])


@piece('decor_banner', 'Stendardo appeso', 'Araldica',
       'Stendardo con leggera ondulazione (archi tangenti esatti), coda di rondine, a punta o dritto, bordo in rilievo, '
       'stemma araldico che segue l\'onda, manica superiore e asta separata con pomoli; ganci a muro opzionali.',
       width=26, length=72, options=dict(end='pointed', emblem='lion', wave=1.2, waves=1.0, thickness=1.4, rod=True, hooks=True,
                                         rod_diameter=0, emblem_part=False))
def _banner(ctx):
    o = ctx.o
    W = ctx.W
    Lb = ctx.L
    end = o.choice('end', 'pointed', ('pointed', 'swallow', 'straight'))
    em = o.choice('emblem', 'lion', EMBLEMS)
    amp = o.num('wave', 1.2, 0, 6)
    nw = o.num('waves', 1.0, .5, 4)
    th = o.num('thickness', 1.4, .8, 4)
    emblem_part = o.flag('emblem_part', False)
    rod_d = o.num('rod_diameter', 0, 0, 12) or min(8., max(2.4, W * .1))     # 0 = automatic
    if rod_d < 1.6:
        raise ValueError('Stendardo: diametro asta fra 1.6 e 12 mm (0 = automatico)')
    y_axis = -max(rod_d * 1.6, 5.)
    z_rod = Lb
    sleeve = rod_d + 2 * ctx.fit('loose') + 2 * 1.0
    z_top = z_rod - sleeve / 2 + .3
    pts = _banner_outline(W, z_top, 0, end)
    clip = xz(polygon(pts), y_axis - 10, y_axis + 10)
    band = lambda front: wavy_slab(W, Lb + 2, th, amp, nw, x0=-W / 2, z0=-1, y_mid=y_axis, extra_front=front)
    cloth = band(0).intersect(clip)
    adds = [cloth]
    cuts = []
    # relief scaled with the banner: readable on large banners, >= 0.6 mm (a few 0.2 mm layers
    # when printed flat on the back) and never deeper than 1.6 mm
    rel = relief_depth(W)
    bw = min(4.5, max(1.8, .06 * W))                    # raised border width
    inner = D.offset_polygon(pts, bw)
    ring = clip.cut(xz(polygon(inner), y_axis - 11, y_axis + 11))
    adds.append(band(max(.4, .45 * rel)).intersect(ring))
    inlays = []
    if em != 'none':
        ez, es = z_top - W * .75, W * .62
        ems = emblem_solids(em, 0, ez, es, y_axis + 3, 10, -1)
        e = ems[0].fuse(*ems[1:]).clean() if len(ems) > 1 else ems[0]
        if emblem_part:
            # separate (gold) inlay: sits rd deep in a recess grown by the clearance, rises rel
            rd = min(.6, th * .45)
            inlay = e.intersect(band(rel)).cut(band(-rd))
            rec = emblem_solids(em, 0, ez, es, y_axis + 3, 10, -1, grow=ctx.cl)
            rec = rec[0].fuse(*rec[1:]).clean() if len(rec) > 1 else rec[0]
            cuts.append(rec.intersect(band(3.)).cut(band(-rd)))
            ep = mk('Stemma (secondo colore)', D.GOLD, [inlay], role='banner_emblem', explode=(0, -12, 0),
                    print_rot=[((1, 0, 0), 90)])
            _port(ep, 'emblem_recess', 0, (0, y_axis - th / 2, ez), (0, -1, 0), rd, relief=rel, clearance=ctx.cl)
            inlays.append(ep)
        else:
            adds.append(e.intersect(band(rel)))
        if es * .04 < .8:
            ctx.note(f'Stemma largo {es:.0f} mm: i dettagli più fini sono sotto 0,8 mm (2 linee con ugello 0,4); '
                     'per stendardi stretti preferisci emblem «fleur», «cross» o «chevron».')
    # sleeve around the rod
    adds.append(cyl((-W / 2, y_axis, z_rod), (W / 2, y_axis, z_rod), sleeve))
    cuts.append(cyl((-W / 2 - 1, y_axis, z_rod), (W / 2 + 1, y_axis, z_rod), rod_d + 2 * ctx.fit('loose')))
    cloth_p = mk('Stendardo', D.CLOTH, adds, cuts, role='banner', print_rot=[((1, 0, 0), 90)])
    cloth_p['decor_relief'] = rel
    parts = [cloth_p]
    gx = _hook_side_gap(ctx, rod_d)
    if o.flag('rod', True):
        parts.append(_rod_part(ctx, max(W + 14, W + 2 * (gx + max(1.0, rod_d * .35) + 2)), rod_d, z_rod, y_axis))
    if o.flag('hooks', True):
        parts += _rod_hooks(ctx, rod_d, (-W / 2 - gx, W / 2 + gx), z_rod, y_axis)
    ctx.note(f'Stendardo {W:g} × {Lb:g} mm; asta Ø {rod_d:.1f} mm nella manica (gioco {ctx.fit("loose"):g} mm), ganci aperti in alto; '
             f'rilievo stemma {rel:.2f} mm, bordo {bw:.1f} mm.'
             + (' Stemma come pezzo separato da stampare in oro: si incastra nella sede (gioco '
                f'{ctx.cl} mm) e va incollato (cianoacrilato o colla per PETG).' if emblem_part and em != 'none' else ''))
    return parts + inlays


@piece('decor_banner_rod', 'Asta per stendardo', 'Araldica',
       'Asta orizzontale con pomoli dorati e collarini, appoggiata su due ganci a muro aperti in alto (piastra con foro per chiodino).',
       length=44, options=dict(rod_diameter=3, offset=0))
def _banner_rod(ctx):
    o = ctx.o
    rd = o.num('rod_diameter', 3, 1.6, 12)
    off = o.num('offset', 0, 0, 60) or max(6., rd * 1.6, rd + 2)      # 0 = automatic wall standoff
    if off < rd + 2:
        raise ValueError(f'Asta: distanza dal muro {off:g} mm troppo piccola per asta Ø {rd:g} mm (min {rd + 2:g} mm)')
    L = ctx.L
    z = 10.
    inset = max(5., 1.2 + max(1.0, rd * .35) + 1.5)          # hook wire clears the collar at L/2 - 1.2
    if L / 2 - inset < 4:
        raise ValueError(f'Asta: lunghezza {L:g} mm troppo corta per asta Ø {rd:g} mm (min {2 * (inset + 4):.0f} mm)')
    parts = [_rod_part(ctx, L, rd, z, -off)]
    parts += _rod_hooks(ctx, rd, (-L / 2 + inset, L / 2 - inset), z, -off)
    return parts


# ===========================================================================
# Legno e balconi
# ===========================================================================
def _catenary_pts(p0, p1, sag, n=9):
    """Points of a hanging rope between p0 and p1 (cosh profile, sag at mid-span)."""
    pts = []
    c = 1.6                                     # shape factor of the cosh curve
    for i in range(n):
        u = i / (n - 1)
        s = (math.cosh(c * (2 * u - 1)) - 1) / (math.cosh(c) - 1)     # 1 at the ends, 0 in the middle
        pts.append(tuple(p0[k] + (p1[k] - p0[k]) * u for k in range(3)))
        pts[-1] = (pts[-1][0], pts[-1][1], pts[-1][2] - sag * (1 - s))
    return pts


def _railing(ctx, adds, line, z_of, rail_h, post_every, bal_gap, bal=2.0, post=3.4, rope=True, rope_side=-1, rail_w=3.0):
    """Posts, balusters, handrail and rope swags along a straight plan line.

    line: ((x0, y0), (x1, y1)) on the deck; z_of(x, y) deck top height. Every gap checked."""
    (x0, y0), (x1, y1) = line
    L = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    npost = max(1, int(math.ceil(L / post_every)))
    pts = [(x0 + ux * L * i / npost, y0 + uy * L * i / npost) for i in range(npost + 1)]
    for (px, py) in pts:
        z = z_of(px, py)
        adds.append(rbox(px - post / 2, py - post / 2, z - 1, px + post / 2, py + post / 2, z + rail_h + 1.6, .5))
        adds.append(sphere((px, py, z + rail_h + 1.8), post * .95))
    # balusters
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        seg = math.hypot(bx - ax, by - ay)
        free = seg - post
        n = max(0, int(math.ceil((free - bal_gap) / (bal + bal_gap))))
        g = (free - n * bal) / (n + 1)
        ctx.gap(g, 'Ringhiera (fra le colonnine)')
        for k in range(n):
            d = post / 2 + g * (k + 1) + bal * k + bal / 2
            cx, cy = ax + ux * d, ay + uy * d
            z = z_of(cx, cy)
            # baluster: rounded-square prism (exact arcs on the vertical edges)
            adds.append(D.plane_prism(rounded_rect(-bal / 2, -bal / 2, bal / 2, bal / 2, bal * .3), (cx, cy, z - .5), (0, 0, 1), (ux, uy, 0), rail_h))
        # handrail and bottom rail between posts (rounded sections)
        for zr, h, w in ((rail_h - 1.2, 2.4, rail_w), (1.2, 1.6, bal + .6)):
            za, zb = z_of(ax, ay) + zr, z_of(bx, by) + zr
            prof = rounded_rect(-w / 2, -h / 2, w / 2, h / 2, min(w, h) * .3)
            pl_o = (ax, ay, za)
            d = (bx - ax, by - ay, zb - za)
            Ld = math.sqrt(sum(c * c for c in d))
            if abs(zb - za) < 1e-9:
                adds.append(D.plane_prism(prof, pl_o, d, (nx, ny, 0), Ld))
            else:
                adds.append(D.plane_prism(prof, pl_o, d, (nx, ny, 0), Ld))
        if rope:
            off = rope_side * (post / 2 + .6)
            p0 = (ax + ux * post / 2 + nx * off, ay + uy * post / 2 + ny * off, z_of(ax, ay) + rail_h * .72)
            p1 = (bx - ux * post / 2 + nx * off, by - uy * post / 2 + ny * off, z_of(bx, by) + rail_h * .72)
            p0 = (p0[0] - ux * .8, p0[1] - uy * .8, p0[2]); p1 = (p1[0] + ux * .8, p1[1] + uy * .8, p1[2])
            adds.append(pipe(_catenary_pts(p0, p1, min(rail_h * .3, seg * .12)), 1.6))
    return pts


def _plank_grooves(x0, x1, y0, y1, z_top, pitch, along='y', depth=.5, w=.5):
    cuts = []
    if along == 'y':        # grooves parallel to Y, repeated along X
        x = x0 + pitch
        while x < x1 - pitch * .4:
            cuts.append(box(x - w / 2, y0 - 1, z_top - depth, x + w / 2, y1 + 1, z_top + 1)); x += pitch
    else:
        y = y0 + pitch
        while y < y1 - pitch * .4:
            cuts.append(box(x0 - 1, y - w / 2, z_top - depth, x1 + 1, y + w / 2, z_top + 1)); y += pitch
    return cuts


@piece('decor_balcony', 'Balconata in legno', 'Legno e balconi',
       'Ballatoio in tavole con mensole curve, montanti con pomolo, colonnine, corrimano e corda a festone '
       '(tubo esatto lungo una catenaria); listello posteriore con fori per il fissaggio al muro.',
       length=120, width=36, options=dict(rail_height=26, post_every=40, baluster_gap=5, sides='u', rope=True, plank=6))
def _balcony(ctx):
    o = ctx.o
    L, Dp = ctx.L, ctx.W
    rh = o.num('rail_height', 26, 10, 120)
    pe = o.num('post_every', 40, 15, 300)
    bg = o.num('baluster_gap', 5, 1.5, 40)
    sides = o.choice('sides', 'u', ('front', 'u', 'none'))
    plank = o.num('plank', 6, 2, 30)
    t = 4.
    adds = [rbox(-L / 2, -Dp, -t, L / 2, 0, 0, .6)]
    cuts = _plank_grooves(-L / 2, L / 2, -Dp, 0, 0, plank, 'y')
    # front edge beam (fascia) and back ledger with screw holes
    adds.append(rbox(-L / 2, -Dp - .8, -t - 2.5, L / 2, -Dp + 3, -t + .2, .6))
    adds.append(box(-L / 2, -.01, -t - 10, L / 2, 2.4, 0))
    nh = max(2, int(L // 50) + 1)
    for i in range(nh):
        x = -L / 2 + 8 + (L - 16) * i / (nh - 1)
        cuts.append(cyl((x, 3, -t - 5), (x, -1, -t - 5), 3.2))
        cuts.append(cyl((x, 3, -t - 5), (x, 1.2, -t - 5), 6.2))
    # curved knee braces (quarter-annulus corbels) under the deck
    nb = max(2, int(math.ceil(L / pe)) + 1)
    rb = min(Dp * .7, 22.)
    for i in range(nb):
        x = -L / 2 + 3 + (L - 6) * i / (nb - 1)
        o2 = Outline((0, -t - rb)).line(0, -t - rb * .25).arc_to(-rb * .75, -t, (-rb * .75, -t - rb * .25 - 0)) if False else None
        prof = Outline((.01, -t - rb)).line(.01, -t + .01).line(-rb, -t + .01).arc_to(.01, -t - rb, (-rb, -t - rb), cw=True).profile()
        adds.append(yz(prof, x - 1.4, x + 1.4))
    if sides != 'none':
        z_of = lambda x, y: 0.
        m = 2.2
        lines = [((-L / 2 + m, -Dp + m), (L / 2 - m, -Dp + m))]
        if sides == 'u':
            lines += [((-L / 2 + m, -m), (-L / 2 + m, -Dp + m)), ((L / 2 - m, -Dp + m), (L / 2 - m, -m))]
        for ln in lines:
            _railing(ctx, adds, ln, z_of, rh, pe, bg, rope=o.flag('rope', True))
    p = mk('Balconata', D.WOOD, adds, cuts, role='balcony')
    ctx.note(f'Ballatoio {L:g} × {Dp:g} mm, ringhiera {rh:g} mm con luci ≤ {bg:g} mm; fissaggio con viti Ø 3 mm nel listello posteriore.')
    return [p]


@piece('decor_bridge_walkway', 'Passerella in legno', 'Legno e balconi',
       'Ponte di tavole leggermente arcuato fra due muri: impalcato ad archi concentrici esatti, scanalature radiali, '
       'parapetti con colonnine e corda a festone, ganci di appoggio alle estremità.',
       length=160, width=48, options=dict(rise=8, rail_height=24, post_every=40, baluster_gap=5, rope=True, plank=6, hook=10))
def _bridge_walkway(ctx):
    o = ctx.o
    L, Wd = ctx.L, ctx.W
    rise = o.num('rise', 8, 0, L * .25)
    rh = o.num('rail_height', 24, 10, 120)
    pe = o.num('post_every', 40, 15, 300)
    bg = o.num('baluster_gap', 5, 1.5, 40)
    plank = o.num('plank', 6, 2, 30)
    hook = o.num('hook', 10, 4, 40)
    t = 4.
    if rise > .01:
        R = (L * L / 4 + rise * rise) / (2 * rise)
        zc = rise - R
        z_of = lambda x, y: zc + sqrt(R * R - x * x)
        half = math.asin((L / 2) / R)
        prof = Outline((-L / 2, 0)).arc_to(L / 2, 0, (0, zc), cw=True)
        a_end = (L / 2, z_of(L / 2, 0) - t)
        R2 = R - t
        xe = R2 * sin(half)
        prof.line(xe, zc + R2 * cos(half)).arc_to(-xe, zc + R2 * cos(half), (0, zc)).profile()
        deck = xz(prof.profile(), -Wd / 2, Wd / 2)
    else:
        z_of = lambda x, y: 0.
        R, zc = 1e9, -1e9
        deck = box(-L / 2, -Wd / 2, -t, L / 2, Wd / 2, 0)
    adds = [deck]
    cuts = []
    # radial plank grooves
    n = int(L / plank)
    for i in range(1, n):
        x = -L / 2 + L * i / n
        if rise > .01:
            a = math.asin(x / R)
            ux, uz = sin(a), cos(a)
            p = [(zc * 0 + (R - .5) * ux - .25 * uz, zc + (R - .5) * uz + .25 * ux), ((R + 1) * ux - .25 * uz, zc + (R + 1) * uz + .25 * ux),
                 ((R + 1) * ux + .25 * uz, zc + (R + 1) * uz - .25 * ux), ((R - .5) * ux + .25 * uz, zc + (R - .5) * uz - .25 * ux)]
            cuts.append(xz(polygon(p), -Wd / 2 - 1, Wd / 2 + 1))
        else:
            cuts.append(box(x - .25, -Wd / 2 - 1, -.5, x + .25, Wd / 2 + 1, 1))
    # bearing pads + hooks over the wall edges
    for sg in (-1, 1):
        x0 = sg * L / 2
        adds.append(box(x0 - sg * 6, -Wd / 2, -t, x0 + sg * hook, Wd / 2, 0 if rise < .01 else 0))
        adds.append(box(x0 + sg * (hook - 2.4), -Wd / 2, -t - 5, x0 + sg * hook, Wd / 2, -t + .01))
        cuts += _plank_grooves(min(x0, x0 + sg * hook), max(x0, x0 + sg * hook), -Wd / 2, Wd / 2, 0, plank, 'y')
    # stringers under the deck edges
    for sg in (-1, 1):
        y = sg * (Wd / 2 - 2)
        if rise > .01:
            R3 = R - t - 4
            xe3 = R3 * sin(half)
            pr = Outline((-L / 2, z_of(L / 2, 0) - t + .01)).line(L / 2, z_of(L / 2, 0) - t + .01)
            pr = Outline((-L / 2 + 2, zc + (R - t + .01) * cos(math.asin((L / 2 - 2) / (R - t + .01)))))
            xa = L / 2 - 2
            za = zc + sqrt((R - t + .1) ** 2 - xa * xa)
            zb3 = zc + sqrt(R3 * R3 - xa * xa)
            pr = Outline((-xa, za)).arc_to(xa, za, (0, zc), cw=True).line(xa, zb3).arc_to(-xa, zb3, (0, zc)).profile()
            adds.append(xz(pr, y - 1.6, y + 1.6))
    m = 2.2
    for sg in (-1, 1):
        y = sg * (Wd / 2 - m)
        _railing(ctx, adds, ((-L / 2 + 2, y), (L / 2 - 2, y)), z_of, rh, pe, bg, rope=o.flag('rope', True), rope_side=sg * -1 * -1 if sg > 0 else -1)
    p = mk('Passerella', D.WOOD, adds, cuts, role='bridge')
    ctx.note(f'Luce {L:g} mm, larghezza {Wd:g} mm, freccia {rise:g} mm; ganci da {hook:g} mm sopra i muri.')
    if Wd < 50:
        ctx.note('Per l\'habitat una passerella larga almeno 50 mm è più comoda per il criceto dorato.')
    return [p]


@piece('decor_stairs_wood', 'Scala in legno', 'Legno e balconi',
       'Scala a gradini chiusi (nessuna fessura fra gradini) con cosciali, gradini con naso arrotondato e scanalature '
       'delle tavole, corrimano laterale opzionale.',
       width=40, height=8, options=dict(rise=10, tread=24, handrail='left', rail_height=22, baluster_gap=5, plank=6))
def _stairs(ctx):
    o = ctx.o
    Wd = ctx.W
    total = ctx.H * ctx.course
    rmax = o.num('rise', 10, 4, 40)
    n = max(1, int(math.ceil(total / rmax - 1e-9)))
    r = total / n
    tread = o.num('tread', 24, 10, 80)
    if r > 15:
        ctx.warn(f'Alzata {r:.1f} mm: per i criceti meglio ≤ 15 mm (nani ≤ 10 mm).')
    adds, cuts = [], []
    Lx = n * tread
    for i in range(n):
        x0 = i * tread
        z1 = (i + 1) * r
        adds.append(box(x0, -Wd / 2, 0, x0 + tread + .01, Wd / 2, z1 - 1.6 + .01))      # closed riser block
        adds.append(xz(rounded_rect(x0 - 1.2, z1 - 2.2, x0 + tread + .01, z1, .9), -Wd / 2 + .01, Wd / 2 - .01))
        cuts += _plank_grooves(x0, x0 + tread, -Wd / 2 + 2.6, Wd / 2 - 2.6, z1, tread / 2 if tread > 12 else tread, 'y')
    # stringers (slanted boards) on both sides
    for sg in (-1, 1):
        y = sg * (Wd / 2 + 1.3)
        pr = polygon([(-1.2, 0), (Lx, 0), (Lx, total - r * .55), (-1.2, r * .45)])
        adds.append(xz(pr, y - 1.3, y + 1.3))
    hr = o.choice('handrail', 'left', ('none', 'left', 'right', 'both'))
    rh = o.num('rail_height', 22, 10, 80)
    for sg, side in ((1, 'left'), (-1, 'right')):
        if hr in (side, 'both'):
            y = sg * (Wd / 2 + 1.3)
            z_of = lambda x, yy: max(r, min(total, (x / tread + .5) * r)) + 1.5
            _railing(ctx, adds, ((tread * .5, y), (Lx - tread * .5, y)), z_of, rh, max(30., Lx / 3), o.num('baluster_gap', 5, 1.5, 40), rope=False)
    p = mk('Scala in legno', D.WOOD, adds, cuts, role='stairs')
    ctx.note(f'{n} gradini da {r:.1f} mm × pedata {tread:g} mm (dislivello {total:g} mm), alzate chiuse.')
    return [p]


# ===========================================================================
# Giardino e acqua
# ===========================================================================
def _stone_coping(ctx, adds, x0, x1, y0, y1, z0, h, unit, rnd, r=.9):
    """Row of tumbled stone blocks along X (or Y if the run is longer in Y)."""
    alongx = (x1 - x0) >= (y1 - y0)
    a0, a1 = (x0, x1) if alongx else (y0, y1)
    L = a1 - a0
    n = max(1, int(round(L / unit)))
    step = L / n
    for i in range(n):
        s0, s1 = a0 + i * step + .25, a0 + (i + 1) * step - .25
        if alongx:
            adds.append(tumbled_block(s0, y0, z0, s1, y1, z0 + h, r, rnd, .2))
        else:
            adds.append(tumbled_block(x0, s0, z0, x1, s1, z0 + h, r, rnd, .2))
    # continuous bed under the blocks keeps one solid
    adds.append(box(x0 + .4, y0 + .4, z0 - .01, x1 - .4, y1 - .4, z0 + h * .5))


def _trough(ctx, L, Wt, Ht, style, wall=2.6, floor=2.4, drain=3.0, rnd=None):
    """Open planter trough centred on (0, 0), bottom at z = 0: adds, cuts, inner box."""
    rnd = rnd or ctx.rnd
    adds, cuts = [], []
    if style == 'wood':
        adds.append(rbox(-L / 2, -Wt / 2, 0, L / 2, Wt / 2, Ht, .8))
        cuts += [c for c in _board_grooves(L, Wt, Ht)]
        post = 3.6
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = sx * (L / 2 - post / 2 + .6), sy * (Wt / 2 - post / 2 + .6)
                adds.append(rbox(x - post / 2, y - post / 2, -1.5, x + post / 2, y + post / 2, Ht + 1.2, .5))
                adds.append(loft_polys([[(x - post / 2, y - post / 2, Ht + 1.2 - EPS), (x + post / 2, y - post / 2, Ht + 1.2 - EPS),
                                         (x + post / 2, y + post / 2, Ht + 1.2 - EPS), (x - post / 2, y + post / 2, Ht + 1.2 - EPS)],
                                        [(x - .3, y - .3, Ht + 2.8), (x + .3, y - .3, Ht + 2.8), (x + .3, y + .3, Ht + 2.8), (x - .3, y + .3, Ht + 2.8)]]))
        for zz in (Ht * .25, Ht * .75):
            adds.append(xy(rounded_rect(-L / 2 - .7, -Wt / 2 - .7, L / 2 + .7, Wt / 2 + .7, 1.2), zz - 1, zz + 1))
    else:
        unit = max(7., ctx.module * 1.1)
        ch = min(Ht * .22, 4.5)
        adds.append(rbox(-L / 2 + .6, -Wt / 2 + .6, 0, L / 2 - .6, Wt / 2 - .6, Ht - ch + .3, .6))
        # stone faces: joint grooves on the 4 sides
        for sgn in (-1, 1):
            cuts += joint_grooves_face(-L / 2, L / 2, 0, Ht - ch, sgn * (Wt / 2 - .6), ctx.course, unit, .6, .55, ctx.m.seed + (sgn > 0), y_dir=sgn)
        # coping of tumbled blocks around the rim
        cw = wall + 1.2
        _stone_coping(ctx, adds, -L / 2, L / 2, -Wt / 2, -Wt / 2 + cw, Ht - ch, ch, unit, rnd)
        _stone_coping(ctx, adds, -L / 2, L / 2, Wt / 2 - cw, Wt / 2, Ht - ch, ch, unit, rnd)
        _stone_coping(ctx, adds, -L / 2, -L / 2 + cw, -Wt / 2 + cw - .3, Wt / 2 - cw + .3, Ht - ch, ch, unit, rnd)
        _stone_coping(ctx, adds, L / 2 - cw, L / 2, -Wt / 2 + cw - .3, Wt / 2 - cw + .3, Ht - ch, ch, unit, rnd)
    inner = (-L / 2 + wall, -Wt / 2 + wall, floor, L / 2 - wall, Wt / 2 - wall, Ht + 5)
    cuts.append(xy(rounded_rect(inner[0], inner[1], inner[3], inner[4], 2.), floor, Ht + 5))
    # drainage holes (small, < 6 mm) and feet gaps
    nx = max(1, int((L - 2 * wall) // 18))
    for i in range(nx):
        x = -L / 2 + wall + (L - 2 * wall) * (i + .5) / nx
        cuts.append(cyl((x, 0, -1), (x, 0, floor + 1), drain))
    return adds, cuts, inner


def _board_grooves(L, Wt, Ht, pitch=5.):
    cuts = []
    z = pitch
    while z < Ht - 1:
        for sg in (-1, 1):
            cuts.append(box(-L / 2 - 1, sg * Wt / 2 - .45, z - .3, L / 2 + 1, sg * Wt / 2 + .45, z + .3))
            cuts.append(box(sg * L / 2 - .45, -Wt / 2 - 1, z - .3, sg * L / 2 + .45, Wt / 2 + 1, z + .3))
        z += pitch
    return cuts


@piece('decor_planter_box', 'Fioriera', 'Giardino e acqua',
       'Fioriera da porticato: in tavole con montanti e cerchiature, oppure in pietra con coronamento di conci burattati; '
       'fondo con fori di drenaggio piccoli (< 6 mm).',
       length=60, width=22, height=3, options=dict(style='stone', wall=2.6, drain=3))
def _planter(ctx):
    o = ctx.o
    style = o.choice('style', 'stone', ('stone', 'wood'))
    Ht = max(10., ctx.H * ctx.course)
    drain = o.num('drain', 3, 1.5, 5.5)
    adds, cuts, inner = _trough(ctx, ctx.L, ctx.W, Ht, style, o.num('wall', 2.6, 1.6, 8), drain=drain)
    p = mk('Fioriera', D.STONE if style == 'stone' else D.WOOD, adds, cuts, role='planter')
    ctx.note(f'Vano utile {inner[3] - inner[0]:.0f} × {inner[4] - inner[1]:.0f} × {Ht - inner[2]:.0f} mm; drenaggio Ø {drain:g} mm. '
             'Per piante vere nell\'habitat usare terriccio senza concimi e specie non tossiche; impermeabilizzare se richiesto.')
    return [p]


@piece('decor_gazebo', 'Gazebo', 'Giardino e acqua',
       'Gazebo poligonale su basamento a gradini: colonne con base e capitello, fascia ad archi a tutto sesto, '
       'parapetto basso con ingresso; tetto in coppi con pinnacolo come pezzo separato.',
       radius=40, height=10, options=dict(sides=8, column=5, entrance=True, pitch=1.0, tile=6.0))
def _gazebo(ctx):
    o = ctx.o
    n = o.int('sides', 8, 5, 12)
    R = ctx.R
    col = o.num('column', 5, 2.5, 20)
    Hc = ctx.H * ctx.course
    cosn = cos(pi / n)
    base_h = 5.
    adds, cuts = [], []
    # stepped platform (two N-gon slabs)
    rot0 = pi / n
    for k, (rr, z0, z1) in enumerate(((R + 6, 0, 2.6), (R + 3, 2.6 - EPS, base_h))):
        adds.append(loft_polys([_hexagon(rr / cosn * cosn, z0, n, 0) if False else [(rr / cosn * cos(rot0 * 0 + 2 * pi * i / n + pi / n), rr / cosn * sin(2 * pi * i / n + pi / n), z0) for i in range(n)],
                                [(rr / cosn * cos(2 * pi * i / n + pi / n), rr / cosn * sin(2 * pi * i / n + pi / n), z1) for i in range(n)]]))
    # columns at the corners
    Rv = R / cosn * .98
    z_cap = base_h + Hc
    ent = o.flag('entrance', True)
    corners = [(Rv * cos(2 * pi * i / n + pi / n) * cosn / .98 * .98, Rv * sin(2 * pi * i / n + pi / n) * cosn / .98 * .98) for i in range(n)]
    corners = [(R * cos(2 * pi * i / n + pi / n), R * sin(2 * pi * i / n + pi / n)) for i in range(n)]
    for (x, y) in corners:
        adds.append(revolve(Outline((0, base_h - EPS)).line(col * .8, base_h - EPS).line(col * .8, base_h + 1.2).line(col * .62, base_h + 2.2)
                            .line(col / 2, base_h + 2.2).line(col / 2, z_cap - 2.2).line(col * .75, z_cap - .8).line(col * .75, z_cap + .01).line(0, z_cap + .01).profile(),
                            center=(x, y, 0)))
        adds.append(torus(col / 2, .5, (x, y, base_h + 3)))
    # arcade band: N-gon ring from z_cap to z_top with round arches between columns
    band_h = max(8., R * .3)
    z_top = z_cap + band_h
    ro, ri = R + col * .55, R - col * .55
    ring = loft_polys([[(ro / cosn * cos(2 * pi * i / n + pi / n), ro / cosn * sin(2 * pi * i / n + pi / n), z_cap - band_h * .9) for i in range(n)],
                       [(ro / cosn * cos(2 * pi * i / n + pi / n), ro / cosn * sin(2 * pi * i / n + pi / n), z_top) for i in range(n)]])
    hole = loft_polys([[(ri / cosn * cos(2 * pi * i / n + pi / n), ri / cosn * sin(2 * pi * i / n + pi / n), z_cap - band_h - 1) for i in range(n)],
                       [(ri / cosn * cos(2 * pi * i / n + pi / n), ri / cosn * sin(2 * pi * i / n + pi / n), z_top + 1) for i in range(n)]])
    side = 2 * R * sin(pi / n)
    aw = side - col * 1.1
    arches = []
    for i in range(n):
        ang = 2 * pi * i / n
        # arch opening in the face whose normal is at angle ang (faces between corners)
        prof, apex = _arch('round', aw, z_cap - band_h * .9 - 1 + aw * 0, 0, z_cap - band_h * .9 - 1)
        hs = z_top - band_h * .35 - aw / 2
        prof = round_arch(aw, hs, z_cap - band_h - 1)
        a = xz(prof, -6, 6)
        a = rot(mv(a, (0, 0, 0)), (0, 0, 1), degrees(ang) + 90)
        a = a.translate(V((R * cos(ang) * cosn * 0 + R * cosn * cos(ang), R * cosn * sin(ang), 0)))
        arches.append(a)
    adds.append(ring.cut(hole).cut(D.compound(arches)))
    adds.append(loft_polys([[((ro + 1.2) / cosn * cos(2 * pi * i / n + pi / n), (ro + 1.2) / cosn * sin(2 * pi * i / n + pi / n), z_top - 1.6) for i in range(n)],
                            [((ro + 1.2) / cosn * cos(2 * pi * i / n + pi / n), (ro + 1.2) / cosn * sin(2 * pi * i / n + pi / n), z_top) for i in range(n)]]).cut(hole))
    # low parapet between columns (except the entrance face, angle 0 -> facing -Y = i where ang = -90deg)
    ph = min(Hc * .32, 14.)
    for i in range(n):
        ang = 2 * pi * i / n
        if ent and abs(((degrees(ang) + 90 + 180) % 360) - 180) < 360 / n / 2 - 1e-6:
            continue
        c0, c1 = corners[i - 1], corners[i]
        # wall between corners c0 -> c1 (corner i-1 at angle (i-1+.5)... uses the face between them)
        dx, dy = c1[0] - c0[0], c1[1] - c0[1]
        Ls = math.hypot(dx, dy)
        prof = rounded_rect(-1.4, base_h - EPS, 1.4, base_h + ph, .5)
        adds.append(D.plane_prism(rounded_rect(-1.4, 0, 1.4, ph, .5), (c0[0], c0[1], base_h - EPS), (dx, dy, 0), (-dy / Ls, dx / Ls, 0), Ls))
        adds.append(D.plane_prism(rounded_rect(-2.2, ph - .2, 2.2, ph + 1.4, .7), (c0[0], c0[1], base_h - EPS), (dx, dy, 0), (-dy / Ls, dx / Ls, 0), Ls))
    base = mk('Gazebo', D.STONE, adds, cuts, role='gazebo')
    # roof
    ae = (ro + 1.2) + 5
    pitch = o.num('pitch', 1.0, .4, 3)
    radds, rcuts, info = tiled_roof('Tetto gazebo', n, ae, ae * pitch, o.num('tile', 6.0, 2.5, 20), 1.1, True, max(4.5, .12 * ae), 0,
                                    ('round', ri - .4), 'spigot', ctx.fit('stacking'))
    roof = mk('Tetto gazebo', D.TILE, [r.translate(V((0, 0, z_top))) for r in radds], [c.translate(V((0, 0, z_top))) for c in rcuts],
              role='roof', explode=(0, 0, 40))
    ctx.note(f'Gazebo {n} lati, raggio {R:g} mm, altezza colonne {Hc:g} mm; tetto a innesto (anello Ø {2 * (ri - .4 - ctx.fit("stacking")):.1f} mm).')
    return [base, roof]


@piece('decor_rock_waterfall', 'Cascata nella roccia', 'Giardino e acqua',
       'Parete di roccia a gradoni con massi arrotondati generati dal seme, tre vaschette con sfioro e scivolo, '
       'vasca di raccolta con bordo; ingresso tubo in alto e ritorno alla pompa in basso dal retro '
       '(Ø tubo da services.tube_diameter, come fossato e servizi).',
       width=70, length=56, height=14, options=dict(tiers=3, boulders=0, spill_width=9, pool=.36, rock=11))
def _rock_waterfall(ctx):
    o = ctx.o
    W, Dp = ctx.W, ctx.L
    Ht = ctx.H * ctx.course
    n = o.int('tiers', 3, 1, 6)
    nb = o.int('boulders', 0, 0, 200)          # 0 = as many as needed to cover the faces
    sw = o.num('spill_width', 9, 4, 40)
    pool_d = Dp * o.num('pool', .36, .2, .6)
    rock = o.num('rock', 11, 4, 40)
    td = ctx.sv.tube_diameter
    rnd = random.Random(ctx.m.seed * 31 + 5)
    adds, cuts, water = [], [], []
    step_d = (Dp - pool_d) / (n + .6)
    tiers = []
    for i in range(1, n + 1):
        yf = -Dp + pool_d + (i - 1) * step_d
        zt = Ht * (.25 + .75 * i / n) if n > 1 else Ht
        zt = max(zt, 14 + i * 8)
        tiers.append((yf, zt))
        adds.append(rbox(-W / 2 + 4, yf, 0, W / 2 - 4, 0, zt, 2.2))
    # collection pool in front (rim + floor)
    ph = 10.
    adds.append(rbox(-W / 2, -Dp, 0, W / 2, -Dp + pool_d + 3, ph, 2.2))
    pocket = (-W / 2 + 3.2, -Dp + 3.2, 2.2, W / 2 - 3.2, -Dp + pool_d + 1, ph + 5)
    water.append(xy(rounded_rect(pocket[0], pocket[1], pocket[3], pocket[4], 4), pocket[2], pocket[5]))
    # basins with spillway lip and chute on every tier
    bw = min(W * .55, sw * 3.2)
    for i, (yf, zt) in enumerate(tiers):
        bd = min(step_d * .7, 18.)
        water.append(xy(rounded_rect(-bw / 2, yf + 2.4, bw / 2, yf + 2.4 + bd, 3.5), zt - 4.2, zt + 30))
        water.append(xy(rounded_rect(-sw / 2, yf - 1.5, sw / 2, yf + 3.2, 1.2), zt - 1.6, zt + 30))
        z_low = tiers[i - 1][1] - 4.2 if i > 0 else 2.2
        water.append(xy(rounded_rect(-sw / 2 + .6, yf - 2.5, sw / 2 - .6, yf + 1.0, 1.0), z_low, zt - 1.6 + EPS))
    def make_boulders(rnd):
        """Rock skin: seeded boulders on a jittered grid over every visible face (chutes kept clear)."""
        out = []
        j = lambda: (rnd.random() - .5)
        for i, (yf, zt) in enumerate(tiers):
            zlo = tiers[i - 1][1] - 2 if i else ph - 2
            # front face of the tier, both sides of the chute
            nzr = max(1, int(round((zt - zlo) / (rock * .8))))
            for r_ in range(nzr):
                z = zlo + (zt - zlo) * (r_ + .5) / nzr
                x = -W / 2 + rock * .45 + (rock * .5 if r_ % 2 else 0)
                while x < W / 2 - rock * .3:
                    if abs(x) > sw / 2 + rock * .55:
                        sz = rock * (.85 + .45 * rnd.random())
                        out.append(boulder((x + j() * rock * .25, yf + sz * .08, z + j() * rock * .2), sz, rnd))
                    x += rock * (.85 + .25 * rnd.random())
            # top edge stones beside the basin
            for side in (-1, 1):
                x = side * (bw / 2 + rock * .6)
                while abs(x) < W / 2 - rock * .2:
                    sz = rock * (.7 + .4 * rnd.random())
                    out.append(boulder((x, yf + 3 + rnd.random() * min(step_d, 12.), zt + sz * .05), sz, rnd, .6))
                    x += side * rock * (.9 + .3 * rnd.random())
        # side faces
        for side in (-1, 1):
            y = -Dp + pool_d + rock * .3
            while y < -rock * .3:
                ztop = max([zt for yf, zt in tiers if yf <= y] or [ph])
                z = rock * .45
                while z < ztop - rock * .25:
                    sz = rock * (.85 + .4 * rnd.random())
                    out.append(boulder((side * (W / 2 - 4 + sz * .12), y + j() * rock * .3, z + j() * rock * .2), sz, rnd))
                    z += rock * (.8 + .25 * rnd.random())
                y += rock * (.9 + .25 * rnd.random())
        # pool rim stones
        x = -W / 2 + rock * .5
        while x < W / 2 - rock * .4:
            if abs(x) > W * .12:
                sz = rock * (.6 + .3 * rnd.random())
                out.append(boulder((x, -Dp + 1.2, ph - 1 + sz * .1), sz, rnd, .6))
            x += rock * (.9 + .3 * rnd.random())
        return out[:max(nb, 0) or None] if nb < len(out) and nb > 0 else out

    # plumbing: inlet (top tier, from the back) and return (pool floor, from the back)
    tb = td + 2 * ctx.cl                      # socket for the tube end
    bore = max(2.5, td - 2)                   # passage = tube inner diameter
    yf, zt = tiers[-1]
    zi = zt - 9
    cuts.append(cyl((0, .1, zi), (0, -8, zi), tb))
    cuts.append(cyl((0, -7.9, zi), (0, yf + 2.4 + min(step_d * .7, 18.) / 2, zi), bore))
    cuts.append(cyl((0, yf + 2.4 + min(step_d * .7, 18.) / 2, zi - bore / 2), (0, yf + 2.4 + min(step_d * .7, 18.) / 2, zt - 4.2 + .1), bore))
    xr = W / 2 - 10
    zr = 2.2 + bore / 2
    cuts.append(cyl((xr, .1, zr), (xr, -8, zr), tb))
    cuts.append(cyl((xr, -7.9, zr), (xr, pocket[4] - .1, zr), bore))
    # keep the back flat (against a wall) and the bottom flat
    cuts.append(box(-W, 0, -1, W, 40, Ht + 40))
    cuts.append(box(-W, -Dp - 40, -40, W, 40, 0))
    wat = water[0].fuse(*water[1:]).clean()
    tools = cuts + [wat]
    core = adds[0].fuse(*adds[1:]).clean()
    shape = None
    for attempt in range(6):
        # seeded rocks; a new deterministic layout is drawn if the boolean fails
        bl = make_boulders(random.Random(ctx.m.seed * 31 + 5 + 1009 * attempt))
        try:
            sh = core.fuse(*bl).clean().cut(*tools)   # no clean(): it can break the rock faces
        except Exception:
            continue
        if not sh.isValid():
            continue
        sols = sorted(sh.Solids(), key=lambda q: -q.Volume())
        if len(sols) > 1 and sum(q.Volume() for q in sols[1:]) > .02 * sols[0].Volume():
            continue
        shape = sols[0]          # tiny chips cut off by the water pockets are dropped
        break
    if shape is None:
        raise ValueError('Cascata: impossibile comporre la roccia con questo seme, cambia masonry.seed o il numero di massi')
    p = mk('Cascata nella roccia', D.ROCK, [], role='waterfall', checked=shape)
    _port(p, 'tube_inlet', tb, (0, 0, zi), (0, -1, 0), 8, tube=td)
    _port(p, 'tube_return', tb, (xr, 0, zr), (0, -1, 0), 8, tube=td)
    ctx.note(f'Tubo Ø {td:g} mm (services.tube_diameter): ingresso in alto e ritorno dal fondo vasca sul retro, sedi Ø {tb:.2f} × 8 mm, passaggio Ø {bore:.1f} mm. '
             'Stampa a tenuta (pareti piene, 100% sulle vasche) e sigillare con resina/epossidica alimentare; non è una garanzia di tenuta.')
    ctx.note('Habitat: acqua bassa (vasche 4 mm, raccolta 8 mm), pompa e tubi fuori dalla portata degli animali; i criceti non devono bagnarsi.')
    return [p]


@piece('decor_stone_bridge', 'Ponte di pietra', 'Giardino e acqua',
       'Ponticello ad arco ribassato sopra un ruscello: ghiera di conci radiali in rilievo con chiave, timpani a filari, '
       'piano a schiena d\'asino con parapetti e copertina; varco libero per l\'acqua sotto l\'arco.',
       length=120, width=46, options=dict(arch_span=.55, arch_rise=.22, hump=8, parapet=12, voussoirs=13, ramp=6))
def _stone_bridge(ctx):
    o = ctx.o
    L, Wd = ctx.L, ctx.W
    s = L * o.num('arch_span', .55, .2, .85)
    ar = s * o.num('arch_rise', .22, .1, .5) * 2
    hump = o.num('hump', 8, 0, 40)
    ph = o.num('parapet', 12, 0, 60)
    nv = o.int('voussoirs', 13, 5, 41)
    h_end = o.num('ramp', 6, 2, 40)
    vd = max(5., s * .1)                       # voussoir ring depth
    h_mid = ar + vd + 4 + hump * 0
    h_top = max(h_mid, h_end + hump)
    # deck top arc through the ends and the crown
    Rt = (L * L / 4 + (h_top - h_end) ** 2) / (2 * (h_top - h_end))
    zt = h_top - Rt
    Ra, za = segment_r = ((s * s / 4 + ar * ar) / (2 * ar)), ar - (s * s / 4 + ar * ar) / (2 * ar)
    half_a = math.asin((s / 2) / Ra)
    prof = (Outline((-L / 2, 0)).line(-s / 2, 0).arc_to(s / 2, 0, (0, za), cw=True)
            .line(L / 2, 0).line(L / 2, h_end).arc_to(-L / 2, h_end, (0, zt)).profile())
    body = xz(prof, -Wd / 2, Wd / 2)
    adds = [body]
    cuts = []
    # voussoir ring in relief on both faces (+ keystone)
    for sg in (-1, 1):
        y0 = sg * Wd / 2
        ring = (Outline((-s / 2, 0)).arc_to(s / 2, 0, (0, za), cw=True)
                .line((Ra + vd) * sin(half_a), za + (Ra + vd) * cos(half_a))
                .arc_to(-(Ra + vd) * sin(half_a), za + (Ra + vd) * cos(half_a), (0, za)).profile())
        adds.append(xz(ring, y0 - sg * .5, y0 + sg * .8))
        a0 = 90 - degrees(half_a); a1 = 90 + degrees(half_a)
        for c in voussoir_grooves(0, za, Ra - .3, Ra + vd + .3, a0, a1, nv, y0 + sg * .3, y0 + sg * 1.2, .55):
            cuts.append(c)
        kw = (Ra + vd) * radians(degrees(2 * half_a) / nv) * .75
        kp = [(-kw * .45, za + Ra - .2), (kw * .45, za + Ra - .2), (kw * .62, za + Ra + vd + 1.4), (-kw * .62, za + Ra + vd + 1.4)]
        adds.append(xz(polygon(kp), y0 - sg * .5, y0 + sg * 1.4))
        # spandrel coursing (keep clear of the voussoir ring)
        keep = lambda x, z: math.hypot(x, z - za) > Ra + vd + .8 and z < zt + sqrt(max(Rt * Rt - x * x, 0)) - 1
        cuts += joint_grooves_face(-L / 2 + 1, L / 2 - 1, 0, h_top, y0, ctx.course, max(8., ctx.module * 1.2), .55, .5,
                                   ctx.m.seed + (sg > 0), y_dir=sg, keep=keep)
    # bed joints must not cross the voussoir ring: re-add the ring area clean
    # parapets with rounded coping, following the deck arc
    pt = 3.2
    if ph > 0:
        for sg in (-1, 1):
            xa = L / 2 - 2
            zA = zt + sqrt(Rt * Rt - xa * xa)
            zarc = lambda R_, x_: zt + sqrt(R_ * R_ - x_ * x_)
            Rb_, Rp_ = Rt - 1.0, Rt + ph
            yy = sg * (Wd / 2 - pt / 2)
            par = (Outline((-xa, zarc(Rb_, xa))).arc_to(xa, zarc(Rb_, xa), (0, zt), cw=True)
                   .line(xa, zarc(Rp_, xa)).arc_to(-xa, zarc(Rp_, xa), (0, zt)).profile())
            adds.append(xz(par, yy - pt / 2, yy + pt / 2))
            Rc1 = Rt + ph
            Rc0 = Rc1 - .3
            cop = Outline((-xa - 1, zarc(Rc0, xa + 1))).arc_to(xa + 1, zarc(Rc0, xa + 1), (0, zt), cw=True)
            Rc2 = Rc1 + 2.2
            cop.line(xa + 1, zt + sqrt(Rc2 ** 2 - (xa + 1) ** 2)).arc_to(-xa - 1, zt + sqrt(Rc2 ** 2 - (xa + 1) ** 2), (0, zt))
            adds.append(xz(cop.profile(), yy - pt / 2 - .8, yy + pt / 2 + .8))
            # end piers (newel blocks)
            for sx in (-1, 1):
                adds.append(rbox(sx * xa - 3, yy - pt / 2 - 1, 0, sx * xa + 3, yy + pt / 2 + 1, zarc(Rc2, xa) + 2.5, .8))
                # coping joints
            for k in range(1, 12):
                x = -xa + 2 * xa * k / 12
                a = math.asin(x / Rc1)
                cuts.append(rot(box(-.25, yy - pt, zt + Rc1 - 1, .25, yy + pt, zt + Rc1 + 4), (0, 1, 0), degrees(a), (0, 0, zt)))
    # paving joints on the deck
    for k in range(1, int(L / 9)):
        x = -L / 2 + L * k / int(L / 9)
        a = math.asin(x / Rt)
        cuts.append(rot(box(-.25, -Wd / 2 + pt + .5, zt + Rt - .5, .25, Wd / 2 - pt - .5, zt + Rt + 2), (0, 1, 0), degrees(a), (0, 0, zt)))
    p = mk('Ponte di pietra', D.STONE, adds, cuts, role='bridge')
    ctx.note(f'Luce dell\'arco {s:.0f} mm, freccia {ar:.0f} mm (varco per il ruscello), piano largo {Wd - 2 * pt:.0f} mm fra i parapetti.')
    return [p]


# ===========================================================================
# Irrigazione (nicchia irrigata, linea a goccia visibile)
# ===========================================================================
def _irrigation_defaults():
    """Clip pitch and peg hole shared with castle.services.irrigation_line (fallbacks if absent)."""
    try:
        from . import services as S
        return float(S.DRIP_TUBE_CLAMP_SPACING), float(S.CLAMP_PEG_DIAMETER), True
    except Exception:
        return 40., 2.0, False


def _drip_tube(ctx, key='tube_diameter'):
    od = ctx.o.num(key, 0, 0, 12) or ctx.sv.tube_diameter
    if not 3 <= od <= 8:
        raise ValueError(f'Tubo irrigazione Ø {od:g} mm: previsto un microtubo da 3 a 8 mm (tipico 4–6 mm)')
    return od


def _rivets(pts, y, d, y_dir=-1):
    return [sphere((x, y + y_dir * d * .1, z), d) for x, z in pts]


@piece('decor_pipe_clamp', 'Fascetta con scudo a giglio', 'Irrigazione',
       'Fascetta decorativa per microtubo a goccia da 4–6 mm: anello a scatto con piastra a muro e perno Ø 2 mm '
       '(passo e foro come la linea di irrigazione dei servizi), scudetto frontale con giglio in rilievo e ribattini. '
       'Modalità «shield»: solo scudetto da infilare nel foro sopra le clip integrate nella struttura.',
       options=dict(tube_diameter=0, mode='clamp', emblem='fleur', band=6))
def _pipe_clamp(ctx):
    o = ctx.o
    od = _drip_tube(ctx)
    pitch, peg_d, shared = _irrigation_defaults()
    mode = o.choice('mode', 'clamp', ('clamp', 'shield'))
    em = o.choice('emblem', 'fleur', EMBLEMS)
    band = o.num('band', 6, 3, 20)
    cl = ctx.cl
    so = od / 2 + 1.6                         # tube axis from the wall (as services.irrigation_line)
    ri = od / 2 + ctx.fit('snap')            # clamp snaps on the tube
    wall = 1.4
    z_peg = od / 2 + 4.                       # peg hole above the tube axis (services convention)
    peg = peg_d - ctx.dia('press')           # peg pressed in the wall hole
    adds, cuts = [], []
    sw, sh = max(8., od * 1.6), max(9.5, od * 1.9)
    y_ring_front = -so - ri - wall
    ys = y_ring_front - .2                    # shield back face
    zs_top = od * .55
    if mode == 'clamp':
        # wall plate + bracket web + snap ring (opening toward the bottom, 100 deg)
        adds.append(xz(rounded_rect(-band / 2 - 1, -od / 2 - 2.2, band / 2 + 1, z_peg + 2.6, 1.2), -1.6, 0))
        adds.append(box(-band / 2, -so, -od / 2 - .4, band / 2, -1.5, od / 2 + .4))
        adds.append(yz(circle(ri + wall, -so, 0), -band / 2, band / 2))
        cuts.append(yz(circle(ri, -so, 0), -band / 2 - 1, band / 2 + 1))
        gap = 2 * ri * sin(radians(50)) * .92
        cuts.append(yz(polygon([(-so - gap / 2, 0), (-so + gap / 2, 0), (-so + gap / 2 + 4, -od), (-so - gap / 2 - 4, -od)]), -band / 2 - 1, band / 2 + 1))
        # wall peg
        adds.append(cyl((0, -.1, z_peg), (0, 4, z_peg), peg))
        adds.append(sphere((0, 4, z_peg), peg * .9))
        ctx.note(f'Fascetta per tubo Ø {od:g} mm (anello Ø {2 * ri:.2f} mm, apertura a scatto verso il basso), asse a {so:.1f} mm dal muro; '
                 f'perno Ø {peg:.2f} mm nel foro Ø {peg_d + .1:g} mm a {z_peg:.1f} mm sopra il tubo. Passo consigliato {pitch:g} mm.')
        z_sh = zs_top - sh
        shield_parent_y = ys
    else:
        # shield on a short arm that drops in the peg hole above an integrated clip
        ys = -(so + od / 2 + 1.4 + 1.6 + .2)
        adds.append(cyl((0, -.05, z_peg), (0, ys - .4, z_peg), peg + 1.2))
        adds.append(cyl((0, 4, z_peg), (0, -.1, z_peg), peg))
        z_sh = z_peg + 1.5 - sh
        ctx.note(f'Scudetto con perno Ø {peg:.2f} mm per il foro Ø {peg_d + .1:g} mm sopra le clip della linea di irrigazione (passo {pitch:g} mm).')
    # shield plate with border, emblem and rivets (front toward -Y)
    st = 1.4
    yb, yf = ys, ys - st
    plate = mv(xz(heater(sw, sh), yb + .01, yf), (0, 0, z_sh))
    rim = mv(xz(heater(sw, sh), yf + .01, yf - .5), (0, 0, z_sh)).cut(mv(xz(heater(sw, sh, b=1.0), yf + 1, yf - 1), (0, 0, z_sh)))
    adds += [plate, rim]
    if em != 'none':
        ems = emblem_solids(em, 0, z_sh + sh * .5, (sw - 2) * (.75 if em == 'fleur' else .6), yf, .55, -1)
        adds += ems
    adds += _rivets([(-sw / 2 + 1.0, z_sh + sh - 1.0), (sw / 2 - 1.0, z_sh + sh - 1.0)], yf - .3, 1.0)
    if mode == 'clamp':
        adds.append(box(-sw * .3, yb - .02, -od * .2, sw * .3, y_ring_front + .6, zs_top - .3))
    p = mk('Fascetta con scudo' if mode == 'clamp' else 'Scudetto per clip', D.BRONZE, adds, cuts, role='pipe_clamp')
    if mode == 'clamp':
        _port(p, 'drip_tube', 2 * ri, (0, -so, 0), (1, 0, 0), band, tube=od)
    _port(p, 'peg', peg, (0, 0, z_peg), (0, 1, 0), 4)
    if not shared:
        ctx.note('Modulo servizi non disponibile: usati passo 40 mm e perno Ø 2 mm predefiniti.')
    return [p]


@piece('decor_dripper_cap', 'Gocciolatore in bronzo', 'Irrigazione',
       'Cappuccio decorativo a campana per il punto goccia: gambo Ø 4 mm per la presa del portagocciolatore dei servizi '
       '(o vano per un microgocciolatore commerciale), foro di uscita e puntale a goccia.',
       options=dict(stem=4.0, emitter_diameter=0, emitter_length=8, size=7))
def _dripper(ctx):
    o = ctx.o
    stem = o.num('stem', 4.0, 1.5, 8)
    ed = o.num('emitter_diameter', 0, 0, 12)
    el = o.num('emitter_length', 8, 2, 30)
    S = o.num('size', 7, 4, 20)
    cl = ctx.cl
    R = S / 2
    z0 = 0.
    # bell profile (r, z): collar, flare, rim bead, cone to the drip nipple (z down from 0)
    prof = (Outline((0, 0)).line(R * .62, 0).line(R * .62, -1.2).line(R * .5, -1.6)
            .line(R * .95, -S * .55).line(R, -S * .62).line(R * .95, -S * .7).line(R * .35, -S * .95)
            .line(R * .25, -S * 1.12).line(0, -S * 1.12).profile())
    adds = [revolve(prof)]
    adds.append(torus(R * .97, .45, (0, 0, -S * .62)))
    cuts = []
    if ed > 0:
        bore = ed + 2 * cl
        if bore > 2 * R * .95 - 2.4:
            raise ValueError('Gocciolatore: cappuccio troppo piccolo per l\'emettitore indicato (aumenta «size»)')
        adds.append(cyl((0, 0, -EPS), (0, 0, 3), bore + 2.4))
        cuts.append(cyl((0, 0, 3.1), (0, 0, 3 - el), bore))
        cuts.append(cyl((0, 0, 3 - el + .1), (0, 0, -S * 1.2), 1.6))
        p = mk('Gocciolatore (vano emettitore)', D.BRONZE, adds, cuts, role='dripper')
        _port(p, 'emitter', bore, (0, 0, 3), (0, 0, -1), el, emitter=ed)
    else:
        sd = stem - ctx.dia('press')
        adds.append(cyl((0, 0, -EPS), (0, 0, 4.2), sd))
        cuts.append(cyl((0, 0, 4.3), (0, 0, -S * 1.2), 1.2))
        p = mk('Gocciolatore in bronzo', D.BRONZE, adds, cuts, role='dripper')
        _port(p, 'stem', sd, (0, 0, 0), (0, 0, 1), 4.2, socket=stem + .2)
    ctx.note('Il cappuccio è estetico: la portata dipende dal gocciolatore reale/foro Ø 1,2 mm; nell\'habitat tenere i tubi fuori portata.')
    return [p]


@piece('decor_planter_niche', 'Nicchia con fioriera irrigata', 'Irrigazione',
       'Modulo di muro in conci burattati con nicchia ad arco ribassato e ghiera di conci, parete di fondo arretrata, '
       'merli in sommità; fori Ø 2 mm per le fascette ogni 40 mm sopra la linea a goccia, canale posteriore per il tubo '
       'di alimentazione con passaggio nella nicchia, fioriera in pietra estraibile con strato drenante e scarico.',
       length=140, height=16, options=dict(depth=30, niche=.74, recess=20, crenels=True, pipe_height=.62, trough_height=18))
def _planter_niche(ctx):
    o = ctx.o
    L = ctx.L
    Hw = ctx.H * ctx.course
    T = o.num('depth', 30, 12, 120)
    rec = o.num('recess', 20, 6, T - 4)
    nw = L * o.num('niche', .74, .3, .9)
    od = _drip_tube(ctx)
    pitch, peg_d, shared = _irrigation_defaults()
    cl = ctx.cl
    th = o.num('trough_height', 18, 8, Hw * .5)
    floor_z = 4.
    # niche: segmental arch, spring at 55% of the wall, rise 0.22 * width
    hs = max(floor_z + th + 10, Hw * .5)
    rise = nw * .2
    Ra = (nw * nw / 4 + rise * rise) / (2 * rise)
    za = hs + rise - Ra
    half = math.asin((nw / 2) / Ra)
    if hs + rise + 8 > Hw:
        raise ValueError('Nicchia: muro troppo basso per l\'arco (aumenta height)')
    # wall body (front face y = -T, back y = 0)
    adds = [box(-L / 2, -T, 0, L / 2, 0, Hw)]
    niche = (Outline((-nw / 2, floor_z)).line(nw / 2, floor_z).line(nw / 2, hs).arc_to(-nw / 2, hs, (0, za)).profile())
    cuts = [xz(niche, -T - 1, -T + rec)]
    # crenellations
    unit = max(7., ctx.module * 1.1)
    if o.flag('crenels', True):
        mw = unit * 1.6
        nm = max(2, int(L // (mw * 2)))
        pitch_m = L / nm
        for i in range(nm):
            x = -L / 2 + pitch_m * (i + .5)
            adds.append(tumbled_block(x - mw / 2, -T + .2, Hw - 1.2, x + mw / 2, -T * .35, Hw + ctx.course * 1.5, .9, ctx.rnd, .15))
    # stone faces: joints on the front, smaller ones on the recessed back wall
    keep = lambda x, z: not (abs(x) < nw / 2 + .3 and z < hs + (sqrt(max(Ra * Ra - x * x, 0)) + za - hs if abs(x) < nw / 2 else 0) + 1.5)
    keep2 = lambda x, z: math.hypot(x, z - za) > Ra + max(6., ctx.course * 1.4) + .6 or z < hs - .5
    cuts += joint_grooves_face(-L / 2, L / 2, 0, Hw, -T, ctx.course, unit, .6, .55, ctx.m.seed, y_dir=-1,
                               keep=lambda x, z: keep(x, z) and keep2(x, z))
    cuts += joint_grooves_face(-nw / 2, nw / 2, floor_z, hs + rise, -T + rec, ctx.course * .8, unit * .8, .5, .45, ctx.m.seed + 3, y_dir=-1)
    # voussoir ring in relief around the arch
    vd = max(6., ctx.course * 1.4)
    ring = (Outline((-nw / 2, hs)).arc_to(nw / 2, hs, (0, za), cw=True)
            .line((Ra + vd) * sin(half), za + (Ra + vd) * cos(half)).arc_to(-(Ra + vd) * sin(half), za + (Ra + vd) * cos(half), (0, za)).profile())
    adds.append(xz(ring, -T + .5, -T - .8))
    for sx in (-1, 1):   # jamb stones under the springers
        for k in range(int((hs - floor_z) // (ctx.course * 1.5))):
            z0 = floor_z + k * ctx.course * 1.5
            adds.append(tumbled_block(sx * nw / 2 + (0 if sx > 0 else -vd), -T - .8, z0 + .3, sx * nw / 2 + (vd if sx > 0 else 0), -T + .5, z0 + ctx.course * 1.5 - .3, .6, ctx.rnd, .1))
    cuts += voussoir_grooves(0, za, Ra - .3, Ra + vd + .3, 90 - degrees(half), 90 + degrees(half), max(7, int(nw / 9) | 1), -T - 1.2, -T + .1, .55)
    # irrigation: peg holes every pitch above the drip line on the back wall, rear channel + feed hole
    yb = -T + rec                                   # niche back face
    z_pipe = floor_z + th + (hs - floor_z - th) * o.num('pipe_height', .62, .2, .95)
    z_peg = z_pipe + od / 2 + 4
    n_c = max(1, int((nw - 2 * od - 8) // pitch))
    xs = [(-n_c * pitch / 2 + i * pitch) for i in range(n_c + 1)]
    for x in xs:
        cuts.append(cyl((x, yb - .1, z_peg), (x, yb + 5, z_peg), peg_d + .1))
    zr = z_pipe
    cuts.append(xz(rounded_rect(-L / 2 - 1, zr - od / 2 - .4, L / 2 + 1, zr + od / 2 + .4, od / 2 + .3), -od - 1.2, 1))
    xf = -nw / 2 + od + 3
    cuts.append(cyl((xf, 1, zr), (xf, yb - 1, zr), od + 2 * cl))     # feed through the back wall into the niche
    # niche floor drain to the back
    cuts.append(cyl((nw / 2 - 8, yb - 6, floor_z + .1), (nw / 2 - 8, yb - 6, -1), 4))
    wall = mk('Nicchia irrigata', D.STONE, adds, cuts, role='niche')
    for x in xs:
        _port(wall, 'peg', peg_d + .1, (x, yb, z_peg), (0, 1, 0), 5)
    _port(wall, 'feed', od + 2 * cl, (xf, 0, zr), (0, -1, 0), od / 2, tube=od)
    parts = [wall]
    # removable stone trough on the niche floor
    tl, tw = nw - 2 * (2 + cl), rec - 2 - cl
    tparts = None
    try:
        from . import services as S
        tparts = S.planter_trough(tl, tw, th, wall=2.4, drainage=min(5., th - 8), overflow=False, tube_diameter=od, masonry=ctx.m, label='Fioriera nicchia')
    except Exception:
        tparts = None
    yc = yb - tw / 2 - cl
    if tparts:
        for q in tparts:
            q['_shape'] = q['_shape'].translate(V((q['position'][0], yc + q['position'][1], floor_z + q['position'][2])))
            place(q, 0, 0, 0)
            q['decor_ports'] = []
            q['_explode'] = (0, -60, 0)
            q['_print_rot'] = []
        parts += tparts
    else:
        a2, c2, _ = _trough(ctx, tl, tw, th, 'stone')
        parts.append(mk('Fioriera nicchia', D.STONE, [s.translate(V((0, yc, floor_z))) for s in a2], [s.translate(V((0, yc, floor_z))) for s in c2], role='planter', explode=(0, -60, 0)))
    ctx.note(f'Nicchia {nw:.0f} mm, profondità {rec:g} mm; linea a goccia Ø {od:g} mm a z = {z_pipe:.1f} mm con {len(xs)} fori Ø {peg_d + .1:g} mm '
             f'per «decor_pipe_clamp» (passo {pitch:g} mm); tubo di alimentazione nel canale posteriore (stessa quota) e passante nella nicchia a x = {xf:.1f} mm.')
    return parts


@piece('decor_lattice_window', 'Finestrella a grata', 'Porte e finestre',
       'Finestrella ad arco a tutto sesto con ghiera di conci, inserto a grata quadrata (ferro) in battuta e cassonetto '
       'posteriore con sede LED per il bagliore caldo.',
       width=12, height=4, options=dict(frame=3.2, depth=4, grid=3.0, bar=.9, light_box=True))
def _lattice_window(ctx):
    o = ctx.o
    w = ctx.W
    hs = ctx.H * ctx.course
    fr = o.num('frame', 3.2, 1.5, 15)
    dep = o.num('depth', 4, 2.5, 30)
    apex = hs + w / 2
    adds = [xz(round_arch(w, hs, 0, fr), -1.0, dep)]
    cuts = [xz(round_arch(w, hs, 0, 0), -2, dep + 1)]
    cuts += voussoir_grooves(0, hs, w / 2 - .2, w / 2 + fr + .5, 0, 180, 7, -1.6, -.6, .45)
    for sx in (-1, 1):
        for zz in (hs * .33, hs * .66):
            cuts.append(box(sx * (w / 2 - .2), -1.6, zz - .22, sx * (w / 2 + fr + .5), -.6, zz + .22))
    adds.append(xz(rounded_rect(-w / 2 - fr - .8, -1.4, w / 2 + fr + .8, .2, .4), -2.2, dep))
    reb = 1.4
    cuts.append(xz(round_arch(w, hs, 0, 1.0), dep - reb, dep + 1))
    frame = mk('Finestrella', D.STONE, adds, cuts, role='window', print_rot=[((1, 0, 0), -90)])
    # grid insert
    g = o.num('grid', 3.0, 1.2, 10)
    bw = o.num('bar', .9, .5, 3)
    yi0, yi1 = dep - reb + .1, dep - .1
    plate = xz(round_arch(w, hs, 0, 1.0 - ctx.cl), yi0, yi1)
    holes = []
    nx = max(1, int(round(w / g)))
    pitch = w / nx
    z = bw
    while z < apex:
        for i in range(nx):
            x0 = -w / 2 + i * pitch + bw / 2
            holes.append(xz(rounded_rect(x0, z, x0 + pitch - bw, z + pitch - bw, .2), yi0 - 1, yi1 + 1))
        z += pitch
    clip = xz(round_arch(w - 2 * bw * .0, hs, 0, -.01), yi0 - 1, yi1 + 1)
    grid = mk('Grata', D.IRON, [plate], [D.compound(holes).intersect(clip)], role='window_insert', explode=(0, 10, 0), print_rot=[((1, 0, 0), -90)])
    parts = [frame, grid]
    if o.flag('light_box', True):
        parts.append(_light_box(ctx, 'Cassonetto luce', w + 2.0 + 2 * ctx.cl, hs, apex + 1.0, dep, 1., 'round'))
    return parts


# ===========================================================================
# Habitat e tunnel
# ===========================================================================
def _ytube_revolve(prof):
    """Revolve an (r, y) profile around the Y axis (habitat tubes run through walls along Y)."""
    return revolve(prof, 360, (0, 0, 0), (0, 1, 0), (1, 0, 0))


def _collar_part(ctx, od, y0, width, name='Collare dorato', rivets=12, z0=0.):
    """Golden band ring with edge beads and rivets that slides over a habitat tube (axis Y)."""
    ri = od / 2 + ctx.cl
    t = 1.8
    prof = polygon([(ri, y0), (ri + t, y0), (ri + t, y0 + width), (ri, y0 + width)])
    adds = [_ytube_revolve(prof)]
    for yy in (y0 + .9, y0 + width - .9):
        adds.append(torus(ri + t - .15, .75, (0, yy, 0), (0, 1, 0)))
    for k in range(rivets):
        a = 2 * pi * (k + .5) / rivets
        adds.append(sphere(((ri + t) * cos(a), y0 + width / 2, (ri + t) * sin(a)), 2.2))
    ring = mk(name, D.GOLD, adds, [_ytube_revolve(polygon([(0, y0 - 1), (ri, y0 - 1), (ri, y0 + width + 1), (0, y0 + width + 1)]))],
              role='tube_collar', explode=(0, -30, 0), print_rot=[((1, 0, 0), 90)])
    if z0:
        ring['_shape'] = ring['_shape'].translate(V((0, 0, z0)))
    _port(ring, 'tube_collar', 2 * ri, (0, y0, z0), (0, 1, 0), width, tube=od)
    return ring


@piece('habitat_tube_port', 'Passaggio per tubo trasparente', 'Habitat e tunnel',
       'Raccordo a muro o torre per tubi trasparenti da habitat: bicchiere con battuta (il tubo appoggia sul gradino e il '
       'passaggio resta pari al diametro interno), flangia a conci con viti, bordi arrotondati, collare dorato con ribattini separato.',
       options=dict(tube_diameter=55, tube_wall=2, socket_depth=14, wall_thickness=0, flange=9, double=False, collar=True, screws=3))
def _tube_port(ctx):
    o = ctx.o
    od = o.num('tube_diameter', 55, 20, 160)
    tw = o.num('tube_wall', 2, .8, 6)
    sd = o.num('socket_depth', 14, 6, 60)
    wt = o.num('wall_thickness', 0, 0, 200) or ctx.s.thickness * ctx.module
    fl = o.num('flange', 9, 4, 40)
    cl = ctx.cl
    idd = od - 2 * tw
    ctx.bore(idd, 'Tubo')
    F = 3.
    rs = od / 2 + cl                 # socket
    ri = idd / 2                     # passage = tube inner diameter
    ro = rs + 2.4                    # sleeve outside (goes through the wall hole)
    Rf = od / 2 + fl
    dbl = o.flag('double', False)
    end = wt + (sd if dbl else 0)
    pr = Outline((rs, -F + .8))
    pr.arc_to(rs + .8, -F, (rs + .8, -F + .8), cw=True)
    pr.line(Rf - 1.2, -F).arc_to(Rf, -F + 1.2, (Rf - 1.2, -F + 1.2)).line(Rf, 0).line(ro, 0).line(ro, end)
    if dbl:
        pr.line(rs + .8, end).arc_to(rs, end - .8, (rs + .8, end - .8), cw=True).line(rs, end - sd).line(ri, end - sd).line(ri, -F + sd).line(rs, -F + sd)
    else:
        pr.line(ri + 1.2, end).arc_to(ri, end - 1.2, (ri + 1.2, end - 1.2), cw=True).line(ri, -F + sd).line(rs, -F + sd)
    body = _ytube_revolve(pr.profile())
    adds = [body]
    cuts = []
    # stone ring joints on the flange face + screw holes
    nj = max(8, int(2 * pi * (rs + Rf) / 2 / 9))
    for k in range(nj):
        cuts.append(rot(box(rs + 1.5, -F - 1, -.25, Rf + 1, -F + .45, .25), (0, 1, 0), 360 * k / nj))
    ns = o.int('screws', 3, 0, 8)
    rsc = (ro + Rf) / 2 + .3
    if ns and Rf - ro < 4.5:
        ctx.warn('Flangia troppo stretta per le viti: aumenta «flange»')
        ns = 0
    for k in range(ns):
        a = 2 * pi * (k + .5) / ns
        x, z = rsc * cos(a), rsc * sin(a)
        cuts.append(cyl((x, 1, z), (x, -F - 1, z), 2.6))
        cuts.append(revolve(polygon([(0, -F - .01), (2.9, -F - .01), (1.3, -F + 1.6), (0, -F + 1.6)]), 360, (x, 0, z), (0, 1, 0), (1, 0, 0)))
    if ri * 2 > od - .01:
        raise ValueError('Passaggio tubo: il diametro interno deve essere minore di quello esterno')
    p = mk('Passaggio tubo', D.STONE, adds, cuts, role='tube_port', print_rot=[((1, 0, 0), 90)])
    _port(p, 'tube_socket', 2 * rs, (0, -F, 0), (0, 1, 0), sd, tube=od, passage=idd)
    _port(p, 'wall_hole', 2 * ro + 2 * cl, (0, 0, 0), (0, 1, 0), wt)
    parts = [p]
    if o.flag('collar', True):
        parts.append(_collar_part(ctx, od, -F - 16, 11))
    ctx.note(f'Tubo Ø {od:g} × {tw:g} mm: bicchiere Ø {2 * rs:.2f} × {sd:g} mm, passaggio Ø {idd:.1f} mm a filo del tubo; '
             f'foro nel muro Ø {2 * ro + 2 * cl:.1f} mm (spessore {wt:g} mm), flangia Ø {2 * Rf:.0f} mm con {ns} viti Ø 2,5 mm svasate.')
    return parts


@piece('habitat_tube_collar', 'Collare dorato per tubo', 'Habitat e tunnel',
       'Fascia ad anello con cordoni ai bordi e ribattini, da infilare sul tubo trasparente (decorazione delle giunzioni).',
       options=dict(tube_diameter=55, band=11, rivets=12))
def _tube_collar(ctx):
    o = ctx.o
    od = o.num('tube_diameter', 55, 20, 160)
    ctx.bore(od - 4, 'Tubo')
    return [_collar_part(ctx, od, 0, o.num('band', 11, 5, 40), rivets=o.int('rivets', 12, 0, 48))]


TUNNEL_MODULES = ('straight', 'corner', 't', 'cross', 'ramp', 'end', 'coupler')


class _Tunnel:
    """Rectangular habitat tunnel cross-sections and joints (axis along the arm, floor at z = 0)."""

    def __init__(self, ctx):
        o = ctx.o
        self.a = o.num('inner', 40, 30, 120)          # inner width = inner height
        self.t = o.num('wall', 3, 2, 8)
        self.sp = o.num('spigot', 10, 5, 30)
        self.cl = ctx.fit('sliding')                  # spigot in socket
        self.snap = ctx.fit('snap')                   # click ridges
        self.seat = ctx.fit('seat')                   # inspection lids
        self.jw = min(1.4, self.t - .8)               # wall of the male spigot / female socket
        a, t = self.a, self.t
        self.outer = rounded_rect(-a / 2 - t, -t, a / 2 + t, a + t, t + 1.5)
        self.inner = rounded_rect(-a / 2, 0, a / 2, a, 2.5)
        j = t - self.jw                               # spigot reduction per side
        self.male = rounded_rect(-a / 2 - t + j, -t + j, a / 2 + t - j, a + t - j, t + 1.5 - j)
        c = self.cl
        self.female = rounded_rect(-a / 2 - t + j - c, -t + j - c, a / 2 + t - j + c, a + t - j + c, t + 1.5 - j + c)
        self.ridge = .6
        ctx.bore(a, 'Tunnel')

    def arm(self, adds, cuts, ang, L, sex, start=None):
        """Arm from the node centre to a port at distance L along angle ``ang`` (deg)."""
        c, s = cos(radians(ang)), sin(radians(ang))
        d = (c, s, 0.)
        lat = (-s, c, 0.)
        back = self.a / 2 + self.t if start is None else start
        P = lambda w: (c * w, s * w, 0.)
        sp, t = self.sp, self.t
        if sex == 'male':
            adds.append(D.plane_prism(self.outer, P(-back), d, lat, L + back))
            adds.append(D.plane_prism(self.male, P(L - EPS), d, lat, sp + EPS))
            for sg in (-1, 1):   # snap ridges on both side faces
                y = sg * (self.a / 2 + self.jw)
                q = (c * (L + sp / 2) + lat[0] * y, s * (L + sp / 2) + lat[1] * y)
                adds.append(cyl((q[0], q[1], 4), (q[0], q[1], self.a - 4), 2 * self.ridge))
                for zz in (4, self.a - 4):
                    adds.append(sphere((q[0], q[1], zz), 2 * self.ridge))
            cuts.append(D.plane_prism(self.inner, P(-back - 1), d, lat, L + back + sp + 2))
        else:
            adds.append(D.plane_prism(self.outer, P(-back), d, lat, L + back))
            cuts.append(D.plane_prism(self.female, P(L - sp - .3), d, lat, sp + .3 + 1))
            for sg in (-1, 1):
                y = sg * (self.a / 2 + self.jw + self.cl)
                q = (c * (L - sp / 2) + lat[0] * y, s * (L - sp / 2) + lat[1] * y)
                cuts.append(cyl((q[0], q[1], 4 - self.snap), (q[0], q[1], self.a - 4 + self.snap), 2 * (self.ridge + self.snap)))
                for zz in (4 - self.snap, self.a - 4 + self.snap):
                    cuts.append(sphere((q[0], q[1], zz), 2 * (self.ridge + self.snap)))
            cuts.append(D.plane_prism(self.inner, P(-back - 1), d, lat, L + back + 1 - sp - .3 + EPS))

    def vents(self, cuts, pts):
        for x, y in pts:
            cuts.append(cyl((x, y, self.a - 1), (x, y, self.a + self.t + 1), 3.0))


@piece('habitat_tunnel_square', 'Tunnel rettangolare 4 cm', 'Habitat e tunnel',
       'Rete di tunnel interrati a sezione interna 40 × 40 mm, parete 3 mm, spigoli interni arrotondati: moduli diritto, curva, T, '
       'croce, rampa (raccordi in piano), terminale con coperchio d\'ispezione e manicotto; innesti maschio/femmina a scatto con '
       'passaggio interno continuo; fori d\'aerazione Ø 3 mm.',
       length=100, options=dict(module='straight', inner=40, wall=3, spigot=10, rise=40, vents=True, lid=True))
def _tunnel(ctx):
    o = ctx.o
    T = _Tunnel(ctx)
    mod = o.choice('module', 'straight', TUNNEL_MODULES)
    L = ctx.L
    a, t = T.a, T.t
    adds, cuts = [], []
    arm_L = max(a / 2 + t + T.sp + 6, L / 2)
    parts = []
    if mod == 'straight':
        T.arm(adds, cuts, 0, L, 'male', start=0)
        # female end at x = 0: build as an arm pointing -X of length 0 (socket inside the body)
        adds2, cuts2 = [], []
        T.arm(adds2, cuts2, 180, 0, 'female', start=-T.sp - .3 - 6) if False else None
        cuts.append(D.plane_prism(T.female, (-1, 0, 0), (1, 0, 0), (0, 1, 0), T.sp + .3 + 1))
        for sg in (-1, 1):
            y = sg * (a / 2 + T.jw + T.cl)
            cuts.append(cyl((T.sp / 2, y, 4 - T.snap), (T.sp / 2, y, a - 4 + T.snap), 2 * (T.ridge + T.snap)))
            for zz in (4 - T.snap, a - 4 + T.snap):
                cuts.append(sphere((T.sp / 2, y, zz), 2 * (T.ridge + T.snap)))
        if o.flag('vents', True):
            T.vents(cuts, [(x, 0) for x in [T.sp + 8 + k * 20 for k in range(int((L - T.sp - 14) // 20) + 1)] if x < L - 6])
        p = mk('Tunnel diritto', D.CLEAR, adds, cuts, role='tunnel')
        _port(p, 'tunnel_female', a, (0, 0, 0), (-1, 0, 0), T.sp, inner=a)
        _port(p, 'tunnel_male', a, (L, 0, 0), (1, 0, 0), T.sp, inner=a)
        parts.append(p)
    elif mod in ('corner', 't', 'cross'):
        arms = {'corner': [(180, 'female'), (90, 'male')], 't': [(180, 'female'), (0, 'male'), (90, 'male')],
                'cross': [(180, 'female'), (0, 'male'), (90, 'male'), (270, 'male')]}[mod]
        for ang, sex in arms:
            T.arm(adds, cuts, ang, arm_L, sex)
        if o.flag('vents', True):
            T.vents(cuts, [(0, 0)])
        p = mk({'corner': 'Curva a 90°', 't': 'Raccordo a T', 'cross': 'Incrocio'}[mod], D.CLEAR, adds, cuts, role='tunnel')
        for ang, sex in arms:
            _port(p, 'tunnel_' + sex, a, (arm_L * cos(radians(ang)), arm_L * sin(radians(ang)), 0), (cos(radians(ang)), sin(radians(ang)), 0), T.sp, inner=a)
        parts.append(p)
    elif mod == 'coupler':
        T.arm(adds, cuts, 0, T.sp + 4, 'female', start=T.sp + 4)
        T.arm(adds, cuts, 180, T.sp + 4, 'female', start=T.sp + 4)
        p = mk('Manicotto doppia femmina', D.CLEAR, adds, cuts, role='tunnel')
        parts.append(p)
    elif mod == 'end':
        Le = max(L * .6, 2 * T.sp + 30)
        adds.append(D.plane_prism(T.outer, (0, 0, 0), (1, 0, 0), (0, 1, 0), Le))
        cuts.append(D.plane_prism(T.female, (-1, 0, 0), (1, 0, 0), (0, 1, 0), T.sp + .3 + 1))
        for sg in (-1, 1):
            y = sg * (a / 2 + T.jw + T.cl)
            cuts.append(cyl((T.sp / 2, y, 4 - T.snap), (T.sp / 2, y, a - 4 + T.snap), 2 * (T.ridge + T.snap)))
            for zz in (4 - T.snap, a - 4 + T.snap):
                cuts.append(sphere((T.sp / 2, y, zz), 2 * (T.ridge + T.snap)))
        cuts.append(D.plane_prism(T.inner, (T.sp, 0, 0), (1, 0, 0), (0, 1, 0), Le - T.sp - t))
        # inspection opening in the roof with a rebate for the lid
        x0, x1 = T.sp + 4, Le - t - 3
        cuts.append(xy(rounded_rect(x0, -a / 2 + 3, x1, a / 2 - 3, 3), a - 1, a + t + 1))
        cuts.append(xy(rounded_rect(x0 - 2, -a / 2 + 1, x1 + 2, a / 2 - 1, 4.5), a + t - 1.5, a + t + 1))
        p = mk('Terminale d\'ispezione', D.CLEAR, adds, cuts, role='tunnel')
        _port(p, 'tunnel_female', a, (0, 0, 0), (-1, 0, 0), T.sp, inner=a)
        parts.append(p)
        if o.flag('lid', True):
            c = T.seat
            lid = [xy(rounded_rect(x0 - 2 + c, -a / 2 + 1 + c, x1 + 2 - c, a / 2 - 1 - c, 4.5 - c), a + t - 1.5 + .05, a + t),
                   xy(rounded_rect(x0 + c, -a / 2 + 3 + c, x1 - c, a / 2 - 3 - c, 3 - c), a + .2, a + t - 1.4)]
            lcuts = [xy(capsule((x1 - 10, 0), (x1 - 4, 0), 2.6), a + t - .8, a + t + 1)]
            parts.append(mk('Coperchio d\'ispezione', D.CLEAR, lid, lcuts, role='tunnel_lid', explode=(0, 0, 25)))
    elif mod == 'ramp':
        from ...domain.track import TrackPath
        from ..track.path import frames as path_frames
        rise = o.num('rise', 40, 5, 300)
        Lr = max(L, rise / tan(radians(28)) + 2 * T.sp)
        fr = path_frames(TrackPath(length=Lr, rise=rise, ease=.45))
        slope = degrees(atan2(rise, Lr * .55))
        if slope > 35:
            ctx.warn(f'Rampa: pendenza massima ~{slope:.0f}° (consigliati ≤ 30° con gradini antiscivolo)')
        b = Body('Rampa tunnel', D.CLEAR, 'tunnel')
        # section (u = lateral left, v = up of the path)
        b.sweep('add', fr, rounded_rect(-a / 2 - t, -t, a / 2 + t, a + t, t + 1.5), 'guscio')
        adds.append(b.adds[0][0])
        b2 = Body('x')
        b2.sweep('add', fr, rounded_rect(-a / 2, 0, a / 2, a, 2.5), 'vano')
        inner_sweep = b2.adds[0][0]
        # female socket at the start, male spigot at the end (level ends)
        cuts.append(D.plane_prism(T.female, (-1, 0, 0), (1, 0, 0), (0, 1, 0), T.sp + .3 + 1))
        for sg in (-1, 1):
            y = sg * (a / 2 + T.jw + T.cl)
            cuts.append(cyl((T.sp / 2, y, 4 - T.snap), (T.sp / 2, y, a - 4 + T.snap), 2 * (T.ridge + T.snap)))
        adds.append(D.plane_prism(T.male, (Lr - EPS, 0, rise), (1, 0, 0), (0, 1, 0), T.sp + EPS))
        for sg in (-1, 1):
            y = sg * (a / 2 + T.jw)
            adds.append(cyl((Lr + T.sp / 2, y, rise + 4), (Lr + T.sp / 2, y, rise + a - 4), 2 * T.ridge))
        cuts.append(inner_sweep.cut(box(-5, -a, -a, T.sp + .3, a, 3 * a)))
        cuts.append(D.plane_prism(T.inner, (Lr - 1, 0, rise), (1, 0, 0), (0, 1, 0), T.sp + 2))
        # anti-slip cleats on the sloped floor (half-round, 1.5 mm)
        for f in fr[2:-2:2]:
            if abs(f.t[2]) > .12:
                adds.append(D.plane_prism(rounded_rect(-.9, -.4, .9, 1.4, .85), f.at(-a / 2 + .5, 0, 0), f.l, f.t, a - 1))
        p = mk('Rampa tunnel', D.CLEAR, adds, cuts, role='tunnel')
        _port(p, 'tunnel_female', a, (0, 0, 0), (-1, 0, 0), T.sp, inner=a)
        _port(p, 'tunnel_male', a, (Lr, 0, rise), (1, 0, 0), T.sp, inner=a)
        parts.append(p)
        ctx.note(f'Rampa {Lr:.0f} mm per un dislivello di {rise:g} mm, estremità in piano, listelli antiscivolo.')
    ctx.note(f'Sezione interna {a:g} × {a:g} mm (spigoli r 2,5), parete {t:g} mm; innesto maschio {T.sp:g} mm con gioco {T.cl} mm e '
             f'nervature a scatto da {T.ridge:g} mm; il passaggio interno resta {a:g} mm anche sul giunto. Interrare con terriccio '
             'non compatto e tenere aperti i fori d\'aerazione.')
    return parts


@piece('habitat_chamber_floor', 'Sala ad arco con pavimento estraibile', 'Habitat e tunnel',
       'Grande camera a volta ribassata aperta sul fronte (vista dal vetro), ghiera di conci e pareti a filari; '
       'vassoio-pavimento estraibile su mensole con bordo alto per la lettiera, intagli per gli ingressi laterali '
       'a innesto femmina compatibili con il tunnel 40 × 40.',
       length=180, width=130, height=16, options=dict(wall=3.2, lip=22, ports='both', inner=40, rise=.22))
def _chamber(ctx):
    o = ctx.o
    L, Wd = ctx.L, ctx.W
    Hs = ctx.H * ctx.course
    wl = o.num('wall', 3.2, 2.4, 10)
    lip = o.num('lip', 22, 6, 80)
    ports = o.choice('ports', 'both', ('none', 'left', 'right', 'both'))
    T = _Tunnel(ctx)
    rise = L * o.num('rise', .22, .08, .5)
    Ra = (L * L / 4 + rise * rise) / (2 * rise)
    za = Hs + rise - Ra
    half = math.asin((L / 2) / Ra)
    ledge_z = 6.
    if Hs < lip + T.a + 12:
        raise ValueError('Sala: pareti troppo basse per bordo lettiera e ingressi (aumenta height)')
    # outer shell: walls + segmental vault, front open (y = -Wd/2 front, +Wd/2 back)
    Lo = L + 2 * wl
    Rao = Ra + wl
    outer = (Outline((-Lo / 2, 0)).line(Lo / 2, 0).line(Lo / 2, za + sqrt(Rao * Rao - (Lo / 2) ** 2))
             .arc_to(-Lo / 2, za + sqrt(Rao * Rao - (Lo / 2) ** 2), (0, za)).profile())
    inner = (Outline((-L / 2, -1)).line(L / 2, -1).line(L / 2, Hs).arc_to(-L / 2, Hs, (0, za)).profile())
    adds = [xz(outer, -Wd / 2, Wd / 2 + wl)]
    cuts = [xz(inner, -Wd / 2 - 1, Wd / 2)]
    adds.append(box(-Lo / 2, -Wd / 2, -EPS, Lo / 2, Wd / 2 + wl, 3))          # base slab (floor of the shell)
    # voussoir ring on the front arch + coursing on the front piers
    vd = max(8., ctx.course * 1.6)
    ring = (Outline((-L / 2, Hs)).arc_to(L / 2, Hs, (0, za), cw=True)
            .line((Ra + vd) * sin(half), za + (Ra + vd) * cos(half)).arc_to(-(Ra + vd) * sin(half), za + (Ra + vd) * cos(half), (0, za)).profile())
    adds.append(xz(ring, -Wd / 2 + .5, -Wd / 2 - 1.0))
    cuts += voussoir_grooves(0, za, Ra - .3, Ra + vd + .3, 90 - degrees(half), 90 + degrees(half), max(9, int(L / 12) | 1), -Wd / 2 - 1.4, -Wd / 2 + .1, .6)
    for sx in (-1, 1):
        adds.append(box(sx * L / 2, -Wd / 2 - 1.0, 0, sx * (L / 2 + wl + 2), -Wd / 2 + .5, Hs))
    # floor ledges along the side and back walls
    for sx in (-1, 1):
        adds.append(box(sx * (L / 2 - 3), -Wd / 2 + 8, ledge_z - 3, sx * L / 2 + sx * EPS, Wd / 2 + EPS, ledge_z))
    adds.append(box(-L / 2 - EPS, Wd / 2 - 3, ledge_z - 3, L / 2 + EPS, Wd / 2 + EPS, ledge_z))
    # side entrances with female tunnel sockets (boss outside the wall)
    z_floor = ledge_z + 3                    # top of the tray floor
    sides = {'left': [-1], 'right': [1], 'both': [-1, 1], 'none': []}[ports]
    shell_cuts_ports = []
    for sx in sides:
        ang = 0 if sx > 0 else 180
        b_adds, b_cuts = [], []
        x_face = sx * (L / 2 + wl)
        # boss (outer tunnel section) protruding by the socket depth
        c, s = cos(radians(ang)), sin(radians(ang))
        adds.append(D.plane_prism(T.outer, (x_face - sx * wl - sx * 1, 0, z_floor), (c, s, 0), (-s, c, 0), T.sp + 1 + wl))
        cuts.append(D.plane_prism(T.female, (x_face + sx * (T.sp) - sx * (T.sp + .3), 0, z_floor), (c, s, 0), (-s, c, 0), T.sp + .3 + 1))
        cuts.append(D.plane_prism(T.inner, (x_face - sx * (wl + 2), 0, z_floor), (c, s, 0), (-s, c, 0), wl + 2.5))
        for sg in (-1, 1):
            y = sg * (T.a / 2 + T.jw + T.cl)
            xq = x_face + sx * T.sp / 2
            cuts.append(cyl((xq, y, z_floor + 4 - T.snap), (xq, y, z_floor + T.a - 4 + T.snap), 2 * (T.ridge + T.snap)))
            for zz in (z_floor + 4 - T.snap, z_floor + T.a - 4 + T.snap):
                cuts.append(sphere((xq, y, zz), 2 * (T.ridge + T.snap)))
    # coursing joints on the outer side walls
    for sx in (-1, 1):
        cuts += [rot(c_, (0, 0, 1), 90 * sx) for c_ in []]
    shell = mk('Sala ad arco', D.STONE, adds, cuts, role='chamber')
    for sx in sides:
        _port(shell, 'tunnel_female', T.a, (sx * (L / 2 + wl + T.sp), 0, z_floor), (sx, 0, 0), T.sp, inner=T.a)
    # removable floor tray with bedding lip and port notches
    c = ctx.cl
    tx0, tx1 = -L / 2 + c, L / 2 - c
    ty0, ty1 = -Wd / 2 + 2, Wd / 2 - c
    tf = 3.
    tray = [rbox(tx0, ty0, ledge_z, tx1, ty1, ledge_z + tf + lip, 1.2)]
    tcuts = [xy(rounded_rect(tx0 + 2.4, ty0 + 2.4, tx1 - 2.4, ty1 - 2.4, 4), ledge_z + tf, ledge_z + tf + lip + 1)]
    # front lip lower for viewing, with finger notches
    front_lip = min(lip, 12.)
    tcuts.append(box(tx0 + 12, ty0 - 1, ledge_z + tf + front_lip, tx1 - 12, ty0 + 3, ledge_z + tf + lip + 2))
    for sx in sides:
        tcuts.append(box(sx * (L / 2) - T.a / 2 - 4 if False else min(sx * L / 2, sx * (L / 2 - 4)) - (0 if sx > 0 else 0), -T.a / 2 - 1, ledge_z + tf, max(sx * L / 2, sx * (L / 2 - 4)) + sx * 2, T.a / 2 + 1, ledge_z + tf + lip + 1))
    floor = mk('Pavimento estraibile', D.WOOD, tray, tcuts, role='chamber_floor', explode=(0, -Wd * .8, 0))
    ctx.note(f'Sala {L:g} × {Wd:g} mm, altezza pareti {Hs:g} mm, volta con freccia {rise:.0f} mm; vassoio con bordo lettiera {lip:g} mm '
             f'(fronte {front_lip:g} mm) appoggiato su mensole, estraibile dal fronte; ingressi {T.a:g} × {T.a:g} mm a innesto tunnel.')
    if lip < 15:
        ctx.note('Per lo scavo la lettiera dovrebbe essere molto più profonda del bordo: usa il vassoio come base e la vasca dell\'habitat per lo strato profondo.')
    return [shell, floor]


@piece('habitat_wheel_mount', 'Supporto per ruota', 'Habitat e tunnel',
       'Supporto a sbalzo per una ruota da criceto del diametro indicato: base larga, montante rastremato con bordi arrotondati, '
       'mozzo con sede per cuscinetto 608 (22 × 7 mm) o foro per perno; perno separato con battuta.',
       options=dict(wheel_diameter=280, axle=8, bearing=True, clearance_floor=12, wheel_depth=90))
def _wheel_mount(ctx):
    o = ctx.o
    Dw = o.num('wheel_diameter', 280, 100, 400)
    ax = o.num('axle', 8, 4, 12)
    brg = o.flag('bearing', True)
    gap = o.num('clearance_floor', 12, 4, 60)
    wd = o.num('wheel_depth', 90, 30, 200)
    cl = ctx.cl
    if Dw < 200:
        ctx.warn(f'Ruota Ø {Dw:g} mm: troppo piccola (consigliati ≥ 200 mm per specie nane, ≥ 280 mm per il criceto dorato, schiena dritta).')
    elif Dw < 280:
        ctx.warn(f'Ruota Ø {Dw:g} mm: adatta a specie nane; per il criceto dorato servono ≥ 280 mm.')
    bt = 5.
    hz = bt + gap + Dw / 2                       # axle height
    B = max(Dw * .55, 90)
    depth = max(60., wd * .7)
    # upright: tapered plate (trapezoid in XZ) behind the wheel (+Y side), rounded edges
    yb = wd / 2 + 6
    adds = [rbox(-B / 2, yb - 6 - max(depth, wd * .8), 0, B / 2, yb + 10, bt, 2)]
    tpw, bw_ = 30., max(60., B * .6)
    prof = rounded_polygon([(-bw_ / 2, 0), (bw_ / 2, 0), (tpw / 2, hz), (-tpw / 2, hz)], [3, 3, 8, 8])
    adds.append(xz(prof, yb, yb + 6))
    adds.append(rbox(-B / 2, yb - 4, 0, B / 2, yb + 10, bt + 6, 2))
    hub_d = 34. if brg else ax + 14
    adds.append(cyl((0, yb + 6, hz), (0, yb - 6, hz), hub_d))
    adds.append(torus(hub_d / 2, 1.2, (0, yb - 6, hz), (0, 1, 0)))
    cuts = []
    if brg:
        bd = 22 + ctx.dia('press')       # 608 bearing press seat (22 mm + press fit)
        cuts.append(cyl((0, yb - 6.1, hz), (0, yb + 1, hz), bd))
        cuts.append(cyl((0, yb - 7, hz), (0, yb + 7, hz), 12))
    else:
        cuts.append(cyl((0, yb - 7, hz), (0, yb + 7, hz), ax + 2 * ctx.fit('loose')))
    # base cut-outs: none (no 6-12 mm gaps); screw/adhesive pads under the base
    stand = mk('Supporto ruota', D.WOOD, adds, cuts, role='wheel_mount')
    _port(stand, 'bearing_608' if brg else 'axle', 22 + ctx.dia('press') if brg else ax + 2 * ctx.fit('loose'), (0, yb - 6, hz), (0, 1, 0), 7 if brg else 12)
    # axle pin with collar (fits the bearing bore 8 mm or the plain hole)
    pl = 7 + 6 + 12 + 10
    pin = [cyl((0, yb - 6 + 7 - pl, hz), (0, yb - 6 + 7, hz), ax),
           cyl((0, yb - 6 - 2, hz), (0, yb - 6 - .2, hz), ax + 6)]
    pin_p = mk('Perno ruota', D.IRON, pin, role='wheel_axle', explode=(0, -40, 0))
    ctx.note(f'Asse a {hz:.0f} mm dal fondo (ruota Ø {Dw:g} mm, {gap:g} mm da terra); '
             + ('cuscinetto 608 (Ø 22 × 7, foro 8 mm) nella sede, ' if brg else f'perno Ø {ax:g} mm nel foro Ø {ax + 2 * ctx.fit("loose"):.1f} mm, ')
             + 'usare una ruota a superficie piena (senza raggi o pioli). Fissare il perno alla ruota: nessuna parte piccola deve potersi staccare.')
    return [stand, pin_p]
