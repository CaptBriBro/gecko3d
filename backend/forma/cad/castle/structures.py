"""Strutture del castello: mura, torri, mastio, porte, ponti, dettagli (B-rep esatto).

Convenzioni (mm, Z in alto):
    * spessori in moduli (``masonry.module``), altezze in corsi (``masonry.course``):
      altezza totale di ogni struttura = ``height * course`` (merli compresi);
    * lunghezze dei muri e lati delle torri quadrate arrotondati al modulo;
    * muro: asse lungo X centrato nell'origine, lato ESTERNO verso -Y (a destra
      del verso di percorrenza), lato interno (camminamento) verso +Y;
    * torri, mastio, porta: centro nell'origine; lati E=+X, N=+Y, W=-X, S=-Y.

Regola di collegamento (uguale per tutte le strutture)
------------------------------------------------------
Ogni «nodo» (torre, porta, mastio, bastione, sala, inserto) ha sui lati scelti
(``options['sides']``, es. 'E,W' o angoli in gradi) una SEDE femmina a coda di
rondine aperta in basso, centrata sull'asse del lato, sul piano di battuta a
distanza ``reach(settings, lato)`` dal centro (metà larghezza per le torri
quadrate, raggio per le tonde con battuta piana, apotema per le ottagonali).
Il muro termina con un TENONE maschio sporgente oltre la sua lunghezza L:

    distanza tra i centri di due nodi = reach_A + L + reach_B

La torre si cala dall'alto sui tenoni: nessuna fessura visibile sopra il muro.
Due nodi affiancati si uniscono con la 'dovetail_key' (chiave a farfalla).
Tenone alto min(receiver_courses, corsi fino al camminamento); sede alta
receiver_courses (default 8 corsi). Muri e nodi devono avere lo stesso
``thickness``. Le porte servizi (acqua/cavi/luce, services.py) stanno sull'asse
del connettore alle quote standard: un percorso prosegue da muro a torre.
"""
import contextlib
import math
from collections import Counter
import cadquery as cq
from ...domain.fits import resolve as resolve_fits
from ..brep_kit import Body as _Body, Outline, circle, polygon, rounded_rect, rounded_polygon, place, print_layout
from .masonry import (Mason, PlaneFace, RevFace, Paving, Voussoirs, Rect, Arch, prism_uvw, arch_profile,
                      arch_apex, arch_half, unit, TAU)
from .landscape import ruin_amount, ruin_tower, ruin_wall
from . import landscape

STONE = '#d2bd96'
STONE_DARK = '#b5a07c'
ROOF = '#a8412e'
SLAB = '#8f8a80'
WOOD = '#8a5a2e'
IRON = '#4d4d52'
EARTH = '#7d8a4a'
MAX_PARTS = 140

DIRS = {'E': 0., 'NE': 45., 'N': 90., 'NW': 135., 'W': 180., 'SW': 225., 'S': 270., 'SE': 315.}


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def Body(name, color='#c8c8c8', role='track', **kw):
    """brep_kit Body without the per-tool BRepCheck: every tool here is generated internally
    (prisms, revolves, lofts, tapers of closed profiles), and the finished parts are checked by
    the tests. Saves seconds on structures with hundreds of features."""
    kw.setdefault('check_tools', False)
    return _Body(name, color, role, **kw)


class _NoProgress:
    """Fallback while ``forma.cad.progress`` is not available: does nothing."""

    @staticmethod
    def report(done, total, label=''):
        return None

    @staticmethod
    def span(a, b):
        return contextlib.nullcontext()


def progress():
    """Progress registry (percentage loader); cancellations raise through it, never caught here."""
    try:
        from .. import progress as pr
        return pr
    except ImportError:
        return _NoProgress


def _is_cancel(e):
    return type(e).__name__ == 'Cancelled'


def _clamp(x, a, b):
    return max(a, min(b, x))


def _snap(x, step, lo=1):
    return max(lo, round(x / step)) * step


def _plane_z(z):
    return cq.Plane(origin=(0, 0, float(z)), xDir=(1, 0, 0), normal=(0, 0, 1))


def _loft(p0, z0, p1, z1):
    return cq.Solid.makeLoft([p0.wire(_plane_z(z0)), p1.wire(_plane_z(z1))], ruled=True)


def _taper(prof, z0, h, angle):
    face = cq.Face.makeFromWires(prof.wire(_plane_z(z0)))
    return cq.Solid.extrudeLinear(face, cq.Vector(0, 0, h), taper=angle)


def _plan_prism(body, op, prof, z0, z1, label=''):
    if abs(z1 - z0) < 1e-6:
        raise ValueError(f'Altezza non valida per «{label}»: {z1 - z0:.2f} mm (aumenta height)')
    return body.prism(op, (0, 0, z0), (0, 0, 1), (1, 0, 0), prof, z1 - z0, label)


def _chamfer_top(shape, z, size):
    """Bevel every edge lying on the plane z (merlon tops: all convex)."""
    if size <= .05:
        return shape
    es = [e for e in shape.Edges()
          if all(abs(e.positionAt(t).z - z) < 1e-5 for t in (0., .5, 1.))]  # cheaper than Vertices() per edge
    if not es:
        return shape
    try:
        out = shape.chamfer(size, None, es)
        return out if out.isValid() else shape
    except Exception:
        return shape


def _adiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def parse_sides(value, default=''):
    txt = str(value if value not in (None, '') else default).upper().replace(';', ',').replace(' ', '')
    out = []
    for tok in txt.split(','):
        if not tok or tok == 'NONE':
            continue
        if tok in DIRS:
            out.append(DIRS[tok])
        else:
            try:
                out.append(float(tok) % 360)
            except ValueError:
                raise ValueError(f'Lato non valido «{tok}»: usa E, N, W, S, NE… o un angolo in gradi')
    return out


def _fmt_sides(sides):
    inv = {v: k for k, v in DIRS.items()}
    return ', '.join(inv.get(x, f'{x:.0f}°') for x in sides) or 'nessuno'


# ---------------------------------------------------------------------------
# plan shapes (exact offsets)
# ---------------------------------------------------------------------------
class PlanTooSmall(ValueError):
    """A plan offset inward past its centre (radius <= 0): the structure is too small for its walls."""


def _check_offset(plan, o, margin=.3):
    if plan.inradius() + o < margin:
        raise PlanTooSmall(f'Pianta troppo piccola: {plan.inradius():.1f} mm dal centro, ma servono più di {-o + margin:.1f} mm '
                           '(spessore delle mura / camminamento): aumenta raggio o larghezza, oppure riduci thickness')


class PolyPlan:
    """Convex polygon given by edge normals (deg) and distances from the centre."""
    round = False

    def __init__(self, edges):
        self.edges = [(math.radians(a), float(h)) for a, h in edges]

    def verts(self, o=0.):
        out = []
        for i in range(len(self.edges)):
            a1, h1 = self.edges[i - 1]
            a2, h2 = self.edges[i]
            c1, s1, c2, s2 = math.cos(a1), math.sin(a1), math.cos(a2), math.sin(a2)
            det = c1 * s2 - s1 * c2
            out.append((((h1 + o) * s2 - (h2 + o) * s1) / det, ((h2 + o) * c1 - (h1 + o) * c2) / det))
        return out

    def segments(self, o=0.):
        v = self.verts(o)
        n = len(v)
        return [('line', v[i], v[(i + 1) % n], (math.cos(self.edges[i][0]), math.sin(self.edges[i][0])))
                for i in range(n)]

    def profile(self, o=0.):
        _check_offset(self, o)
        return polygon(self.verts(o))

    def reach(self, th):
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        return max(p[0] * d[0] + p[1] * d[1] for p in self.verts())

    def inradius(self):
        return min(h for _, h in self.edges)


class RoundPlan:
    round = True

    def __init__(self, r):
        self.r = float(r)

    def segments(self, o=0.):
        return [('arc', (0., 0.), self.r + o, 0., TAU)]

    def profile(self, o=0.):
        _check_offset(self, o)
        return circle(self.r + o)

    def reach(self, th):
        return self.r

    def inradius(self):
        return self.r


class DPlan:
    """D-shaped tower: half round toward -Y, rectangular back toward +Y."""
    round = False

    def __init__(self, w, b):
        self.w, self.b = float(w), float(b)

    def segments(self, o=0.):
        r, b = self.w / 2 + o, self.b / 2
        return [('line', (r, -b), (r, b + o), (1., 0.)), ('line', (r, b + o), (-r, b + o), (0., 1.)),
                ('line', (-r, b + o), (-r, -b), (-1., 0.)), ('arc', (0., -b), r, math.pi, TAU)]

    def profile(self, o=0.):
        _check_offset(self, o)
        r, b = self.w / 2 + o, self.b / 2
        ol = Outline((r, -b))
        ol.line(r, b + o).line(-r, b + o).line(-r, -b).arc_to(r, -b, (0., -b))
        return ol.profile()

    def reach(self, th):
        th = th % 360
        if abs(th - 270) < 1e-6:
            return self.b / 2 + self.w / 2
        if abs(th - 90) < 1e-6:
            return self.b / 2
        return self.w / 2

    def inradius(self):
        return min(self.w / 2, self.b / 2 + self.w / 4)


def _seg_len(sg):
    if sg[0] == 'line':
        return math.dist(sg[1], sg[2])
    return sg[2] * (sg[4] - sg[3])


def _seg_at(sg, u):
    """Point, unit tangent, outward normal at arc length u along a segment."""
    if sg[0] == 'line':
        d = unit((sg[2][0] - sg[1][0], sg[2][1] - sg[1][1], 0))
        return (sg[1][0] + d[0] * u, sg[1][1] + d[1] * u), (d[0], d[1]), sg[3]
    c, r, a0 = sg[1], sg[2], sg[3]
    a = a0 + u / r
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a)), (-math.sin(a), math.cos(a)), (math.cos(a), math.sin(a))


def _corner(sa, sb):
    ta = _seg_at(sa, _seg_len(sa))[1]
    tb = _seg_at(sb, 0)[1]
    return abs(ta[0] * tb[1] - ta[1] * tb[0]) > 1e-3 or ta[0] * tb[0] + ta[1] * tb[1] < 0


def _plan_faces(plan, key, z0, z1, o=0., o_bottom=None, inward=False, depth=0., ext_z=(True, True),
                center=(0., 0.), edge_lines=(False, False), outer=True):
    """Masonry faces of a plan outline band; o_bottom != o -> battered (scarp) band."""
    segs = plan.segments(o)
    bsegs = plan.segments(o if o_bottom is None else o_bottom)
    n = len(segs)
    cx, cy = center
    faces = []
    for i, (sg, bg) in enumerate(zip(segs, bsegs)):
        prev_c = _corner(segs[i - 1], sg) if n > 1 else False
        next_c = _corner(sg, segs[(i + 1) % n]) if n > 1 else False
        if sg[0] == 'line':
            p0b, p1b, nrm = bg[1], bg[2], sg[3]
            p0t, p1t = sg[1], sg[2]
            ud = unit((p1t[0] - p0t[0], p1t[1] - p0t[1], 0))
            lb, lt = math.dist(p0b, p1b), math.dist(p0t, p1t)
            dz = z1 - z0
            dt = (p0t[0] - p0b[0]) * ud[0] + (p0t[1] - p0b[1]) * ud[1]
            offn = (p0t[0] - p0b[0]) * nrm[0] + (p0t[1] - p0b[1]) * nrm[1]
            up = unit((nrm[0] * offn, nrm[1] * offn, dz))
            nvec = unit((nrm[0] * dz, nrm[1] * dz, -offn)) if abs(offn) > 1e-9 else (nrm[0], nrm[1], 0.)
            if inward:
                nvec = tuple(-x for x in nvec)

            def ur(z, lb=lb, lt=lt, dt=dt, z0=z0, dz=dz):
                t = _clamp((z - z0) / dz, 0, 1)
                return (dt * t, lb + (dt + lt - lb) * t)
            cv = not inward
            f = PlaneFace(f'{key}{i}', (p0b[0] + cx, p0b[1] + cy, z0), ud, nvec, z0, z1, urange=ur, up=up,
                          ext=(prev_c and cv, next_c and cv), ext_z=ext_z,
                          quoin=(1 if prev_c and cv else None, 0 if next_c and cv else None),
                          outer=outer, depth=depth, edge_lines=edge_lines)
        else:
            c, r, a0, a1 = sg[1], sg[2], sg[3], sg[4]
            f = RevFace(f'{key}{i}', (c[0] + cx, c[1] + cy), bg[2], r, z0, z1, a0, a1, inward=inward, ext_z=ext_z,
                        outer=outer, depth=depth, edge_lines=edge_lines)
        f.seg = i
        faces.append(f)
    return faces


def _face_u(face, sg, u):
    """Face coordinate of arc length u along the outline segment."""
    if face.kind == 'rev':
        return u * face.rref / sg[2]
    return u + face.urange(face.z1)[0]


def _distribute(L, mw, cw):
    """Merlon/crenel layout on a run of length L (merlons at both ends) -> crenel centres."""
    n = max(1, round((L + cw) / (mw + cw)))
    if n < 2:
        return []
    m = (L - (n - 1) * cw) / n
    return [m + cw / 2 + i * (m + cw) for i in range(n - 1)]


def _locate(plan, th):
    """Segment index, arc length u, point, tangent, normal where the ray at angle th leaves the outline."""
    d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
    best = None
    segs = plan.segments(0)
    for i, sg in enumerate(segs):
        L = _seg_len(sg)
        if sg[0] == 'line':
            p0, p1 = sg[1], sg[2]
            ex, ey = p1[0] - p0[0], p1[1] - p0[1]
            det = -d[0] * ey + d[1] * ex
            if abs(det) < 1e-12:
                continue
            t = (-p0[0] * ey + p0[1] * ex) / det
            uu = ((d[0] * t - p0[0]) * ex + (d[1] * t - p0[1]) * ey) / (ex * ex + ey * ey)
            if t <= 0 or not -1e-9 <= uu <= 1 + 1e-9:
                continue
            cand = (t, i, uu * L)
        else:
            c, r, a0, a1 = sg[1], sg[2], sg[3], sg[4]
            bq = -2 * (d[0] * c[0] + d[1] * c[1])
            disc = bq * bq - 4 * (c[0] ** 2 + c[1] ** 2 - r * r)
            if disc < 0:
                continue
            t = (-bq + math.sqrt(disc)) / 2
            a = math.atan2(t * d[1] - c[1], t * d[0] - c[0])
            rel = (a - a0) % TAU
            if rel > (a1 - a0) + 1e-9:
                continue
            cand = (t, i, rel * r)
        if best is None or cand[0] > best[0]:
            best = cand
    t, i, u = best
    p, tg, nr = _seg_at(segs[i], u)
    return i, u, p, tg, nr


# ---------------------------------------------------------------------------
# context / items
# ---------------------------------------------------------------------------
class Item:
    def __init__(self, body=None, faces=(), pose=(0, 0, 0, 0, 0), print_rot=None, split=False, structural=False,
                 explode=(0, 0, 0), shape=None, name=None, color=None, role=None):
        self.body, self.faces, self.pose = body, list(faces), pose
        self.print_rot, self.split, self.structural, self.explode = print_rot, split, structural, explode
        self.shape = shape
        self.name = name or (body.name if body else 'Parte')
        self.color = color or (body.color if body else STONE)
        self.role = role or (body.role if body else 'castle')


class Ctx:
    def __init__(self, s):
        self.s = s
        m = s.masonry
        stone_len = None
        if s.brick is not None:  # designed brick: masonry grid and stone size follow it
            m = m.model_copy(update=dict(module=s.brick.masonry.module, course=s.brick.masonry.course))
            stone_len = s.brick.length * s.brick.masonry.module
        self.m = m
        self.M, self.C = m.module, m.course
        self.T = s.thickness * self.M
        self.H = s.height * self.C
        # fits (forma.domain.fits): ``c`` = sliding fit of dovetail receivers / keys / portcullis;
        # every other mating feature reads ``ctx.fit(kind)`` (legacy: all equal to ``clearance``)
        self.fits = resolve_fits(s.fits, s.clearance)
        self.c = self.fits.get('sliding')
        self.mason = Mason(m, stone_len)
        self.items, self.notes, self.hooks, self.lights = [], [], [], []
        self.crenel = s.crenellations and s.height >= 6
        pc = 4 if s.height >= 10 else 3
        self.par_courses = pc if self.crenel else 0
        self.zw = self.H - self.par_courses * self.C
        self.z_sill = self.zw + (self.par_courses - 2) * self.C if self.crenel else self.H
        self.p = _clamp(.42 * self.T, 2.4, max(2.4, self.T - 2.4)) if s.walkway else self.T
        self.mw = self.opt('merlon', 1.5) * self.M
        self.cw = self.opt('crenel', 1.0) * self.M
        self.bevel = min(self.p * .25, self.C * .2, 1.2)
        self.dd = _clamp(.5 * self.M, 2.5, 8)
        self.dn = _clamp(.3 * self.T, 3, max(3, self.T * .45))
        self.dbeta = math.radians(15)
        self.df = self.dn + 2 * self.dd * math.tan(self.dbeta)
        if self.df > self.T - 2:
            self.dn = max(2., self.T - 2 - 2 * self.dd * math.tan(self.dbeta))
            self.df = self.dn + 2 * self.dd * math.tan(self.dbeta)
        self.rc = int(self.opt('receiver_courses', 8))
        self.pin_d = _clamp(.35 * self.M, 2, 5)
        self.cap_pin_d = _clamp(.3 * self.M, 1.6, 4)
        self.label = ''

    def fit(self, kind, legacy=None):
        """Clearance per side of a mating feature of type ``kind``."""
        return self.fits.get(kind, legacy)

    def dia(self, kind):
        """Clearance on a diameter (pins in holes): 2 × fit; legacy: ``clearance``."""
        return self.fits.diametral(kind)

    def opt(self, key, default):
        v = self.s.options.get(key, default)
        if isinstance(default, bool):
            return v if isinstance(v, bool) else str(v).lower() in ('1', 'true', 'si', 'sì', 'yes')
        if isinstance(default, (int, float)):
            try:
                return int(float(v)) if isinstance(default, int) else float(v)
            except (TypeError, ValueError):
                return default
        return v

    def add(self, body, faces=(), **kw):
        it = Item(body, faces, **kw)
        self.items.append(it)
        return it

    def add_parts(self, parts, pose=None, explode=(0, 0, 0), print_rot=None):
        """Parts returned by services.py (positioned with Body.part(position)).

        ``pose`` places the group: each part keeps its own local offset (e.g. the hatch lid of a
        floor sits in the hatch, not at the floor centre), turned with the group (pitch about X,
        then yaw about Z, as ``_pose``)."""
        for p in parts:
            x, y, z = p.get('position', (0, 0, 0))
            if pose is None:
                ps = (x, y, z, 0, 0)
            else:
                px, py, pz, yaw, pitch = pose
                cp, sp_ = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
                y, z = y * cp - z * sp_, y * sp_ + z * cp
                cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                ps = (px + x * cy_ - y * sy_, py + x * sy_ + y * cy_, pz + z, yaw, pitch)
            self.items.append(Item(None, (), pose=ps, shape=p['_shape'], name=p.get('name'), color=p.get('color'),
                                   role=p.get('mechanical_role'), explode=explode, print_rot=print_rot))

    # -- connectors ----------------------------------------------------
    def tenon_height(self, walk_top):
        return max(self.C, min(self.rc * self.C, walk_top))

    def tenon(self, body, p, d, zt, label='tenone'):
        """Male dovetail at point p (end face centre), pointing along unit 2D d."""
        if self.s.connector == 'dovetail':
            dd, n, f = self.dd, self.dn, self.df
            prof = polygon([(-1, -n / 2), (0, -n / 2), (dd, -f / 2), (dd, f / 2), (0, n / 2), (-1, n / 2)])
            body.prism('add', (p[0], p[1], 0), (0, 0, 1), (d[0], d[1], 0), prof, zt, label)
        elif self.s.connector == 'pins':
            self.pin_holes(body, p, d, zt)

    def receiver(self, body, p, d, zt, pad=0., label='sede'):
        """Female dovetail (open at the bottom) on the face point p, outward unit 2D d."""
        c = self.c
        if pad > 0:  # flat seat on curved faces, flush with the wall faces
            T = self.T
            body.prism('add', (p[0], p[1], 0), (0, 0, 1), (d[0], d[1], 0),
                       polygon([(-pad, -T / 2), (0, -T / 2), (0, T / 2), (-pad, T / 2)]), zt, 'battuta')
        if self.s.connector == 'dovetail':
            dd, n, tb = self.dd, self.dn, math.tan(self.dbeta)
            cb = c / math.cos(self.dbeta)
            e = .6
            w0 = n / 2 - e * tb + cb
            w1 = n / 2 + (dd + c) * tb + cb
            prof = polygon([(e, -w0), (-(dd + c), -w1), (-(dd + c), w1), (e, w0)])
            body.prism('cut', (p[0], p[1], -1), (0, 0, 1), (d[0], d[1], 0), prof, zt + c + 1, label)
        elif self.s.connector == 'pins':
            self.pin_holes(body, p, d, zt)

    def pin_holes(self, body, p, d, zt):
        dep = 1.6 * self.pin_d
        for z in self.pin_levels(zt):
            body.cylinder('cut', (p[0] - d[0] * dep, p[1] - d[1] * dep, z), (d[0], d[1], 0), self.pin_d + self.dia('press'),
                          dep + .5, 'foro perno')

    def pin_levels(self, zt):
        C = self.C
        lo = (math.floor(zt * .25 / C) + .5) * C
        hi = (math.floor(zt * .75 / C) + .5) * C
        return [lo, hi] if hi - lo > 2 * self.pin_d else [lo]

    def pin_part(self, count, what='perni di collegamento'):
        b = Body(f'Perno ×{count}', STONE_DARK, 'castle_pin')
        L = 3.2 * self.pin_d
        b.cylinder('add', (0, 0, 0), (0, 0, 1), self.pin_d, L, what)
        self.add(b)
        self.notes.append(f'Stampa {count} {what} Ø{self.pin_d:.1f} × {L:.1f} mm (un solo modello).')


