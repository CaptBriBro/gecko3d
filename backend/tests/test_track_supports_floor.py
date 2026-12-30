"""Supports always reach the floor (or the common plinth) and touch their deck.

Plan-level checks run on every example of every family (no CAD); the CAD checks build
the inclined coaster pieces and a train ramp with joint + mid-span supports and measure
the real B-rep: feet at z = 0, saddle gap ≤ seat fit, no penetration.
"""
import math

import pytest

from forma.cad.track import family, available_families, plan_layout, _support_jobs, _path, run_command
from forma.cad.track.examples import check_example, support_count
from forma.cad.track.heights import edit_heights, joint_heights
from forma.cad.track.support_plan import (stack_heights, plan_span_jobs, trim_to_budget, max_span, lower_track_below,
                                          span_stations, stack_parts)
from forma.domain.fits import resolve
from forma.domain.track import TrackLayoutItem

FITS = resolve(None, .25)
EXAMPLES = [(f.id, ex) for f in available_families() for ex in f.examples()]


def _items(ex):
    return [TrackLayoutItem.model_validate(i) for i in ex['items']]


def _stack_top(spec, height):
    n, r = stack_heights(spec, height, FITS)
    return spec.foot_height + (r or 0) + n * spec.step + spec.head_height


@pytest.mark.parametrize('fid,ex', EXAMPLES, ids=[f'{f}-{e["id"]}' for f, e in EXAMPLES])
def test_example_supports_rest_on_floor_and_reach_deck(fid, ex):
    fam = family(fid)
    spec = fam.support_spec()
    items = _items(ex)
    plan = plan_layout(fam, items, ex['elevation'])
    poses = [tuple(p['start']) for p in plan['pieces']] + [tuple(plan['pieces'][-1]['end'])]
    for x, y, lv, yaw in _support_jobs(fam, poses, .25):
        z = next(p[2] for p in poses if abs(p[0] - x) < 1e-6 and abs(p[1] - y) < 1e-6)
        if isinstance(lv, int):
            assert abs(lv * spec.step - z) < 1e-6           # foot at 0, cradle floor at the deck
        else:
            assert lv['base'] == 0 and abs(_stack_top(spec, lv['height']) - z) < 1e-6
    # mid-span stations: never above a lower stretch, within the 140-part budget
    paths = [_path(fam, i.piece, i.path)[1] for i in items]
    jobs, _ = plan_span_jobs(fam, plan, paths, max_span(fam), 0., FITS)
    for j in jobs:
        assert not lower_track_below(fam, plan, plan['closed'], j['point'], _arc(plan, j))
    fixed = len(items) + support_count(fam, ex) + (8 if ex['vehicle'] else 0)
    kept, _ = trim_to_budget(jobs, 140 - fixed)
    assert fixed + sum(j['parts'] for j in kept) <= 140


def _arc(plan, job):
    from forma.cad.track.support_plan import _plan_arrays
    _, _, starts = _plan_arrays(plan)
    i, k, m = job['index'], job['k'], job['m']
    return starts[i] + (starts[i + 1] - starts[i]) * k / (m + 1)


def test_inclined_coaster_pieces_get_midspan_stations():
    fam = family('coaster')
    for pid in ('lift_2', 'drop_2', 'hill_up', 'airtime_hill', 'lift_4', 'curve_lift_90', 'helix'):
        path = _path(fam, pid, None)[1]
        assert span_stations(path, 100., max_span(fam)), pid
    assert not span_stations(_path(fam, 'straight_m', None)[1], 0., max_span(fam))   # on the floor: none
    assert span_stations(_path(fam, 'straight_xl', None)[1], 50., max_span(fam))     # long and raised
    assert not span_stations(_path(fam, 'loop', None)[1], 0., max_span(fam))


def test_crossing_examples_skip_stations_over_lower_track():
    fam = family('coaster')
    for ex in fam.examples():
        if not check_example(fam, ex)['crossings']:
            continue
        items = _items(ex)
        plan = plan_layout(fam, items, ex['elevation'])
        paths = [_path(fam, i.piece, i.path)[1] for i in items]
        jobs, _ = plan_span_jobs(fam, plan, paths, max_span(fam), 0., FITS)
        spec = fam.support_spec()
        reach = fam.deck_width / 2 + spec.foot / 2 + 4
        for j in jobs:
            x, y, z = j['point']
            for k, p in enumerate(plan['pieces']):
                if abs(k - j['index']) <= 1:
                    continue
                for q in p['points']:
                    assert not (math.hypot(q[0] - x, q[1] - y) < reach - 1 and q[2] < z - 1), (ex['id'], j)


def test_off_grid_heights_get_exact_filler():
    spec = family('coaster').support_spec()   # step 25
    assert stack_heights(spec, 50., FITS) == (1, None)
    n, r = stack_heights(spec, 60., FITS)       # 12.5 + 22.5 filler + 12.5 + ... = 60
    assert abs(_stack_top(spec, 60.) - 60.) < 1e-9 and r is not None
    n, r = stack_heights(spec, 52., FITS)       # 2 mm remainder too thin → one riser becomes 27 mm
    assert n == 0 and abs(r - 27.) < 1e-9 and abs(_stack_top(spec, 52.) - 52.) < 1e-9
    with pytest.raises(ValueError, match='base dei sostegni'):
        stack_heights(spec, 10., FITS)


