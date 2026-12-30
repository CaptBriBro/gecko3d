"""Ground and tracks that suit each other: nothing in the way of the vehicles, the track lies on something, joints that fit."""
import math

import cadquery as cq
import numpy as np
import pytest

from forma.cad import scenery as S
from forma.cad.scenery.adapt import adapt
from forma.cad.scenery.rails import Line
from forma.cad.track import _path, family, generate_layout, plan_layout, resting
from forma.cad.track.heights import joint_heights, max_grade
from forma.cad.track.path import plan_length
from forma.domain.scenery import AdaptRequest, Rail, SceneGround, ScenerySettings, SceneTrack
from forma.domain.track import TrackLayoutItem, TrackLayoutSettings
from scenery_checks import world

OVAL = ['straight_240', 'curve_r1_90', 'straight_80', 'curve_r1_90'] * 2
LINE = ['straight_240', 'straight_240']


def track(pieces=LINE, elevation=0, fam='train', **k):
    return TrackLayoutSettings(family=fam, items=[TrackLayoutItem(piece=p) for p in pieces], elevation=elevation, **k)


def hill(who='ground', trees=0, rail=None, **k):
    return ScenerySettings(element='hill', hill=dict(dict(width=300, depth=240, height=130, steepness=.7), **k), grove=dict(count=trees), rail=dict(who=who, **(rail or {})))


def meet(h, t, at=(-240, 0, 0, 0), ground=(0, 0, 0, 0)):
    """Recipes after the adaptation, and the answer."""
    r = adapt(AdaptRequest(grounds=[SceneGround(group='g', command=h, at=ground, reach=150)], tracks=[SceneTrack(group='t', command=t, at=at)]))
    for q in r['grounds']:
        h = ScenerySettings.model_validate(q['command'])
    for q in r['tracks']:
        t = TrackLayoutSettings.model_validate(q['command'])
    return h, t, r


def placed(parts, at=(0, 0, 0, 0)):
    return [world(p).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), at[3]).translate(cq.Vector(*at[:3])) for p in parts]


def overlap(a, b):
    A, B = a.BoundingBox(), b.BoundingBox()
    if A.xmin > B.xmax or B.xmin > A.xmax or A.ymin > B.ymax or B.ymin > A.ymax or A.zmin > B.zmax or B.zmin > A.zmax:
        return 0.
    q = a.intersect(b)
    return q.Volume() if q is not None and q.Solids() else 0.


def free_way(t, at, step=30):
    """Boxes as large as the vehicles, along the track."""
    l, out = Line(Rail(track=t, at=at)), []
    for i in range(5, len(l.P) - 5, max(1, int(step / 3))):
        a = math.degrees(math.atan2(l.T[i][1], l.T[i][0]))
        q = cq.Solid.makeBox(4, 2 * l.half, l.high - 1, cq.Vector(-2, -l.half, 1.)).rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), a)
        out.append(q.translate(cq.Vector(l.P[i][0], l.P[i][1], l.z[i])))
    return out


CASES = {
    'tunnel on the table, grass': (hill(), track(), (-240, 0, 0, 0)),
    'tunnel on the table, rock': (hill(surface='rock'), track(), (-240, 10, 0, 0)),
    'raised tunnel on a curve': (hill(width=400, depth=340, height=150, steepness=.8), track(['straight_160', 'curve_r1_90', 'straight_160'], 20), (-240, -60, 0, 0)),
    'cutting at the side': (hill(surface='rock'), track(OVAL), (-120, -70, 0, 0)),
    'embankment': (hill(height=30), track(LINE, 40), (-240, 0, 0, 0)),
    'viaduct over a low hill': (hill(height=40, surface='rock'), track(LINE, 120), (-240, 0, 0, 0)),
    'turned hill, coaster': (hill(surface='terraces', height=100), track(['straight_l', 'lift_2', 'straight_l'], 25, 'coaster'), (-280, 0, 0, 0)),
}


@pytest.mark.parametrize('case', CASES)
def test_the_vehicles_pass_and_nothing_overlaps(case):
    h, t, at = CASES[case]
    ground = (0, 0, 0, 25) if 'turned' in case else (0, 0, 0, 0)
    h, t, r = meet(h, t, at, ground)
    assert not r['problems'] and h.rails
    parts = S.run_command(h)[0]
    land = placed(parts, ground)
    assert all(s.isValid() for s in land)
    way = free_way(t, at)
    assert max(overlap(a, b) for a in land for b in way) < 1.
    rails = placed(generate_layout(t)[0], at)
    hit = [(a, b) for a in land for b in rails if overlap(a, b) > 25.]            # thin slivers on slopes only
    assert not hit


def test_each_height_gets_its_solution():
    said = {k: ' '.join(S.plan(meet(*CASES[k])[0])['notes']) for k in ('tunnel on the table, grass', 'cutting at the side', 'embankment', 'viaduct over a low hill')}
    assert 'galleria' in said['tunnel on the table, grass']
    assert 'trincea' in said['cutting at the side']
    assert 'terrapieno' in said['embankment']
    assert 'sostegni della pista passano nel terreno' in said['viaduct over a low hill']


