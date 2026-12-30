"""Raised stones: loose stones, inserts, brick arches, plaster, broken tops, low walls, rocks."""
import math
import random

import cadquery as cq
import pytest

from forma.cad.castle import cells as CL
from forma.cad.castle import generate, run_command
from forma.cad.castle import structures as ST
from forma.domain.castle import CastleLayoutSettings, CastleStructureSettings, Masonry

LOOSE = ('fieldstone', 'worn', 'drystone')


def build(sid, masonry=None, **kw):
    kw.setdefault('height', 10)
    m = Masonry(**{**dict(style='fieldstone', joint_depth=.9, size_variation=.6), **(masonry or {})})
    parts, notes = ST.build_structure(CastleStructureSettings(structure=sid, masonry=m, **kw))
    assert not [n for n in notes if 'non applicat' in n and 'muratura' in n or 'in rilievo non' in n], notes
    return parts, notes


def watertight(shape):
    """Closed solid: every triangle edge is shared by exactly two triangles, opposite ways."""
    from collections import Counter
    v, t = shape.tessellate(.05, .3)
    ids, key = {}, []
    for p in v:
        key.append(ids.setdefault(tuple(round(c, 4) for c in p.toTuple()), len(ids)))
    c = Counter()
    for tri in t:
        a = [key[i] for i in tri]
        if len(set(a)) == 3:
            for i in range(3):
                c[(a[i], a[(i + 1) % 3])] += 1
    return all(c[(b, a)] == n for (a, b), n in c.items())


def one(shape):
    return shape.isValid() and len(shape.Solids()) == 1


def test_cells_are_convex_disjoint_and_out_of_the_openings():
    hole = [(40, -1), (70, -1), (70, 30), (55, 40), (40, 30)]
    for rows, variety in ((0., .2), (0., 1.), (.75, .5)):
        rc = CL.Recipe(12, 9, variety, .8, .2, rows)
        raw = CL.irregular(random.Random(5), [(0, 0), (110, 0), (110, 60), (0, 60)], [hole], rc)
        cells = [c for c in (CL.dress(random.Random(1), p, rc) for p in raw) if c]
        assert len(cells) > 30
        for i, c in enumerate(cells):
            assert CL.area(c.poly) > 0 and all(-1e-6 <= u <= 110 + 1e-6 and -1e-6 <= z <= 60 + 1e-6 for u, z in c.poly)
            assert len(CL.intersect(c.poly, hole)) < 3
            for d in cells[i + 1:]:
                q = CL.intersect(c.poly, d.poly)
                assert len(q) < 3 or CL.area(q) < 1e-6
        # no level where one straight course line crosses the whole wall
        if not rows:
            assert all(any(min(z for _, z in c.poly) < h < max(z for _, z in c.poly) for c in cells) for h in range(3, 57))


@pytest.mark.parametrize('style', LOOSE)
@pytest.mark.parametrize('sid', ['wall', 'wall_corner', 'round_tower'])
def test_loose_stones_make_one_closed_solid_inside_the_same_envelope(sid, style):
    kw = dict(length=48) if 'wall' in sid else dict(radius=20, roof='none')
    a = build(sid, dict(style=style), **kw)[0][-1 if sid == 'round_tower' else 0]['_shape']
    b = [p for p in build(sid, dict(style='smooth'), **kw)[0] if p['name'].startswith(('Muro', 'Torre'))][0]['_shape']
    assert one(a) and watertight(a)
    A, B = a.BoundingBox(), b.BoundingBox()
    # flat walls never grow; on a round tower the corners of a wide flat stone stand out by a few tenths
    out = .6 if sid == 'round_tower' else .03
    for k in ('xmin', 'ymin', 'zmin', 'xmax', 'ymax', 'zmax'):
        d = (getattr(A, k) - getattr(B, k)) * (1 if k.endswith('max') else -1)
        assert -.35 < d <= out, (k, d)
    assert len(a.Faces()) > 5 * len(b.Faces())


def test_same_seed_same_stones_and_controls_change_them():
    def key(**m):
        s = build('wall', m, length=48, arrow_slits=0)[0][0]['_shape']
        return len(s.Faces()), round(s.Volume(), 4)
    base = key()
    assert key() == base and key(seed=2) != base
    def mean_stone(**m):
        got = [v for p in build('wall', dict(m, two_tone=True), length=48, arrow_slits=0)[0][1:] for v in p['_shape'].Solids()]
        return sum(v.Volume() for v in got) / len(got)
    assert mean_stone(course=9) > 1.2 * mean_stone()       # taller courses, bigger stones
    assert key(joint=2.)[1] < base[1]                      # wider mortar
    assert key(bevel=2.) != base and key(size_variation=0.) != base and key(roughness=0.) != base


