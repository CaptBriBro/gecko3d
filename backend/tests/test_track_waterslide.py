"""Waterslide family: catalogue, exact pieces, water-direction joints, towers, riders, full slide."""
import math

import cadquery as cq
import pytest

from forma.cad.track import run_command, catalog, family, plan_layout
from forma.cad.track.families import waterslide as W
from forma.cad.track.path import end_pose
from forma.domain.track import TrackPath, TrackLayoutItem, TrackLayoutSettings

FAM = 'waterslide'
STEP = 30.
_PIECES = {p.id: p for p in family(FAM).pieces()}


def _world(part):
    s = part['_shape']
    x, y, z = part['position']
    return s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), math.degrees(part['rotation'][2])).translate(cq.Vector(x, y, z))


def _overlap(a, b):
    return a.xmin < b.xmax and b.xmin < a.xmax and a.ymin < b.ymax and b.ymin < a.ymax and a.zmin < b.zmax and b.zmin < a.zmax


def _clashes(parts, limit=.5):
    ws = [_world(p) for p in parts]
    bbs = [w.BoundingBox() for w in ws]
    out = []
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            if _overlap(bbs[i], bbs[j]):
                v = ws[i].intersect(ws[j]).Volume()
                if v > limit:
                    out.append((parts[i]['name'], parts[j]['name'], round(v, 2)))
    return out


# --- catalogue ------------------------------------------------------------------
def test_catalogue_contents():
    cat = catalog(FAM)[0]
    assert cat['height_step'] == STEP and cat['support_style'] == 'tower'
    assert cat['deck_width'] == W.DECK
    pieces = cat['pieces']
    assert len(pieces) >= 22
    groups = {p['group'] for p in pieces}
    assert {'Partenza e arrivo', 'Discese', 'Curve', 'Elica', 'Speciali', 'Adattatori'} <= groups
    ids = [p['id'] for p in pieces]
    assert len(ids) == len(set(ids))
    for p in pieces:
        assert p['label'] and p['description']
        # level ends, height difference a multiple of the step; slides never climb
        assert abs(p['end'][2] / STEP - round(p['end'][2] / STEP)) < 1e-9
        assert p['end'][2] <= 0
    ends = {tuple(p['ends']) for p in pieces}
    assert ('none', 'male') in ends and ('female', 'none') in ends
    assert ('male', 'male') in ends and ('female', 'female') in ends
    assert sum(p['options'].get('style') == 'tube' for p in pieces) >= 4
    assert len([v for v in cat['vehicles'] if v['role'] == 'lead']) >= 3
    assert len([v for v in cat['vehicles'] if v['role'] == 'module']) >= 2


# --- every piece ------------------------------------------------------------------
@pytest.mark.parametrize('pid', list(_PIECES))
def test_piece_is_one_valid_solid(pid):
    piece = _PIECES[pid]
    rise = TrackPath.model_validate(piece.path).rise
    elevation = max(STEP, -rise)
    parts, _ = run_command(dict(kind='modular_track', family=FAM, piece=pid, elevation=elevation, supports=False))
    assert len(parts) == 1
    s = parts[0]['_shape']
    assert s.isValid() and len(s.Solids()) == 1 and s.Volume() > 1e4
    bb = s.BoundingBox()
    # nothing below the lower seat (banking rolls about the channel centre)
    assert bb.zmin >= min(0., rise) - 1e-3
    assert parts[0]['position'][2] == pytest.approx(elevation)
    e = end_pose(TrackPath.model_validate(piece.path))
    assert abs((elevation + e.z) / STEP - round((elevation + e.z) / STEP)) < 1e-9


def test_piece_below_floor_is_refused():
    with pytest.raises(ValueError):
        run_command(dict(kind='modular_track', family=FAM, piece='drop_2', elevation=30, supports=False))


def test_wave_is_in_the_catalogue_path():
    from forma.cad.track.path import frames
    path = TrackPath.model_validate(_PIECES['wave_drop'].path)
    assert path.wave > 0 and 'wave' not in _PIECES['wave_drop'].options
    fr = W.slide_frames(frames(path), path)
    assert end_pose(path).z == pytest.approx(-60)
    assert any(f.t[2] > 0.02 for f in fr)            # a real hump: the slide climbs


