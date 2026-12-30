"""Terrarium kit: every combination must be buildable, separate and assemblable."""
import json
import math

import pytest

from forma.cad import terrarium as T
from forma.cad.terrarium.equipment import CATALOG
from forma.cad.terrarium.joints import DRAWER_JOINTS, FRAME_JOINTS
from forma.cad.terrarium.materials import FRAME_MATERIALS
from forma.domain.terrarium import TerrariumSettings

CAT = T.catalog()
PRESETS = {p['id']: p for p in CAT['presets']}


def cmd(modules, **kw):
    return dict(kind='terrarium', modules=modules, **kw)


def module(kind='habitat', id='a', **kw):
    d = json.loads(json.dumps(next(m['defaults'] for m in CAT['modules'] if m['id'] == kind)))
    sides = kw.pop('sides', {})
    d.update(id=id, **kw)
    for k, v in sides.items():
        d['sides'][k] = {**d['sides'][k], **v}
    return d


def world(p):
    s = p['_shape']
    yaw = math.degrees(p['rotation'][2])
    if yaw:
        s = s.rotate((0, 0, 0), (0, 0, 1), yaw)
    return s.translate(tuple(p['position']))


def build(command):
    """Parts of a command, checked: single valid solids that never share material."""
    parts, notes = T.run_command(command)
    shapes = [world(p) for p in parts]
    for p, s in zip(parts, shapes):
        assert s.isValid() and len(s.Solids()) == 1 and s.Volume() > 0, p['name']
    boxes = [s.BoundingBox() for s in shapes]
    for i, a in enumerate(boxes):
        for j in range(i):
            b = boxes[j]
            if all(getattr(a, k + 'min') < getattr(b, k + 'max') - .02 and getattr(b, k + 'min') < getattr(a, k + 'max') - .02 for k in 'xyz'):
                v = shapes[i].intersect(shapes[j]).Volume()
                assert v < .5, (parts[i]['name'], parts[j]['name'], round(v, 1))
    return parts, notes


@pytest.mark.parametrize('pid', PRESETS)
def test_presets_have_no_overlapping_parts(pid):
    parts, notes = build(cmd(PRESETS[pid]['modules']))
    assert len(parts) <= T.MAX_PARTS
    assert not [n for n in notes if n.startswith('⚠')], notes


@pytest.mark.parametrize('joint', FRAME_JOINTS)
def test_every_frame_joint(joint):
    build(cmd([module(lip_height=60, sides=dict(front=dict(fill='double_door'), top=dict(fill='wood')))], frame=dict(joint=dict(kind=joint))))


@pytest.mark.parametrize('mat', FRAME_MATERIALS)
def test_every_material(mat):
    build(cmd([module(sides=dict(front=dict(fill='sliding')))], frame=dict(material=mat, joint=dict(kind=FRAME_MATERIALS[mat].joints[0]))))


def test_material_refuses_a_joint_it_cannot_take():
    with pytest.raises(ValueError, match='non adatto'):
        T.plan(cmd([module()], frame=dict(material='aluminium')))


@pytest.mark.parametrize('joint', DRAWER_JOINTS)
def test_every_drawer_joint(joint):
    parts, _ = build(cmd([module('drawers', height=300, drawers=dict(rows=2, columns=2, joint=joint))]))
    assert sum(p['name'].endswith('frontale') for p in parts) == 4


@pytest.mark.parametrize('side', ['front', 'back', 'left', 'right'])
@pytest.mark.parametrize('fill', ['door', 'double_door', 'sliding', 'glass', 'mesh', 'open'])
def test_every_window_on_every_side(side, fill):
    parts, _ = build(cmd([module(lip_height=0, sides={side: dict(fill=fill)})]))
    panes = [p for p in parts if p['terrarium_role'] == 'pane']
    assert len(panes) == dict(door=1, double_door=2, sliding=2).get(fill, 0) + (2 if side != 'front' else 0)


