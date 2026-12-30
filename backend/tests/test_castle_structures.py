"""Castle kit: structure generators (structures.py) and whole-castle layouts (layouts.py)."""
import json
import math

import pytest
import cadquery as cq

from forma.domain.castle import (CastleStructureSettings, CastleLayoutSettings, CastlePlacement, QuickBuild, Masonry,
                                 CastleServices)
from forma.cad.castle import structures as ST
from forma.cad.castle import layouts as LY

SMOOTH = Masonry(style='smooth')     # no stone grooves: same geometry, fast booleans


def _st(sid, **kw):
    kw.setdefault('masonry', SMOOTH)
    return CastleStructureSettings(structure=sid, **kw)


def _world(p):
    s = p['_shape']
    for ang, ax in zip(p.get('rotation', (0, 0, 0)), ((1, 0, 0), (0, 1, 0), (0, 0, 1))):
        if abs(ang) > 1e-9:
            s = s.rotate((0, 0, 0), ax, math.degrees(ang))
    return s.translate(tuple(p.get('position', (0, 0, 0))))


def _single(shape):
    return shape.isValid() and len(shape.Solids()) == 1 and shape.Volume() > 0


def _common(a, b):
    ba, bb = a.BoundingBox(), b.BoundingBox()
    if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin:
        return 0.
    return a.intersect(b).Volume()


# -- catalogue -----------------------------------------------------------------------
def test_catalogue_and_presets_are_complete_and_json_ready():
    from forma.cad.castle import catalog
    ids = [d['id'] for d in ST.STRUCTURES]
    assert len(ids) >= 14 and len(set(ids)) == len(ids) and 'round_tower' in ids
    assert {d['group'] for d in ST.STRUCTURES} == {'Mura', 'Torri', 'Porte e ponti', 'Torrioni e mastio', 'Dettagli'}
    assert all(d['footprint'] in ('round', 'square', 'linear') and d['label'] and d['description'] for d in ST.STRUCTURES)
    pids = {p['id'] for p in LY.PRESETS}
    assert {'square_castle', 'motte_bailey', 'castle_with_keep', 'watch_tower', 'city_wall_segment', 'habitat_castle', 'quick'} <= pids
    for p in LY.PRESETS:
        items = p['defaults']['items']
        assert items, p['id']
        for it in items:   # every default item is a valid CastlePlacement
            CastlePlacement.model_validate(it)
    cat = catalog()
    json.dumps(cat)
    assert len(cat['presets']) >= 7 and any(s['id'] == 'round_tower' for s in cat['structures'])


# -- every structure ----------------------------------------------------------------------
EXACT = ['wall', 'wall_corner', 'wall_stairs', 'round_tower', 'square_tower', 'corner_tower', 'd_tower', 'bastion',
         'arcade_hall', 'slit_insert', 'window', 'motte', 'bridge', 'keep', 'round_keep', 'crenel_cap', 'floor_tile']
NOT_BODY = ('Tetto', 'Asta', 'Portone', 'Perno', 'Saracinesca', 'Ponte levatoio')


@pytest.mark.parametrize('sid', [d['id'] for d in ST.STRUCTURES])
def test_structure_builds_valid_single_solids(sid):
    parts, notes = ST.build_structure(_st(sid))
    assert parts and len(parts) < ST.MAX_PARTS
    for p in parts:
        if p['mechanical_role'] == 'castle_inlay':      # second colour: many small bricks already in their seats
            assert p['_shape'].isValid() and len(p['_shape'].Solids()) > 1
            continue
        assert _single(p['_shape']), (sid, p['name'])
    s = ST.resolve(_st(sid))
    tops = [_world(p).BoundingBox().zmax for p in parts if not p['name'].startswith(NOT_BODY)]
    if sid in EXACT:   # total height = height courses x course (battlements included)
        assert max(tops) == pytest.approx(s.height * s.masonry.course, abs=1e-3), sid
    if sid == 'gatehouse':
        assert max(tops) == pytest.approx((s.height + 3) * s.masonry.course, abs=1e-3)   # turrets: +3 courses


def test_masonry_is_carved_and_seeded():
    a = ST.build_structure(CastleStructureSettings(structure='wall', length=48))[0][0]['_shape']
    b = ST.build_structure(CastleStructureSettings(structure='wall', length=48, masonry=Masonry(seed=7)))[0][0]['_shape']
    s = ST.build_structure(_st('wall', length=48))[0][0]['_shape']
    assert _single(a) and _single(b)
    assert a.Volume() < s.Volume() - 1 and len(a.Faces()) > 3 * len(s.Faces())   # real V-grooves
    assert abs(a.Volume() - b.Volume()) > 1e-3                                    # another seed, other stones


