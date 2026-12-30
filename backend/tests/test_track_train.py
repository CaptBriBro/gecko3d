"""Toy train track family: catalogue, pieces, joints, supports, vehicles, closed oval."""
import math

import pytest

from forma.cad.track import run_command, catalog, family
from forma.cad.track.path import end_pose
from forma.domain.track import TrackPath, TrackLayoutSettings, TrackLayoutItem

FAM = 'train'


def _piece(pid, **kw):
    cmd = dict(kind='modular_track', family=FAM, piece=pid, supports=False)
    cmd.update(kw)
    parts, _ = run_command(cmd)
    return parts


def _moved(shape, x, y, z, yaw):
    return shape.rotate((0, 0, 0), (0, 0, 1), yaw).translate((x, y, z))


def test_catalogue_is_rich_and_level():
    cat = catalog(FAM)[0]
    pieces = cat['pieces']
    assert len(pieces) >= 22
    assert len({p['id'] for p in pieces}) == len(pieces)
    groups = {p['group'] for p in pieces}
    assert {'Rettilinei', 'Curve', 'Salite e discese', 'Scambi e incroci', 'Speciali', 'Adattatori'} <= groups
    for p in pieces:
        path = TrackPath.model_validate(p['path'])
        e = end_pose(path)
        n = round(e.z / cat['height_step'])
        assert abs(n * cat['height_step'] - e.z) < 1e-6, p['id']
        assert path.bank == 0 and path.twist == 0
    ends = {p['id']: tuple(p['ends']) for p in pieces}
    assert ends['buffer_stop'] == ('female', 'none')
    assert ends['adapter_mm'] == ('male', 'male') and ends['adapter_ff'] == ('female', 'female')
    assert cat['support_style'] == 'trestle' and cat['height_step'] == 20
    assert len([v for v in cat['vehicles'] if v['role'] == 'lead']) >= 3
    assert len([v for v in cat['vehicles'] if v['role'] == 'module']) >= 2


@pytest.mark.parametrize('pid,elev', [
    ('straight_160', 0), ('curve_r1_45', 0), ('ramp_up_1', 0), ('ramp_down_1', 20), ('switch_left', 0),
    ('crossing', 0), ('bridge_arch', 0), ('tunnel', 0), ('station', 0), ('level_crossing', 0),
    ('buffer_stop', 0), ('adapter_mm', 0),
])
def test_piece_is_one_valid_solid_with_level_ends(pid, elev):
    parts = _piece(pid, elevation=elev)
    track = parts[0]['_shape']
    assert track.isValid() and len(track.Solids()) == 1
    for p in parts:
        assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1, p['name']
    fam = family(FAM)
    path = TrackPath.model_validate(fam.piece(pid).path)
    e = end_pose(path)
    bb = track.BoundingBox()
    # deck underside at the start joint sits on z = elevation (part position carries it)
    assert abs(parts[0]['position'][2] - elev) < 1e-6
    assert bb.zmin > -0.01 + min(0, e.z) - 1e-6
    assert abs((elev + e.z) / 20 - round((elev + e.z) / 20)) < 1e-9
    # scenery parts never interfere with the track bed
    for p in parts[1:]:
        s = _moved(p['_shape'], *p['position'], math.degrees(p['rotation'][2]))
        assert track.intersect(s).Volume() < 1e-3, p['name']


@pytest.mark.parametrize('pid', ['straight_80', 'curve_r1_45'])
def test_joint_mating(pid):
    """Piece B placed at A's end pose: A's male knob enters B's female socket without interference."""
    a = _piece(pid)[0]['_shape']
    b = _piece('straight_80')[0]['_shape']
    e = end_pose(TrackPath.model_validate(family(FAM).piece(pid).path))
    bm = _moved(b, e.x, e.y, e.z, e.yaw)
    # end faces touch; curved sweeps follow the analytic path within 0.01 mm
    assert a.intersect(bm).Volume() < 0.05
    # the male actually reaches into B: A extends past its end by the knob reach
    reach = family(FAM).joint_spec('auto').reach
    tip = (e.x + reach * math.cos(math.radians(e.yaw)) * .9, e.y + reach * math.sin(math.radians(e.yaw)) * .9)
    import cadquery as cq
    assert a.isInside(cq.Vector(tip[0], tip[1], 6.))
    # and the knob sits inside B's socket footprint (B's material surrounds it at mid height)
    side = (tip[0] - 9 * math.sin(math.radians(e.yaw)), tip[1] + 9 * math.cos(math.radians(e.yaw)))
    assert bm.isInside(cq.Vector(side[0], side[1], 6.))


def test_supports_heights():
    fam = family(FAM)
    spec = fam.support_spec()
    assert spec.style == 'trestle' and spec.step == 20 and spec.cradle_width == fam.deck_width
    for levels in (1, 3):
        parts, _ = run_command(dict(kind='track_support', family=FAM, levels=levels))
        assert len(parts) == levels + 1
        head = parts[-1]
        assert abs(head['position'][2] + spec.head_height - levels * 20) < 1e-6
        assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in parts)


