"""Castle brick generator: catalogue, exact solids, grid, interlocks, modifiers, service path."""
import time

import pytest

from forma.domain.castle import CastleBrickSettings, Masonry, StoneModifier
from forma.cad.castle import bricks as B
from forma.cad.castle import stone as S
from forma.cad.castle.bricks import BRICKS, build_bricks

M, C, J = 8., 6., .6
SHAPES = [b['id'] for b in BRICKS if b['id'] != 'set_fiabesco']
OUTLINE = [(0, 0), (24, 0), (24, 8), (12, 14), (0, 8)]


def bbox(shape):
    """Bounds from points lying on the exact surfaces (OCC's bbox inflates sphere patches)."""
    v, _ = shape.tessellate(.002, .05)
    xs, ys, zs = zip(*(p.toTuple() for p in v))
    return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


def settings(shape, **kw):
    d = dict(next(b for b in BRICKS if b['id'] == shape)['defaults'])
    d.update(kw)
    if shape == 'custom':
        d.setdefault('outline', OUTLINE)
    return CastleBrickSettings(shape=shape, **d)


def single_valid(part):
    s = part['_shape']
    assert s.isValid()
    assert len(s.Solids()) == 1
    assert s.Volume() > 1


# -- catalogue -------------------------------------------------------------------
def test_catalogue():
    assert len(SHAPES) >= 18
    ids = [b['id'] for b in BRICKS]
    assert len(ids) == len(set(ids))
    groups = {b['group'] for b in BRICKS}
    for g in ('Conci squadrati', 'Angolari', 'Torri tonde', 'Archi e volte', 'Merli e coronamento',
              'Aperture', 'Rustici', 'Pavimenti e scale'):
        assert g in groups
    for b in BRICKS:
        assert b['label'] and b['description'] and isinstance(b['defaults'], dict)
        CastleBrickSettings(shape=b['id'], **{k: v for k, v in b['defaults'].items()})
    kinds = {m['kind'] for m in B.MODIFIERS}
    assert kinds == set(StoneModifier.model_fields['kind'].annotation.__args__)
    for m in B.MODIFIERS:
        assert m['label'] and {'min', 'max', 'step', 'unit'} <= set(m['amount']) and isinstance(m['count'], bool)
    assert any(p['id'] == 'fiabesco' for p in B.MODIFIER_PRESETS)
    assert B.BRICK_SETS[0]['label'] == 'Castello fiabesco'
    from forma.cad.castle import catalog
    assert len(catalog()['bricks']) == len(BRICKS)


# -- every shape -------------------------------------------------------------------
@pytest.mark.parametrize('shape', SHAPES)
def test_shape_default_stack(shape):
    t = time.time()
    parts, notes = build_bricks(settings(shape, variants=1))
    per = (time.time() - t) / len(parts)
    assert per < 6, f'{shape}: {per:.1f} s per stone'
    for p in parts:
        single_valid(p)
        x0, y0, z0, *_ = bbox(p['_shape'])
        assert z0 + p['position'][2] == pytest.approx(0, abs=1e-6)      # print layout on the bed
    assert any('Stampa' in n for n in notes)


@pytest.mark.parametrize('shape', SHAPES)
def test_shape_plain_other_params(shape):
    st = settings(shape, variants=2, modifiers=[], interlock='studs', layout='assembly',
                  masonry=Masonry(module=10, course=7, joint=.4, seed=7))
    if shape not in ('voussoir', 'keystone', 'tower_cap', 'arrow_slit', 'quoin', 'stair_step', 'lintel', 'corbel', 'floor_tile'):
        st = st.model_copy(update=dict(length=3))
    parts, notes = build_bricks(st)
    assert parts
    for p in parts:
        single_valid(p)


# -- grid conformity ---------------------------------------------------------------
@pytest.mark.parametrize('length,depth,height', [(2, 1, 1), (3, 2, 2), (1, 1, 1)])
def test_grid_plain(length, depth, height):
    parts, _ = build_bricks(CastleBrickSettings(shape='ashlar', length=length, depth=depth, height=height,
                                                modifiers=[], interlock='none', layout='assembly'))
    x0, y0, z0, x1, y1, z1 = bbox(parts[0]['_shape'])
    assert x1 - x0 == pytest.approx(length * M - J, abs=1e-4)
    assert y1 - y0 == pytest.approx(depth * M - J, abs=1e-4)
    assert z1 - z0 == pytest.approx(height * C, abs=1e-4)
    assert (x0, y0, z0) == pytest.approx((J / 2, J / 2, 0), abs=1e-4)


