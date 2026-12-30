"""Robots that move by their program: joints carried by the parts, motors, PWM board, starting sketches."""
from math import cos, radians, sin

import pytest

from forma.cad.robot import _planned, _settings
from forma.cad.robot.solid import Pose, move, rig
from forma.domain.models import Project
from forma.firmware import robots
from forma.firmware.simulator import Bench
from test_firmware import circuit, needs_cxx, run, said, step, tool  # noqa: F401

PCA = ['esp.3V3 p.VCC', 'esp.GND p.GND a.GND', 'esp.GPIO8 p.SDA', 'esp.GPIO9 p.SCL', 'esp.5V p.V+ a.VCC']
VARIANTS = [dict(model='arm'), dict(model='arm', parts=dict(base=dict(model='nema17'))), dict(model='arm', parts=dict(base=dict(model='28byj48'))),
            dict(model='turntable'), dict(model='turntable', parts=dict(motor=dict(model='nema17'))), dict(model='turntable', parts=dict(motor=dict(model='mg996r'))),
            dict(model='walker'), dict(model='walker', walker=dict(legs=4)), dict(model='walker', walker=dict(legs=4, joints=2)), dict(model='walker', walker=dict(legs=8)),
            dict(model='drone'), dict(model='drone', drone=dict(motors=6)), dict(model='drone', parts=dict(motor=dict(model='m8520')))]
name = lambda c: '-'.join(str(v) for v in [c['model'], *c.get('walker', {}).values(), *c.get('drone', {}).values(), *(p['model'] for p in c.get('parts', {}).values())])


def about(p, a, deg):
    (x, y, z), c, s = a, cos(radians(deg)), sin(radians(deg))
    k = 1 - c
    r = Pose(((c + x * x * k, x * y * k - z * s, x * z * k + y * s), (y * x * k + z * s, c + y * y * k, y * z * k - x * s), (z * x * k - y * s, z * y * k + x * s, c + z * z * k)))
    return move(*p) * r * move(*(-v for v in p))


def moved(piece, angles):
    m = piece.pose
    for j in rig(piece)['joints']:
        m = m * about(j['pivot'], j['axis'], angles[j['id']] - j['angle'])
    return m


def scene(command):
    """The robot as the scene keeps it, without its solids."""
    c = _settings(command)
    base = dict(type='box', scale=[1, 1, 1], params=dict(width=1, depth=1, height=1), color='#888888', visible=True, cuts=[], mechanical_group='g', mechanical_recipe=c.model_dump(mode='json', exclude={'replace_group'}))
    return Project(cad_objects=[dict(base, id=f'p{i}', name=p.name, position=list(p.pose.t), rotation=[radians(v) for v in p.pose.euler], robot_rig=rig(p)) for i, p in enumerate(_planned(c).pieces)])


@pytest.mark.parametrize('a,b', [(dict(model='arm'), dict(arm=dict(pose=[40, -20, 50, 10, 60]))), (dict(model='turntable'), dict(turntable=dict(angle=70))),
                                 (dict(model='walker'), dict(walker=dict(pose=[20, 40, -60]))), (dict(model='walker', walker=dict(legs=4, joints=2)), dict(walker=dict(legs=4, joints=2, pose=[-20, 35, 0])))])
def test_turning_the_drawn_parts_gives_the_robot_drawn_in_the_other_pose(a, b):
    one, two = _planned(_settings(a)), _planned(_settings(a | b))
    angles, rise = {m['id']: m['angle'] for m in two.motors}, None
    assert len(one.pieces) == len(two.pieces) and any(m['angle'] != angles[m['id']] for m in one.motors)
    for p, q in zip(one.pieces, two.pieces):
        m = moved(p, angles)
        for v in list(p.points())[:8]:
            d = [x - y for x, y in zip(m(v), q.pose(v))]
            rise = d[2] if rise is None else rise                 # the drawing puts the feet back on the ground
            assert abs(d[0]) < .02 and abs(d[1]) < .02 and abs(d[2] - rise) < .02, p.name