def test_plinth_puts_every_foot_on_it():
    fam = family('train')
    ex = next(e for e in fam.examples() if e['id'] == 'simple_oval')
    up = edit_heights(fam, _items(ex), 0., joints=None, delta=3)       # whole oval at 60 mm
    items = [TrackLayoutItem.model_validate(i) for i in up['items']]
    plan = plan_layout(fam, items, up['elevation'])
    poses = [tuple(p['start']) for p in plan['pieces']]
    jobs = _support_jobs(fam, poses, .25, base=30.)
    assert jobs and all(lv == dict(height=30., base=30.) for _, _, lv, _ in jobs)
    parts = stack_parts(fam.support_spec(), 30., .25, FITS, base=30.)
    assert parts[0]['position'][2] == 30.
    assert abs(parts[-1]['position'][2] + fam.support_spec().head_height - 60.) < 1e-9


def test_raise_one_joint_on_train_oval_stays_valid():
    fam = family('train')
    ex = next(e for e in fam.examples() if e['id'] == 'simple_oval')
    r = edit_heights(fam, _items(ex), 0., joints=[1], delta=1)
    assert r['closed'] and r['plan']['closed']
    assert r['heights'][1] == fam.height_step and r['heights'][0] == 0 and r['heights'][2] == 0
    new = dict(ex, items=r['items'], elevation=r['elevation'])
    assert check_example(fam, new)['issues'] == []
    items = [TrackLayoutItem.model_validate(i) for i in r['items']]
    assert [round(_path(fam, i.piece, i.path)[1].rise, 6) for i in items[:2]] == [20., -20.]
    plan = plan_layout(fam, items, r['elevation'])
    paths = [_path(fam, i.piece, i.path)[1] for i in items]
    jobs, _ = plan_span_jobs(fam, plan, paths, max_span(fam), 0., FITS)
    assert {j['index'] for j in jobs} == {0, 1}                          # the two new slopes


def test_level_all_removes_ramps():
    fam = family('train')
    ex = next(e for e in fam.examples() if e['id'] == 'station_bridge')
    r = edit_heights(fam, _items(ex), 0., level=40.)
    assert set(r['heights']) == {40.}
    items = [TrackLayoutItem.model_validate(i) for i in r['items']]
    assert all(abs(_path(fam, i.piece, i.path)[1].rise) < 1e-9 for i in items)
    assert joint_heights(fam, items, r['elevation']) == r['heights']


def test_height_edit_errors_are_italian():
    fam = family('train')
    ex = next(e for e in fam.examples() if e['id'] == 'simple_oval')
    with pytest.raises(ValueError, match='pendenza'):
        edit_heights(fam, _items(ex), 0., joints=[2], delta=4)
    with pytest.raises(ValueError, match='pavimento'):
        edit_heights(fam, _items(ex), 0., joints=[1], delta=-1)


# ---------------------------------------------------------------------------
# CAD: real B-rep of feet and saddles
# ---------------------------------------------------------------------------
def _world(p):
    s = p['_shape']
    rz = p['rotation'][2]
    if rz:
        s = s.rotate((0, 0, 0), (0, 0, 1), math.degrees(rz))
    return s.translate(tuple(p['position']))


def _check_supports(parts, clearance):
    track = [_world(p) for p in parts if p.get('mechanical_role') == 'track']
    feet = [p for p in parts if p.get('mechanical_role') == 'support_foot'
            or p.get('name') == 'Sostegno basso con sella']
    assert all(p.get('mechanical_role', '').startswith('support') or p.get('mechanical_role') == 'track' for p in parts)
    assert feet
    for p in feet:
        assert abs(_world(p).BoundingBox().zmin) < 1e-6, p['name']
    heads = [p for p in parts if p.get('mechanical_role') in ('support_head', 'support_saddle')]
    for p in heads:
        h = _world(p)
        gap = min(h.distance(t) for t in track)
        common = [h.intersect(t) for t in track]
        inter = sum(c.Volume() for c in common)
        assert gap <= clearance + .02, (p['name'], gap)
        if p.get('mechanical_role') == 'support_saddle':
            assert inter <= .02, (p['name'], inter)
        else:
            # joint cradles: the floor is exactly at the deck underside (ramps are level over the cradle)
            assert inter <= .02, (p['name'], inter)
    return heads


@pytest.mark.parametrize('pid,elev', [('lift_2', 0), ('drop_2', 50), ('hill_up', 0), ('airtime_hill', 0),
                                      ('banked_45', 50), ('curve_lift_90', 0)])
def test_coaster_inclined_piece_cad_supports(pid, elev):
    parts, notes = run_command(dict(kind='modular_track', family='coaster', piece=pid, elevation=elev, supports=True))
    heads = _check_supports(parts, resolve(None, .25).get('seat'))
    assert any('sella' in p['name'] for p in heads), notes


def test_train_ramp_cad_supports_and_joints_mode():
    parts, _ = run_command(dict(kind='modular_track', family='train', piece='ramp_up_2', elevation=20, supports=True))
    heads = _check_supports(parts, resolve(None, .25).get('seat'))
    assert any('sella' in p['name'] for p in heads)
    parts, _ = run_command(dict(kind='modular_track', family='train', piece='ramp_up_2', elevation=20, supports=True,
                                support_mode='joints'))
    assert not any('sella' in p['name'] for p in parts)
