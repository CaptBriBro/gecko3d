"""Hills, caves and trees."""
import math

import cadquery as cq
import numpy as np
import pytest

from scenery_checks import PRESETS, build, cmd, flat_below, gap, named, shared, world
from forma.cad import scenery as S
from forma.cad.mesh_cache import local_mesh
from forma.cad.scenery.caves import AIR, VEHICLES
from forma.domain.scenery import TREE_KINDS

GROUND = [k for k, p in PRESETS.items() if p['command']['element'] in ('hill', 'cave')]


@pytest.mark.parametrize('pid', GROUND)
def test_ground_presets(pid):
    parts, notes = build(PRESETS[pid]['command'])
    assert parts[0]['ground'] and notes
    flat_below(parts[0], 300)
    bed = PRESETS[pid]['command']
    for p in named(parts, 'Collina') + named(parts, 'Grotta'):
        b = p['_shape'].BoundingBox()
        assert b.xlen <= bed['bed_x'] and b.ylen <= bed['bed_y'], p['name']


def test_same_seed_same_hill_other_seed_other_hill():
    a, b, c = (S.run_command(cmd('hill', hill=dict(seed=s)))[0][0]['_shape'].Volume() for s in (5, 5, 6))
    assert a == b and abs(a - c) > 1


def test_pads_are_flat_at_the_requested_height():
    pads = [dict(x=-40, y=10, width=36, shape='round', height=22), dict(x=45, y=-5, width=30, depth=44, shape='rect', height=14, turn=20)]
    hill = S.run_command(cmd('hill', hill=dict(width=220, depth=170, height=50, roughness=1, surface='rock', pads=pads)))[0][0]
    for x, y, h, r in ((-40, 10, 22, 17), (45, -5, 14, 14)):
        slab = cq.Solid.makeCylinder(r, 60, cq.Vector(x, y, h + .001))
        under = cq.Solid.makeCylinder(r, 1, cq.Vector(x, y, h - 1.001))
        assert shared(hill['_shape'], slab) < 1e-2                                     # nothing above
        assert shared(hill['_shape'], under) == pytest.approx(under.Volume(), rel=1e-3)   # all full just below
    assert {f['level'] for f in hill['snap_faces']} >= {22., 14.}


def test_flat_top_for_a_castle():
    hill = S.run_command(cmd('hill', hill=dict(width=200, depth=200, height=40, top=90, top_shape='rect', roughness=1)))[0][0]
    z = hill['snap_faces'][0]['level']
    box = cq.Solid.makeBox(88, 88, 50, cq.Vector(-44, -44, z + .001))
    assert shared(hill['_shape'], box) < 1e-2 and z == pytest.approx(40, abs=.5)


def test_tiles_meet_along_the_seams():
    parts, _ = build(cmd('hill', hill=dict(width=300, depth=180, height=45, surface='rock', roughness=.8), bed_x=200, bed_y=200))
    a, b = named(parts, 'Collina')
    x = a['_shape'].BoundingBox().xmax
    assert b['_shape'].BoundingBox().xmin == pytest.approx(x, abs=1e-6)

    def rim(p):
        return {(round(v.Y, 4), round(v.Z, 4)) for v in p['_shape'].Vertices() if abs(v.X - x) < 1e-6}
    pins = named(parts, 'Spina')
    assert len(pins) >= 2 and len(rim(a) ^ rim(b)) <= 2 * len(pins)                 # only the seam of a bored circle may differ
    for q in pins:
        for t in (a, b):
            gap(q, t, .2, ((0, 1, 0), (0, -1, 0), (0, 0, 1)))


def test_rectangular_hills_with_the_same_rim_stand_side_by_side():
    a, b = (S.run_command(cmd('hill', hill=dict(outline='rect', width=120, depth=100, height=30, edge=4, seed=s)))[0][0]['_shape'] for s in (1, 2))
    for s in (a, b):
        q = s.BoundingBox()
        assert (q.xlen, q.ylen) == (pytest.approx(120, abs=.01), pytest.approx(100, abs=.01))
        side = [v.Z for v in s.Vertices() if abs(v.X - 60) < 1e-4]
        assert max(side) == pytest.approx(4, abs=.05)


def test_hollow_hill_keeps_its_walls():
    c = dict(width=180, depth=160, height=55, surface='rock', roughness=.4)
    full = S.run_command(cmd('hill', hill=c))[0][0]['_shape']
    empty = build(cmd('hill', hill=dict(c, hollow=True, wall=3)))[0][0]['_shape']
    assert empty.Volume() < .75 * full.Volume()
    from scipy.spatial import cKDTree
    pts = lambda s: np.asarray(local_mesh(s)[0])
    skin = pts(full)
    skin = skin[skin[:, 2] > .5]
    q = pts(empty)
    d = cKDTree(skin).query(q[q[:, 2] > .5])[0]
    assert (d > .3).any() and d[d > .3].min() > 1.9                                    # vertical wall is 3, slanted distance less