# ---------------------------------------------------------------------------
# slits, windows, doors
# ---------------------------------------------------------------------------
def _face_frame(n):
    return (-n[1], n[0], 0.), (n[0], n[1], 0.)


def _slit(ctx, body, p, n, depth, zb, hs, style='simple'):
    """Arrow slit at outer point p (2D), outward normal n, through ``depth``.

    Outer arched slit + splayed inner embrasure (ruled loft, gabled 45° top: no supports).
    Returns (face half width outside, half width inside).
    """
    M, C = ctx.M, ctx.C
    t3, n3 = _face_frame(n)
    ws = _clamp(.24 * M, 1.6, 4)
    a = ws / 2
    outer_depth = depth * .5
    o = (p[0] + n[0], p[1] + n[1], 0)
    inward = (-n[0], -n[1], 0.)
    prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, arch_profile(0, a, a, zb + hs - a, zb), outer_depth + 1.2, 'feritoia')
    extra = 0.
    if style == 'cross':
        L = min(hs * .5, 3 * ws + 2)
        zc = zb + hs * .6
        prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, rounded_rect(-L / 2, zc - a, L / 2, zc + a, a * .999),
                  outer_depth + 1.2, 'feritoia a croce')
        extra = L / 2 - a
    elif style == 'keyhole':
        prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, circle(a * 2.2, 0, zb + a * 2.4), outer_depth + 1.2,
                  'feritoia a buco di serratura')
        extra = a * 1.2

    def gable(w, z0, z1):
        return polygon([(-w / 2, z0), (w / 2, z0), (w / 2, z1), (0, z1 + w / 2), (-w / 2, z1)])
    d0, d1 = outer_depth - .2, depth + 1.0
    w1 = ws + .5 + 2 * extra
    we = min(_clamp(.95 * M, 4, 14) + 2 * extra, w1 + (d1 - d0) * .7)
    p0 = gable(w1, zb - .2, zb + hs - w1 / 2 + .4)
    p1 = gable(we, zb - min(C * .3, 1.2), max(zb + hs + .4 - w1 / 2 + (d1 - d0) * 1.02 + w1 / 2 - we / 2, zb + hs * .9))
    pl0 = cq.Plane(origin=(p[0] - n[0] * d0, p[1] - n[1] * d0, 0), xDir=t3, normal=n3)
    pl1 = cq.Plane(origin=(p[0] - n[0] * d1, p[1] - n[1] * d1, 0), xDir=t3, normal=n3)
    body.solid('cut', cq.Solid.makeLoft([p0.wire(pl0), p1.wire(pl1)], ruled=True), 'strombatura')
    return a + extra, we / 2


def _window_tools(ctx, body, p, n, depth, zb, w, h, style='arch'):
    """Arched window (round, pointed, square or bifora with exact arcs) through ``depth``."""
    t3, n3 = _face_frame(n)
    o = (p[0] + n[0], p[1] + n[1], 0)
    inward = (-n[0], -n[1], 0.)
    a = w / 2
    if style == 'bifora':
        spring = zb + h - a
        rd = min(.8, depth * .15)
        col = max(1.2, w * .12)
        la = (w - col) / 4
        ls = zb + h * .62 - la
        prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, arch_profile(0, a, a, spring, zb), 1.0 + rd, 'cornice bifora')
        for sg in (-1, 1):
            prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, arch_profile(sg * (la + col / 2), la, la, ls, zb),
                      depth + 2, 'luce bifora')
        top_l = ls + la
        r_oc = min((spring + a - top_l) * .3, a * .28)
        if r_oc > .6:
            prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, circle(r_oc, 0, (top_l + spring + a) / 2 + r_oc * .2),
                      depth + 2, 'oculo')
        return dict(a=a, r=a, spring=spring, z0=zb)
    if style == 'square':
        prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, polygon([(-a, zb), (a, zb), (a, zb + h), (-a, zb + h)]),
                  depth + 2, 'finestra')
        return dict(a=a, r=a, spring=zb + h - a, z0=zb)
    r = a * (1.6 if style == 'pointed' else 1.0)
    spring = zb + h - arch_apex(a, r, 0)
    prism_uvw(body, 'cut', o, t3, (0, 0, 1), inward, arch_profile(0, a, r, spring, zb), depth + 2, 'finestra')
    return dict(a=a, r=r, spring=spring, z0=zb)


def _habitat(ctx):
    """Habitat castle (animals inside): options habitat (set by the habitat preset). Not the «habitat»
    style: a style changes the look only, never the geometry."""
    return ctx.opt('habitat', False)


def _door_dims(ctx, width=None):
    M, C = ctx.M, ctx.C
    a = (width or _clamp(1.0 * M, 3.5, 40)) / 2
    style = str(ctx.opt('arch', 'round'))
    r = a * (1.6 if style == 'pointed' else 1.0)
    h = _snap(max(2.5 * a + arch_apex(a, r, 0) - a, 3 * C), C)
    return a, r, h - arch_apex(a, r, 0)


def _door_part(ctx, a, r, spring, two_leaves=False, name='Portone in legno'):
    """Wooden door filling an arched opening (local: front face y=0 facing -Y, sill z=0)."""
    c, M = ctx.fit('loose'), ctx.M          # door leaf in its opening
    td = _clamp(.18 * M, 1.2, 4)
    b = Body(name, WOOD, 'castle_door')
    aw, rw = a - c, r - c
    leaf = Body('anta')
    prism_uvw(leaf, 'add', (0, 0, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), arch_profile(0, aw, rw, spring, 0), td, 'anta')
    top = arch_apex(aw, rw, spring)
    pw = _clamp(.55 * M, 2, 8)
    n = max(2, round(2 * aw / pw))
    pw = 2 * aw / n
    for i in range(1, n):
        if two_leaves and n % 2 == 0 and i == n // 2:
            continue
        ctx.mason.groove(leaf, (-aw + i * pw, 0, -.5), (0, 0, 1), (1, 0, 0), (0, -1, 0), top + 1, 'tavola', .6)
    if two_leaves:
        leaf.box('cut', 0, .3 - .6, -1, .5, 1.2, top + 2, 'battuta ante')
    b.solid('add', leaf.shape(), 'anta in tavole')
    sh = _clamp(.12 * M, .7, 2.5)
    for z in [z for z in (spring - sh * 1.6, spring * .22) if z > sh]:
        b.box('add', 0, -.15 + .01, z - sh / 2, 2 * aw - .7, .3, sh, 'bandella')
        k = max(2, round((2 * aw - .7) / (pw * .8)))
        for j in range(k + 1):
            b.sphere('add', (-aw + .35 + j * (2 * aw - .7) / k, -.3, z), min(sh * .7, 1.2), 'borchia')
    rr = _clamp(.12 * M, .8, 2.5)
    for sg in ((1, -1) if two_leaves else (1,)):
        hx = aw * (.25 if two_leaves else .5) * sg
        b.revolve('add', (hx, -rr * .55, spring * .5 - rr), (1, 0, 0), (0, 0, 1), circle(.22 * rr + .12, rr, 0), 360, 'maniglia')
    return b, td


# ---------------------------------------------------------------------------
# roofs and flags
# ---------------------------------------------------------------------------
def _row(plan, o, z, h, ta):
    """One tapered roof row (linear taper of the plan outline: exact, and measured faster in the
    tile booleans than an analytic cone)."""
    return _taper(plan.profile(o), z, h, math.degrees(math.atan(ta)))


def _roof(ctx, plan, base_o, name='Tetto', spigot_d=0.):
    """Tiled roof (cone / pyramid / hip) on any plan: stacked tapered tile rows with staggered joints."""
    C, M = ctx.C, ctx.M
    slope = _clamp(ctx.opt('roof_slope', 58.), 46, 75)
    alpha = 90 - slope
    ta = math.tan(math.radians(alpha))
    inr = plan.inradius() + base_o
    slabs = str(ctx.opt('roof_cover', 'tiles')) == 'slabs'      # big uneven stone slabs instead of tiles
    hrow = _clamp((1.25 if slabs else .8) * C, 2, 22) * math.sin(math.radians(slope))
    lip = _clamp((.13 if slabs else .07) * M, .35, 2.4)
    b = Body(name, SLAB if slabs else ROOF, 'castle_roof')
    z, o, rows = 0., base_o, []
    while inr - (base_o - o) - hrow * ta > max(1.5, inr * .12):
        b.solid('add', _row(plan, o, z, hrow, ta), 'fila di tegole')
        rows.append((z, o))
        z += hrow
        o = o - hrow * ta + lip
    # ridge cap: same overlap as every tile row (base = row top + lip), never a coincident edge
    rem = inr - (base_o - o)
    cap_h = max(.5, rem / ta * .9)
    b.solid('add', _row(plan, o, z, cap_h, ta), 'colmo')
    ztop = z + cap_h
    fd = _clamp(.3 * M, 1.6, 5)
    fr = max(_clamp(.22 * M, 1.2, 8), fd * .75 + .8)
    b.sphere('add', (0, 0, ztop + fr * .6), fr * 1.6, 'pinnacolo')
    b.cylinder('add', (0, 0, ztop - .5), (0, 0, 1), fr * .9, fr * 1.2, 'collarino')
    g = ctx.mason
    tw = _clamp((1.5 if slabs else .7) * M, 2.5, 30)
    rng = g.rng('lastre', name)
    ca, sa = math.cos(math.radians(alpha)), math.sin(math.radians(alpha))
    for k, (zr, orow) in enumerate(rows):
        for sg in plan.segments(orow):
            L = _seg_len(sg)
            n = max(1, round(L / tw))
            step = L / n
            if slabs and sg[0] == 'line':      # some slabs are thicker than their neighbours
                _thick_slabs(b, sg, rng, zr, (ca, sa), hrow, step, n, ta, .5 * lip)
            for j in range(n):
                u = (j + (.5 if k % 2 else 0.) + (.5 * (rng.random() - .5) if slabs else 0.)) * step
                if sg[0] == 'line' and (u < tw * .35 or u > L - tw * .35):
                    continue
                pnt, t, nr = _seg_at(sg, u)
                along = (-nr[0] * sa, -nr[1] * sa, ca)
                out = (nr[0] * ca, nr[1] * ca, sa)
                g.groove(b, (pnt[0], pnt[1], zr - .2), along, (t[0], t[1], 0), out, (hrow + .2) / ca, 'tegola', .8, tri=True)
    if spigot_d > 0:
        cs = ctx.fit('stacking')
        b.cylinder('add', (0, 0, -C + cs), (0, 0, 1), spigot_d - 2 * cs, C - cs + .01, 'perno di centraggio')
    b.cylinder('cut', (0, 0, ztop + fr * .2), (0, 0, 1), fd + ctx.dia('press'), fr * 3, 'foro asta')
    return b, ztop + fr * .2


def _thick_slabs(b, sg, rng, zr, slope, hrow, step, n, ta, thick):
    ca, sa = slope
    L = _seg_len(sg)
    edge = hrow * ta + .6
    for j in range(n):
        a = (j + .5 * rng.random()) * step
        z = a + step * (.7 + .25 * rng.random())
        if rng.random() > .45 or a < edge or z > L - edge:
            continue
        p, t, nr = _seg_at(sg, a)
        up, out = (-nr[0] * sa, -nr[1] * sa, ca), (nr[0] * ca, nr[1] * ca, sa)
        h = hrow / ca
        prof = polygon([(0, .02 * h), (z - a, .02 * h + .1 * h * rng.random()), (z - a, h * .8), (0, h * .8)])
        o = (p[0] - .3 * out[0], p[1] - .3 * out[1], zr - .3 * out[2])
        prism_uvw(b, 'add', o, (t[0], t[1], 0), up, out, prof, .3 + thick * (.6 + .4 * rng.random()), 'lastra')


def _flag_part(ctx, height):
    M = ctx.M
    d = _clamp(.3 * M, 1.6, 5)
    b = Body('Asta con bandiera', '#b8322a', 'castle_flag')
    b.cylinder('add', (0, 0, 0), (0, 0, 1), d, height, 'asta')
    fw, fh, ft = height * .45, height * .3, _clamp(.12 * M, 1.0, 2)
    # printed lying on +Y (print_rot x -90): pole, finial and flag share one flat face at y = flat,
    # so the flag cloth lies on the bed instead of floating half a pole above it
    flat = d * .35
    prof = polygon([(d * .4, height - fh), (fw, height - fh), (fw * .78, height - fh / 2), (fw, height), (d * .4, height)])
    prism_uvw(b, 'add', (0, flat - ft, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), prof, ft, 'bandiera')
    b.sphere('add', (0, 0, height + d * .3), d * 1.6, 'pomolo')
    # D-section pole (flat at 0.35 d): still a press fit in the finial hole, and it cannot turn
    b.box('cut', 0, flat + d * 2, -1, d * 4, d * 4, height + d * 3, 'faccia di stampa')
    return b


# ---------------------------------------------------------------------------
# parapets, crenels, machicolations
# ---------------------------------------------------------------------------
def _parapet(ctx, quads, z0, z1, runs, skip=()):
    """Parapet solid from mitred plan quads, crenels with sloped sills, merlon tops bevelled."""
    tmp = Body('parapetto')
    for i, q in enumerate(quads):
        if i not in skip:
            tmp.prism('add', (0, 0, z0), (0, 0, 1), (1, 0, 0), polygon(list(q)), z1 - z0, 'parapetto')
    _crenel_cuts(ctx, tmp, runs, z1)
    return _chamfer_top(tmp.shape(), z1, ctx.bevel)


def _crenel_cuts(ctx, body, runs, z1):
    """runs: (origin2d, dir2d, outward normal2d, crenel centres, inner depth, outer depth)."""
    cw, sill, sb = ctx.cw, ctx.z_sill, min(ctx.C * .25, 1.2)
    for org, d, nrm, centres, inner, outer in runs:
        for u in centres:
            p = (org[0] + d[0] * u, org[1] + d[1] * u)
            lo, hi = -inner - 1, outer + 1
            k = sb / (inner + outer)
            prof = polygon([(lo, sill - k * (lo + inner)), (hi, sill - k * (hi + inner)), (hi, z1 + 1), (lo, z1 + 1)])
            prism_uvw(body, 'cut', (p[0] - d[0] * cw / 2, p[1] - d[1] * cw / 2, 0), (nrm[0], nrm[1], 0), (0, 0, 1),
                      (d[0], d[1], 0), prof, cw, 'cannoniera')
        if _ghibellina(ctx) and centres:
            m = centres[0] - cw / 2
            merlons = [(m / 2, m)] + [((a + b) / 2, b - a - cw) for a, b in zip(centres, centres[1:])]
            merlons.append((centres[-1] + cw / 2 + m / 2, m))
            for u, w in merlons:
                p = (org[0] + d[0] * u - nrm[0] * (inner + 1), org[1] + d[1] * u - nrm[1] * (inner + 1), 0)
                _swallowtail(ctx, body, p, (d[0], d[1], 0), (nrm[0], nrm[1], 0), w, inner + outer + 2, z1)


def _ghibellina(ctx):
    """Option ``merlon_style``: 'guelfa' (square merlons, default) or 'ghibellina' (swallow-tail)."""
    return str(ctx.opt('merlon_style', 'guelfa')) == 'ghibellina'


def _swallowtail(ctx, body, p, t, n, width, depth, z1):
    """V notch in the top of one merlon (ghibelline swallow-tail), through the parapet along ``n``."""
    hw = .32 * width
    dep = min(.45 * (z1 - ctx.z_sill), .9 * ctx.C, 1.2 * hw)
    if hw < .8 or dep < .6:
        return
    prof = polygon([(-hw, z1 + 1), (-hw, z1), (0, z1 - dep), (hw, z1), (hw, z1 + 1)])
    prism_uvw(body, 'cut', p, t, (0, 0, 1), n, prof, depth, 'coda di rondine')


def _crenel_arc(ctx, body, c, r_in, r_out, z1, angles):
    cw, sill, sb = ctx.cw, ctx.z_sill, min(ctx.C * .25, 1.2)
    for a in angles:
        nr = (math.cos(a), math.sin(a))
        t = (-nr[1], nr[0])
        lo, hi = r_in - 1.5, r_out + 1
        k = sb / (r_out - r_in)
        prof = polygon([(lo, sill - k * (lo - r_in)), (hi, sill - k * (hi - r_in)), (hi, z1 + 1), (lo, z1 + 1)])
        prism_uvw(body, 'cut', (c[0] - t[0] * cw / 2, c[1] - t[1] * cw / 2, 0), (nr[0], nr[1], 0), (0, 0, 1),
                  (t[0], t[1], 0), prof, cw, 'cannoniera')
    if _ghibellina(ctx) and len(angles) >= 2:
        steps = [b - a for a, b in zip(angles, angles[1:])]
        mids = [(a + b) / 2 for a, b in zip(angles, angles[1:])]
        if abs(angles[0] + 2 * math.pi - angles[-1] - steps[0]) < 1e-6:   # full ring: merlon across the seam
            mids.append(angles[-1] + steps[0] / 2)
            steps.append(steps[0])
        for a, da in zip(mids, steps):
            nr = (math.cos(a), math.sin(a), 0)
            _swallowtail(ctx, body, (c[0] + nr[0] * (r_in - 1.5), c[1] + nr[1] * (r_in - 1.5), 0), (-nr[1], nr[0], 0), nr,
                         da * r_out - cw, r_out - r_in + 2.5, z1)


def _machicolation(ctx, body, p, d, nrm, u0, u1, zm, m, zw):
    """Corbels + arched openings (machicolation gallery) along a straight run of the outer face."""
    M = ctx.M
    sp = _clamp(1.0 * M, 4, 24)
    n = max(1, round((u1 - u0) / sp))
    sp = (u1 - u0) / n
    cbw = min(sp * .36, _clamp(.35 * M, 1.5, 8))
    corb = polygon([(-.3, zm - 1.3 * m), (.3 * m, zm - 1.3 * m), (m, zm - .6 * m), (m, zm + .01), (-.3, zm + .01)])
    opens = []
    for j in range(n + 1):
        uc = _clamp(u0 + j * sp, u0 + cbw / 2, u1 - cbw / 2)
        q = (p[0] + d[0] * (uc - cbw / 2), p[1] + d[1] * (uc - cbw / 2), 0)
        prism_uvw(body, 'add', q, (nrm[0], nrm[1], 0), (0, 0, 1), (d[0], d[1], 0), corb, cbw, 'beccatello')
    for j in range(n):
        a = (sp - cbw) / 2
        cu = u0 + (j + .5) * sp
        spring = min(zw - a - .6, zm + .4 * (zw - zm))
        if spring <= zm:
            continue
        q = (p[0] - nrm[0] * .3, p[1] - nrm[1] * .3, 0)
        prism_uvw(body, 'cut', q, (d[0], d[1], 0), (0, 0, 1), (nrm[0], nrm[1], 0), arch_profile(cu, a, a, spring, zm - 1),
                  m + 1.6, 'piombatoia')
        opens.append(Arch(cu, a, a, spring, zm - 1))
    return opens


