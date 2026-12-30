"""Castle brick catalogue: realistic, printable stone bricks on the masonry grid.

Contract
    BRICKS        list of dicts {id, label, group, description, defaults, demo}
    MODIFIERS     modifier descriptions for the UI (from ``stone.py``)
    MODIFIER_PRESETS, BRICK_SETS
    build_bricks(settings: CastleBrickSettings) -> (parts, notes)

Grid (all shapes)
    plan size = n * module - joint, height = n * course (contact faces exact), so
    stones stack on the grid and show a mortar gap of ``joint``. The nominal cell of
    a straight stone is [0, L] x [0, D] x [0, H]; the front (main visible face)
    looks toward -Y. Interlock features sit on the grid cell centres, so they also
    match in running bond:
        pins    holes for 1.75 mm filament pins, top and bottom
        studs   low round studs on top, matching recesses (with clearance) below
        tongue  shallow tongue on top along the length, groove below
Realism comes from the modifier stack (``stone.apply_modifiers``), seeded by
(masonry.seed, shape, variant, modifier index, seed_offset).
"""
from __future__ import annotations

import math

import cadquery as cq

from ..track.builder import Body, rounded_rect, print_layout, place
from ...domain.castle import CastleBrickSettings
from ...domain.fits import resolve as resolve_fits
from . import stone as S
from .stone import (Blank, soft_outline, sector_outline, extrude, revolve_z, halfspace,
                    apply_modifiers, default_modifiers, preset_modifiers, stone_color, stone_rng,
                    MODIFIERS, MODIFIER_PRESETS)

V = cq.Vector
PIN = 1.75
MIN_WALL = 1.2


# ---------------------------------------------------------------------------
# catalogue
# ---------------------------------------------------------------------------
def _e(id, label, group, description, demo='wall', preset=None, **defaults):
    return dict(id=id, label=label, group=group, description=description, demo=demo,
                preset=preset, defaults=defaults)


BRICKS = [
    _e('ashlar', 'Concio squadrato', 'Conci squadrati',
       'Il mattone base del castello: lunghezza, profondità e altezza a piacere sulla griglia.',
       length=2, depth=1, height=1),
    _e('half', 'Mezzo concio', 'Conci squadrati', 'Metà lunghezza: chiude i corsi sfalsati alle estremità.',
       length=2, depth=1, height=1),
    _e('quarter', 'Quarto di concio', 'Conci squadrati', 'Un quarto della lunghezza (minimo un modulo).',
       length=4, depth=1, height=1),
    _e('header', 'Diatono (di punta)', 'Conci squadrati',
       'Pietra messa di punta che attraversa il muro: lega le due facce della parete.',
       length=2, depth=1, height=1),
    _e('corner_block', "Concio d'angolo", 'Angolari', "Concio con una testa in vista: per gli spigoli dei muri.",
       length=2, depth=1, height=1),
    _e('bullnose', 'Spigolo arrotondato', 'Angolari', "Concio d'angolo con lo spigolo verticale arrotondato.",
       length=2, depth=1, height=1),
    _e('quoin', 'Cantonale a L', 'Angolari',
       "Pietra d'angolo a L che abbraccia lo spigolo: due bracci (opzione «braccio» in moduli).",
       length=2, depth=1, height=1, options=dict(braccio=2)),
    _e('curved', 'Concio curvo da torre', 'Torri tonde',
       'Settore di corona circolare con archi esatti: la lunghezza è misurata sulla faccia esterna.',
       demo='ring', length=2, depth=1, height=1, radius=48),
    _e('column_drum', 'Rocchio di colonna', 'Torri tonde',
       'Disco di colonna impilabile (opzione «scanalature» = numero di scanalature).',
       demo='stack', length=2, depth=2, height=2, options=dict(scanalature=0)),
    _e('tower_cap', 'Cappello di torretta', 'Torri tonde',
       'Copertura conica (o piatta) per torrette tonde, con gronda e pomolo.',
       demo='row', length=4, depth=4, height=1, radius=0, interlock='pins', options=dict(forma='cono', altezza=1.4)),
    _e('voussoir', "Cuneo d'arco", 'Archi e volte',
       "Concio a cuneo con facce ad arco esatte: raggio = luce interna dell'arco, «conci» = quanti cunei nell'arco.",
       demo='arch', length=2, depth=1, height=1, radius=24, options=dict(conci=9)),
    _e('keystone', 'Chiave di volta', 'Archi e volte',
       "Il concio centrale dell'arco, più alto e leggermente sporgente.",
       demo='row', length=2, depth=1, height=1, radius=24, options=dict(conci=9)),
    _e('merlon', 'Merlo', 'Merli e coronamento',
       'Merlo massiccio con cima smussata, ghibellina (coda di rondine) o guelfa, feritoia opzionale.',
       demo='row', length=2, depth=1, height=3, interlock='pins', options=dict(cima='smussata', feritoia=True)),
    _e('coping', 'Copertina con gocciolatoio', 'Merli e coronamento',
       'Lastra di coronamento a schiena d\'asino, sporgente, con gocciolatoio sotto.',
       length=2, depth=1, height=1, options=dict(sporto=1.4)),
    _e('corbel', 'Mensola (beccatello)', 'Merli e coronamento',
       'Mensola a tre gradini con ovoli: sorregge le caditoie dei castelli.',
       demo='row', length=1, depth=1, height=2, options=dict(sporto=1)),
    _e('arrow_slit', 'Feritoia (coppia)', 'Aperture',
       'Due mezze pietre che formano una feritoia strombata, semplice o a croce con oculi.',
       demo='pair', length=2, depth=1, height=3, options=dict(croce=False, oculi=True)),
    _e('window_sill', 'Davanzale', 'Aperture', 'Davanzale inclinato e sporgente con gocciolatoio.',
       length=3, depth=1, height=1, options=dict(sporto=1.8)),
    _e('lintel', 'Architrave', 'Aperture', 'Architrave sopra porte e finestre, con sottarco ribassato opzionale.',
       demo='row', length=4, depth=1, height=2, options=dict(arco=True)),
    _e('plinth', 'Zoccolo a scarpa', 'Basamenti e cornici',
       'Pietra di base con la faccia inclinata (scarpa) e toro opzionale in cima.',
       length=2, depth=1, height=2, options=dict(pendenza=14, toro=False)),
    _e('string_course', 'Cordolo a toro', 'Basamenti e cornici',
       'Corso con un cordone semicircolare sporgente: segna i piani delle torri.',
       length=2, depth=1, height=1),
    _e('rubble', 'Pietra di campo', 'Rustici',
       'Pietra irregolare di campo: contorno casuale con raccordi esatti, sopra e sotto piani per impilare.',
       length=2, depth=1, height=1, preset='rustico'),
    _e('rusticated', 'Bugnato', 'Rustici',
       'Concio con bugna: a cuscino, a punta di diamante o rustica (opzione «bugna»).',
       length=2, depth=1, height=1, preset='bugnato', options=dict(bugna='cuscino')),
    _e('cobble', 'Sampietrino', 'Pavimenti e scale', 'Cubetto da selciato a tronco di piramide con testa bombata.',
       demo='pave', length=1, depth=1, height=1, interlock='none'),
    _e('floor_tile', 'Lastra di pavimento', 'Pavimenti e scale',
       'Lastra sottile per pavimenti e cammini di ronda (opzione «spessore» in mm).',
       demo='pave', length=2, depth=2, height=1, interlock='none', preset='squadrato', options=dict(spessore=3)),
    _e('stair_step', 'Gradino', 'Pavimenti e scale', 'Gradino con toro sul bordo: si impilano sfalsati di un modulo.',
       demo='stair', length=3, depth=2, height=1),
    _e('custom', 'Pietra su misura', 'Su misura',
       'Disegna il contorno in pianta (mm) e scegli i modificatori: diventa una pietra stampabile.',
       length=2, depth=1, height=1),
    _e('set_fiabesco', 'Set «Castello fiabesco»', 'Set pronti',
       'Kit di pietre in arenaria «burattata» come nei diorami di riferimento: conci, angolari, conci da torre, archi, merli.',
       demo='row', length=2, depth=1, height=1, variants=3, preset='fiabesco'),
]
_BY_ID = {b['id']: b for b in BRICKS}

