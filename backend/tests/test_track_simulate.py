"""Vehicle run simulator ("Simula marcia") and fit check ("Prova di montaggio")."""
import math

import numpy as np
import pytest

from forma.cad.track import family
from forma.cad.track.sim_kinematics import CarKin, Coupler
from forma.cad.track.sim_space import Line, euler_zyx, TrackMesh
from forma.cad.track.simulate import Poser, simulate, fit_check
from forma.domain.track import TrackLayoutItem
from forma.domain.track_sim import TrackSimRequest, TrackFitRequest


def _car(k, front, rear, a=12., z=20.):
    """Synthetic two-axle car with pin pivots ``a`` mm beyond its axles."""
    c = CarKin(index=k, vid='x', label=f'carro {k}', role='lead' if k == 0 else 'module', front=front, rear=rear,
               lane=0., contact=0., bbox=(rear - a, front + a, -10, 10, 0, 30))
    c.front_pivot = np.array([front + a, 0., z]) if k else None
    c.rear_pivot = np.array([rear - a, 0., z])
    c.coupler = Coupler() if k else None
    return c


def _train(n=3, wb=60., a=12.):
    cars, x = [], 0.
    for k in range(n):
        cars.append(_car(k, x + wb / 2, x - wb / 2, a))
        x -= wb + 2 * a
    return cars


def _line(*items):
    return Line.from_layout(family('train'), [TrackLayoutItem(**i) if isinstance(i, dict) else TrackLayoutItem(piece=i) for i in items], 0)[0]


def test_straight_train_has_zero_coupler_angles_and_coincident_pivots():
    line = _line('straight_240', 'straight_240', 'straight_240')
    cars = _train()
    ps = Poser(line, cars).place(500.)
    for k in range(1, len(cars)):
        rel = ps[k - 1].R.T @ ps[k].R
        assert np.allclose(euler_zyx(rel), 0, atol=1e-6)
        assert np.linalg.norm(ps[k - 1].world(cars[k - 1].rear_pivot) - ps[k].world(cars[k].front_pivot)) < 1e-3
    # axles exactly on the centreline
    for c, p in zip(cars, ps):
        for x in (c.front, c.rear):
            w = p.world([x, 0, 0])
            _, du, dv = line.project(w[None], p.sB + (x - c.rear))
            assert abs(du[0]) < 1e-6 and abs(dv[0]) < 1e-6


def test_curve_coupler_yaw_matches_chord_geometry():
    R, wb, a = 180., 60., 12.
    path = dict(turn=90, radius=R)
    line = _line(*[dict(piece='curve_r1_90', path=path)] * 4)   # full circle
    cars = _train(2, wb, a)
    ps = Poser(line, cars).place(300.)
    yaw = euler_zyx(ps[0].R.T @ ps[1].R)[0]
    rc = math.sqrt(R * R - (wb / 2) ** 2)              # chord midpoint radius
    expected = 2 * math.degrees(math.atan((wb / 2 + a) / rc))
    assert yaw < 0   # left curve: the trailing car still points to the right of the leader
    assert abs(yaw) == pytest.approx(expected, abs=.05)
    # identical cars on a circle: pin pivots meet exactly
    assert np.linalg.norm(ps[0].world(cars[0].rear_pivot) - ps[1].world(cars[1].front_pivot)) < .02


def test_crest_underside_sag_formula():
    L, wave, b = 400., 30., 40.
    line = _line('straight_240', dict(piece='straight_240', path=dict(length=L, wave=wave)), 'straight_240')
    car = _car(0, b, -b)
    s_top = 240. + L / 2
    pose = Poser(line, [car]).place(s_top + b)[0]
    top = line.at(s_top)[0]
    rise = pose.local(top)[2]                            # track above the chord at mid wheelbase
    # hump z = wave * sin^2(pi x / L): the supports at +-b sit wave * sin^2(pi b / L) below the top
    assert rise == pytest.approx(wave * math.sin(math.pi * b / L) ** 2, rel=.01)
    R = L * L / (2 * math.pi ** 2 * wave)                # vertical radius at the top: classic sag b^2 / 2R
    assert rise == pytest.approx(b * b / (2 * R), rel=.05)