# ---------------------------------------------------------------------------
# WALLS (polyline)
# ---------------------------------------------------------------------------
def _offset_line(pts, off):
    n = len(pts) - 1
    ds = [unit((pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1], 0))[:2] for i in range(n)]
    rs = [(d[1], -d[0]) for d in ds]
    out = []
    for j in range(n + 1):
        if j == 0:
            out.append((pts[0][0] + rs[0][0] * off, pts[0][1] + rs[0][1] * off))
        elif j == n:
            out.append((pts[n][0] + rs[n - 1][0] * off, pts[n][1] + rs[n - 1][1] * off))
        else:
            d1, d2, r1, r2 = ds[j - 1], ds[j], rs[j - 1], rs[j]
            a = (pts[j][0] + r1[0] * off, pts[j][1] + r1[1] * off)
            b = (pts[j][0] + r2[0] * off, pts[j][1] + r2[1] * off)
            det = -d1[0] * d2[1] + d1[1] * d2[0]
            if abs(det) < 1e-9:
                out.append(a)
            else:
                tt = (-(b[0] - a[0]) * d2[1] + (b[1] - a[1]) * d2[0]) / det
                out.append((a[0] + d1[0] * tt, a[1] + d1[1] * tt))
    return out, ds, rs


def _cap_pin_positions(ctx, L):
    step = 3 * ctx.M
    n = max(1, int((L - ctx.M) / step))
    return [L / 2 + (k - (n - 1) / 2) * step for k in range(n)]


def _cap_pin_len(ctx):
    return 1.6 * ctx.C


def _wall_path(ctx, pts, key='muro', ends=('tenon', 'tenon'), slits=None, slit_style='simple', skip_slits=None):
    """Curtain wall along a polyline (outer side on the right of travel). Returns (body, faces, info)."""
    s, T, H, C, M = ctx.s, ctx.T, ctx.H, ctx.C, ctx.M
    mach = s.machicolations and ctx.crenel
    m = _clamp(.45 * M, 2, 10) if mach else 0.
    zw = ctx.zw
    zm = zw - C if mach else zw
    b = Body(ctx.label, STONE, 'castle_wall')
    O, ds, rs = _offset_line(pts, T / 2)
    I, _, _ = _offset_line(pts, -T / 2)
    n = len(pts) - 1
    turns = [0.] + [ds[j - 1][0] * ds[j][1] - ds[j - 1][1] * ds[j][0] for j in range(1, n)] + [0.]
    for i in range(n):
        b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), polygon([O[i], O[i + 1], I[i + 1], I[i]]), zw, 'muro')
    runs = []
    if ctx.crenel:
        PO, _, _ = _offset_line(pts, T / 2 + m)
        PI, _, _ = _offset_line(pts, T / 2 - ctx.p)
        quads = [(PO[i], PO[i + 1], PI[i + 1], PI[i]) for i in range(n)]
        for i in range(n):
            runs.append((PO[i], ds[i], rs[i], _distribute(math.dist(PO[i], PO[i + 1]), ctx.mw, ctx.cw), ctx.p + m, 0.))
        b.solid('add', _parapet(ctx, quads, zm, H, runs), 'parapetto merlato')
    else:
        for i in range(n):
            L = math.dist(pts[i], pts[i + 1])
            for u in _cap_pin_positions(ctx, L):
                q = (pts[i][0] + ds[i][0] * u + rs[i][0] * (T / 2 - ctx.p / 2 if ctx.p < T else 0),
                     pts[i][1] + ds[i][1] * u + rs[i][1] * (T / 2 - ctx.p / 2 if ctx.p < T else 0))
                b.zcyl('cut', q[0], q[1], H - _cap_pin_len(ctx) / 2 - .4, ctx.cap_pin_d + ctx.dia('press'), _cap_pin_len(ctx), 'sede perno')
    faces = []
    for i in range(n):
        L = math.dist(O[i], O[i + 1])
        conv0, conv1 = turns[i] > 1e-6, turns[i + 1] > 1e-6
        f_out = PlaneFace(f'{key}e{i}', (O[i][0], O[i][1], 0), (*ds[i], 0), (*rs[i], 0), 0, zm if mach else H,
                          width=L, ext=(conv0, conv1), quoin=(1 if conv0 else None, 0 if conv1 else None), depth=T)
        if mach:
            f_out.stone_top = zm - 1.3 * m - .2
        faces.append(f_out)
        if ctx.crenel and not mach:
            for u in runs[i][3]:
                f_out.openings.append(Rect(u - ctx.cw / 2, u + ctx.cw / 2, ctx.z_sill - 1.5, H + 1))
        if mach:
            fb = PlaneFace(f'{key}b{i}', (PO[i][0], PO[i][1], zm), (*ds[i], 0), (*rs[i], 0), zm, H,
                           width=math.dist(PO[i], PO[i + 1]), ext=(conv0, conv1), depth=ctx.p + m)
            shift = (PO[i][0] - O[i][0]) * ds[i][0] + (PO[i][1] - O[i][1]) * ds[i][1]
            for o in _machicolation(ctx, b, O[i], ds[i], rs[i], 0, L, zm, m, zw):
                fb.openings.append(Arch(o.cu - shift, o.a, o.r, o.spring, o.z0))
            for u in runs[i][3]:
                fb.openings.append(Rect(u - ctx.cw / 2, u + ctx.cw / 2, ctx.z_sill - 1.5, H + 1))
            faces.append(fb)
        Li = math.dist(I[i], I[i + 1])
        fi = PlaneFace(f'{key}i{i}', (I[i + 1][0], I[i + 1][1], 0), (-ds[i][0], -ds[i][1], 0), (-rs[i][0], -rs[i][1], 0),
                       0, zw, width=Li, ext=(turns[i + 1] < -1e-6, turns[i] < -1e-6), outer=False, depth=T)
        faces.append(fi)
        if ctx.crenel and ctx.p < T - .1:
            Lp = math.dist(PI[i], PI[i + 1])
            fp = PlaneFace(f'{key}p{i}', (PI[i + 1][0], PI[i + 1][1], zw), (-ds[i][0], -ds[i][1], 0),
                           (-rs[i][0], -rs[i][1], 0), zw, H, width=Lp, ext_z=(False, True), outer=False, depth=ctx.p)
            sh = (PI[i][0] - PO[i][0]) * ds[i][0] + (PI[i][1] - PO[i][1]) * ds[i][1]
            for u in runs[i][3]:
                uu = Lp - (u - sh)
                fp.openings.append(Rect(uu - ctx.cw / 2, uu + ctx.cw / 2, ctx.z_sill - 1.5, H + 1))
            faces.append(fp)
        ns = s.arrow_slits if slits is None else slits
        hs = 3 * C
        zb = _snap(max(2 * C, (zm - hs) / 2 - C * .5), C, 0)
        if ns and zb + hs + C <= zm - C * .5 and T >= 6:
            for j in range(ns):
                u = L * (j + .5) / ns
                if skip_slits and skip_slits(i, u):
                    continue
                q = (O[i][0] + ds[i][0] * u, O[i][1] + ds[i][1] * u)
                half, wi = _slit(ctx, b, q, rs[i], T, zb, hs, slit_style)
                f_out.openings.append(Rect(u - half - .2, u + half + .2, zb, zb + hs + .2))
                ui = Li - u + (Li - L) / 2 * 0
                fi.openings.append(Rect(ui - wi - .3, ui + wi + .3, zb - C * .6, zb + hs + T))
                ctx.lights.append(dict(kind='slit', p=q, n=rs[i], z=zb, depth=T, body=b))
    zt = ctx.tenon_height(zw)
    ruin_wall(ctx, b, pts, ds, rs, zt if any(e != 'none' for e in ends) and s.connector != 'none' else 0.,
              [r[3] for r in runs])
    for kind, endpt, d in ((ends[0], pts[0], (-ds[0][0], -ds[0][1])), (ends[1], pts[-1], ds[-1])):
        if kind == 'tenon':
            ctx.tenon(b, endpt, d, zt)
        elif kind == 'slot':
            ctx.receiver(b, endpt, d, zt)
    info = dict(O=O, I=I, ds=ds, rs=rs, zw=zw, zt=zt, m=m, pts=pts, ends=ends)
    ctx.hooks.append(lambda sv: _svc_wall(ctx, b, info, sv))
    return b, faces, info


def _wall(ctx):
    s = ctx.s
    # exact_length: length used as is (layouts trim walls exactly between two receivers)
    L = max(2 * ctx.M, float(s.length)) if ctx.opt('exact_length', False) else _snap(s.length, ctx.M, 2)
    b, faces, info = _wall_path(ctx, [(-L / 2, 0), (L / 2, 0)], 'muro')
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f'Muro L = {L:.0f} mm tra i piani di battuta (+ tenoni {ctx.dd:.1f} mm per lato): '
                     f'interasse nodi = reach_A + {L:.0f} + reach_B.')
    if s.connector == 'pins':
        ctx.pin_part(2 * len(ctx.pin_levels(info['zt'])))
    if not ctx.crenel:
        ctx.notes.append('Muro senza merli: in cima ci sono le sedi per il «Coronamento merlato» (crenel_cap).')


def _wall_corner(ctx):
    L = max(2 * ctx.M, float(ctx.s.length)) if ctx.opt('exact_length', False) else _snap(ctx.s.length, ctx.M, 2)
    ang = _clamp(ctx.opt('angle', 90.), 45, 175)
    turn = math.radians(180 - ang)
    end = 'slot' if str(ctx.opt('ends', 'tenon')) == 'slot' else 'tenon'
    b, faces, info = _wall_path(ctx, [(-L, 0), (0, 0), (L * math.cos(turn), L * math.sin(turn))], 'angolo', ends=(end, end))
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f"Muro d'angolo: bracci di {L:.0f} mm dal vertice (asse), angolo interno {ang:.0f}°, lato esterno convesso.")


def _wall_stairs(ctx):
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    L = _snap(s.length, M, 4)
    sw = _clamp(1.5 * M, 6, 40)
    n = max(1, round(ctx.zw / C))
    tread = min(_clamp(1.0 * M, 3, 20), (L - 2 * M) / n)
    x0 = -L / 2 + M * .5
    b, faces, info = _wall_path(ctx, [(-L / 2, 0), (L / 2, 0)], 'scala',
                                skip_slits=lambda i, u: u < M * .5 + n * tread + M)
    pts = [(x0, 0)]
    for k in range(n):
        pts += [(x0 + k * tread, (k + 1) * C), (x0 + (k + 1) * tread, (k + 1) * C)]
    pts += [(x0 + n * tread, 0)]
    clean = [pts[0]]
    for q in pts[1:]:
        if math.dist(q, clean[-1]) > 1e-6:
            clean.append(q)
    b.prism('add', (0, T / 2 + sw, 0), (0, -1, 0), (1, 0, 0), polygon(clean), sw + .01, 'scala')
    for k in range(1, n):
        ctx.mason.groove(b, (x0 + k * tread, T / 2 + sw, 0), (0, 0, 1), (1, 0, 0), (0, 1, 0), k * C, 'gradino')
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f'Scala addossata al lato interno: {n} gradini da {C:.1f} mm, pedata {tread:.1f} mm, larga {sw:.1f} mm.')


def _insert(ctx, kind):
    """Short wall module with female ends + a feature (slit or bifora window)."""
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    L = _snap(s.length, M, 2)
    if kind == 'slit':
        b, faces, info = _wall_path(ctx, [(-L / 2, 0), (L / 2, 0)], 'ins', ends=('slot', 'slot'), slits=1,
                                    slit_style=str(ctx.opt('slit', 'cross')))
    else:
        b, faces, info = _wall_path(ctx, [(-L / 2, 0), (L / 2, 0)], 'bif', ends=('slot', 'slot'), slits=0)
        w = min(L - 2 * ctx.dd - 4, _clamp(2.2 * M, 6, 80))
        h = _snap(min(info['zw'] - 2 * C, w * 1.6), C)
        zb = _snap((info['zw'] - h) / 2, C, 1)
        _window_tools(ctx, b, (0, -T / 2), (0, -1), T, zb, w, h, 'bifora')
        faces[0].openings.append(Rect(L / 2 - w / 2 - .3, L / 2 + w / 2 + .3, zb, zb + h + .3))
        faces[1].openings.append(Rect(L / 2 - w / 2 - .3, L / 2 + w / 2 + .3, zb, zb + h + .3))
        ctx.lights.append(dict(kind='window', p=(0, -T / 2), n=(0, -1), z=zb, depth=T, body=b))
        ctx.notes.append(f'Bifora {w:.1f} × {h:.1f} mm con archi a tutto sesto esatti, colonnina e oculo.')
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f'Inserto L = {L:.0f} mm con sedi femmina ai due lati: catena muro-inserto-muro.')


# ---------------------------------------------------------------------------
# TOWERS (any plan)
# ---------------------------------------------------------------------------
class TowerSpec:
    def __init__(self, **kw):
        self.hollow, self.sides, self.door_side, self.slits, self.windows = True, (), None, 0, 0
        self.roof, self.scarp, self.open_back, self.center, self.key = 'none', False, (), (0., 0.), 'torre'
        self.window_style, self.height, self.mount_holes, self.tube_ports, self.roof_seat = 'arch', None, True, (), True
        self.__dict__.update(kw)


def _tower_body(ctx, plan, sp, b, faces):
    """Shaft, scarp, parapet, machicolations, cavity and masonry faces of a tower on ``plan``."""
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    _check_offset(plan, 0., margin=1.)
    if ctx.crenel:
        _check_offset(plan, -ctx.p)                      # walkway must leave a core inside the parapet
    H = sp.height or ctx.H
    cx, cy = sp.center
    crenel = ctx.crenel
    zw = H - ctx.par_courses * C if crenel else H
    sill = zw + (ctx.par_courses - 2) * C
    mach = s.machicolations and crenel
    m = _clamp(.45 * M, 2, 10) if mach else 0.
    zm = zw - C if mach else zw
    hs = _snap(max(2, round(H / C * .22)) * C, C) if sp.scarp else 0.
    so = min(hs * .2, M * 1.2) if sp.scarp else 0.
    zt = min(ctx.rc * C, H - C)

    def tr(p):
        return (p[0] + cx, p[1] + cy)

    def shifted(prof):
        return prof.mapped(tr)

    if hs:
        b.solid('add', _loft(shifted(plan.profile(so)), 0, shifted(plan.profile(0)), hs), 'scarpa')
    _plan_prism(b, 'add', shifted(plan.profile(0)), hs, zm, 'fusto')
    old_sill = ctx.z_sill
    ctx.z_sill = sill
    crenels = {}
    if crenel:
        if isinstance(plan, PolyPlan):
            vo, vi = plan.verts(m), plan.verts(-ctx.p)
            nv = len(vo)
            quads = [(tr(vo[i]), tr(vo[(i + 1) % nv]), tr(vi[(i + 1) % nv]), tr(vi[i])) for i in range(nv)]
            runs = []
            for i, sg in enumerate(plan.segments(m)):
                d = unit((sg[2][0] - sg[1][0], sg[2][1] - sg[1][1], 0))[:2]
                runs.append((tr(sg[1]), d, sg[3], [] if i in sp.open_back else _distribute(_seg_len(sg), ctx.mw, ctx.cw),
                             ctx.p + m, 0.))
            b.solid('add', _parapet(ctx, quads, zm, H, runs, skip=sp.open_back), 'parapetto merlato')
            crenels = {i: ('line', r[3]) for i, r in enumerate(runs)}
        else:
            tmp = Body('parapetto')
            _plan_prism(tmp, 'add', shifted(plan.profile(m)), zm, H)
            _plan_prism(tmp, 'cut', shifted(plan.profile(-ctx.p)), zm - 1, H + 1)
            runs = []
            for i, sg in enumerate(plan.segments(m)):
                L = _seg_len(sg)
                if sg[0] == 'line':
                    d = unit((sg[2][0] - sg[1][0], sg[2][1] - sg[1][1], 0))[:2]
                    cen = _distribute(L, ctx.mw, ctx.cw)
                    runs.append((tr(sg[1]), d, sg[3], cen, ctx.p + m, 0.))
                    crenels[i] = ('line', cen)
                else:
                    full = abs(sg[4] - sg[3] - TAU) < 1e-9
                    na = max(4 if full else 2, round(L / (ctx.mw + ctx.cw)))
                    if full:
                        angs = [sg[3] + (j + .5) * TAU / na for j in range(na)]
                    else:
                        angs = [sg[3] + (j + 1) * (sg[4] - sg[3]) / (na + 1) for j in range(na)]
                    _crenel_arc(ctx, tmp, tr(sg[1]), sg[2] - m - ctx.p, sg[2], H, angs)
                    crenels[i] = ('arc', angs)
            _crenel_cuts(ctx, tmp, runs, H)
            b.solid('add', _chamfer_top(tmp.shape(), H, ctx.bevel), 'parapetto merlato')
        if mach:
            for sg in plan.segments(0):
                if sg[0] == 'line':
                    d = unit((sg[2][0] - sg[1][0], sg[2][1] - sg[1][1], 0))[:2]
                    _machicolation(ctx, b, tr(sg[1]), d, sg[3], 0, _seg_len(sg), zm, m, zw)
                else:
                    nn = max(6, round(_seg_len(sg) / _clamp(1.6 * M, 6, 40)))
                    for j in range(nn):
                        a0 = sg[3] + j * (sg[4] - sg[3]) / nn
                        a1 = sg[3] + (j + 1) * (sg[4] - sg[3]) / nn
                        p0 = (sg[1][0] + sg[2] * math.cos(a0), sg[1][1] + sg[2] * math.sin(a0))
                        p1 = (sg[1][0] + sg[2] * math.cos(a1), sg[1][1] + sg[2] * math.sin(a1))
                        d = unit((p1[0] - p0[0], p1[1] - p0[1], 0))[:2]
                        _machicolation(ctx, b, tr(p0), d, (d[1], -d[0]), 0, math.dist(p0, p1), zm, m, zw)
    ctx.z_sill = old_sill
    info = dict(zw=zw, H=H, zt=zt, hs=hs, so=so, m=m, zm=zm, sill=sill)
    inr = plan.inradius() - T
    if sp.hollow and inr > M * .8:
        sv = s.services
        floor = 0.
        if sv.electronics_bay:
            floor = _snap(sv.bay_size[2] + 8, C)
        top = zw - C
        hgt = inr * .96
        z0 = top - hgt
        if z0 > floor:
            _plan_prism(b, 'cut', shifted(plan.profile(-T)), floor - (1 if not floor else 0), z0 + .001, 'interno')
            b.solid('cut', _taper(shifted(plan.profile(-T)), z0, hgt, 45), 'volta conica')
        elif top > 2 * C + floor and inr - (floor - z0) > M * .5:
            grow = floor - z0
            b.solid('cut', _taper(shifted(plan.profile(-T - grow)), floor - (1 if not floor else 0), top - floor + 1, 45), 'volta conica')
        info['cavity'] = (floor, max(z0, floor), inr)
    hatch = 0.
    if sp.roof_seat and (sp.roof not in ('none', 'flat') or s.services.roof_access):
        hatch = _clamp(min(inr, plan.inradius() - ctx.p) * .7, 3, 8 * M)
        depth = C * 1.5 if 'cavity' in info else C
        b.zcyl('cut', cx, cy, zw - depth, hatch, depth + 1, 'botola / sede tetto')
    info['hatch'] = hatch
    key = sp.key
    fl = []
    if hs:
        fl += _plan_faces(plan, key + 's', 0, hs, 0, so, depth=T, center=sp.center, ext_z=(True, False))
    fl += _plan_faces(plan, key + 'f', hs, zm if mach else H, 0, depth=T, center=sp.center,
                      ext_z=(not hs, True), edge_lines=(bool(hs), False))
    if mach:
        for f in fl:
            f.stone_top = zm - 1.3 * m - .2
        fl += _plan_faces(plan, key + 'b', zm, H, m, depth=ctx.p + m, center=sp.center)
    if crenel and ctx.p < T:
        fl += _plan_faces(plan, key + 'p', zw, H, -ctx.p, inward=True, depth=ctx.p, center=sp.center,
                          ext_z=(False, True), outer=False)
    segs_m = plan.segments(m)
    info.update(crenels=crenels, segs_m=segs_m)
    for f in fl:
        if f.z1 < H - 1e-6 or f.seg not in crenels:
            continue
        kind, data = crenels[f.seg]
        sg = segs_m[f.seg]
        if not f.outer:      # walkway side: only the raised stones (relief.py) must keep out of the crenels
            f.voids = [_inner_crenel(ctx, f, sg, kind, a, sill, H, sp.center) for a in data]
            continue
        if kind == 'arc':
            for a in data:
                u = f.u_of(a)
                hw = ctx.cw / 2 * f.rref / sg[2] + .3
                f.openings.append(Rect(u - hw, u + hw, sill - 1.5, H + 1))
        else:
            for u in data:
                uu = _face_u(f, sg, u)
                f.openings.append(Rect(uu - ctx.cw / 2, uu + ctx.cw / 2, sill - 1.5, H + 1))
    faces += fl
    info['faces'] = fl
    return info