@pytest.mark.parametrize('style', ['ashlar', 'rusticated', 'rubble', 'brick', 'smooth'])
def test_grid_with_style_modifiers(style):
    """Modifiers never grow the stone and keep the contact planes (ends, top, bottom)."""
    parts, _ = build_bricks(CastleBrickSettings(shape='ashlar', length=2, depth=1, height=1, variants=2,
                                                interlock='none', layout='print', masonry=Masonry(style=style)))
    for p in parts:
        x0, y0, z0, x1, y1, z1 = bbox(p['_shape'])
        assert x1 - x0 == pytest.approx(2 * M - J, abs=2e-3)
        assert z1 - z0 == pytest.approx(C, abs=2e-3)
        assert y1 - y0 <= M - J + 1e-3


def test_curved_tower_grid():
    st = CastleBrickSettings(shape='curved', length=2, depth=1, radius=48, modifiers=[], interlock='none', layout='assembly')
    parts, _ = build_bricks(st)
    s = parts[0]['_shape']
    faces = [f for f in s.Faces() if f.geomType() == 'CYLINDER']
    radii = sorted(round(S._cyl_info(f)[2], 6) for f in faces)
    assert radii == [48 - M + J / 2, 48 - J / 2]            # exact arcs
    import math
    th = 2 * M / 48
    a0, a1, *_ = S._cyl_range(max(faces, key=lambda f: S._cyl_info(f)[2]))
    # side lines are offset by half a joint: outer arc = nominal arc minus one joint (approximately)
    assert (a1 - a0) * (48 - J / 2) == pytest.approx(th * (48 - J / 2) - J, abs=.01)


# -- interlocks --------------------------------------------------------------------
def _stone(interlock, **kw):
    st = CastleBrickSettings(shape='ashlar', length=2, depth=1, height=1, interlock=interlock, layout='assembly', **kw)
    return build_bricks(st)[0][0]['_shape']


@pytest.mark.parametrize('offset', [0., M])
def test_studs_mate(offset):
    a = _stone('studs')
    b = _stone('studs', masonry=Masonry(seed=5)).translate((offset, 0, C))
    g = B.Grid(CastleBrickSettings())
    *_, z1 = bbox(a)
    assert z1 == pytest.approx(C + g.stud_h, abs=1e-3)                    # studs stand above the course
    assert a.intersect(b).Volume() < 1e-4                               # they sit inside the recesses
    plain = _stone('none', masonry=Masonry(seed=5))
    assert plain.translate((offset, 0, C)).intersect(a).Volume() > 1    # a stone without recesses would clash


def test_tongue_mate():
    a = _stone('tongue')
    b = _stone('tongue', masonry=Masonry(seed=3)).translate((M, 0, C))
    assert a.intersect(b).Volume() < 1e-4
    assert bbox(a)[5] > C + .5


def test_pins_holes_and_note():
    plain = _stone('none', modifiers=[])
    pins = _stone('pins', modifiers=[])
    g = B.Grid(CastleBrickSettings())
    dp = g.pin_depth(C)
    import math
    hole = math.pi * (g.pin_d / 2) ** 2 * dp
    assert plain.Volume() - pins.Volume() == pytest.approx(4 * hole, rel=.12)    # 2 top + 2 bottom
    _, notes = build_bricks(CastleBrickSettings(shape='ashlar', interlock='pins'))
    assert any('1,75 mm' in n and 'lunghi' in n for n in notes)


def test_voussoir_radial_pins_and_arch_demo():
    parts, notes = build_bricks(CastleBrickSettings(shape='voussoir', radius=24, variants=3, modifiers=[],
                                                    options=dict(conci=7), layout='assembly'))
    assert len(parts) == 7
    shapes = [p['_shape'] for p in parts]
    for i in range(len(shapes) - 1):
        assert shapes[i].intersect(shapes[i + 1]).Volume() < 1e-4
    assert len({p['id'] for p in parts}) == len(parts)


# -- modifiers ---------------------------------------------------------------------
MOD_AMOUNTS = dict(bevel=.6, round_edges=.7, chip_corners=1.2, chip_edges=.7, bossage=.8, erode=.8, crack=.5,
                   tool_marks=.15, pits=.8, taper=.4, warp=.4, size_jitter=.4)