# -- connectors ----------------------------------------------------------------------------
@pytest.mark.parametrize('tower,kw', [('round_tower', dict(radius=30)), ('square_tower', dict(width=56)),
                                      ('corner_tower', dict(width=56))])
def test_wall_tenon_mates_tower_receiver(tower, kw):
    L = 48.
    wall = ST.build_structure(_st('wall', length=L, height=12))[0][0]['_shape']
    ts = _st(tower, height=16, door=False, options=dict(sides='W'), **kw)
    R = ST.reach(ts, 'W')
    parts = ST.build_structure(ts)[0]
    body = next(p for p in parts if p['name'].startswith('Torre'))['_shape'].translate((L / 2 + R, 0, 0))
    assert _common(wall, body) < .05                       # ~0 interference (clearance only)
    tenon = wall.intersect(cq.Solid.makeBox(20, 40, 200, cq.Vector(L / 2, -20, -1)))
    assert tenon.Volume() > 20                             # the tenon exists …
    hole = tenon.intersect(body)
    assert hole.Volume() < .05                             # … and sits in the receiver void


def test_reach_rule_documented_and_consistent():
    assert 'reach_A + L + reach_B' in ST.__doc__
    assert ST.reach(_st('round_tower', radius=33), 'E') == 33
    assert ST.reach(_st('wall', length=100, options=dict(exact_length=True)), 'E') == 50
    assert ST.reach(_st('square_tower', width=56), 'N') == 28


def test_sections_stack_on_pegs():
    s = _st('round_tower', height=18, door=False, roof='none', build='sections', options=dict(section_courses=6, sides='E'))
    parts = ST.build_structure(s)[0]
    secs = sorted((p for p in parts if 'sezione' in p['name']), key=lambda p: _world(p).BoundingBox().zmin)
    assert len(secs) == 3
    for lo, hi in zip(secs, secs[1:]):
        a, b = _world(lo), _world(hi)
        assert a.BoundingBox().zmax == pytest.approx(b.BoundingBox().zmin, abs=1e-6) or \
            b.BoundingBox().zmin < a.BoundingBox().zmax           # pegs reach down into the lower section
        assert _common(a, b) < .05                                # pegs sit in holes with clearance
    assert max(_world(p).BoundingBox().zmax for p in secs) == pytest.approx(18 * 6, abs=1e-3)


def test_drawbridge_hinge_aligns_with_gatehouse_sockets():
    s = _st('gatehouse')
    parts = ST.build_structure(s)[0]
    gate = _world(next(p for p in parts if p['name'] == 'Porta fortificata'))
    deck = next(p for p in parts if p['name'] == 'Ponte levatoio')
    G = ST._gate_dims(ST.Ctx(ST.resolve(s)))
    assert deck['position'] == pytest.approx([0, G['ya'], G['za']])
    dw = _world(deck)
    assert _common(gate, dw) < .05
    a, pl, pd = G['a'], G['pl'], G['pdia']
    for sg in (-1, 1):   # each hinge pin is inside an empty socket of the gatehouse
        x0 = a + .2 if sg > 0 else -a - pl + .2
        pin = cq.Solid.makeCylinder(pd / 2 - .05, pl - .6, cq.Vector(x0, G['ya'], G['za']), cq.Vector(1, 0, 0))
        assert _common(gate, pin) < 1e-3
        assert dw.intersect(pin).Volume() > .5 * pin.Volume()
    # the standalone drawbridge is the same deck
    alone = ST.build_structure(_st('drawbridge'))[0][0]['_shape']
    assert alone.Volume() == pytest.approx(deck['_shape'].Volume(), rel=1e-6)


def test_dovetail_key_fills_two_receivers():
    hall = _st('arcade_hall', height=14, crenellations=False)
    W = ST.reach(hall, 'E')
    hp = ST.build_structure(hall)[0][0]['_shape']
    key = ST.build_structure(_st('dovetail_key', height=8))[0][0]['_shape']
    a, b = hp.translate((-W, 0, 0)), hp.translate((W, 0, 0))
    assert _common(a, b) < 1e-3 and _common(key, a) < .05 and _common(key, b) < .05