def _inner_crenel(ctx, f, sg, kind, a, sill, H, center):
    """Crenel seen from the walkway: gap in the coordinates of the inner parapet face."""
    if kind == 'arc':
        u, hw = f.u_of(a), ctx.cw / 2 * f.rref / (f.rref - .5) + .3
    else:
        q = _seg_at(sg, a)[0]
        u = sum((q[i] + center[i] - f.origin[i]) * f.u[i] for i in (0, 1))
        hw = ctx.cw / 2
    return Rect(u - hw, u + hw, sill - 1.5, H + 1)


def _tower_features(ctx, plan, sp, b, info):
    """Receivers, door, spiral slits, windows, banner holes and tube ports."""
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    zw, zt, hs = info['zw'], info['zt'], info['hs']
    cx, cy = sp.center
    faces = info['faces']
    segs = plan.segments(0)

    def opening(seg, u, fn):
        for f in faces:
            if getattr(f, 'seg', None) == seg and f.outer and f.key.startswith((sp.key + 'f', sp.key + 's')):
                fn(f, _face_u(f, segs[seg], u))

    def rect(half, z0, z1):
        return lambda f, uu: f.openings.append(Rect(uu - half, uu + half, z0, z1))

    recv = []
    for th in sp.sides:
        i, u, p, tg, nr = _locate(plan, th)
        reach = plan.reach(th)
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        pf = (cx + d[0] * reach, cy + d[1] * reach)
        flat = segs[i][0] == 'line' and abs(nr[0] * d[0] + nr[1] * d[1] - 1) < 1e-6
        pad = 0.
        if not flat:
            r_side = math.sqrt(max(reach ** 2 - (T / 2) ** 2, 0)) if plan.round else reach - T
            pad = reach - r_side + ctx.dd + ctx.c + 2
        ctx.receiver(b, pf, d, zt, pad)
        if hs > 0:  # notch in the scarp: the wall end sits flat against the receiver face
            so = min(hs * .2, M * 1.2)
            w2 = T / 2 + ctx.c
            b.prism('cut', (pf[0], pf[1], -1), (0, 0, 1), (d[0], d[1], 0),
                    polygon([(-.01, -w2), (so + 2, -w2), (so + 2, w2), (-.01, w2)]), hs + 2, 'incavo scarpa')
        recv.append((th, pf, d))
        opening(i, u, lambda f, uu: f.openings.append(Rect(uu - T / 2 - .5, uu + T / 2 + .5, -1, zt + .5, solid=True)))
    info['receivers'] = recv

    def near_recv(th, z, margin):
        return any(_adiff(th, r[0]) < margin and z < zt + C for r in recv)

    used = []
    if sp.door_side is not None:
        th = sp.door_side
        i, u, p, tg, nr = _locate(plan, th)
        hab = _habitat(ctx)
        # habitat: a doorway a hamster walks through (≥ 50 mm, ~30 % of the tower), not a module-sized door
        a, r, spring = _door_dims(ctx, ctx.opt('door_width', 0.) or (_clamp(.3 * 2 * plan.inradius(), 50, 90) if hab else None))
        top = arch_apex(a, r, spring)
        if hab and not ctx.opt('door_width', 0.) and (top >= zw - C or 2 * a >= _seg_len(segs[i]) - 2):
            if hab:
                ctx.notes.append(f'Habitat: torre troppo piccola per un passaggio da {2 * a:.0f} mm, porta normale.')
            a, r, spring = _door_dims(ctx, None)
            top = arch_apex(a, r, spring)
            hab = False
        if top < zw - C and 2 * a < _seg_len(segs[i]) - 2:
            pc = (p[0] + cx, p[1] + cy)
            t3, n3 = _face_frame(nr)
            sag = segs[i][2] - math.sqrt(max(segs[i][2] ** 2 - (a + 1) ** 2, 0)) if segs[i][0] == 'arc' else 0.
            door, td = _door_part(ctx, a, r, spring)
            rb = _clamp(.12 * M, .6, 2)
            o = (pc[0] + nr[0], pc[1] + nr[1], 0)
            inward = (-nr[0], -nr[1], 0)
            reb = td + ctx.fit('loose') + sag + .3 + info['so']
            prism_uvw(b, 'cut', o, t3, (0, 0, 1), inward, arch_profile(0, a + rb, r + rb, spring, -1), 1 + reb, 'battuta porta')
            prism_uvw(b, 'cut', o, t3, (0, 0, 1), inward, arch_profile(0, a, r, spring, -1), T + 4 + info['so'], 'porta')
            yaw = math.degrees(math.atan2(nr[1], nr[0])) + 90
            dpos = (pc[0] - nr[0] * (reb - td), pc[1] - nr[1] * (reb - td))
            if not hab:
                ctx.add(door, pose=(dpos[0], dpos[1], 0, yaw, 0), print_rot=('x', -90), explode=(nr[0] * 3 * M, nr[1] * 3 * M, 0))
            opening(i, u, lambda f, uu: f.openings.append(Arch(uu, a + rb, r + rb, spring, -1, 0)))
            used.append((th, top))
            info['door'] = dict(p=pc, n=nr, top=top, a=a)
            ctx.notes.append(f'Porta {2 * a:.1f} × {top:.1f} mm con battuta; anta in legno separata (tavole, bandelle, borchie).'
                             if not hab else f'Habitat: passaggio ad arco {2 * a:.0f} × {top:.0f} mm dalla soglia, senza anta '
                             '(un animale non resta chiuso dentro); per criceti dorati servono almeno 50–60 mm.')
            ctx.lights.append(dict(kind='door', p=pc, n=nr, z=top, depth=T, body=b, a=a))
    n = sp.slits
    if n and T >= 5:
        hsl = 3 * C
        lo = _snap(max(hs + C, 2 * C), C, 0)
        hi = zw - hsl - 1.5 * C
        if hi > lo:
            steps = max(0, int((hi - lo) / C))
            base_th = (sp.door_side if sp.door_side is not None else 270) + 180 / n
            for k in range(n):
                th = (base_th + k * 360 / n) % 360
                z = lo + (round(k * steps / max(n - 1, 1)) if n > 1 else steps // 2) * C
                if near_recv(th, z + hsl, math.degrees((T / 2 + M) / max(plan.reach(th), 1)) + 8):
                    if zt + C <= hi:
                        z = max(z, zt + C)
                    else:
                        th = (th + 180 / n) % 360
                if any(_adiff(th, ut) < 30 and z < utop + C for ut, utop in used):
                    th = (th + 35) % 360
                i, u, p, tg, nr = _locate(plan, th)
                if segs[i][0] == 'line' and min(u, _seg_len(segs[i]) - u) < M:
                    u = _clamp(u, M, _seg_len(segs[i]) - M)
                    p, tg, nr = _seg_at(segs[i], u)
                pc = (p[0] + cx, p[1] + cy)
                half, wi = _slit(ctx, b, pc, nr, T, z, hsl, str(ctx.opt('slit', 'simple')))
                opening(i, u, rect(half + .25, z, z + hsl + .2))
                ctx.lights.append(dict(kind='slit', p=pc, n=nr, z=z, depth=T, body=b))
    nw = sp.windows
    if nw:
        w = _clamp(1.1 * M, 4, 60)
        h = _snap(w * 1.8, C)
        z = _snap(zw - h - 2 * C, C, 1)
        for k in range(nw):
            th = ((sp.door_side if sp.door_side is not None else 270) + (k + .5) * 360 / nw) % 360
            if near_recv(th, z + h, 30):
                th = (th + 180 / nw) % 360
            i, u, p, tg, nr = _locate(plan, th)
            if segs[i][0] == 'line' and min(u, _seg_len(segs[i]) - u) < w / 2 + .5 * M:   # never across a corner
                i = _locate(plan, th + 1)[0]
                u = _seg_len(segs[i]) / 2
                p, tg, nr = _seg_at(segs[i], u)
            pc = (p[0] + cx, p[1] + cy)
            spec = _window_tools(ctx, b, pc, nr, T + 2, z, w, h, sp.window_style)
            vd = C * .8

            def add_w(f, uu, spec=spec, vd=vd, i=i):
                f.openings.append(Arch(uu, spec['a'], spec['r'], spec['spring'], spec['z0'], vd))
                if f.kind == 'plane':
                    f.arches.append(Voussoirs(f, uu, spec['a'], spec['r'], spec['spring'], vd))
            opening(i, u, add_w)
            ctx.lights.append(dict(kind='window', p=pc, n=nr, z=z, depth=T, body=b))
    if sp.mount_holes:
        hd = _clamp(.27 * M, 1.6, 5)
        zh = _snap(zw - 2 * C, C) + C * .5
        for th in (0, 90, 180, 270):
            if any(_adiff(th, r[0]) < 1 for r in recv) or (sp.door_side is not None and _adiff(th, sp.door_side) < 1):
                continue
            i, u, p, tg, nr = _locate(plan, th)
            for sgn in (-.5, .5):
                q = (p[0] + cx + tg[0] * sgn * M, p[1] + cy + tg[1] * sgn * M)
                b.cylinder('cut', (q[0] - nr[0] * 2.5 * hd, q[1] - nr[1] * 2.5 * hd, zh), (nr[0], nr[1], 0), hd, 2.5 * hd + 2,
                           'foro stendardo')
        info['mount'] = dict(d=hd, z=zh, pitch=M)
        ctx.notes.append(f'Fori Ø{hd:.1f} mm a passo 1 modulo ({M:.0f} mm), quota {zh:.1f} mm, sui lati liberi: stendardi e lanterne.')
    for th in sp.tube_ports:
        dtube = ctx.opt('tube_diameter', 40.)
        zc = max(ctx.opt('tube_port_z', 0) * C, dtube / 2 + 2 * C)
        if zc + dtube / 2 > zw - C or dtube > 2 * (plan.inradius() - T) + 2 * T:
            ctx.notes.append(f'Porta tubo a {th:.0f}° non inserita: torre troppo piccola per Ø{dtube:.0f} mm.')
            continue
        i, u, p, tg, nr = _locate(plan, th)
        pc = (p[0] + cx, p[1] + cy)
        b.cylinder('cut', (pc[0] + nr[0] * 2, pc[1] + nr[1] * 2, zc), (-nr[0], -nr[1], 0), dtube + 2 * ctx.fit('seat'), T + 6, 'porta tubo')
        seat = ctx.opt('tube_seat', 0.) / 2          # flat seat for a flanged tube fitting (decor habitat_tube_port)
        if seat > 0 and segs[i][0] == 'arc':
            rr = segs[i][2]
            depth = rr - math.sqrt(max(rr * rr - seat * seat, 0.))
            # the seat plane is at distance rr - depth from the axis: the flange sits flat on it
            b.cylinder('cut', (pc[0] - nr[0] * depth, pc[1] - nr[1] * depth, zc), (nr[0], nr[1], 0), 2 * seat + 2 * ctx.fit('seat'),
                       depth + 2, 'sede flangia tubo')
        hw = max(dtube / 2, seat) + 1
        opening(i, u, rect(hw, zc - hw, zc + hw))
        ctx.notes.append(f'Porta tubo Ø{dtube:.0f} mm a {th:.0f}°, asse a {zc:.0f} mm (tubi e raccordi: pezzi decor).')


def _tower(ctx, plan, sp, label, color=STONE):
    s, C, M = ctx.s, ctx.C, ctx.M
    b = Body(label, color, 'castle_tower')
    faces = []
    info = _tower_body(ctx, plan, sp, b, faces)
    _tower_features(ctx, plan, sp, b, info)
    if ruin_amount(ctx) > .02:
        if sp.roof in ('none', 'flat'):
            ruin_tower(ctx, b, plan, sp.center, info, info['zt'] + C if sp.sides else 0.)
        else:
            ctx.notes.append('Cima rovinata non applicata: la torre ha il tetto. Togli il tetto per avere la torre diroccata.')
    ctx.add(b, faces, split=True, structural=True)
    ctx.tower_info = info
    if sp.roof not in ('none', 'flat'):
        base_o = -ctx.p - ctx.fit('stacking') - .3 if ctx.crenel else _clamp(.5 * M, 1.5, 12)
        rb, ztop = _roof(ctx, plan, base_o, 'Tetto conico' if plan.round else 'Tetto a padiglione', spigot_d=info['hatch'])
        z = info['zw'] if ctx.crenel else info['H']
        ctx.add(rb, pose=(sp.center[0], sp.center[1], z, 0, 0), explode=(0, 0, 4 * C))
        ctx.notes.append(f'Tetto separato a file di tegole sfalsate, pendenza {_clamp(ctx.opt("roof_slope", 58.), 46, 75):.0f}°, '
                         f'perno di centraggio nella botola Ø{info["hatch"]:.1f} mm (sede tetto anche per i tetti decor).')
        info['roof_top'] = z + ztop
        if ctx.opt('flag', False):
            ctx.add(_flag_part(ctx, _clamp(5 * C, 18, 160)), pose=(sp.center[0], sp.center[1], z + ztop, 0, 0),
                    print_rot=('x', -90), explode=(0, 0, 8 * C))
    ctx.hooks.append(lambda sv: _svc_tower(ctx, plan, sp, b, info, sv))
    return b, info


def _sides(ctx, default):
    return parse_sides(ctx.s.options.get('sides'), default)


def _door_side(ctx, sides, default='S'):
    if not ctx.s.door:
        return None
    th = parse_sides(ctx.s.options.get('door_side'), default)[0]
    for cand in [th] + [(th + k) % 360 for k in (90, 270, 180, 45, 315, 135, 225)]:
        if not any(_adiff(cand, x) < 1 for x in sides):
            if cand != th:
                ctx.notes.append('Porta spostata su un lato libero (il lato scelto ha una sede per il muro).')
            return cand
    return None


def _spec(ctx, key, sides_default, door_default='S', **kw):
    s = ctx.s
    sides = _sides(ctx, sides_default)
    d = dict(sides=sides, door_side=_door_side(ctx, sides, door_default), slits=s.arrow_slits, windows=s.windows,
             roof=s.roof, scarp=ctx.opt('scarp', False), hollow=ctx.opt('hollow', True), key=key,
             tube_ports=parse_sides(s.options.get('tube_port_sides'), ''), window_style=str(ctx.opt('window', 'arch')))
    d.update(kw)
    return TowerSpec(**d)


def _round_tower(ctx):
    s = ctx.s
    sp = _spec(ctx, 'tt', 'E,W')
    _tower(ctx, RoundPlan(s.radius), sp, 'Torre tonda')
    ctx.notes.append(f'Torre tonda R = {s.radius:.1f} mm: reach = R; sedi su {_fmt_sides(sp.sides)}.')


def _square_tower(ctx):
    W = _snap(ctx.s.width, ctx.M, 3)
    sp = _spec(ctx, 'tq', 'E,W', roof='pyramid' if ctx.s.roof in ('pyramid', 'cone') else ctx.s.roof)
    _tower(ctx, PolyPlan([(a, W / 2) for a in (0, 90, 180, 270)]), sp, 'Torre quadrata')
    ctx.notes.append(f'Torre quadrata {W:.0f} mm: reach = {W / 2:.0f} mm; sedi su {_fmt_sides(sp.sides)}.')


def _corner_tower(ctx):
    W = _snap(ctx.s.width, ctx.M, 3)
    sp = _spec(ctx, 'to', 'E,N', door_default='SW', scarp=ctx.opt('scarp', True),
               roof='pyramid' if ctx.s.roof not in ('none', 'flat') else ctx.s.roof)
    _tower(ctx, PolyPlan([(a, W / 2) for a in range(0, 360, 45)]), sp, "Torre d'angolo ottagonale")
    ctx.notes.append(f"Torre d'angolo ottagonale {W:.0f} mm tra le facce: reach = {W / 2:.0f} mm in tutte le 8 direzioni "
                     f"(muri anche a 45°); sedi su {_fmt_sides(sp.sides)}.")


def _d_tower(ctx):
    s, T, M = ctx.s, ctx.T, ctx.M
    W = _snap(s.width, M, 3)
    bk = max(T + 2 * M, _snap(W * .4, M))
    sp = _spec(ctx, 'td', 'E,W', door_default='N', scarp=ctx.opt('scarp', True),
               roof='cone' if s.roof == 'pyramid' else s.roof)
    _tower(ctx, DPlan(W, bk), sp, 'Torre a D')
    ctx.notes.append(f'Torre a D larga {W:.0f} mm, fronte semicircolare verso S: reach E/W = {W / 2:.0f} mm, N = {bk / 2:.0f} mm.')


def _bastion(ctx):
    s, T, M = ctx.s, ctx.T, ctx.M
    W = _snap(s.width, M, 4)
    D = _snap(ctx.opt('depth', W * .9), M, 3)
    g = T / 2 + M
    pts = [(-W / 2, g), (-W / 2, -D * .45), (0, -D), (W / 2, -D * .45), (W / 2, g)]
    edges = []
    for i in range(len(pts)):
        a, q = pts[i], pts[(i + 1) % len(pts)]
        d = unit((q[0] - a[0], q[1] - a[1], 0))
        nr = (d[1], -d[0])
        edges.append((math.degrees(math.atan2(nr[1], nr[0])), a[0] * nr[0] + a[1] * nr[1]))
    plan = PolyPlan(edges)
    back = next(i for i, (ang, _) in enumerate(edges) if abs((ang - 90) % 360) < 1e-6)
    sp = _spec(ctx, 'bs', 'E,W', hollow=False, scarp=ctx.opt('scarp', True), open_back=(back,), mount_holes=False,
               roof='none', door_side=None)
    _tower(ctx, plan, sp, 'Bastione')
    ctx.notes.append(f'Bastione a punta di freccia {W:.0f} × {D:.0f} mm con scarpa, gola aperta verso N; reach E/W = {W / 2:.0f} mm.')


# ---------------------------------------------------------------------------
# KEEP (storeys as separate removable levels)
# ---------------------------------------------------------------------------
def _keep(ctx, round_=False):
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    if round_:
        plan, name = RoundPlan(s.radius), 'Torrione tondo'
    else:
        W = _snap(s.width, M, 4)
        plan, name = PolyPlan([(a, W / 2) for a in (0, 90, 180, 270)]), 'Mastio'
    # the levels are hollow halls: walls thinner than the plan allows are reduced (whole modules), with a note
    tk = min(s.thickness, math.floor((plan.inradius() - M) / M + 1e-6))
    if tk < 1:
        what = f'raggio {s.radius:.0f} mm' if round_ else f'larghezza {W:.0f} mm'
        need = f'raggio almeno {2 * M:.0f} mm' if round_ else f'width almeno {4 * M:.0f} mm'
        raise ValueError(f'{name} troppo piccolo ({what}) per avere le sale interne: {need}')
    if tk < s.thickness:
        keep = ctx.items, ctx.notes, ctx.hooks, ctx.lights, ctx.label
        ctx.__init__(s.model_copy(update={'thickness': tk}))
        ctx.items, ctx.notes, ctx.hooks, ctx.lights, ctx.label = keep
        ctx.notes.append(f'{name}: mura ridotte a {tk} {"modulo" if tk == 1 else "moduli"} ({tk * M:.0f} mm) per lasciare spazio alle sale interne.')
        s, T = ctx.s, ctx.T
    fc = max(4, ctx.opt('floor_courses', 8))
    H, zw = ctx.H, ctx.zw
    nlev = max(1, int(zw // (fc * C)))
    levels = [i * fc * C for i in range(nlev)] + [H]
    lw = _clamp(.4 * T, 1.6, 8)
    sl = _clamp(.35 * C, 1.2, 5)
    sides = _sides(ctx, '')
    door = _door_side(ctx, sides)
    style = str(ctx.opt('window', 'arch'))
    hall = ctx.opt('front_arch', False)
    segs0 = plan.segments(0)
    kbodies = []
    for li in range(nlev):
        z0, z1 = levels[li], levels[li + 1]
        top = li == nlev - 1
        b = Body(f'{name} - livello {li + 1}', STONE, 'castle_keep_level')
        faces = []
        sp = TowerSpec(sides=sides if li == 0 else (), door_side=door if li == 0 else None, hollow=False,
                       key=f'k{li}', height=z1, mount_holes=li == nlev - 1 and not round_, roof_seat=False)
        if top:
            info = _tower_body(ctx, plan, sp, b, faces)
            if z0 > 0:  # drop what lies below this level
                b.box('cut', 0, 0, -1, 4 * plan.inradius() + 50, 4 * plan.inradius() + 50, z0 + 1, 'livelli inferiori')
                faces[:] = [f for f in faces if f.z1 > z0 + 1e-6]
                for f in faces:
                    if f.z0 < z0:
                        if f.kind == 'plane':
                            f.origin = f.point(0, z0)
                        else:
                            f.r0 = f.r(z0)
                        f.z0 = z0
                        f.ext_z = (False, f.ext_z[1])
                        f.edge_lines = (f.outer, f.edge_lines[1])
        else:
            _plan_prism(b, 'add', plan.profile(0), z0, z1, 'livello')
            faces += _plan_faces(plan, f'k{li}f', z0, z1, 0, depth=T, ext_z=(li == 0, False), edge_lines=(li > 0, False))
            info = dict(zw=z1, H=z1, zt=min(ctx.rc * C, z1 - C), hs=0, so=0, m=0, zm=z1, faces=faces)
        info['faces'] = faces
        _plan_prism(b, 'cut', plan.profile(-T), z0 + C, (zw + .001) if top else z1 + 1, 'sala')
        if li > 0:
            tmp = Body('battuta')
            cs = ctx.fit('stacking')
            _plan_prism(tmp, 'add', plan.profile(-T + lw + cs), z0 - 1, z0 + sl + cs)
            _plan_prism(tmp, 'cut', plan.profile(-T - cs), z0 - 2, z0 + sl + cs + 1)
            b.solid('cut', tmp.shape(), 'battuta livello')
        if not top:
            tmp = Body('labbro')
            _plan_prism(tmp, 'add', plan.profile(-T + lw), z1 - .01, z1 + sl)
            _plan_prism(tmp, 'cut', plan.profile(-T), z1 - 1, z1 + sl + 1)
            b.solid('add', tmp.shape(), 'labbro di centraggio')
        if li == 0 or top:
            _tower_features(ctx, plan, sp, b, info)
        nwin = max(s.windows, 1)
        w = _clamp(1.0 * M, 4, 60)
        h = _snap(min(w * 1.9, (min(z1, zw) - z0) - 3 * C), C)
        zb = _snap(z0 + ((min(z1, zw) - z0) - h) / 2, C, 0)
        if round_:
            dirs = [(k + .5) * 360 / max(4, nwin * 4) for k in range(max(4, nwin * 4))]
        else:
            dirs = [0, 90, 180, 270]
        if h >= 2 * C:
            for th in dirs:
                if li == 0 and ((door is not None and _adiff(th, door) < 30) or any(_adiff(th, x) < 30 for x in sides)):
                    continue
                i, u, p, tg, nr = _locate(plan, th)
                L = _seg_len(segs0[i])
                per = 1 if round_ else nwin
                for k in range(per):
                    du = 0. if round_ else (k - (per - 1) / 2) * (L / per)
                    q = (p[0] + tg[0] * du, p[1] + tg[1] * du)
                    if hall and th == 270 and not round_:
                        ww = min(L - 2 * T - 2 * M, w * 4)
                        hh = _snap(min((min(z1, zw) - z0) - 2.5 * C, ww * 1.1), C)
                        spec = _window_tools(ctx, b, q, nr, T + 2, z0 + C, ww, hh, 'arch')
                    else:
                        spec = _window_tools(ctx, b, q, nr, T + 2, zb, w, h, style)
                    for f in faces:
                        if getattr(f, 'seg', None) == i and f.outer and f.z0 - 1e-6 <= spec['z0'] <= f.z1:
                            fu = _face_u(f, segs0[i], u + du)
                            f.openings.append(Arch(fu, spec['a'], spec['r'], spec['spring'], spec['z0'], C * .8))
                            if f.kind == 'plane':
                                f.arches.append(Voussoirs(f, fu, spec['a'], spec['r'], spec['spring'], C * .8))
                    ctx.lights.append(dict(kind='window', p=q, n=nr, z=spec['z0'], depth=T, body=b))
        kbodies.append((b, info))
        ctx.add(b, faces, split=False, structural=True, explode=(0, 0, li * 4 * C))
    ctx.notes.append(f'{name}: {nlev} livelli separati e rimovibili da {fc} corsi ({fc * C:.0f} mm), ciascuno con pavimento; '
                     f'labbro di centraggio {lw:.1f} × {sl:.1f} mm nella battuta del livello superiore.')
    if s.roof not in ('none', 'flat'):
        rb, ztop = _roof(ctx, plan, -ctx.p - ctx.fit('stacking') - .3 if ctx.crenel else 1.5, 'Tetto del mastio')
        zr = zw if ctx.crenel else H
        ctx.add(rb, pose=(0, 0, zr, 0, 0), explode=(0, 0, (nlev + 1) * 4 * C))
        flag_z = zr + ztop
    else:
        flag_z = levels[-2] + C * .4
        ctx.items[-1].body.zcyl('cut', 0, 0, flag_z, _clamp(.3 * M, 1.6, 5) + ctx.dia('press'), C, 'sede asta')
    if ctx.opt('flag', True):
        ctx.add(_flag_part(ctx, _clamp(6 * C, 20, 200)), pose=(0, 0, flag_z, 0, 0), explode=(0, 0, (nlev + 2) * 4 * C),
                print_rot=('x', -90))
    ctx.keep = dict(plan=plan, levels=levels, zw=zw, bodies=kbodies, lw=lw)
    ctx.hooks.append(lambda sv: _svc_keep(ctx, plan, levels, sv))


# ---------------------------------------------------------------------------
# GATEHOUSE + portcullis + drawbridge
# ---------------------------------------------------------------------------
def _gate_core(ctx):
    """Smallest gatehouse width/depth (mm, whole modules): the walkway must leave a solid core."""
    M = ctx.M
    inset = ctx.p if ctx.crenel else 0.
    return max(5 * M, math.ceil((2 * (inset + max(1.5, .5 * M))) / M - 1e-6) * M)


def gate_min_width(settings):
    """Minimum gatehouse width for these settings (mm): used by the layouts to narrow a gate on a short edge."""
    s = resolve(settings)
    return _gate_core(Ctx(s))


def _gate_dims(ctx):
    s, C, M, T = ctx.s, ctx.C, ctx.M, ctx.T
    W = _snap(s.width, M, 5)
    D = _snap(ctx.opt('depth', max(W * .75, T + 3 * M)), M, 3)
    w_min = _gate_core(ctx)
    if W < w_min - 1e-6:
        raise ValueError(f'Porta fortificata troppo stretta ({W:.0f} mm) per mura di {T:.0f} mm con camminamento: '
                         f'width almeno {w_min:.0f} mm, oppure riduci thickness')
    if D < w_min - 1e-6:
        if 'depth' in ctx.s.options:
            raise ValueError(f'Porta fortificata troppo poco profonda ({D:.0f} mm) per mura di {T:.0f} mm: '
                             f'profondità almeno {w_min:.0f} mm')
        D = w_min
    rt = min(W * .26, D / 2 - T / 2 - 1.5) if ctx.opt('turrets', True) else 0.
    p_in = (ctx.p if ctx.crenel else 0.) + max(1.5, .25 * M)   # a turret needs a solid core inside its walkway
    # ...and the passage between the turrets must keep its minimum half-width (M * .75)
    if rt and (rt < max(M * 1.2, p_in + 1.) or W / 2 - rt - M * .75 < M * .75):
        if not getattr(ctx, '_turret_note', False):
            ctx.notes.append('Porta fortificata senza torrette: non c\'è spazio per torrette con queste misure '
                             '(aumenta width o la profondità, oppure riduci thickness).')
            ctx._turret_note = True
        rt = 0.
    if W / 2 - rt - M * .75 <= 0:
        raise ValueError(f'Porta fortificata troppo stretta ({W:.0f} mm) per il passaggio: width almeno {2 * (rt + 1.5 * M):.0f} mm')
    a = min(_clamp(W * .2, M * .75, W / 2 - rt - M * .75), W / 2 - rt - M * .75)
    kind = str(ctx.opt('arch', 'pointed'))
    r = a * (1.6 if kind == 'pointed' else 1.0)
    zf = C
    t = C
    zw = ctx.zw
    vd = _clamp(.9 * C, 2, 20)
    spring = zf + 2.0 * a
    apex = arch_apex(a, r, spring)
    lim = zw - 1.2 * C - vd
    if apex > lim:
        spring -= apex - lim
        apex = lim
    if spring < zf + a * .6:
        # low gatehouse: narrow the passage until the arch fits (same arch shape, exact)
        k = r / a
        a_fit = (lim - zf) / (.6 + arch_apex(1., k, 0.))
        if a_fit < max(1.5, .4 * M):
            raise ValueError('Porta troppo bassa per il passaggio: aumenta height (almeno '
                             f'{math.ceil((zf + (.6 + arch_apex(1., k, 0.)) * .4 * M + 1.2 * C + vd + ctx.par_courses * C) / C)} corsi)')
        a, r = a_fit, k * a_fit
        spring = zf + .6 * a
        apex = arch_apex(a, r, spring)
        if not getattr(ctx, '_gate_note', False):
            ctx.notes.append(f'Porta bassa: passaggio ristretto a {2 * a:.1f} mm perché l\'arco stia sotto il camminamento.')
            ctx._gate_note = True
    yf = -D / 2
    g = _clamp(.3 * M, 1.6, 4)
    return dict(W=W, D=D, rt=rt, a=a, r=r, zf=zf, t=t, spring=spring, apex=apex, vd=vd, yf=yf, ya=yf + t / 2 + ctx.fit('loose'),
                za=zf - t / 2, pdia=_clamp(.45 * t, 1.6, 6), pl=_clamp(.5 * M, 2, 8), g=g, gd=_clamp(.25 * M, 1.2, 4),
                yp=yf + t + 2 * ctx.fit('loose') + _clamp(.6 * M, 2.5, 10) + g / 2, kind=kind)


def _gatehouse(ctx):
    s, C, M, T, c = ctx.s, ctx.C, ctx.M, ctx.T, ctx.c
    G = _gate_dims(ctx)
    W, D, rt, a, r = G['W'], G['D'], G['rt'], G['a'], G['r']
    H, zw = ctx.H, ctx.zw
    b = Body('Porta fortificata', STONE, 'castle_gatehouse')
    faces = []
    plan = PolyPlan([(0, W / 2), (90, D / 2), (180, W / 2), (270, D / 2)])
    sides = _sides(ctx, 'E,W')
    _tower_body(ctx, plan, TowerSpec(hollow=False, key='gb', mount_holes=False, roof_seat=False), b, faces)
    if rt:
        Ht = H + ctx.opt('turret_extra_courses', 3) * C
        for sg, cxx in ((-1, -W / 2), (1, W / 2)):
            tinfo = _tower_body(ctx, RoundPlan(rt), TowerSpec(hollow=False, key=f'gt{sg}', center=(cxx, -D / 2), height=Ht,
                                                              mount_holes=False, roof_seat=False), b, [])
            a0 = math.pi / 2 if sg < 0 else math.pi
            for f in tinfo['faces']:
                if f.kind == 'rev' and not f.inward:
                    nf = RevFace(f.key + 'v', f.c, f.r0, f.r1, f.z0, f.z1, a0, a0 + 1.5 * math.pi, ext_z=f.ext_z,
                                 depth=T, edge_lines=f.edge_lines)
                    for o in f.openings:  # crenels: angular -> visible-arc coordinate
                        mid = (o.u0 + o.u1) / 2 / f.rref
                        rel = (mid - a0) % TAU
                        if rel < 1.5 * math.pi:
                            hw = (o.u1 - o.u0) / 2
                            nf.openings.append(Rect(rel * f.rref - hw, rel * f.rref + hw, o.z0, o.z1))
                    faces.append(nf)
                else:
                    faces.append(f)
            for k, ang in enumerate((-90 - sg * 35, -90 + sg * 75)):
                th = math.radians(ang)
                p = (cxx + rt * math.cos(th), -D / 2 + rt * math.sin(th))
                z = _snap(H * .3 + k * 2 * C, C)
                if z + 4 * C < Ht - 3 * C:
                    half, wi = _slit(ctx, b, p, (math.cos(th), math.sin(th)), min(rt, T * 1.5), z, 3 * C)
                    for f in faces:
                        if f.kind == 'rev' and f.key.startswith(f'gt{sg}') and f.key.endswith('v') and f.z0 <= z <= f.z1:
                            u = ((th - f.a0) % TAU) * f.rref
                            f.openings.append(Rect(u - half - .3, u + half + .3, z, z + 3 * C + .3))
        for f in faces:  # block faces hidden by the turrets
            if f.kind == 'plane' and f.key.startswith('gbf') and f.outer:
                if f.seg == 3:
                    f.urange = (lambda z, W=W, rt=rt: (rt, W - rt))
                    f.ext, f.quoin = (False, False), (None, None)
                elif f.seg == 0:
                    f.urange = (lambda z, D=D, rt=rt: (rt, D))
                    f.ext, f.quoin = (False, f.ext[1]), (None, f.quoin[1])
                elif f.seg == 2:
                    f.urange = (lambda z, D=D, rt=rt: (0, D - rt))
                    f.ext, f.quoin = (f.ext[0], False), (f.quoin[0], None)
    zf, spring = G['zf'], G['spring']
    prism_uvw(b, 'cut', (0, -D / 2 - rt - 2, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), arch_profile(0, a, r, spring, zf), D + rt + 4, 'passaggio')
    for f in faces:
        if f.kind == 'plane' and f.key.startswith('gbf') and f.outer and f.seg in (1, 3):
            f.openings.append(Arch(W / 2, a, r, spring, -1, G['vd']))
            f.arches.append(Voussoirs(f, W / 2, a, r, spring, G['vd']))
    faces.append(Paving('gpav', -a, -D / 2, a, D / 2, zf, row=_clamp(1.2 * M, 4, 30)))
    g, gd, yp = G['g'], G['gd'], G['yp']
    b.box('cut', 0, yp, zf, 2 * (a + gd), g + 2 * c, H + 2, 'scanalatura saracinesca')
    t, ya, za, pdia, pl, yf = G['t'], G['ya'], G['za'], G['pdia'], G['pl'], G['yf']
    cl = ctx.fit('loose')                   # drawbridge hinge turns in open seats
    b.cylinder('cut', (-a - .01, ya, za), (1, 0, 0), t + 2 * cl, 2 * a + .02, 'sede cerniera')
    b.box('cut', 0, (yf - 1 + ya) / 2, za - t / 2 - cl, 2 * a, ya - yf + 1, t + cl + 1, 'invito ponte')
    for sg in (-1, 1):
        b.cylinder('cut', (a if sg > 0 else -a - pl - cl, ya, za), (1, 0, 0), pdia + 2 * cl, pl + cl, 'perno cerniera')
        b.box('cut', sg * (a + (pl + cl) / 2), (yf - 1 + ya) / 2, za - pdia / 2 - cl, pl + cl, ya - yf + 1, pdia + 2 * cl, 'invito perno')
    ch = _clamp(.28 * M, 1.4, 4)
    zc = min(G['apex'] + G['vd'] + C * .7, zw - C)
    for sg in (-1, 1):
        b.cylinder('cut', (sg * (a - c - _clamp(.35 * M, 1.5, 6)), -D / 2 - 1, zc), (0, 1, 0), ch, _clamp(.9 * M, 4, 12) + 1, 'foro catena')
    zt = min(ctx.rc * C, H - C)
    for th in sides:
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        ctx.receiver(b, (d[0] * plan.reach(th), d[1] * plan.reach(th)), d, zt)
    ctx.add(b, faces, split=True, structural=True)
    lift = (spring - zf + a) if ctx.opt('portcullis_open', False) else 0.
    ctx.add(_portcullis_part(ctx, G), pose=(0, yp, zf + lift, 0, 0), print_rot=('x', 90), explode=(0, 0, H * .6))
    if ctx.opt('drawbridge', True):
        lowered = ctx.opt('drawbridge_open', True)
        ctx.add(_deck_part(ctx, G), pose=(0, ya, za, 0, 0 if lowered else -90), explode=(0, -3 * M, 0))
    ctx.gate = G
    ctx.hooks.append(lambda sv: _svc_gate(ctx, b, G, sides, sv))
    ctx.notes.append(f'Porta {W:.0f} × {D:.0f} mm, passaggio {2 * a:.1f} mm ad arco {"acuto" if r > a else "a tutto sesto"} '
                     f'(conci radiali dai centri dell\'arco), reach E/W = {W / 2:.0f} mm.')
    ctx.notes.append(f'Ponte levatoio: asse cerniera y = {ya:.2f} mm, z = {za:.2f} mm, perni Ø{pdia:.1f} in sedi aperte verso l\'esterno; '
                     f'saracinesca {g:.1f} mm nella scanalatura a y = {yp:.1f} mm, estraibile dall\'alto. '
                     'Catene: filo o catenella tra gli occhielli e i fori sopra l\'arco.')


def _portcullis_part(ctx, G):
    M, c = ctx.M, ctx.c
    w = 2 * (G['a'] + G['gd']) - 2 * c
    h = ctx.H - G['zf']
    g = G['g']
    b = Body('Saracinesca', IRON, 'castle_portcullis')
    bar = _clamp(.22 * M, 1.2, 4)
    nb = max(3, round(w / (bar * 3.2)))
    step = (w - bar) / (nb - 1)
    sp = _clamp(.5 * M, 2, 10)
    for i in range(nb):
        x = -w / 2 + bar / 2 + i * step
        b.box('add', x, 0, sp, bar, g, h - sp, 'sbarra')
        b.prism('add', (x - bar / 2, g / 2, 0), (0, -1, 0), (1, 0, 0),
                polygon([(0, sp + .01), (bar / 2, sp - bar * .9), (bar, sp + .01)]), g, 'punta')
    nh = max(2, round(h / (bar * 4.5)))
    for j in range(nh):
        b.box('add', 0, 0, sp + bar + j * (h - sp - 2 * bar) / (nh - 1), w, g, bar, 'traversa')
    return b


def _deck_part(ctx, G):
    """Drawbridge deck: origin on the hinge axis (X), lowered along -Y, top at z = t/2."""
    M, c = ctx.M, ctx.fit('loose')          # the deck turns on its hinge pins inside the arch
    a, r, t = G['a'], G['r'], G['t']
    L = G['apex'] - c - G['za']
    aw = a - c
    b = Body('Ponte levatoio', WOOD, 'castle_drawbridge')
    spring_rel = G['spring'] - G['za']
    prof = arch_profile(0, aw, r - c, spring_rel, 0).mapped(lambda q: (q[0], -q[1]))
    b.prism('add', (0, 0, -t / 2), (0, 0, 1), (1, 0, 0), prof, t, 'impalcato')
    b.cylinder('add', (-aw, 0, 0), (1, 0, 0), t, 2 * aw, 'testata cerniera')
    pdia, pl = G['pdia'], G['pl']
    for sg in (-1, 1):
        b.cylinder('add', (aw - .01 if sg > 0 else -aw - pl + c * .5, 0, 0), (1, 0, 0), pdia, pl - c * .5 + .01, 'perno')
    pw = _clamp(.55 * M, 2, 8)
    er = _clamp(.22 * M, 1.2, 4)
    ye = -min(spring_rel - er, L * .85)
    xe = aw - _clamp(.35 * M, 1.5, 6)
    gap = er * .33 + .4                           # plank joints stop short of the chain eyelets (else they cut them loose)
    for k in range(1, int((L + t / 2) / pw)):
        y = -k * pw
        xs = [-aw - .5, aw + .5]
        if abs(y - ye) < er + er * .33 + pw * .5:
            xs = [-aw - .5, -xe - gap, -xe + gap, xe - gap, xe + gap, aw + .5]
        for x0, x1 in zip(xs[::2], xs[1::2]):
            if x1 - x0 > .5:
                ctx.mason.groove(b, (x0, y, t / 2), (1, 0, 0), (0, 1, 0), (0, 0, 1), x1 - x0, 'asse', .7)
    bw = _clamp(.18 * M, .8, 3)
    for sg in (-1, 1):
        b.box('add', sg * aw * .62, -min(spring_rel, L) * .45, t / 2 - .01, bw, min(spring_rel, L) * .8, .35, 'bandella')
    for sg in (-1, 1):
        x = sg * xe
        b.revolve('add', (x, ye, t / 2 + er * .55), (1, 0, 0), (0, 0, 1), circle(er * .33, er, 0), 360, 'occhiello catena')
    return b


def _drawbridge(ctx):
    G = _gate_dims(ctx)
    ctx.add(_deck_part(ctx, G), pose=(0, 0, 0, 0, 0 if ctx.opt('drawbridge_open', True) else -90))
    ctx.notes.append('Ponte levatoio per una «Porta fortificata» con stessa width/height: origine sull\'asse cerniera '
                     f'(perni Ø{G["pdia"]:.1f} × {G["pl"]:.1f} mm).')


def _portcullis(ctx):
    G = _gate_dims(ctx)
    ctx.add(_portcullis_part(ctx, G), print_rot=('x', 90))
    ctx.notes.append('Saracinesca per una «Porta fortificata» con stessa width/height.')


# ---------------------------------------------------------------------------
# BRIDGE, STAIRS, TILE, CAP, DOOR, MOTTE, HALL, KEY
# ---------------------------------------------------------------------------
def _bridge(ctx):
    s, C, M = ctx.s, ctx.C, ctx.M
    L = _snap(s.length, M, 6)
    Wd = _snap(s.width, M, 2)
    H = ctx.H
    pp = _clamp(.5 * M, 2.4, 14)
    zd = H - 2 * C
    if zd < 2 * C:
        raise ValueError(f'Ponte troppo basso ({s.height} corsi): servono almeno 4 corsi '
                         '(2 per l\'impalcato con le arcate + 2 per il parapetto), aumenta height')
    vd = _clamp(.9 * C, 2, 20)
    n = max(1, ctx.opt('arches', max(1, round(L / max(zd * 2.4, 1)))))
    pier = max(L * .12 / n, M)
    span = (L - (n + 1) * pier) / n
    a = span / 2
    spring = zd - a - vd - C * .8
    if spring < C:
        a = max(M, zd - vd - 2 * C)
        spring = zd - a - vd - C * .8
        span = 2 * a
        pier = (L - n * span) / (n + 1)
    b = Body('Ponte in pietra', STONE, 'castle_bridge')
    b.box('add', 0, 0, 0, L, Wd, zd)
    bv = ctx.bevel
    for sg in (-1, 1):
        y0 = sg * Wd / 2
        y1 = sg * (Wd / 2 - pp)
        prof = polygon([(y0, zd - .01), (y1, zd - .01), (y1, H - bv), (y1 - sg * bv, H), (y0 + sg * bv, H), (y0, H - bv)])
        b.prism('add', (-L / 2, 0, 0), (1, 0, 0), (0, 1, 0), prof, L, 'parapetto')
    fF = PlaneFace('pf', (-L / 2, -Wd / 2, 0), (1, 0, 0), (0, -1, 0), 0, H, width=L, depth=Wd)
    fB = PlaneFace('pb', (L / 2, Wd / 2, 0), (-1, 0, 0), (0, 1, 0), 0, H, width=L, depth=Wd)
    for k in range(n):
        cx = -L / 2 + pier + a + k * (span + pier)
        prism_uvw(b, 'cut', (0, -Wd / 2 - pier, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), arch_profile(cx, a, a, spring, -1), Wd + 2 * pier, 'arcata')
        for f, cu in ((fF, cx + L / 2), (fB, L / 2 - cx)):
            f.openings.append(Arch(cu, a, a, spring, -1, vd))
            f.arches.append(Voussoirs(f, cu, a, a, spring, vd))
    for k in range(1, n):
        x = -L / 2 + pier / 2 + k * (span + pier)
        for sg in (-1, 1):
            b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0),
                    polygon([(x - pier / 2, sg * (Wd / 2 - .01)), (x + pier / 2, sg * (Wd / 2 - .01)), (x, sg * (Wd / 2 + pier * .6))]),
                    spring * .8, 'rostro')
    faces = [fF, fB, Paving('bpav', -L / 2, -Wd / 2 + pp, L / 2, Wd / 2 - pp, zd, row=_clamp(1.0 * M, 4, 30))]
    for sg in (-1, 1):
        y = sg * (Wd / 2 - pp)
        faces.append(PlaneFace(f'pp{sg}', (L / 2 if sg < 0 else -L / 2, y, zd), (-1 if sg < 0 else 1, 0, 0), (0, -sg, 0), zd, H,
                               width=L, outer=False, ext_z=(False, True)))
    ctx.add(b, faces, split=True, structural=True)
    ctx.notes.append(f'Ponte {L:.0f} × {Wd:.0f} mm, {n} arcate a tutto sesto da {2 * a:.1f} mm con conci radiali, piano a {zd:.0f} mm.')


def _stairs(ctx):
    s, C, M = ctx.s, ctx.C, ctx.M
    W = _snap(s.width, M, 2)
    n = s.height
    tread = _clamp(ctx.opt('tread', 1.25) * M, 2.5, 40)
    Lr = n * tread
    b = Body('Scalinata', STONE, 'castle_stairs')
    pts = [(0, 0)]
    for k in range(n):
        pts += [(k * tread, (k + 1) * C), ((k + 1) * tread, (k + 1) * C)]
    pts.append((Lr, 0))
    b.prism('add', (0, W / 2, 0), (0, -1, 0), (1, 0, 0), polygon(pts), W, 'gradini')
    faces = []
    if ctx.opt('parapets', True):
        pp, ph = _clamp(.4 * M, 2, 10), 1.5 * C
        prof = polygon([(0, 0), (Lr, 0), (Lr, n * C + ph), (tread * .5, C + ph), (0, C + ph)])
        slope = (n * C - C) / max(Lr - tread * .5, 1e-6)

        def ur(z):
            return (0., Lr) if z <= C + ph else ((z - C - ph) / slope + tread * .5, Lr)
        for sg in (-1, 1):
            b.prism('add', (0, sg * W / 2 + (pp if sg > 0 else 0), 0), (0, -1, 0), (1, 0, 0), prof, pp, 'parapetto')
            if sg < 0:
                f = PlaneFace('sp0', (0, -W / 2 - pp, 0), (1, 0, 0), (0, -1, 0), 0, n * C + ph, urange=ur, depth=pp)
            else:
                f = PlaneFace('sp1', (Lr, W / 2 + pp, 0), (-1, 0, 0), (0, 1, 0), 0, n * C + ph,
                              urange=lambda z: (Lr - ur(z)[1], Lr - ur(z)[0]), depth=pp)
            faces.append(f)
    for k in range(1, n):
        ctx.mason.groove(b, (k * tread, -W / 2, k * C), (0, 1, 0), (0, 0, 1), (-1, 0, 0), W, 'gradino', .6)
    ctx.add(b, faces, structural=True, split=True)
    ctx.notes.append(f'Scalinata: {n} gradini (alzata = 1 corso = {C:.1f} mm, pedata {tread:.1f} mm), larga {W:.0f} mm, sale verso +X.')


def _floor_tile(ctx):
    s, C, M = ctx.s, ctx.C, ctx.M
    W = _snap(s.width, M, 2)
    h = max(1, s.height) * C
    b = Body('Lastra di cortile', STONE_DARK, 'castle_tile')
    b.box('add', 0, 0, 0, W, W, h)
    for th, male in ((0, True), (90, True), (180, False), (270, False)):
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        if male:
            ctx.tenon(b, (d[0] * W / 2, d[1] * W / 2), d, h)
        else:
            ctx.receiver(b, (d[0] * W / 2, d[1] * W / 2), d, h - ctx.c - 1.01)
    ctx.add(b, [Paving('tile', -W / 2, -W / 2, W / 2, W / 2, h, row=_clamp(1.5 * M, 4, 40), outer=True)])
    ctx.notes.append(f'Lastra {W:.0f} × {W:.0f} × {h:.0f} mm: tenoni su E/N e sedi su W/S, si affiancano senza fine.')


def _crenel_cap(ctx):
    s, C, M = ctx.s, ctx.C, ctx.M
    L = _snap(s.length, M, 2)
    p = _clamp(.42 * ctx.T, 2.4, max(2.4, ctx.T - 2.4))
    hc = 4 * C
    old = ctx.z_sill
    ctx.z_sill = 2 * C
    b = Body('Coronamento merlato', STONE, 'castle_cap')
    off = ctx.T / 2 - p / 2  # cap centreline over the outer strip of the wall
    quad = [((-L / 2, -p / 2), (L / 2, -p / 2), (L / 2, p / 2), (-L / 2, p / 2))]
    runs = [((-L / 2, -p / 2), (1., 0.), (0., -1.), _distribute(L, ctx.mw, ctx.cw), p, 0.)]
    b.solid('add', _parapet(ctx, quad, 0, hc, runs), 'merli')
    ctx.z_sill = old
    for u in _cap_pin_positions(ctx, L):
        b.zcyl('cut', -L / 2 + u, 0, -1, ctx.cap_pin_d + ctx.dia('press'), _cap_pin_len(ctx) / 2 + 1.4, 'sede perno')
    f1 = PlaneFace('cap0', (-L / 2, -p / 2, 0), (1, 0, 0), (0, -1, 0), 0, hc, width=L, depth=p)
    f2 = PlaneFace('cap1', (L / 2, p / 2, 0), (-1, 0, 0), (0, 1, 0), 0, hc, width=L, depth=p, outer=False)
    for u in runs[0][3]:
        f1.openings.append(Rect(u - ctx.cw / 2, u + ctx.cw / 2, 2 * C - 1.5, hc + 1))
        f2.openings.append(Rect(L - u - ctx.cw / 2, L - u + ctx.cw / 2, 2 * C - 1.5, hc + 1))
    ctx.add(b, [f1, f2], structural=True, pose=(0, -off, 0, 0, 0))
    npins = len(_cap_pin_positions(ctx, L))
    pb = Body(f'Perno coronamento ×{npins}', STONE_DARK, 'castle_pin')
    pb.cylinder('add', (0, 0, 0), (0, 0, 1), ctx.cap_pin_d, _cap_pin_len(ctx) - .6)
    ctx.add(pb, pose=(L / 2 + 2 * M, 0, 0, 0, 0))
    ctx.notes.append(f'Coronamento L = {L:.0f} mm, spessore {p:.1f} mm, alto 4 corsi: posato sul filo esterno di un muro senza merli '
                     f'(stesso thickness), perni Ø{ctx.cap_pin_d:.1f} mm a passo {3 * M:.0f} mm. Stampa {npins} perni.')


def _door(ctx):
    a, r, spring = _door_dims(ctx, ctx.s.width)
    b, td = _door_part(ctx, a, r, spring, two_leaves=ctx.opt('two_leaves', False))
    ctx.add(b, print_rot=('x', -90))
    ctx.notes.append(f'Portone {2 * a:.1f} mm, arco {"acuto" if r > a else "a tutto sesto"}, spessore {td:.1f} mm.')


def _motte(ctx):
    s = ctx.s
    Rt, Hm = s.radius, ctx.H
    Rb = Rt + Hm / math.tan(math.radians(_clamp(ctx.opt('slope', 35.), 15, 60)))
    b = Body('Motta (collinetta)', EARTH, 'castle_motte')
    rr = min(Hm * .6, (Rb - Rt) * .5)
    b.revolve('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_polygon([(0, 0), (Rb, 0), (Rt, Hm), (0, Hm)], [0, 0, rr, 0]), 360, 'motta')
    ctx.add(b)
    ctx.notes.append(f'Motta: base Ø{2 * Rb:.0f} mm, sommità piana Ø{2 * Rt:.0f} mm a {Hm:.0f} mm (riempimento basso in stampa).')


def _arcade_hall(ctx):
    """Chamber with a large open arched front, barrel vault (no supports), bedding lip; stackable."""
    s, C, M, T, c = ctx.s, ctx.C, ctx.M, ctx.T, ctx.c
    W = _snap(s.width, M, 6)
    D = _snap(s.length, M, 4)
    H, zw = ctx.H, ctx.zw
    b = Body('Sala ad arco', STONE, 'castle_hall')
    faces = []
    plan = PolyPlan([(0, W / 2), (90, D / 2), (180, W / 2), (270, D / 2)])
    sides = _sides(ctx, 'E,W')
    _tower_body(ctx, plan, TowerSpec(hollow=False, key='ha', mount_holes=False, roof_seat=False), b, faces)
    a = W / 2 - T
    if a < max(1.5, .5 * M):
        raise ValueError(f'Sala ad arco troppo stretta: larghezza {W:.0f} mm con mura di {T:.0f} mm non lascia spazio all\'arco '
                         f'(serve width almeno {2 * (T + max(1.5, .5 * M)):.0f} mm, oppure riduci thickness)')
    r = a * (1.6 if str(ctx.opt('arch', 'round')) == 'pointed' else 1.0)
    vd = _clamp(1.1 * C, 3, 30)
    zf = C
    lim = zw - vd - 1.2 * C
    spring = lim - arch_apex(a, r, 0)
    if spring < zf:
        r = a
        spring = lim - a
        if spring < zf:
            raise ValueError('Sala troppo bassa per un arco così largo: aumenta height o riduci width')
    prism_uvw(b, 'cut', (0, -D / 2 - 1, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), arch_profile(0, a, r, spring, zf), D - T + 1, 'sala voltata')
    lip = ctx.opt('lip_courses', 1) * C
    if lip > 0:
        b.box('add', 0, -D / 2 + T * .25, zf - .01, 2 * a + .02, T * .5, lip + .01, 'soglia anti-lettiera')
    for f in faces:
        if f.kind == 'plane' and f.key.startswith('haf') and f.outer and f.seg == 3:
            f.openings.append(Arch(W / 2, a, r, spring, -1, vd))
            f.arches.append(Voussoirs(f, W / 2, a, r, spring, vd))
    top = arch_apex(a, r, spring)
    faces.append(PlaneFace('hab', (a, D / 2 - T, zf), (-1, 0, 0), (0, -1, 0), zf, top - .5,
                           urange=lambda z: (a - (arch_half(a, r, spring, z) or 0), a + (arch_half(a, r, spring, z) or 0)),
                           outer=False, ext_z=(False, False)))
    zt = min(ctx.rc * C, H - C)
    for th in sides:
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        ctx.receiver(b, (d[0] * plan.reach(th), d[1] * plan.reach(th)), d, zt)
    pd = _clamp(.3 * T, 2, 8)
    for sg in (-1, 1):
        for yy in (-D / 4, D / 4):
            x = sg * (W / 2 - T / 2)
            b.zcyl('cut', x, yy, -1, pd + ctx.dia('stacking'), 1.2 * pd + 1, 'sede perno impilaggio')
            if not ctx.crenel:
                b.zcyl('cut', x, yy, H - 1.2 * pd, pd + ctx.dia('stacking'), 1.2 * pd + 1, 'sede perno impilaggio')
    ctx.add(b, faces, split=True, structural=True)
    ctx.hall = dict(a=a, r=r, spring=spring, W=W, D=D)
    ctx.notes.append(f'Sala {W:.0f} × {D:.0f} mm, arco {2 * a:.0f} mm, volta a botte stampabile senza supporti, soglia anti-lettiera '
                     f'{lip:.0f} mm; impilabile (sale senza merli sotto) con 4 perni Ø{pd:.1f} mm.')


def _dovetail_key(ctx):
    dd, n, f = ctx.dd, ctx.dn, ctx.df
    zt = min(ctx.rc, ctx.s.height) * ctx.C
    c = ctx.c
    b = Body('Chiave a farfalla', STONE_DARK, 'castle_key')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0),
            polygon([(-dd, -f / 2), (0, -n / 2), (dd, -f / 2), (dd, f / 2), (0, n / 2), (-dd, f / 2)]), zt, 'chiave')
    ctx.add(b)
    ctx.notes.append(f'Chiave a farfalla {2 * dd:.1f} mm alta {zt:.0f} mm: unisce due sedi femmina affiancate (nodo-nodo, luce {c:.1f} mm).')


