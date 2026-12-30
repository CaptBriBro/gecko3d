"""Paving, benches, lamps, fountains, the whole square; service and API."""
import itertools

import cadquery as cq
import pytest

from scenery_checks import PRESETS, build, cmd, flat_below, gap, named, probe, shared, world
from forma.cad import scenery as S
from forma.cad.castle.services import LED_BODY

PATTERNS = ['cobble', 'slabs', 'herringbone', 'flagstone', 'fan', 'rings']


@pytest.mark.parametrize('pattern', PATTERNS)
@pytest.mark.parametrize('shape', ['square', 'round'])
def test_paving_patterns(pattern, shape):
    p = build(cmd('paving', paving=dict(shape=shape, pattern=pattern, width=90, depth=70, kerb=True)))[0][0]
    flat_below(p, 2500)
    f = p['snap_faces'][0]
    x0, x1, y0, y1 = f['area']
    over = cq.Solid.makeBox(x1 - x0, y1 - y0, 20, cq.Vector(x0, y0, f['level'] + .001))
    assert f['level'] == 4 and shared(p['_shape'], over) < 1e-2                         # other pieces stand flat on it


@pytest.mark.parametrize('shape', ['road', 'curve', 'cross', 'tee'])
def test_road_pieces_join_with_the_same_key(shape):
    c = dict(shape=shape, width=50, depth=110 if shape != 'road' else 80, kerb=True)
    parts, _ = build(cmd('paving', clearance=.25, paving=c))
    body, keys = parts[0], named(parts, 'Chiave')
    assert len(keys) == {'road': 1, 'curve': 1, 'cross': 2, 'tee': 2}[shape]
    for k in keys:
        gap(k, body, .25, _along(k), slack=.09)


def _along(k):
    """Across the key, both ways: half of it is in this piece."""
    import math
    a = k['rotation'][2]
    return ((-math.sin(a), math.cos(a), 0), (math.sin(a), -math.cos(a), 0))


def test_key_holds_two_pieces_together():
    """The neighbour, pulled away, is stopped by the key."""
    parts, _ = S.run_command(cmd('paving', paving=dict(shape='road', width=50, depth=80)))
    k = named(parts, 'Chiave')[0]
    side = 1 if k['position'][0] > 0 else -1
    other = {**parts[0], 'position': [80. * side, 0., 0.]}
    assert shared(world(other), world(k)) < 1e-3
    assert shared(world(other, (.15 * side, 0, 0)), world(k)) < 1e-3
    assert shared(world(other, (1.5 * side, 0, 0)), world(k)) > .1


def test_large_paving_is_split_and_thin_paving_refused():
    parts, _ = build(cmd('paving', bed_x=120, bed_y=120, paving=dict(width=200, depth=110, pattern='slabs')))
    tiles = named(parts, 'Pavimentazione')
    assert len(tiles) == 2 and all(t['_shape'].BoundingBox().xlen < 120 for t in tiles)
    with pytest.raises(ValueError, match='troppo sottile'):
        S.plan(cmd('paving', paving=dict(thickness=2)))


@pytest.mark.parametrize('style', ['slats', 'backless', 'stone'])
@pytest.mark.parametrize('person,c', [(20, .15), (35, .2), (75, .4)])
def test_benches(style, person, c):
    parts, _ = build(cmd('bench', person=person, clearance=c, bench=dict(style=style)))
    seat, feet = parts[0], parts[1:]
    assert len(feet) == 2
    for p in parts:
        flat_below(p, 4)
    for f in feet:
        gap(f, seat, c)


LAMPS = list(itertools.product(['single', 'double', 'wall'], ['none', '3', '5']))


@pytest.mark.parametrize('style,led', LAMPS)
@pytest.mark.parametrize('person,c', [(35, .2), (60, .35)])
def test_lamps(style, led, person, c):
    parts, _ = build(cmd('lamp', person=person, clearance=c, lamp=dict(style=style, led=led)))
    heads, glass, roofs = named(parts, 'testa'), named(parts, 'vetro'), named(parts, 'tetto')
    assert len(heads) == len(glass) == len(roofs) == (2 if style == 'double' else 1)
    holder = (named(parts, 'braccio') or named(parts, 'bracci') or named(parts, 'palo'))[0]
    for h, g, r in zip(heads, glass, roofs):
        gap(holder, h, c)
        gap(g, h, c, ((0, 1, 0), (0, -1, 0)))
        gap(g, r, c, ((0, 1, 0), (0, -1, 0)))
    if style != 'wall':
        gap(named(parts, 'palo')[0], named(parts, 'base')[0], c)
    if style == 'double':
        gap(named(parts, 'palo')[0], holder, c)