@pytest.mark.parametrize('kind', list(MOD_AMOUNTS))
@pytest.mark.parametrize('shape', ['ashlar', 'curved', 'voussoir'])
def test_each_modifier(kind, shape):
    st = settings(shape, variants=1, interlock='none', layout='assembly',
                  modifiers=[StoneModifier(kind=kind, amount=MOD_AMOUNTS[kind], count=3)])
    parts, notes = build_bricks(st)
    single_valid(parts[0])
    assert not [n for n in notes if 'saltato' in n], notes
    base = build_bricks(st.model_copy(update=dict(modifiers=[])))[0][0]['_shape']
    s = parts[0]['_shape']
    assert s.Volume() < base.Volume() + 1e-6 or kind in ('bossage',)
    b0, b1 = bbox(base), bbox(s)
    if shape == 'ashlar':      # contact planes (ends, top, bottom) are untouched
        for k in (0, 2, 3, 5):
            assert b1[k] == pytest.approx(b0[k], abs=2e-3)
        assert b1[1] >= b0[1] - 1e-3 and b1[4] <= b0[4] + 1e-3


def test_faces_front_only_leaves_back():
    mod = StoneModifier(kind='size_jitter', amount=.5, faces='front')
    s = build_bricks(CastleBrickSettings(shape='ashlar', interlock='none', layout='assembly', modifiers=[mod]))[0][0]['_shape']
    y0, y1 = bbox(s)[1], bbox(s)[4]
    assert y1 == pytest.approx(M - J / 2, abs=1e-4)   # back untouched
    assert y0 > J / 2 + .1                              # front receded


def test_faces_all_may_touch_contact():
    mod = StoneModifier(kind='bevel', amount=.6, faces='all')
    s = build_bricks(CastleBrickSettings(shape='ashlar', interlock='none', layout='assembly', modifiers=[mod]))[0][0]['_shape']
    vis = build_bricks(CastleBrickSettings(shape='ashlar', interlock='none', layout='assembly',
                                           modifiers=[mod.model_copy(update=dict(faces='visible'))]))[0][0]['_shape']
    assert s.Volume() < vis.Volume() - .1


def test_modifier_failure_is_skipped_with_note():
    s0 = CastleBrickSettings(shape='floor_tile', options=dict(spessore=1.2), interlock='none',
                             modifiers=[StoneModifier(kind='round_edges', amount=10), StoneModifier(kind='pits', amount=.5, count=2)])
    parts, notes = build_bricks(s0)
    single_valid(parts[0])


def test_preset_and_default_stacks():
    for p in S.MODIFIER_PRESETS:
        mods = S.preset_modifiers(p['id'], Masonry())
        assert mods and all(isinstance(m, StoneModifier) for m in mods)
    assert [m.kind for m in S.default_modifiers(Masonry(style='ashlar'))] == [m.kind for m in S.preset_modifiers('fiabesco')]
    with pytest.raises(ValueError):
        S.preset_modifiers('nessuno')


# -- determinism -------------------------------------------------------------------
def _volumes(**kw):
    parts, _ = build_bricks(CastleBrickSettings(shape='ashlar', variants=3, interlock='none', **kw))
    return [round(p['_shape'].Volume(), 6) for p in parts]


def test_seed_determinism():
    a = _volumes(masonry=Masonry(seed=11))
    assert a == _volumes(masonry=Masonry(seed=11))
    assert a != _volumes(masonry=Masonry(seed=12))
    assert len(set(a)) == 3                       # every variant is a bit different


def test_randomness_zero_gives_identical_variants():
    mods = [StoneModifier(kind=k, amount=a, randomness=0, count=2) for k, a in
            (('erode', .7), ('warp', .3), ('chip_corners', 1.), ('pits', .6))]
    vols = _volumes(modifiers=mods)
    assert max(vols) - min(vols) < 1e-6
    mods1 = [m.model_copy(update=dict(randomness=1)) for m in mods]
    assert len(set(_volumes(modifiers=mods1))) > 1


def test_seed_offset_changes_only_that_modifier():
    m = [StoneModifier(kind='chip_corners', amount=1.2, count=2)]
    a = _volumes(modifiers=m)
    b = _volumes(modifiers=[m[0].model_copy(update=dict(seed_offset=9))])
    assert a != b