# ---------------------------------------------------------------------------
# services (interiors and utilities) via services.py
# ---------------------------------------------------------------------------
def _svc_kinds(sv):
    return [k for k, on in (('water', sv.water), ('cable', sv.raceway or sv.cable_shaft or sv.lights != 'none'),
                            ('light', sv.light_pipes)) if on]


def _svc_ports(ctx, svc, sv, body, p, d, role, height, kinds):
    try:
        svc.check_ports_fit(height, ctx.T, ctx.m, sv, kinds)
    except ValueError as e:
        ctx.notes.append(f'Porte servizi non inserite: {e}')
        return None
    n = (d[0], d[1], 0.)
    return svc.service_port(body, (p[0], p[1], 0), n, (-d[1], d[0], 0.), kinds, role, sv, ctx.m, clearance=ctx.fit('sliding', legacy=.2))


def _svc_try(ctx, svc, sv, body, kind, pts):
    """Like _svc_run but returns the error text (None = channel added) instead of writing a note."""
    notes = ctx.notes
    ctx.notes = []
    try:
        _svc_run(ctx, svc, sv, body, kind, pts)
        return ctx.notes[0].split(': ', 1)[-1] if ctx.notes else None
    finally:
        ctx.notes = notes


def _svc_run(ctx, svc, sv, body, kind, pts):
    lay = svc.port_layout(ctx.m, sv)
    try:
        if kind == 'water':
            svc.water_passage(body, pts, sv.tube_diameter)
        elif kind == 'light':
            svc.light_pipe(body, pts)
        else:
            svc.raceway(body, pts, diameter=lay['cable']['diameter'], min_bend_radius=max(sv.min_bend_radius, lay['cable']['diameter'] / 2 + .6))
    except ValueError as e:
        ctx.notes.append(f'Canale {kind} non inserito: {e}')