def test_openings_and_connectors_stay_free():
    m = dict(inserts=.2)
    parts, _ = build('wall_arch', m, length=96, height=14, options=dict(arch_trim='brick', door_width=36))
    probe = cq.Solid.makeBox(35.6, 40, 20, cq.Vector(-17.8, -20, .1))
    for p in parts:
        assert p['_shape'].intersect(probe).Volume() < 1e-6, p['name']
    # a tower with raised stones still slides on the tenon of the wall
    for sid, size, name in (('square_tower', dict(width=40), 'Torre quadrata'), ('round_tower', dict(radius=20), 'Torre tonda')):
        m = dict(style='drystone')
        tower = [p for p in build(sid, m, roof='none', options=dict(sides='E'), **size)[0] if p['name'] == name][0]['_shape']
        wall = build('wall', m, length=48)[0][0]['_shape'].translate((20 + 24, 0, 0))
        assert tower.intersect(wall).Volume() < .05, sid


def test_colours_come_out_as_inlays_that_fill_their_seats():
    parts, notes = build('wall_arch', dict(plaster=.7), length=96, height=14, options=dict(arch_trim='brick'))
    names = [p['name'] for p in parts]
    assert names == ['Muro con arco', 'Muro con arco - inserti', 'Muro con arco - pietre']
    assert len({p['color'] for p in parts}) == 3 and any('più colori' in n for n in notes)
    body = parts[0]['_shape']
    assert one(body)
    for p in parts[1:]:
        assert p['_shape'].isValid() and len(p['_shape'].Solids()) > 10
        assert body.intersect(p['_shape']).Volume() < 1e-3
    # one piece, one colour when it has to be printed or cut in sections
    arch, flat = dict(length=96, height=14), dict(length=48, height=14, arrow_slits=0)
    for sid, kw in (('wall_arch', dict(arch, layout='print')), ('wall_arch', dict(arch, options=dict(arch_trim='brick', split_colors=False))),
                    ('wall', dict(flat, build='sections', options=dict(section_courses=6)))):
        got = build(sid, dict(plaster=.7, inserts=.2), **kw)[0]
        assert all(one(p['_shape']) and 'inserti' not in p['name'] for p in got)
    assert len(got) > 1


def test_two_tones_split_mortar_and_stones_and_fuse_for_print():
    for style in ('fieldstone', 'ashlar'):
        parts, _ = build('wall', dict(style=style, two_tone=True), length=64, height=12, arrow_slits=0)
        assert [p['name'].split(' - ')[-1] for p in parts[1:]] == ['pietre', 'pietre scure']
        assert len({p['color'] for p in parts}) == 3
        light, dark = (len(p['_shape'].Solids()) for p in parts[1:])
        assert .12 < dark / (light + dark) < .5
        for i, a in enumerate(parts):
            assert a['_shape'].isValid()
            for b in parts[:i]:
                assert a['_shape'].intersect(b['_shape']).Volume() < 1e-2
    got = build('wall', dict(two_tone=True), length=64, height=12, layout='print')[0]
    assert len(got) == 1 and one(got[0]['_shape'])


def test_inserted_bricks_are_whole_and_chips_fill_real_gaps():
    from forma.cad.castle.relief import Facing
    from shapely.geometry import Polygon
    seen = []
    keep = Facing.cells
    try:
        Facing.cells = lambda self, f: seen.append(keep(self, f)) or seen[-1]
        build('wall', dict(inserts=.25), length=96, height=14)
    finally:
        Facing.cells = keep
    cells, _, holes = max(seen, key=lambda r: len(r[0]))
    bricks, chips = ([c for c in cells if c.kind == k] for k in ('insert', 'chip'))
    assert len(bricks) > 10 and len(chips) > 3
    for b in bricks:
        us, zs = sorted({round(u, 6) for u, _ in b.poly}), sorted({round(z, 6) for _, z in b.poly})
        assert len(b.poly) == 4 and len(us) == len(zs) == 2 and us[1] - us[0] > zs[1] - zs[0]
    shapes = [Polygon(c.poly) for c in cells]
    for i, a in enumerate(shapes):
        assert all(a.intersection(b).area < 1e-6 for b in shapes[:i])
        assert all(a.intersection(Polygon(h)).area < 1e-6 for h in holes)


def test_plaster_covers_what_was_asked():
    def bare(k):
        s = build('wall', dict(plaster=k), length=96, height=16, crenellations=False, arrow_slits=0,
                  options=dict(split_colors=False))[0][0]['_shape']
        flat = sum(f.Area() for f in s.Faces() if f.geomType() == 'PLANE'
                   and any(abs(f.Center().y + y) < 1e-4 for y in (8, 8 - .45 * .8)))      # both coats of plaster
        return 1 - flat / (96 * 96)
    assert bare(1.) < .01
    assert bare(.8) == pytest.approx(.2, abs=.12) and bare(.4) == pytest.approx(.6, abs=.15)