def test_services_reach_the_structures():
    sv = CastleServices(raceway=True, cable_shaft=True, lights='all', floors=2, interior=True)
    parts, notes = ST.build_structure(_st('round_tower', services=sv))
    assert all(_single(p['_shape']) for p in parts)
    assert len(parts) > 3 and any('servizi' in n.lower() or 'led' in n.lower() or 'cavi' in n.lower() for n in notes)


def test_errors_are_italian():
    with pytest.raises(ValueError, match='Struttura sconosciuta'):
        ST.build_structure(_st('ufo'))
    with pytest.raises(ValueError, match='Lato non valido'):
        ST.build_structure(_st('round_tower', options=dict(sides='X')))


# -- layouts --------------------------------------------------------------------------------
def _layout(**kw):
    kw.setdefault('masonry', SMOOTH)
    return CastleLayoutSettings(**kw)


def _pairs_interference(parts, names_a, names_b):
    A = [_world(p) for p in parts if p['name'].startswith(names_a)]
    B = [_world(p) for p in parts if p['name'].startswith(names_b)]
    worst, touching = 0., 0
    for a in A:
        for b in B:
            v = _common(a, b)
            worst = max(worst, v)
            if a.BoundingBox().xmax >= b.BoundingBox().xmin - 1e-3:
                touching += 1
    return worst, len(A), len(B)


def test_preset_square_castle_within_part_limit():
    parts, notes = LY.build_layout(_layout(preset='square_castle'))
    assert 10 <= len(parts) <= LY.MAX_PARTS
    assert all(_single(p['_shape']) for p in parts)
    worst, na, nb = _pairs_interference(parts, ('Muro',), ('Torre', 'Porta fortificata'))
    assert na == 5 and nb >= 5 and worst < .1
    towers = [p for p in parts if p['name'] == 'Torre tonda']
    roofs = [p for p in parts if p['name'].startswith('Tetto')]
    assert len(roofs) == len(towers) == 4
    for r in roofs:   # every roof sits on top of its tower (parts keep their pose inside the structure)
        rb = _world(r).BoundingBox()
        tb = min((_world(t).BoundingBox() for t in towers), key=lambda b: math.dist(b.center.toTuple()[:2], rb.center.toTuple()[:2]))
        assert math.dist(tb.center.toTuple()[:2], rb.center.toTuple()[:2]) < .5 and rb.zmin > tb.zmax * .6
    assert any('modelli diversi' in n for n in notes)


@pytest.mark.parametrize('name,perimeter', [
    ('rettangolo', [(-150, -110), (150, -110), (150, 110), (-150, 110)]),
    ('pentagono', [(round(150 * math.cos(math.radians(-90 + 72 * i)) / 8) * 8,
                    round(150 * math.sin(math.radians(-90 + 72 * i)) / 8) * 8) for i in range(5)]),
])
def test_quick_build_walls_meet_towers(name, perimeter):
    q = QuickBuild(perimeter=perimeter, wall_height=12, tower_extra_courses=4, gate_edge=0)
    ls = _layout(preset='quick', quick=q)
    P, ring = LY.plan_layout(ls)
    n = len(perimeter)
    assert sum(1 for it in P.items if it.st.structure == 'round_tower') == n
    assert sum(1 for it in P.items if it.st.structure == 'wall') == n + 1
    # exact rule: centre distance = reach_A + L + reach_B on every edge
    walls = [it for it in P.items if it.st.structure == 'wall']
    nodes = [it for it in P.items if it.st.structure in ('round_tower', 'gatehouse')]
    for w in walls:
        L = w.st.length
        t = math.radians(w.rot)
        ends = [(w.x - math.cos(t) * L / 2, w.y - math.sin(t) * L / 2), (w.x + math.cos(t) * L / 2, w.y + math.sin(t) * L / 2)]
        for e in ends:
            hit = [nd for nd in nodes if abs(math.dist((nd.x, nd.y), e) - ST.reach(nd.st, 'E')) < 1e-6]
            assert hit, (name, e)
    parts, notes = LY.build_layout(ls)
    assert len(parts) <= LY.MAX_PARTS and all(_single(p['_shape']) for p in parts)
    worst, na, nb = _pairs_interference(parts, ('Muro',), ('Torre', 'Porta fortificata'))
    assert na == n + 1 and worst < .1


