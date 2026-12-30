"""Pieces of the Japanese village, the ice zone, the volcano and the crystal cave."""
import functools

import pytest
from scenery_checks import build, cmd, gap, named, shared, world

from forma.cad.scenery.props import registry as R

R.load()
MINE = dict(japan=['torii', 'pagoda', 'jhouse', 'toro', 'jfence', 'zen'], ice=['icepeak', 'icearch', 'icicles', 'floes', 'frozen'],
            volcano=['volcano', 'lavaflow', 'lavarocks', 'smoke'], crystal=['niche', 'gallery', 'stalactites', 'cascade', 'ropeposts'])
ALL = [i for ids in MINE.values() for i in ids]


@functools.lru_cache(maxsize=None)
def made(piece, values=(), mount='flat'):
    return build(cmd('prop', prop=dict(piece=piece, values=dict(values), seed=2, mount=mount)), floor=mount == 'flat')


def mixes(piece):
    """Few designs that together show every choice of every pick and check at least once."""
    choices = {}
    for f in R.PIECES[piece].fields.values():
        if f['id'] in ('stone', 'color', 'roofs', 'walls'):                        # colours only
            continue
        if f['type'] == 'pick':
            rest = [o['id'] for o in f['options'] if o['id'] != f['default']]
            choices[f['id']] = ['train', 'aquatic'] if f['id'] == 'fits_for' else rest
        elif f['type'] == 'check':
            choices[f['id']] = [not f['default']]
    n = max(map(len, choices.values()), default=0)
    return [tuple((i, c[j]) for i, c in choices.items() if j < len(c)) for j in range(n)]


@pytest.mark.parametrize('piece', ALL)
def test_defaults(piece):
    theme = next(t for t, ids in MINE.items() if piece in ids)
    assert R.PIECES[piece].theme == theme
    parts, notes = made(piece)
    assert parts and notes


@pytest.mark.parametrize('piece,values', [(p, v) for p in ALL for v in mixes(p)])
def test_options(piece, values):
    assert made(piece, values)[0]


@pytest.mark.parametrize('piece', ['pagoda', 'torii', 'icearch', 'cascade'])
def test_dowel_holes(piece):
    parts, _ = made(piece, mount='peg')
    assert any(p['mechanical_role'] == 'scenery_pin' for p in parts)


def test_same_seed_same_shape():
    for piece in ('icepeak', 'volcano', 'stalactites'):
        a = [round(p['_shape'].Volume(), 3) for p in made(piece)[0]]
        b = [round(p['_shape'].Volume(), 3) for p in build(cmd('prop', prop=dict(piece=piece, seed=2)))[0]]
        assert a == b
        assert a != [round(p['_shape'].Volume(), 3) for p in build(cmd('prop', prop=dict(piece=piece, seed=7)))[0]]


def one(parts, *words):
    return named(parts, *words)[0]


C = cmd('prop', prop=dict(piece='zen'))


def clearance():
    from forma.cad.scenery import run_command                                        # the clearance the parts were made with
    from forma.cad.scenery.props import registry
    from forma.cad.scenery import _settings
    run_command(C)
    return _settings(C).clearance


XY = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))
X, Y = XY[:2], XY[2:]
JOINTS = [('torii', 'pilastro', 'pietra di base', XY), ('torii', 'pilastro', 'architrave', XY), ('torii', 'traversa', 'pilastro', Y),
          ('pagoda', 'pareti 1', 'basamento', XY), ('pagoda', 'pareti 1', 'tetto 1', XY), ('pagoda', 'vetro 1', 'pareti 1', XY), ('pagoda', 'guglia', 'tetto 3', XY),
          ('jhouse', 'pareti', 'pavimento', XY), ('jhouse', 'pareti', 'tetto', XY), ('jhouse', 'carta', 'pareti', XY),
          ('toro', 'camera', 'piede', Y), ('toro', 'camera', 'tetto', Y), ('toro', 'vetro', 'camera', Y),
          ('jfence', 'modulo 1', 'modulo 2', Y + ((1, 0, 0),)),
          ('zen', 'sabbia', 'cornice', XY), ('zen', 'sasso 1', 'sabbia', XY),
          ('icepeak', 'Montagna', 'neve', XY), ('frozen', 'neve', 'ghiacciate', XY),
          ('volcano', 'lago', 'monte', XY), ('volcano', 'portaLED', 'monte', XY),
          ('niche', 'cristalli', 'roccia', XY), ('gallery', 'cristalli 1', 'roccia', XY), ('cascade', 'acqua', 'roccia', X),
          ('ropeposts', 'Corda 1', 'Paletto 1', Y)]


@pytest.mark.parametrize('piece,male,female,dirs', JOINTS, ids=[f'{p}-{a}-{b}' for p, a, b, _ in JOINTS])
def test_joint(piece, male, female, dirs):
    parts, _ = made(piece)
    a = one(parts, male) if male != 'Montagna' else parts[0]
    gap(a, one(parts, female), clearance(), dirs)


def test_lava_core_goes_in():
    parts, _ = made('lavarocks')
    core, rock, c = one(parts, 'Masso 1 · lava'), next(p for p in parts if p['name'].endswith('Masso 1')), clearance()
    for d in XY:
        assert shared(world(core, tuple(v * (c - .015) for v in d)), world(rock)) < 2e-3
    for z in (-3., -12.):                                                            # pulled out downwards, never caught
        assert shared(world(core, (0, 0, z)), world(rock)) < 2e-3


def test_clear_messages():
    for piece, values, words in [('volcano', dict(width=60, crater=110), 'cratere'), ('zen', dict(width=40, depth=35, stones=7), 'sassi'),
                                 ('niche', dict(width=130, height=26), 'altezza'), ('floes', dict(width=40, depth=30, count=14), 'piccola')]:
        with pytest.raises(ValueError, match=words):
            build(cmd('prop', prop=dict(piece=piece, values=values)))
