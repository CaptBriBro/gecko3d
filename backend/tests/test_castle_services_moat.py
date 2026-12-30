"""Castle kit: interiors/utilities primitives (services.py) and watertight moat segments (moat.py)."""
import math
import time

import pytest
import cadquery as cq

from forma.domain.castle import CastleStructureSettings, CastleServices, Masonry
from forma.cad.brep_kit import Body
from forma.cad.castle import services as S
from forma.cad.castle import moat as M


def _single(shape):
    return shape.isValid() and len(shape.Solids()) == 1 and shape.Volume() > 0


def _st(sid, **kw):
    d = next(x for x in M.MOAT if x['id'] == sid)['defaults']
    merged = {**d, **kw}
    if 'options' in d and 'options' in kw:
        merged['options'] = {**d['options'], **kw['options']}
    return CastleStructureSettings(structure=sid, **merged)


# -- catalogue ------------------------------------------------------------------
def test_catalogue_has_all_segments():
    ids = [d['id'] for d in M.MOAT]
    assert len(ids) >= 9 and len(set(ids)) == len(ids)
    assert all(i.startswith('moat_') and d['group'] == 'Fossato' and d['label'] and d['description']
               for i, d in zip(ids, M.MOAT))
    from forma.cad.castle import catalog
    assert set(ids) <= {d['id'] for d in catalog()['structures']}


# -- every segment builds valid single solids ---------------------------------------
@pytest.mark.parametrize('sid', [d['id'] for d in M.MOAT])
def test_segment_builds_single_solids(sid):
    t = time.time()
    parts, notes = M.build_moat(_st(sid))
    assert parts and notes
    for p in parts:
        assert _single(p['_shape']), p['name']
    assert time.time() - t < 30
    main = parts[0]
    assert main['moat']['segment'] == sid
    assert any('Stampa' in n for n in notes)


VARIANTS = [
    ('moat_straight', {}), ('moat_corner', {}), ('moat_corner', dict(options=dict(turn='right'))),
    ('moat_curve', {}), ('moat_end', {}), ('moat_t', {}), ('moat_bridge_crossing', {}),
    ('moat_bridge_crossing', dict(options=dict(landing='drawbridge'))), ('moat_pump_sump', {}),
    ('moat_inlet_outlet', {}), ('moat_waterfall', {}), ('moat_waterfall', dict(options=dict(style='fall'))),
    ('moat_straight', dict(moat=dict(seal='overlap'))), ('moat_straight', dict(moat=dict(bank='earth', flow='still'))),
]


# -- watertightness proxy --------------------------------------------------------
@pytest.mark.parametrize('sid,kw', VARIANTS)
def test_watertight_band_and_clear_channel(sid, kw):
    st = _st(sid, **kw)
    body, spec = M.build_segment(st)
    part = body.shape()
    # 1. a continuous 0.2 mm shell of material at 0.9-1.1 mm behind every wetted surface
    #    (deeper than the decorative joints), except the declared fittings
    band = M.seal_band(st, .9, 1.1, spec)
    assert band.Volume() > 50
    leak = band.cut(part)
    for o in spec.openings:
        leak = leak.cut(o)
    assert leak.Volume() < 1e-2, f'{sid}: possibile perdita {leak.Volume():.4f} mm³'   # a Ø1 mm hole would be 0.16 mm³
    # 2. the water volume is free of material (bridge piers / rocks are declared obstacles)
    water = M.water_solid(st, spec)
    assert water.Volume() > 1000
    assert water.intersect(part).Volume() < 1e-3 * water.Volume()
    # 3. floor continuous: the part has material right below every probe point in the water
    for x, y, z in spec.probes:
        assert not part.isInside(cq.Vector(x, y, z))
    if sid in ('moat_straight', 'moat_inlet_outlet', 'moat_bridge_crossing'):
        L = spec.info['length']
        sec = spec.sec
        for x in (L * .2, L * .5, L * .8):
            assert part.isInside(cq.Vector(x, 0, sec.zf - sec.f / 2))


