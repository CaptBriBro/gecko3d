"""Trees by numbers: trunk, branches, tufts, brothers of the same tree."""
import hashlib
import json
import math
import subprocess
import sys

import pytest

from scenery_checks import PRESETS, build, cmd, flat_below, gap, named, shared, world
from forma.cad import scenery as S
from forma.cad.scenery.trees import Sizes, several
from forma.cad.scenery.wood import MAX_BRANCHES
from forma.domain.scenery import TREE_KINDS, Tree

READY = [k for k, p in PRESETS.items() if p['command']['element'] == 'tree']


def heads(parts):
    return named(parts, 'ciuffo')


def finger(parts):
    pts = sorted((round(v.X, 3), round(v.Y, 3), round(v.Z, 3)) for p in parts for v in p['_shape'].Vertices())
    return hashlib.md5(repr(pts).encode()).hexdigest()


def test_old_recipes_give_the_same_trees():
    """A saved scene has none of the new options: volumes measured before they existed."""
    old = {'broadleaf': (2, 56856), 'conifer': (2, 12377), 'cypress': (2, 5610), 'palm': (2, 4540), 'bare': (1, 3887), 'bush': (1, 14916)}
    for kind, (n, volume) in old.items():
        parts = S.run_command(cmd('tree', tree=dict(kind=kind, height=28 if kind == 'bush' else 70, seed=2, density=.2)))[0]
        assert len(parts) == n and round(sum(p['_shape'].Volume() for p in parts)) == pytest.approx(volume, abs=1), kind


@pytest.mark.parametrize('pid', READY)
def test_ready_trees(pid):
    parts, notes = build(PRESETS[pid]['command'])
    assert notes and all(p['_shape'].isValid() for p in parts)
    for p in parts:
        flat_below(p, 1.5)
    for t in heads(parts)[:2]:
        gap(parts[0] if len(named(parts, 'tronco e rami')) == 1 else min(named(parts, 'tronco e rami'), key=lambda q: math.dist(q['position'][:2], t['position'][:2])), t, .2, slack=.09)


@pytest.mark.parametrize('kind', TREE_KINDS)
@pytest.mark.parametrize('leaves', ['none', 'tufts'])
def test_every_kind_without_crown_or_with_tufts(kind, leaves):
    for stand in ('disc', 'peg'):
        parts, _ = build(cmd('tree', tree=dict(kind=kind, height=45 if kind == 'bush' else 80, leaves=leaves, stand=stand)), floor=stand == 'disc')
        if leaves == 'none' or kind == 'bare':
            assert len(parts) == 1
        elif kind in ('palm', 'cypress'):                          # they keep their own crown
            assert named(parts, 'chioma') and not heads(parts)
        else:
            assert len(heads(parts)) >= 3


def test_no_crown_leaves_no_peg_for_it():
    """The end of the trunk is rounded: nothing flat at the top, and the height is the asked one."""
    s = world(build(cmd('tree', tree=dict(kind='conifer', height=80, leaves='none')))[0][0])
    b = s.BoundingBox()
    assert b.zmax - Sizes(Tree(kind='conifer', height=80, leaves='none')).disc_h == pytest.approx(80, abs=.5)
    assert sum(f.Area() for f in s.Faces() if f.BoundingBox().zmin > b.zmax - .05) < 1


@pytest.mark.parametrize('c', [.1, .35])
def test_tufts_have_the_chosen_clearance(c):
    parts, _ = build(cmd('tree', clearance=c, tree=dict(leaves='tufts', height=90)))
    for t in heads(parts)[:3]:
        gap(parts[0], t, c, slack=.09)


def test_numbers_change_the_wood():
    wood = lambda **k: Sizes(Tree(kind='bare', height=90, custom=True, wood=k)).skeleton
    assert len(wood(levels=1, forks=3).branches) == 3 and len(wood(levels=0).branches) == 0
    assert len(wood(levels=1, stems=4).branches) > 4 and len(wood(levels=4, forks=6).branches) <= MAX_BRANCHES
    assert wood(levels=4, forks=6).full and wood(levels=1, clear=.7).trunk_top == pytest.approx(63)
    lean = lambda b: math.hypot(*wood(bend=b, twist=0., levels=0).axis(1.)[:2])
    assert lean(0.) < .01 < 10 < lean(1.)
    assert Sizes(Tree(custom=True, wood=dict(roots=1.))).foot > Sizes(Tree(custom=True, wood=dict(roots=0.))).foot