def test_walls_keep_a_printable_core():
    """Even at the deepest joints the mortar between two faces is never thinner than 1.2 mm."""
    parts, _ = build('wall', dict(module=4, course=4, joint_depth=3, plaster=.5, plaster_depth=3), length=48, thickness=2)
    s = parts[0]['_shape']
    core = cq.Solid.makeBox(40, 1.2, 14, cq.Vector(-20, -.6, 1))
    assert core.cut(s).Volume() < .02 * core.Volume() + 40      # only the arrow slits go through
    b = build('wall', dict(joint_depth=3), length=48, arrow_slits=0)[0][0]['_shape']
    ctx_p = .42 * 16                                       # merlon thickness
    mer = cq.Solid.makeBox(4, .5 * ctx_p, 3, cq.Vector(-22, -8 + .25 * ctx_p, 56))
    assert mer.cut(b).Volume() < 1e-3


def test_ruined_tops_keep_connectors_and_whole_merlons():
    flat = dict(length=96, height=14, arrow_slits=0)
    whole = build('wall', dict(style='smooth'), crenellations=False, **flat)[0][0]['_shape']
    ruin = build('wall', dict(style='smooth'), crenellations=False, options=dict(ruin=1.), **flat)[0][0]['_shape']
    assert one(ruin) and ruin.Volume() < .97 * whole.Volume()
    low = cq.Solid.makeBox(200, 40, 48, cq.Vector(-100, -20, 0))          # tenons: 8 courses
    assert whole.intersect(low).cut(ruin).Volume() < 1e-3
    for roof, options in (('none', dict(ruin=.8, sides='E')), ('cone', dict(ruin=.8))):
        parts, notes = build('round_tower', dict(style='smooth'), radius=24, height=18, roof=roof, options=options)
        tower = [p for p in parts if p['name'] == 'Torre tonda'][0]['_shape']
        assert one(tower)
        assert any('ha il tetto' in n for n in notes) == (roof == 'cone')


def test_garden_wall_rock_and_slab_roof():
    parts, notes = ST.build_structure(CastleStructureSettings(structure='garden_wall', length=80))
    s = parts[0]['_shape']
    assert len(parts) == 1 and one(s) and watertight(s)
    assert s.BoundingBox().zmax == pytest.approx(36, abs=.05) and 79.5 < s.BoundingBox().xlen < 80.01
    with pytest.raises(ValueError, match='troppo basso'):
        ST.build_structure(CastleStructureSettings(structure='garden_wall', height=2))
    rock = ST.build_structure(CastleStructureSettings(structure='rock_base', radius=40, height=8))[0][0]['_shape']
    assert one(rock) and watertight(rock)
    top = max((f for f in rock.Faces()), key=lambda f: f.Center().z)
    assert top.normalAt().z == pytest.approx(1) and top.Area() > math.pi * 40 * 40
    # no overhang beyond 45 degrees
    assert all(f.normalAt().z > -.72 for f in rock.Faces() if f.Center().z > .01)
    roof = [p for p in build('square_tower', dict(style='smooth'), roof='pyramid', options=dict(roof_cover='slabs'))[0] if 'Tetto' in p['name']][0]
    assert one(roof['_shape'])


def test_every_window_stays_away_from_the_corners():
    s = [p for p in build('square_tower', dict(style='smooth'), width=56, height=14, windows=4, arrow_slits=0, roof='none', crenellations=False,
                          options=dict(sides='E'))[0] if p['name'] == 'Torre quadrata'][0]['_shape']
    for x in (-1, 1):
        for y in (-1, 1):
            assert s.isInside(cq.Vector(x * 26, y * 26, 60))
    assert all(not s.isInside(cq.Vector(*p, 60)) for p in ((0, 26), (0, -26), (-26, 0)))


def test_single_stone_build_says_what_it_does():
    parts, notes = ST.build_structure(CastleStructureSettings(structure='wall', length=48, height=8, build='bricks', masonry=Masonry(style='fieldstone', plaster=.5)))
    assert parts and all(one(p['_shape']) for p in parts)
    assert any('file regolari' in n for n in notes) and any('intonaco' in n for n in notes)


@pytest.mark.parametrize('sid', ['calcare', 'borgo', 'scrostato', 'presepe', 'secco'])
def test_new_styles_build_a_house_and_an_arch(sid):
    for st in ('square_tower', 'wall_arch'):
        cmd = CastleStructureSettings(structure=st, style=sid, height=14, width=48, length=80, windows=1, arrow_slits=0, crenellations=False)
        parts, notes = generate(cmd)
        assert len(parts) >= 1 and not [n for n in notes if 'in rilievo non' in n]


def test_a_quick_castle_in_the_new_style_stays_within_the_scene():
    cmd = CastleLayoutSettings(preset='quick', style='borgo', quick=dict(perimeter=[(0, 0), (160, 0), (160, 120), (0, 120)], wall_height=12))
    parts, notes = run_command(cmd)
    assert len(parts) <= 140 and any('inserti' in p['name'] for p in parts)
    assert not [n for n in notes if 'in rilievo non' in n]
    assert all(p['_shape'].isValid() for p in parts)
