"""Robots: every piece is one solid, nothing overlaps, and seats follow the measures of the real parts."""
import math

import pytest

from forma.cad import robot as R
from forma.cad.robot.parts import PARTS
from forma.domain.robot import RobotSettings

PRESETS = {p['id']: p['settings'] for p in R.catalog()['presets']}


def world(p):
    s = p['_shape']
    for a, axis in zip(map(math.degrees, p['assembly_pose']['rotation']), ((1, 0, 0), (0, 1, 0), (0, 0, 1))):
        s = s.rotate((0, 0, 0), axis, a) if a else s
    return s.translate(tuple(p['position']))


def overlaps(parts, limit=.6):
    shapes = [world(p) for p in parts]
    boxes, bad = [s.BoundingBox() for s in shapes], []
    for i, a in enumerate(boxes):
        for j in range(i):
            b = boxes[j]
            if all(getattr(a, k + 'min') < getattr(b, k + 'max') - .02 and getattr(b, k + 'min') < getattr(a, k + 'max') - .02 for k in 'xyz'):
                v = shapes[i].intersect(shapes[j]).Volume()
                if v > limit:
                    bad.append((parts[i]['name'], parts[j]['name'], round(v, 1)))
    return bad


def build(command):
    parts, notes = R.run_command(command)
    for p in parts:
        assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1, p['name']
    return parts, notes


@pytest.mark.parametrize('pid', PRESETS)
def test_presets_are_buildable_and_nothing_overlaps(pid):
    parts, notes = build(PRESETS[pid])
    assert overlaps(parts) == []
    roles = [p['robot_role'] for p in parts]
    want = dict(arm=dict(servo=5, link=3, finger=1, base=1, disc=1), turntable=dict(base=1, disc=1, motor=1), drone=dict(board=1, battery=1), walker=dict(body=3, board=2, battery=1))[PRESETS[pid]['model']]
    assert {k: roles.count(k) for k in want} == want
    assert roles.count('propeller') == roles.count('motor') or 'propeller' not in roles


@pytest.mark.parametrize('pose', [[90, 90, 90, 90, 60], [-90, -90, -90, -90, 0], [0, 0, 90, -90, 90], [0, 60, -90, 90, 30]])
def test_arm_reaches_the_ends_of_its_travel(pose):
    parts, _ = build(dict(model='arm', arm=dict(pose=pose)))
    near = [b for b in overlaps(parts) if not {'Base', 'Disco con spalla', 'MG996R · base'} & set(b[:2])]      # fully folded it does meet its own base
    assert near == []


@pytest.mark.parametrize('legs', [4, 6, 8])
def test_legs_swing_without_touching(legs):
    for swing in (-25, 25):
        for femur, tibia in ((60, -90), (-40, 0)):
            parts, _ = build(dict(model='walker', walker=dict(legs=legs, pose=[swing if legs < 8 else swing * .9, femur, tibia])))
            legs_only = [p for p in parts if 'Zampa' in p['name'] or 'zampa' in p['name'] or 'Piastra' in p['name'] or 'Ponte' in p['name'] or 'Colonnina' in p['name']]
            assert overlaps(legs_only) == []


@pytest.mark.parametrize('pid', [k for k, p in PARTS.items() if p.kind == 'servo'])
def test_every_servo_fits_everywhere(pid):
    build_ok = [dict(model='turntable', parts=dict(motor=dict(model=pid))), dict(model='walker', walker=dict(legs=4), parts=dict(servo=dict(model=pid))),
                dict(model='arm', parts={k: dict(model=pid) for k in ('base', 'shoulder', 'elbow', 'wrist', 'grip')})]
    for c in build_ok:
        parts, _ = build(c)
        assert overlaps(parts) == [], c['model']


def test_seats_follow_the_measures_of_the_user():
    mine = dict(length=24, width=13.5, ears=35, hole_x=29)
    a = R.plan(dict(model='walker'))
    parts, _ = build(dict(model='walker', parts=dict(servo=dict(model='mg90s', measures=mine))))
    assert overlaps(parts) == []
    b = R.plan(dict(model='walker', parts=dict(servo=dict(model='mg90s', measures=mine))))
    size = lambda p: next(x['size'] for x in p['printed'] if x['name'] == 'Zampa 1 · anca')
    assert size(b)[0] > size(a)[0] + 1
    servo = next(p for p in parts if p['name'] == 'MG90S · zampa 1 anca')
    assert servo['_shape'].BoundingBox().ylen == pytest.approx(13.5, abs=.01) and servo['manufacturing_reference']


@pytest.mark.parametrize('c', [dict(model='turntable', parts=dict(motor=dict(model='nema17', measures=dict(height=48)))), dict(model='turntable', turntable=dict(diameter=200, ball=10, holes=8)),
                               dict(model='arm', parts=dict(base=dict(model='nema17'))), dict(model='arm', parts=dict(base=dict(model='28byj48'))),
                               dict(model='drone', drone=dict(split_arms='yes')), dict(model='drone', drone=dict(split_arms='yes', motors=6)), dict(model='drone', drone=dict(split_arms='yes', legs=0), parts=dict(motor=dict(model='m1404'))),
                               dict(model='drone', parts=dict(motor=dict(model='m8520'), fc=dict(model='fc20'), battery=dict(model='lipo_small'))),
                               dict(model='walker', boards=[], walker=dict(joints=2, legs=8)), dict(model='walker', boards=[dict(model='esp32_devkit')] * 3, parts=dict(battery=dict(model='lipo_mid'))), dict(model='walker', parts=dict(servo=dict(model='mg996r')))])
