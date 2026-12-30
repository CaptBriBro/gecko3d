"""Workshop drawings: what is written for the joiner must be the part the CAD builds."""
import cadquery as cq
import pytest

from forma.cad import terrarium as T
from forma.cad.terrarium import _planned, _settings
from forma.cad.terrarium.drawing import FACES, Drawing, num
from forma.cad.terrarium.solids import PartMaker
from test_terrarium import PRESETS, cmd, module


def pieces(command):
    return [(p, x) for p, x in _planned(_settings(command)).pieces if x.material != 'device']


def rows(command):
    return T.workshop(command)['cut_list']


def variant(command, name):
    return next(v for r in rows(command) for v in r['variants'] if any(p['name'].endswith(name) for p in v['parts']))


def work(v, what, mate=''):
    return next(w for w in v['works'] if w['what'] == what and (not mate or mate in w['mates']))


def redraw(d):
    """The solid made again from the drawing alone."""
    def box(w):
        return cq.Solid.makeBox(*w.size, cq.Vector(*w.lo))

    def solid(w):
        if w.shape == 'hole':
            start = [(a + b) / 2 for a, b in zip(w.lo, w.hi)]
            start[w.axis] = w.lo[w.axis]
            return cq.Solid.makeCylinder(w.diameter / 2, w.size[w.axis], cq.Vector(*start), cq.Vector(*(float(i == w.axis) for i in range(3))))
        if w.shape == 'prism':
            pts = [list(p) for p in w.points]
            for p in pts:
                p[w.axis] = w.lo[w.axis]
            wire = cq.Wire.makePolygon([cq.Vector(*p) for p in pts], close=True)
            return cq.Solid.extrudeLinear(wire, [], cq.Vector(*(w.size[w.axis] * (i == w.axis) for i in range(3))))
        return box(w)
    s = box(d.body)
    for w in sorted(d.works, key=lambda w: not w.add):
        s = s.fuse(solid(w)) if w.add else s.cut(solid(w))
    return s


@pytest.mark.parametrize('joint,corner', [('mortise_tenon', 'dovetail'), ('dowel', 'finger'), ('half_lap', 'rabbet'), ('screw', 'butt'), ('bracket', 'finger')])
def test_the_drawing_alone_gives_back_the_real_part(joint, corner):
    modules = [dict(m, drawers=dict(m['drawers'], joint=corner)) if m.get('drawers') else m for m in PRESETS['classic']['modules']]
    command = cmd(modules, frame=dict(joint=dict(kind=joint)))
    for placed, x in pieces(command):
        if x.bought or x.role in ('panel', 'pane') and x.material == 'mesh' or x.round_axis is not None:
            continue
        real, drawn = PartMaker().make(placed, x, 'assembly')['_shape'].Volume(), redraw(Drawing(x)).Volume()
        # left out on purpose: play of half a millimetre and holes made after gluing through a tenon
        assert abs(real - drawn) < max(20, .004 * real), (x.name, round(real), round(drawn))


def test_tenon_and_mortise_carry_the_chosen_measures_and_fit():
    c = cmd([module(lip_height=0)], frame=dict(post=40, rail_height=60, joint=dict(kind='mortise_tenon', tenon_length=22, tenon_thickness=12, clearance=.3)))
    t = work(variant(c, 'Traverso anteriore basso'), 'Tenone')
    m = work(variant(c, 'Montante anteriore sinistro'), 'Mortasa', 'Traverso anteriore basso')
    assert t['measure'].endswith('× 12 mm, lunghezza 22 mm') and '10' not in t['measure'].split(' × ')[1]
    high = float(t['measure'].split(' × ')[0].replace(',', '.'))
    assert m['measure'] == f'{num(high + .6)} × 12,6 mm, profondità 23 mm'
    assert t['mates'] == ['Montante anteriore sinistro'] or t['mates'] == ['Montante anteriore destro']