def test_quick_with_items_and_items_priority():
    q = QuickBuild(perimeter=[(-150, -110), (150, -110), (150, 110), (-150, 110)], keep=True)
    extra = CastlePlacement(structure=CastleStructureSettings(structure='floor_tile'), x=0, y=60)
    P, _ = LY.plan_layout(_layout(preset='quick', quick=q, items=[extra]))
    ids = [it.st.structure for it in P.items]
    assert 'floor_tile' in ids and 'keep' in ids and ids.count('wall') == 5
    P2, _ = LY.plan_layout(_layout(preset='square_castle', items=[extra]))
    assert [it.st.structure for it in P2.items] == ['floor_tile']        # items replace the preset structures
    assert P2.items[0].st.masonry == SMOOTH                               # layout masonry applied to the item


def test_moat_ring_closes_around_the_castle():
    ls = _layout(preset='square_castle', moat=True)
    P, ring = LY.plan_layout(ls)
    segs = [it for it in P.items if it.st.structure.startswith('moat_')]
    assert {'moat_straight', 'moat_curve', 'moat_bridge_crossing', 'moat_pump_sump'} <= {s.st.structure for s in segs}
    from forma.cad.castle.moat import build_spec
    # walk the chain: every segment starts where the previous one ends
    x, y, h = segs[0].x, segs[0].y, segs[0].rot
    for s in segs:
        assert (s.x, s.y) == pytest.approx((x, y), abs=1e-6) and (s.rot - h + 180) % 360 - 180 == pytest.approx(0, abs=1e-6)
        e = build_spec(s.st).info['end_pose']
        t = math.radians(s.rot)
        x, y = s.x + math.cos(t) * e['x'] - math.sin(t) * e['y'], s.y + math.sin(t) * e['x'] + math.cos(t) * e['y']
        h = s.rot + e['yaw']
    assert (x, y) == pytest.approx((segs[0].x, segs[0].y), abs=1e-6)
    gate = next(it for it in P.items if it.st.structure == 'gatehouse')
    br = next(s for s in segs if s.st.structure == 'moat_bridge_crossing')
    mid = br.x + math.cos(math.radians(br.rot)) * br.st.length / 2
    assert mid == pytest.approx(gate.x, abs=1e-6)                       # bridge in front of the gate


def test_habitat_castle_fits_and_stays_within_limits():
    P, _ = LY.plan_layout(_layout(preset='habitat_castle'))
    xs = []
    for it in P.items:
        if it.st.structure == 'round_tower':
            xs += [it.x - it.st.radius, it.x + it.st.radius]
    assert max(xs) - min(xs) == pytest.approx(1200, abs=1e-6)
    assert sum(1 for it in P.items if it.st.structure == 'arcade_hall' and it.z > 0) == 2
    ids = [it.st.structure for it in P.items]   # decor like the reference photos
    assert ids.count('decor_lantern') == 4 and ids.count('decor_banner') == 4 and ids.count('decor_balcony') == 2
    assert ids.count('habitat_tube_port') == 2
    ports = [it for it in P.items if it.st.structure == 'habitat_tube_port']
    tower = next(it for it in P.items if it.st.structure == 'round_tower')
    # the port sits on the flat flange seat cut in the back of the tower, on the tube hole axis
    seat = float(tower.st.options['tube_seat']) / 2
    R = tower.st.radius
    assert all(p.y == pytest.approx(math.sqrt(R * R - seat * seat)) and p.rot == 180 for p in ports)


def test_mechanical_service_meshes_castle_structure():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    r = MechanicalService().execute(Project(), _st('wall', length=48, height=8))
    assert r.objects and all(o['type'] == 'track_part' for o in r.objects)
    assert build(r.objects)['errors'] == []


# -- regressions from the guided castle flow -------------------------------------------------
@pytest.mark.parametrize('kw', [dict(radius=12), dict(radius=16), dict(radius=20), dict(radius=24),
                                dict(radius=24, thickness=3), dict(radius=30, thickness=3)])
def test_small_and_thick_towers_get_their_roof(kw):
    parts, _ = ST.build_structure(_st('round_tower', **kw))
    roof = next(p for p in parts if p['name'] == 'Tetto conico')
    assert all(_single(p['_shape']) for p in parts) and roof['_shape'].Volume() > 0


def test_tall_tower_splits_into_several_sections_with_pegs():
    s = _st('round_tower', radius=30, height=70, door=False, roof='none', build='sections')
    parts, notes = ST.build_structure(s)
    secs = sorted((p for p in parts if 'sezione' in p['name']), key=lambda p: _world(p).BoundingBox().zmin)
    assert len(secs) == 3 and all(_single(p['_shape']) for p in secs)
    assert not any('nessun punto pieno' in n for n in notes)               # every joint has centring pegs
    for lo, hi in zip(secs, secs[1:]):
        assert _common(_world(lo), _world(hi)) < .05
    # a cut that would free the merlons is lowered: still single pieces
    parts, _ = ST.build_structure(_st('round_tower', radius=30, height=33, door=False, roof='none', build='sections'))
    assert all(_single(p['_shape']) for p in parts)


