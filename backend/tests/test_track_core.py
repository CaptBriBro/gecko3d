"""Core of the modular track system: paths, exact builder, joints, supports, store, service."""
import math
import pytest
import cadquery as cq

from forma.domain.track import TrackPath, TrackSettings, TrackSupportSettings, TrackLayoutSettings, TrackLayoutItem
from forma.cad.track import path as P
from forma.cad.track import _cache, run_command, generate, plan_layout, family as get_family
from forma.cad.track.family import TrackFamily, PieceDef, VehicleDef
from forma.cad.track.builder import Body, circle, rounded_rect, Outline, rounded_polygon, place
from forma.cad.track.joints import JointSpec, standard_joints
from forma.cad.track.supports import SupportSpec, support_parts, levels_for, STYLES
from forma.cad.track import store


class MiniFamily(TrackFamily):
    """Minimal coaster-like family used only by these tests."""
    id = 'coaster'
    label = 'Prova'
    height_step = 25.
    deck_width = 24.

    def pieces(self):
        return [
            PieceDef('s', 'Dritto', 'Rettilinei', '', dict(length=120)),
            PieceDef('c90', 'Curva 90', 'Curve', '', dict(turn=90, radius=120)),
            PieceDef('up', 'Salita', 'Salite', '', dict(length=160, rise=25)),
        ]

    def vehicles(self):
        return [VehicleDef('car', 'Carrello', '', 'lead'), VehicleDef('mod', 'Modulo', '', 'module')]

    def joint_spec(self, style):
        return JointSpec('puzzle', 0, 0, 6, 6, 10, 11)

    def support_spec(self, style='auto'):
        return SupportSpec(step=25, cradle_width=24, style='lattice' if style == 'auto' else style)

    def build_piece(self, ctx):
        b = Body('Pezzo', '#c33')
        b.deck_prism('add', ctx.first, rounded_rect(-.01, -12, 22, 12, 0), 0, 6, 'blocco inizio')
        b.deck_prism('add', ctx.last, rounded_rect(-22, -12, .01, 12, 0), 0, 6, 'blocco fine')
        b.sweep('add', ctx.frames, rounded_rect(-6, 0, 6, 8, 2), 'deck')
        standard_joints(b, ctx.first, ctx.last, ctx.joint, ctx.clearance)
        return [b.part()]

    def build_vehicle(self, lead, modules, clearance, options):
        parts = [Body(lead.label).box('add', 0, 0, 8, 30, 20, 10) and None]
        b = Body(lead.label)
        b.box('add', 0, 0, 8, 30, 20, 10)
        out = [b.part()]
        for i, m in enumerate(modules):
            b = Body(f'{m.label} {i + 1}')
            b.box('add', 0, 0, 8, 30, 20, 10)
            out.append(place(b.part(), -36 * (i + 1), 0, 0))
        return out


@pytest.fixture(autouse=True)
def mini_family():
    from forma.cad import shape_cache
    old = _cache.get('coaster')
    _cache['coaster'] = MiniFamily()
    store._CACHE.clear()
    # own cache namespace: the mini family's pieces / supports must never be served to the real coaster
    old_salt = shape_cache.family_salt('coaster')
    shape_cache._family_salts['coaster'] = old_salt + '-mini'
    yield
    shape_cache._family_salts['coaster'] = old_salt
    if old is None:
        _cache.pop('coaster', None)
    else:
        _cache['coaster'] = old
    store._CACHE.clear()


# -- path ---------------------------------------------------------------------
@pytest.mark.parametrize('kw', [dict(length=150), dict(turn=90, radius=120, bank=30), dict(turn=-45, radius=200, rise=50),
                                dict(length=200, offset=40), dict(loop=360, loop_radius=60, offset=30), dict(length=300, twist=360),
                                dict(turn=360, radius=100, rise=75, ease=.15)])
def test_path_ends_level_and_unbanked(kw):
    path = TrackPath(**kw)
    fr = P.frames(path)
    for f in (fr[0], fr[-1]):
        assert abs(f.t[2]) < 1e-4, 'estremità non in piano'
        assert f.u[2] > 1 - 1e-4, 'estremità sopraelevata o capovolta'
    assert fr[0].p == pytest.approx((0, 0, 0), abs=1e-9)
    e = P.end_pose(path)
    assert fr[-1].p == pytest.approx((e.x, e.y, e.z), abs=1e-6)
    assert e.z == pytest.approx(path.rise, abs=1e-9)