@pytest.mark.parametrize('style,led', [k for k in LAMPS if k[1] != 'none'])
def test_led_goes_in_from_below_and_the_wires_come_out(style, led):
    parts, _ = S.run_command(cmd('lamp', lamp=dict(style=style, led=led)))
    d, long, rim = LED_BODY[int(led)]
    c = S.ScenerySettings.model_validate(cmd('lamp', lamp=dict(style=style, led=led)))
    from forma.cad.scenery.furniture import LampSizes
    s = LampSizes(c.lamp, 35 / 1750, .2)
    for h in named(parts, 'testa'):
        x, y, z = h['position']
        w = world(h)
        for d0, z0, z1 in ((rim, z - 1, z + s.neck - .02), (d, z - 1, z + s.floor + .1)):       # rim up to its stop, body through
            assert shared(cq.Solid.makeCylinder(d0 / 2, z1 - z0, cq.Vector(x, y, z0)), w) < 1e-3
        assert shared(cq.Solid.makeCylinder(rim / 2, .5, cq.Vector(x, y, z + s.neck)), w) > .1    # and it stops there
        bulb = cq.Solid.makeCylinder(d / 2, long, cq.Vector(x, y, z + s.neck))
        assert all(shared(bulb, world(p)) < 1e-3 for p in parts)
    # one wire from the head to the way out
    solids = [world(p) for p in parts]
    if style == 'single':
        way = [cq.Solid.makeCylinder(s.bore / 2 - .05, s.height - s.head + s.neck, cq.Vector(0, 0, 0)), cq.Solid.makeBox(1.8, 40, 1.8, cq.Vector(-.9, 0, .1))]
        assert all(shared(k, w) < 2e-2 for k in way for w in solids)
    elif style == 'wall':
        arm = solids[0]
        assert any(f.geomType() == 'CYLINDER' and f.BoundingBox().ymax > -1e-3 and f.BoundingBox().zmin > 5 for f in arm.Faces())


FOUNTAINS = [dict(style='round'), dict(style='round', sides=8, water=True), dict(style='tiered', tiers=3, water=True, tube=4, led='3'), dict(style='tiered', sides=6, tube=6, led='5', water=True),
             dict(style='wall', water=True), dict(style='wall', tube=5, led='5', water=True)]


@pytest.mark.parametrize('f', FOUNTAINS, ids=lambda f: '-'.join(map(str, f.values())))
@pytest.mark.parametrize('c', [.2, .4])
def test_fountains(f, c):
    parts, _ = build(cmd('fountain', clearance=c, fountain=f))
    basin, water = named(parts, 'vasca')[0], named(parts, 'acqua')
    if f['style'] == 'wall':
        gap(named(parts, 'parete')[0], basin, c)
    else:
        col = named(parts, 'colonna')[0]
        gap(col, basin, c)
        if water:
            gap(water[0], basin, c, ((0, 1, 0), (0, -1, 0)), slack=.12)
    box = basin['_shape'].BoundingBox()
    assert basin['_shape'].Volume() < .75 * box.xlen * box.ylen * box.zlen * .785          # really hollow
    flat_below(basin, 100)


def test_fountain_tube_passes_from_the_floor_to_the_top():
    parts, _ = S.run_command(cmd('fountain', fountain=dict(style='tiered', tube=6)))
    tube = cq.Solid.makeCylinder(3., 200, cq.Vector(0, 0, 0))
    out = cq.Solid.makeCylinder(3., 60, cq.Vector(0, 0, 3.05), cq.Vector(0, -1, 0))
    assert all(shared(k, world(p)) < 1e-3 for k in (tube, out) for p in parts)
    with pytest.raises(ValueError, match='tubo'):
        S.plan(cmd('fountain', fountain=dict(width=24, tube=12)))


@pytest.mark.parametrize('sides', [0, 8])
def test_fountain_larger_than_the_bed_is_split(sides):
    parts, _ = build(cmd('fountain', fountain=dict(width=300, sides=sides, water=True)))
    slices, pins = named(parts, 'vasca'), named(parts, 'Spina')
    assert len(slices) == 4 and len(pins) == 4
    assert all(max(p['_shape'].BoundingBox().xlen, p['_shape'].BoundingBox().ylen) < 220 for p in parts)
    for q in pins:
        near = [t for t in slices if shared(world(q, (0, 0, 1)), world(t)) > 0]
        assert len(near) == 2
        for t in near:
            gap(q, t, .2, ((0, 0, 1), (0, 0, -1)))


def test_sample_offers_the_chosen_clearance_and_its_neighbours():
    from forma.cad.scenery.sample import gaps
    parts, _ = build(cmd('sample', clearance=.25))
    body, pin, key = parts
    assert gaps(.25) == [.15, .2, .25, .3, .35] and gaps(.05)[0] == .02
    holes = sorted({(round(f.Center().x, 2), round(f._geomAdaptor().Cylinder().Radius(), 3)) for f in body['_shape'].Faces() if f.geomType() == 'CYLINDER'})
    assert [r for _, r in holes] == [2.15, 2.2, 2.25, 2.3, 2.35]