def test_low_gatehouse_narrows_the_passage_instead_of_failing():
    parts, notes = ST.build_structure(_st('gatehouse', height=8, width=40))
    assert all(_single(p['_shape']) for p in parts)
    assert any('Porta bassa' in n for n in notes)


def test_habitat_castle_accepts_quick_overrides():
    q = QuickBuild(perimeter=[(0, 0), (100, 0)], tower_radius=40, wall_thickness=3)
    P, _ = LY.plan_layout(_layout(preset='habitat_castle', size=600, quick=q))
    towers = [it for it in P.items if it.st.structure == 'round_tower']
    assert {t.st.radius for t in towers} == {40}
    assert all(it.st.thickness == 3 for it in P.items if not it.st.structure.startswith(('decor_', 'habitat_')))
    assert sum(1 for t in towers if t.mirror) == 1                            # one model, mirrored


def test_parallel_build_matches_serial_build():
    q = QuickBuild(perimeter=[(-120, -90), (120, -90), (120, 90), (-120, 90)], wall_height=10)
    a, _ = LY.build_layout(_layout(preset='quick', quick=q))
    b, notes = LY.build_layout(_layout(preset='quick', quick=q, options=dict(parallel=False)))
    assert [p['name'] for p in a] == [p['name'] for p in b]
    for p, r in zip(a, b):
        assert p['position'] == pytest.approx(r['position']) and p['rotation'] == pytest.approx(r['rotation'])
        assert p['_shape'].Volume() == pytest.approx(r['_shape'].Volume(), rel=1e-6)


def test_mirrored_tower_is_the_exact_mirror_image():
    parts, _ = ST.build_structure(_st('round_tower', options=dict(sides='E')))
    m = LY._mirrored(parts)
    for p, q in zip(parts, m):
        assert q['_shape'].Volume() == pytest.approx(p['_shape'].Volume(), rel=1e-9)
        assert q['position'][0] == pytest.approx(-p['position'][0])
    body = next(q for q in m if q['name'] == 'Torre tonda')['_shape']
    assert body.BoundingBox().xmin == pytest.approx(-next(p for p in parts if p['name'] == 'Torre tonda')['_shape'].BoundingBox().xmax)


def test_progress_reports_and_cancellation_propagate(monkeypatch):
    calls = []

    class Cancelled(Exception):
        pass

    class Fake:
        @staticmethod
        def report(done, total, label=''):
            calls.append((done, total, label))
            if label == 'STOP':
                raise Cancelled()

        @staticmethod
        def span(a, b):
            import contextlib
            return contextlib.nullcontext()
    monkeypatch.setattr(ST, 'progress', lambda: Fake)
    LY.build_layout(_layout(preset='watch_tower', options=dict(parallel=False)))
    assert calls and calls[-1][0] == calls[-1][1] and any('Torre tonda' in c[2] for c in calls)
    monkeypatch.setattr(LY, '_label', lambda *a: 'STOP')
    with pytest.raises(Cancelled):
        LY.build_layout(_layout(preset='watch_tower', options=dict(parallel=False)))


# -- gatehouse sweep regressions (live crash: gp_Circ() radius should be positive) ---------------------------------
# thick walls (>= 3 modules) on small/medium gatehouses forced the turret radius to 1.2 M while the walkway
# (p = .42 T) is wider: the turret parapet cut a circle of radius rt - p <= 0 inside OCCT.
@pytest.mark.parametrize('w,t,m', [(16, 3, 3), (24, 4, 8), (32, 4, 3), (40, 6, 5), (84, 5, 12), (120, 6, 8)])
def test_thick_gatehouse_builds_dropping_turrets_without_room(w, t, m):
    s = _st('gatehouse', width=w, height=16, thickness=t, masonry=Masonry(style='smooth', module=m, course=m * .75))
    parts, notes = ST.build_structure(s)
    assert all(_single(p['_shape']) for p in parts)
    assert any('senza torrette' in n for n in notes)


def test_gatehouse_keeps_turrets_when_there_is_room():
    parts, notes = ST.build_structure(_st('gatehouse', width=72, height=16, thickness=2))
    assert all(_single(p['_shape']) for p in parts)
    assert not any('senza torrette' in n for n in notes)