@pytest.mark.parametrize('who', VEHICLES)
def test_tunnel_lets_the_vehicles_through(who):
    v = VEHICLES[who]
    parts, _ = S.run_command(cmd('hill', split=False, hill=dict(width=370, depth=170, height=125, steepness=.8, surface='rock', roughness=.8, seed=3),
                                 cave=dict(enabled=True, through=True, fits_for=who, floor=0, rockiness=1)))
    s = parts[0]['_shape']
    a = v['half'] + AIR - .02
    bar = cq.Solid.makeBox(2 * a, 400, v['height'] + AIR - .02, cq.Vector(-a, -200, 0))
    assert shared(s, bar) < 1e-3
    assert shared(s, cq.Solid.makeBox(2 * a, 400, 60, cq.Vector(-a, -200, v['height'] + 5))) > 1          # rock above it


def test_vehicle_sizes_come_from_the_track_kit():
    from forma.cad import track as T
    from forma.cad.mesh_cache import posed_arrays
    for fam, v in VEHICLES.items():
        f = T.family(fam)
        P = np.vstack([posed_arrays(p['_shape'], dict(scale=(1, 1, 1), rotation=p.get('rotation', (0, 0, 0)), position=p['position']))[0]
                       for q in f.vehicles() for p in f.build_vehicle(q, [], .3, {})])
        assert min(np.abs(P).max(0)[:2]) <= v['half'] + .05, fam                       # they travel along the other axis
        assert P[:, 2].max() <= v['height'] + .05, fam


def test_cave_is_open_and_has_a_chamber():
    c = dict(enabled=True, width=32, height=32, depth=95, chamber=56, wall=5)
    s = S.run_command(cmd('hill', hill=dict(width=210, depth=190, height=64, seed=4), cave=c))[0][0]['_shape']
    full = S.run_command(cmd('hill', hill=dict(width=210, depth=190, height=64, seed=4)))[0][0]['_shape']
    assert s.isValid() and full.Volume() - s.Volume() > 32 * 20 * 60


def test_hide_is_smooth_and_its_roof_lifts():
    c = PRESETS['hide']['command']
    parts, _ = build(c)
    low, top = named(parts, 'Grotta')[0], named(parts, 'Tetto')[0]
    pins = named(parts, 'Spina del tetto')
    assert len(pins) >= 2
    for q in pins:
        gap(q, low, .2)
        gap(q, top, .2)
    up = world(top, (0, 0, 60))
    assert shared(up, world(low)) == 0
    with pytest.raises(ValueError, match='liscia'):
        S.run_command({**c, 'cave': {**c['cave'], 'stalagmites': 3}})


@pytest.mark.parametrize('kind', TREE_KINDS)
@pytest.mark.parametrize('stand', ['disc', 'peg'])
def test_trees(kind, stand):
    parts, _ = build(cmd('tree', tree=dict(kind=kind, height=25 if kind == 'bush' else 70, stand=stand)), floor=stand == 'disc')
    assert len(parts) == (1 if kind == 'bare' or (kind == 'bush' and stand == 'disc') else 2)
    assert sum(len(p['_shape'].Faces()) for p in parts) < 15000
    crown = named(parts, 'chioma')
    for p in parts:
        flat_below(p, 1.5)
    if crown:
        gap(named(parts, 'tronco')[0], crown[0], .2, slack=.09)


@pytest.mark.parametrize('c', [.1, .35])
def test_clearance_is_the_one_chosen(c):
    parts, _ = build(cmd('hill', clearance=c, hill=dict(width=110, depth=100, height=20, steepness=.6, edge=6), grove=dict(count=2, height=34, distance=20, kinds=['broadleaf'])))
    hill = parts[0]
    for p in named(parts, 'tronco'):
        gap(p, hill, c, slack=.09)
        crown = min(named(parts, 'chioma'), key=lambda q: math.dist(q['position'][:2], p['position'][:2]))
        gap(p, crown, c, slack=.09)


def test_trees_stay_away_from_pads_path_and_cave():
    c = S.ScenerySettings.model_validate(cmd('hill', hill=dict(width=260, depth=230, height=60, top=60, path=dict(enabled=True)), cave=dict(enabled=True, depth=60),
                                             grove=dict(count=20, height=30, distance=15)))
    H = S._ground(c)
    P = np.array([(q.x, q.y) for q in H.sites])
    assert len(P) >= 8
    d = np.hypot(*(P[:, None] - P[None]).T) + 1e9 * np.eye(len(P))
    assert d.min() >= 15 - 1e-6
    for r in H.T.pads:
        assert r.dist(P).min() > 0
    assert H.T.path_dist(P)[0].min() > H.T.trail['w'] / 2


def test_light_enough_for_the_scene():
    for pid in ('gentle', 'hill_cave'):
        big = max(sum(len(local_mesh(p['_shape'])[1]) for p in S.run_command(PRESETS[pid]['command'])[0] if p['name'] == n) for n in ('Collina',))
        assert big < 40000, (pid, big)
