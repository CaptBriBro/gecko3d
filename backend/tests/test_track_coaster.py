"""Roller coaster family: catalogue, exact pieces, joints, supports, trains, closed circuit."""
import math
import pytest
import cadquery as cq

from forma.domain.track import TrackPath, TrackLayoutSettings, TrackLayoutItem
from forma.cad.track import run_command, catalog, plan_layout, family
from forma.cad.track.path import end_pose, frames as path_frames
from forma.cad.track.families import coaster as C
from forma.cad.track.families import coaster_vehicles as V

FAM = 'coaster'


def placed(part):
    """Part shape in scene coordinates (position + yaw)."""
    s = part['_shape']
    rz = math.degrees(part['rotation'][2])
    if abs(rz) > 1e-9:
        s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), rz)
    return s.translate(cq.Vector(*part['position']))


def piece(pid, **kw):
    parts, _ = run_command(dict(kind='modular_track', family=FAM, piece=pid, supports=False, **kw))
    return parts


def at_pose(shape, pose):
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), pose.yaw).translate(cq.Vector(pose.x, pose.y, pose.z))


# -- catalogue ---------------------------------------------------------------------
def test_catalogue_contents():
    cat = catalog(FAM)[0]
    pieces = cat['pieces']
    assert len(pieces) >= 20
    ids = {p['id'] for p in pieces}
    assert len(ids) == len(pieces)
    groups = {p['group'] for p in pieces}
    assert {'Rettilinei', 'Curve', 'Curve sopraelevate', 'Salite e discese', 'Elementi speciali', 'Adattatori'} <= groups
    for need in ('straight_m', 'helix', 'loop', 'corkscrew', 'airtime_hill', 'station', 'buffer_end', 'adapter_mm', 'adapter_ff'):
        assert need in ids
    for p in pieces:
        assert p['label'] and p['description']
        x, y, z, yaw = p['end']
        assert abs(z / 25 - round(z / 25)) < 1e-6, f"{p['id']}: dislivello non multiplo di 25 mm"
    fam = family(FAM)
    assert fam.height_step == 25 and fam.support_spec().style == 'lattice'
    assert fam.support_spec().cradle_width == fam.deck_width
    leads = [v for v in cat['vehicles'] if v['role'] == 'lead']
    mods = [v for v in cat['vehicles'] if v['role'] == 'module']
    assert len(leads) >= 3 and len(mods) >= 2


def test_loop_and_helix_do_not_self_intersect_in_plan():
    fam = family(FAM)
    loop = TrackPath.model_validate(fam.piece('loop').path)
    # entry and exit tracks of the loop are side by side, farther apart than a train is wide
    assert abs(loop.offset) >= 2 * V.HALF_W + 4
    helix = TrackPath.model_validate(fam.piece('helix').path)
    e = end_pose(helix)
    assert math.hypot(e.x, e.y) > 60 and abs(e.z) >= 75     # the exit is not above / below the entry support


def test_ends_level_for_every_piece():
    """Every piece: level unbanked end frames, end height on the 25 mm grid (cheap, no CAD)."""
    fam = family(FAM)
    for p in fam.pieces():
        path = TrackPath.model_validate(p.path)
        fr = C.coaster_frames(path, p.options, path_frames(path))
        for f in (fr[0], fr[-1]):
            assert abs(f.t[2]) < 1e-4 and abs(f.u[2] - 1) < 1e-6, p.id
        assert abs(fr[-1].p[2] / 25 - round(fr[-1].p[2] / 25)) < 1e-6


# -- exact geometry ----------------------------------------------------------------------
LIGHT = ['straight_m', 'curve_90_s', 'banked_90_dx', 'lift_2', 'drop_1', 'airtime_hill', 's_curve', 'station', 'brake_run',
         'buffer_end', 'start_end', 'adapter_mm', 'adapter_ff']


