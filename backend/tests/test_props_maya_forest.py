"""Maya temple and enchanted forest: every choice builds closed parts that never overlap, joints keep the clearance."""
import pytest
from scenery_checks import build, flat_below, gap, named

from forma.cad.scenery.props import registry as R

R.load()
MINE = [p.id for p in R.PIECES.values() if p.theme in ('maya', 'forest')]
C = .2
AXES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))


def prop(piece, mount='flat', seed=2, clearance=C, **values):
    return dict(kind='scenery', element='prop', clearance=clearance, prop=dict(piece=piece, values=values, mount=mount, seed=seed))


PAINT = ('stone', 'bark', 'color', 'fits_for', 'glass')      # paint only, or tested with the vehicles
SMALL = dict(mushroom=dict(count=2))                           # quicker, and nothing is lost


def options(piece):
    """Each other choice of every list and box (the defaults are built with the dowels)."""
    out = []
    for f in R.PIECES[piece].fields.values():
        if f['type'] == 'pick' and f['id'] not in PAINT:
            out += [{f['id']: o['id']} for o in f['options'] if o['id'] != f['default']]
        elif f['type'] == 'check' and f['id'] not in PAINT:
            out.append({f['id']: not f['default']})
    return out


@pytest.mark.parametrize('piece,values', [(p, v) for p in MINE for v in options(p)])
def test_builds(piece, values):
    build(prop(piece, **{**SMALL.get(piece, {}), **values}))


@pytest.mark.parametrize('piece', MINE)
def test_with_dowels(piece):
    build(prop(piece, mount='peg'), floor=False)


@pytest.mark.parametrize('piece,values', [
    ('ruin_arch', dict(fits_for='train')), ('ruin_arch', dict(fits_for='aquatic', style='lintel')), ('root_arch', dict(fits_for='coaster')),
    ('log', dict(style='tunnel', fits_for='car')), ('root_arch', dict(fits_for='waterslide'))])
def test_vehicles_pass(piece, values):
    """The box of the vehicle, with its air, stays free all the way through."""
    import cadquery as cq
    from scenery_checks import shared, world

    from forma.cad.scenery.caves import AIR
    q = R.vehicles()[values['fits_for']]
    w, h = 2 * (q['half'] + AIR) - .1, q['height'] + AIR - .1
    parts, _ = build(prop(piece, **values))
    long = 600.
    size, at = ((w, long, h), (-w / 2, -long / 2, 0)) if piece != 'log' else ((long, w, h), (-long / 2, -w / 2, 0))
    free = cq.Solid.makeBox(*size, cq.Vector(*at))
    for p in parts:
        if 'caduto' not in p['name'] or piece == 'log':
            assert shared(world(p), free) < .02, p['name']


def test_pyramid_joints():
    parts, _ = build(prop('pyramid', water=True))
    low, mid, top = (named(parts, f'piano {i}')[0] for i in (1, 2, 3))
    temple = named(parts, 'tempietto')[0]
    gap(low, mid, C)
    gap(mid, top, C)
    gap(temple, top, C)
    gap(named(parts, 'acqua 2')[0], mid, C, dirs=AXES[:2])


@pytest.mark.parametrize('style,a,b', [('corbel', 'metà sinistra', 'chiusura'), ('corbel', 'metà destra', 'chiusura'), ('lintel', 'sinistro', 'architrave'),
                                       ('lintel', 'destro', 'architrave'), ('broken', 'sinistro', 'architrave')])
def test_arch_tenons(style, a, b):
    parts, _ = build(prop('ruin_arch', style=style, vines=False))
    gap(named(parts, a)[0], named(parts, b)[0], C)


@pytest.mark.parametrize('piece,male,female,values', [
    ('torch', 'Fiamma', 'Torcia', {}), ('torch', 'Fiamma', 'Braciere', dict(style='brazier')), ('torch', 'Fiamma', 'Torcia', dict(style='wall', led='5')),
    ('statue', 'fiamma', 'Statua', {}),
    ('mushroom', 'gambi', 'Fungo 1', {}), ('mushroom', 'gambi', 'Fungo 2', dict(led='5')),
    ('hollow_trunk', 'cavo', 'tetto', {}), ('hollow_trunk', 'cavo', 'coperchio', dict(top='lid')), ('hollow_trunk', 'cavo', 'fungo', dict(top='mushroom'))])
def test_round_joints(piece, male, female, values):
    parts, _ = build(prop(piece, clearance=.3, **values))
    m = next(p for p in parts if male in p['name'])
    f = next(p for p in parts if female in p['name'] and p is not m)
    gap(m, f, .3)


def test_lantern_joints():
    parts, _ = build(prop('lantern'))
    d = 2 ** -.5
    gap(named(parts, 'palo')[0], named(parts, 'base')[0], C)
    gap(named(parts, 'gabbia')[0], named(parts, 'tetto')[0], C, dirs=((d, d, 0), (-d, -d, 0), (d, -d, 0), (-d, d, 0)))


def test_same_seed_same_shape():
    for piece in ('head', 'fern', 'glyphs'):
        vol = [[round(p['_shape'].Volume(), 3) for p in build(prop(piece, seed=s))[0]] for s in (5, 5, 6)]
        assert vol[0] == vol[1] != vol[2], piece


@pytest.mark.parametrize('piece,values', [('pyramid', dict(storeys=7)), ('pyramid', dict(rise=40)), ('head', dict(width=22, led='5')),
                                          ('root_arch', dict(thick=30))])
def test_impossible_sizes_say_why(piece, values):
    with pytest.raises(ValueError, match=':'):
        build(prop(piece, **values))


def test_flat_pieces_lie_on_their_back():
    for piece, word in (('ruin_arch', 'Arco'), ('root_arch', 'radici'), ('lantern', 'palo'), ('column', 'caduto'), ('log', 'caduto')):
        parts, _ = build(prop(piece))
        for p in (q for q in named(parts, word) if 'muschio' not in q['name']):
            flat_below(p, 60.)
