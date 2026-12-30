"""Parts larger than the printer: pieces that fit, with connectors that fit."""
import math

import cadquery as cq
import pytest
from scenery_checks import shared, world

from forma.cad.bedcut import divide
from forma.cad.scenery import plan, run_command
from forma.cad.scenery.solids import part

BED = (100., 100., 100.)


def box(w, d, h, **more):
    return part('Asse', cq.Workplane('XY').box(w, d, h, centered=(True, True, False)).val(), '#888888', 'scenery_prop', **more)


def apart(parts):
    shapes = [world(p) for p in parts]
    for i, a in enumerate(shapes):
        for j in range(i):
            assert shared(a, shapes[j]) < .02, (parts[i]['name'], parts[j]['name'])


def pieces(parts):
    return [p for p in parts if p.get('print_segment')]


def lying(p):
    from forma.cad.bedcut import _rotation, _turn
    return _turn(p['_shape'], _rotation(p.get('print_frame') or (0, 0, 0))).BoundingBox()


def sound(parts, bed):
    for p in parts:
        s = p['_shape']
        assert s.isValid() and len(s.Solids()) == 1, p['name']
        b = lying(p)
        assert b.xlen <= bed[0] + .01 and b.ylen <= bed[1] + .01 and b.zlen <= bed[2] + .01, p['name']


def test_a_part_that_fits_is_left_alone():
    p = box(90, 90, 90)
    out, said = divide([p], BED)
    assert out == [p] and said == [] and 'print_frame' not in p


def test_a_long_part_that_fits_at_an_angle_is_turned_not_cut():
    out, said = divide([box(120, 6, 6)], BED)
    assert len(out) == 1 and said == []
    sound(out, BED)


@pytest.mark.parametrize('size,n', [((180, 60, 40), 2), ((180, 180, 40), 4), ((60, 60, 180), 2), ((250, 30, 30), 3), ((180, 180, 150), 8)])
def test_blocks_become_even_pieces_with_two_dowels_at_every_joint(size, n):
    out, said = divide([box(*size)], BED, press=.1)
    got, pins = pieces(out), [p for p in out if p['mechanical_role'] == 'scenery_pin']
    assert len(got) == n and len(said) == 1 and f'diviso in {n} pezzi' in said[0]
    sound(out, BED)
    apart(out)
    joints = {2: 1, 3: 2, 4: 4, 8: 12}[n]
    assert len(pins) == 2 * joints
    assert [p['print_segment']['index'] for p in got] == list(range(1, n + 1))
    # nothing is lost: only the holes are missing
    hole = sum(math.pi * 2.6 ** 2 * 10.3 * 2 for _ in pins)
    assert sum(p['_shape'].Volume() for p in got) == pytest.approx(size[0] * size[1] * size[2] - hole, rel=1e-4)


@pytest.mark.parametrize('press', [.05, .2])
def test_the_gap_around_a_dowel_is_the_chosen_one(press):
    out, _ = divide([box(180, 40, 40)], BED, press=press)
    pin = next(p for p in out if p['mechanical_role'] == 'scenery_pin')
    c = pin['_shape'].Center()
    # a ring just inside the gap is free, one just beyond it is full
    for r, full in ((2.5 + press - .02, False), (2.5 + press + .02, True)):
        probe = cq.Solid.makeSphere(.005, cq.Vector(c.x + 3, c.y + r, c.z), angleDegrees1=-90)
        inside = sum(probe.intersect(p['_shape']).Volume() for p in pieces(out))
        assert (inside > 0) is full


@pytest.mark.parametrize('width,length', [(80, 14), (12, 10), (8, 7)])
def test_thin_sheets_get_butterfly_keys(width, length):
    out, said = divide([box(180, width, 2)], BED, slide=.2)
    keys = [p for p in out if 'chiave a farfalla' in p['name']]
    assert keys and 'farfalla' in said[0] and '⚠' not in said[0]
    assert all(k['_shape'].BoundingBox().xlen == pytest.approx(length) and k['_shape'].BoundingBox().zlen == pytest.approx(2, abs=.02) for k in keys)
    sound(out, BED)
    apart(out)


def test_a_wire_is_only_glued_and_says_so():
    out, said = divide([box(260, 3, 2)], BED)
    assert len(pieces(out)) == 3 and len(out) == 3 and '⚠' in said[0]


def test_legs_become_separate_pieces_each_with_its_dowels():
    gate = box(90, 20, 180)
    gate['_shape'] = gate['_shape'].cut(cq.Workplane('XY').box(50, 30, 150, centered=(True, True, False)).val())
    out, _ = divide([gate], BED)
    sound(out, BED)
    apart(out)
    assert len(pieces(out)) == 3 and sum(p['mechanical_role'] == 'scenery_pin' for p in out) >= 2