def test_groove_hole_and_dowel_measures():
    c = cmd([module(lip_height=0, sides=dict(left=dict(fill='glass', thickness=5)))], frame=dict(joint=dict(kind='dowel', dowel_diameter=8, dowel_length=30, clearance=.2)))
    v = variant(c, 'Traverso sinistro basso')
    g = work(v, 'Scanalatura', 'Vetro fisso sinistro')
    assert g['measure'].split(' × ')[1].startswith('5,6 mm') and g['place'].startswith('per tutta la lunghezza')
    assert work(v, 'Foro per spina')['measure'] == 'Ø8,2 mm, profondità 16 mm'


def test_each_piece_is_listed_once_and_starting_sizes_do_not_change():
    c = cmd(PRESETS['tower']['modules'])
    plain, full = T.plan(c)['cut_list'], rows(c)
    assert plain == [{k: v for k, v in r.items() if k != 'variants'} for r in full]
    assert all(r['count'] == sum(v['count'] for v in r['variants']) == sum(len(v['parts']) for v in r['variants']) for r in full)
    assert sum(r['count'] for r in full) == len(pieces(c))
    assert all(v['size'] == [r['length'], r['width'], r['thickness']] or v['round'] for r in full for v in r['variants'])


def test_equal_pieces_share_a_drawing_and_mirrored_ones_say_so():
    c = cmd([module(lip_height=0)])
    left, right = variant(c, 'Traverso sinistro alto'), variant(c, 'Traverso destro alto')
    assert left == right and left['count'] == 2
    posts = next(r for r in rows(c) if r['name'] == 'Montante')['variants']
    assert [p['mirror_of'] for p in posts if any('destro' in x['name'] for x in p['parts'])] and any(p['mirror_of'] is not None for p in posts)
    for p in posts:
        assert p['mirror_of'] is None or posts[p['mirror_of']]['mirror_of'] is None


@pytest.mark.parametrize('pid', PRESETS)
def test_views_are_complete_and_inside_the_piece(pid):
    for r in rows(cmd(PRESETS[pid]['modules'])):
        for v in r['variants']:
            letters, shown = {w['letter'] for w in v['works']}, set()
            assert len(letters) == len(v['works']) and all(w['face'] in FACES for w in v['works'])
            for view in v['views']:
                for i in view['items']:
                    if i.get('circle'):                              # may open on an edge (half-moon handle): its centre never leaves the part
                        assert 0 <= i['x'] + i['w'] / 2 <= view['width'] and 0 <= i['y'] + i['h'] / 2 <= view['height']
                    else:
                        assert -.05 <= i['x'] and i['x'] + i['w'] <= view['width'] + .05 and -.05 <= i['y'] and i['y'] + i['h'] <= view['height'] + .05, (r['name'], i)
                    if not i['hidden']:
                        shown.add(i['letter'])
                assert all(m[0] == 0 for m in view['marks'])
            assert shown == letters, (r['name'], letters - shown)


@pytest.mark.parametrize('joint', ['screw', 'dowel', 'mortise_tenon'])
@pytest.mark.parametrize('pid', PRESETS)
def test_screws_stay_away_from_the_edges(pid, joint):
    """A hole that breaks out of the side of a post holds nothing."""
    for _, x in pieces(cmd(PRESETS[pid]['modules'], frame=dict(joint=dict(kind=joint)))):
        for w in Drawing(x).works:
            if w.shape == 'hole' and w.what in ('Foro per vite', 'Preforo per vite', 'Foro per spina'):
                for a in (i for i in range(3) if i != w.axis):
                    c = (w.lo[a] + w.hi[a]) / 2
                    assert c - w.diameter / 2 > 1 and c + w.diameter / 2 < Drawing(x).size[a] - 1, (x.name, w)


def test_the_endpoint_answers_and_explains_mistakes(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    monkeypatch.setenv('FORMA_DATA', str(tmp_path))
    from forma.main import create_app
    app = create_app(f'sqlite:///{tmp_path}/p.sqlite3')
    client = TestClient(app, headers={'x-forma-token': app.state.session_token})
    ok = client.post('/api/terrarium/workshop', json=cmd([module()]))
    assert ok.status_code == 200 and ok.json()['cut_list'][0]['variants'][0]['views']
    assert client.post('/api/terrarium/workshop', json=cmd([module(width=120, height=20)])).status_code == 422
