"""Curated example layouts served by the track catalogue (families/<family>_examples.py).

Plan checks are cheap and run on every example; full CAD generation (slow) only
on the smallest example of each family.
"""
import pytest

from forma.cad.track import catalog, family as get_family, _cache
from forma.cad.track.examples import check_example, crossing_clearance, layout_settings, load_examples, support_count
from forma.domain.track import TrackPath

FAMILIES = ('coaster', 'train', 'waterslide', 'car', 'aquatic')
ALL = [(fid, ex) for fid in FAMILIES for ex in load_examples(fid)]
IDS = [f'{fid}:{ex["id"]}' for fid, ex in ALL]


@pytest.fixture(autouse=True)
def real_families():
    # other test modules register stand-in families in the shared cache
    _cache.clear()
    yield
    _cache.clear()


def _pieces_estimate(fam, ex):
    """Track parts of an example without CAD: mirrors the extra inserts of each family."""
    n = 0
    for it in ex['items']:
        p = fam.piece(it['piece'])
        path = TrackPath.model_validate(it.get('path') or p.path)
        n += 1
        if fam.id == 'car':
            if path.turn and not (path.bank or path.rise or path.offset or path.loop):
                n += 2                                    # red + white kerbs
            n += {'start_finish': 5, 'bridge': 1, 'tunnel': 1, 'end_barrier': 1, 'start_barrier': 1}.get(p.id, 0)
        elif fam.id == 'train' and p.options.get('kind') in ('tunnel', 'station', 'level_crossing', 'buffer'):
            n += 1
    return n


_vehicles: dict[str, int] = {}


def _vehicle_parts(fam):
    """Parts of the train generate_layout places (lead + one module if the family has modules)."""
    if fam.id not in _vehicles and not fam.vehicles():
        _vehicles[fam.id] = 0  # family without vehicles (e.g. aquatic channel)
    if fam.id not in _vehicles:
        lead = fam.vehicle('auto', 'lead')
        mods = [fam.vehicle('auto', 'module')] if any(v.role == 'module' for v in fam.vehicles()) else []
        _vehicles[fam.id] = len(fam.build_vehicle(lead, mods, .25, {}))
    return _vehicles[fam.id]


def test_every_family_has_curated_examples():
    for fid in FAMILIES:
        exs = load_examples(fid)
        assert len(exs) >= 4, fid
        assert len({e['id'] for e in exs}) == len(exs), fid
        for e in exs:
            assert e['label'] and e['description'] and e['tags'], e['id']
            assert 1 <= len(e['items']) <= 40, e['id']
    assert any(not e['closed'] for e in load_examples('waterslide'))
    assert all(e['closed'] for fid in ('coaster', 'train', 'car') for e in load_examples(fid))


def test_catalog_serves_examples():
    for f in catalog():
        assert f['examples'] == load_examples(f['id'])
        ids = {p['id'] for p in f['pieces']}
        for e in f['examples']:
            assert {'id', 'label', 'description', 'items', 'elevation', 'supports', 'vehicle', 'closed', 'tags'} <= set(e)
            assert all(i['piece'] in ids for i in e['items']), e['id']


def test_family_without_examples_module_has_none():
    from forma.cad.track.family import TrackFamily
    f = TrackFamily()
    f.id = 'nessuna'
    assert f.examples() == []


@pytest.mark.parametrize('fid,ex', ALL, ids=IDS)
def test_example_plans_cleanly(fid, ex):
    fam = get_family(fid)
    r = check_example(fam, ex)
    assert not r['issues'], r['issues']
    assert r['plan']['closed'] == ex['closed']
    assert r['zmin'] >= -1e-6
    if not ex['closed']:
        assert abs(r['plan']['pieces'][-1]['end'][2]) < 1e-6        # open courses end on the floor
    if 'incrocio' in ex['tags'] or 'otto' in ex['tags']:
        assert r['crossings'] > 0                                   # the figure-eight really crosses itself
    levels = [t for t in ex['tags'] if t.endswith('livelli') or t.endswith('livello')]
    if levels and levels[0][0].isdigit():
        assert round(r['zmax'] / fam.height_step) >= int(levels[0].split()[0])   # the tag tells the truth
    # the scene limit with supports and the sample vehicle
    total = _pieces_estimate(fam, ex) + support_count(fam, {**ex, 'supports': True}) + _vehicle_parts(fam)
    assert total <= 140, f'{total} parti'


def test_checker_catches_bad_layouts():
    fam = get_family('coaster')
    base = dict(id='x', label='x', description='', elevation=0, supports=True, vehicle=False, tags=['x'])
    # open oval declared closed
    r = check_example(fam, {**base, 'items': [{'piece': 'straight_m', 'options': {}}] * 2, 'closed': True})
    assert any('chiude' in i for i in r['issues'])
    # descends below the floor
    r = check_example(fam, {**base, 'items': [{'piece': 'drop_1', 'options': {}}], 'closed': False})
    assert any('pavimento' in i for i in r['issues'])
    # flat figure-eight crossing at the same height (4 × 90° left, then 4 × 90° right through the start)
    eight = ['straight_l', 'curve_90_m', 'curve_90_m', 'curve_90_m', 'straight_l', 'straight_l',
             'curve_90_m_dx', 'curve_90_m_dx', 'curve_90_m_dx', 'straight_l']
    r = check_example(fam, {**base, 'items': [{'piece': p, 'options': {}} for p in eight], 'closed': False})
    assert any('incrocio' in i for i in r['issues'])
    assert crossing_clearance('coaster') >= 75


def _smallest(fid):
    return min(load_examples(fid), key=lambda e: (len(e['items']), e['id']))


@pytest.mark.parametrize('fid', FAMILIES)
def test_smallest_example_generates(fid):
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    ex = _smallest(fid)
    fam = get_family(fid)
    cmd = layout_settings(fid, ex, supports=True, vehicle=bool(fam.vehicles()))
    r = MechanicalService().execute(Project(), cmd)
    tracks = [o for o in r.objects if o['type'] == 'track_part']
    assert len(tracks) == len(r.objects) <= 140
    expected = _pieces_estimate(fam, ex) + support_count(fam, {**ex, 'supports': True}) + _vehicle_parts(fam)
    if fid == 'aquatic':  # each module is several printable parts (split for the bed + frames + panels)
        assert expected <= len(r.objects) <= 140
    else:
        # mid-span supports (support_mode='full') are appended after pieces, joint supports and vehicle
        extra = r.objects[expected:]
        assert len(r.objects) >= expected
        assert all(str(o.get('mechanical_role', '')).startswith('support') for o in extra)
    assert any(('Circuito chiuso' if ex['closed'] else 'Circuito aperto') in n for n in r.warnings)
