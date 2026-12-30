"""CAD performance infrastructure: disk cache, worker pool, memo of identical pieces, fast OCP paths."""
import math

import pytest

from forma.cad import parallel, shape_cache


def _sig(parts):
    out = []
    for p in parts:
        s = p['_shape']
        bb = s.BoundingBox(tolerance=1e-7)
        out.append((s.Volume(), bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax))
    return out


def _same(a, b, rel=1e-6):
    assert len(a) == len(b)
    for x, y in zip(a, b):
        for p, q in zip(x, y):
            assert math.isclose(p, q, rel_tol=rel, abs_tol=1e-6), (x, y)


@pytest.fixture
def cache_dir(tmp_path, monkeypatch):
    monkeypatch.setenv('FORMA_CAD_CACHE_DIR', str(tmp_path / 'cad'))
    monkeypatch.delenv('FORMA_CAD_CACHE', raising=False)
    shape_cache.clear_memory()
    yield tmp_path / 'cad'
    shape_cache.clear_memory()


def _support_task(levels=2):
    return ('forma.cad.track:support_task', dict(family='train', levels=levels, clearance=.25))


def test_disk_cache_round_trip_is_identical(cache_dir, monkeypatch):
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    (parts, extra), = parallel.run([_support_task()])
    assert list(cache_dir.glob('*.fmc')), 'entry not written'
    shape_cache.clear_memory()
    calls = []
    import forma.cad.track as track
    monkeypatch.setattr(track, 'support_parts', lambda *a, **k: calls.append(a) or [])
    (again, extra2), = parallel.run([_support_task()])
    assert not calls, 'disk hit must not rebuild'
    _same(_sig(parts), _sig(again))
    strip = lambda ps: [{k: v for k, v in p.items() if k not in ('_shape', 'id')} for p in ps]
    assert strip(parts) == strip(again)
    assert len({p['id'] for p in parts + again}) == 2 * len(parts), 'copies need fresh scene ids'


def test_code_salt_invalidates(cache_dir, monkeypatch):
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    task = _support_task(1)
    parallel.run([task])
    k = shape_cache.key_for('task:' + task[0], task[1])
    shape_cache.clear_memory()
    assert shape_cache.get(k) is not None
    monkeypatch.setattr(shape_cache, '_salt', 'other-code-version')
    shape_cache.clear_memory()
    k2 = shape_cache.key_for('task:' + task[0], task[1])
    assert k2 != k and shape_cache.get(k2) is None


def test_corrupt_entry_is_dropped(cache_dir, monkeypatch):
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    task = ('forma.cad.parallel:echo_task', dict(size=[1, 2, 3]))
    parallel.run([task])
    f, = cache_dir.glob('*.fmc')
    f.write_bytes(b'garbage')
    shape_cache.clear_memory()
    (parts, _), = parallel.run([task])
    assert math.isclose(parts[0]['_shape'].Volume(), 6)


def test_parallel_equals_sequential(monkeypatch):
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    tasks = [_support_task(n) for n in (1, 2, 3)] + [_support_task(2)]
    shape_cache.clear_memory()
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    seq = parallel.run(tasks)
    shape_cache.clear_memory()
    monkeypatch.setenv('FORMA_CAD_WORKERS', '2')
    par = parallel.run(tasks)
    shape_cache.clear_memory()
    from forma.cad import mesh_cache
    assert mesh_cache.peek(par[0][0][0]['_shape']) is not None, 'workers ship the preview mesh too'
    assert len(seq) == len(par) == 4
    for (a, _), (b, _) in zip(seq, par):
        _same(_sig(a), _sig(b))
        assert [p['name'] for p in a] == [p['name'] for p in b]


def test_worker_crash_gives_clean_error_and_pool_recovers(monkeypatch):
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    monkeypatch.setenv('FORMA_CAD_WORKERS', '2')
    shape_cache.clear_memory()
    with pytest.raises(ValueError, match='OpenCascade'):
        parallel.run([('forma.cad.parallel:crash_task', dict(n=1)), ('forma.cad.parallel:crash_task', dict(n=2))],
                     ['Torre di prova', 'Muro'])
    out = parallel.run([('forma.cad.parallel:echo_task', dict(size=[1, 1, 1])),
                        ('forma.cad.parallel:echo_task', dict(size=[2, 1, 1]))])
    assert [round(p[0][0]['_shape'].Volume(), 6) for p in out] == [1, 2]