BRICK_SETS = [
    dict(id='castello_fiabesco', brick='set_fiabesco', label='Castello fiabesco',
         description='Arenaria color sabbia, facce bombate e spaccate, giunti profondi, ogni pietra diversa.',
         color='#d9c3a0', preset='fiabesco',
         items=[dict(shape='ashlar', length=1), dict(shape='ashlar', length=2), dict(shape='ashlar', length=3),
                dict(shape='corner_block', length=2), dict(shape='quoin', length=2),
                dict(shape='curved', length=2, radius=48), dict(shape='voussoir', length=2, radius=24),
                dict(shape='keystone', length=2, radius=24), dict(shape='merlon', length=2, height=3),
                dict(shape='coping', length=2)]),
]


# ---------------------------------------------------------------------------
# grid
# ---------------------------------------------------------------------------
class Grid:
    def __init__(self, st: CastleBrickSettings):
        mz = st.masonry
        self.m, self.c, self.j = mz.module, mz.course, mz.joint
        self.h = self.j / 2
        self.fits = resolve_fits(st.fits, st.clearance)
        self.cl = self.fits.get('stacking')                 # studs / tongues: stacking fit per side
        self.st = st
        # interlock sizes
        self.pin_d = PIN + 2 * self.fits.get('press', legacy=(st.clearance + .1) / 2)   # filament pins: press fit
        self.stud_d = min(8., max(2., .42 * self.m))
        self.stud_h = min(2., max(.8, .2 * self.c))
        self.rec_d = self.stud_d + 2 * self.cl
        self.tongue_w = None

    def pin_depth(self, H):
        return max(1., min(4., .42 * H, (H - .8) / 2))

    def site_r(self):
        return max(self.pin_d / 2 + .8, self.rec_d / 2 + .6)

    def cells(self, nx, ny, x0=0., y0=0.):
        m = self.m
        return [(x0 + (i + .5) * m, y0 + (k + .5) * m) for i in range(nx) for k in range(ny)]


def _opt(st, key, default):
    v = st.options.get(key, default)
    if isinstance(default, bool):
        return bool(v) if not isinstance(v, str) else v.lower() in ('1', 'true', 'si', 'sì', 'yes')
    if isinstance(default, (int, float)) and not isinstance(default, bool):
        try:
            return type(default)(float(v))
        except (TypeError, ValueError):
            return default
    return v


def _depth_limit(*dims):
    return max(.4, min(2., .28 * min(dims)))


def _box_contact(g, L, D, H, ends=(True, True), top=True, bottom=True):
    h = g.h
    out = []
    if ends[0]:
        out.append(((h, 0, 0), (-1, 0, 0)))
    if ends[1]:
        out.append(((L - h, 0, 0), (1, 0, 0)))
    if bottom:
        out.append(((0, 0, 0), (0, 0, -1)))
    if top:
        out.append(((0, 0, H), (0, 0, 1)))
    return out


def _plan(points, H, radii=0., arcs=None):
    return extrude(soft_outline(points, radii, arcs), (0, 0, 0), (0, 0, 1), (1, 0, 0), H)


def _section_x(points, x0, x1, radii=0., arcs=None):
    """Profile in (y, z) extruded along +X from x0 to x1."""
    return extrude(soft_outline(points, radii, arcs), (x0, 0, 0), (1, 0, 0), (0, 1, 0), x1 - x0)


def _section_y(points, y0, y1, radii=0., arcs=None):
    """Profile in (x, z) extruded along Y between y0 and y1 (y0 < y1)."""
    return extrude(soft_outline(points, radii, arcs), (0, y1, 0), (0, -1, 0), (1, 0, 0), y1 - y0)


# ---------------------------------------------------------------------------
# shape builders (return a list of Blank; most shapes give one)
# ---------------------------------------------------------------------------
def _box(g, Lm, Dm, Hc, name, visible_end=False, radii=0.):
    L, D, H = Lm * g.m, Dm * g.m, Hc * g.c
    h = g.h
    pts = [(h, h), (L - h, h), (L - h, D - h), (h, D - h)]
    solid = _plan(pts, H, radii)
    return Blank(solid, _box_contact(g, L, D, H, ends=(True, not visible_end)), name=name, height=H,
                 depth_limit=_depth_limit(L - g.j, D - g.j, H),
                 sites=dict(top=g.cells(Lm, Dm), bottom=g.cells(Lm, Dm), tongue=(h, L - h, D / 2, D - g.j)),
                 extra=dict(L=L, D=D, H=H))


def b_ashlar(st, g, i):
    return [_box(g, st.length, st.depth, st.height, 'Concio')]


