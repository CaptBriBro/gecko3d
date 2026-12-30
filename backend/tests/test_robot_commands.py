"""Commands of the walker: the words, the buttons and the Wi-Fi page are read by the sketch itself."""
import pytest
from pydantic import ValidationError

from forma.domain.firmware import RobotCommand, RobotControls
from forma.firmware import commands, robots
from forma.firmware.simulator import Bench, defines
from test_firmware import needs_cxx, run, said, step, tool  # noqa: F401
from test_robot_program import scene

WALKER = dict(model='walker')


def controls(buttons=(), extra=(), **kw):
    c = commands.standard('g')
    c.commands += [RobotCommand(**e) for e in extra]
    for k in c.commands:
        k.button = 'new' if k.action in buttons else None
    return RobotControls(**{**c.model_dump(), **kw})


def button(p, action):
    return next(k.button for k in p.firmware.controls.commands if k.action == action)


def moving(s, ms=600, **kw):
    """Does any motor turn during this time?"""
    seen = {}
    r = step(s, 20, **kw)
    for _ in range(ms // 50):
        r = step(s, 50)
        for k, d in r['devices'].items():
            if d['kind'] == 'servo':
                seen.setdefault(k, set()).add(d['angle'])
    return max(max(v) - min(v) for v in seen.values()) > 3


def ask(s, path):
    return s.request('GET', path, '')


def ready(run, p):
    s = run(p)
    r = step(s, 1500)
    assert r['running'] and 'aspetto un comando' in r['serial'], r['serial']
    return s


@needs_cxx
@pytest.mark.parametrize('walker', [{}, dict(legs=4), dict(legs=4, joints=2)])
def test_it_stands_still_until_a_word_arrives_from_the_terminal(run, walker):  # noqa: F811
    s = ready(run, robots.connect(scene(dict(model='walker', walker=walker)), 'g')[0])
    assert not moving(s)
    assert moving(s, serial='w\n') and moving(s)
    step(s, 600, serial='x')                                                                             # without return
    assert not moving(s)
    r = step(s, 300, serial='salta\n')
    assert 'Non conosco "salta"' in r['serial'] and ' w s a d x' in r['serial']


@needs_cxx
def test_longer_words_and_a_command_of_ones_own(run, tool):  # noqa: F811
    c = controls(extra=[dict(action='saluta', label='Saluta con la zampa', word='ciao')])
    c.commands[0].word = 'avanti'
    p, notes = commands.apply(robots.connect(scene(WALKER), 'g')[0], c)
    code = p.firmware.files[0].content
    assert 'void comando_saluta()' in code and 'comando_saluta' in ' '.join(notes) and [f.name for f in p.firmware.files] == ['programma.ino', 'comandi.h']
    p.firmware.files[0].content = code.replace('// scrivi qui che cosa fa il comando "Saluta con la zampa"', 'Serial.println("CIAO CIAO");')
    assert not tool.build(p.firmware.files, defines(type(Bench(p).board)))[1]
    again, _ = commands.apply(p, p.firmware.controls)                      # the functions of the person are not touched
    assert again.firmware.files[0].content == p.firmware.files[0].content
    s = ready(run, again)
    r = step(s, 300, serial='Ciao\r\n')
    assert 'Terminale: Saluta' in r['serial'] and 'CIAO CIAO' in r['serial']
    assert moving(s, serial='avanti\n')


@needs_cxx
def test_buttons_are_wired_and_the_robot_walks_while_they_are_held(run, tool):  # noqa: F811
    start = robots.connect(scene(WALKER), 'g')[0]
    p, _ = commands.apply(start, controls(['avanti', 'destra']))
    assert not [x for _, bad in Bench(p).problems() for x in bad] and not tool.build(p.firmware.files, defines(type(Bench(p).board)))[1]
    go, right, s = button(p, 'avanti'), button(p, 'destra'), ready(run, p)
    assert moving(s, inputs={go: dict(pressed=True)}) and moving(s)
    r = step(s, 100, inputs={right: dict(pressed=True)})
    assert 'Pulsante: Gira a destra' in r['serial']
    r = step(s, 100, inputs={right: dict(pressed=False)})
    assert 'Pulsante: Avanti' in r['serial'] and moving(s)                  # the other one is still down
    step(s, 200, inputs={go: dict(pressed=False)})
    step(s, 300)
    assert not moving(s)
    q, _ = commands.apply(p, controls())                                     # buttons no longer used leave the circuit
    assert (len(q.instances), len(q.nets)) == (len(start.instances), len(start.nets))
    free, _ = commands.apply(start, controls(['avanti'], hold=False))
    s = ready(run, free)
    step(s, 200, inputs={button(free, 'avanti'): dict(pressed=True)})
    step(s, 200, inputs={button(free, 'avanti'): dict(pressed=False)})
    assert moving(s)


@needs_cxx
@pytest.mark.parametrize('wifi', ['ap', 'station'])
def test_wifi_page_and_stop_when_the_phone_goes_away(run, tool, wifi):  # noqa: F811
    p, notes = commands.apply(robots.connect(scene(WALKER), 'g')[0], controls(wifi=wifi, serial=False))
    assert 'rete.h' in ' '.join(notes) and not tool.build(p.firmware.files, defines(type(Bench(p).board)))[1]
    s = run(p)
    said_ = step(s, 1500)['serial'] + step(s, 2500)['serial']
    assert ('192.168.4.1' if wifi == 'ap' else '192.168.1.77') in said_
    page = ask(s, '/')
    assert page['status'] == 200 and "data-id='avanti'" in page['body']
    assert ask(s, '/comando?nome=boh')['status'] == 404
    assert ask(s, '/comando?nome=avanti')['body'] == 'Avanti' and moving(s, 500)
    step(s, 1200)
    assert not moving(s)
    p.firmware.files[-1].content += '// mio'
    assert commands.apply(p, controls(wifi=wifi))[0].firmware.files[-1].content.endswith('// mio')


def test_old_programs_are_explained_and_rewritten_on_request():
    p = robots.connect(scene(WALKER), 'g')[0]
    p.firmware.files, p.firmware.controls = [f.model_copy(update=dict(content='void setup(){}\nvoid loop(){} // leggiComandi()')) for f in p.firmware.files[:1]], None
    with pytest.raises(ValueError, match='non legge i comandi'):
        commands.apply(p, controls(['avanti']))
    q, _ = commands.apply(p, controls(['avanti']), rewrite=True)
    assert button(q, 'avanti') and commands.uses(q.firmware.files[0].content)
    again, _ = robots.connect(q, 'g')                                         # connecting again keeps the chosen commands
    assert button(again, 'avanti') == button(q, 'avanti') and len(again.instances) == len(q.instances)


def test_wrong_choices_are_refused():
    c = commands.standard('g').model_dump()
    for change in (lambda k: k[0].update(word='s'), lambda k: k[0].update(word='a"b'), lambda k: k[0].update(label='a"b'), lambda k: k[0].update(action='x(); y'), lambda k: k.pop(4), lambda k: k[0].update(action='indietro')):
        k = [dict(x) for x in c['commands']]
        change(k)
        with pytest.raises(ValidationError):
            RobotControls(**{**c, 'commands': k})
    p = commands.apply(robots.connect(scene(WALKER), 'g')[0], controls(['avanti']))[0]
    c = p.firmware.controls.model_copy(deep=True)
    c.commands[1].button = c.commands[0].button
    with pytest.raises(ValueError, match='stesso pulsante'):
        commands.apply(p, c)