def test_more_tasks_than_the_workers_lifetime_always_finish(monkeypatch):
    """max_tasks_per_child left queued tasks waiting forever: 2 workers x 40 tasks, then nothing."""
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    monkeypatch.setenv('FORMA_CAD_WORKERS', '2')
    shape_cache.clear_memory()
    parallel.shutdown()
    n = 2 * parallel.TASKS_PER_WORKER * 2 + 10
    out = parallel.run([('forma.cad.parallel:echo_task', dict(size=[i + 1, 1, 1])) for i in range(n)])
    assert [round(p[0][0]['_shape'].Volume(), 6) for p in out] == [i + 1 for i in range(n)]
    assert len({extra['pid'] for _, extra in out}) > 2, 'workers are replaced'


def test_generator_errors_keep_their_message(monkeypatch):
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    monkeypatch.setenv('FORMA_CAD_WORKERS', '2')
    shape_cache.clear_memory()
    bad = dict(family='train', levels=0, clearance=.25)
    with pytest.raises(ValueError, match='almeno un livello'):
        parallel.run([('forma.cad.track:support_task', bad), _support_task(1)])


def test_identical_pieces_are_built_once(monkeypatch):
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    shape_cache.clear_memory()
    import forma.cad.track as track
    from forma.domain.track import TrackLayoutSettings
    real, calls = track._build_piece_now, []

    def counting(fam, piece, *a):
        calls.append(piece.id)
        return real(fam, piece, *a)
    monkeypatch.setattr(track, '_build_piece_now', counting)
    s = TrackLayoutSettings(family='train', items=[dict(piece='curve_r1_90')] * 4 + [dict(piece='straight_80')],
                            supports=False)
    parts, _ = track.run_command(s)
    assert sorted(calls) == ['curve_r1_90', 'straight_80']
    curves = [p for p in parts if p.get('track_piece') == 'curve_r1_90']
    assert len(curves) >= 4
    assert len({id(p['_shape']) for p in curves}) == len(curves) // 4, 'copies share the B-rep'
    assert len({p['id'] for p in parts}) == len(parts)
    yaws = sorted({round(p['rotation'][2], 6) for p in curves})
    assert len(yaws) == 4, 'each copy keeps its own pose'


def test_castle_payload_keeps_explicit_fields():
    from forma.cad.castle import _model_from_payload
    from forma.domain.castle import CastleLayoutSettings
    m = CastleLayoutSettings(preset='habitat_castle')
    back = _model_from_payload(shape_cache.command_payload(m))
    assert 'size' not in back.model_fields_set and back.model_dump() == m.model_dump()
    m2 = CastleLayoutSettings(preset='habitat_castle', size=240)
    assert shape_cache.key_for('x', shape_cache.command_payload(m)) != shape_cache.key_for('x', shape_cache.command_payload(m2))


def test_fast_entities_and_tessellation_match_cadquery():
    import cadquery as cq
    import numpy as np
    from OCP.TopExp import TopExp
    from OCP.TopTools import TopTools_IndexedMapOfShape
    from OCP.TopAbs import TopAbs_EDGE
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from cadquery.occ_impl.shapes import Shape
    from forma.cad.occ_fast import tessellate, _entities
    s = cq.Workplane().box(10, 8, 6).edges('|Z').fillet(1.5).faces('>Z').hole(3).val()
    assert Shape._entities is _entities
    m = TopTools_IndexedMapOfShape()
    TopExp.MapShapes_s(s.wrapped, TopAbs_EDGE, m)
    slow = list(m)
    fast = s._entities('Edge')
    assert len(slow) == len(fast) and all(a.IsSame(b) and a.Orientation() == b.Orientation() for a, b in zip(slow, fast))
    fresh = lambda: cq.Shape.cast(BRepBuilderAPI_Copy(s.wrapped, True, False).Shape())
    a = fresh()
    v0, t0 = Shape.tessellate(a, .06, .18)
    v1, t1 = tessellate(fresh(), .06, .18)
    assert np.array_equal(np.array([x.toTuple() for x in v0]), v1)
    assert np.array_equal(np.array(t0), t1)