def _vehicle(style, modules=2, module_style='auto', **opt):
    parts, _ = run_command(dict(kind='track_vehicle', family=FAM, style=style, modules=modules,
                                module_style=module_style, options=opt))
    return parts


def _world(p):
    return _moved(p['_shape'], *p['position'], math.degrees(p['rotation'][2]))


@pytest.mark.parametrize('style,module', [('steam', 'coach'), ('diesel', 'hopper'), ('highspeed', 'tank')])
def test_vehicles_generate_with_separate_running_gear(style, module):
    parts = _vehicle(style, 2, module)
    assert len(parts) <= 40
    roles = [p['mechanical_role'] for p in parts]
    assert roles.count('axle') >= 6 and roles.count('wheel') == 2 * roles.count('axle')
    for p in parts:
        s = p['_shape']
        assert s.isValid() and len(s.Solids()) == 1, p['name']
    # wheels ride on the rail beads: flange bottom stays inside the groove, above its floor
    from forma.cad.track.families.train import DECK_H, GROOVE_D, RAIL_TOP
    for p in parts:
        if p['mechanical_role'] == 'wheel':
            bb = _world(p).BoundingBox()
            assert bb.zmin > DECK_H - GROOVE_D + .5
    # nothing interferes with a straight track under the train
    track = _piece('straight_240')[0]['_shape']
    near = [p for p in parts if p['mechanical_role'] in ('wheel', 'vehicle_chassis')][:8]
    for p in near:
        assert track.intersect(_world(p)).Volume() < 1e-2, p['name']


def test_vehicle_parts_do_not_interfere_and_couplers_match():
    parts = _vehicle('steam', 1, 'coach')
    shapes = [(p['name'], _world(p)) for p in parts]
    for i, (na, a) in enumerate(shapes):
        ba = a.BoundingBox()
        for nb, b in shapes[i + 1:]:
            bb = b.BoundingBox()
            if ba.xmax < bb.xmin or bb.xmax < ba.xmin or ba.ymax < bb.ymin or bb.ymax < ba.ymin or ba.zmax < bb.zmin or bb.zmax < ba.zmin:
                continue
            assert a.intersect(b).Volume() < 0.05, (na, nb)
    # the coach's drawbar spans from its own front pin to the lead's rear pin
    from forma.cad.track.families.train_vehicles import BAR_LEN
    chassis = [s for (n, s), p in zip(shapes, parts) if p['mechanical_role'] == 'vehicle_chassis']
    bars = [s for (n, s), p in zip(shapes, parts) if 'Barra di traino' in n]
    assert len(bars) == 1
    lead, coach, bar = chassis[0].BoundingBox(), chassis[1].BoundingBox(), bars[0].BoundingBox()
    lead_pin, coach_pin = lead.xmin + 4, coach.xmax - 4      # the tongue tips are 4 mm round the pins
    assert lead_pin - coach_pin == pytest.approx(BAR_LEN, abs=1e-3)
    assert bar.xmin < coach_pin - 3 and bar.xmax > lead_pin + 3
    # magnet couplers are offered too: one pivoting arm on every coupler pin
    mag = _vehicle('diesel', 1, 'tank', coupler='magnete')
    assert all(p['_shape'].isValid() for p in mag)
    assert sum('Braccio magnetico' in p['name'] for p in mag) == 3


@pytest.mark.parametrize('eid', [ex['id'] for ex in __import__('forma.cad.track.families.train_examples', fromlist=['EXAMPLES']).EXAMPLES])
def test_examples_simulate_without_errors_or_coupler_warnings(eid):
    """Every curated layout runs with the default train (steam + 2 coaches): no errors, no coupler warnings."""
    from forma.cad.track.families.train_examples import EXAMPLES
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    ex = next(e for e in EXAMPLES if e['id'] == eid)
    items = [it if isinstance(it, dict) else {'piece': it} for it in ex['items']]
    r = simulate(TrackSimRequest(family=FAM, items=items, train={'modules': 2}))
    bad = [i['message'] for i in r['issues'] if i['severity'] == 'error' or (i['severity'] == 'warning' and i['kind'] == 'aggancio')]
    assert r['summary']['errors'] == 0 and not bad, bad
    assert r['summary']['warnings'] == 0, [i['message'] for i in r['issues'] if i['severity'] == 'warning']


def test_closed_oval_through_mechanical_service():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    items = [TrackLayoutItem(piece=p) for p in
             ('straight_160', 'curve_r1_90', 'curve_r1_90', 'straight_160', 'curve_r1_90', 'curve_r1_90')]
    cmd = TrackLayoutSettings(family=FAM, items=items, supports=False, vehicle=True)
    from forma.cad.track import plan_layout
    assert plan_layout(family(FAM), items)['closed']
    r = MechanicalService().execute(Project(), cmd)
    assert len(r.objects) >= 6
    assert all(o['type'] == 'track_part' for o in r.objects)
    report = build(r.objects)
    assert not report['errors'], report['errors']
    assert len(report['meshes']) == len(r.objects)