@needs_cxx
def test_pwm_board_drives_a_servo_only_with_the_right_frequency_and_channel(run):  # noqa: F811
    code = '''#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
Adafruit_PWMServoDriver s(0x40), other(0x41);
void setup(){ Serial.begin(115200); Wire.begin(8, 9); Serial.printf("%d %d ", s.begin(), other.begin()); s.setPWMFreq(50); Serial.println(s.readPrescale()); s.writeMicroseconds(3, 500); delay(1000); s.writeMicroseconds(3, 2400); s.setPWM(0, 0, 4096); }
void loop(){ delay(10); }'''
    s = run(circuit(dict(p='pca9685', a='servo_mg90s'), PCA + ['p.CH3 a.PWM'], code))
    r = step(s, 900)
    assert '1 0 121' in r['serial'] and r['devices']['a']['angle'] == pytest.approx(0, abs=1)
    assert step(s, 300)['devices']['a']['angle'] == pytest.approx(108, abs=22)         # 600 degrees a second, no jump
    r = step(s, 600)
    assert r['devices']['a']['angle'] == pytest.approx(180, abs=1)
    s = run(circuit(dict(p='pca9685', a='servo_mg90s'), PCA + ['p.CH3 a.PWM'], code.replace('s.setPWMFreq(50)', 's.setPWMFreq(200)')))
    assert '50 Hz' in said(step(s, 900))


@needs_cxx
def test_servo_starts_where_told_and_two_servos_have_their_own_speed(run):  # noqa: F811
    code = '#include <ESP32Servo.h>\nServo a, b; void setup(){ a.attach(4, 500, 2400); b.attach(5, 500, 2400); a.write(120); b.write(120); } void loop(){ delay(10); }'
    s = run(circuit(dict(a='servo_mg90s', b='servo_mg996r'), ['esp.5V a.VCC b.VCC', 'esp.GND a.GND b.GND', 'esp.GPIO4 a.PWM', 'esp.GPIO5 b.PWM'], code, params=dict(a=dict(start=30), b=dict(start=30))))
    r = step(s, 100)['devices']
    assert r['a']['angle'] == pytest.approx(90, abs=8) and r['b']['angle'] == pytest.approx(65, abs=6)


STEP28 = ['esp.5V m.VCC', 'esp.GND m.GND', 'esp.GPIO4 m.IN1', 'esp.GPIO5 m.IN2', 'esp.GPIO6 m.IN3', 'esp.GPIO7 m.IN4']


@needs_cxx
@pytest.mark.parametrize('order,rpm,turns,note', [('4, 6, 5, 7', 10, 1, ''), ('4, 5, 6, 7', 10, 0, 'ordine sbagliato'), ('4, 6, 5, 7', 40, 0, 'troppo in fretta')])
def test_small_stepper_counts_the_steps_of_its_coils(run, order, rpm, turns, note):  # noqa: F811
    s = run(circuit(dict(m='stepper_28byj48'), STEP28, f'#include <Stepper.h>\nStepper m(2048, {order});\nvoid setup(){{ m.setSpeed({rpm}); m.step(2048); }} void loop(){{ delay(10); }}'))
    r = step(s, 7000)
    assert abs(r['devices']['m']['angle']) == pytest.approx(360 * turns, abs=8) and note in said(r)


@needs_cxx
def test_accelstepper_goes_and_comes_back_with_a_ramp(run):  # noqa: F811
    code = '#include <AccelStepper.h>\nAccelStepper m(AccelStepper::DRIVER, 4, 5);\nvoid setup(){ m.setMaxSpeed(400); m.setAcceleration(400); m.runToNewPosition(400); delay(1000); m.moveTo(-100); } void loop(){ m.run(); }'
    s = run(circuit(dict(m='stepper_nema17', v='power_supply'), ['v.+ m.VMOT', 'v.- m.GND esp.GND', 'esp.3V3 m.VDD', 'esp.GPIO4 m.STEP', 'esp.GPIO5 m.DIR'], code))
    assert step(s, 400)['devices']['m']['angle'] < 90                                    # still speeding up
    assert step(s, 2000)['devices']['m']['angle'] == pytest.approx(720)
    r = step(s, 4000)
    assert r['devices']['m']['angle'] == pytest.approx(-180) and not r['warnings']


@needs_cxx
def test_esc_wants_zero_throttle_first(run):  # noqa: F811
    code = '#include <ESP32Servo.h>\nServo e; void setup(){ e.attach(4, 1000, 2000); %s e.writeMicroseconds(1500); } void loop(){ delay(10); }'
    nets = ['v.+ m.+', 'v.- m.- esp.GND', 'esp.GPIO4 m.S']
    r = step(run(circuit(dict(m='esc_brushless', v='power_supply'), nets, code % '')), 3000)
    assert r['devices']['m']['rpm'] == 0 and 'gas non è a zero' in said(r)
    assert step(run(circuit(dict(m='esc_brushless', v='power_supply'), nets, code % 'e.writeMicroseconds(1000); delay(1500);', params=dict(v=dict(volts=14.8, max_a=30)))), 3000)['devices']['m']['rpm'] > 5000


