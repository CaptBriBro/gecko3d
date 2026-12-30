"""Calibration coupon ("Provino tolleranze") for the shared fits (forma.domain.fits).

One bar per connector type: the REAL female feature of the chosen kit (track joint of
the family, support tenon socket, axle bore, castle dovetail receiver, brick stud
recess, filament pin hole, LED / magnet seat…) repeated at a few clearances around
the current fit (default −0.1 … +0.1 mm), each cell engraved with its clearance in mm.
The male keys are printed next to the bars (they do not depend on the clearance).
The user prints it, tries the keys, and sets each fit to the engraved value that works.

Everything is a flat print on the bed (Z up), fits a ``bed`` × ``bed`` plate.
"""
from dataclasses import dataclass, replace
from typing import Callable

import cadquery as cq

from .track.builder import Body, EPS, rounded_rect, place
from .track.path import Frame
from ..domain.fits import Fits, FIT_INFO

COLOR, KEY_COLOR = '#d9a441', '#4f7fbf'
TITLE_W, LABEL_H, LABEL_D, GAP = 12., 3.2, .5, 4.
TITLES = dict(sliding='SC', press='PR', loose='RO', snap='CL', stacking='IM', seat='SE')


@dataclass
class Row:
    kind: str                                  # fit kind
    label: str                                 # Italian description (notes)
    cell: float                                # cell width along X
    depth: float                               # bar depth along Y
    height: float                              # bar thickness
    cut: Callable[[Body, float, float], None]  # (bar, cell centre x, clearance) -> female feature
    keys: Callable[[], list]                   # -> male key Bodies (built once)
    hint: str = ''


# ---------------------------------------------------------------------------
# engraved labels
# ---------------------------------------------------------------------------
_TEXT: dict = {}


def fmt(v: float) -> str:
    s = f'{v:.2f}'.rstrip('0').rstrip('.') if abs(v) >= 1 else f'{v:.2f}'
    return s.replace('0.', '.', 1) if s.lstrip('-').startswith('0.') else s


def _text(txt, size=LABEL_H):
    key = (txt, size)
    if key not in _TEXT:
        _TEXT[key] = cq.Workplane('XY').text(txt, size, LABEL_D + .2, kind='bold', halign='center', valign='center').val()
    return _TEXT[key]


def engrave(b: Body, txt, x, y, top, size=LABEL_H):
    b.solid('cut', _text(txt, size).translate(cq.Vector(x, y, top - LABEL_D)), f'Scritta {txt}', check=False)


# ---------------------------------------------------------------------------
# row factories (female feature cut at (x, y = 0 front edge))
# ---------------------------------------------------------------------------
def _block(name, w, d, h, color=KEY_COLOR):
    b = Body(name, color, 'fit_coupon_key')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-w / 2, 0, w / 2, d, min(1.5, w / 6)), h, 'Base')
    return b


def row_joint(spec, kind, what):
    """Track end joint of a family: female sockets open on the bar front, one male key."""
    peg = spec.style == 'peg'
    if peg:
        spec = replace(spec, u=0., v0=0., pegs=((0., spec.neck / 2 + 1.),))
        h = spec.neck + 2.4
        cell, depth = spec.neck + 9, spec.reach + 4
    else:
        spec = replace(spec, u=0., v0=0.)
        h = spec.height + 1.6
        wide = max(spec.knob, spec.neck)
        cell, depth = wide + 7, spec.reach + 5
    from .track.joints import add_joint

    def frame(x, y, t):
        return Frame((x, y, 0.), t, (0., 0., 1.), (-t[1], t[0], 0.), 0.)

    def cut(b, x, c):
        add_joint(b, frame(x, 0., (0., 1., 0.)), spec, 'female', 1, c, 'Sede giunto')

    def keys():
        k = _block(f'Chiave {what}', cell - 2, 10., h if peg else spec.height)
        # end frame of the key: material along +Y (= -T), the male protrudes toward -Y
        add_joint(k, frame(0., 0., (0., -1., 0.)), spec, 'male', -1, 0., 'Maschio giunto')
        return [k]
    return Row(kind, what, cell, depth, h, cut, keys)


def row_square_tenon(t, th, r, what):
    """Support tenon (stacking): square sockets from below, key = block with the tenon on top."""
    h = th + 1.6
    cell, depth = t + 9, t + 7

    def cut(b, x, c):
        tc = t + 2 * c
        b.prism('cut', (x, depth / 2, -EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-tc / 2, -tc / 2, tc / 2, tc / 2, r + c), th + c + EPS, 'Sede tenone')

    def keys():
        k = _block(f'Chiave {what}', t + 6, t + 6, 3.)
        k.prism('add', (0, (t + 6) / 2, 3. - EPS), (0, 0, 1), (1, 0, 0), rounded_rect(-t / 2, -t / 2, t / 2, t / 2, r), th + EPS, 'Tenone')
        return [k]
    return Row('stacking', what, cell, depth, h, cut, keys)


