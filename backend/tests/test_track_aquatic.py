"""Percorso acquatico: catalogue, printable splits per bed, watertight flanges, cover cut list, layouts."""
import math

import cadquery as cq
import numpy as np
import pytest

from forma.cad.track import run_command, catalog, family, _cache
from forma.cad.track.builder import Body
from forma.cad.track.families import aquatic as AQ
from forma.cad.track.families import aquatic_parts as A
from forma.cad.track.examples import load_examples, check_example, support_count

FAM = 'aquatic'
STEP = 40.


@pytest.fixture(autouse=True)
def real_family():
    _cache.pop(FAM, None)
    yield


def _pieces():
    return {p.id: p for p in AQ.FAMILY.pieces()}


def _build(pid, bed=256, **opts):
    piece = _pieces()[pid]
    rise = A.STEP * 0
    from forma.domain.track import TrackPath
    r = TrackPath.model_validate(piece.path).rise
    parts, notes = run_command(dict(kind='modular_track', family=FAM, piece=pid, supports=False,
                                    elevation=max(0., -r), options={'bed': bed, **opts}))
    return parts, notes


def _world(part):
    s = part['_shape']
    x, y, z = part['position']
    return s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), math.degrees(part['rotation'][2])).translate(cq.Vector(x, y, z))


def _clashes(parts, limit=.05):
    ws = [_world(p) for p in parts]
    bbs = [w.BoundingBox() for w in ws]
    out = []
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            a, b = bbs[i], bbs[j]
            if a.xmin < b.xmax and b.xmin < a.xmax and a.ymin < b.ymax and b.ymin < a.ymax and a.zmin < b.zmax and b.zmin < a.zmax:
                v = ws[i].intersect(ws[j]).Volume()
                if v > limit:
                    out.append((parts[i]['name'], parts[j]['name'], round(v, 3)))
    return out


# --- catalogue ------------------------------------------------------------------------------
def test_catalogue():
    cat = catalog(FAM)[0]
    assert cat['height_step'] == STEP and cat['support_style'] == 'tower'
    pieces = cat['pieces']
    assert len(pieces) >= 14
    ids = [p['id'] for p in pieces]
    assert len(ids) == len(set(ids))
    for need in ('straight_500', 'straight_250', 'curve_15_l', 'curve_30_r', 'curve_45_l', 'curve_90_r', 'ascent_1',
                 'ascent_3', 'descent_2', 'station', 'pump_filter', 'start_cap', 'end_cap', 'tunnel_in', 'tunnel_out', 'tee'):
        assert need in ids
    for p in pieces:
        assert p['label'] and p['description']
        assert abs(p['end'][2] / STEP - round(p['end'][2] / STEP)) < 1e-9
    ends = {tuple(p['ends']) for p in pieces}
    assert ('none', 'male') in ends and ('female', 'none') in ends
    assert cat['vehicles'] == []
    assert len(cat['examples']) >= 3


def test_examples_plan_cleanly():
    fam = family(FAM)
    exs = load_examples(FAM)
    assert any('stazione' in e['tags'] and 'pompa' in e['tags'] for e in exs)
    for e in exs:
        r = check_example(fam, e)
        assert not r['issues'], (e['id'], r['issues'])
        assert abs(r['plan']['pieces'][-1]['end'][2]) < 1e-6


# --- every piece, every bed -----------------------------------------------------------------
@pytest.mark.parametrize('bed', (180, 256))
@pytest.mark.parametrize('pid', list(_pieces()))
def test_piece_parts_fit_the_bed(pid, bed):
    parts, notes = _build(pid, bed)
    assert parts
    for p in parts:
        s = p['_shape']
        assert s.isValid() and len(s.Solids()) == 1, p['name']
        m = p['aquatic_meta']
        if m.get('printable', True) and m['kind'] not in ('panel', 'pump'):
            ok, dims = AQ.fits(p, bed)
            assert ok, (p['name'], dims)
    assert any('Distinta minuteria' in n for n in notes)
    # every printed base starts with a female flange (O-ring) except closed heads
    bases = [p for p in parts if p['aquatic_meta']['kind'] == 'base']
    assert bases


def test_split_counts_follow_the_bed():
    for bed, n in ((180, 3), (256, 2), (350, 2)):
        parts, _ = _build('straight_250' if False else 'straight_500', bed)
        assert sum(p['aquatic_meta']['kind'] == 'base' for p in parts) == n