def test_hitched_follower_keeps_track_lateral_on_banked_curve():
    """Modules hanging from a pivot on the centreline with their support in an offset lane
    (car family) must sit on the banked deck: their up axis is the track normal."""
    line = Line.from_layout(family('car'), [TrackLayoutItem(piece=p) for p in ['banked_90'] * 4], 0)[0]
    lead = _car(0, 30, -30)
    lead.lane = -20.
    lead.rear_pivot = np.array([-45., 0., 12.])
    trailer = _car(1, -60, -100)
    trailer.lane, trailer.hitch_front, trailer.front_pivot = -20., True, np.array([-45., 0., 12.])
    trailer.rear = trailer.front = -100.
    for s in (line.length * .3, line.length * .55):
        ps = Poser(line, [lead, trailer]).place(s)
        _, _, u, _ = line.eval(ps[1].sB)
        assert float(ps[1].R[:, 2] @ u[0]) > math.cos(math.radians(1.5))
        # cars on a bank turn about the world vertical: the pin sees yaw plus pitch ~ yaw * sin(bank)
        yaw, pitch, roll = euler_zyx(ps[0].R.T @ ps[1].R)
        assert abs(yaw) > 3 and abs(pitch) < abs(yaw), (yaw, pitch, roll)
        # the support of the trailer sits in its lane on the deck
        W = ps[1].world([trailer.rear, trailer.lane, 0])
        _, du, dv = line.project(W[None], ps[1].sB)
        assert abs(du[0] - trailer.lane) < .05 and abs(dv[0]) < .05


def test_track_mesh_signed_distance():
    tri = np.array([[[0, 0, 0], [10, 0, 0], [0, 10, 0]], [[10, 0, 0], [10, 10, 0], [0, 10, 0]]], float)
    m = TrackMesh(tri, np.zeros(2, int), [(0, 'piano')])
    d, who = m.query(np.array([[3., 3., 1.], [3., 3., -.5], [30., 30., 0.]]), upper=3.)
    assert d[0] == pytest.approx(1.) and d[1] == pytest.approx(-.5) and math.isinf(d[2])
    assert who[0] == 0 and who[2] == -1


OVAL_TRAIN = ['straight_240', 'curve_r1_90', 'curve_r1_90', 'straight_240', 'curve_r1_90', 'curve_r1_90']
OVAL_CAR = ['straight_m', 'curve_90', 'curve_90', 'straight_m', 'curve_90', 'curve_90']


@pytest.mark.parametrize('fam, items', [('train', OVAL_TRAIN), ('car', OVAL_CAR)])
def test_closed_oval_runs_without_errors(fam, items):
    r = simulate(TrackSimRequest(family=fam, items=[{'piece': p} for p in items], train={'modules': 2}))
    s = r['summary']
    assert r['closed'] and s['errors'] == 0, [i['message'] for i in r['issues'] if i['severity'] == 'error']
    assert s['collision_checked'] and len(r['steps']) > 100
    assert len(r['steps'][0]['cars']) == 3 and len(r['steps'][0]['cars'][0]) == 7
    q = np.array(r['steps'][10]['cars'][0][3:])
    assert np.linalg.norm(q) == pytest.approx(1, abs=1e-3)
    assert r['track_objects'] and r['vehicle']['objects']
    ids = {o['id'] for o in r['vehicle']['objects']}
    assert all(set(c['part_ids']) <= ids for c in r['vehicle']['cars'])
    assert len(r['profile']['s']) == len(r['profile']['z']) == len(r['profile']['v'])
    # second run: pieces, meshes and train come from the caches (simulation only)
    again = simulate(TrackSimRequest(family=fam, items=[{'piece': p} for p in items], train={'modules': 2}))
    assert again['summary']['seconds'] < 15


def test_tight_curve_flags_long_cars():
    """R 40 mm curves: the coaches cannot follow (drawbars, flanges). (R 60 only warns since
    the drawbar redesign: yaw up to ~115 deg against 60 / 120.)"""
    tight = dict(piece='curve_r1_90', path=dict(turn=90, radius=40))
    r = simulate(TrackSimRequest(family='train', items=[{'piece': 'straight_240'}, tight, tight, {'piece': 'straight_240'}],
                                 train={'modules': 2}, collisions=False))
    kinds = {i['kind'] for i in r['issues'] if i['severity'] in ('error', 'warning')}
    assert r['summary']['errors'] > 0
    assert kinds & {'aggancio', 'scartamento', 'ingombro'}