def row_round(kind, d, what, key='pin', depth_hole=None, through=True, hint=''):
    """Round holes (pins, axles, dowels, LEDs, magnets): Ø d + 2 × clearance."""
    h = 4. if through else (depth_hole or 3.) + 1.2
    cell = d + 8
    depth = d + 8

    def cut(b, x, c):
        dd = d + 2 * c
        if through:
            b.zcyl('cut', x, depth / 2, -EPS, dd, h + 2 * EPS, 'Foro')
        else:
            b.zcyl('cut', x, depth / 2, h - (depth_hole + c), dd, depth_hole + c + EPS, 'Sede')

    def keys():
        if key is None:
            return []
        k = Body(f'Perno {what}', KEY_COLOR, 'fit_coupon_key')
        k.zcyl('add', 0, 0, 0, d + 6, 1.6, 'Flangia')
        k.zcyl('add', 0, 0, 1.6 - EPS, d, h + 4 + EPS, 'Perno')
        return [k]
    return Row(kind, what, cell, depth, h, cut, keys, hint)


def row_ball(d, what):
    """Ball-socket snap: spherical cups narrower than the ball at the mouth; key = ball on a neck."""
    h = d * .85 + 1.6
    cell, depth = d + 8, d + 8
    sink = .15 * d                    # cup centre below the top: the mouth is narrower than the ball

    def cut(b, x, c):
        b.sphere('cut', (x, depth / 2, h - sink), d + 2 * c, 'Coppa a scatto')

    def keys():
        k = _block(f'Sfera {what}', d + 6, d + 6, 2.)
        k.zcyl('add', 0, (d + 6) / 2, 2. - EPS, d * .52, d * .6 + EPS, 'Collo')
        k.sphere('add', (0, (d + 6) / 2, 2. + d * .6 + d / 2 - .3), d, 'Sfera')
        return [k]
    return Row('snap', what, cell, depth, h, cut, keys)


def row_castle_dovetail():
    """Castle dovetail (sliding): real receiver of the structures at default masonry, key = tenon."""
    from ..domain.castle import CastleStructureSettings
    from .castle.structures import Ctx
    ctx = Ctx(CastleStructureSettings(structure='wall', thickness=2, height=8))
    h = 8.
    cell, depth = ctx.df + 8, ctx.dd + 5

    def cut(b, x, c):
        ctx.c = c
        ctx.receiver(b, (x, 0.), (0., -1.), h, label='Sede coda di rondine')

    def keys():
        k = _block('Tenone coda di rondine', cell - 2, 8., h)
        ctx.tenon(k, (0., 0.), (0., -1.), h, 'Tenone')
        return [k]
    return Row('sliding', 'coda di rondine del castello', cell, depth, h, cut, keys)


def row_brick_stud():
    """Brick stud (stacking): recesses from below, key = brick plate with one stud."""
    from ..domain.castle import CastleBrickSettings
    from .castle import bricks as B
    g = B.Grid(CastleBrickSettings())
    h = g.stud_h + 1.8
    cell, depth = g.stud_d + 8, g.stud_d + 8

    def cut(b, x, c):
        g.cl, g.rec_d = c, g.stud_d + 2 * c
        b.solid('cut', B._recess(g, x, depth / 2), 'Sede bottoncino', check=False)

    def keys():
        k = _block('Bottoncino mattone', cell - 1, depth - 1, 2.)
        k.solid('add', B._stud(g, 0., (depth - 1) / 2, 2.), 'Bottoncino', check=False)
        return [k]
    return Row('stacking', 'bottoncino dei mattoni', cell, depth, h, cut, keys)


# ---------------------------------------------------------------------------
# kits
# ---------------------------------------------------------------------------
def _track_rows(fid):
    from .track import family
    fam = family(fid)
    rows = []
    spec = fam.joint_spec('auto')
    if not (spec.style == 'peg' and not spec.pegs):      # aquatic: bolted flanges, no printed joint
        rows.append(row_joint(spec, 'press' if spec.style == 'peg' else 'sliding', f'giunto {fam.label}'))
    sp = fam.support_spec()
    t = sp.tenon if sp.style != 'trestle' else min(sp.tenon, sp.column / 2 - 2)
    rows.append(row_square_tenon(t, sp.tenon_height, .8, f'tenone sostegni {fam.label}'))
    axles = dict(train=4., car=3., coaster=2.5, waterslide=3.)
    if fid in axles:
        rows.append(row_round('loose', axles[fid], f'asse / perno Ø{axles[fid]:g} ({fam.label})'))
    if fid == 'train':
        rows.append(row_round('press', 4., 'ruota sull’asse Ø4', key='pin'))
        rows.append(row_round('seat', 6., 'magnete 6×3 dei ganci', key=None, through=False, depth_hole=3.,
                              hint='prova con un magnete vero'))
    if fid == 'car':
        rows.append(row_round('press', 3., 'cerchio sull’assale Ø3'))
        rows.append(row_ball(5., 'gancio a sfera Ø5'))
    if fid == 'aquatic':
        rows.append(row_round('press', 5., 'spina in acciaio Ø5', key=None, through=False, depth_hole=6.,
                              hint='prova con la spina d’acciaio'))
        rows.append(row_ball(8., 'perno a scatto dei gradini'))
    return rows