@pytest.mark.parametrize('side,axis,sign', [('front', 1, -1), ('back', 1, 1), ('left', 0, -1), ('right', 0, 1)])
@pytest.mark.parametrize('hinge', ['left', 'right'])
def test_doors_swing_outward_and_hang_from_the_chosen_side(side, axis, sign, hinge):
    m = module(lip_height=0, width=600, depth=500, sides={side: dict(fill='door', hinge=hinge, framed=False)})
    closed, opened = (next(p for p in T.run_command(cmd([m], opening=o))[0] if 'lastra' in p['name'] and p['name'].startswith('Vano terrario · Anta')) for o in (0, .9))
    a, b = world(closed).Center().toTuple(), world(opened).Center().toTuple()
    assert (b[axis] - a[axis]) * sign > 100                    # outward
    seen_right = {'front': 1, 'back': -1, 'left': -1, 'right': 1}[side]
    toward = (b[1 - axis] - a[1 - axis]) * seen_right          # the leaf moves toward its hinge
    assert toward < -100 if hinge == 'left' else toward > 100


def test_opening_moves_drawers_and_sliding_panes_without_collisions():
    mods = [module('drawers', 'b', height=260), module('habitat', 'h', on='b', sides=dict(front=dict(fill='sliding')))]
    build(cmd(mods, opening=1.))


def test_frameless_and_unhinged_variants():
    build(cmd([module(lip_height=0, sides=dict(front=dict(fill='double_door', framed=False, pane='acrylic')))]))


# ------------------------------------------------------------------ stacking
def test_smaller_modules_get_support_beams_and_pins():
    mods = [module('habitat', 'b', width=900, sides=dict(top=dict(fill='wood'))),
            module('habitat', 'c', on='b', width=400, depth=350, height=300)]
    parts, notes = build(cmd(mods))
    assert sum(p['terrarium_role'] == 'beam' for p in parts) == 2
    assert sum('superiore' in p['name'] and p['terrarium_module'] == 'b' and p['terrarium_role'] == 'panel' for p in parts) == 3
    assert any('traverse' in n for n in notes)
    hw = {h['name']: h['count'] for h in T.plan(cmd(mods))['hardware']}
    assert next(n for k, n in hw.items() if k.startswith('Spinotto')) == 4     # every post stands on a beam


def test_positions_alignment_and_side_by_side_towers():
    mods = [module('drawers', 'b', width=1000), module('habitat', 'l', on='b', width=400, align_x='left'),
            module('habitat', 'r', on='b', width=400, align_x='right', offset_x=-10), module('legs', 'x', width=300)]
    pos = {m['id']: (m['x'], m['z']) for m in T.plan(cmd(mods))['modules']}
    assert pos == {'b': (0, 0), 'l': (0, 300), 'r': (590, 300), 'x': (1000, 0)}


@pytest.mark.parametrize('mods,text', [
    ([dict(id='a', width=600), dict(id='b', on='a', width=600, offset_x=400)], 'non è stabile'),
    ([dict(id='a'), dict(id='b', on='a', width=300), dict(id='c', on='a', width=300)], 'stesso spazio'),
    ([dict(id='a', on='b'), dict(id='b')], 'prima nell’elenco'),
    ([dict(id='a'), dict(id='a')], 'due volte'),
    ([dict(id='a', width=120, sides=dict(front=dict(fill='double_door')))], 'troppo strette'),
    ([dict(id='a', height=85)], 'troppo bassa'),
])
def test_impossible_builds_are_refused_in_italian(mods, text):
    with pytest.raises(ValueError, match=text):
        T.plan(cmd(mods))


def test_drawers_and_beams_together():
    build(cmd([module('drawers', 'b', width=1000, drawers=dict(rows=1, columns=3)), module('habitat', 'c', on='b', width=420, lip_height=0)]))


def test_lip_vents_shelves_and_slotted_frame():
    m = module(height=700, lip_height=70, lip_vents=True, shelves=[dict(height=350), dict(height=520, width=250, depth=200, side='right')])
    build(cmd([m]))
    build(cmd([m], frame=dict(material='aluminium', joint=dict(kind='bracket'))))


# ----------------------------------------------------------------- equipment
@pytest.mark.parametrize('did', [d for d in CATALOG if not CATALOG[d].port])
def test_every_device_on_every_surface_it_allows(did):
    items = {m: dict(type=did, mount=m, y={'ceiling': 30, 'floor': 0, 'shelf': 0}.get(m, 150), length=150 if CATALOG[did].size[0] > 150 else 0) for m in CATALOG[did].mounts}
    m = module(width=700, height=600, lip_height=0, shelves=[dict(height=250, width=640, depth=250)], sides=dict(left=dict(fill='wood')))
    for mount, item in items.items():
        parts, notes = T.run_command(cmd([{**m, 'equipment': [item]}]))
        dev = next(p for p in parts if p['terrarium_role'] == 'device')
        assert dev['manufacturing_reference'] and not [n for n in notes if n.startswith('⚠')], (mount, notes)
        s = world(dev)
        for p in parts:
            if p is not dev:
                assert s.intersect(world(p)).Volume() < .5, (mount, p['name'])