def test_car_loop_needs_speed():
    items = [{'piece': 'straight_m'}, {'piece': 'loop'}, {'piece': 'straight_m'}]
    slow = simulate(TrackSimRequest(family='car', items=items, train={'modules': 0}, speed=300, collisions=False))
    msgs = [i for i in slow['issues'] if i['kind'] == 'uscita dal binario' and 'stacca' in i['message']]
    assert msgs and slow['summary']['min_g'] < 0
    fast = simulate(TrackSimRequest(family='car', items=items, train={'modules': 0}, speed=2500, collisions=False))
    assert not [i for i in fast['issues'] if 'stacca' in i['message']]


def test_family_layout_rules_reach_simulation_and_layout_notes():
    """Hook ``layout_issues`` of ``car_simkin``: no trailers in the loop."""
    from forma.cad.track import _layout_rule_notes
    from forma.domain.track import TrackLayoutSettings
    items = [{'piece': 'straight_m'}, {'piece': 'loop'}, {'piece': 'straight_m'}]
    r = simulate(TrackSimRequest(family='car', items=items, train={'modules': 1}, speed=2500, collisions=False))
    rule = [i for i in r['issues'] if i['key'].startswith('regola:')]
    assert len(rule) == 1 and rule[0]['severity'] == 'error' and rule[0]['kind'] == 'aggancio'
    assert rule[0]['piece_index'] == 1 and rule[0]['track_s_to'] > rule[0]['track_s_from']
    alone = simulate(TrackSimRequest(family='car', items=items, train={'modules': 0}, speed=2500, collisions=False))
    assert not [i for i in alone['issues'] if i['key'].startswith('regola:')]
    notes = _layout_rule_notes(family('car'), TrackLayoutSettings(family='car', items=items))
    assert len(notes) == 1 and 'pezzo 2' in notes[0] and 'rimorchi' in notes[0]


def test_layout_rules_know_the_vehicle_and_keep_old_hooks(monkeypatch):
    """The simulator passes the lead vehicle to ``layout_issues`` (truck kept out of the loop);
    a hook with the old two-argument signature still works."""
    items = [{'piece': 'straight_m'}, {'piece': 'loop'}, {'piece': 'straight_m'}]
    r = simulate(TrackSimRequest(family='car', items=items, train={'style': 'truck', 'modules': 0}, speed=2500, collisions=False))
    rule = [i for i in r['issues'] if i['key'].startswith('regola:')]
    assert len(rule) == 1 and rule[0]['piece_index'] == 1 and 'camion' in rule[0]['message'].lower()
    import types
    from forma.cad.track import sim_kinematics as SK
    old = types.SimpleNamespace(layout_issues=lambda ids, modules: [('warning', 0, f'{len(ids)}:{modules}')])
    monkeypatch.setattr(SK, 'family_hooks', lambda fid: old)
    assert SK.layout_rules('x', ['a', 'b'], 1, dict(lead='y')) == [('warning', 0, '2:1')]


def test_example_train_is_normalised():
    from forma.cad.track.examples import normalize
    base = dict(id='x', items=['straight_m'])
    assert normalize(base)['train'] is None
    assert normalize({**base, 'train': {'modules': 0}})['train'] == dict(style='auto', modules=0, module_style='auto', options={})
    t = normalize({**base, 'train': {'lead': 'coupe', 'modules': ['trailer', 'trailer']}})['train']
    assert t['style'] == 'coupe' and t['modules'] == 2 and t['module_style'] == 'trailer'


def test_coaster_underpowered_hill_stalls():
    try:
        family('coaster')
    except Exception:
        pytest.skip('famiglia coaster non disponibile')
    items = [{'piece': 'station'}, {'piece': 'straight_s'}, {'piece': 'airtime_hill'}, {'piece': 'straight_l'}]
    r = simulate(TrackSimRequest(family='coaster', items=items, train={'modules': 1}, launch_speed=200, collisions=False))
    stalls = [i for i in r['issues'] if i['kind'] == 'velocità' and i['severity'] == 'error']
    assert stalls and r['summary']['min_speed'] < 50
    assert stalls[0]['piece_label'] in {p['label'] for p in r['pieces']}


