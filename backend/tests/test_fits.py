"""Shared printing fits (domain/fits.py): legacy compatibility, per-connector effect, propagation, coupon."""
from dataclasses import replace

import cadquery as cq
import pytest

from forma.domain.fits import FIT_KINDS, Fits, FitTable, PRESETS, resolve
from forma.domain.track import TrackLayoutSettings, TrackLayoutItem
from forma.domain.castle import CastleLayoutSettings, CastleStructureSettings, CastlePlacement
from forma.domain.fit_coupon import FitCouponSettings
from forma.cad.track import run_command as track_run
from forma.cad.castle import run_command as castle_run
from forma.cad.track.builder import Body, rounded_rect
from forma.cad.track.path import Frame
from forma.cad.track.joints import add_joint, joint_clearance
from forma.cad.track import family


def _vol(parts):
    return sum(p['_shape'].Volume() for p in parts)


# ---------------------------------------------------------------------------
# model
# ---------------------------------------------------------------------------
def test_presets_material_nozzle_and_overrides():
    assert Fits().resolved() == {**PRESETS['normale']}
    r = Fits(preset='normale', material='PETG', nozzle=.6).resolved()
    assert r['sliding'] == pytest.approx(.35) and r['press'] == pytest.approx(.2) and r['gasket'] == 25
    assert Fits(preset='stretto', material='TPU').value('press') == pytest.approx(0.)
    f = Fits(sliding=.4)
    assert f.value('sliding') == .4 and f.value('press') == pytest.approx(.1)
    for k in FIT_KINDS:                                      # every value stays inside its range
        assert 0 - .1 <= Fits(preset='largo', material='TPU', nozzle=1.2).value(k) <= 1.2


def test_legacy_table_returns_the_old_numbers():
    t = resolve(None, .25)
    assert t.spec() is None and t.explicit('press') is None
    assert t.get('sliding') == .25 and t.get('press', legacy=.07) == .07 and t.gasket(legacy=30) == 30
    e = resolve(Fits(preset='largo'), .25)
    assert e.get('sliding', legacy=.01) == pytest.approx(.35) and e.diametral('press') == pytest.approx(.36)
    assert resolve(e.spec(), 9.).get('loose') == pytest.approx(.45)      # resolved dict round-trips
    assert isinstance(resolve(e, 0.), FitTable)


# ---------------------------------------------------------------------------
# legacy commands (no ``fits``) -> geometry identical to the code before fits existed
# ---------------------------------------------------------------------------
# volumes measured on the pre-fits sources (same commands, no ``fits`` key); coaster is left out: its family
# is owned by another work stream and changes independently of the fits
LEGACY = {"piece:train": 116920.561, "piece:car": 92945.008, "piece:waterslide": 56559.219, "piece:aquatic": 1845199.039,
          "veh:train": 158840.834, "veh:car": 35752.603, "veh:waterslide": 24174.434,
          "sup:train": 27280.702, "brick_pins": 587.38, "brick_studs": 610.574, "wall": 37389.22,
          "decor_lantern": 2836.52, "tunnel": 49870.508, "moat": 113894.989}


TRACK_CASES = {
    'piece:train': dict(kind='modular_track', family='train', piece='straight_240', supports=False),
    'piece:car': dict(kind='modular_track', family='car', piece='straight_m', supports=False),
    'piece:waterslide': dict(kind='modular_track', family='waterslide', piece='straight_m', supports=False),
    'piece:aquatic': dict(kind='modular_track', family='aquatic', piece='straight_500', supports=False),
    'veh:train': dict(kind='track_vehicle', family='train', modules=1),
    'veh:car': dict(kind='track_vehicle', family='car', modules=1),
    'veh:waterslide': dict(kind='track_vehicle', family='waterslide', modules=1),
    'sup:train': dict(kind='track_support', family='train', levels=2),
}
CASTLE_CASES = {
    'brick_pins': dict(kind='castle_brick', shape='ashlar', interlock='pins'),
    'brick_studs': dict(kind='castle_brick', shape='ashlar', interlock='studs'),
    'wall': dict(kind='castle_structure', structure='wall', length=64, height=8),
    'decor_lantern': dict(kind='castle_structure', structure='decor_lantern'),
    'tunnel': dict(kind='castle_structure', structure='habitat_tunnel_square'),
    'moat': dict(kind='castle_structure', structure='moat_straight'),
}