def test_tube_clips_are_printable_and_hold_the_tube():
    parts, _ = T.run_command(cmd([module(equipment=[dict(type='neon_t5', mount='ceiling')])]))
    clips = [p for p in parts if p['terrarium_role'] == 'clip']
    tube = next(p for p in parts if p['terrarium_role'] == 'device')
    assert len(clips) == 2 and not any(c.get('manufacturing_reference') for c in clips)
    down = world(tube).translate((0, 0, -6))
    assert all(down.intersect(world(c)).Volume() > 1 for c in clips)      # pulling the tube out must open the clip


def test_device_problems_are_explained():
    with pytest.raises(ValueError, match='esce dallo spazio'):
        T.plan(cmd([module(equipment=[dict(type='neon_t8', mount='ceiling', length=2000)])]))
    with pytest.raises(ValueError, match='serve un pannello'):
        T.plan(cmd([module(sides=dict(back=dict(fill='open')), equipment=[dict(type='camera', mount='back')])]))
    twice = [dict(type='camera', mount='back'), dict(type='camera', mount='back', x=5)]
    assert any('tocca' in n for n in T.plan(cmd([module(equipment=twice)]))['notes'])


def test_cable_hole_goes_through_wood_only():
    def volume(hole):
        parts, _ = T.run_command(cmd([module(equipment=[dict(type='camera', mount='back', cable_hole=hole)])]))
        return next(p['_shape'].Volume() for p in parts if p['name'].endswith('Pannello posteriore'))
    assert volume(False) - volume(True) == pytest.approx(math.pi * 9 * 6, rel=.01)


def test_snap_faces_lie_on_the_real_surfaces():
    parts, _ = T.run_command(cmd([module(shelves=[dict(height=250, width=300)])]))
    faces = {f['label'].split(' · ')[1]: (p, f) for p in parts for f in p.get('snap_faces', [])}
    assert {'Fondo', 'Piano 1', 'Parete posteriore'} <= set(faces)
    assert world(faces['Piano 1'][0]).BoundingBox().zmax == pytest.approx(250)


# ------------------------------------------------------------- plan and API
def test_plan_agrees_with_the_solids():
    c = cmd(PRESETS['tower']['modules'])
    p, (parts, _) = T.plan(c), T.run_command(c)
    assert p['part_count'] == len(parts) == len(p['elevation'])
    assert sum(r['count'] for r in p['cut_list']) == sum(x['terrarium_role'] not in ('device', 'hinge', 'knob') for x in parts)
    boxes = [world(x).BoundingBox() for x in parts]
    assert p['size']['height'] == pytest.approx(max(b.zmax for b in boxes))
    post = next(r for r in p['cut_list'] if 'Montante' in r['name'] and r['length'] == 420)
    assert (post['width'], post['thickness'], post['count']) == (30, 30, 4)


def test_print_layout_spreads_every_part_on_the_floor():
    parts, _ = T.run_command(cmd(PRESETS['single']['modules'], layout='print'))
    from forma.cad.geometry import solid
    from forma.cad.brep_kit import finalize
    done = finalize(TerrariumSettings.model_validate(cmd(PRESETS['single']['modules'], layout='print')), parts)
    boxes = [solid(o, {o['id']: o}, {}).BoundingBox() for o in done]
    assert all(abs(b.zmin) < .01 for b in boxes)
    for i, a in enumerate(boxes):
        for b in boxes[:i]:
            assert not (a.xmin < b.xmax - .1 and b.xmin < a.xmax - .1 and a.ymin < b.ymax - .1 and b.ymin < a.ymax - .1)


def test_service_regenerates_and_replaces_the_group():
    from forma.cad.track import store
    from forma.domain.models import Project
    from forma.domain.mechanical import MechanicalRequest
    from forma.services.mechanical import MechanicalService
    c = cmd([module(lip_height=0)])
    req = MechanicalRequest.model_validate(dict(project=Project(name='t').model_dump(mode='json'), command=c))
    first = MechanicalService().execute(req.project, req.command)
    glass = [o for o in first.objects if o['name'].endswith('Vetro fisso sinistro')]
    assert glass[0]['id'] in first.reference_ids and first.objects[0]['mechanical_recipe']['kind'] == 'terrarium'
    recipe = first.objects[3]['track_recipe']
    before = store.shape_for(recipe).Volume()
    assert store._regenerate(recipe['command'], recipe['explicit'])[3].Volume() == pytest.approx(before)
    group = first.objects[0]['mechanical_group']
    project = req.project.model_copy(update=dict(cad_objects=first.objects))
    again = MechanicalService().execute(project, req.command.model_copy(update=dict(replace_group=group, opening=.5)))
    assert len(again.objects) == len(first.objects) and {o['mechanical_group'] for o in again.objects} == {group}