def test_no_supports_where_the_track_lies_on_the_ground():
    h, t, at = CASES['embankment']
    _, new, _ = meet(h, t, at)
    assert new.resting and resting(1., new.resting)
    a, b = (sum(p['mechanical_role'].startswith('support') for p in generate_layout(q)[0]) for q in (t, new))
    assert b < a
    H = S._ground(meet(h, t, at)[0])
    l = H.T.rails.lines[0]
    on = np.array([resting(u, new.resting) for u in l.u]) & (l.inside > 12)
    assert on.any() and (np.abs(H.T.surface()(l.P[on]) - l.z[on]) < 1.).mean() > .97


def test_asking_again_changes_nothing():
    for who in ('ground', 'track'):
        h, t, r = meet(hill(who, surface='rock'), track(OVAL, 40), (-120, -20, 0, 0))
        assert r['grounds']
        again = meet(h, t, (-120, -20, 0, 0))[2]
        assert again == dict(grounds=[], tracks=[], problems=[])


def test_taking_the_track_away_restores_both():
    h, t, _ = meet(*CASES['embankment'])
    far = meet(h, t, (-240, 2000, 0, 0))
    assert far[0].rails == [] and far[1].resting == []
    off = meet(h.model_copy(update=dict(rail=h.rail.model_copy(update=dict(who='none')))), t)
    assert off[0].rails == [] and off[1].resting == []


def test_the_track_follows_the_ground():
    h = hill('track', width=1100, depth=500, height=90, top=300, steepness=.1)
    pieces = ['straight_240'] * 8
    h2, t, r = meet(h, track(pieces), (-960, 0, 0, 0))
    assert not r['problems']
    fam = family('train')
    z = joint_heights(fam, t.items, t.elevation)
    assert max(z) >= 60 and z[0] == 0 == z[-1]
    for i, a, b in zip(t.items, z, z[1:]):
        assert abs(b - a) <= max_grade(fam) * plan_length(_path(fam, i.piece, i.path)[1]) + 1e-6
    flat, up = (np.abs(np.diff([l.z[k] - l.ground[k] for k in np.nonzero(l.inside > 60)[0][::20]] + [0])).max() for l in (S._ground(h2).T.rails.lines[0],) * 2)
    dug = lambda q: np.abs((lambda l: (l.z - l.ground)[l.inside > 60])(S._ground(q).T.rails.lines[0])).mean()
    still = meet(h.model_copy(update=dict(rail=h.rail.model_copy(update=dict(who='ground')))), track(pieces), (-960, 0, 0, 0))[0]
    assert dug(h2) < .5 * dug(still)


def test_a_closed_circuit_stays_closed():
    _, t, r = meet(hill('track', width=500, depth=400, height=80, top=250, steepness=.2), track(OVAL), (-120, -180, 0, 0))
    assert not r['problems'] and plan_layout(family('train'), t.items, t.elevation)['closed']


def test_the_water_channel_says_why_it_cannot_follow():
    r = meet(hill('track', width=500, depth=400), track(['straight_500'], fam='aquatic'), (-250, 0, 0, 0))[2]
    assert any('acquatico' in p for p in r['problems'])


def test_rocks_are_dug_out():
    c = ScenerySettings(element='prop', prop=dict(piece='rocks', values=dict(width=180, depth=120, height=60)))
    h, t, r = meet(c, track(), (-240, 0, 0, 0))
    assert h.rails and not r['tracks']
    before, after = (sum(p['_shape'].Volume() for p in S.run_command(q)[0]) for q in (c, h))
    assert .2 * before < after < .95 * before
    land = placed(S.run_command(h)[0])
    assert max(overlap(a, b) for a in land for b in free_way(t, (-240, 0, 0, 0))) < 1.


def test_portals_fit_their_seat_and_trees_keep_away():
    h = meet(hill(trees=12), track())[0]
    parts = S.run_command(h)[0]
    portals = [p for p in parts if p['mechanical_role'] == 'scenery_portal']
    assert len(portals) == 2
    rest = placed([p for p in parts if p not in portals and p['mechanical_role'] == 'scenery_ground'])
    assert max(overlap(a, b) for a in placed(portals) for b in rest) < .5
    H = S._ground(h)
    P = np.array([(q.x, q.y) for q in H.sites])
    assert len(P) and not H.T.rails.near(P, 2).any()


def test_a_wide_track_may_take_a_whole_tile():
    h = meet(hill(width=300, depth=240, surface='rock'), track(['straight_500'], fam='aquatic'), (-250, -60, 0, 0))[0]
    h = h.model_copy(update=dict(bed_x=130, bed_y=70))
    parts = S.run_command(h)[0]
    assert parts and all(p['_shape'].isValid() for p in parts)


def test_old_designs_do_not_change():
    c = ScenerySettings(element='hill')
    assert c.rails == [] and S._ground(c).T.rails is None