def test_small_module_drawbridge_eyelets_stay_attached():
    # plank joints used to cut the chain eyelets loose (3 separate solids)
    for sid in ('gatehouse', 'drawbridge'):
        s = _st(sid, width=40, height=14, thickness=1, masonry=Masonry(style='smooth', module=3, course=2.25))
        parts, _ = ST.build_structure(s)
        assert all(_single(p['_shape']) for p in parts)


@pytest.mark.parametrize('sid,kw,msg', [
    ('gatehouse', dict(height=3), 'troppo bassa'),
    ('gatehouse', dict(width=10, height=6), 'troppo bassa'),
    ('gatehouse', dict(width=56, thickness=5, masonry=Masonry(style='smooth', module=12, course=9)), 'troppo stretta'),
    ('arcade_hall', dict(width=16, height=8, thickness=3), 'troppo stretta'),
])
def test_impossible_inputs_raise_a_clear_italian_error(sid, kw, msg):
    with pytest.raises(ValueError, match=msg):
        ST.build_structure(_st(sid, **kw))


def test_plans_reject_a_non_positive_radius_up_front():
    with pytest.raises(ST.PlanTooSmall, match='Pianta troppo piccola'):
        ST.RoundPlan(5).profile(-6)
    with pytest.raises(ST.PlanTooSmall):
        ST.PolyPlan([(0, 4), (90, 4), (180, 4), (270, 4)]).profile(-4)


@pytest.mark.parametrize('name,perimeter', [
    ('L', [(-200, -160), (200, -160), (200, 0), (0, 0), (0, 160), (-200, 160)]),
    ('hexagon', [(round(150 * math.cos(math.radians(60 * k - 90))), round(150 * math.sin(math.radians(60 * k - 90))))
                 for k in range(6)]),
])
def test_quick_build_gatehouse_on_every_edge_with_thick_walls(name, perimeter):
    built = {}
    for edge in range(len(perimeter)):
        for th in (2, 4):
            q = QuickBuild(perimeter=perimeter, gate_edge=edge, wall_thickness=th, wall_height=10, tower_radius=32)
            P, _ = LY.plan_layout(_layout(preset='quick', quick=q))
            for it in P.items:
                if it.st.structure == 'gatehouse':
                    st = LY._clean(it.st)
                    key = st.model_dump_json()
                    if key not in built:
                        parts, _ = ST.build_structure(st)
                        built[key] = all(_single(p['_shape']) for p in parts)
    assert built and all(built.values())


def test_quick_build_narrows_the_gate_on_a_short_edge():
    # 9-module gate (72 mm) + 2-module walls do not fit between the towers: narrower gate instead of an error
    q = QuickBuild(perimeter=[(-80, -120), (80, -120), (80, 120), (-80, 120)], gate_edge=0, tower_radius=32, wall_height=10)
    P, _ = LY.plan_layout(_layout(preset='quick', quick=q))
    gate = next(it for it in P.items if it.st.structure == 'gatehouse')
    assert gate.st.width < 72 and any('Porta ristretta' in n for n in P.notes)
    parts, _ = ST.build_structure(LY._clean(gate.st))
    assert all(_single(p['_shape']) for p in parts)
    with pytest.raises(ValueError, match='Lato della porta troppo corto'):
        LY.plan_layout(_layout(preset='quick', quick=q.model_copy(update={'perimeter': [(-50, -120), (50, -120), (50, 120), (-50, 120)]})))


def test_small_crenellated_tower_carves_to_a_valid_solid():
    # radius 16, 8 courses, thick walls: ShapeUpgrade clean of the carved parapet returned an invalid solid
    for t in (2, 3):
        parts, _ = ST.build_structure(CastleStructureSettings(structure='round_tower', radius=16, height=8, thickness=t,
                                                              options={'hollow': True}))
        assert all(_single(p['_shape']) for p in parts)


@pytest.mark.parametrize('sid,kw', [('round_keep', dict(radius=16)), ('keep', dict(width=32)),
                                    ('keep', dict(width=48, thickness=4))])
def test_small_keeps_thin_their_walls_to_keep_the_halls(sid, kw):
    parts, notes = ST.build_structure(_st(sid, **kw))
    assert all(_single(p['_shape']) for p in parts)
    assert any('mura ridotte' in n for n in notes)


def test_keep_too_small_for_halls_raises_a_clear_error():
    with pytest.raises(ValueError, match='troppo piccolo'):
        ST.build_structure(_st('round_keep', radius=8))