def test_api_catalog_and_plan():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.terrarium import router
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    cat = client.get('/terrarium/catalog').json()
    assert {m['id'] for m in cat['modules']} == {'drawers', 'habitat', 'electronics', 'lid', 'legs'}
    for m in cat['modules']:                       # every component works alone, as it comes from the menu
        r = client.post('/terrarium/plan', json=cmd([m['defaults']]))
        assert r.status_code == 200, (m['id'], r.text)
    bad = client.post('/terrarium/plan', json=cmd([module(height=80)]))
    assert bad.status_code == 422 and 'troppo bassa' in bad.json()['detail']


@pytest.mark.parametrize('side', ['left', 'right', 'back'])
@pytest.mark.parametrize('fill', ['sliding', 'door'])
def test_windows_leave_room_for_what_is_inside(side, fill):
    frame = dict(post=40)
    neon = [dict(type='neon_t5', mount='ceiling')]
    build(cmd([module(sides={side: dict(fill=fill)}, shelves=[dict(height=250)], equipment=neon)], frame=frame))
    build(cmd([module('drawers', sides={side: dict(fill=fill)})], frame=frame))


def test_a_shelf_skips_the_side_without_room_but_needs_two():
    build(cmd([module(sides=dict(left=dict(fill='sliding')), shelves=[dict(height=250)])]))
    with pytest.raises(ValueError, match='meno di due lati'):
        T.plan(cmd([module(sides=dict(left=dict(fill='sliding'), back=dict(fill='sliding')), shelves=[dict(height=250)])]))


@pytest.mark.parametrize('kind', ['habitat', 'drawers', 'electronics'])
@pytest.mark.parametrize('post', [20, 25])
def test_thin_aluminium_profiles_stay_in_one_piece(kind, post):
    build(cmd([module(kind)], frame=dict(material='aluminium', post=post, joint=dict(kind='bracket'))))


@pytest.mark.parametrize('post', range(16, 25))
def test_posts_too_thin_for_runners_are_explained(post):
    with pytest.raises(ValueError, match='troppo'):
        T.plan(cmd([module('drawers')], frame=dict(post=post)))


def test_drawer_fronts_thicker_than_posts_are_refused():
    m = module('drawers')
    m['drawers']['front_thickness'] = 30
    with pytest.raises(ValueError, match='frontali'):
        T.plan(cmd([m], frame=dict(post=25)))


def test_ready_models_leave_room_to_grow():
    for p in CAT['presets']:
        assert T.plan(cmd(p['modules']))['part_count'] <= T.MAX_PARTS - 20, p['id']


def test_a_scene_holds_several_large_terrariums():
    """Three of the largest preset: saved, copied, meshed, and every designed joint really checked."""
    import copy
    from forma.domain.limits import MAX_SCENE_OBJECTS
    from forma.domain.models import Project
    from forma.services.cad import CadService
    from forma.services.mechanical import MechanicalService
    from forma.services.portable_project import copy_blockers
    one = MechanicalService().execute(Project(name='x'), TerrariumSettings(**cmd(PRESETS['tower']['modules']))).objects
    scene = []
    for i in range(3):
        for o in one:
            c = copy.deepcopy(o)
            c['id'] += f'-{i}'
            c['mechanical_group'] = f'g{i}'
            c['position'][0] += 2500 * i
            scene.append(c)
    assert 300 < len(scene) <= MAX_SCENE_OBJECTS
    project = Project(name='grande', cad_objects=scene)
    assert not copy_blockers(project)
    report = CadService().mesh(scene)
    assert not report['errors'] and len(report['meshes']) == len(scene)
    assert report['interference']['complete'] and not report['interference']['issues']
    with pytest.raises(ValueError):
        Project(name='troppi', cad_objects=[dict(one[0], id=str(i)) for i in range(MAX_SCENE_OBJECTS + 1)])