@pytest.mark.parametrize('key', list(TRACK_CASES) + list(CASTLE_CASES))
def test_legacy_command_keeps_the_old_geometry(key):
    cmd = TRACK_CASES.get(key) or CASTLE_CASES[key]
    run = track_run if key in TRACK_CASES else castle_run
    parts, _ = run(cmd)
    assert _vol(parts) == pytest.approx(LEGACY[key], abs=1e-2)
    parts2, _ = run({**cmd, 'fits': None})                  # explicit null = legacy too
    assert _vol(parts2) == pytest.approx(LEGACY[key], abs=1e-2)


# ---------------------------------------------------------------------------
# a fit moves the mating surface by exactly its value
# ---------------------------------------------------------------------------
def _frame(t):
    return Frame((0., 0., 0.), t, (0., 0., 1.), (-t[1], t[0], 0.), 0.)


def _bar():
    b = Body('Barra', '#888888', 'test')
    b.prism('add', (0, 0, 0), (0, 0, 1), (1, 0, 0), rounded_rect(-25, 0, 25, 30, 1.), 10., 'Base')
    return b


def _socket_box(cut):
    """Bounding box of the material removed from a bar by ``cut(body)``."""
    b = _bar()
    cut(b)
    return _bar().part()['_shape'].cut(b.part()['_shape']).BoundingBox()


@pytest.mark.parametrize('fid', ['train', 'car', 'waterslide'])
def test_sliding_fit_widens_the_track_joint_socket_by_exactly_its_change(fid):
    spec = replace(family(fid).joint_spec('auto'), u=0., v0=0.)
    assert spec.style != 'peg'

    def socket(s):
        f = resolve(Fits(sliding=s), .25)
        assert joint_clearance(spec, 99., f) == s
        return _socket_box(lambda b: add_joint(b, _frame((0., 1., 0.)), spec, 'female', 1, 99., 'F', f))
    a, b = socket(.2), socket(.35)
    assert b.xlen - a.xlen == pytest.approx(2 * .15, abs=1e-6)      # per side
    assert b.ylen - a.ylen == pytest.approx(.15, abs=1e-6)          # at the tip


def test_peg_joints_use_the_press_fit():
    spec = replace(family('train').joint_spec('auto'), style='peg', pegs=((0., 3.),))
    assert joint_clearance(spec, .25, resolve(Fits(press=.07, sliding=.4), .25)) == .07
    assert joint_clearance(spec, .25, None) == .25


def test_sliding_fit_deepens_the_castle_dovetail_receiver_by_exactly_its_change():
    from forma.cad.castle.structures import Ctx

    def socket(s):
        ctx = Ctx(CastleStructureSettings(structure='wall', thickness=2, height=8, fits=Fits(sliding=s)))
        assert ctx.c == s
        return _socket_box(lambda b: ctx.receiver(b, (0., 0.), (0., -1.), 8., label='R'))
    a, b = socket(.2), socket(.35)
    assert b.ylen - a.ylen == pytest.approx(.15, abs=1e-6)
    assert b.xlen > a.xlen


def test_legacy_castle_ctx_uses_the_single_clearance():
    from forma.cad.castle.structures import Ctx
    ctx = Ctx(CastleStructureSettings(structure='wall', clearance=.3))
    assert ctx.c == .3 and ctx.fit('loose') == .3 and ctx.fits.spec() is None