@pytest.mark.parametrize('pid', LIGHT)
def test_piece_is_one_valid_solid(pid):
    parts = piece(pid, elevation=50 if pid == 'drop_1' else 0)   # a drop needs room below
    assert len(parts) == 1
    s = parts[0]['_shape']
    assert s.isValid() and len(s.Solids()) == 1 and s.Volume() > 1000
    # flat joint block under each end, as wide as the deck
    fam = family(FAM)
    pd = fam.piece(pid)
    path = TrackPath.model_validate(pd.path)
    e = end_pose(path)
    assert s.BoundingBox().zmin > min(0., e.z) - 1e-3, 'il pezzo scende sotto la quota del giunto più basso'
    probe = cq.Solid.makeBox(4, C.DECK_W - 2, .4, cq.Vector(4, -C.DECK_W / 2 + 1, 0))
    assert s.intersect(probe).Volume() > .99 * probe.Volume()
    end_probe = at_pose(cq.Solid.makeBox(4, C.DECK_W - 2, .4, cq.Vector(-8, -C.DECK_W / 2 + 1, 0)), e)
    assert s.intersect(end_probe).Volume() > .99 * end_probe.Volume()


@pytest.mark.parametrize('pid', ['loop', 'corkscrew', 'helix', 'banked_180'])
def test_special_elements_generate(pid):
    parts = piece(pid, elevation=100)
    s = parts[0]['_shape']
    assert s.isValid() and len(s.Solids()) == 1
    # rails and spine are continuous: every station centre of the three tubes lies inside the solid
    fam = family(FAM)
    path = TrackPath.model_validate(fam.piece(pid).path)
    fr = C.coaster_frames(path, {}, path_frames(path))
    for f in fr[::3]:
        for u, v in ((C.RAIL_U, C.RAIL_V), (-C.RAIL_U, C.RAIL_V), (0, C.SPINE_V)):
            assert s.isInside(cq.Vector(*f.at(u, v)), 1e-4), (pid, f.s, u)


def test_rails_are_exact_circles():
    """The canal segments keep the rail radius to well below 0.01 mm, also on twisted pieces."""
    fam = family(FAM)
    path = TrackPath.model_validate(fam.piece('banked_90').path)
    fr = C.coaster_frames(path, {}, path_frames(path))
    b = C.Body('prova')
    ties = C.tie_indices(fr, C.BLOCK_L + 5)
    wires = C.segmented_tube(b, fr, C.RAIL_R, C.RAIL_U, C.RAIL_V, C.segment_splits(len(fr), ties), 'rotaia')
    worst = 0.
    for (s, _), w in zip(b.adds, wires):
        face = [f for f in s.Faces() if f.geomType() != 'PLANE'][0]
        for u in (0., .25, .5, .75):
            for v in (.1, .5, .9):
                p = face.positionAt(u, v)
                worst = max(worst, abs(w.distance(cq.Vertex.makeVertex(*p.toTuple())) - C.RAIL_R))
    assert worst < 1e-3


# -- joints ----------------------------------------------------------------------------
@pytest.mark.parametrize('first,second', [('straight_s', 'straight_s'), ('curve_45_s', 'lift_1'), ('adapter_mm', 'adapter_ff')])
def test_joints_mate_with_clearance(first, second):
    fam = family(FAM)
    a = piece(first)[0]['_shape']
    b0 = piece(second)[0]['_shape']
    e = end_pose(TrackPath.model_validate(fam.piece(first).path))
    b = at_pose(b0, e)
    # the end faces coincide by design: what the boolean reports on rotated pieces is a
    # numerical sliver (0.005 mm³ on a 400 mm² face = 1e-5 mm), not an overlap
    assert a.intersect(b).Volume() < 2e-2, 'i pezzi si compenetrano'
    # the male pegs protrude beyond the end face ...
    beyond = at_pose(cq.Solid.makeBox(20, 60, 40, cq.Vector(0, -30, -5)), e)
    male, female = (a, b)
    peg = male.intersect(beyond)
    assert peg.Volume() > 200, 'perni maschi assenti'
    # ... into the female holes, with radial play smaller than the 0.5 mm probe shift
    lat = math.radians(e.yaw + 90)
    for d in (.5, -.5):
        shifted = peg.translate(cq.Vector(d * math.cos(lat), d * math.sin(lat), 0))
        assert abs(shifted.intersect(female).Volume()) > 1e-3
    up = peg.translate(cq.Vector(0, 0, .5))
    assert abs(up.intersect(female).Volume()) > 1e-3