def test_pieces_keep_place_colour_and_printing_side():
    p = box(20, 180, 40, position=(5., 6., 7.), print_frame=[90, 0, 0])
    p['see_through'] = .5
    out, _ = divide([p], BED)
    for q in pieces(out):
        assert q['position'] == [5., 6., 7.] and q['color'] == '#888888' and q['see_through'] == .5 and q['id'] != p['id']
        assert lying(q).ylen <= 100 and lying(q).zlen == pytest.approx(90, abs=1e-3)        # still printed standing on the same end
    assert all('see_through' not in q for q in out if q['mechanical_role'] == 'scenery_pin')


def test_impossible_sizes_are_explained():
    with pytest.raises(ValueError, match='«Asse» è più grande del piatto .* pezzi'):
        divide([box(1000, 1000, 50)], BED)


def cmd(element, **more):
    return dict(kind='scenery', element=element, bed_x=120, bed_y=120, bed_z=120, **more)


CASES = {
    'torii': cmd('prop', prop=dict(piece='torii', values=dict(width=170, height=170))),
    'waterfall': cmd('prop', prop=dict(piece='waterfall', values=dict(width=100, height=180))),
    'rocks': cmd('prop', prop=dict(piece='rocks', values=dict(width=220, depth=60, height=50))),
    'pool': cmd('prop', prop=dict(piece='pool', values=dict(width=200, depth=100))),
    'pegs': cmd('prop', prop=dict(piece='rocks', values=dict(width=200, depth=60, height=40), mount='peg')),
    'bench': cmd('bench', person=150), 'lamp': cmd('lamp', person=130), 'fountain': cmd('fountain', person=110),
    'tree': cmd('tree', tree=dict(kind='conifer', height=190)),
}


@pytest.mark.parametrize('case', CASES)
def test_every_kind_of_scenery_is_divided(case):
    parts, said = run_command(CASES[case])
    assert pieces(parts) or case == 'fountain'
    assert len([s for s in said if 'diviso in' in s]) == len({p['name'].split(' · pezzo')[0] for p in pieces(parts)}) or case == 'torii'
    sound(parts, (120, 120, 120))
    apart(parts)


def test_choosing_not_to_divide():
    parts, said = run_command({**CASES['pool'], 'split': False})
    assert len(parts) == 1 and not any('diviso' in s for s in said)


def test_print_layout_lays_every_piece_inside_the_bed():
    parts, _ = run_command({**CASES['torii'], 'layout': 'print'})
    for p in parts:
        b = world(p).BoundingBox()
        assert abs(b.zmin) < 1e-3 and max(b.xlen, b.ylen, b.zlen) <= 120.01, p['name']


def test_the_plan_no_longer_asks_to_shrink():
    assert not any('piatto' in s and '⚠' in s for s in plan(cmd('prop', prop=dict(piece='torii', values=dict(width=240))))['notes'])


def test_printed_terrarium_frames_are_divided_and_wood_is_not():
    from forma.cad import terrarium as T
    base = T.catalog()['presets'][0]
    for material, divided in (('printed', True), ('fir', False)):
        frame = {**T.catalog()['defaults']['frame'], 'material': material}
        parts, notes = T.run_command(dict(kind='terrarium', frame=frame, modules=base['modules']))
        cut = pieces(parts)
        assert bool(cut) is divided and any('diviso in' in n for n in notes) is divided
        if divided:
            sound(cut, (220, 220, 250))
            assert all(p['terrarium_role'] and p['terrarium_module'] for p in cut)
            assert any(p['mechanical_role'] == 'scenery_pin' for p in parts)
            apart(cut + [p for p in parts if p['mechanical_role'] == 'scenery_pin'])


def test_robot_parts_keep_their_joint_when_divided():
    from forma.cad.robot import run_command as robot
    parts, notes = robot(dict(kind='robot', model='arm', bed=90))
    whole, _ = robot(dict(kind='robot', model='arm', bed=90, split=False))
    rig = {p['name']: p.get('robot_rig') for p in whole}
    cut = [p for p in parts if ' · ' in p['name'] and p['name'].split(' · ')[0] in rig and p['name'] not in rig]
    assert cut and all(p['robot_rig'] == rig[p['name'].split(' · ')[0]] for p in cut)
    sound(pieces(parts), (90, 90, 250))
    assert any('⚠ Non entrano' in n for n in robot(dict(kind='robot', model='arm', bed=90, split=False))[1])
