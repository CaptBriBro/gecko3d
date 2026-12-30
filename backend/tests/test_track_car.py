"""Car track family: catalogue, pieces, joints, supports, vehicles, circuit."""
import math

import cadquery as cq
import pytest

from forma.cad.track import run_command, catalog, family
from forma.cad.track.path import end_pose
from forma.domain.track import TrackPath, TrackLayoutSettings, TrackLayoutItem
from forma.cad.track.families.car import FAMILY, STEP, DECK_W, LANE_U, SLAB

GROUPS = {'Rettilinei', 'Curve', 'Curve sopraelevate', 'Salite e discese', 'Speciali', 'Adattatori'}


def _piece(pid, **kw):
    elev = 80. if TrackPath.model_validate(FAMILY.piece(pid).path).rise < 0 else 0.
    parts, _ = run_command(dict(kind='modular_track', family='car', piece=pid, supports=False, elevation=elev, **kw))
    return parts, elev


def _placed(part):
    s = part['_shape']
    rz = math.degrees(part['rotation'][2])
    if abs(rz) > 1e-9:
        s = s.rotate((0, 0, 0), (0, 0, 1), rz)
    return s.translate(tuple(part['position']))


def test_catalogue():
    assert family('car') is FAMILY
    cat = catalog('car')[0]
    assert cat['support_style'] == 'pillar' and cat['height_step'] == STEP and cat['deck_width'] == DECK_W
    pieces = FAMILY.pieces()
    assert len(pieces) >= 22
    assert len({p.id for p in pieces}) == len(pieces)
    assert {p.group for p in pieces} == GROUPS
    leads = [v for v in FAMILY.vehicles() if v.role == 'lead']
    mods = [v for v in FAMILY.vehicles() if v.role == 'module']
    assert len(leads) >= 3 and len(mods) >= 2
    for p in pieces:
        e = end_pose(TrackPath.model_validate(p.path))
        assert abs(e.z / STEP - round(e.z / STEP)) < 1e-6, p.id
        turn = TrackPath.model_validate(p.path).turn
        assert abs((e.yaw - turn + 180) % 360 - 180) < 1e-4, p.id          # level ends, exact heading


@pytest.mark.parametrize('pid', [p.id for p in FAMILY.pieces()])
def test_piece_valid(pid):
    parts, elev = _piece(pid)
    for p in parts:
        s = p['_shape']
        assert s.isValid() and len(s.Solids()) == 1, (pid, p['name'])
    deck = parts[0]['_shape']                     # local frame (elevation is in the position)
    bb = deck.BoundingBox()
    path = TrackPath.model_validate(FAMILY.piece(pid).path)
    # deck underside never below the lower end (banked curves pivot on the inner edge)
    assert bb.zmin >= min(0., path.rise) - 0.05, (pid, bb.zmin)
    # flat seat at the joints: the deck bottom at both ends lies on the joint level
    e = end_pose(path)
    for (x, y, z, yaw), role in (((0., 0., 0., 0.), FAMILY.piece(pid).ends[0]), ((e.x, e.y, e.z, e.yaw), FAMILY.piece(pid).ends[1])):
        if role == 'none':
            continue
        a = math.radians(yaw)
        for w in (4., -4.):
            px, py = x + w * math.cos(a), y + w * math.sin(a)
            for u in (-42., 0., 42.):
                qx, qy = px - u * math.sin(a), py + u * math.cos(a)
                probe = cq.Solid.makeBox(.4, .4, .4, cq.Vector(qx - .2, qy - .2, z - .3))
                if deck.intersect(probe).Volume() > 1e-3:
                    break
            else:
                continue
            break
        else:
            pytest.fail(f'{pid}: no deck at the joint seat')


def _mate(a_id, b_id='straight_s'):
    """Male end of A against the female start of B placed at A's end pose."""
    a, _ = run_command(dict(kind='modular_track', family='car', piece=a_id, supports=False))
    b, _ = run_command(dict(kind='modular_track', family='car', piece=b_id, supports=False))
    e = end_pose(TrackPath.model_validate(FAMILY.piece(a_id).path))
    A = a[0]['_shape']
    B = b[0]['_shape'].rotate((0, 0, 0), (0, 0, 1), e.yaw).translate((e.x, e.y, e.z))
    # the male tongues: the part of A beyond its end plane
    t = (math.cos(math.radians(e.yaw)), math.sin(math.radians(e.yaw)))
    half = cq.Solid.makeBox(40, 200, 40, cq.Vector(.5, -100, -10)).rotate((0, 0, 0), (0, 0, 1), e.yaw).translate((e.x, e.y, e.z))
    tongues = A.intersect(half)
    return A, B, tongues, e.z