def test_preview_mesh_of_track_parts_is_posed_and_reused():
    import numpy as np
    from forma.cad import mesh_cache
    from forma.cad.geometry import build, solid
    from forma.cad.track import generate
    from forma.domain.track import TrackSettings
    parts, _ = generate(TrackSettings(family='train', piece='curve_r1_45', supports=False))
    p = parts[0]
    from forma.cad.brep_kit import place
    place(p, 10., -20., 5., yaw=40., pitch=-12., roll=17.)   # pitch / roll are native scene rotations
    assert p['assembly_pose']['rotation'] == pytest.approx([math.radians(a) for a in (17., -12., 40.)])
    mesh_cache.clear()
    rep = build([p])
    assert not rep['errors']
    v = np.array(rep['meshes'][0]['vertices'])
    bb = solid(p, {p['id']: p}, {}).BoundingBox(tolerance=1e-7)
    assert np.allclose(v.min(0), (bb.xmin, bb.ymin, bb.zmin), atol=.1)
    assert np.allclose(v.max(0), (bb.xmax, bb.ymax, bb.zmax), atol=.1)
    n = len(mesh_cache._meshes)
    build([p])
    assert len(mesh_cache._meshes) == n, 'second preview reuses the cached triangulation'


def _overlapping_track_scene():
    """Two straight pieces of different groups crossing each other + two of the same group overlapping a bit."""
    import copy
    from forma.cad.track import generate
    from forma.domain.track import TrackSettings
    parts, _ = generate(TrackSettings(family='train', piece='straight_80', supports=False))
    a = parts[0]
    b = copy.deepcopy(a); b['id'] = 'b'; b['position'] = [40., 0., 0.]; b['rotation'] = [0., 0., 1.2]
    c = copy.deepcopy(a); c['id'] = 'c'; c['position'] = [0., 200., 0.]
    a['mechanical_group'] = b['mechanical_group'] = 'g1'
    c['mechanical_group'] = 'g2'
    d = copy.deepcopy(a); d['id'] = 'd'; d['position'] = [40., 200., 0.]; d['rotation'] = [0., 0., 1.2]
    return [a, b, c, d]


def test_fast_interference_matches_exact_world_check(monkeypatch):
    from forma.services.interference import InterferenceService
    from forma.cad import interference_fast as F
    objs = _overlapping_track_scene()
    shape_cache.clear_memory()
    fast = InterferenceService(group_tolerance=0).check(objs)
    monkeypatch.setattr(F, 'eligible', lambda o: False)   # the old path: world solids, in process
    slow = InterferenceService(group_tolerance=0).check(objs)
    key = lambda r: sorted((i.first, i.second, i.status) for i in r.issues)
    assert key(fast) == key(slow) and len(fast.issues) == 2
    for x, y in zip(sorted(fast.issues, key=lambda i: i.first + i.second), sorted(slow.issues, key=lambda i: i.first + i.second)):
        # same boolean computed in A's frame instead of world: OCC volumes agree to ~1e-5
        assert math.isclose(x.volume_mm3, y.volume_mm3, rel_tol=1e-5)


def test_interference_pairs_are_cached_and_group_contacts_tolerated(monkeypatch):
    from forma.services.interference import InterferenceService
    from forma.cad import interference_fast as F
    objs = _overlapping_track_scene()
    shape_cache.clear_memory()
    r1 = InterferenceService().check(objs)
    calls = []
    real = F.pair_task
    monkeypatch.setattr(F, 'pair_task', lambda spec: calls.append(1) or real(spec))
    monkeypatch.setenv('FORMA_CAD_WORKERS', '0')
    for o in objs:                       # move the whole scene: relative poses unchanged
        o['position'][2] += 50
    r2 = InterferenceService().check(objs)
    assert not calls, 'same pairs at the same relative pose: cached'
    assert [i.message for i in r1.issues] == [i.message for i in r2.issues]
    tiny = InterferenceService(group_tolerance=1e9).check(objs)
    assert {(i.first, i.second) for i in tiny.issues} == {('c', 'd')}, 'same-group overlaps below the tolerance are not reported'


def test_recipe_regenerates_with_explicit_fields(monkeypatch):
    """A preset castle without an explicit size regenerates at the preset's own size after a restart."""
    from forma.cad.castle import generate
    from forma.cad.track import store
    from forma.domain.castle import CastleLayoutSettings
    monkeypatch.setenv('FORMA_CAD_CACHE', '0')
    shape_cache.clear_memory()
    parts, _ = generate(CastleLayoutSettings(preset='watch_tower'))
    vols = [store.shape_for(p['track_recipe']).Volume() for p in parts]
    store._CACHE.clear()
    shape_cache.clear_memory()
    again = [store.shape_for(p['track_recipe']).Volume() for p in parts]
    assert again == pytest.approx(vols, rel=1e-9)