def test_path_curve_geometry_and_banking():
    path = TrackPath(turn=90, radius=120, bank=30)
    e = P.end_pose(path)
    assert (e.x, e.y, e.yaw) == pytest.approx((120, 120, 90), abs=1e-6)
    mid = P.frames(path)[len(P.frames(path)) // 2]
    roll = math.degrees(math.asin(-mid.l[2]))
    assert roll == pytest.approx(30, abs=.5)


def test_path_loop_is_inverted_at_top():
    fr = P.frames(TrackPath(loop=360, loop_radius=60, offset=30), 61)
    top = fr[30]
    assert top.p[2] == pytest.approx(120, abs=1)
    assert top.u[2] < -.99


def test_path_validation():
    with pytest.raises(ValueError):
        TrackPath(twist=180)
    with pytest.raises(ValueError):
        TrackPath(loop=180)
    with pytest.raises(ValueError):
        TrackPath(loop=360, turn=90)


def test_ease_curve_monotone_and_level():
    import numpy as np
    for b in (.05, .2, .5):
        s = np.linspace(0, 1, 2001)
        y = P.ease_curve(s, b)
        assert y[0] == pytest.approx(0) and y[-1] == pytest.approx(1)
        assert (np.diff(y) >= -1e-12).all()
        d = np.gradient(y, s)
        assert d[0] == pytest.approx(0, abs=1e-3) and d[-1] == pytest.approx(0, abs=1e-3)


def test_compose_four_quarter_curves_close():
    q = P.end_pose(TrackPath(turn=90, radius=120))
    pose = P.EndPose(0, 0, 0, 0)
    for _ in range(4):
        pose = P.compose(pose, q)
    assert (pose.x, pose.y, pose.yaw) == pytest.approx((0, 0, 0), abs=1e-6)


# -- builder ------------------------------------------------------------------
def test_exact_profiles_have_true_arcs():
    b = Body('x')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-10, -5, 10, 5, 2), 4)
    s = b.shape()
    kinds = {f.geomType() for f in s.Faces()}
    assert 'CYLINDER' in kinds
    assert s.Volume() == pytest.approx((20 * 10 - (4 - math.pi) * 4) * 4, rel=1e-9)
    poly = rounded_polygon([(0, 0), (30, 0), (15, 20)], 2)
    b2 = Body('t')
    b2.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), poly, 3)
    assert b2.shape().isValid()


def test_tube_follows_path_with_exact_radius():
    fr = P.frames(TrackPath(turn=90, radius=120, bank=30))
    b = Body('r')
    b.tube('add', fr, 2.5, 12, 20)
    s = b.shape()
    length = sum(math.dist(a.at(12, 20), c.at(12, 20)) for a, c in zip(fr, fr[1:]))
    assert s.Volume() == pytest.approx(math.pi * 2.5 ** 2 * length, rel=2e-3)


def test_body_reports_failing_element():
    b = Body('Pezzo')
    b.box('add', 0, 0, 0, 10, 10, 10, 'base')
    b.box('add', 50, 0, 0, 10, 10, 10, 'isola')
    with pytest.raises(ValueError, match='solidi separati'):
        b.shape()


# -- joints -------------------------------------------------------------------
@pytest.mark.parametrize('style', ['puzzle', 'dovetail', 'peg'])
def test_joints_mate_without_interference(style):
    spec = JointSpec(style, 0, 0, 6, 6, 11, 12, pegs=((-6, 3), (6, 3)))
    fr = P.frames(TrackPath(length=100))

    def piece():
        b = Body('p')
        b.deck_prism('add', fr[0], rounded_rect(0, -14, 100, 14, 0), 0, 8, 'piano')
        standard_joints(b, fr[0], fr[-1], spec, .25)
        return b.shape()

    a = piece()
    nxt = piece().translate(cq.Vector(100, 0, 0))
    assert a.intersect(nxt).Volume() < 1e-3
    # the male of A really enters B's start
    male_tip = a.BoundingBox().xmax
    assert male_tip > 100 + 5


# -- supports -----------------------------------------------------------------
@pytest.mark.parametrize('style', STYLES)
def test_support_heights_and_stacking(style):
    spec = SupportSpec(step=25, cradle_width=24, style=style)
    for levels in (1, 3):
        parts = support_parts(spec, levels)
        assert len(parts) == levels + 1
        head = parts[-1]
        top_floor = head['position'][2] + spec.head_height
        assert top_floor == pytest.approx(levels * 25)
        for p in parts:
            assert p['_shape'].isValid() and len(p['_shape'].Solids()) == 1
        # modules stack without interfering (tenon inside socket)
        for low, high in zip(parts, parts[1:]):
            sl = low['_shape'].translate(cq.Vector(*low['position']))
            sh = high['_shape'].translate(cq.Vector(*high['position']))
            assert sl.intersect(sh).Volume() < 1e-3


def test_levels_for_grid():
    assert levels_for(75, 25) == 3
    with pytest.raises(ValueError):
        levels_for(70, 25)


# -- generation, store, service ----------------------------------------------
def test_piece_with_supports_and_elevation():
    parts, notes = run_command(TrackSettings(family='coaster', piece='up', elevation=50))
    roles = [p['mechanical_role'] for p in parts]
    assert roles.count('support_head') == 2
    heads = [p for p in parts if p['mechanical_role'] == 'support_head']
    assert sorted(round(h['position'][2] + 12.5) for h in heads) == [50, 75]


def test_off_grid_elevation_rejected():
    with pytest.raises(ValueError, match='multipla'):
        run_command(TrackSettings(family='coaster', piece='s', elevation=30))