def test_other_connector_styles():
    for style in ('dovetail', 'puzzle'):
        parts, _ = run_command(dict(kind='modular_track', family=FAM, piece='straight_s', connector=style, supports=False))
        s = parts[0]['_shape']
        assert s.isValid() and len(s.Solids()) == 1
        nxt = s.translate(cq.Vector(100, 0, 0))
        assert s.intersect(nxt).Volume() < 1e-3


# -- supports ----------------------------------------------------------------------------
@pytest.mark.parametrize('levels', [1, 2, 4])
def test_support_height_and_cradle(levels):
    parts, _ = run_command(dict(kind='modular_track', family=FAM, piece='straight_s', elevation=25 * levels, supports=True))
    track, sup = parts[0], parts[1:]
    assert len(sup) == 2 * (levels + 1)          # two supports: foot + risers + head each
    t = placed(track)
    heads = [placed(p) for p in sup if p['mechanical_role'] == 'support_head']
    assert len(heads) == 2
    for h in heads:
        assert t.intersect(h).Volume() < 1e-3
        assert t.distance(h) < .05               # the joint block rests on the cradle floor
    for p in sup:
        assert placed(p).isValid()
    top = max(placed(p).BoundingBox().zmax for p in sup if p['mechanical_role'] == 'support_head')
    assert abs(top - (25 * levels + family(FAM).support_spec().lip)) < .05


# -- vehicles ----------------------------------------------------------------------------
def test_train_runs_on_the_track():
    parts, notes = run_command(dict(kind='track_vehicle', family=FAM, style='classic', modules=2))
    assert len(parts) <= 50
    roles = [p['mechanical_role'] for p in parts]
    assert roles.count('vehicle_body') == 4                      # lead, pilot truck, 2 modules
    assert roles.count('wheel') == 4 * 6 and roles.count('axle') == 4
    assert {p.get('vehicle_unit') for p in parts} == {0, 1, 2, 'pilot'}
    shapes = [placed(p) for p in parts]
    assert all(s.isValid() and len(s.Solids()) == 1 for s in shapes)
    # separate parts never interfere (wheels on pins with clearance, ball in its socket, pilot on its pin)
    _no_interference(parts, shapes)
    # on a straight piece: no collision, running wheels sit on the rails, up-stops under them
    track = piece('straight_xl')[0]['_shape'].translate(cq.Vector(-200, 0, 0))
    for p, s in zip(parts, shapes):
        assert s.intersect(track).Volume() < 1e-3, p['name']
        if p['name'].startswith(('Ruota portante', 'Ruota antisollevamento', 'Ruota laterale')):
            assert s.distance(track) < max(V.GAP, V.RW_GAP, V.GW_GAP) + .05, p['name']   # within the play


def _no_interference(parts, shapes, only_between_units=False):
    boxes = [s.BoundingBox() for s in shapes]
    for i in range(len(shapes)):
        for j in range(i + 1, len(shapes)):
            if only_between_units and parts[i].get('vehicle_unit') == parts[j].get('vehicle_unit'):
                continue
            a, b = boxes[i], boxes[j]
            if a.xmax < b.xmin or b.xmax < a.xmin or a.ymax < b.ymin or b.ymax < a.ymin or a.zmax < b.zmin or b.zmax < a.zmin:
                continue
            assert shapes[i].intersect(shapes[j]).Volume() < 1e-3, (parts[i]['name'], parts[j]['name'])


@pytest.mark.parametrize('lead,module', [('dragon', 'module_open'), ('rocket', 'module_rocket'), ('wooden', 'module_wood')])
def test_all_vehicle_styles_generate(lead, module):
    parts, _ = run_command(dict(kind='track_vehicle', family=FAM, style=lead, module_style=module, modules=1))
    assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in parts)
    body = [p for p in parts if p['mechanical_role'] == 'vehicle_body']
    assert len(body) == 3                                       # lead, pilot truck, module
    assert sum(p['mechanical_role'] == 'wheel' for p in parts) == 3 * 6


