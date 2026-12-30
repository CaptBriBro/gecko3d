"""Steampunk and cyberpunk pieces: every option builds into clean solids and the joints keep the chosen clearance."""
import pytest

from forma.cad import scenery as S
from forma.cad.scenery.props import registry as R
from scenery_checks import build, gap, named, shared, world

R.load()
MINE = sorted(p.id for p in R.PIECES.values() if p.theme in ('steampunk', 'cyberpunk'))
C = .3
X, Y = ((1, 0, 0), (-1, 0, 0)), ((0, 1, 0), (0, -1, 0))
Z = ((0, 0, 1), (0, 0, -1))


def command(piece, seed=2, under='flat', **values):
    return dict(kind='scenery', element='prop', clearance=C, prop=dict(piece=piece, values=values, seed=seed, mount=under))


def parts(piece, **kw):
    return build(command(piece, **kw))[0]


def one(got, *words):
    return named(got, *words)[0]


def moved(p, dx=0., dy=0., dz=0.):
    x, y, z = p['position']
    return dict(p, position=[x + dx, y + dy, z + dz])


def test_the_pieces_of_both_themes_are_listed():
    assert MINE == sorted(['pipe', 'pipework', 'boiler', 'chimney', 'gears', 'gauge', 'pier', 'crane',
                           'tower', 'neon', 'screen', 'antenna', 'walkway', 'vending'])


@pytest.mark.parametrize('piece', MINE)
def test_default_piece_with_instructions(piece):
    assert parts(piece)
    said = S.plan(command(piece))
    assert said['steps'] and said['notes']


@pytest.mark.parametrize('piece', ['boiler', 'gears', 'crane', 'neon', 'tower', 'walkway'])
def test_with_dowels(piece):
    assert any(p['name'] == 'Spina' for p in build(command(piece, under='peg'), floor=False)[0])


# every choice of every menu and both states of the switches (colours change nothing in the shape)
def _options():
    for i in MINE:
        for f in R.PIECES[i].fields.values():
            if f['type'] == 'pick' and f['id'] not in ('color', 'glow'):
                for o in f['options']:
                    if o['id'] != next(iter(f['options']))['id']:
                        yield i, {f['id']: o['id']}
            elif f['type'] == 'check':
                yield i, {f['id']: False}


@pytest.mark.parametrize('piece,values', list(_options()), ids=lambda x: str(x))
def test_every_option(piece, values):
    small = dict(width=70., pipes=3) if piece == 'pipework' else {}
    S.run_command(command(piece, **small, **values))


def test_same_seed_same_shape():
    volume = lambda seed: sum(p['_shape'].Volume() for p in S.run_command(command('neon', seed=seed))[0])
    assert volume(7) == pytest.approx(volume(7)) and volume(8) != pytest.approx(volume(7))


@pytest.mark.parametrize('size', ['10', '20'])
def test_pipes_join(size):
    female = parts('pipe', size=size)[0]
    male = moved(parts('pipe', size=size, finish='plain')[0], dx=-60.)
    assert shared(world(male), world(female)) < .02
    gap(male, female, C, Y + ((0, 0, 1),))
    for shape in ('elbow', 'tee', 'cross'):
        other = parts('pipe', size=size, shape=shape)[0]
        x = world(other).BoundingBox().xmin
        start = dict(elbow=-1.6 * float(size) * .6, tee=-1.6 * float(size), cross=-1.6 * float(size))[shape]
        assert x <= start + .1
        dy = -1.6 * float(size) * .4 if shape == 'elbow' else 0.
        mate = moved(male, dx=start + 30., dy=dy)
        assert shared(world(mate), world(other)) < .02
        gap(mate, other, C, Y)