def test_descending_piece_recipe_regenerates():
    """Track objects of a descending piece carry a valid recipe (the browser meshes them
    with /cad/mesh; after a restart the server rebuilds the command)."""
    from forma.cad.track import run_command
    from forma.cad.track.simulate import _piece_parts
    parts, _, dump = _piece_parts(family('train'), TrackLayoutItem(piece='ramp_down_3'), 'auto', .25, True)
    assert dump['elevation'] > 0
    regen, _ = run_command(dump)
    assert len(regen) == len(parts)


def test_fit_check_on_a_straight():
    r = fit_check(TrackFitRequest(family='train', piece='straight_240', stations=3))
    assert r['ok'], r['messages']
    assert len(r['stations']) == 3
    assert all(c['wheels_ok'] for st in r['stations'] for c in st['cars'])


def test_simulate_endpoint(tmp_path):
    from fastapi.testclient import TestClient
    from forma.main import create_app
    with TestClient(create_app('sqlite://', tmp_path / 'no-frontend')) as c:
        c.headers['X-Forma-Token'] = c.get('/api/session').json()['token']
        body = dict(family='train', items=[{'piece': p} for p in OVAL_TRAIN], train={'modules': 1}, collisions=False, max_steps=50)
        r = c.post('/api/tracks/simulate', json=body, headers={'X-Progress-Id': 'sim-test'})
        assert r.status_code == 200, r.text
        j = r.json()
        assert len(j['steps']) <= 50 and j['summary']['closed']
        r = c.post('/api/tracks/fit', json=dict(family='train', piece='curve_r1_90', stations=2, exact=False))
        assert r.status_code == 200, r.text
        assert c.post('/api/tracks/simulate', json=dict(family='train', items=[{'piece': 'nope'}])).status_code == 422
        # pydantic errors keep FastAPI's shape, with Italian messages naming the field
        r = c.post('/api/tracks/simulate', json=dict(items=[], clearance='abc'))
        assert r.status_code == 422
        msgs = {e['type']: e['msg'] for e in r.json()['detail']}
        assert msgs['missing'] == 'family: campo obbligatorio mancante'
        assert msgs['too_short'].startswith('items: elementi insufficienti')
        assert msgs['float_parsing'] == 'clearance: deve essere un numero'
        r = c.post('/api/tracks/simulate', json=dict(family='train', items=[{'piece': 'straight_160'}], max_steps=1))
        assert r.status_code == 422 and 'deve essere almeno' in r.json()['detail'][0]['msg']
        r = c.post('/api/tracks/simulate', json=dict(family='waterslide', items=[{'piece': 'drop_1', 'path': dict(length=40, rise=-300)}]))
        assert r.status_code == 422 and 'pendenza massima' in r.json()['detail']    # route maps domain errors to 422


@pytest.mark.parametrize('path', [dict(length=300, offset=.5), dict(length=300, wave=.3), dict(turn=90, radius=180, bank=30)])
def test_builder_tube_and_sweep_are_sound(path):
    """Core builder: tubes keep pi r^2 L on (nearly) straight paths; sweeps keep the exact
    section (auxiliary spine matched in the normal plane)."""
    from forma.cad.track.builder import Body, polygon
    from forma.cad.track.path import frames
    from forma.domain.track import TrackPath
    fr = frames(TrackPath(**path))
    b = Body('t')
    b.tube('add', fr, 2.5, u=13., v=20., label='rotaia')
    L = sum(math.dist(a.at(13., 20.), c.at(13., 20.)) for a, c in zip(fr, fr[1:]))
    assert b.shape().Volume() == pytest.approx(math.pi * 2.5 ** 2 * L, rel=.01)
    s = Body('s')
    s.sweep('add', fr, polygon([(-10, 0), (10, 0), (10, 4), (-10, 4)]), 'piano')
    assert s.shape().Volume() == pytest.approx(80 * fr[-1].s, rel=.01)