# -- circuit -----------------------------------------------------------------------------
def test_closed_circuit_through_mechanical_service():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    ids = ('lift_1', 'curve_90_s', 'curve_90_s', 'drop_1', 'curve_90_s', 'curve_90_s')
    items = [TrackLayoutItem(piece=p) for p in ids]
    plan = plan_layout(family(FAM), items)
    assert plan['closed'], plan['closure_gap']
    cmd = TrackLayoutSettings(family=FAM, items=items, supports=True, vehicle=True)
    r = MechanicalService().execute(Project(), cmd)
    assert all(o['type'] == 'track_part' for o in r.objects)
    roles = [o.get('mechanical_role') for o in r.objects]
    assert roles.count('track') == 6 and roles.count('support_head') == 3 and roles.count('vehicle_body') == 3
    report = build(r.objects)
    assert not report['errors'], report['errors']
    assert len(report['meshes']) == len(r.objects)


# -- kinematics for the run simulator ------------------------------------------------------
def test_vehicle_kinematics_metadata():
    parts, _ = run_command(dict(kind='track_vehicle', family=FAM, style='classic', modules=2))
    mains = [p for p in parts if p.get('vehicle_role')]
    assert [p['vehicle_unit'] for p in mains] == [0, 1, 2]
    lead = mains[0]['track_kinematics']
    assert lead['axles'] == [-V.SET_X] and lead['contact'] == 'rail+upstop'
    assert lead['front_support']['kind'] == 'pilot_roll_pin' and lead['front_support']['x'] == V.PILOT_X
    assert lead['coupler']['joint'] == 'ball_socket' and 'front' not in lead['coupler']
    mod = mains[1]['track_kinematics']
    assert mod['axles'] == [-V.SET_X] and 'front' in mod['coupler']
    # the module socket lies on the rear ball of the car ahead in a straight train
    assert mod['coupler']['front'][0] - V.PITCH == pytest.approx(lead['coupler']['rear'][0])
    pilot = [p for p in parts if p.get('track_kinematics', {}).get('kind') == 'pilot']
    assert len(pilot) == 1 and pilot[0]['vehicle_unit'] == 'pilot'


def test_traverse_nominal_on_a_straight():
    from forma.cad.track.families import coaster_kinematics as K
    w = K.traverse(['straight_xl', 'straight_xl'], modules=2, step=10.)
    assert w['poses'] > 20 and K.passes(w)
    assert w['vertical'] == pytest.approx(V.RW_GAP + V.GAP) and w['lateral'] == pytest.approx(2 * V.GW_GAP)
    assert w['pilot_roll'] < 1e-6 and w['cone'] < 1e-6
    assert w['gap'] == pytest.approx(V.PITCH - V.CAR_L)


@pytest.mark.parametrize('pid', [p.id for p in C.FAMILY.pieces()])
def test_train_traverses_every_piece(pid):
    """Pilot truck + lead + 2 modules run through every catalogue piece (from and back to
    level straights): every wheel stays within its play, pilot roll and coupler cone within
    reach, the car bodies never touch (sampled every 8 mm of the pilot position)."""
    from forma.cad.track.families import coaster_kinematics as K
    w = K.traverse(K.chain_for(pid), modules=2, step=8.)
    assert K.passes(w), w


@pytest.mark.parametrize('chain', [['straight_l', 'curve_90_s', 'curve_90_s', 'straight_l'],
                                   ['straight_xl', 'loop', 'straight_xl']])
def test_posed_train_parts_do_not_interfere(chain):
    """The real B-rep parts of the train, placed at the poses of the traverse with the
    largest coupler angle (tightest curve, inside of the loop): no part of one unit enters
    another (ball in socket, drawbars, bodies, pilot truck in the nose cavity)."""
    import numpy as np
    from forma.cad.track.families import coaster_kinematics as K
    track = K.Track(chain)
    best = None
    for s in np.arange(260., track.length - 2., 6.):
        units = K.place_train(track, s, 2)
        if units is None:
            continue
        cars = [u for u in units if u[2] != 'pilot']
        cone = max(math.degrees(math.acos(min(1., float(a[0].R[:, 0] @ b[0].R[:, 0])))) for a, b in zip(cars, cars[1:]))
        if best is None or cone > best[0]:
            best = (cone, units)
    assert best and best[0] > 20
    parts, _ = run_command(dict(kind='track_vehicle', family=FAM, style='classic', modules=2))
    units = best[1]
    pose_of = {'pilot': units[0], 0: units[1], 1: units[2], 2: units[3]}
    shapes = []
    for p in parts:
        u = p['vehicle_unit']
        pose, _, kind, _ = pose_of[u]
        M = K.unit_transform(pose, kind, u if isinstance(u, int) else 0)
        shapes.append(K.transform_shape(placed(p), M))
    _no_interference(parts, shapes, only_between_units=True)