def test_declared_openings_only_where_fittings_are():
    st = _st('moat_inlet_outlet')
    body, spec = M.build_segment(st)
    band = M.seal_band(st, .9, 1.1, spec)
    leak = band.cut(body.shape())
    assert len(spec.openings) == 2 and leak.Volume() > 1      # the two bulkhead bores are real openings
    fittings = [p for p in spec.parts if 'moat_fitting' in p]
    assert len(fittings) == 2


# -- joints mate ---------------------------------------------------------------------
def _pose(shape, ep):
    return shape.rotate(cq.Vector(), cq.Vector(0, 0, 1), ep['yaw']).translate(cq.Vector(ep['x'], ep['y'], ep['z']))


@pytest.mark.parametrize('seal', ['groove', 'overlap'])
def test_male_into_female_zero_interference(seal):
    a_body, a = M.build_segment(_st('moat_straight', moat=dict(seal=seal)))
    b_body, b = M.build_segment(_st('moat_straight', moat=dict(seal=seal)))
    A, B = a_body.shape(), b_body.shape()
    Bm = _pose(B, a.info['end_pose'])
    assert A.intersect(Bm).Volume() < 1e-3
    sec = a.sec
    L = a.info['length']
    if seal == 'groove':
        # female groove is empty, the male rim fills it partially and protrudes RIM_H
        g = M._u_band(sec, sec.f / 2 - M.GROOVE_W / 2, sec.f / 2 + M.GROOVE_W / 2, sec.seal_top, sec.seal_top)
        probe = cq.Solid.extrudeLinear(cq.Face.makeFromWires(g.wire(cq.Plane(origin=(EPS2, 0, 0), xDir=(0, 1, 0), normal=(1, 0, 0)))), cq.Vector(M.GROOVE_D - .1, 0, 0))
        assert B.intersect(probe).Volume() < 1e-3
        rim = A.intersect(cq.Solid.makeBox(M.RIM_H, 400, 400, cq.Vector(L + 1e-3, -200, -200)))
        assert rim.Volume() > 5 and rim.BoundingBox().xmax == pytest.approx(L + M.RIM_H, abs=1e-3)
    else:
        lip = A.intersect(cq.Solid.makeBox(10, 400, 400, cq.Vector(L + 1e-3, -200, -200)))
        assert lip.Volume() > 10 and lip.BoundingBox().zmin == pytest.approx(sec.zb, abs=1e-3)   # lip prints on the bed
    # the return channel continues across the joint
    p = cq.Vector(L, sec.y_r, sec.zg)
    assert not A.isInside(p + cq.Vector(-.5, 0, 0)) and not Bm.isInside(p + cq.Vector(.5, 0, 0))
    # filament pin holes are coaxial
    for su in (-1, 1):
        q = cq.Vector(L, su * sec.u_pin, sec.v_pin)
        assert not A.isInside(q + cq.Vector(-2, 0, 0)) and not Bm.isInside(q + cq.Vector(2, 0, 0))


EPS2 = .05


@pytest.mark.parametrize('sid,kw', [('moat_curve', {}), ('moat_corner', {}), ('moat_corner', dict(options=dict(turn='right'))),
                                    ('moat_waterfall', {}), ('moat_pump_sump', {})])
def test_any_segment_mates_with_a_straight(sid, kw):
    a_body, a = M.build_segment(_st(sid, **kw))
    s_body, s = M.build_segment(_st('moat_straight'))
    S_ = _pose(s_body.shape(), a.info.get('end_pose') or dict(x=a.info['length'], y=0, z=0, yaw=0))
    assert a_body.shape().intersect(S_).Volume() < 1e-3


def test_section_identical_on_every_joint_face():
    sec_ref = None
    for d in M.MOAT:
        sec = M.build_spec(_st(d['id'])).sec
        key = (sec.Wt, sec.zw, sec.zf, sec.zb, sec.hw_f, round(sec.y_r, 6), sec.zg, sec.u_pin, sec.v_pin)
        sec_ref = sec_ref or key
        assert key == sec_ref, d['id']