@pytest.mark.parametrize('pid', ['village', 'crossroads', 'small_square'])
def test_village_presets(pid):
    c = PRESETS[pid]['command']
    parts, _ = build(c)
    v = c['village']
    plan = S.plan(c)
    assert (plan['pieces']['benches'], plan['pieces']['lamps'], plan['pieces']['trees']) == (v['benches'], v['lamps'], v['trees'])
    assert len(named(parts, 'Panchina', 'seduta')) == v['benches'] and len(named(parts, 'palo')) == v['lamps']
    size = {k: max(getattr(world(p).BoundingBox(), k + 'max') for p in parts) - min(getattr(world(p).BoundingBox(), k + 'min') for p in parts) for k in 'xy'}
    assert plan['size']['width'] == pytest.approx(size['x'], abs=.3) and plan['size']['depth'] == pytest.approx(size['y'], abs=.3)
    ground = [world(p) for p in named(parts, 'Piazza')]
    for p in named(parts, 'Lampione', 'base'):                                            # wires go down through the plaza
        x, y, _ = p['position']
        assert all(shared(probe((2., 2., 12.), (x, y, -4.)), g) < 1e-3 for g in ground)


@pytest.mark.parametrize('v', [dict(benches=12, lamps=12, trees=16), dict(benches=3, lamps=5, trees=7, roads=3), dict(plaza='round', benches=5, lamps=5, trees=6), dict(size=150, benches=8, lamps=8, trees=8),
                               dict(fountain=False, benches=1, lamps=0, trees=0), dict(benches=0, lamps=0, trees=0)])
@pytest.mark.parametrize('style', ['single', 'double'])
def test_nothing_overlaps_in_any_square(v, style):
    from forma.cad.scenery.village import AIR, Layout
    c = S.ScenerySettings.model_validate(cmd('village', village=v, lamp=dict(style=style)))
    L = Layout(c, c.person / 1750, c.clearance)
    for a, b in itertools.combinations(L.spots, 2):
        assert a.area.distance(b.area) >= AIR - 1e-6
    assert L._extent() <= L.half - L.kerb + 1e-6
    assert S.plan(c)['steps']


def test_impossible_requests_are_explained():
    for bad, text in ((dict(village=dict(plaza='round', roads=2)), 'piazza quadrata'),):
        with pytest.raises(ValueError, match=text):
            S.plan(cmd('village', **bad))
    with pytest.raises(ValueError, match='non ci sta'):
        S.plan(cmd('village', village=dict(size=50)))


def test_print_layout_puts_every_part_on_the_bed():
    from forma.cad.brep_kit import finalize
    from forma.cad.geometry import solid
    c = cmd('lamp', lamp=dict(style='double'), layout='print')
    parts = finalize(S.ScenerySettings.model_validate(c), S.run_command(c)[0])
    boxes = [solid(o, {o['id']: o}, {}).BoundingBox() for o in parts]
    assert all(abs(b.zmin) < .01 for b in boxes)
    for a, b in itertools.combinations(boxes, 2):
        assert not (a.xmin < b.xmax - .1 and b.xmin < a.xmax - .1 and a.ymin < b.ymax - .1 and b.ymin < a.ymax - .1)


@pytest.mark.parametrize('c', [cmd('hill', hill=dict(width=90, depth=80, height=25), grove=dict(count=2, height=26, distance=14)), cmd('fountain', fountain=dict(water=True)), cmd('lamp')],
                         ids=['hill', 'fountain', 'lamp'])
def test_service_regenerates_by_index_and_replaces_the_group(c):
    from forma.cad.track import store
    from forma.domain.mechanical import MechanicalRequest
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    req = MechanicalRequest.model_validate(dict(project=Project(name='t').model_dump(mode='json'), command=c))
    first = MechanicalService().execute(req.project, req.command)
    again = [s.Volume() for s in store._regenerate(first.objects[0]['track_recipe']['command'], first.objects[0]['track_recipe']['explicit'])]
    assert again == [pytest.approx(store.shape_for(o['track_recipe']).Volume()) for o in first.objects]
    group = first.objects[0]['mechanical_group']
    project = req.project.model_copy(update=dict(cad_objects=first.objects))
    new = MechanicalService().execute(project, req.command.model_copy(update=dict(replace_group=group, clearance=.3)))
    assert len(new.objects) == len(first.objects) and {o['mechanical_group'] for o in new.objects} == {group}
    assert Project.model_validate(dict(name='t', cad_objects=new.objects))


def test_api_catalog_and_plan():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.scenery import router
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    cat = client.get('/scenery/catalog').json()
    assert cat['defaults']['clearance'] == .2 and set(cat['styles']) == {'patterns', 'shapes', 'benches', 'lamps', 'fountains'}
    for e in ('hill', 'cave', 'tree', 'paving', 'bench', 'lamp', 'fountain', 'village', 'sample'):
        r = client.post('/scenery/plan', json=cmd(e))
        assert r.status_code == 200, (e, r.text)
        assert r.json()['steps'] and r.json()['notes'] and r.json()['size']['width'] > 0, e
    for p in cat['presets']:
        assert client.post('/scenery/plan', json=p['command']).status_code == 200, p['id']
    bad = client.post('/scenery/plan', json=cmd('fountain', fountain=dict(width=20, tube=20)))
    assert bad.status_code == 422 and 'Fontana troppo piccola' in bad.json()['detail']