def b_half(st, g, i):
    return [_box(g, max(1, st.length // 2), st.depth, st.height, 'Mezzo concio')]


def b_quarter(st, g, i):
    return [_box(g, max(1, round(st.length / 4)), st.depth, st.height, 'Quarto di concio')]


def b_header(st, g, i):
    return [_box(g, st.depth, st.length, st.height, 'Diatono')]


def b_corner_block(st, g, i):
    return [_box(g, st.length, st.depth, st.height, "Concio d'angolo", visible_end=True)]


def b_bullnose(st, g, i):
    L, D = st.length * g.m, st.depth * g.m
    rb = .38 * min(L, D) - g.h
    return [_box(g, st.length, st.depth, st.height, 'Spigolo arrotondato', visible_end=True, radii=[0, rb, 0, 0])]


def b_quoin(st, g, i):
    Dm = st.depth
    L1 = max(st.length, Dm + 1)
    L2 = max(int(_opt(st, 'braccio', st.length)), Dm + 1)
    m, h, H = g.m, g.h, st.height * g.c
    L, D, Lb = L1 * m, Dm * m, L2 * m
    pts = [(h, h), (L - h, h), (L - h, D - h), (D - h, D - h), (D - h, Lb - h), (h, Lb - h)]
    solid = _plan(pts, H)
    contact = [((L - h, 0, 0), (1, 0, 0)), ((0, Lb - h, 0), (0, 1, 0)), ((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))]
    cells = g.cells(L1, Dm) + g.cells(Dm, L2 - Dm, 0, D)
    return [Blank(solid, contact, name='Cantonale', height=H, depth_limit=_depth_limit(D - g.j, H),
                  sites=dict(top=cells, bottom=cells), extra=dict(L=L, D=D, H=H, L2=Lb))]


def _tower_radius(st, g):
    R = st.radius or max(6 * g.m, (st.depth + 3) * g.m)
    if R - st.depth * g.m < g.m:
        raise ValueError(f'Raggio torre troppo piccolo: almeno {(st.depth + 1) * g.m:.0f} mm per profondità {st.depth}')
    return R


def b_curved(st, g, i):
    m, h, H = g.m, g.h, st.height * g.c
    R = _tower_radius(st, g)
    D = st.depth * m
    th = st.length * m / R
    if th > math.pi * .9:
        raise ValueError('Concio curvo troppo lungo per questo raggio')
    a0, a1 = -math.pi / 2 - th / 2, -math.pi / 2 + th / 2
    solid = extrude(sector_outline(R - D + h, R - h, a0, a1, gap=g.j), (0, 0, 0), (0, 0, 1), (1, 0, 0), H)
    d0, d1 = (math.cos(a0), math.sin(a0)), (math.cos(a1), math.sin(a1))
    n0, n1 = (d0[1], -d0[0]), (-d1[1], d1[0])    # outward normals of the side planes
    p0 = (-n0[0] * h, -n0[1] * h, 0)
    p1 = (-n1[0] * h, -n1[1] * h, 0)
    contact = [(p0, (n0[0], n0[1], 0)), (p1, (n1[0], n1[1], 0)), ((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))]
    sites = []
    for k in range(st.length):
        a = a0 + (k + .5) * m / R
        for q in range(st.depth):
            r = R - (q + .5) * m
            sites.append((r * math.cos(a), r * math.sin(a)))
    return [Blank(solid, contact, name='Concio curvo', height=H, depth_limit=_depth_limit(D - g.j, H, st.length * m),
                  sites=dict(top=sites, bottom=sites, tongue_arc=(R - D / 2, a0, a1, D - g.j)),
                  extra=dict(R=R, theta=th, H=H, D=D))]


def b_column_drum(st, g, i):
    L, H = st.length * g.m, st.height * g.c
    Rc = (L - g.j) / 2
    solid = cq.Solid.makeCylinder(Rc, H, V(L / 2, L / 2, 0))
    n = max(0, int(_opt(st, 'scanalature', 0)))
    if n >= 3:
        rf = min(Rc * math.pi / n * .38, Rc * .18)
        tools = [cq.Solid.makeCylinder(rf, H + 2, V(L / 2 + (Rc + rf * .3) * math.cos(2 * math.pi * k / n),
                                                     L / 2 + (Rc + rf * .3) * math.sin(2 * math.pi * k / n), -1))
                 for k in range(n)]
        solid = S._one(solid.cut(*tools).clean())
    return [Blank(solid, [((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))], front=None, name='Rocchio',
                  height=H, depth_limit=_depth_limit(Rc, H), sites=dict(top=[(L / 2, L / 2)], bottom=[(L / 2, L / 2)]),
                  extra=dict(L=L, H=H))]


def b_tower_cap(st, g, i):
    Rb = st.radius or st.length * g.m / 2
    tb = st.height * g.c
    o = max(.6, .1 * g.m)
    form = str(_opt(st, 'forma', 'cono'))
    hc = Rb * float(_opt(st, 'altezza', 1.4)) if form != 'piatto' else .28 * Rb
    zb = tb
    fr = max(.8, .1 * Rb) if form != 'piatto' else 0
    pts = [(0, 0), (Rb, 0), (Rb, .45 * tb), (Rb + o, .45 * tb), (Rb + o, zb)]
    arcs = {}
    if fr:
        rn = fr * .55
        zc = zb + hc + fr * .4
        zt = zc - math.sqrt(fr * fr - rn * rn)
        pts += [(rn, zt), (0, zc + fr)]
        arcs = {5: ((0, zc), True)}
    else:
        pts += [(0, zb + hc)]
    radii = [0, 0, 0, 0, .3] + [0] * (len(pts) - 5)
    solid = revolve_z(soft_outline(pts, radii, arcs))
    return [Blank(solid, [((0, 0, 0), (0, 0, -1))], front=None, name='Cappello di torretta', height=tb,
                  depth_limit=_depth_limit(tb, Rb), sites=dict(bottom=[(0, 0)]), extra=dict(L=2 * Rb, H=tb))]


def _arch(st, g):
    count = max(3, min(41, int(_opt(st, 'conci', 9))))
    Ri = st.radius or 3 * g.m
    if Ri < g.m:
        raise ValueError(f"Raggio dell'arco troppo piccolo (minimo {g.m:.0f} mm)")
    return count, Ri, Ri + st.length * g.m, math.pi / count


def _radial_contact(a0, a1, h):
    """Side planes of a sector in the XZ plane (arch): [(point, normal)] in 3D."""
    d0, d1 = (math.cos(a0), math.sin(a0)), (math.cos(a1), math.sin(a1))
    n0, n1 = (d0[1], -d0[0]), (-d1[1], d1[0])
    return [((-n0[0] * h, 0, -n0[1] * h), (n0[0], 0, n0[1])), ((-n1[0] * h, 0, -n1[1] * h), (n1[0], 0, n1[1]))]


def _radial_sites(contact, rmid, a0, a1, g, Dm):
    out = []
    for (p, n), a in zip(contact, (a0, a1)):
        d = (math.cos(a), math.sin(a))
        for k in range(Dm):
            y = (k + .5) * g.m
            pt = (p[0] + d[0] * rmid, y, p[2] + d[1] * rmid)
            out.append((pt, (-n[0], 0, -n[2])))
    return out


def b_voussoir(st, g, i):
    count, Ri, Ro, dl = _arch(st, g)
    h, D = g.h, st.depth * g.m
    a0, a1 = math.pi / 2 - dl / 2, math.pi / 2 + dl / 2
    prof = sector_outline(Ri, Ro, a0, a1, gap=g.j)
    solid = extrude(prof, (0, D - h, 0), (0, -1, 0), (1, 0, 0), D - g.j)
    contact = _radial_contact(a0, a1, h) + [((0, D - h, 0), (0, 1, 0))]
    chord = 2 * Ri * math.sin(dl / 2) - g.j
    return [Blank(solid, contact, name="Cuneo d'arco", height=Ro - Ri, depth_limit=_depth_limit(chord, D - g.j, Ro - Ri),
                  sites=dict(radial=_radial_sites(contact[:2], (Ri + Ro) / 2, a0, a1, g, st.depth)),
                  print_rot=[('x', -90)], extra=dict(count=count, Ri=Ri, Ro=Ro, dl=dl, D=D))]


def b_keystone(st, g, i):
    count, Ri, Ro, dl = _arch(st, g)
    h, D = g.h, st.depth * g.m
    a0, a1 = math.pi / 2 - dl / 2, math.pi / 2 + dl / 2
    ztop = Ro + .3 * (Ro - Ri)

    def side(a, sgn, r=None, z=None):
        d = (math.cos(a), math.sin(a))
        nrm = (-d[1], d[0])
        off = (nrm[0] * h * sgn, nrm[1] * h * sgn)
        if z is not None:
            t = (z - off[1]) / d[1]
        else:
            t = math.sqrt(max(0., r * r - h * h))
        return (off[0] + d[0] * t, off[1] + d[1] * t)
    pts = [side(a0, 1, r=Ri), side(a0, 1, z=ztop), side(a1, -1, z=ztop), side(a1, -1, r=Ri)]
    prof = soft_outline(pts, [0, .3, .3, 0], {3: ((0., 0.), False)})
    proud = .08 * g.m
    solid = extrude(prof, (0, D - h, 0), (0, -1, 0), (1, 0, 0), D - g.j + proud)
    contact = _radial_contact(a0, a1, h) + [((0, D - h, 0), (0, 1, 0))]
    chord = 2 * Ri * math.sin(dl / 2) - g.j
    return [Blank(solid, contact, name='Chiave di volta', height=ztop - Ri, depth_limit=_depth_limit(chord, D - g.j),
                  sites=dict(radial=_radial_sites(contact[:2], (Ri + Ro) / 2, a0, a1, g, st.depth)),
                  print_rot=[('x', -90)], extra=dict(count=count, Ri=Ri, Ro=Ro, dl=dl, D=D))]


def b_merlon(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    W = L - g.j
    top = str(_opt(st, 'cima', 'smussata'))
    if top == 'ghibellina':
        nd = min(.3 * H, .45 * W)
        pts = [(h, 0), (L - h, 0), (L - h, H), (L / 2, H - nd), (h, H)]
        radii = [0, 0, .25, .4, .25]
    elif top == 'guelfa':
        pts = [(h, 0), (L - h, 0), (L - h, H), (h, H)]
        radii = 0
    else:
        cb = min(.25 * W, .3 * H)
        pts = [(h, 0), (L - h, 0), (L - h, H - cb), (L - h - cb, H), (h + cb, H), (h, H - cb)]
        radii = 0
    solid = _section_y(pts, h, D - h, radii)
    tools = []
    if top == 'smussata':
        cb2 = min(.3 * (D - g.j), .22 * H)
        for y, ny in ((h, -1), (D - h, 1)):
            nrm = V(0, ny, 1).normalized()
            tools.append(halfspace(V(0, y - ny * cb2, H), nrm, 4 * (L + D + H)))
    if _opt(st, 'feritoia', True) and W >= 7 and H >= 10:
        ws = max(1., .12 * W)
        wb = min(ws + 2 * .4 * (D - g.j), .55 * W)
        z0, z1 = .3 * H, .72 * H
        plan = [(L / 2 - ws / 2, h - 1), (L / 2 + ws / 2, h - 1), (L / 2 + wb / 2, D - h + 1), (L / 2 - wb / 2, D - h + 1)]
        tools.append(_plan_prism(plan, z0, z1 - z0))
    if tools:
        solid = S._one(solid.cut(*tools).clean())
    return [Blank(solid, [((0, 0, 0), (0, 0, -1))], name='Merlo', height=H, depth_limit=_depth_limit(D - g.j, W),
                  sites=dict(bottom=g.cells(st.length, st.depth)), extra=dict(L=L, D=D, H=H))]


def _plan_prism(pts, z0, h):
    return extrude(S.Profile2D('polygon', [tuple(map(float, p)) for p in pts]), (0, 0, z0), (0, 0, 1), (1, 0, 0), h)


def b_coping(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    o = max(.6, float(_opt(st, 'sporto', 1.4)))
    te = .6 * H
    rd = min(.3 * o, .3 * te, .6)
    yg1, yg2 = -o + o * .45, D + o - o * .45
    pts = [(-o, 0), (yg1 - rd, 0), (yg1 + rd, 0), (yg2 - rd, 0), (yg2 + rd, 0), (D + o, 0), (D + o, te), (D / 2, H), (-o, te)]
    arcs = {1: ((yg1, 0), False), 3: ((yg2, 0), False)}
    solid = _section_x(pts, h, L - h, [0, 0, 0, 0, 0, 0, .3, 0, .3], arcs)
    contact = _box_contact(g, L, D, H, top=False)
    return [Blank(solid, contact, name='Copertina', height=H, depth_limit=_depth_limit(te, L - g.j) * .8,
                  sites=dict(bottom=g.cells(st.length, st.depth)), print_rot=[('y', -90)], extra=dict(L=L, D=D, H=H))]


def b_corbel(st, g, i):
    m, h = g.m, g.h
    L, D = st.length * m, st.depth * m
    H = max(2, st.height) * g.c
    P = max(.5, float(_opt(st, 'sporto', 1.))) * m
    t = H / 3
    pts = [(D - h, 0), (D - h, H), (-P, H), (-P, 2 * t), (-2 * P / 3, 2 * t), (-2 * P / 3, t), (-P / 3, t), (-P / 3, 0)]
    rq = .9 * min(t, P / 3)
    radii = [0, 0, .3, rq, .25, rq, .25, rq]
    solid = _section_x(pts, h, L - h, radii)
    contact = [((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1)), ((h, 0, 0), (-1, 0, 0))]
    cells = g.cells(st.length, st.depth)
    return [Blank(solid, contact, name='Mensola', height=H, depth_limit=_depth_limit(L - g.j, t),
                  sites=dict(top=cells, bottom=cells), print_rot=[('y', -90)], extra=dict(L=L, D=D, H=H))]


def b_arrow_slit(st, g, i):
    m, h = g.m, g.h
    Lm = max(2, st.length + (st.length % 2))
    Hc = max(2, st.height)
    L, D, H = Lm * m, st.depth * m, Hc * g.c
    half = Lm // 2
    xc = L / 2
    ws = max(.9, .14 * m)
    room = half * m - m / 2 - g.site_r() - .3 if half == 1 else (half - 1) * m - g.site_r()
    wb = max(ws, min(ws + 2 * .45 * (D - g.j), 2 * room))
    z0, z1 = .55 * g.c, H - .55 * g.c
    cut = [_plan_prism([(xc - ws / 2, h - 1), (xc + ws / 2, h - 1), (xc + wb / 2, D - h + 1), (xc - wb / 2, D - h + 1)], z0, z1 - z0)]
    cross = _opt(st, 'croce', False)
    oculi = _opt(st, 'oculi', True)
    ro = ws * 1.15
    if cross:
        a = min(.75 * m * half - ro, max(ws * 2, room + wb / 2 - ro))
        za = z0 + .62 * (z1 - z0)
        cut.append(_plan_prism([(xc - a, h - 1), (xc + a, h - 1), (xc + a, D - h + 1), (xc - a, D - h + 1)], za - ws / 2, ws))
        if oculi:
            for x in (xc - a, xc + a):
                cut.append(cq.Solid.makeCylinder(ro, D + 2, V(x, h - 1, za), V(0, 1, 0)))
    if oculi:
        cut.append(cq.Solid.makeCylinder(ro, D + 2, V(xc, h - 1, z0 + ro * .6), V(0, 1, 0)))
    out = []
    for k, (x0, x1, nm) in enumerate(((h, xc - h, 'Feritoia sinistra'), (xc + h, L - h, 'Feritoia destra'))):
        solid = _plan([(x0, h), (x1, h), (x1, D - h), (x0, D - h)], H)
        solid = S._one(solid.cut(*cut).clean())
        contact = [((x0, 0, 0), (-1, 0, 0)), ((x1, 0, 0), (1, 0, 0)), ((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))]
        cells = g.cells(half, st.depth, x0=k * xc)
        out.append(Blank(solid, contact, name=nm, height=H, depth_limit=_depth_limit(D - g.j, half * m - g.j - wb / 2),
                         sites=dict(top=cells, bottom=cells), extra=dict(L=L, D=D, H=H, pair=k)))
    return out


def b_window_sill(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    o = max(.8, float(_opt(st, 'sporto', 1.8)))
    s_, zu = .15 * H, .45 * H
    yg = -o + .45 * o
    rd = min(.28 * o, .5, .25 * zu)
    pts = [(h, 0), (D - h, 0), (D - h, H), (-o, H - s_), (-o, zu), (yg - rd, zu), (yg + rd, zu), (h, zu)]
    solid = _section_x(pts, h, L - h, [0, 0, 0, .35, .3, 0, 0, .2], {5: ((yg, zu), False)})
    contact = _box_contact(g, L, D, H, top=False)
    return [Blank(solid, contact, name='Davanzale', height=H, depth_limit=_depth_limit(zu, L - g.j),
                  sites=dict(bottom=g.cells(st.length, st.depth)), print_rot=[('y', -90)], extra=dict(L=L, D=D, H=H))]


def b_lintel(st, g, i):
    m, h = g.m, g.h
    Lm = max(2, st.length)
    L, D, H = Lm * m, st.depth * m, max(1, st.height) * g.c
    arch = _opt(st, 'arco', True) and Lm >= 3
    if arch:
        C = L - 2 * m
        f = min(.4 * H, .22 * C)
        R = (C * C / 4 + f * f) / (2 * f)
        pts = [(h, 0), (m, 0), (L - m, 0), (L - h, 0), (L - h, H), (h, H)]
        solid = _section_y(pts, h, D - h, 0, {1: ((L / 2, f - R), False)})
        bottom = g.cells(1, st.depth) + g.cells(1, st.depth, x0=L - m)
    else:
        solid = _section_y([(h, 0), (L - h, 0), (L - h, H), (h, H)], h, D - h)
        bottom = g.cells(Lm, st.depth)
    contact = _box_contact(g, L, D, H) + [((0, D - h, 0), (0, 1, 0))]
    return [Blank(solid, contact, name='Architrave', height=H, depth_limit=_depth_limit(D - g.j, H * .6),
                  sites=dict(top=g.cells(Lm, st.depth), bottom=bottom), print_rot=[('x', -90)],
                  extra=dict(L=L, D=D, H=H))]


def b_plinth(st, g, i):
    m, h = g.m, g.h
    L, D = st.length * m, st.depth * m
    H = max(1, st.height) * g.c
    B = H * math.tan(math.radians(max(3., min(35., float(_opt(st, 'pendenza', 14))))))
    pts = [(h - B, 0), (D - h, 0), (D - h, H), (h, H)]
    arcs, radii = {}, 0
    if _opt(st, 'toro', False):
        rt = min(.14 * H, .9)
        zt = H - 2 * rt
        yb = h - B * zt / H
        pts = [(h - B, 0), (D - h, 0), (D - h, H), (h, H), (h, H - 2 * rt), (yb, zt)]
        arcs = {3: ((h, H - rt), True)}
        radii = [0, 0, 0, 0, .15, 0]
        if abs(yb - h) < 1e-6:
            pts.pop()
    solid = _section_x(pts, h, L - h, radii, arcs)
    contact = _box_contact(g, L, D, H)
    cells = g.cells(st.length, st.depth)
    return [Blank(solid, contact, name='Zoccolo a scarpa', height=H, depth_limit=_depth_limit(D - g.j, H),
                  sites=dict(top=cells, bottom=cells, tongue=(h, L - h, D / 2, D - g.j)), print_rot=[('y', -90)],
                  extra=dict(L=L, D=D, H=H))]


def b_string_course(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    rt = min(.28 * H, .2 * D, 2.5)
    zc = H / 2
    pts = [(h, 0), (D - h, 0), (D - h, H), (h, H), (h, zc + rt), (h, zc - rt)]
    solid = _section_x(pts, h, L - h, [0, 0, 0, 0, .15, .15], {4: ((h, zc), True)})
    contact = _box_contact(g, L, D, H)
    cells = g.cells(st.length, st.depth)
    return [Blank(solid, contact, name='Cordolo', height=H, depth_limit=_depth_limit(D - g.j, H),
                  sites=dict(top=cells, bottom=cells, tongue=(h, L - h, D / 2, D - g.j)), print_rot=[('y', -90)],
                  extra=dict(L=L, D=D, H=H))]


def _inside_poly(p, poly):
    x, y = p
    ins = False
    n = len(poly)
    for k in range(n):
        (x1, y1), (x2, y2) = poly[k], poly[(k + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            ins = not ins
    return ins


def _seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    t = max(0., min(1., ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / max(1e-12, ax * ax + ay * ay)))
    return math.hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def _sites_in(poly, g, r):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    m = g.m
    out = []
    for i in range(math.floor(min(xs) / m), math.ceil(max(xs) / m)):
        for k in range(math.floor(min(ys) / m), math.ceil(max(ys) / m)):
            c = ((i + .5) * m, (k + .5) * m)
            if _inside_poly(c, poly) and min(_seg_dist(c, poly[q], poly[(q + 1) % len(poly)]) for q in range(len(poly))) >= r:
                out.append(c)
    return out


def b_rubble(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    r = stone_rng('rubble', st.masonry.seed, i, st.length, st.depth)
    n = r.choice((6, 7, 7, 8))
    cx, cy = L / 2, D / 2
    ax, ay = L / 2 - h, D / 2 - h
    rough = .1 + .2 * st.masonry.roughness
    pts = []
    base = r.uniform(0, 2 * math.pi)
    for k in range(n):
        a = base + 2 * math.pi * (k + r.uniform(-.25, .25)) / n
        c, s = math.cos(a), math.sin(a)
        sq = (abs(c) ** 4 + abs(s) ** 4) ** -.25        # squircle: blocky stones
        f = sq * (1 - rough * r.uniform(0, 1))
        pts.append((cx + ax * c * f, cy + ay * s * f))
    pts = [(min(L - h, max(h, x)), min(D - h, max(h, y))) for x, y in pts]
    if S.polygon_area(pts) < 0:
        pts = pts[::-1]
    rr = [min(L, D) * r.uniform(.12, .25) for _ in pts]
    solid = _plan(pts, H, rr)
    sites = _sites_in(pts, g, g.site_r()) or [(cx, cy)]
    return [Blank(solid, [((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))], name='Pietra di campo', height=H,
                  depth_limit=_depth_limit(D - g.j, H), sites=dict(top=sites, bottom=sites), extra=dict(L=L, D=D, H=H))]


def b_rusticated(st, g, i):
    blank = _box(g, st.length, st.depth, st.height, 'Bugnato')
    if str(_opt(st, 'bugna', 'cuscino')) != 'diamante':
        return [blank]
    L, D, H, h = blank.extra['L'], blank.extra['D'], blank.extra['H'], g.h
    p = min(.22 * min(L - g.j, H), .3 * (D - g.j), 2.5)
    mg = max(.5, .08 * min(L, H))
    slab = _plan_prism([(h - 1, h - 1), (L - h + 1, h - 1), (L - h + 1, h + p), (h - 1, h + p)], -1, H + 2)
    solid = S._one(blank.solid.cut(slab).clean())
    x0, x1, z0, z1 = h + mg, L - h - mg, mg, H - mg
    y0, yt = h + p + .05, h
    w, hh = x1 - x0, z1 - z0
    if w >= hh:
        a, b = V(x0 + hh / 2, yt, (z0 + z1) / 2), V(x1 - hh / 2, yt, (z0 + z1) / 2)
    else:
        a, b = V((x0 + x1) / 2, yt, z0 + w / 2), V((x0 + x1) / 2, yt, z1 - w / 2)
    c = [V(x0, y0, z0), V(x1, y0, z0), V(x1, y0, z1), V(x0, y0, z1)]
    poly = cq.Wire.makePolygon
    faces = [cq.Face.makeFromWires(poly(c, close=True))]
    if (a - b).Length < 1e-6:
        for k in range(4):
            faces.append(cq.Face.makeFromWires(poly([c[k], c[(k + 1) % 4], a], close=True)))
    elif w >= hh:
        faces += [cq.Face.makeFromWires(poly([c[0], c[1], b, a], close=True)),
                  cq.Face.makeFromWires(poly([c[1], c[2], b], close=True)),
                  cq.Face.makeFromWires(poly([c[2], c[3], a, b], close=True)),
                  cq.Face.makeFromWires(poly([c[3], c[0], a], close=True))]
    else:
        faces += [cq.Face.makeFromWires(poly([c[0], c[1], a], close=True)),
                  cq.Face.makeFromWires(poly([c[1], c[2], b, a], close=True)),
                  cq.Face.makeFromWires(poly([c[2], c[3], b], close=True)),
                  cq.Face.makeFromWires(poly([c[3], c[0], a, b], close=True))]
    pyr = cq.Solid.makeSolid(cq.Shell.makeShell(faces)).fix()
    if pyr.Volume() < 0:
        pyr = cq.Solid(pyr.wrapped.Reversed())
    pyr = S._one(pyr.fuse(_plan_prism([(x0, y0 - .1), (x1, y0 - .1), (x1, y0 + .2), (x0, y0 + .2)], z0, hh)).clean())
    blank.solid = S._one(solid.fuse(pyr).clean())
    blank._faces = None
    blank.extra['diamante'] = True
    return [blank]


def b_cobble(st, g, i):
    m, h = g.m, g.h
    L, D, H = st.length * m, st.depth * m, st.height * g.c
    t = min(.12 * H, .12 * min(L, D))
    r = min(.08 * min(L, D), .8)
    top = rounded_rect(h, h, L - h, D - h, r)
    bot = rounded_rect(h + t, h + t, L - h - t, D - h - t, r)
    wires = [bot.wire(cq.Plane(origin=(0, 0, 0))), top.wire(cq.Plane(origin=(0, 0, H)))]
    solid = cq.Solid.makeLoft(wires, ruled=True)
    return [Blank(solid, [((0, 0, 0), (0, 0, -1))], front=(0, 0, 1), name='Sampietrino', height=H,
                  depth_limit=_depth_limit(L - g.j, D - g.j, H), sites=dict(bottom=g.cells(st.length, st.depth)),
                  extra=dict(L=L, D=D, H=H))]


def b_floor_tile(st, g, i):
    m, h = g.m, g.h
    L, D = st.length * m, st.depth * m
    T = max(1.2, min(float(_opt(st, 'spessore', 3.)), 12.))
    solid = _plan([(h, h), (L - h, h), (L - h, D - h), (h, D - h)], T)
    contact = [((h, 0, 0), (-1, 0, 0)), ((L - h, 0, 0), (1, 0, 0)), ((0, h, 0), (0, -1, 0)),
               ((0, D - h, 0), (0, 1, 0)), ((0, 0, 0), (0, 0, -1))]
    return [Blank(solid, contact, front=(0, 0, 1), name='Lastra', height=T, depth_limit=max(.3, min(1., .3 * T)),
                  sites=dict(bottom=g.cells(st.length, st.depth) if T >= 2.6 else []), extra=dict(L=L, D=D, H=T))]


def b_stair_step(st, g, i):
    m, h = g.m, g.h
    L, Dm = st.length * m, max(2, st.depth)
    D, H = Dm * m, st.height * g.c
    nose = min(.1 * m, .9)
    tn = min(.35 * H, 2.2)
    pts = [(h, 0), (D - h, 0), (D - h, H), (h - nose, H), (h - nose, H - tn), (h, H - tn)]
    solid = _section_x(pts, h, L - h, [0, 0, 0, tn * .45, tn * .45, .2])
    contact = [((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1)), ((h, 0, 0), (-1, 0, 0))]
    return [Blank(solid, contact, name='Gradino', height=H, depth_limit=_depth_limit(H, L - g.j),
                  sites=dict(bottom=g.cells(st.length, Dm), top=g.cells(st.length, Dm - 1, 0, m)),
                  print_rot=[('y', -90)], extra=dict(L=L, D=D, H=H))]


# -- custom outline ------------------------------------------------------------
def _segments_cross(p1, p2, p3, p4):
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)
    o1, o2, o3, o4 = orient(p1, p2, p3), orient(p1, p2, p4), orient(p3, p4, p1), orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return False


def validate_outline(points, min_wall=MIN_WALL):
    """Clean, orient (CCW) and check a plan outline; raises ValueError in Italian."""
    pts = []
    for x, y in points:
        p = (float(x), float(y))
        if not pts or math.dist(p, pts[-1]) > .05:
            pts.append(p)
    if len(pts) > 2 and math.dist(pts[0], pts[-1]) <= .05:
        pts.pop()
    if len(pts) < 3:
        raise ValueError('Contorno: servono almeno 3 punti distinti')
    n = len(pts)
    for a in range(n):
        for b in range(a + 1, n):
            if b == a + 1 or (a == 0 and b == n - 1):
                continue
            if _segments_cross(pts[a], pts[(a + 1) % n], pts[b], pts[(b + 1) % n]):
                raise ValueError('Contorno: i lati si incrociano (il poligono deve essere semplice)')
    area = S.polygon_area(pts)
    if abs(area) < 2:
        raise ValueError('Contorno: area troppo piccola o punti allineati')
    if area < 0:
        pts = pts[::-1]
    for k in range(n):
        for q in range(n):
            if q in (k, (k - 1) % n):
                continue
            d = _seg_dist(pts[k], pts[q], pts[(q + 1) % n])
            if d < min_wall:
                raise ValueError(f'Contorno: parete troppo sottile ({d:.2f} mm, minimo {min_wall:.1f} mm)')
    return pts


def _inset(pts, d):
    """Miter offset of a CCW polygon by d inward."""
    if d <= 0:
        return list(pts)
    n = len(pts)
    lines = []
    for k in range(n):
        a, b = pts[k], pts[(k + 1) % n]
        L = math.dist(a, b)
        t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nl = (-t[1], t[0])
        lines.append(((a[0] + nl[0] * d, a[1] + nl[1] * d), t))
    out = []
    for k in range(n):
        (p, t), (q, u) = lines[k - 1], lines[k]
        den = t[0] * u[1] - t[1] * u[0]
        if abs(den) < 1e-9:
            out.append(q)
            continue
        s = ((q[0] - p[0]) * u[1] - (q[1] - p[1]) * u[0]) / den
        out.append((p[0] + t[0] * s, p[1] + t[1] * s))
    return out


def b_custom(st, g, i):
    if not st.outline:
        raise ValueError('Pietra su misura: disegna il contorno (almeno 3 punti in mm)')
    pts = validate_outline(st.outline)
    pts = validate_outline(_inset(pts, g.h), MIN_WALL * .8) if g.h > 0 else pts
    H = st.height * g.c
    solid = _plan(pts, H, st.outline_radius)
    contact = [((0, 0, 0), (0, 0, -1)), ((0, 0, H), (0, 0, 1))]
    m = g.m
    for k in range(len(pts)):
        a, b = pts[k], pts[(k + 1) % len(pts)]
        if abs(a[0] - b[0]) < 1e-6:
            x = a[0]
            on_grid = any(abs(((x + s) / m) - round((x + s) / m)) < 1e-6 for s in (g.h, -g.h))
            if on_grid:
                contact.append(((x, 0, 0), (1 if b[1] < a[1] else -1, 0, 0)))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    sites = _sites_in(pts, g, g.site_r() + st.outline_radius * .3)
    return [Blank(solid, contact, name='Pietra su misura', height=H,
                  depth_limit=_depth_limit(max(xs) - min(xs), max(ys) - min(ys), H),
                  sites=dict(top=sites, bottom=sites), extra=dict(L=max(xs) - min(xs) + g.j, D=max(ys) - min(ys) + g.j, H=H))]


BUILDERS = {
    'ashlar': b_ashlar, 'half': b_half, 'quarter': b_quarter, 'header': b_header,
    'corner_block': b_corner_block, 'bullnose': b_bullnose, 'quoin': b_quoin, 'curved': b_curved,
    'column_drum': b_column_drum, 'tower_cap': b_tower_cap, 'voussoir': b_voussoir, 'keystone': b_keystone,
    'merlon': b_merlon, 'coping': b_coping, 'corbel': b_corbel, 'arrow_slit': b_arrow_slit,
    'window_sill': b_window_sill, 'lintel': b_lintel, 'plinth': b_plinth, 'string_course': b_string_course,
    'rubble': b_rubble, 'rusticated': b_rusticated, 'cobble': b_cobble, 'floor_tile': b_floor_tile,
    'stair_step': b_stair_step, 'custom': b_custom,
}


# ---------------------------------------------------------------------------
# interlock
# ---------------------------------------------------------------------------
def _stud(g, x, y, z):
    d, hgt = g.stud_d, g.stud_h
    ch = min(.3, hgt * .3)
    prof = soft_outline([(0, -.3), (d / 2, -.3), (d / 2, hgt - ch), (d / 2 - ch, hgt), (0, hgt)])
    return revolve_z(prof).translate(V(x, y, z))


def _recess(g, x, y):
    d, dep = g.rec_d, g.stud_h + g.cl
    ch = .3
    prof = soft_outline([(0, -1), (d / 2 + ch + 1, -1), (d / 2 + ch, 0), (d / 2, ch), (d / 2, dep), (0, dep)])
    return revolve_z(prof).translate(V(x, y, 0))


def _pin_hole(g, p, axis, depth):
    ax = V(*axis).normalized()
    p = V(*p)
    hole = cq.Solid.makeCylinder(g.pin_d / 2, depth + .5, p - ax * .5, ax)
    mouth = cq.Solid.makeCone(g.pin_d / 2 + .35, g.pin_d / 2, .35, p - ax * .001, ax)
    return hole.fuse(mouth).clean()


def _tongue_prisms(g, blank, x0, x1, yc, width):
    wt = min(6., max(1.4, .36 * width))
    ht = min(1.6, max(.7, .18 * g.c))
    H = blank.height
    dr = .25 * ht
    prof_t = [(yc - wt / 2, H - .3), (yc + wt / 2, H - .3), (yc + wt / 2, H), (yc + wt / 2 - dr, H + ht), (yc - wt / 2 + dr, H + ht), (yc - wt / 2, H)]
    tongue = extrude(S.Profile2D('polygon', prof_t), (x0 + .4, 0, 0), (1, 0, 0), (0, 1, 0), x1 - x0 - .8)
    wg, hg = wt + 2 * g.cl, ht + g.cl
    prof_g = [(yc - wg / 2, -1), (yc + wg / 2, -1), (yc + wg / 2, 0), (yc + wg / 2 - dr, hg), (yc - wg / 2 + dr, hg), (yc - wg / 2, 0)]
    groove = extrude(S.Profile2D('polygon', prof_g), (x0 - 1, 0, 0), (1, 0, 0), (0, 1, 0), x1 - x0 + 2)
    return tongue, groove


def _tongue_arc(g, blank, r, a0, a1, width):
    wt = min(6., max(1.4, .36 * width))
    ht = min(1.6, max(.7, .18 * g.c))
    H = blank.height
    da = .4 / r
    tongue = extrude(sector_outline(r - wt / 2, r + wt / 2, a0 + da, a1 - da), (0, 0, H - .3), (0, 0, 1), (1, 0, 0), ht + .3)
    wg = wt + 2 * g.cl
    groove = extrude(sector_outline(r - wg / 2, r + wg / 2, a0 - .2, a1 + .2), (0, 0, -1), (0, 0, 1), (1, 0, 0), ht + g.cl + 1)
    return tongue, groove


def _radial_depth(blank):
    return max(1.5, min(4., .3 * (blank.extra.get('Ro', 10) - blank.extra.get('Ri', 0))))


def interlock(body, blank, g, mode, notes):
    s = blank.sites
    H = blank.height
    if mode == 'none':
        return
    if mode == 'tongue' and not (s.get('tongue') or s.get('tongue_arc')):
        if s.get('top') or s.get('bottom') or s.get('radial'):
            notes.append(f'{blank.name}: incastro maschio-femmina non disponibile per questa forma, uso i perni')
        mode = 'pins'
    if mode == 'tongue':
        if s.get('tongue'):
            x0, x1, yc, w = s['tongue']
            t, gr = _tongue_prisms(g, blank, x0, x1, yc, w)
        else:
            r, a0, a1, w = s['tongue_arc']
            t, gr = _tongue_arc(g, blank, r, a0, a1, w)
        if s.get('top') is not None:
            body.solid('add', t, 'linguetta')
        body.solid('cut', gr, 'scanalatura')
    elif mode == 'studs':
        for x, y in s.get('top', []):
            body.solid('add', _stud(g, x, y, H), 'bottoncino')
        for x, y in s.get('bottom', []):
            body.solid('cut', _recess(g, x, y), 'sede bottoncino')
    if mode == 'pins' or (mode == 'studs' and s.get('radial')):
        dp = g.pin_depth(H)
        if mode == 'pins':
            for x, y in s.get('top', []):
                body.solid('cut', _pin_hole(g, (x, y, H), (0, 0, -1), dp), 'foro perno')
            for x, y in s.get('bottom', []):
                body.solid('cut', _pin_hole(g, (x, y, 0), (0, 0, 1), dp), 'foro perno')
        for p, ax in s.get('radial', []):
            body.solid('cut', _pin_hole(g, p, ax, _radial_depth(blank)), 'foro perno')


# ---------------------------------------------------------------------------
# assembly demos
# ---------------------------------------------------------------------------
def _xf(shape, rots=(), t=(0, 0, 0)):
    for axis, deg in rots:
        ax = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[axis]
        shape = shape.rotate((0, 0, 0), ax, deg)
    return shape.translate(V(*t))


def _demo(kind, stones, blanks, st, g, exploded):
    """[(shape index, rotations, translation)] for the assembly / exploded view."""
    nv = len(stones)
    gap = 1. if exploded else 0.
    out = []
    b0 = blanks[0]
    if kind == 'wall':
        L = b0.extra.get('L', st.length * g.m)
        H = b0.height
        step = max(1, round(L / g.m / 2)) * g.m
        for k in range(3):
            for q in range(3):
                idx = (q + 3 * k) % nv
                out.append((idx, [], ((q * L + (k % 2) * step), 0, k * (H + gap * .6 * H))))
    elif kind == 'ring':
        th = math.degrees(b0.extra['theta'])
        H = b0.height
        for k in range(3):
            for q in range(4):
                out.append(((q + 4 * k) % nv, [('z', (q + (k % 2) * .5) * th)], (0, 0, k * (H + gap * .6 * H))))
    elif kind == 'arch':
        count, dl = b0.extra['count'], math.degrees(b0.extra['dl'])
        for k in range(count):
            th = (k + .5) * dl
            t = (0, 0, 0)
            if exploded:
                a = math.radians(th)
                t = (math.cos(a) * 3, 0, math.sin(a) * 3)
            out.append((k % nv, [('y', 90 - th)], t))
    elif kind == 'stack':
        H = b0.height
        for k in range(min(4, max(2, nv))):
            out.append((k % nv, [('z', 37 * k)], (0, 0, k * (H + gap * .8 * H))))
    elif kind == 'pave':
        L, D = b0.extra['L'], b0.extra['D']
        for k in range(3):
            for q in range(3):
                out.append(((q + 3 * k) % nv, [], (q * L + (k % 2) * L / 2, k * D, gap * 2 * k)))
    elif kind == 'stair':
        H = b0.height
        for k in range(max(3, min(5, nv))):
            out.append((k % nv, [], (0, k * g.m, k * (H + gap * .8 * H))))
    elif kind == 'pair':
        H = b0.height
        per = len(blanks)
        for k in range(max(1, nv // per)):
            for q in range(per):
                dx = (-2 if q == 0 else 2) if exploded else 0
                out.append((k * per + q, [], (dx, 0, k * H)))
    else:  # row
        x = 0.
        for k in range(nv):
            bb = stones[k].BoundingBox()
            out.append((k, [], (x - bb.xmin, 0, 0)))
            x += bb.xlen + max(3., .5 * bb.xlen)
    return out


# ---------------------------------------------------------------------------
# build
# ---------------------------------------------------------------------------
def _modifiers(st, entry):
    if st.modifiers is not None:
        return list(st.modifiers)
    if entry.get('preset'):
        if st.shape == 'rusticated' and str(_opt(st, 'bugna', 'cuscino')) == 'diamante':
            return preset_modifiers('squadrato', st.masonry)[:1] + preset_modifiers('squadrato', st.masonry)[3:4]
        if st.shape == 'rusticated' and str(_opt(st, 'bugna', 'cuscino')) == 'rustico':
            return preset_modifiers('bugnato', st.masonry) + preset_modifiers('rustico', st.masonry)[1:3]
        return preset_modifiers(entry['preset'], st.masonry)
    return default_modifiers(st.masonry)


class _Collect:
    """Body-like collector for interlock tools, applied robustly one by one."""

    def __init__(self):
        self.ops = []

    def solid(self, op, shape, label=''):
        self.ops.append((op, shape, label))

    def apply(self, shape, name, notes):
        adds = [s for op, s, _ in self.ops if op == 'add']
        cuts = [s for op, s, _ in self.ops if op == 'cut']
        try:
            out = shape.fuse(*adds).clean() if adds else shape
            out = out.cut(*cuts).clean() if cuts else out
            return S._one(out)
        except Exception:
            pass
        for op, tool, label in self.ops:
            done = False
            for fuzzy in (None, 1e-4):
                try:
                    nxt = shape.fuse(tool, tol=fuzzy) if op == 'add' else shape.cut(tool, tol=fuzzy)
                    shape = S._one(nxt.clean())
                    done = True
                    break
                except Exception:
                    continue
            if not done:
                notes.append(f'{name}: «{label}» non applicabile su questa variante (saltato)')
        return shape


def variant_task(spec):
    """Worker / cache task: finished stones of variant ``i`` -> (parts, notes)."""
    from . import _model_from_payload
    st = _model_from_payload(spec['payload'])
    notes = []
    _, items = _stones_now(st, _BY_ID[st.shape], notes, [spec['i']])
    return [body.part() for _, body, _ in items], notes


def _variant_tasks(st):
    from ..shape_cache import command_payload
    payload = command_payload(st)
    return [('forma.cad.castle.bricks:variant_task', dict(payload=payload, i=i)) for i in range(st.variants)]


def _stones(st, entry, notes):
    """Build every variant: list of (blank, final shape, variant index).

    Variants are independent: they are built once (memory + disk cache) and in parallel
    on the CAD worker pool (``forma.cad.parallel``), bit-identical to a sequential build."""
    from .. import parallel
    g = Grid(st)
    out = []
    for i, (parts, nts) in enumerate(parallel.run(_variant_tasks(st), [f'Variante {i + 1}' for i in range(st.variants)])):
        notes.extend(nts or [])
        blanks = BUILDERS[st.shape](st, g, i)
        if len(blanks) != len(parts):
            raise ValueError('Pietre: varianti incoerenti tra cache e catalogo')
        for blank, part in zip(blanks, parts):
            body = Body(f"{blank.name} {i + 1}", stone_color(st.masonry.seed, i), role='castle_brick')
            body._shape = part['_shape']
            out.append((blank, body, i))
    return g, out


def _stones_now(st, entry, notes, variants=None):
    """Sequential build of the given variants (default: all)."""
    g = Grid(st)
    mods = _modifiers(st, entry)
    out = []
    for i in (range(st.variants) if variants is None else variants):
        blanks = BUILDERS[st.shape](st, g, i)
        for blank in blanks:
            shape, n = apply_modifiers(blank, mods, f'{st.masonry.seed}:{st.shape}', i)
            notes.extend(n)
            col = _Collect()
            interlock(col, blank, g, st.interlock, notes)
            shape = col.apply(shape, blank.name, notes)
            body = Body(f"{blank.name} {i + 1}", stone_color(st.masonry.seed, i), role='castle_brick')
            body.solid('add', shape, blank.name)
            out.append((blank, body, i))
    return g, out


def _notes(st, g, items, entry):
    b0 = items[0][0]
    out = [f"{entry['label']}: {st.variants} variant{'e' if st.variants == 1 else 'i'} "
           f"(griglia modulo {g.m:g} mm, corso {g.c:g} mm, fuga {g.j:g} mm: misura = n·modulo − fuga)."]
    if st.interlock == 'pins':
        n_pins = max(len(b.sites.get('top', [])) for b, _, _ in items) if items else 0
        if any(b.sites.get('radial') for b, _, _ in items):
            dp = _radial_depth(b0)
            out.append(f'Perni: spezzoni di filamento 1,75 mm lunghi {2 * dp - .4:.1f} mm nei giunti radiali (fori Ø{g.pin_d:.2f} mm).')
        elif n_pins:
            dp = g.pin_depth(b0.height)
            out.append(f'Perni: spezzoni di filamento 1,75 mm lunghi {2 * dp - .4:.1f} mm, {n_pins} per pietra '
                       f'(fori Ø{g.pin_d:.2f} mm profondi {dp:.1f} mm sopra e sotto). Se entrano duri, riduci il gioco.')
    elif st.interlock == 'studs':
        out.append(f'Bottoncini Ø{g.stud_d:.1f} mm alti {g.stud_h:.1f} mm; sedi sotto Ø{g.rec_d:.1f} mm '
                   f'(gioco {g.cl:.2f} mm): si impilano come mattoncini ma di lato sembrano pietra.')
    elif st.interlock == 'tongue':
        out.append(f'Incastro maschio-femmina lungo la pietra, gioco {g.cl:.2f} mm.')
    out.append('Stampa: ugello 0,4 mm, strato 0,12–0,16 mm, 3 perimetri, riempimento 15–25 %, senza supporti '
               '(nella disposizione «stampa» i pezzi sono già orientati). PLA opaco color sabbia o pittura a secco per l\'effetto pietra.')
    return out


def _set_parts(st):
    """'set_fiabesco': the whole reference kit in one command."""
    parts, notes = [], []
    subs = []
    for item in BRICK_SETS[0]['items']:
        sub = st.model_copy(update=dict(shape=item['shape'], length=item.get('length', st.length),
                                        height=item.get('height', st.height), radius=item.get('radius', st.radius),
                                        depth=item.get('depth', st.depth), layout='print', options=dict(st.options),
                                        modifiers=st.modifiers if st.modifiers is not None
                                        else preset_modifiers('fiabesco', st.masonry)))
        if item['shape'] in ('voussoir', 'keystone', 'merlon'):
            sub = sub.model_copy(update=dict(interlock='pins' if st.interlock != 'none' else 'none'))
        subs.append(sub)
    from .. import parallel
    parallel.run([t for sub in subs for t in _variant_tasks(sub)])  # every stone of the set at once (cached)
    for sub in subs:
        p, n = build_bricks(sub)
        parts += p
        notes += [x for x in n if not x.startswith('Stampa:') and 'griglia' not in x]
    notes.insert(0, f"Set «Castello fiabesco»: {len(parts)} pietre ({len(BRICK_SETS[0]['items'])} forme × {st.variants} varianti).")
    notes.append('Stampa: ugello 0,4 mm, strato 0,12–0,16 mm, 3 perimetri, riempimento 15–25 %, senza supporti. '
                 'PLA color arenaria (es. #d9c3a0) o pittura a secco per l\'effetto pietra.')
    if st.layout == 'print':
        print_layout(parts, gap=4.)
    else:
        x = 0.
        for p in parts:
            bb = p['_shape'].BoundingBox()
            p['_shape'] = p['_shape'].translate(V(x - bb.xmin, -bb.ymin, -bb.zmin))
            place(p)
            x += bb.xlen + 4
    return parts, notes


def build_bricks(settings: CastleBrickSettings):
    st = settings
    entry = _BY_ID.get(st.shape)
    if entry is None:
        raise ValueError(f'Forma di pietra sconosciuta: {st.shape}')
    if st.shape == 'set_fiabesco':
        return _set_parts(st)
    notes = []
    g, items = _stones(st, entry, notes)
    parts, shapes, blanks = [], [], []
    for blank, body, i in items:
        part = body.part()
        part.update(castle_brick=st.shape, castle_variant=i, castle_role=blank.name)
        parts.append(part)
        shapes.append(part['_shape'])
        blanks.append(blank)
    seen = []
    for n in notes:
        if n not in seen:
            seen.append(n)
    notes = _notes(st, g, items, entry) + seen
    if st.layout == 'print':
        for part, blank in zip(parts, blanks):
            part['_shape'] = _xf(part['_shape'], blank.print_rot)
        print_layout(parts, gap=max(3., .5 * g.m))
        return parts, notes
    if len(parts) == 1 or (entry['demo'] != 'pair' and st.variants == 1):
        for p in parts:
            place(p)
        if st.layout == 'exploded' and len(parts) == 2:
            for k, p in enumerate(parts):
                p['_shape'] = p['_shape'].translate(V(-2 if k == 0 else 2, 0, 0))
        return parts, notes
    plan = _demo(entry['demo'], shapes, blanks, st, g, st.layout == 'exploded')
    out = []
    for k, (idx, rots, t) in enumerate(plan):
        src = parts[idx]
        p = {**src}
        p['_shape'] = _xf(shapes[idx], rots, t)
        p['name'] = f"{src['name']} · posa {k + 1}"
        place(p)
        out.append(p)
    _fresh_ids(out)
    notes.append('Vista di montaggio: le varianti sono posate a corsi sfalsati per mostrare come legano.')
    return out, notes


def _fresh_ids(parts):
    """Demo copies need their own scene ids."""
    from ..model import create
    used = set()
    for p in parts:
        if p['id'] in used:
            p['id'] = create('track_part', {}, (0, 0, 0), p['name'])['id']
        used.add(p['id'])