def test_moat_parameter_errors_are_italian():
    with pytest.raises(ValueError, match='raggio'):
        M.build_moat(_st('moat_curve', radius=30))
    with pytest.raises(ValueError, match='fondo'):
        M.build_moat(CastleStructureSettings(structure='moat_straight', moat=dict(width=12, depth=40)))
    with pytest.raises(ValueError, match='sconosciuto'):
        M.build_moat(CastleStructureSettings(structure='moat_nonexistent'))
    with pytest.raises(ValueError, match='Cascata'):
        M.build_moat(_st('moat_waterfall', options=dict(style='spray')))


def test_seal_minimum_floor_is_enforced_and_reported():
    parts, notes = M.build_moat(CastleStructureSettings(structure='moat_straight', moat=dict(floor=1.2, seal='groove')))
    assert parts[0]['moat']['section']['floor'] == pytest.approx(3.2)
    assert any('Fondo/pareti portati' in n for n in notes)


# -- service ports ---------------------------------------------------------------------
def test_service_ports_align_on_mating_faces():
    ms, sv = Masonry(), CastleServices()
    wall = Body('Muro')
    wall.box('add', 0, 0, 0, 60, 16, 60)                       # wall end face at x = 30
    tower = Body('Torre')
    tower.box('add', 30 + 20, 0, 0, 40, 40, 60)                # tower face at x = 30
    pa = S.service_port(wall, (30, 0, 0), (1, 0, 0), (0, 1, 0), role='male')
    pb = S.service_port(tower, (30, 0, 0), (-1, 0, 0), (0, -1, 0), role='female')
    assert pa.keys() == pb.keys() == set(S.PORT_KINDS)
    for k in pa:
        assert pa[k] == pytest.approx(pb[k])
    lay = S.port_layout(ms, sv)
    assert [lay[k]['v'] for k in S.PORT_KINDS] == [12, 24, 36]
    A, B = wall.shape(), tower.shape()
    assert _single(A) and _single(B)
    for k, p in pa.items():
        d = lay[k]['diameter'] * .9
        probe = cq.Solid.makeCylinder(d / 2, 2 * S.port_pitch(ms, sv) - 1, cq.Vector(30 - S.port_pitch(ms, sv) + .5, p[1], p[2]), cq.Vector(1, 0, 0))
        assert A.intersect(probe).Volume() < 1e-6 and B.intersect(probe).Volume() < 1e-6


def test_ports_fit_check():
    S.check_ports_fit(96, 16)
    with pytest.raises(ValueError, match='alta'):
        S.check_ports_fit(20, 16)
    with pytest.raises(ValueError, match='spessore'):
        S.check_ports_fit(96, 6)
    with pytest.raises(ValueError, match='verticale'):
        S.service_port(Body('x'), (0, 0, 0), (0, 0, 1), (1, 0, 0))


# -- primitives -------------------------------------------------------------------
def _tower():
    b = Body('Torre prova')
    b.zcyl('add', 0, 0, 0, 64, 96)
    S.hollow_interior(b, 'round', (0, 0), 32, 2.4, 90, wall=7)
    S.floor_ledges(b, 'round', (0, 0), 25, S.floor_heights(16, 2, 6))
    S.cable_shaft(b, 28.5, 0, 0, 96, 2.5)        # bored Ø4.5 (run bore + 2)
    S.raceway(b, [(40, 0, 24), (30.5, 0, 24)], diameter=4)
    S.led_seat(b, (0, -25, 48), (0, -1, 0), 5, 'window')
    S.led_seat(b, (-28.5, 0, 96), (0, 0, 1), 3, 'torch')
    S.service_port(b, (32, 0, 0), (1, 0, 0), (0, 1, 0), services=CastleServices(cable_diameter=3, tube_diameter=3), kinds=('water', 'cable'))
    S.led_strip_channel(b, 'spiral', (0, 0), 32, 10, 86, 2)
    S.water_passage(b, [(-45, 0, 12), (-28.5, 0, 12), (-28.5, 0, 40)], 3)
    return b