def test_generate_attaches_recipe_and_store_regenerates():
    from forma.cad.geometry import solid
    parts, _ = generate(TrackSettings(family='coaster', piece='c90'))
    assert all('_shape' not in p for p in parts)
    p = parts[0]
    assert p['type'] == 'track_part' and p['track_recipe']['index'] == 0
    v1 = solid(p, {}, {}).Volume()
    store._CACHE.clear()
    v2 = solid(p, {}, {}).Volume()
    assert v1 == pytest.approx(v2)


def test_layout_closed_oval_plan():
    items = [TrackLayoutItem(piece='c90')] * 4
    plan = plan_layout(get_family('coaster'), items)
    assert plan['closed']
    parts, notes = run_command(TrackLayoutSettings(family='coaster', items=items, vehicle=True))
    assert any('chiuso' in n for n in notes)
    assert sum(1 for p in parts if p.get('track_piece') == 'c90') == 4


def test_mechanical_service_and_replace_group():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build
    svc = MechanicalService()
    r = svc.execute(Project(), TrackSettings(family='coaster', piece='s', elevation=25))
    assert r.objects and all(o['type'] == 'track_part' for o in r.objects)
    assert build(r.objects)['errors'] == []
    group = r.objects[0]['mechanical_group']
    project = Project().model_copy(update={'cad_objects': r.objects})
    r2 = svc.execute(project, TrackSettings(family='coaster', piece='c90', replace_group=group))
    assert {o['mechanical_recipe']['piece'] for o in r2.objects} == {'c90'}


def test_print_layout_rests_on_bed():
    parts, _ = run_command(TrackSupportSettings(family='coaster', levels=2, layout='print'))
    for p in parts:
        bb = p['_shape'].BoundingBox()
        assert bb.zmin + p['position'][2] == pytest.approx(0, abs=1e-6)


def test_rounded_polygon_fillets_take_short_arc():
    poly = rounded_polygon([(0, 0), (10, 0), (10, 10), (0, 10)], [1] * 4)
    b = Body('q')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), poly, 1)
    s = b.shape()
    assert s.Volume() == pytest.approx(100 - (4 - math.pi), rel=1e-9)
    arcs = [e for e in poly.data if e[0] == 'arc']
    assert all(math.dist(m, (0.293, 0.293)) < .01 for _, a, m, z in arcs if max(a) <= 1 and max(z) <= 1)


def test_pieces_larger_than_the_print_bed_are_reported():
    """Parts that do not fit a 256 mm bed get an explicit note (not silently 'printable')."""
    from forma.cad.track import print_footprint, PRINT_BED
    _cache.pop('train', None)
    parts, notes = run_command(dict(kind='modular_track', family='train', piece='ramp_up_3', supports=False))
    a, b, h, fit = print_footprint(parts[0]['_shape'])
    assert a == pytest.approx(497, abs=2) and b == pytest.approx(42, abs=2)   # long and narrow
    assert PRINT_BED < fit < a                                                  # diagonal still too long
    bed = [n for n in notes if n.startswith('Stampa:')]
    assert len(bed) == 1 and 'Salita 3 livelli' in bed[0] and f'{a:.0f}×' in bed[0]
    small, notes = run_command(dict(kind='modular_track', family='train', piece='straight_160', supports=False))
    assert not [n for n in notes if n.startswith('Stampa:')]
    # a 45° curve fits once rotated on the bed
    assert print_footprint(run_command(dict(kind='modular_track', family='train', piece='curve_r2_45',
                                            supports=False))[0][0]['_shape'])[3] <= PRINT_BED


def test_absurd_path_overrides_get_clear_italian_errors():
    """Path overrides are checked against the family's own limits (steepest grade, bank, bank
    transition, radius vs deck width) with messages that say what to change."""
    from forma.cad.track import family, check_path_override, run_command
    for fid in ('coaster', 'train', 'car', 'waterslide', 'aquatic'):
        fam = family(fid)
        for p in fam.pieces():
            if p.path:
                check_path_override(fam, p, TrackPath.model_validate(p.path))   # own catalogue passes
    with pytest.raises(ValueError, match='pendenza massima .* oltre il limite'):
        run_command(dict(kind='modular_track', family='waterslide', piece='drop_1', supports=False,
                         path=dict(length=40, rise=-300)))
    car = family('car')
    with pytest.raises(ValueError, match='raggio 40 mm troppo stretto.*almeno 55 mm'):
        check_path_override(car, car.piece('banked_90'), TrackPath(turn=90, radius=40, bank=30))
    with pytest.raises(ValueError, match='sopraelevazione di 80° oltre il massimo'):
        check_path_override(car, car.piece('banked_90'), TrackPath(turn=90, radius=180, bank=80))
    with pytest.raises(ValueError, match='troppo poco spazio.*ease'):
        check_path_override(car, car.piece('banked_90'), TrackPath(turn=90, radius=180, bank=15, ease=.05))
    check_path_override(car, car.piece('banked_90'), TrackPath(turn=90, radius=180, bank=30))