def _svc_wall(ctx, b, info, sv):
    svc = ctx.svc
    kinds = [k for k in _svc_kinds(sv) if k != 'cable' or sv.raceway]
    if kinds:
        lay = svc.port_layout(ctx.m, sv)
        pts = info['pts']
        ok = True
        try:
            svc.check_ports_fit(info['zt'], ctx.T, ctx.m, sv, kinds)
        except ValueError as e:
            ctx.notes.append(f'Servizi nel muro non inseriti: {e}')
            ok = False
        if ok:
            d0 = (pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])
            d1 = (pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1])
            d0 = unit((*d0, 0))[:2]
            d1 = unit((*d1, 0))[:2]
            ext = ctx.dd + 1
            for k in kinds:
                v = lay[k]['v']
                run = [(pts[0][0] + d0[0] * ext, pts[0][1] + d0[1] * ext, v)] + [(q[0], q[1], v) for q in pts[1:-1]] + \
                      [(pts[-1][0] + d1[0] * ext, pts[-1][1] + d1[1] * ext, v)]
                _svc_run(ctx, svc, sv, b, k, run)
            for kind, p, d in ((info['ends'][0], pts[0], d0), (info['ends'][1], pts[-1], d1)):
                _svc_ports(ctx, svc, sv, b, p, d, 'male' if kind == 'tenon' else 'female', info['zt'], kinds)
            ctx.notes.append('Canali servizi lungo l\'asse del muro alle quote standard (' + ', '.join(
                f'{k} {lay[k]["v"]:.0f} mm' for k in kinds) + '), passanti nei connettori.')


def _svc_lights(ctx, sv):
    svc = ctx.svc
    if sv.lights == 'none':
        return
    n = 0
    for L in ctx.lights:
        if L['kind'] in ('slit', 'window') and sv.lights in ('windows', 'all'):
            p, nr = L['p'], L['n']
            dpt = L['depth']
            o = (p[0] - nr[0] * dpt * .78, p[1] - nr[1] * dpt * .78, L['z'] - .2)
            try:
                svc.led_seat(L['body'], o, (0, 0, 1), sv.led_diameter, 'window', seat=ctx.fits.explicit('seat'))
                n += 1
            except ValueError as e:
                ctx.notes.append(f'Sede LED non inserita: {e}')
        if L['kind'] == 'door' and sv.lights in ('torches', 'all'):
            p, nr = L['p'], L['n']
            t = (-nr[1], nr[0])
            for sg in (-1, 1):
                q = (p[0] + t[0] * sg * (L['a'] + ctx.M * .9), p[1] + t[1] * sg * (L['a'] + ctx.M * .9))
                z = L['z'] * .75
                L['body'].cylinder('cut', (q[0] - nr[0] * 7, q[1] - nr[1] * 7, z), (nr[0], nr[1], 0), 3.2, 7.5, 'sede torcia')
                parts = svc.torch_sconce(sv.led_diameter, seat=ctx.fits.explicit('seat'))
                yaw = math.degrees(math.atan2(nr[1], nr[0])) + 90
                ctx.add_parts(parts, pose=(q[0], q[1], z, yaw, 0), explode=(nr[0] * 3 * ctx.M, nr[1] * 3 * ctx.M, 0))
                n += 1
    if n:
        ctx.notes.append(f'Luci: {n} sedi LED Ø{sv.led_diameter:.0f} mm / torce (fili verso l\'interno; collegare nel canale cavi).')