def test_tower_primitives_cut_exactly():
    b = _tower()
    batch = b.shape()
    assert _single(batch)
    # batch boolean equals the one-at-a-time result (no silently dropped cut)
    step = b._fuse_stepwise()
    assert batch.Volume() == pytest.approx(step.Volume(), rel=1e-6)
    solid = cq.Solid.makeCylinder(32, 96)
    assert batch.Volume() < solid.Volume() * .45
    assert not batch.isInside(cq.Vector(28.5, 0, 50))          # shaft open
    assert not batch.isInside(cq.Vector(0, 0, 50))             # interior hollow
    assert not batch.isInside(cq.Vector(31.8, 0, 14.5))        # spiral LED groove at its start


def test_routed_run_is_exact_and_validated():
    b = Body('Blocco')
    b.box('add', 0, 0, 0, 100, 60, 40)
    r = S.raceway(b, [(-60, 0, 20), (0, 0, 20), (0, 40, 20)], diameter=6, min_bend_radius=10)
    assert r['bends'] == 1 and r['length'] == pytest.approx(60 + 40 - 2 * 10 + math.pi / 2 * 10, rel=1e-9)
    s = b.shape()
    assert _single(s)
    assert any(f.geomType() == 'TORUS' or f.geomType() == 'SURFACE_OF_REVOLUTION' for f in s.Faces())
    with pytest.raises(ValueError, match='Raggio|raccordi'):
        S.raceway(Body('x'), [(0, 0, 0), (5, 0, 0), (5, 5, 0)], diameter=6, min_bend_radius=8)
    with pytest.raises(ValueError, match='troppo cort[oi]'):
        S.raceway(Body('x'), [(0, 0, 0), (10, 0, 0), (10, 0, 6), (30, 0, 6)], diameter=6, min_bend_radius=8)
    with pytest.raises(ValueError, match='180'):
        S.raceway(Body('x'), [(0, 0, 0), (30, 0, 0), (0, 0, 0)], diameter=6, min_bend_radius=8)


@pytest.mark.parametrize('d,rb', [(4, 0), (6, 3.6), (10, 5.6), (14, 7.6), (20, 2)])
def test_tight_bend_request_is_raised_not_crashing(d, rb):
    # regression: structures asked for rb = d/2 + 0.6, but the teardrop apex reaches 1.25 r:
    # the bend revolution crossed its own axis -> OCC 'BRep_API: command not done'
    b = Body('Porta')
    b.box('add', 0, 0, 40, 200, 60, 80)
    r = S.raceway(b, [(60, 0, 20), (30, 0, 20), (30, 0, 60), (-30, 0, 60), (-30, 0, 20), (-60, 0, 20)], diameter=d, min_bend_radius=rb)
    need = S.section_reach(d) + .5
    assert r['bend_radius'] == pytest.approx(max(rb or d, need)) and r['adjusted'] == ((rb or d) < need)
    assert _single(b.shape())
    assert b.shape().Volume() == pytest.approx(b._fuse_stepwise().Volume(), rel=1e-6)


@pytest.mark.parametrize('fn', ['raceway', 'water', 'light'])
@pytest.mark.parametrize('d', [1, 2, 3, 6, 12, 20])
def test_routed_runs_never_crash_occ(fn, d):
    b = Body('Blocco')
    b.box('add', 0, 0, 0, 200, 60, 60)
    pts = [(-120, 0, 10), (0, 0, 10), (0, 0, 50), (60, 0, 50)]
    try:
        {'raceway': lambda: S.raceway(b, pts, diameter=d, min_bend_radius=.5),
         'water': lambda: S.water_passage(b, pts, d),
         'light': lambda: S.light_pipe(b, pts, d)}[fn]()
    except ValueError:
        return                      # out of range: refused up front with an Italian message
    assert _single(b.shape())


def test_teardrop_and_tapered_are_exact():
    t = S.teardrop(3)
    face = cq.Face.makeFromWires(t.wire(cq.Plane.XY()))
    assert face.Area() == pytest.approx(math.pi * 9 * .75 + 9, rel=1e-6)   # 3/4 circle + square kite
    sol = S.tapered(M._rect(0, 0, 10, 10), 0, 10, .2)
    assert {f.geomType() for f in sol.Faces()} == {'PLANE'}
    assert sol.Volume() == pytest.approx(10 / 3 * (100 + 196 + 140), rel=1e-6)
    with pytest.raises(ValueError):
        S.tapered(M._rect(0, 0, 10, 10), 5, 5, .2)