def test_branches_print_without_supports_unless_asked():
    def flattest(**k):
        s = Sizes(Tree(kind='bare', height=90, crown=140, custom=True, wood=dict(angle=80, lift=-1, wild=.8, **k))).skeleton
        out = [math.degrees(math.atan2(b[2] - a[2], math.dist(a[:2], b[:2]))) for q in s.branches for a, b in zip(q.pts[:-1], q.pts[1:])]
        return min(out), min(q.pts[:, 2].min() for q in s.branches)
    assert flattest()[0] > 44.9
    slope, low = flattest(printable=False)
    assert slope < 10 and low > 1
    notes = S.plan(cmd('tree', tree=dict(kind='bare', custom=True, wood=dict(printable=False))))['notes']
    assert any('supporti' in n and n.startswith('⚠') for n in notes)


def test_a_leaning_tree_stands():
    """Its weight falls inside the foot."""
    parts, _ = build(cmd('tree', tree=dict(height=90, custom=True, wood=dict(bend=1., clear=.7))))
    shapes = [world(p) for p in parts]
    v = [s.Volume() for s in shapes]
    x, y = (sum(getattr(s.Center(), k) * q for s, q in zip(shapes, v)) / sum(v) for k in 'xy')
    assert math.hypot(x, y) < .85 * Sizes(Tree(height=90, custom=True, wood=dict(bend=1., clear=.7))).disc


def test_brothers_differ_and_do_not_touch():
    c = cmd('tree', tree=dict(leaves='none', height=50, copies=7, variation=.8, seed=3))
    parts, _ = build(c)
    assert len(parts) == 7 and len({finger([p]) for p in parts}) == 7
    assert finger(parts) == finger(S.run_command(c)[0])                                      # same seed, same wood
    assert finger([parts[0]]) == finger(S.run_command(cmd('tree', tree=dict(leaves='none', height=50, seed=3)))[0])
    size = S.plan(c)['size']
    B = [world(p).BoundingBox() for p in parts]
    assert max(b.xmax for b in B) - min(b.xmin for b in B) <= size['width'] + .5 and max(b.zmax for b in B) <= size['height'] + 1
    same = several(Tree(copies=3, variation=0))
    assert len({t.height for t, _, _ in same}) == 1 and len({t.seed for t, _, _ in same}) == 3


@pytest.mark.parametrize('leaves', ['none', 'tufts'])
def test_on_a_hill(leaves):
    parts, _ = build(cmd('hill', hill=dict(width=150, depth=130, height=22, steepness=.5, edge=6),
                         grove=dict(count=4, height=50, distance=30, kinds=['broadleaf', 'conifer'], leaves=leaves, custom=True), tree=dict(wood=dict(levels=1, forks=4, bend=.4))))
    stems = [p for p in parts if p['mechanical_role'] in ('scenery_tree', 'scenery_trunk')]
    assert len(stems) >= 3 and bool(heads(parts)) == (leaves == 'tufts')
    gap(stems[0], parts[0], .2, slack=.09)


def test_in_the_village():
    parts, _ = build(cmd('village', village=dict(fountain=False, benches=0, lamps=0, trees=3, roads=0), tree=dict(height=50, leaves='tufts')))
    assert len(named(parts, 'tronco e rami')) == 3


def test_impossible_tufts_say_why():
    with pytest.raises(ValueError, match='almeno'):
        S.run_command(cmd('tree', tree=dict(leaves='tufts', tuft=3)))


def test_python_scenes_can_plant_trees():
    script = 'for i in range(2):\n    cad.tree(location=(i * 90, 0, 0), height=40 + 20 * i, leaves="none", seed=i, wood=dict(levels=1))'
    r = subprocess.run([sys.executable, '-m', 'forma.cad.script_worker'], input=json.dumps(dict(objects=[], selected='', script=script, project=None)), capture_output=True, text=True)
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert 'error' not in got, got.get('error')
    assert [o['position'][0] for o in got['objects']] == [0, 90] and len({o['mechanical_group'] for o in got['objects']}) == 2