def test_variants(c):
    parts, _ = build(c)
    assert overlaps(parts) == []


def test_propellers_never_cross():
    for motors in (4, 6):
        for prop in (60, 129, 250):
            parts, _ = R.run_command(dict(model='drone', drone=dict(motors=motors, propeller=prop)))
            at = [p['position'] for p in parts if p['robot_role'] == 'propeller']
            for i, a in enumerate(at):
                assert all(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5 > prop + 3 for b in at[:i])


def test_print_layout_lies_flat_and_apart():
    for pid in ('arm', 'hexapod', 'drone5', 'turntable'):
        parts, _ = build({**PRESETS[pid], 'layout': 'print'})
        assert not any(p.get('manufacturing_reference') for p in parts) and overlaps(parts) == []
        assert all(abs(world(p).BoundingBox().zmin) < 1e-3 for p in parts)


def test_wrong_parts_and_measures_are_refused():
    for bad in (dict(parts=dict(shoulder=dict(model='nema17'))), dict(parts=dict(shoulder=dict(model='sg90', measures=dict(pippo=1)))), dict(parts=dict(shoulder=dict(model='sg90', measures=dict(ears=10)))), dict(parts=dict(shoulder=dict(model='boh')))):
        with pytest.raises(ValueError):
            RobotSettings.model_validate(dict(model='arm', **bad))


def test_scene_group_is_rebuilt_from_its_recipe():
    from forma.cad.track import store
    parts, _ = R.generate(RobotSettings(model='turntable'))
    recipe = parts[1]['track_recipe']
    want = store.shape_for(recipe).Volume()
    again = store._regenerate(recipe['command'], recipe['explicit'])[1].Volume()
    assert again == pytest.approx(want)


def test_endpoints():
    from fastapi.testclient import TestClient

    from forma.main import app
    with TestClient(app, headers={'x-forma-token': app.state.session_token}) as http:
        cat = http.get('/api/robots/catalog').json()
        assert {p['settings']['model'] for p in cat['presets']} == {'arm', 'turntable', 'walker', 'drone'}
        assert http.post('/api/robots/plan', json=dict(model='walker')).json()['part_count'] > 30
        assert http.post('/api/robots/plan', json=dict(model='arm', parts=dict(elbow=dict(model='boh')))).status_code == 422


def play(a, b, way, step=.02, most=1.5):
    """How far ``b`` moves along ``way`` before it meets ``a``."""
    d = 0.
    while d < most and a.intersect(b.translate(tuple(d * v for v in way))).Volume() < 1e-3:
        d += step
    return d


@pytest.mark.parametrize('clearance', [.15, .35])
def test_the_chosen_clearance_is_really_there(clearance):
    from forma.cad.robot.joint import Servo
    from forma.cad.robot.parts import Got
    from forma.cad.robot.solid import Piece, Pose, build as make
    from forma.domain.robot import RealPart
    c = RobotSettings(model='walker', clearance=clearance)
    for pid in ('sg90', 'mg996r'):
        s = Servo(Got(RealPart(model=pid)), c)
        servo, cradle, fork = (make(p, {})['_shape'] for p in (s.bought('s', Pose()), s.cradle(Piece('c', 'c')), s.fork(Piece('f', 'f'))))
        for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
            assert play(cradle, servo, way) == pytest.approx(clearance, abs=.03), way
        for way in ((0, 1, 0), (0, -1, 0)):
            assert play(fork, servo, way) == pytest.approx(clearance, abs=.03), way           # horn in its channel
        assert play(fork, servo, (0, 0, 1)) == pytest.approx(.2, abs=.03)
        assert play(cradle, fork, (0, 0, 1)) == pytest.approx(.4, abs=.03)
        for k in range(1, 40):                                                                # the fork slides on from the side, horn already on
            moved = fork.translate((k, 0, 0))
            assert moved.intersect(servo).Volume() < 1e-3 and moved.intersect(cradle).Volume() < 1e-3
        for k in range(1, 30):                                                                # the servo drops in from the front
            body = servo.translate((0, 0, k))
            assert body.intersect(cradle).Volume() < 1e-3


def test_coupon_tries_every_seat_once():
    parts, _ = build(dict(model='arm', layout='coupon'))
    assert sorted(p['name'] for p in parts) == ['Provino culla MG90S', 'Provino culla MG996R', 'Provino forcella MG90S', 'Provino forcella MG996R']
    assert len(build(dict(model='drone', layout='coupon'))[0]) == 1 and len(build(dict(model='turntable', layout='coupon'))[0]) == 1


def test_small_holes_grow_and_the_arm_cannot_lift_off_its_base():
    a, b = (build(dict(model='walker', hole_extra=h))[0] for h in (0, .4))
    name = 'Ponte per le schede'
    assert next(p for p in b if p['name'] == name)['_shape'].Volume() < next(p for p in a if p['name'] == name)['_shape'].Volume()
    parts, _ = build(dict(model='arm'))
    disc, ring = (world(next(p for p in parts if p['name'] == n)) for n in ('Disco con spalla', 'Anello di tenuta'))
    assert play(ring, disc, (0, 0, 1)) == pytest.approx(.4, abs=.03)
    assert R.plan(dict(model='arm'))['steps']