def _castle_rows():
    return [row_castle_dovetail(), row_brick_stud(),
            row_round('press', 1.75, 'perno in filamento 1,75', key=None, hint='prova con uno spezzone di filamento'),
            row_round('loose', 3., 'perno di cerniera / porta Ø3'),
            row_round('seat', 5., 'LED Ø5', key=None, through=False, depth_hole=5., hint='prova con un LED vero')]


def _general_rows():
    return [row_castle_dovetail(), row_round('press', 3., 'perno Ø3'), row_round('loose', 4., 'asse Ø4'),
            row_ball(5., 'sfera Ø5'), row_square_tenon(7., 5., .8, 'tenone 7 mm'),
            row_round('seat', 6., 'magnete 6×3', key=None, through=False, depth_hole=3., hint='prova con un magnete vero')]


def kit_rows(s):
    rows = _track_rows(s.family) if s.kit == 'track' else _castle_rows() if s.kit == 'castle' else _general_rows()
    if s.connectors:
        rows = [r for r in rows if r.kind in s.connectors]
        if not rows:
            raise ValueError('Nessun connettore del kit corrisponde ai tipi scelti')
    return rows


# ---------------------------------------------------------------------------
# generator
# ---------------------------------------------------------------------------
def values_for(fits: Fits, kind, steps):
    lo, hi = FIT_INFO[kind]['range']
    base = fits.value(kind)
    return [round(min(hi, max(lo, base + d)), 3) for d in steps]


def bar(row: Row, values, title):
    n = len(values)
    L = TITLE_W + n * row.cell + 2
    depth = row.depth + LABEL_H + 3
    b = Body(f'Provino {row.label}', COLOR, 'fit_coupon')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(0, 0, L, depth, 1.5), row.height, 'Barra')
    engrave(b, title, TITLE_W / 2 + .5, depth / 2, row.height, 3.6)
    for i, v in enumerate(values):
        x = TITLE_W + (i + .5) * row.cell
        row.cut(b, x, v)
        engrave(b, fmt(v), x, depth - LABEL_H / 2 - 1.2, row.height, min(LABEL_H, row.cell / 3.2))
    return b


def generate_coupon(s):
    """-> (parts with live ``_shape``, notes)."""
    fits = s.fits or Fits()
    rows = kit_rows(s)
    parts, notes = [], []
    y, width = 0., 0.
    keys_after = []
    for row in rows:
        values = values_for(fits, row.kind, s.steps)
        b = bar(row, values, TITLES[row.kind]).part()
        bb = b['_shape'].BoundingBox()
        place(b, 0, y, 0)
        parts.append(b)
        x = bb.xlen + GAP
        h_row = bb.ylen
        for k in row.keys():
            kp = k.part()
            kb = kp['_shape'].BoundingBox()
            if x + kb.xlen > s.bed - 2:
                keys_after.append(kp)
                continue
            place(kp, x - kb.xmin, y - kb.ymin, -kb.zmin)
            parts.append(kp)
            x += kb.xlen + GAP
            h_row = max(h_row, kb.ylen)
        width = max(width, x - GAP)
        y += h_row + GAP
        info = FIT_INFO[row.kind]
        notes.append(f'{TITLES[row.kind]} = {info["label"]} — {row.label}: celle '
                     + ', '.join(f'{v:.2f}' for v in values) + ' mm' + (f' ({row.hint})' if row.hint else '') + '.')
    x = 0.
    for kp in keys_after:
        kb = kp['_shape'].BoundingBox()
        place(kp, x - kb.xmin, y - kb.ymin, -kb.zmin)
        parts.append(kp)
        x += kb.xlen + GAP
    if keys_after:
        y += max(kp['_shape'].BoundingBox().ylen for kp in keys_after) + GAP
    size = (max(width, x - GAP), y - GAP)
    if size[0] > s.bed or size[1] > s.bed:
        raise ValueError(f'Il provino ({size[0]:.0f}×{size[1]:.0f} mm) non entra nel piatto da {s.bed:g} mm: '
                         'scegli meno connettori o meno passi')
    head = (f'Provino tolleranze ({size[0]:.0f}×{size[1]:.0f} mm, piatto {s.bed:g} mm): ogni cella riporta il gioco per lato in mm. '
            'Stampalo con il materiale e l’ugello che userai, prova le chiavi in ogni cella e imposta in «Tolleranze» '
            'il valore della cella che entra come deve (scorre, si preme, gira o scatta).')
    return parts, [head] + notes