# --- joints ---------------------------------------------------------------------------
def _pair(items, elevation=30):
    cmd = dict(kind='track_layout', family=FAM, elevation=elevation, supports=False, items=[dict(piece=i) for i in items])
    return run_command(cmd)[0]


@pytest.mark.parametrize('items', [('straight_s', 'straight_s'), ('tube_straight', 'tube_straight')])
def test_joint_male_inside_female_without_step(items):
    parts = _pair(items)
    a, b = (_world(p) for p in parts)
    # the upstream tongue sits inside the downstream recess, the dovetail key in its socket
    assert a.intersect(b).Volume() < 1e-3
    x = _PIECES[items[0]].path['length']
    z0 = 30 + W.FLOOR
    # floor of the upstream tongue over the recess, then of the downstream piece: same level
    assert a.isInside(cq.Vector(x + 3, 0, z0 - .25)) and not a.isInside(cq.Vector(x + 3, 0, z0 + .05))
    assert not b.isInside(cq.Vector(x + 3, 0, z0 + .05))
    xb = x + W.REACH + .25 + 1.5
    assert b.isInside(cq.Vector(xb, 0, z0 - .25)) and not b.isInside(cq.Vector(xb, 0, z0 + .05))
    # the tongue protrudes beyond the joint plane, the downstream wall is reinforced there
    assert a.BoundingBox().xmax > x + W.REACH - .5


def test_joint_seats_are_flat_and_level():
    parts, _ = run_command(dict(kind='modular_track', family=FAM, piece='curve_90_l', elevation=60, supports=False))
    s = parts[0]['_shape']
    # flat underside of the start seat at z = 0, as wide as the cradle
    for y in (-W.DECK / 2 + 2, 0, W.DECK / 2 - 2):
        assert s.isInside(cq.Vector(6, y, .3))
        assert not s.isInside(cq.Vector(6, y, -.3))


def test_full_layouts_have_no_interference():
    layout = dict(kind='track_layout', family=FAM, elevation=210, vehicle=True, items=[dict(piece=p) for p in (
        'start_tower', 'open_to_tube', 'tube_drop', 'tube_curve_90_r', 'tube_to_open', 'curve_180_l', 'wave_drop', 'drop_1', 'splash_pool')])
    parts, notes = run_command(layout)
    assert sum(p['mechanical_role'].startswith('support') for p in parts) >= 10
    assert _clashes(parts) == []


# --- supports -------------------------------------------------------------------------
def test_tower_supports():
    spec = family(FAM).support_spec()
    assert spec.style == 'tower' and spec.step == STEP and spec.cradle_width == family(FAM).deck_width
    assert spec.cradle_length < 2 * W.SEAT_L
    for levels in (1, 3):
        parts, _ = run_command(dict(kind='track_support', family=FAM, levels=levels))
        assert len(parts) == levels + 1
        assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in parts)
        top = max(_world(p).BoundingBox().zmax for p in parts if p['mechanical_role'] == 'support_head')
        assert top >= levels * STEP


# --- vehicles -------------------------------------------------------------------------
@pytest.mark.parametrize('lead', ['ring_rider', 'raft_duo', 'sled_mat'])
def test_vehicles_fit_the_channel(lead):
    mod = 'raft_trailer' if lead == 'ring_rider' else 'ring_trailer'
    parts, _ = run_command(dict(kind='track_vehicle', family=FAM, style=lead, module_style=mod, modules=2))
    assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in parts)
    roles = [p['mechanical_role'] for p in parts]
    assert roles.count('vehicle_coupler') == 2 and 'vehicle_rider' in roles
    lead_x = _world(parts[0]).BoundingBox().center.x
    others = [_world(p).BoundingBox().center.x for p in parts if p['mechanical_role'] == 'vehicle']
    assert lead_x == max(others) and len(others) == 3          # lead in front (+X), modules behind
    for p in parts:
        bb = _world(p).BoundingBox()
        assert abs(bb.ymin) < W.RI - .5 and abs(bb.ymax) < W.RI - .5
        assert bb.zmin > W.FLOOR
    # placed in a straight piece long enough, nothing touches the trough
    track, _ = run_command(dict(kind='modular_track', family=FAM, piece='straight_m', supports=False,
                                path=dict(length=400)))
    for p in parts:
        x, y, z = p['position']
        p['position'] = [x + 250, y, z]
    assert _clashes(track + parts, limit=.01) == []