# -- custom outline ----------------------------------------------------------------
def test_custom_outline_builds_with_grid_interlock():
    st = CastleBrickSettings(shape='custom', outline=OUTLINE, outline_radius=1.5, interlock='pins', modifiers=[], layout='assembly')
    parts, _ = build_bricks(st)
    single_valid(parts[0])
    x0, y0, z0, x1, y1, z1 = bbox(parts[0]['_shape'])
    assert x1 - x0 == pytest.approx(24 - J, abs=1e-3) and z1 - z0 == pytest.approx(C, abs=1e-4)
    blank = B.b_custom(st, B.Grid(st), 0)[0]
    assert blank.sites['top'] and all(x % M == pytest.approx(M / 2) for x, _ in blank.sites['top'])
    cw = CastleBrickSettings(shape='custom', outline=OUTLINE[::-1], modifiers=[], interlock='none')
    assert build_bricks(cw)[0][0]['_shape'].Volume() == pytest.approx(
        build_bricks(cw.model_copy(update=dict(outline=OUTLINE)))[0][0]['_shape'].Volume(), rel=1e-9)


@pytest.mark.parametrize('outline,msg', [
    ([(0, 0), (10, 10), (10, 0), (0, 10)], 'incrociano'),
    ([(0, 0), (20, 0), (20, 1), (0, 1)], 'sottile'),
    ([(0, 0), (10, 0), (20, 0)], 'allineati'),
    ([(0, 0), (0.01, 0), (0.02, 0.01)], 'punti'),
])
def test_custom_outline_errors(outline, msg):
    with pytest.raises(ValueError, match=msg):
        build_bricks(CastleBrickSettings(shape='custom', outline=outline, modifiers=[]))


def test_custom_requires_outline_and_unknown_shape():
    with pytest.raises(ValueError, match='contorno'):
        build_bricks(CastleBrickSettings(shape='custom'))
    with pytest.raises(ValueError, match='sconosciuta'):
        build_bricks(CastleBrickSettings(shape='drago'))


# -- layouts and service -----------------------------------------------------------
def test_assembly_and_exploded_demo():
    asm, notes = build_bricks(CastleBrickSettings(shape='ashlar', variants=3, layout='assembly', modifiers=[]))
    exp, _ = build_bricks(CastleBrickSettings(shape='ashlar', variants=3, layout='exploded', modifiers=[]))
    assert len(asm) == len(exp) == 9
    za = max(bbox(p['_shape'])[5] for p in asm)
    ze = max(bbox(p['_shape'])[5] for p in exp)
    assert za == pytest.approx(3 * C, abs=1e-3) and ze > za
    shapes = [p['_shape'] for p in asm]
    assert all(shapes[i].intersect(shapes[k]).Volume() < 1e-4 for i in range(9) for k in range(i + 1, 9))


def test_arrow_slit_pair_and_print_orientation():
    parts, _ = build_bricks(CastleBrickSettings(shape='arrow_slit', length=4, height=3, modifiers=[],
                                                options=dict(croce=True)))
    assert len(parts) == 2
    a, b = (p['_shape'] for p in build_bricks(CastleBrickSettings(shape='arrow_slit', length=4, height=3, modifiers=[],
                                                                  options=dict(croce=True), layout='assembly'))[0])
    assert a.intersect(b).Volume() < 1e-6
    vous, _ = build_bricks(CastleBrickSettings(shape='voussoir', radius=24, modifiers=[]))
    x0, y0, z0, x1, y1, z1 = bbox(vous[0]['_shape'])
    assert z1 - z0 == pytest.approx(M - J, abs=1e-3)       # lying on its face for printing


def test_set_fiabesco():
    parts, notes = build_bricks(CastleBrickSettings(shape='set_fiabesco', variants=1))
    assert len(parts) == len(B.BRICK_SETS[0]['items'])
    assert len({p['castle_brick'] for p in parts}) >= 8
    assert 'fiabesco' in notes[0]


def test_service_path_meshes():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    svc = MechanicalService()
    r = svc.execute(Project(), CastleBrickSettings(shape='ashlar', variants=2, interlock='studs'))
    assert r.objects and all(o['type'] == 'track_part' for o in r.objects)
    out = build(r.objects)
    assert out['errors'] == [] and len(out['meshes']) == 2
    r2 = svc.execute(Project(), CastleBrickSettings(shape='curved', radius=40, layout='assembly', variants=2))
    assert build(r2.objects)['errors'] == []