def _svc_tower(ctx, plan, sp, b, info, sv):
    svc = ctx.svc
    C, T = ctx.C, ctx.T
    cx, cy = sp.center
    kinds = _svc_kinds(sv)
    lay = svc.port_layout(ctx.m, sv)
    cav = info.get('cavity')
    core_top = cav[1] if cav else 0.
    if kinds and info.get('receivers'):
        for th, pf, d in info['receivers']:
            ports = _svc_ports(ctx, svc, sv, b, pf, d, 'female', info['zt'], kinds)
            if ports is None:
                continue
            for k in kinds:
                v = lay[k]['v']
                # end 1 mm INSIDE the cavity: ending on its wall side left a 0.5 mm skin that closed the channel
                end_r = (plan.inradius() - T - 1.) if cav and v < core_top else 0.
                q = (cx + d[0] * end_r, cy + d[1] * end_r) if end_r else (cx, cy)
                if math.dist(pf, q) > 1:
                    _svc_run(ctx, svc, sv, b, k, [(pf[0] + d[0], pf[1] + d[1], v), (q[0], q[1], v)])
        ctx.notes.append('Torre: porte servizi standard su ogni sede (' + ', '.join(f'{k} {lay[k]["v"]:.0f} mm' for k in kinds) +
                         '), canali fino all\'interno.')
    shaft = None        # (local x, y, d) of the cable shaft: the floors get a matching passage
    if sv.cable_shaft:
        d = lay['cable']['diameter']
        z0 = core_top - C if cav else 0.
        z1 = info['zw']
        try:
            off = 0 if not info['hatch'] else info['hatch'] / 2 + d
            svc.cable_shaft(b, cx + off, cy, max(z0, 0), z1, d)
            shaft = (off, 0., d)
            ctx.notes.append(f'Pozzo cavi Ø{d:.1f} mm nel nucleo della torre, da {max(z0, 0):.0f} a {z1:.0f} mm.')
        except ValueError as e:
            ctx.notes.append(f'Pozzo cavi non inserito: {e}')
    if sv.electronics_bay and cav:
        try:
            parts = svc.electronics_bay(b, (cx, cy, 0), sv.bay_size, sv.battery, sv.usb_port, clearance=ctx.fit('seat', legacy=.25))
            ctx.add_parts(parts, explode=(0, 0, -4 * C), print_rot=None)
            ctx.notes.append(f'Vano elettronica {sv.bay_size[0]:.0f}×{sv.bay_size[1]:.0f}×{sv.bay_size[2]:.0f} mm nella base, '
                             'sportello removibile dal basso (dimensioni scheda da confermare).')
        except ValueError as e:
            ctx.notes.append(f'Vano elettronica non inserito: {e}')
    elif sv.electronics_bay:
        ctx.notes.append('Vano elettronica: disponibile solo nelle torri cave (options hollow=true).')
    if cav and (sv.floors or sv.stairs != 'none' or sv.interior):
        z_floor, z_vault, inr = cav
        shape = 'round' if plan.round else ('square' if isinstance(plan, PolyPlan) and len(plan.edges) == 4 else None)
        if shape is None:
            ctx.notes.append('Solai interni: disponibili per torri tonde e quadrate.')
        else:
            inner = inr if shape == 'round' else 2 * inr
            try:
                levels = svc.floor_heights(int((z_vault - z_floor) // C), max(sv.floors, 0), C) if sv.floors else []
                levels = [z_floor + z for z in levels]
                spiral = sv.stairs == 'spiral' and shape == 'round'
                clr = ctx.fit('seat', legacy=.25)
                stair = None
                if spiral:
                    r_st = inr - clr - .3
                    stair = svc.spiral_stair(r_st, z_floor, (levels[-1] if levels else z_vault) - .2, masonry=ctx.m)
                if levels:
                    t_fl = 2.4
                    yaws = [0.] * len(levels)
                    if stair is not None:
                        # each floor turns so its 120° stair opening is centred on the steps that cross it
                        si = stair[0]['stair']
                        da = 360. / si['steps_per_turn']
                        for j, z in enumerate(levels):
                            # steps crossing the plate or the ledge tabs under it (2 mm + 0.8 chamfer)
                            ks = [k for k in range(si['steps']) if z_floor + k * si['rise'] < z + t_fl + .3
                                  and z_floor + (k + 1) * si['rise'] > z - 3.1] or [si['steps'] - 1]
                            yaws[j] = ((min(ks) * da - da / 2) + (max(ks) + 1) * da) / 2
                            if (max(ks) + 1) * da - (min(ks) * da - da / 2) > 116:
                                ctx.notes.append(f'Solaio {j + 1}: la scala a chiocciola attraversa il solaio su più di 116°: '
                                                 'aumenta i corsi tra i solai.')
                    # bayonet: 3 tabs; with the spiral stair 2 tabs square to the stair opening, so the steps
                    # that cross the floor never meet a tab
                    tabs = (2 if spiral else svc.BAYONET_TABS) if shape == 'round' else 0
                    svc.floor_ledges(b, shape, (cx, cy), inner, levels, tabs=tabs,
                                     phase=[y + 180. / max(tabs, 1) for y in yaws])
                    hatch = None if spiral else (min(12., inner * .5), min(12., inner * .5))
                    passage = hatch_at = None
                    if shaft is not None:
                        # the cable climbs the open interior from the wall ports to the shaft in the roof
                        # vault: every floor needs the passage on the shaft axis, clear of the hatch
                        # (hatch moved to the rim, as far as floor_level allows)
                        span = (inner - clr) if shape == 'round' else inner / 2
                        sx, _, sd = shaft
                        if hatch is not None:
                            hatch_at = (-(span - hatch[0] / 2 - 1.3), 0.)
                        clear_hatch = hatch is None or sx - (sd + 1) / 2 > hatch_at[0] + hatch[0] / 2 + 1.2
                        if spiral:
                            ctx.notes.append('Pozzo cavi: con la scala a chiocciola i solai non hanno il passaggio cavi '
                                             '(la scala occupa tutto il vano): far salire i cavi nell\'apertura della scala.')
                        elif clear_hatch and abs(sx) + (sd + 1) / 2 + 1.2 <= span:
                            passage = shaft
                        else:
                            ctx.notes.append('Pozzo cavi: torre troppo stretta per il passaggio cavi nei solai, '
                                             'i cavi passano dalla botola.')
                    for z, yaw in zip(levels, yaws):
                        ctx.add_parts(svc.floor_level(shape, inner, thickness=t_fl, stair='spiral' if spiral else 'none',
                                                      stair_radius=(r_st + .4) if spiral else None, hatch=hatch,
                                                      hatch_at=hatch_at if passage is not None else None,
                                                      clearance=clr, shaft=passage, notches=tabs),
                                      pose=(cx, cy, z, yaw, 0), explode=(0, 0, 2 * C))
                    if passage is not None:
                        ctx.notes.append(f'Solai con passaggio cavi Ø{passage[2] + 1:.1f} mm in asse col pozzo cavi.')
                    if tabs:
                        ctx.notes.append(f'Solai a baionetta: {tabs} denti per battuta. Si montano dal fondo aperto della torre, '
                                         f'dal più alto: tacche sui denti (ruotando il solaio fra una battuta e l\'altra), oltre la sua battuta '
                                         f'ruota di {180 / tabs:.0f}° e appoggia sui denti.')
                    else:
                        # a square plate cannot turn in a square room: the tower is printed in sections cut one
                        # course above every floor, each floor drops onto its ledge from the open top of its section
                        for it in ctx.items:
                            if it.body is b:
                                it.cuts = [z + C for z in levels]
                        ctx.notes.append(f'Torre quadrata con solai: stampata in {len(levels) + 1} sezioni tagliate un corso sopra '
                                         'ogni solaio (perni di centraggio); posa il solaio sulla sua battuta, poi impila la sezione sopra.')
                    if z_floor > 0 and tabs:
                        # electronics bay: the base is closed, the floors cannot come in from below
                        for it in ctx.items:
                            if it.body is b:
                                it.cuts = [z + C for z in levels]
                        ctx.notes.append('Con il vano elettronica la base della torre è chiusa: torre in sezioni tagliate '
                                         'un corso sopra ogni solaio, i solai si posano dall\'alto di ogni sezione.')
                if stair is not None:
                    ctx.add_parts(stair, pose=(cx, cy, 0, 0, 0))
                    if levels:
                        ctx.notes.append('Scala a chiocciola: si avvita dal fondo attraverso le aperture dei solai già montati.')
                if sv.stairs == 'straight':
                    ctx.notes.append('Scala dritta interna: usa la struttura «Scalinata» o services.straight_stair su misura.')
                ctx.notes.append(f'Interno cavo con {len(levels)} solai removibili su battute smussate a 45°.')
            except ValueError as e:
                ctx.notes.append(f'Solai interni non inseriti: {e}')


def _svc_keep(ctx, plan, levels, sv):
    """Keep: service ports on the receivers of the ground level with channels into its hall (as the
    towers), and a cable passage through the floor of every upper level (vertical cable route)."""
    svc, C, T = ctx.svc, ctx.C, ctx.T
    bodies = ctx.keep['bodies']
    kinds = _svc_kinds(sv)
    lay = svc.port_layout(ctx.m, sv)
    name = ctx.label or 'Mastio'
    b0, info0 = bodies[0]
    inner = plan.inradius() - T
    if kinds and info0.get('receivers'):
        done = 0
        for th, pf, d in info0['receivers']:
            if _svc_ports(ctx, svc, sv, b0, pf, d, 'female', info0['zt'], kinds) is None:
                continue
            for k in kinds:
                v = lay[k]['v']
                if not C + 1 < v < levels[1] - 1:
                    ctx.notes.append(f'{name}: canale {k} a {v:.0f} mm fuori dalla sala del primo livello, non inserito.')
                    continue
                q = (d[0] * (inner - 1.), d[1] * (inner - 1.))       # 1 mm inside the hall
                _svc_run(ctx, svc, sv, b0, k, [(pf[0] + d[0], pf[1] + d[1], v), (q[0], q[1], v)])
            done += 1
        if done:
            ctx.notes.append(f'{name}: porte servizi standard sulle sedi del primo livello (' +
                             ', '.join(f'{k} {lay[k]["v"]:.0f} mm' for k in kinds) + '), canali fino alla sala.')
    if sv.cable_shaft or sv.raceway or sv.lights != 'none':
        dc = lay['cable']['diameter']
        rs = inner - ctx.keep['lw'] - 1.2 - (dc + 1) / 2 - .5       # clear of the centring lip / rebate
        if rs > (dc + 1) / 2 + 2:
            for li, (b, _) in enumerate(bodies[1:], start=1):
                b.zcyl('cut', 0, rs, levels[li] - 1, dc + 1, C + 2, 'passaggio cavi solaio')
            ctx.notes.append(f'{name}: passaggio cavi Ø{dc + 1:.1f} mm nel pavimento di ogni livello superiore, '
                             'in asse da un livello all\'altro (lato N): i cavi salgono di sala in sala.')
        else:
            ctx.notes.append(f'{name}: sale troppo piccole per il passaggio cavi tra i livelli.')
    miss = [n for n, on in (('vano elettronica', sv.electronics_bay), ('scale interne', sv.stairs != 'none')) if on]
    if miss:
        ctx.notes.append(f'{name}: {", ".join(miss)} non ancora disponibili nel mastio (usa una torre); '
                         'i solai sono già i pavimenti dei livelli separati.')


def _svc_gate(ctx, b, G, sides, sv):
    svc = ctx.svc
    kinds = _svc_kinds(sv)
    if not kinds:
        return
    lay = svc.port_layout(ctx.m, sv)
    W, a = G['W'], G['a']
    xj = (a + W / 2) / 2
    zo = G['apex'] + G['vd'] + ctx.C * .6
    for th in sides:
        d = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        _svc_ports(ctx, svc, sv, b, (d[0] * W / 2, d[1] * W / 2), d, 'female', min(ctx.rc * ctx.C, ctx.H - ctx.C), kinds)
    top_arch = G['apex'] + G['vd']
    for i, k in enumerate(kinds):
        v = lay[k]['v']
        rr = lay[k]['diameter'] / 2
        z = min(zo + i * 1.5 * lay[k]['diameter'], ctx.zw - ctx.C)
        e0, e1 = (W / 2 + 1, 0, v), (-W / 2 - 1, 0, v)
        paths = []
        if v - 1.25 * rr > top_arch + 1.2:          # already above the arch: straight through
            paths.append([e0, e1])
        paths.append([e0, (xj, 0, v), (xj, 0, z), (-xj, 0, z), (-xj, 0, v), e1])
        # stiff runs (light pipes, R ≥ 5 d): inclined ramps in the piers, as low over the arch as possible
        # (a ramp may cross the cable riser: a light fibre can share the cable channel)
        zr = top_arch + 1.25 * rr + 1.2
        xb = a + rr + 1.6
        if zr > v:
            for ang in (45., 60., 70.):
                xa = xb + (zr - v) / math.tan(math.radians(ang))
                if xa < W / 2 - 2:
                    paths.append([e0, (xa, 0, v), (xb, 0, zr), (-xb, 0, zr), (-xa, 0, v), e1])
        err = None
        for pts in paths:
            err = _svc_try(ctx, svc, sv, b, k, pts)
            if err is None:
                break
        if err is not None:
            ctx.notes.append(f'Canale {k} non inserito nella porta: {err}')
    ctx.notes.append('Porta: canali servizi da E a W che scavalcano l\'arco dentro la muratura.')


def _services(ctx):
    sv = ctx.s.services
    wanted = _svc_kinds(sv) + [k for k in ('interior', 'electronics_bay', 'roof_access') if getattr(sv, k)] + \
        (['floors'] if sv.floors else []) + (['stairs'] if sv.stairs != 'none' else [])
    if not wanted:
        return
    try:
        from . import services as svc
    except ImportError:
        ctx.notes.append('Servizi richiesti non applicati: modulo services.py non disponibile in questa versione.')
        return
    ctx.svc = svc
    for h in ctx.hooks:
        h(sv)
    _svc_lights(ctx, sv)


# ---------------------------------------------------------------------------
# catalogue (JSON-ready: no callables)
# ---------------------------------------------------------------------------
_FN = {
    'wall': _wall, 'wall_corner': _wall_corner, 'wall_stairs': _wall_stairs,
    'round_tower': _round_tower, 'square_tower': _square_tower, 'corner_tower': _corner_tower, 'd_tower': _d_tower,
    'keep': lambda c: _keep(c, False), 'round_keep': lambda c: _keep(c, True), 'motte': _motte, 'arcade_hall': _arcade_hall,
    'gatehouse': _gatehouse, 'portcullis': _portcullis, 'drawbridge': _drawbridge, 'bridge': _bridge, 'bastion': _bastion,
    'stairs': _stairs, 'slit_insert': lambda c: _insert(c, 'slit'), 'window': lambda c: _insert(c, 'window'),
    'crenel_cap': _crenel_cap, 'floor_tile': _floor_tile, 'door': _door, 'dovetail_key': _dovetail_key,
}


def _e(id, label, group, footprint, description, **defaults):
    return dict(id=id, label=label, group=group, footprint=footprint, description=description, defaults=defaults)


STRUCTURES = [
    _e('wall', 'Muro di cinta', 'Mura', 'linear',
       'Cortina con camminamento dietro i merli, feritoie con strombatura interna, beccatelli opzionali; tenoni a coda di rondine.',
       length=120, height=12, thickness=2, arrow_slits=2),
    _e('wall_corner', "Muro d'angolo", 'Mura', 'linear',
       "Due bracci uniti a spigolo (options['angle'] = angolo interno), cantonali alternati.",
       length=64, height=12, thickness=2, arrow_slits=1, options={'angle': 90}),
    _e('wall_stairs', 'Muro con scala', 'Mura', 'linear', 'Cortina con scala addossata che sale al camminamento.',
       length=160, height=12, thickness=2, arrow_slits=2),
    _e('round_tower', 'Torre tonda', 'Torri', 'round',
       'Torre cilindrica con muratura curva, merli smussati, feritoie a spirale, porta e tetto conico a tegole.',
       radius=30, height=18, arrow_slits=3, door=True, roof='cone', options={'sides': 'E,W'}),
    _e('square_tower', 'Torre quadrata', 'Torri', 'square', 'Torre quadrata con cantonali, merli smussati, feritoie, tetto a padiglione.',
       width=56, height=18, arrow_slits=4, roof='pyramid', options={'sides': 'E,W'}),
    _e('corner_tower', "Torre d'angolo", 'Torri', 'round', 'Torre ottagonale con scarpa, sedi su lati a 90° o diagonali.',
       width=56, height=18, arrow_slits=3, roof='pyramid', options={'sides': 'E,N'}),
    _e('d_tower', 'Torre a D', 'Torri', 'round', 'Torre semicircolare sporgente all\'esterno, dorso piatto verso il cortile.',
       width=56, height=16, arrow_slits=3, options={'sides': 'E,W'}),
    _e('keep', 'Mastio', 'Torrioni e mastio', 'square',
       'Grande torre quadrata a livelli separati rimovibili, finestre, tetto e asta con bandiera.',
       width=88, height=34, windows=1, door=True, roof='pyramid', options={'floor_courses': 9}),
    _e('round_keep', 'Torrione tondo', 'Torrioni e mastio', 'round', 'Torrione cilindrico a livelli separati con finestre e bandiera.',
       radius=44, height=30, windows=1, door=True, roof='cone', options={'floor_courses': 8}),
    _e('arcade_hall', 'Sala ad arco', 'Torrioni e mastio', 'square',
       'Camera con grande arco aperto e volta a botte, soglia anti-lettiera; impilabile su più piani (habitat).',
       width=96, length=80, height=14, options={'arch': 'round', 'sides': 'E,W'}),
    _e('motte', 'Motta (collinetta)', 'Torrioni e mastio', 'round', 'Collinetta di terra con sommità piana per un torrione.',
       radius=50, height=8),
    _e('gatehouse', 'Porta fortificata', 'Porte e ponti', 'square',
       'Corpo di guardia con arco acuto o a tutto sesto, torrette, saracinesca e ponte levatoio incernierato.',
       width=72, height=16, options={'arch': 'pointed', 'sides': 'E,W'}),
    _e('portcullis', 'Saracinesca', 'Porte e ponti', 'linear', 'Griglia separata che scorre nelle scanalature della porta.',
       width=72, height=16),
    _e('drawbridge', 'Ponte levatoio', 'Porte e ponti', 'linear', 'Impalcato in tavole con perni cerniera e occhielli per le catene.',
       width=72, height=16),
    _e('bridge', 'Ponte in pietra', 'Porte e ponti', 'linear', 'Ponte ad arcate con parapetti, conci radiali e piano lastricato.',
       length=160, width=32, height=8),
    _e('bastion', 'Bastione / barbacane', 'Porte e ponti', 'square', 'Bastione a punta di freccia con scarpa e merlatura.',
       width=72, height=12, arrow_slits=4, options={'sides': 'E,W'}),
    _e('stairs', 'Scalinata', 'Dettagli', 'linear', 'Scala in pietra con parapetti, un corso per gradino.', width=24, height=6),
    _e('slit_insert', 'Modulo feritoia', 'Dettagli', 'linear',
       "Tratto di muro con feritoia a croce o a buco di serratura (options['slit']), sedi femmina ai lati.",
       length=24, height=12, options={'slit': 'cross'}),
    _e('window', 'Modulo bifora', 'Dettagli', 'linear', 'Tratto di muro con bifora ad archi esatti, colonnina e oculo.',
       length=40, height=12),
    _e('crenel_cap', 'Coronamento merlato', 'Dettagli', 'linear', 'Merlatura da posare su qualsiasi muro senza merli (perni).',
       length=120, height=4),
    _e('floor_tile', 'Lastra di cortile', 'Dettagli', 'square', 'Pavimento lastricato con incastri sui quattro lati.', width=64, height=1),
    _e('door', 'Portone in legno', 'Dettagli', 'linear', 'Anta in tavole con bandelle, borchie e anello (separata).', width=16, height=8),
    _e('dovetail_key', 'Chiave a farfalla', 'Dettagli', 'linear', 'Unisce due sedi femmina (torre-torre, sala-torre).', height=8),
]
STRUCTURES += landscape.entries(_e)
_FN.update(garden_wall=landscape.garden_wall, wall_arch=landscape.wall_arch, rock_base=landscape.rock_base)
_BY_ID = {d['id']: d for d in STRUCTURES}
ALIASES = {'tower': 'round_tower', 'tower_round': 'round_tower', 'tower_square': 'square_tower', 'keep_round': 'round_keep',
           'tower_corner': 'corner_tower', 'tower_d': 'd_tower', 'barbican': 'bastion', 'slit': 'slit_insert',
           'bifora': 'window', 'curtain_wall': 'wall', 'hall': 'arcade_hall'}


def resolve(settings):
    """Settings with catalogue defaults for every field the user did not set explicitly."""
    sid = ALIASES.get(settings.structure, settings.structure)
    spec = _BY_ID.get(sid)
    if spec is None:
        raise ValueError(f'Struttura sconosciuta «{settings.structure}». Disponibili: ' + ', '.join(_BY_ID))
    given = settings.model_fields_set
    upd = {k: v for k, v in spec['defaults'].items() if k not in given and k not in ('options', 'masonry')}
    look = spec['defaults'].get('masonry')
    if look and 'masonry' not in given and not settings.style:     # own stone look, unless a castle style decides
        upd['masonry'] = settings.masonry.model_copy(update=look)
    opts = dict(spec['defaults'].get('options', {}))
    opts.update(settings.options)
    upd['options'] = opts
    upd['structure'] = sid
    out = settings.model_copy(update=upd)
    out.__pydantic_fields_set__ = set(given) | set(upd)
    return out


def reach(settings, side='E'):
    """Distance from the structure centre to its connector face on ``side`` (mm)."""
    s = resolve(settings)
    sid = s.structure
    M = s.masonry.module if s.brick is None else s.brick.masonry.module
    th = parse_sides(side)[0]
    if sid in ('round_tower', 'round_keep'):
        return s.radius
    if sid in ('square_tower', 'corner_tower'):
        return PolyPlan([(a, _snap(s.width, M, 3) / 2) for a in range(0, 360, 90 if sid == 'square_tower' else 45)]).reach(th)
    if sid == 'keep':
        return _snap(s.width, M, 4) / 2
    if sid == 'gatehouse':
        W = _snap(s.width, M, 5)
        return W / 2 if th % 180 == 0 else _snap(float(s.options.get('depth', max(W * .75, s.thickness * M + 3 * M))), M, 3) / 2
    if sid == 'bastion':
        return _snap(s.width, M, 4) / 2
    if sid == 'arcade_hall':
        return _snap(s.width, M, 6) / 2 if th % 180 == 0 else _snap(s.length, M, 4) / 2
    if sid == 'd_tower':
        W = _snap(s.width, M, 3)
        return DPlan(W, max(s.thickness * M + 2 * M, _snap(W * .4, M))).reach(th)
    exact = str(s.options.get('exact_length', '')).lower() in ('1', 'true', 'yes')
    if sid == 'wall_corner':  # arm length from the vertex (axis) to the end face
        return max(2 * M, float(s.length)) if exact else _snap(s.length, M, 2)
    if sid == 'wall' and exact:
        return max(2 * M, float(s.length)) / 2
    if sid in ('wall', 'slit_insert', 'window', 'crenel_cap'):
        return _snap(s.length, M, 2) / 2
    raise ValueError(f'Struttura senza sedi: {sid}')


# ---------------------------------------------------------------------------
# build modes
# ---------------------------------------------------------------------------
def _pose(part, x=0., y=0., z=0., yaw=0., pitch=0.):
    """Our 'pitch' is the tilt about the part's X axis (drawbridge raised) = place()'s roll."""
    return place(part, x, y, z, yaw, roll=pitch)


def _rotated(shape, rot):
    if not rot:
        return shape
    return shape.rotate((0, 0, 0), {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[rot[0]], rot[1])


def _peg_points(shape, z, r, count=3):
    bb = shape.BoundingBox()
    pts, n = [], max(10, min(28, int(max(bb.xlen, bb.ylen) / (1.2 * r)) + 1))
    for i in range(n):
        for j in range(n):
            x = bb.xmin + (i + .5) * bb.xlen / n
            y = bb.ymin + (j + .5) * bb.ylen / n
            if all(shape.isInside(cq.Vector(x + dx, y + dy, z + dz), 1e-3)
                   for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)) for dz in (-1.2, 1.6 * r + .8)):
                pts.append((x, y))
                if count == 1:
                    return pts
    if not pts:
        return []
    if count == 1:
        return pts[:1]
    cx, cy = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
    chosen = [max(pts, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)]
    while len(chosen) < count:
        cand = max(pts, key=lambda p: min(math.dist(p, q) for q in chosen))
        if min(math.dist(cand, q) for q in chosen) < 3 * r:
            break
        chosen.append(cand)
    return chosen


def _sections(ctx, item, shape):
    """Split a tall part into stackable sections of N courses with centring pegs."""
    C, c = ctx.C, ctx.fit('stacking')       # centring pegs between sections
    nc = ctx.opt('section_courses', 0) or max(2, int(ctx.opt('section_height', 180.) // C))
    bed = _bed(ctx)
    if bed is not None:   # every section (+ its centring pegs, + the last half course) under the bed height
        pr0 = _clamp(.22 * ctx.T, 1.2, 4)
        nc = max(2, min(nc, int((bed[2] - 2 - 1.6 * pr0 - .5 * C) // C)))
    bb = shape.BoundingBox()
    step = nc * C
    if bb.zmax <= step + C * .5:
        return [shape]
    def piece(z0, z1):
        box = cq.Solid.makeBox(bb.xlen + 20, bb.ylen + 20, z1 - z0, cq.Vector(bb.xmin - 10, bb.ymin - 10, z0))
        return shape.intersect(box).Solids()

    # cut every ``step``; a cut that would leave loose pieces (merlons, turrets, arches)
    # is lowered course by course until both sides stay single solids
    pr = _clamp(.22 * ctx.T, 1.2, 4)
    cuts, secs, z0 = [], [], bb.zmin
    while z0 + step < bb.zmax - C * .5:
        fallback = None
        z = z0 + step
        while z > z0 + C * .5:
            lo, hi = piece(z0 - (0 if cuts else 1), z), piece(z, bb.zmax + 1)
            if len(lo) == 1 and len(hi) == 1:
                if _peg_points(shape, z - 1e-3, pr + 1.2, 1):  # solid below AND above the cut
                    fallback = (z, lo[0])
                    break
                fallback = fallback or (z, lo[0])
            z -= C
        if fallback is None:
            raise ValueError(f'Impossibile dividere «{item.name}» in sezioni da {nc} corsi senza staccare pezzi: '
                             'cambia section_courses o usa la modalità monolitica')
        z, lo = fallback
        cuts.append(z)
        secs.append(lo)
        z0 = z
    secs.append(piece(z0, bb.zmax + 1)[0])
    ph = 1.6 * pr
    for k, z in enumerate(cuts):
        pts = _peg_points(shape, z - 1e-3, pr + 1.2)
        if not pts:
            ctx.notes.append(f'Sezione {k + 1}: nessun punto pieno per i perni di centraggio a {z:.0f} mm.')
            continue
        lo = secs[k].fuse(*[cq.Solid.makeCylinder(pr, ph, cq.Vector(x, y, z - .01)) for x, y in pts]).clean()
        hi = secs[k + 1].cut(*[cq.Solid.makeCylinder(pr + c, ph + 1.5, cq.Vector(x, y, z - 1)) for x, y in pts]).clean()
        secs[k], secs[k + 1] = lo.Solids()[0], hi.Solids()[0]
    ctx.notes.append(f'{item.name}: {len(secs)} sezioni da {nc} corsi ({step:.0f} mm) con perni di centraggio Ø{2 * pr:.1f} mm.')
    return secs


def _sections_at(ctx, item, shape, cuts):
    """Sections cut at given heights (e.g. just above each floor of a square tower) with centring pegs."""
    C, c = ctx.C, ctx.fit('stacking')
    bb = shape.BoundingBox()
    pr = _clamp(.22 * ctx.T, 1.2, 4)
    ph = 1.6 * pr
    cuts = [z for z in sorted(cuts) if bb.zmin + C <= z <= bb.zmax - C]
    edges = [bb.zmin - 1] + cuts + [bb.zmax + 1]
    secs = []
    for z0, z1 in zip(edges, edges[1:]):
        box = cq.Solid.makeBox(bb.xlen + 20, bb.ylen + 20, z1 - z0, cq.Vector(bb.xmin - 10, bb.ymin - 10, z0))
        got = shape.intersect(box).Solids()
        if len(got) != 1:
            ctx.notes.append(f'{item.name}: il taglio a {z0:.0f}–{z1:.0f} mm staccherebbe dei pezzi, torre lasciata intera.')
            return [shape]
        secs.append(got[0])
    for k, z in enumerate(cuts):
        pts = _peg_points(shape, z - 1e-3, pr + 1.2)
        if not pts:
            ctx.notes.append(f'Sezione {k + 1}: nessun punto pieno per i perni di centraggio a {z:.0f} mm.')
            continue
        lo = secs[k].fuse(*[cq.Solid.makeCylinder(pr, ph, cq.Vector(x, y, z - .01)) for x, y in pts]).clean()
        hi = secs[k + 1].cut(*[cq.Solid.makeCylinder(pr + c, ph + 1.5, cq.Vector(x, y, z - 1)) for x, y in pts]).clean()
        secs[k], secs[k + 1] = lo.Solids()[0], hi.Solids()[0]
    return secs


def _bricks(ctx):
    """Bill of distinct stones from the masonry plan of the outer faces + one part per stone type."""
    M, C = ctx.M, ctx.C
    bill = Counter()
    for it in ctx.items:
        if not it.structural:
            continue
        for f in it.faces:
            if not getattr(f, 'outer', False) or getattr(f, 'depth', 0) <= 0 or f.kind not in ('plane', 'rev'):
                continue
            for L, h, rad in ctx.mason.stones(f):
                key = (max(1, round(L / M)), max(1, round(h / C)), max(1, round(f.depth / M)), round(rad / M) * M if rad else 0)
                bill[key] += 1
    types = sorted(bill.items(), key=lambda kv: (-kv[1], kv[0]))
    keep_parts = [it for it in ctx.items if not it.structural]
    room = MAX_PARTS - len(keep_parts)
    if len(types) > room:
        ctx.notes.append(f'Troppi tipi di pietra ({len(types)}): mostrati i {room} più usati.')
        types = types[:room]
    try:
        from .bricks import build_bricks
    except Exception:
        build_bricks = None
    from ...domain.castle import CastleBrickSettings
    from .relief import ORGANIC
    loose = ctx.m.style in ORGANIC
    if loose:
        ctx.notes.append('Costruzione mattone per mattone: i sassi stanno su file regolari, così ogni forma si ripete e si può montare. '
                         'Per i sassi senza file scegli «Monolitico» o «A sezioni».')
    if ctx.m.plaster > 0 or ctx.m.inserts > 0 or ctx.opt('arch_trim', 'none') != 'none':
        ctx.notes.append('Costruzione mattone per mattone: intonaco, mattoni sparsi e archi in mattoni non si applicano.')
    total = sum(q for _, q in types)
    ctx.notes.append(f'Distinta pietre ({total} pezzi, {len(types)} tipi; lunghezza × corsi × profondità in moduli):')
    new = []
    pg = progress()
    for i_t, ((lm, hc, dm, rad), qty) in enumerate(types):
        name = f'Pietra {lm}×{hc}×{dm}' + (f' R{rad:.0f}' if rad else '') + f' ×{qty}'
        pg.report(i_t, len(types), name)
        ctx.notes.append(f'  {name}')
        shape = None
        if build_bricks is not None:
            try:
                base = ctx.s.brick.model_dump() if ctx.s.brick is not None else dict(shape='rubble' if loose else 'ashlar')
                base.update(kind='castle_brick', length=min(lm, 12), height=min(hc, 8), depth=min(dm, 6), radius=float(rad),
                            variants=1, layout='print', masonry=ctx.m.model_dump())
                if ctx.s.fits is not None:   # the structure's fits win over the designed brick's
                    base['fits'] = ctx.s.fits.model_dump()
                base.pop('replace_group', None)
                parts, _ = build_bricks(CastleBrickSettings.model_validate(base))
                if parts:
                    shape = parts[0]['_shape']
            except Exception as e:
                if _is_cancel(e):
                    raise
                shape = None
        if shape is None:
            b = Body(name, STONE, 'castle_stone')
            cs = ctx.fit('stacking')
            L, h, D = lm * M - cs, hc * C - cs, dm * M - cs
            if rad:
                ang = L / rad
                o = Outline((rad - D, 0))
                o.line(rad, 0).arc_to(rad * math.cos(ang), rad * math.sin(ang), (0, 0))
                o.line((rad - D) * math.cos(ang), (rad - D) * math.sin(ang)).arc_to(rad - D, 0, (0, 0), cw=True)
                b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), o.profile(), h)
            else:
                b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-L / 2, -D / 2, L / 2, D / 2, min(ctx.m.bevel, L / 4)), h)
            shape = b.shape()
        new.append(Item(None, (), shape=shape, name=name, color=STONE, role='castle_stone'))
    ctx.items = new + keep_parts


def _cut(shape, tools):
    """One multi-tool boolean cut (non destructive, oriented bounding boxes)."""
    if not tools:
        return shape
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.TopTools import TopTools_ListOfShape
    op = BRepAlgoAPI_Cut()
    args, tl = TopTools_ListOfShape(), TopTools_ListOfShape()
    args.Append(shape.wrapped)
    for t in tools:
        tl.Append(t.wrapped)
    op.SetArguments(args)
    op.SetTools(tl)
    op.SetNonDestructive(True)
    op.SetUseOBB(True)
    op.Build()
    if not op.IsDone():
        raise ValueError('taglio muratura non riuscito')
    return cq.Shape.cast(op.Shape())


def _raised(ctx, it):
    """Item with raised stones (relief.py): sets ``it.extras`` = [(name, colour, shape)] for a second colour."""
    from . import relief
    # sections and bed tiles cut the wall: there the coloured pieces stay fused
    split = ctx.opt('split_colors', True) and ctx.s.build == 'monolithic' and ctx.s.layout != 'print' and not ctx.opt('fit_bed', False)
    try:
        shp, extra = relief.dressed(ctx, it, split)
    except Exception as e:
        if _is_cancel(e):
            raise
        ctx.notes.append(f'{it.name}: pietre in rilievo non applicate ({e}).')
        return it.body.shape()
    it.extras = [(f'{it.name} - {relief.EXTRA_NAMES[k]}', relief.color_of(ctx, k), v) for k, v in extra.items()]
    if ctx.m.plaster > 0:
        it.color = relief.PLASTER
    elif ctx.m.two_tone and any(n.endswith('pietre') for n, _, _ in it.extras):
        it.color = relief.MORTAR
    if it.extras:
        ctx.notes.append(f'{it.name}: le parti di altro colore sono pezzi separati già in sede, da stampare insieme al muro '
                         'con una stampante a più colori. Con la disposizione «stampa» restano unite al muro.')
    return shp


def _carved(ctx, it):
    """Structure solid, then masonry in two batched cuts: course lines first, joints after.

    Two passes are ~3x faster than one: the joint grooves never have to be
    intersected with each other and with the course rings in the same boolean.
    """
    from . import relief
    if relief.needed(ctx, it.faces):
        return _raised(ctx, it)
    base = it.body.shape()
    tools = Body('muratura')
    ctx.mason.carve(tools, it.faces)
    lines = [c for c, l in tools.cuts if l in ('ricorso', 'lastra', 'estradosso')]
    joints = [c for c, l in tools.cuts if l not in ('ricorso', 'lastra', 'estradosso')]
    try:
        # no ShapeUpgrade clean here: merging the coplanar/cylindrical pieces of a small carved parapet
        # (round tower r 16, 8 courses, thick walls) returned an INVALID solid; the raw boolean is valid
        out = _cut(_cut(base, lines), joints)
        sol = out.Solids()
        if len(sol) == 1:  # (full BRepCheck of the carved solid costs seconds; tests check it)
            return sol[0]
        ctx.notes.append(f'{it.name}: muratura non applicata (risultato diviso in {len(sol)} solidi).')
    except Exception as e:  # keep the structure printable even if the stone carving fails
        if _is_cancel(e):
            raise
        ctx.notes.append(f'{it.name}: muratura non applicata ({e}).')
    return base


def _finish(ctx):
    s = ctx.s
    out = []
    pg = progress()
    lo = 0.
    if s.build == 'bricks':
        lo = .6
        with pg.span(0., lo):
            _bricks(ctx)
    with pg.span(lo, 1.):
        _finish_items(ctx, out, pg)
    return _finish_layout(ctx, out)


def _pin_print_rot(shp):
    bb = shp.BoundingBox()
    return ('y', 90) if bb.xlen > bb.ylen else ('x', 90)   # dowel stands on its end


def _bed(ctx):
    """Print volume when the structure must fit it (options fit_bed / bed), else None."""
    if not ctx.opt('fit_bed', False):
        return None
    from . import parse_bed
    return parse_bed(ctx.s.options.get('bed'))


def _finish_items(ctx, out, pg):
    s = ctx.s
    bed = _bed(ctx)
    n_it = len(ctx.items)
    part_slice = getattr(ctx, 'part_slice', None)
    for i_it, it in enumerate(ctx.items):
        if part_slice and i_it % part_slice[1] != part_slice[0]:
            continue  # built by another worker (layouts.py splits heavy structures)
        pg.report(i_it, n_it, it.name)
        extras = []
        if it.shape is not None:
            shapes = [it.shape]
        else:
            with pg.span(i_it / n_it, (i_it + 1) / n_it):
                shp = _carved(ctx, it) if (it.faces and s.build != 'bricks') else it.body.shape()
                tall = bed is not None and shp.BoundingBox().zlen > bed[2] - 2
                if getattr(it, 'cuts', None):
                    shapes = _sections_at(ctx, it, shp, it.cuts)
                elif tall and not it.split:
                    # roofs and other unsplittable parts taller than the bed: even horizontal cuts with pegs
                    bz = shp.BoundingBox()
                    nz = math.ceil(bz.zlen / (bed[2] - 12))
                    shapes = _sections_at(ctx, it, shp, [bz.zmin + k * bz.zlen / nz for k in range(1, nz)])
                    if len(shapes) > 1:
                        ctx.notes.append(f'{it.name}: {len(shapes)} sezioni orizzontali per il piano di stampa, perni di centraggio.')
                else:
                    shapes = _sections(ctx, it, shp) if ((s.build == 'sections' or tall) and it.split) else [shp]
        tag = ' - sezione' if len(shapes) > 1 else ''
        if bed is not None and it.shape is None:
            # in-plan split of parts wider than the bed (keyed tiles), after the vertical sections
            from .bedsplit import needs_split, split_for_bed
            tiles = []
            for k, shp in enumerate(shapes):
                if needs_split(shp, bed):
                    got, ex, nts = split_for_bed(shp, bed, ctx.M, ctx.C, ctx.T, ctx.fit('sliding'), ctx.fit('press'), it.name)
                    ctx.notes += nts
                    extras += ex
                    tiles += [(k, j if len(got) > 1 else None, g) for j, g in enumerate(got)]
                else:
                    tiles.append((k, None, shp))
        else:
            tiles = [(k, None, shp) for k, shp in enumerate(shapes)]
        for k, (sec, tile, shp) in enumerate(tiles):
            name = it.name + (f'{tag} {sec + 1}' if tag else '') + (f' - tessera {tile + 1}' if tile is not None else '')
            holder = Body(name, it.color, it.role)
            holder._shape = shp
            p = holder.part()
            x, y, z, yaw, pitch = it.pose
            if s.layout == 'exploded':
                x, y, z = x + it.explode[0], y + it.explode[1], z + it.explode[2] + k * 3 * ctx.C
            _pose(p, x, y, z, yaw, pitch)
            p['_print_rot'] = it.print_rot
            if part_slice:
                p['_item'] = (i_it, k)
            out.append(p)
        for j, (name, shp, role) in enumerate(extras):     # keys and pins of the tiles, baked in the part frame
            holder = Body(name, STONE_DARK if role == 'castle_key' else WOOD, role)
            holder._shape = shp
            p = holder.part()
            x, y, z, yaw, pitch = it.pose
            _pose(p, x, y, z, yaw, pitch)
            p['_print_rot'] = _pin_print_rot(shp) if role == 'castle_pin' else None
            if part_slice:
                p['_item'] = (i_it, len(tiles) + j)
            out.append(p)
        for j, (name, color, shp) in enumerate(getattr(it, 'extras', ())):     # second colour, in the wall frame
            holder = Body(name, color, 'castle_inlay')
            holder._shape = shp
            p = holder.part()
            x, y, z, yaw, pitch = it.pose
            if s.layout == 'exploded':
                x, y, z = x + it.explode[0], y + it.explode[1], z + it.explode[2]
            _pose(p, x, y, z, yaw, pitch)
            p['_print_rot'] = it.print_rot
            if part_slice:
                p['_item'] = (i_it, len(tiles) + len(extras) + j)
            out.append(p)
    pg.report(n_it, n_it, ctx.label or 'Struttura')


def _finish_layout(ctx, out):
    s = ctx.s
    if s.layout == 'print':
        for p in out:
            p['_shape'] = _rotated(p['_shape'], p.get('_print_rot'))
        print_layout(out)
    for p in out:
        p.pop('_print_rot', None)
    if len(out) > MAX_PARTS:
        raise ValueError(f'Troppe parti ({len(out)}): usa la modalità monolitica o sezioni più alte')
    return out


def build_structure(settings, part_slice=None):
    """-> (parts, notes) for one castle structure (parts carry live ``_shape``).

    ``part_slice=(j, m)``: only items with index % m == j (parts tagged ``_item``), so a
    layout can generate the parts of one big structure in parallel processes."""
    s = resolve(settings)
    ctx = Ctx(s)
    ctx.part_slice = part_slice if part_slice and part_slice[1] > 1 else None
    ctx.label = _BY_ID[s.structure]['label']
    _FN[s.structure](ctx)
    _services(ctx)
    return _finish(ctx), ctx.notes
