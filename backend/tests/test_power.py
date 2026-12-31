"""Batteries, DC/DC converters, lithium charger and the new boards: circuit behaviour without a sketch."""
import pytest

from forma.domain.models import Project
from forma.firmware.devices import MODELS, component, describe
from forma.firmware.simulator import Bench
from forma.firmware.wiring import Wiring
from test_firmware import circuit


def settle(b, seconds=1., dt=.05):
    for _ in range(round(seconds / dt)):
        b.advance(dt)


def test_boost_from_a_cell_feeds_the_load_and_drains_the_cell():
    p = circuit(dict(bat='cell_18650', up='mt3608', load='resistor'),
                ['bat.+ up.IN+', 'bat.- up.IN- up.OUT- load.2 esp.GND', 'up.OUT+ load.1'], params=dict(load=dict(ohm=10.), up=dict(volts=5.)))
    b = Bench(p)
    settle(b)
    up, bat = b.devices['up'], b.devices['bat']
    assert up.target == pytest.approx(5., abs=.03)
    assert up.volts('OUT+', 'OUT-') == pytest.approx(5., abs=.05)
    # 2.5 W out at 85 % from about 3.9 V: about 0.75 A from the cell
    i = sum(w * bat.amp(s, 'cell') for w, s in b.ops)
    assert i == pytest.approx(2.5 / .85 / bat.volts('+', '-'), rel=.08)
    soc = bat.soc
    settle(b, 10., .5)
    assert bat.soc < soc


def test_buck_needs_headroom_and_refuses_too_much_input():
    p = circuit(dict(ps='power_supply', down='mp1584en', load='resistor'),
                ['ps.+ down.IN+', 'ps.- down.IN- down.OUT- load.2 esp.GND', 'down.OUT+ load.1'], params=dict(ps=dict(volts=12.), load=dict(ohm=50.)))
    b = Bench(p)
    settle(b)
    assert b.devices['down'].volts('OUT+', 'OUT-') == pytest.approx(5., abs=.05)
    p.firmware.devices['ps'].params['volts'] = 30.
    b = Bench(p)
    settle(b)
    assert any('si rompe' in n['message'] for n in b.notes.items.values())


def test_charger_fills_the_cell_and_protection_cuts_an_empty_one():
    p = circuit(dict(usb='power_supply', chg='tp4056', bat='lipo_1s', load='resistor'),
                ['usb.+ chg.IN+', 'usb.- chg.IN- esp.GND', 'chg.B+ bat.+', 'chg.B- bat.-', 'chg.OUT+ load.1', 'chg.OUT- load.2'],
                params=dict(usb=dict(volts=5.), bat=dict(capacity=1000, charge=40), load=dict(ohm=1000.)))
    b = Bench(p)
    settle(b, 2.)
    chg, bat = b.devices['chg'], b.devices['bat']
    assert chg.charging and chg.ich == pytest.approx(1., rel=.1)
    assert chg.frame()['color'] == '#ff3b30'
    soc = bat.soc
    settle(b, 30., .5)
    assert bat.soc > soc
    p = circuit(dict(chg='tp4056', bat='lipo_1s', load='resistor'),
                ['chg.B+ bat.+', 'chg.B- bat.-', 'chg.OUT+ load.1', 'chg.OUT- load.2 esp.GND'], params=dict(bat=dict(charge=0), load=dict(ohm=10.)))
    b = Bench(p)
    b.devices['bat'].level = 2.3
    settle(b, 1.)
    assert b.devices['chg'].cut


def test_new_parts_are_described_and_boards_declare_their_usb_port():
    for m in ('lipo_1s', 'cell_18650', 'mt3608', 'mp1584en', 'tp4056', 'esp32_devkit_38', 'esp32_cam'):
        d = describe(m)
        assert d['sources'] or d['notes']
    assert [q.side for q in component('esp32c3_supermini').ports] == ['back']
    assert [q.side for q in component('esp32_devkit_v1').ports] == ['front']
    assert component('esp32_cam').ports == []
    assert len(component('esp32_devkit_38').pins) == 38 and len(component('esp32_cam').pins) == 16
    lipo = {q['id']: q for q in describe('lipo_1s')['params']}
    assert {'thickness', 'width', 'length'} <= set(lipo)


@pytest.mark.parametrize('board', ['esp32_devkit_38', 'esp32_cam'])
def test_new_boards_take_parts(board):
    for m, cls in MODELS.items():
        if cls.category == 'Schede' or m in ('resistor', 'diode', 'relay_module', 'mosfet'):
            continue
        w = Wiring(Project())
        w.add(board)
        try:
            w.add(m)
        except ValueError as e:             # the camera board has few free pins
            assert board == 'esp32_cam' and 'GPIO' in str(e), (m, e)
            continue
        assert not [x for _, bad in Bench(w.done()).problems() for x in bad], m


def test_guided_case_opens_the_usb_of_a_library_board():
    from forma.services.enclosure import EnclosureService
    from forma.services.guided_case_access import GuidedCaseRequest, generate_accesses
    w = Wiring(Project())
    w.add('esp32c3_supermini')
    p = w.done()
    p.enclosure.headroom = 8
    r = generate_accesses(GuidedCaseRequest(project=p, accesses=[]), EnclosureService())
    assert [(q['name'], q['side']) for q in r['ports']] == [('USB-C', 'back')]