@needs_cxx
@pytest.mark.parametrize('command', VARIANTS, ids=name)
def test_every_robot_is_wired_and_its_program_moves_every_joint(command, tool, run):  # noqa: F811
    from forma.firmware.simulator import defines
    p, notes = robots.connect(scene(command), 'g')
    b = Bench(p)
    assert not [x for _, bad in b.problems() for x in bad] and not b.notes.items and not b.unknown
    assert not tool.build(p.firmware.files, defines(type(b.board)))[1]                   # the sketch has no warnings
    links = {i: d.drives.joint for i, d in p.firmware.devices.items() if d.drives}
    assert sorted(links.values()) == sorted(m['id'] for m in _planned(_settings(command)).motors)
    s, seen = run(p), {i: set() for i in links}
    for k in range(170):
        r = step(s, 100, serial='w\n' if k == 9 and command['model'] == 'walker' else '')
        assert r['running'] and not r['warnings'], said(r)
        for i in links:
            d = r['devices'][i]
            seen[i].add(d['rpm'] if d['kind'] == 'propeller' else d['angle'])
    assert all(max(v) - min(v) > 4 for v in seen.values())
    again, _ = robots.connect(p, 'g')                                                     # connecting twice leaves no copies
    assert (len(again.instances), len(again.nets)) == (len(p.instances), len(p.nets))


@needs_cxx
@pytest.mark.parametrize('command', [c for c in VARIANTS if c['model'] == 'walker'], ids=name)
def test_standing_robot_has_all_feet_on_the_same_ground(command, run):  # noqa: F811
    p, _ = robots.connect(scene(command), 'g')
    plan, r = _planned(_settings(command)), step(run(p), 700)
    centre = {m['id']: m['centre'] for m in plan.motors}
    angles = {d.drives.joint: centre[d.drives.joint] + r['devices'][i]['angle'] - 90 for i, d in p.firmware.devices.items() if d.drives}
    feet = [moved(q, angles)(q.touch[0][:3]) for q in plan.pieces if q.role == 'leg']
    assert len(feet) == command.get('walker', {}).get('legs', 6) and max(f[2] for f in feet) - min(f[2] for f in feet) < 1
    hip = next(at for q in plan.pieces for j, at in q.joints if j['id'].endswith('anca')).t[2]
    assert hip - feet[0][2] > 50


def test_two_robots_on_one_board_use_different_pwm_boards():
    one, two = scene(dict(model='walker')), scene(dict(model='arm'))
    for o in two.cad_objects:
        o.update(id='b' + o['id'], mechanical_group='h')
    p, _ = robots.connect(one.model_copy(update=dict(cad_objects=one.cad_objects + two.cad_objects)), 'g')
    p, notes = robots.connect(p, 'h')
    at = [b.params['address'] for b in p.firmware.devices.values() if b.model == 'pca9685']
    assert sorted(at) == ['0x40', '0x41', '0x42'] and 'servi(0x42)' in p.firmware.files[0].content and 'solo quest’ultimo' in ' '.join(notes)
    assert not [x for _, bad in Bench(p).problems() for x in bad]


def test_scene_parts_carry_the_joints_in_the_frame_the_scene_uses():
    from forma.cad.robot import generate
    c = dict(model='turntable', turntable=dict(angle=30))
    parts, drawn = generate(c)[0], scene(c).cad_objects
    for a, b in zip(parts, drawn):
        assert a['name'] == b['name'] and a['robot_rig'] == b['robot_rig']
        assert a['position'] == pytest.approx(b['position'], abs=1e-3) and a['rotation'] == pytest.approx(b['rotation'], abs=1e-6)
    assert any(a['robot_rig']['joints'] for a in parts) and not any('robot_rig' in p for p in generate(c | dict(layout='print'))[0])


def test_connecting_keeps_the_program_when_asked_and_explains_a_missing_robot():
    p = scene(dict(model='turntable'))
    q, _ = robots.connect(p, 'g', sketch=False)
    assert not q.firmware.files and not p.instances
    with pytest.raises(ValueError, match='Montato'):
        robots.connect(p, 'altro')