@pytest.mark.parametrize('a_id', ['straight_m', 'curve_90', 'ramp_up_1', 'chicane'])
def test_joint_mating(a_id):
    A, B, tongues, z = _mate(a_id)
    assert len(tongues.Solids()) == 2 and tongues.Volume() > 2 * 250      # two puzzle tongues, 6 mm thick
    # clearance everywhere: the touching end faces may only leave zero-thickness slivers
    common = A.intersect(B)
    assert common.Volume() < .1
    for sol in common.Solids():
        b = sol.BoundingBox()
        assert min(b.xlen, b.ylen, b.zlen) < 1e-3
    # each tongue sits inside B's socket: within B's outline, not overlapping its material
    bb, tb = B.BoundingBox(), tongues.BoundingBox()
    assert tb.zmin > z - 1e-3 and tb.zmax < z + SLAB + 1e-3
    hull = cq.Solid.makeBox(bb.xlen, bb.ylen, bb.zlen, cq.Vector(bb.xmin, bb.ymin, bb.zmin))
    assert abs(tongues.intersect(hull).Volume() - tongues.Volume()) < 1e-3


def test_joint_styles_and_adapters():
    for style in ('dovetail', 'peg'):
        parts, _ = run_command(dict(kind='modular_track', family='car', piece='straight_s', supports=False, connector=style))
        assert parts[0]['_shape'].isValid() and len(parts[0]['_shape'].Solids()) == 1
    mm, _ = run_command(dict(kind='modular_track', family='car', piece='adapter_mm', supports=False))
    ff, _ = run_command(dict(kind='modular_track', family='car', piece='adapter_ff', supports=False))
    bm, bf = mm[0]['_shape'].BoundingBox(), ff[0]['_shape'].BoundingBox()
    assert bm.xmin < -10 and bm.xmax > 70          # tongues at both ends
    assert bf.xmin > -1e-3 and bf.xmax < 60 + 1e-3  # sockets only


def test_supports():
    spec = FAMILY.support_spec()
    assert spec.style == 'pillar' and spec.step == STEP and spec.cradle_width == DECK_W
    for levels in (1, 3):
        parts, _ = run_command(dict(kind='track_support', family='car', levels=levels))
        assert len(parts) == levels + 1
        for p in parts:
            assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1
        head = parts[-1]
        floor_top = head['position'][2] + spec.head_height
        assert abs(floor_top - levels * STEP) < 1e-6
        hb = head['_shape'].BoundingBox()
        assert hb.ylen >= DECK_W + 4
    # an elevated piece gets supports whose cradle meets the deck underside
    parts, _ = run_command(dict(kind='modular_track', family='car', piece='straight_m', elevation=40))
    deck = parts[0]['_shape'].translate(tuple(parts[0]['position']))
    heads = [p for p in parts if p.get('mechanical_role') == 'support_head']
    assert len(heads) == 2
    for h in heads:
        assert _placed(h).intersect(deck).Volume() < 1e-3


@pytest.mark.parametrize('lead,module', [('coupe', 'rimorchio'), ('f1', 'roulotte'), ('truck', 'bisarca')])
def test_vehicles(lead, module):
    parts, _ = run_command(dict(kind='track_vehicle', family='car', style=lead, module_style=module, modules=1))
    for p in parts:
        assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1, p['name']
    roles = [p['mechanical_role'] for p in parts]
    assert roles.count('axle') >= 2 and roles.count('wheel') >= 6
    bodies = [p for p in parts if p['mechanical_role'] == 'vehicle_body']
    assert len(bodies) == 2
    shapes = {id(p): _placed(p) for p in parts}
    # separate wheels / axles do not interfere with the bodies (clearance in the bores)
    for body in bodies:
        for p in parts:
            if p['mechanical_role'] in ('wheel', 'axle'):
                assert shapes[id(body)].intersect(shapes[id(p)]).Volume() < 1e-3, (body['name'], p['name'])
    # wheels stand on the road (z = SLAB) in the right lane, within the lane
    allbb = [shapes[id(p)].BoundingBox() for p in parts]
    assert min(b.zmin for b in allbb) < SLAB                      # guide pins dip into the slot
    tyres = [shapes[id(p)].BoundingBox() for p in parts if p['name'].startswith('Pneumatico')]
    assert all(abs(b.zmin - SLAB) < 1e-3 for b in tyres)
    assert all(-LANE_U - 19 < b.ymin and b.ymax < -LANE_U + 19 for b in allbb)
    # lead faces +X, module trails toward -X, its drawbar cup rests on the lead's tow ball:
    # both pivots are the ball centre, the cup clears the ball (bodies do not intersect, below)
    l, m = bodies
    assert l['vehicle_role'] == 'lead' and m['vehicle_role'] == 'module'
    pin, eye = l['track_hitch']['rear_pin'], m['track_hitch']['front_eye']
    assert math.dist(pin, eye) < 1e-9
    assert shapes[id(l)].intersect(shapes[id(m)]).Volume() < 1e-3
    assert shapes[id(m)].BoundingBox().xmax < shapes[id(l)].BoundingBox().xmax