def test_press_and_loose_fits_grow_pin_and_axle_bores():
    from forma.cad.castle import bricks as B
    from forma.domain.castle import CastleBrickSettings
    g1 = B.Grid(CastleBrickSettings(fits=Fits(press=.05)))
    g2 = B.Grid(CastleBrickSettings(fits=Fits(press=.25)))
    assert g2.pin_d - g1.pin_d == pytest.approx(.4)
    # brick pin holes: more press clearance = less material
    lo = castle_run(dict(CASTLE_CASES['brick_pins'], fits=Fits(press=0.).model_dump()))[0]
    hi = castle_run(dict(CASTLE_CASES['brick_pins'], fits=Fits(press=.3).model_dump()))[0]
    assert _vol(hi) < _vol(lo)
    # car wheels/axles: looser rotating fit = bigger axle bores
    from forma.cad.track.families import car_vehicles as CV
    assert CV.wheel_parts.__defaults__ is not None
    tight = track_run(dict(TRACK_CASES['veh:car'], fits=Fits(loose=.1, press=0.).model_dump()))[0]
    loose = track_run(dict(TRACK_CASES['veh:car'], fits=Fits(loose=.6, press=.3).model_dump()))[0]
    assert _vol(loose) < _vol(tight)


# ---------------------------------------------------------------------------
# propagation through layouts
# ---------------------------------------------------------------------------
def test_track_layout_passes_fits_to_every_piece(monkeypatch):
    from forma.cad import track as T
    seen = []
    orig = T._piece_spec

    def spy(*a, **k):
        spec = orig(*a, **k)
        seen.append(spec.get('fits'))
        return spec
    monkeypatch.setattr(T, '_piece_spec', spy)
    F = Fits(preset='largo', sliding=.41)
    s = TrackLayoutSettings(family='train', items=[TrackLayoutItem(piece='straight_240'), TrackLayoutItem(piece='straight_240')],
                            supports=False, vehicle=False, fits=F)
    T.run_command(s)
    assert seen and all(f is not None and f['sliding'] == pytest.approx(.41) for f in seen)
    seen.clear()
    T.run_command(s.model_copy(update={'fits': None}))
    assert seen and all(f is None for f in seen)                  # legacy: no key -> old cache keys


def test_castle_layout_passes_fits_to_structures_without_their_own(monkeypatch):
    from forma.cad.castle import layouts as LY
    seen = []
    orig = LY._key

    def spy(st):
        seen.append((st.structure, st.fits))
        return orig(st)
    monkeypatch.setattr(LY, '_key', spy)
    F = Fits(preset='stretto')
    own = Fits(preset='largo')
    items = [CastlePlacement(structure=CastleStructureSettings(structure='wall', length=48, height=6), x=0, y=0, rotation=0),
             CastlePlacement(structure=CastleStructureSettings(structure='wall', length=40, height=6, fits=own), x=0, y=60, rotation=0)]
    ls = CastleLayoutSettings(preset='custom', items=items, fits=F)
    try:
        LY.build_layout(ls)
    except Exception:
        pass   # only the propagation is under test here
    got = [f for sid, f in seen if sid == 'wall']
    assert F in got and own in got


# ---------------------------------------------------------------------------
# calibration coupon
# ---------------------------------------------------------------------------
@pytest.mark.parametrize('kit,fam', [('general', 'train'), ('castle', 'train'), ('track', 'train'), ('track', 'car')])
def test_coupon_builds_and_fits_a_180_bed(kit, fam):
    parts, notes = track_run(FitCouponSettings(kit=kit, family=fam))
    assert parts and notes[0].startswith('Provino tolleranze')
    bb = cq.Compound.makeCompound([p['_shape'].translate(cq.Vector(*p.get('position', (0, 0, 0))[:3])) for p in parts]).BoundingBox()
    assert bb.xlen <= 180 and bb.ylen <= 180
    assert all(p['_shape'].isValid() for p in parts)
    # 5 cells per row, centred on the preset value
    assert any('0.15, 0.20, 0.25, 0.30, 0.35' in n for n in notes) or kit == 'castle'