# --- full slide through the mechanical service ----------------------------------------
def test_slide_through_mechanical_service_meshes():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    items = [TrackLayoutItem(piece=p) for p in ('start_tower', 'drop_2', 'curve_90_l', 'helix_2_l', 'drop_1', 'splash_pool')]
    cmd = TrackLayoutSettings(family=FAM, items=items, elevation=180, vehicle=True)
    plan = plan_layout(family(FAM), items, 180)
    assert plan['pieces'][-1]['start'][2] == pytest.approx(0)
    r = MechanicalService().execute(Project(), cmd)
    assert all(o['type'] == 'track_part' for o in r.objects)
    assert sum(o['mechanical_role'].startswith('support') for o in r.objects) >= 10
    report = build(r.objects)
    assert not report['errors'], report['errors']
    assert len(report['meshes']) == len(r.objects)


# --- run simulation of every curated example -----------------------------------------
def _examples():
    from forma.cad.track.families.waterslide_examples import EXAMPLES
    return EXAMPLES


@pytest.mark.parametrize('ex', _examples(), ids=lambda e: e['id'])
def test_every_example_runs_to_the_pool(ex):
    """Every course reaches the pool with water-lubricated friction (0.03-0.05), riders never leave the channel."""
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    items = [{'piece': p} for p in ex['items']]
    for mu, coll in ((None, True), (.03, False), (.05, False)):
        r = simulate(TrackSimRequest(family=FAM, items=items, elevation=ex['elevation'], friction=mu, collisions=coll))
        errors = [i['message'] for i in r['issues'] if i['severity'] == 'error']
        assert r['summary']['errors'] == 0, (mu, errors[:5])
        v = r['profile']['v']
        assert min(v[1:-1]) > 0 and max(v) > 500


def test_raft_rides_the_straight_drop():
    """Regression: with contacts at the very ends the 78 mm raft sank into the round channel on
    every gentle crest (two-point model); balanced contacts (b / sqrt 2) keep it clear."""
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    items = [{'piece': p} for p in ('start_tower', 'drop_1', 'drop_2', 'splash_pool')]
    from forma.cad.track import catalog
    ex = next(e for e in catalog(FAM)[0]['examples'] if e['id'] == 'straight_drop')
    r = simulate(TrackSimRequest(family=FAM, items=items, elevation=ex['elevation'], train=dict(style='raft_duo', modules=0), max_steps=40))
    assert r['summary']['errors'] == 0, [i['message'] for i in r['issues'] if i['severity'] == 'error'][:3]



def _example_ids():
    return [e['id'] for e in catalog(FAM)[0]['examples']]


@pytest.mark.parametrize('lead,modules,style', [
    ('ring_rider', 2, 'ring_trailer'),
    ('raft_duo', 0, None),
    ('raft_duo', 2, 'raft_trailer'),
    ('sled_mat', 0, None),
    ('sled_mat', 2, None),
])
def test_every_lead_rides_every_example(lead, modules, style):
    """Every waterslide rider (flangeless: it shifts and climbs the round wall, and floats a
    little sideways in curves) runs every example without touching the channel or tube."""
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    bad = {}
    for ex in catalog(FAM)[0]['examples']:
        train = dict(style=lead, modules=modules)
        if style:
            train['module_style'] = style
        r = simulate(TrackSimRequest(family=FAM, items=ex['items'], elevation=ex['elevation'], train=train, max_steps=60))
        if r['summary']['errors']:
            bad[ex['id']] = [i['message'][:90] for i in r['issues'] if i['severity'] == 'error'][:2]
    assert not bad, bad