def test_closed_circuit_service():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    items = ['start_finish', 'straight_m', 'curve_180', 'ramp_up_1', 'ramp_down_1', 'curve_180']
    cmd = TrackLayoutSettings(family='car', items=[TrackLayoutItem(piece=i) for i in items], vehicle=True)
    r = MechanicalService().execute(Project(), cmd)
    assert any('Circuito chiuso' in n for n in r.warnings)
    tracks = [o for o in r.objects if o['type'] == 'track_part']
    assert len(tracks) == len(r.objects) and any(o.get('mechanical_role') == 'support_head' for o in tracks)
    mesh = build(r.objects)
    assert not mesh['errors'] and len(mesh['meshes']) == len(r.objects)


# --- run simulator (car_simkin) ----------------------------------------------------------
def test_jump_running_line_lands_on_the_ramp():
    """Kicker deck + flight parabola end exactly where (and as steep as) the landing ramp starts,
    and the flight is gentle enough for a car at the simulator's default speed (no negative g)."""
    from forma.cad.track import _path
    from forma.cad.track.path import frames as path_frames
    from forma.cad.track.families import car as C, car_simkin as K
    pk, path_k = _path(FAMILY, 'jump_kicker', None)
    pl, path_l = _path(FAMILY, 'jump_landing', None)
    fk = K.frames(pk, path_k, {}, path_frames(path_k))
    fl = K.frames(pl, path_l, {}, path_frames(path_l))
    end = fk[-1]
    assert end.p[0] == pytest.approx(C.KICK_LEN + C.KICK_GAP, abs=1e-6) and end.p[2] == pytest.approx(C.LAND_H, abs=1e-6)
    assert fl[0].p[2] == pytest.approx(C.LAND_H, abs=1e-6) and fl[0].p[0] == pytest.approx(0, abs=1e-6)
    assert sum(a * b for a, b in zip(end.t, fl[0].t)) > math.cos(math.radians(.5))
    assert all(b.s > a.s for a, b in zip(fk, fk[1:]))
    assert C.FLIGHT_CURV * K.PROFILE['speed'] ** 2 < 9810.


def test_loop_is_single_cars_only():
    from forma.cad.track.families import car_simkin as K
    ids = ['start_finish', 'loop', 'straight_m']
    assert K.layout_issues(ids, 0) == []
    (sev, k, msg), = K.layout_issues(ids, 2)
    assert sev == 'error' and k == 1 and 'rimorchi' in msg
    assert 'rimorchi' in FAMILY.piece('loop').description


def test_truck_is_kept_out_of_the_loop():
    """The tractor bottoms out in the 110 mm loop (simulator): the vehicle-aware rule flags it
    up front; coupé and F1 are allowed (they run it, see test_light_cars_run_ramps_jumps_and_the_loop)."""
    from forma.cad.track.families import car_simkin as K
    ids = ['start_finish', 'loop', 'straight_m']
    (sev, k, msg), = K.layout_issues(ids, 0, vehicle=dict(lead='truck', module=None, modules=0))
    assert sev == 'error' and k == 1 and 'camion' in msg.lower()
    for lead in ('coupe', 'f1'):
        assert K.layout_issues(ids, 0, vehicle=dict(lead=lead, module=None, modules=0)) == []
    assert K.layout_issues(['start_finish', 'straight_m'], 0, vehicle=dict(lead='truck')) == []


@pytest.mark.parametrize('ex', __import__('forma.cad.track.families.car_examples', fromlist=['EXAMPLES']).EXAMPLES,
                         ids=lambda e: e['id'])
def test_examples_simulate_without_errors(ex):
    """Every curated circuit runs with its train (default: lead + 2 trailers; loops: lead only)."""
    from forma.cad.track.simulate import simulate
    from forma.cad.track.families import car_simkin as K
    from forma.domain.track_sim import TrackSimRequest
    train = ex.get('train', {})
    assert not K.layout_issues(ex['items'], train.get('modules', 2), vehicle=dict(lead=train.get('style', train.get('lead', 'auto'))))
    r = simulate(TrackSimRequest(family='car', items=[{'piece': p} for p in ex['items']], train=train))
    assert r['closed'] and r['summary']['collision_checked']
    assert r['summary']['errors'] == 0, [i['message'] for i in r['issues'] if i['severity'] == 'error']


@pytest.mark.parametrize('lead', ['coupe', 'f1'])
def test_light_cars_run_ramps_jumps_and_the_loop(lead):
    """Regression: the F1 used to scrape its 2.2 mm front wing in every valley (ramps, landing,
    loop entry). Every light car must climb, jump and loop without errors."""
    from forma.cad.track.simulate import simulate
    from forma.domain.track_sim import TrackSimRequest
    for items, mods in ((['straight_m', 'ramp_up_2', 'straight_m', 'ramp_down_2', 'straight_m'], 1),
                        (['straight_m', 'jump_kicker', 'jump_landing', 'straight_m'], 1),
                        (['straight_m', 'loop', 'straight_m'], 0)):
        r = simulate(TrackSimRequest(family='car', items=[{'piece': p} for p in items], supports=False,
                                     train=dict(style=lead, modules=mods), max_steps=40))
        assert r['summary']['errors'] == 0, (items, [i['message'] for i in r['issues'] if i['severity'] == 'error'][:3])
        assert r['summary']['min_underside'] > 0