# -- curated examples in the run simulator ----------------------------------------------------
from forma.cad.track.families.coaster_examples import EXAMPLES  # noqa: E402


@pytest.mark.parametrize('ex', EXAMPLES, ids=[e['id'] for e in EXAMPLES])
def test_example_runs_in_the_simulator_without_errors(ex):
    """Every curated circuit: the train (lead + 2 modules) completes the lap under gravity
    (chain lift, friction, brakes, station) and fits everywhere: 0 errors in the simulator."""
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    r = simulate(TrackSimRequest(family=FAM, items=[{'piece': p} for p in ex['items']], train={'modules': 2}))
    assert r['closed']
    errors = [(i['kind'], i['message']) for i in r['issues'] if i['severity'] == 'error']
    assert not errors, errors[:5]


# -- fits (docs/FITS.md) -------------------------------------------------------------------------
def test_fits_move_the_right_features():
    """Legacy (no fits) keeps the historical numbers; explicit fits move only their features:
    loose -> wheel bores and roll-pin bore, press -> pin / axle seats and peg joints,
    snap -> the ball socket. The running gaps on the rails never change."""
    from forma.domain.fits import Fits, resolve
    from forma.cad.track.joints import joint_clearance
    legacy = V.Fit(None, .25)
    assert (legacy.loose, legacy.press, legacy.snap) == (.25, .1, V.SOCKET_CL)
    f = V.Fit(Fits(loose=.4, press=.05, snap=.3), .25)
    assert (f.loose, f.press, f.snap) == (.4, .05, .3)
    # peg joints of the pieces follow the press fit, legacy the single clearance
    spec = family(FAM).joint_spec('auto')
    assert joint_clearance(spec, .25, resolve(Fits(press=.07, sliding=.4), .25)) == .07
    assert joint_clearance(spec, .25, resolve(None, .25)) == .25

    def train(fits):
        parts = V.build_train(family(FAM).vehicle('classic', 'lead'), [family(FAM).vehicle('module_open', 'module')],
                              .25, {}, fits)
        return {p['name']: p['_shape'] for p in parts}
    a = train(None)
    assert a['Vagoncino classico'].Volume() == pytest.approx(train(resolve(None, .25))['Vagoncino classico'].Volume(), abs=1e-6)
    b = train(resolve(Fits(loose=.4, press=.1, snap=V.SOCKET_CL), .25))          # only loose changes
    c = train(resolve(Fits(loose=.25, press=.1, snap=.3), .25))                  # only snap changes
    wheel = 'Ruota portante testa posteriore sinistra'
    # bore r from 1.25 + .25 to 1.25 + .4 through the wheel width: less material, nothing else
    assert b[wheel].Volume() < a[wheel].Volume()
    pin = 'Perno ruota laterale testa posteriore sinistra'
    assert a[pin].Volume() == pytest.approx(b[pin].Volume(), abs=1e-6)             # pins are not loose features
    # wider snap fit: larger socket cavity on the module only; the lead (ball) is unchanged
    assert c['Carrozza aperta 1'].Volume() < a['Carrozza aperta 1'].Volume()
    assert c['Vagoncino classico'].Volume() == pytest.approx(a['Vagoncino classico'].Volume(), abs=1e-3)
    assert c[wheel].Volume() == pytest.approx(a[wheel].Volume(), abs=1e-6)
    # running gaps are kinematics, never fits
    assert (V.GAP, V.RW_GAP, V.GW_GAP) == (.3, .2, .5)