def test_steampunk_joints():
    valve = parts('pipe', shape='valve')
    gap(one(valve, 'volantino'), valve[0], C, X + Y)
    boiler = parts('boiler')
    gap(one(boiler, 'vetro'), boiler[0], C, X + Z)
    chimney = parts('chimney')
    gap(one(chimney, 'vapore'), chimney[0], C, X + Y)
    gears = parts('gears', pose='flat')
    gap(gears[0], one(gears, 'ruota 2'), C, X + Y)
    stand = parts('gears')
    gap(one(stand, 'piastra'), one(stand, 'piede'), C, Y)
    gauge = parts('gauge')
    gap(one(gauge, 'lancetta'), one(gauge, 'quadrante'), C, X + Z)
    pier = parts('pier', width=80.)
    gap(moved(pier[0], dx=-80.), pier[0], C, Y)
    bollard = one(pier, 'bitta')
    gap(bollard, pier[0], C, X + Y)
    crane = parts('crane')
    gap(crane[0], crane[1], C, X + Y)


def test_cyberpunk_joints():
    sign = parts('neon')
    frame, glass = one(sign, 'cornice'), one(sign, 'scritta')
    gap(glass, frame, C, X + Z)
    gap(one(sign, 'palo'), frame, C, X + Y)
    tower = parts('tower', floors=2)
    gap(one(tower, 'basamento'), one(tower, 'piano 1'), C, X + Y)
    gap(one(tower, 'piano 1'), one(tower, 'piano 2'), C, X + Y)
    gap(one(tower, 'piano 2'), one(tower, 'tetto'), C, X + Y)
    antenna = parts('antenna')
    gap(antenna[0], antenna[1], C, X)
    walk = parts('walkway')
    gap(walk[0], one(walk, 'piano'), C, X + Y)
    gap(one(walk, 'striscia'), walk[0], C, X)
    machine = parts('vending')
    gap(one(machine, 'vetro'), machine[0], C, X + Z)
    kiosk = parts('vending', shape='kiosk')
    gap(kiosk[0], one(kiosk, 'tettoia'), C, X + Y)


@pytest.mark.parametrize('diameter', [26., 40., 90.])
def test_the_lamp_chamber_of_a_boiler_stays_closed_on_top(diameter):
    from forma.cad.scenery.shapes import cq
    tank = S.run_command(command('boiler', shape='horizontal', diameter=diameter, height=90., bands=0))[0][0]['_shape']
    R_, hc = diameter / 2, diameter / 2 + max(7., .2 * diameter / 2)
    # a thin slab of wall just under the top, over the porthole, is all material
    skin = cq.Solid.makeBox(8, 1, .5, cq.Vector(-4, -.5, hc + R_ - 1.2))
    assert shared(skin, tank) == pytest.approx(skin.Volume(), rel=.01)


def test_a_tall_narrow_tower_narrows_less_instead_of_failing():
    got, notes = S.run_command(command('tower', floors=7, width=30., depth=28., setback=5., glass=False, neon=False))
    assert world(named(got, 'piano 7')[0]).BoundingBox().xlen >= 22. and any('ridotto' in n for n in notes)


@pytest.mark.parametrize('who', ['train', 'coaster', 'car', 'waterslide', 'aquatic'])
def test_vehicles_pass_under_the_walkway(who):
    from forma.cad.scenery.shapes import cq
    got, _ = S.run_command(command('walkway', fits_for=who, style='gate'))
    v = R.vehicles()[who]
    w, h = 2 * v['half'], v['height']
    room = cq.Solid.makeBox(w, 200, h, cq.Vector(-w / 2, -100, .01))
    for p in got:
        assert shared(room, world(p)) < 1e-3, p['name']


@pytest.mark.parametrize('piece,values,words', [
    ('gauge', dict(diameter=24., led='5'), 'diametro'),
])
def test_impossible_measures_are_said_in_italian(piece, values, words):
    with pytest.raises(ValueError, match=words):
        S.run_command(command(piece, **values))


@pytest.mark.parametrize('piece,values', [
    ('boiler', dict(shape='horizontal', height=75.)), ('boiler', dict(diameter=90., height=180.)), ('chimney', dict(height=220.)),
    ('tower', dict(storey=24., floors=2, detail=1.)), ('neon', dict(frame='hex', mount='feet', symbols='circuit')), ('crane', dict(height=25., boom=40., angle=0.)),
])
def test_measures_that_once_broke(piece, values):
    for seed in (2, 9):
        try:
            S.run_command(command(piece, seed=seed, **values))
        except ValueError as e:
            assert piece == 'crane' and 'cavo' in str(e)