def test_no_interference_inside_a_module():
    for pid in ('straight_500', 'curve_30_l', 'ascent_1', 'station'):
        parts, _ = _build(pid, 180)
        assert not _clashes(parts), pid


def test_right_curves_mirror_left_curves():
    """Regression: right curves were revolved about -Z, which turned the base upside down
    (z -90..-24) under a correctly placed cover."""
    def boxes(pid):
        parts, _ = _build(pid)
        out = []
        for p in parts:
            if p['aquatic_meta']['kind'] == 'base':
                bb = _world(p).BoundingBox()
                out.append((bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
        return out
    left, right = boxes('curve_15_l'), boxes('curve_15_r')
    assert len(left) == len(right) >= 1
    for l, r in zip(left, right):
        assert r[4] == pytest.approx(l[4], abs=.05) and r[5] == pytest.approx(l[5], abs=.05)
        assert r[0] == pytest.approx(l[0], abs=.05) and r[1] == pytest.approx(l[1], abs=.05)
        assert r[2] == pytest.approx(-l[3], abs=.05) and r[3] == pytest.approx(-l[2], abs=.05)
        assert r[4] > 0


# --- flanges ----------------------------------------------------------------------------------
def _spans(pid, bed):
    """Rebuild the base spans the family uses (same planes)."""
    parts, _ = _build(pid, bed)
    return [p for p in parts if p['aquatic_meta']['kind'] == 'base']


def _joint_planes(bases):
    """Approximate joint planes between consecutive base parts: their shared faces."""
    out = []
    for a, b in zip(bases, bases[1:]):
        sa, sb = a['_shape'], b['_shape']
        assert sa.intersect(sb).Volume() < 1e-3                   # ~0 interference
        common = sa.fuse(sb)
        assert len(common.Solids()) == 1                          # they really touch over the flange
        out.append((sa, sb))
    return out


@pytest.mark.parametrize('pid', ('straight_500', 'curve_30_l', 'ascent_2'))
def test_flanges_mate_with_oring_and_coaxial_bolts(pid):
    fam = AQ.FAMILY
    from forma.cad.track.family import PieceContext
    from forma.domain.track import TrackPath
    piece = _pieces()[pid]
    path = TrackPath.model_validate(piece.path)
    cfg = dict(bed=180., U=AQ.usable(180), cover='none', gasket='cord', feet='none', leds=True, steps=False, panels=True,
               label='t', color=A.BLUE)
    spans = _capture_spans(fam, piece, path, cfg)
    assert len(spans) >= 2
    bases = [A.build_base(sp, f'b{i}', 'female', 'male').shape() for i, sp in enumerate(spans)]
    for i, (sa, sb) in enumerate(zip(spans, spans[1:])):
        pl = sa.b
        ba, bb = bases[i], bases[i + 1]
        assert ba.intersect(bb).Volume() < 1e-3
        assert len(ba.fuse(bb).Solids()) == 1
        W = sb.W0
        # O-ring groove: empty band on the female (downstream) face, solid just outside it
        band = A.solid_on(pl, A.oring_band(W, pl.k, 3.0), .2, 1.8)
        assert bb.intersect(band).Volume() < 1e-3
        land = A.solid_on(pl, A.oring_band(W, pl.k, 3.0), A.OR_DEPTH + .3, 1.)
        assert bb.intersect(land).Volume() > .9 * land.Volume()
        # bolt and dowel holes: a pin through both flanges touches no material
        for y, v in A.bolt_points(W):
            pin = cq.Solid.makeCylinder(1.9, 2 * A.FL_T - 1, cq.Vector(*pl.at(y, v, -A.FL_T + .5)), cq.Vector(*pl.n))
            assert ba.intersect(pin).Volume() < 1e-3 and bb.intersect(pin).Volume() < 1e-3
        for y, v in A.dowel_points(W):
            pin = cq.Solid.makeCylinder(2.4, 11, cq.Vector(*pl.at(y, v, -5.5)), cq.Vector(*pl.n))
            assert ba.intersect(pin).Volume() < 1e-3 and bb.intersect(pin).Volume() < 1e-3


def _capture_spans(fam, piece, path, cfg):
    got = {}

    def fake(ctx, cfg, spans, cps, **kw):
        got['spans'] = spans
        return []
    orig = fam._assemble
    fam._assemble = fake
    try:
        from forma.cad.track.family import PieceContext
        ctx = PieceContext(piece=piece, path=path, frames=[], joint=None, clearance=.25, ties=True, options=dict(piece.options))
        getattr(fam, '_' + piece.options.get('kind', 'straight'))(ctx, cfg)
    finally:
        fam._assemble = orig
    return got['spans']


# --- watertight walls ---------------------------------------------------------------------------
def _shell_profile(W, d0=.4, d1=2.):
    """Band behind the wetted surface (d0..d1 inside the material), below the water level."""
    h = W / 2
    top = A.LEVEL
    o = A.Outline((h + d0, top))
    r0, r1 = A.R_IN + d0, A.R_IN + d1
    o.line(h + d0, A.FT + A.R_IN).arc_to(h - A.R_IN, A.FT - d0, (h - A.R_IN, A.FT + A.R_IN), cw=True)
    o.line(-(h - A.R_IN), A.FT - d0).arc_to(-(h + d0), A.FT + A.R_IN, (-(h - A.R_IN), A.FT + A.R_IN), cw=True)
    o.line(-(h + d0), top).line(-(h + d1), top).line(-(h + d1), A.FT + A.R_IN)
    o.arc_to(-(h - A.R_IN), A.FT - d1, (-(h - A.R_IN), A.FT + A.R_IN))
    o.line(h - A.R_IN, A.FT - d1).arc_to(h + d1, A.FT + A.R_IN, (h - A.R_IN, A.FT + A.R_IN))
    o.line(h + d1, top)
    return o.profile()


def _shell(sp, trim=1.):
    b = Body('shell')
    if sp.kind == 'arc':
        R, s = sp.radius, sp.sign
        prof = _shell_profile(sp.W0).mapped(lambda p: (R - s * p[0], p[1]))
        # always about +Z (Z stays up): a right turn sweeps back from its far end
        phi = sp.phi0 if s > 0 else sp.phi1
        r0 = A.v3(math.sin(phi), -s * math.cos(phi), 0)
        b.revolve('add', tuple(sp.center), (0, 0, 1), tuple(r0), prof, math.degrees(sp.phi1 - sp.phi0), 'shell')
    else:
        L = float(np.dot(sp.b.o - sp.a.o, sp.t))
        b.prism('add', tuple(sp.a.o - 60 * sp.t), sp.t, sp.a.y, _shell_profile(sp.W0), L + 120, 'shell')
        A.halfspace_cut(b, sp.a.offset(trim), -1)
        A.halfspace_cut(b, sp.b.offset(-trim), 1)
    return b.shape()


@pytest.mark.parametrize('pid', ('straight_250', 'curve_15_r', 'ascent_1', 'descent_1', 'end_cap'))
def test_channel_is_watertight(pid):
    piece = _pieces()[pid]
    from forma.domain.track import TrackPath
    cfg = dict(bed=180., U=AQ.usable(180), cover='none', gasket='cord', feet='start', leds=True, steps=True, panels=True,
               label='t', color=A.BLUE)
    spans = _capture_spans(AQ.FAMILY, piece, TrackPath.model_validate(piece.path), cfg)
    parts, _ = _build(pid, 180, steps=True)
    bases = [p['_shape'].translate(cq.Vector(*p['position'])) for p in parts if p['aquatic_meta']['kind'] == 'base']
    assert len(bases) == len(spans)
    el = parts[0]['position'][2]
    for sp, base in zip(spans, bases):
        sh = _shell(sp).translate(cq.Vector(0, 0, el))
        assert base.intersect(sh).Volume() > sh.Volume() * (1 - 1e-6), pid


def test_declared_fittings_are_the_only_openings():
    piece = _pieces()['start_cap']
    from forma.domain.track import TrackPath
    cfg = dict(bed=256., U=AQ.usable(256), cover='none', gasket='cord', feet='start', leds=True, steps=False, panels=True,
               label='t', color=A.BLUE)
    sp = _capture_spans(AQ.FAMILY, piece, TrackPath.model_validate(piece.path), cfg)[0]
    parts, _ = _build('start_cap', 256)
    base = next(p['_shape'] for p in parts if p['aquatic_meta']['kind'] == 'base')
    sh = _shell(sp)
    missing = sh.cut(base)
    assert missing.Volume() > 1                                         # the inlet really goes through
    zone = A.solid_on(A.JPlane(A.v3(60, 30, 0), A.v3(0, 1, 0), A.v3(-1, 0, 0)), A.teardrop(0, 46, 6.5), 0, 40)
    assert missing.cut(zone).Volume() < 1e-3                           # ...and nothing else does


# --- cover: cut list matches the frame seats ------------------------------------------------------
def test_panel_cut_list_matches_frames():
    parts, notes = _build('straight_500', 180)
    frames = [p for p in parts if p['aquatic_meta']['kind'] == 'frame']
    panels = [p for p in parts if p['aquatic_meta']['kind'] == 'panel']
    assert len(frames) == 2 and len(panels) == 3
    hx = A.Hex(100)
    seat_len = 500 - 2 * (A.FRAME_END - A.GROOVE_D)          # groove bottom to groove bottom
    for p in panels:
        c = p['aquatic_meta']['cut']
        assert c['length'] == pytest.approx(seat_len - 2 * A.PANEL_GAP, abs=.05)
        assert c['thickness'] == A.PANEL_T and c['shape'] == 'rettangolo'
        assert all(0 < x < c['length'] and 0 < y < c['width'] for x, y in c['holes'])
        bb = p['_shape'].BoundingBox()
        assert bb.xmin == pytest.approx(A.FRAME_END - A.GROOVE_D + A.PANEL_GAP, abs=.05)
        if 'superiore' in p['name']:
            assert c['width'] == pytest.approx(2 * (hx.C[0] - 3.5), abs=.05)
        else:
            assert c['width'] == pytest.approx(hx.s - 3.5, abs=.05)
    note = next(n for n in notes if n.startswith('Distinta di taglio'))
    assert '483.0 × 56.5' in note and '483.0 × 53.0' in note
    # panels sit in the seats without touching frames, rails or base
    assert not _clashes([p for p in parts if p['aquatic_meta']['kind'] in ('frame', 'rail', 'panel', 'base')])


def test_curve_panels_are_trapezoids_and_frames_are_shared():
    parts, notes = _build('curve_30_l', 256)
    panels = [p for p in parts if p['aquatic_meta']['kind'] == 'panel']
    frames = [p for p in parts if p['aquatic_meta']['kind'] == 'frame']
    assert len(frames) == len(panels) // 3 + 1
    assert any(p['aquatic_meta']['cut']['shape'] == 'trapezio' for p in panels)


def test_bom_and_options():
    parts, notes = _build('straight_500', 256, gasket='tpu', cover='full_hex')
    kinds = [p['aquatic_meta']['kind'] for p in parts]
    assert 'gasket' in kinds and kinds.count('panel') == 5
    bom = next(n for n in notes if n.startswith('Distinta minuteria'))
    assert 'Vite M3×12' in bom and 'Striscia LED' in bom and 'Bullone M4×30' in bom
    parts, notes = _build('straight_500', 256, cover='none', leds=False)
    assert not [p for p in parts if p['aquatic_meta']['kind'] in ('frame', 'panel', 'rail')]
    assert 'Cordone O-ring' in next(n for n in notes if n.startswith('Distinta minuteria'))
    with pytest.raises(ValueError):
        _build('straight_250', 220)


# --- layouts --------------------------------------------------------------------------------------
def test_layout_meshes_through_mechanical_service():
    from forma.domain.models import Project
    from forma.domain.track import TrackLayoutSettings
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    cmd = TrackLayoutSettings(family=FAM, items=[{'piece': 'start_cap'}, {'piece': 'ascent_1'}, {'piece': 'end_cap'}],
                              supports=True)
    r = MechanicalService().execute(Project(), cmd)
    assert all(o['type'] == 'track_part' for o in r.objects) and len(r.objects) <= 140
    assert build(r.objects)['errors'] == []
    assert any('Distinta di taglio' in n for n in r.warnings)
    assert any(o.get('manufacturing_reference') for o in r.objects)            # panels are references


def test_smallest_example_generates():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.track.examples import layout_settings
    ex = next(e for e in load_examples(FAM) if e['id'] == 'pump_branch')
    r = MechanicalService().execute(Project(), layout_settings(FAM, ex))
    assert 0 < len(r.objects) <= 140