PART_FACTORIES = {
    'sconce': lambda: S.torch_sconce(),
    'spout': lambda: S.fountain_outlet('spout'),
    'lip': lambda: S.fountain_outlet('lip'),
    'bulkhead': lambda: S.barb_fitting(6, 'bulkhead', 4),
    'straight': lambda: S.barb_fitting(6, 'straight'),
    'elbow': lambda: S.barb_fitting(6, 'elbow'),
    'floor_round': lambda: S.floor_level('round', 24, stair='spiral', shaft=(18, 0, 7)),
    'floor_square': lambda: S.floor_level('square', (40, 40), stair='straight'),
    'spiral': lambda: S.spiral_stair(22, 0, 48),
    'straight_stair': lambda: S.straight_stair(12, steps=5),
    'planter': lambda: S.planter_trough(),
    'drip_line': lambda: S.irrigation_line([(0, -5, 40), (100, -5, 40)], 5, drippers=[(30, -5, 40)])['parts'],
}


@pytest.mark.parametrize('name', list(PART_FACTORIES))
def test_part_generators_valid(name):
    parts = PART_FACTORIES[name]()
    assert parts
    for p in parts:
        assert _single(p['_shape']), p['name']


def test_bay_roof_irrigation_on_bodies():
    b = Body('Base')
    b.box('add', 0, 0, 0, 140, 60, 50)   # board 40x25 + 2xAA beside it, gable roof
    tray = S.electronics_bay(b, (0, 0, 0), (40, 25, 12), 'aa_2', True)
    assert _single(b.shape()) and _single(tray[0]['_shape'])
    assert not b.shape().isInside(cq.Vector(0, 0, 10))
    r = Body('Tetto')
    r.box('add', 0, 0, 0, 40, 40, 4)
    lid = S.roof_access(r, (0, 0, 4), (12, 12), 3)
    assert _single(r.shape()) and _single(lid[0]['_shape'])
    w = Body('Nicchia')
    w.box('add', 50, 5, 30, 120, 10, 60)
    res = S.irrigation_line([(0, -5, 40), (100, -5, 40)], 5, drippers=[(30, -5, 40), (60, -5, 40)], body=w, standoff=5)
    assert _single(w.shape()) and len(res['clips']) == 3 and len(res['peg_holes']) == 3 and len(res['parts']) == 2
    c = Body('Canale')
    c.box('add', 0, 0, 0, 100, 20, 20)
    S.irrigation_channel(c, [(-60, 0, 12), (60, 0, 12)], 4, drip_points=[(0, 0, 12)])
    assert _single(c.shape()) and not c.shape().isInside(cq.Vector(0, 0, 4))


def test_primitive_errors_are_italian():
    with pytest.raises(ValueError, match='Sede LED'):
        S.led_seat(Body('x'), (0, 0, 0), (1, 0, 0), 5, 'laser')
    with pytest.raises(ValueError, match='Vano elettronica'):
        S.electronics_bay(Body('x'), (0, 0, 0), (2, 2, 2))
    with pytest.raises(ValueError, match='Batteria'):
        S.electronics_bay(Body('x'), (0, 0, 0), (40, 25, 12), 'nuclear')
    with pytest.raises(ValueError, match='chiocciola'):
        S.spiral_stair(20, 0, 3)
    with pytest.raises(ValueError, match='passo'):
        S.led_strip_channel(Body('x'), 'spiral', (0, 0), 20, 0, 20, 5)
    with pytest.raises(ValueError, match='piani'):
        S.floor_heights(6, 4, 6)


# -- shared service path ---------------------------------------------------------------
def test_mechanical_service_meshes_moat():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    r = MechanicalService().execute(Project(), CastleStructureSettings(structure='moat_straight'))
    assert r.objects and all(o['type'] == 'track_part' for o in r.objects)
    assert build(r.objects)['errors'] == []


def test_watertight_check_detects_a_hole():
    st = _st('moat_straight')
    body, spec = M.build_segment(st)
    sec = spec.sec
    holed = body.shape().cut(cq.Solid.makeCylinder(1., 10, cq.Vector(40, 0, sec.zb - 1), cq.Vector(0, 0, 1)))
    band = M.seal_band(st, .9, 1.1, spec)
    assert band.cut(holed).Volume() > .5   # Ø2 mm hole: π·1²·0.2 = 0.63 mm³ of band missing


# -- regressions: crashes reported with services enabled on castle structures ------------
@pytest.mark.parametrize('led', [3, 5, 8, 10])
def test_torch_sconce_any_led_is_one_solid(led):
    # LED 10: the pocket used to be wider than the cup flare -> 2 separate solids
    assert _single(S.torch_sconce(led)[0]['_shape'])


@pytest.mark.parametrize('tube', [4, 8, 12, 16, 20])
def test_elbow_fitting_any_tube_is_one_solid(tube):
    # big tubes: the bore cut the spigots off the hub / was wider than the barb tip
    p = S.barb_fitting(tube, 'elbow')[0]
    assert _single(p['_shape'])
    d = S.barb_dims(tube)
    assert d['bore'] >= 1 and (d['tip'] - d['bore'] >= 2 - 1e-9 or d['bore'] == 1)


def test_head_on_runs_and_offset_shaft_stay_valid():
    # bastion/tower pattern: runs from opposite connectors meet at the centre, the cable shaft is
    # offset by the roof hatch. Mirrored seams on the same axis made unorientable faces.
    b = Body('Torre')
    b.zcyl('add', 0, 0, 0, 72, 96)
    for sx in (1, -1):
        S.service_port(b, (sx * 36, 0, 0), (sx, 0, 0), (0, sx, 0), ['cable'], services=CastleServices(cable_diameter=3))
        S.raceway(b, [(sx * 37, 0, 36), (0, 0, 36)], diameter=4, min_bend_radius=20)
    S.cable_shaft(b, 5.5, 0, 0, 96, 4)
    s = b.shape()
    assert _single(s)
    assert not s.isInside(cq.Vector(20, 0, 36)) and not s.isInside(cq.Vector(-20, 0, 36))


def test_out_of_room_is_refused_up_front():
    b = Body('Base')
    b.box('add', 0, 0, 0, 100, 80, 40)
    with pytest.raises(ValueError, match='non entra'):
        S.electronics_bay(b, (0, 0, 0), (40, 25, 12), 'li_18650')
    w = Body('Muro')
    w.box('add', 0, 0, 0, 200, 16, 30)
    with pytest.raises(ValueError, match='spazio'):
        S.service_port(w, (100, 0, 0), (1, 0, 0), (0, 1, 0), services=CastleServices(cable_diameter=20))
    with pytest.raises(ValueError, match='troppo piccolo'):
        S.floor_level('round', 6)
    with pytest.raises(ValueError, match='gioco'):
        S.led_seat(Body('x'), (0, 0, 0), (0, 0, 1), 5, seat=-.3)


@pytest.mark.parametrize('sid,sv,kw', [
    ('bastion', dict(raceway=True, cable_shaft=True, roof_access=True, cable_diameter=3, min_bend_radius=20), dict(thickness=1, width=72, height=20)),
    ('gatehouse', dict(water=True, raceway=True, light_pipes=True, cable_diameter=10, tube_diameter=10, min_bend_radius=0), dict(thickness=1)),
    ('round_tower', dict(lights='all', led_diameter=10, raceway=True, cable_shaft=True, cable_diameter=20), dict(options=dict(hollow=True))),
])
def test_structures_with_services_build(sid, sv, kw):
    from forma.cad.castle.structures import build_structure
    parts, notes = build_structure(CastleStructureSettings(structure=sid, services=sv, **kw))
    for p in parts:
        if '_shape' in p:
            assert p['_shape'].isValid(), p['name']
