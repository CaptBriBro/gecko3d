"""Castle decor + hamster-habitat pieces: catalogue, exact single solids, functional seats, tunnel joints, service path."""
import math
import pytest
import cadquery as cq

from forma.domain.castle import CastleStructureSettings
from forma.cad.castle import run_command, catalog
from forma.cad.castle.decor import DECOR, GROUPS, build_decor

IDS = [d['id'] for d in DECOR]


def build(sid, **kw):
    return build_decor(CastleStructureSettings(structure=sid, **kw))


def ports(parts, kind):
    return [(p, q) for p in parts for q in p['decor_ports'] if q['kind'] == kind]


def probe(center, axis, d, depth, inset=.05):
    c = cq.Vector(*center)
    a = cq.Vector(*axis).normalized()
    return cq.Solid.makeCylinder(d / 2, depth - 2 * inset, c + a * inset, a)


def overlap(a, b):
    i = a.intersect(b)
    return i.Volume() if i.Solids() else 0.


def test_catalogue():
    assert len(DECOR) >= 25
    assert len(set(IDS)) == len(IDS)
    assert all(i.startswith(('decor_', 'habitat_')) for i in IDS)
    assert all(d['group'] in GROUPS and d['label'] and d['description'] for d in DECOR)
    for need in ('decor_cone_roof', 'decor_lantern', 'decor_pipe_clamp', 'decor_dripper_cap', 'decor_planter_niche',
                 'decor_banner_rod', 'decor_lattice_window', 'habitat_tunnel_square', 'habitat_tube_port'):
        assert need in IDS
    ui = [d['id'] for d in catalog()['structures']]
    assert set(IDS) <= set(ui)


@pytest.mark.parametrize('sid', IDS)
def test_every_piece_builds_single_valid_solids(sid):
    parts, notes = build(sid)
    assert parts
    for p in parts:
        s = p['_shape']
        assert s.isValid() and len(s.Solids()) == 1 and s.Volume() > 1, p['name']
        assert isinstance(p['decor_ports'], list)
    assert isinstance(notes, list)


@pytest.mark.parametrize('module', ['straight', 'corner', 't', 'cross', 'ramp', 'end', 'coupler'])
def test_tunnel_modules_build(module):
    parts, notes = build('habitat_tunnel_square', options={'module': module})
    assert all(p['_shape'].isValid() and len(p['_shape'].Solids()) == 1 for p in parts)
    assert any('40 × 40' in n for n in notes)


@pytest.mark.parametrize('sid', ['decor_lantern', 'decor_torch_sconce'])
def test_led_seats_have_declared_diameter(sid):
    cl = .2
    parts, _ = build(sid)
    (p, q), = ports(parts, 'led')
    assert q['diameter'] == pytest.approx(5 + 2 * cl)
    s = p['_shape']
    assert overlap(s, probe(q['center'], q['axis'], q['diameter'] - .02, q['depth'])) < 1e-6
    assert overlap(s, probe(q['center'], q['axis'], q['diameter'] + .4, q['depth'])) > 1e-3
    # wire channel reaches the wall face
    (_, w), = ports(parts, 'wire')
    assert overlap(s, probe(w['center'], (0, -1, 0), w['diameter'] - .05, 2.5)) < 1e-6


def test_led_diameter_follows_services():
    parts, _ = build('decor_lantern', services={'led_diameter': 3})
    (_, q), = ports(parts, 'led')
    assert q['diameter'] == pytest.approx(3.4)


def test_tube_port_socket_and_passage():
    parts, notes = build('habitat_tube_port', options={'tube_diameter': 55, 'tube_wall': 2})
    (p, q), = ports(parts, 'tube_socket')
    assert q['diameter'] == pytest.approx(55 + .4) and q['passage'] == pytest.approx(51)
    s = p['_shape']
    assert overlap(s, probe(q['center'], q['axis'], q['diameter'] - .02, q['depth'])) < 1e-6
    assert overlap(s, probe(q['center'], q['axis'], q['diameter'] + .4, q['depth'])) > 1e-3
    # passage behind the shoulder equals the tube inner diameter
    y = q['center'][1] + q['depth']
    assert overlap(s, probe((0, y, 0), (0, 1, 0), 51 - .02, 10)) < 1e-6
    assert overlap(s, probe((0, y, 0), (0, 1, 0), 51.5, 10)) > 1e-3
    (c, cq_), = ports(parts, 'tube_collar')
    assert cq_['diameter'] == pytest.approx(55.4)
    assert not any(n.startswith('⚠') for n in notes)


def test_small_tube_warns():
    _, notes = build('habitat_tube_port', options={'tube_diameter': 40})
    assert any(n.startswith('⚠') and '50 mm' in n for n in notes)


def _straight(L=100):
    parts, _ = build('habitat_tunnel_square', length=L, options={'module': 'straight'})
    return parts[0]


def test_tunnel_inner_section_is_40_and_joints_mate():
    L = 100
    p = _straight(L)
    s = p['_shape']
    # inner 40 x 40 (rounded r 2.5 edges): a 39.9 box minus the corner rounds fits, 40.6 does not
    inner = cq.Solid.makeBox(L - 20, 39.9, 34.9, cq.Vector(10, -19.95, 2.5))
    assert overlap(s, inner) < 1e-6
    assert overlap(s, cq.Solid.makeBox(L - 20, 40.6, 20, cq.Vector(10, -20.3, 10))) > 1
    assert overlap(s, cq.Solid.makeBox(L - 20, 20, 40.6, cq.Vector(10, -10, -.3))) > 1
    # male end of module 1 inside female end of module 2: ~zero interference
    s2 = s.translate(cq.Vector(L, 0, 0))
    assert overlap(s, s2) < 1e-3
    # and the joint is real: shifted 0.5 mm closer they collide
    assert overlap(s, s.translate(cq.Vector(L - .5, 0, 0))) > .5
    # continuous passage through the joint
    through = cq.Solid.makeBox(40, 39.9, 34.9, cq.Vector(L - 20, -19.95, 2.5))
    assert overlap(s.fuse(s2), through) < 1e-6
    fem = [q for q in p['decor_ports'] if q['kind'] == 'tunnel_female'][0]
    assert fem['inner'] == 40


def test_tunnel_corner_feeds_straight():
    parts, _ = build('habitat_tunnel_square', length=100, options={'module': 'corner'})
    c = parts[0]
    male = [q for q in c['decor_ports'] if q['kind'] == 'tunnel_male'][0]
    s = _straight()['_shape'].rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 90).translate(cq.Vector(*male['center']))
    assert overlap(c['_shape'], s) < 1e-3


def test_chamber_port_accepts_tunnel():
    parts, _ = build('habitat_chamber_floor', options={'ports': 'right'})
    shell = parts[0]
    q = [q for q in shell['decor_ports'] if q['kind'] == 'tunnel_female'][0]
    # a straight tunnel whose male end sits in the chamber socket (rotated 180 deg)
    s = _straight()['_shape'].rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 180)
    s = s.translate(cq.Vector(q['center'][0] + 100, 0, q['center'][2]))
    assert overlap(shell['_shape'], s) < 1e-3
    assert overlap(parts[1]['_shape'], shell['_shape']) < 1e-3     # tray rests on the ledges


def test_animal_safety_rules():
    with pytest.raises(ValueError, match='intrappolare'):
        build('decor_portcullis', options={'gap': 8})
    with pytest.raises(ValueError, match='intrappolare'):
        build('decor_balcony', options={'baluster_gap': 9})
    build('decor_portcullis', options={'gap': 8, 'animal_safe': False})
    _, notes = build('habitat_wheel_mount', options={'wheel_diameter': 160})
    assert any(n.startswith('⚠') for n in notes)
    _, notes = build('habitat_tunnel_square', options={'inner': 35})
    assert any(n.startswith('⚠') for n in notes)
    _, notes = build('habitat_tube_collar')
    assert any('non una certificazione' in n for n in notes)


def test_irrigation_shares_services_convention():
    parts, notes = build('decor_planter_niche')
    pegs = [q for q in parts[0]['decor_ports'] if q['kind'] == 'peg']
    assert len(pegs) >= 2
    xs = sorted(q['center'][0] for q in pegs)
    assert all(b - a == pytest.approx(40) for a, b in zip(xs, xs[1:]))
    clamp, _ = build('decor_pipe_clamp')
    (p, q), = ports(clamp, 'peg')
    assert q['diameter'] <= pegs[0]['diameter'] - .1          # clamp peg fits the niche hole
    (_, t), = ports(clamp, 'drip_tube')
    assert t['tube'] == 6 and t['diameter'] == pytest.approx(6.4)
    with pytest.raises(ValueError):
        build('decor_pipe_clamp', options={'tube_diameter': 12})


def test_waterfall_tube_from_services():
    parts, _ = build('decor_rock_waterfall', services={'tube_diameter': 8})
    (p, q), = ports(parts, 'tube_inlet')
    assert q['diameter'] == pytest.approx(8.4)
    assert overlap(p['_shape'], probe(q['center'], q['axis'], q['diameter'] - .05, q['depth'])) < 1e-6


def test_print_layout_rests_on_bed_and_is_deterministic():
    from forma.cad.geometry import transform
    for sid in ('decor_lantern', 'decor_shield', 'decor_double_door'):
        parts, _ = build(sid, layout='print')
        for p in parts:
            assert transform(p['_shape'], p).BoundingBox().zmin == pytest.approx(0, abs=1e-6)
    # print orientation is a pose (roll), not a rotated B-rep: the shape keeps its assembly frame
    door = build('decor_double_door', layout='print')[0]
    flat = build('decor_double_door')[0]
    assert any(abs(p['rotation'][0]) > 1 for p in door)
    for a, b in zip(door, flat):
        assert a['_shape'].BoundingBox().zmax == pytest.approx(b['_shape'].BoundingBox().zmax)
    v1 = [p['_shape'].Volume() for p in build('decor_shield')[0]]
    v2 = [p['_shape'].Volume() for p in build('decor_shield')[0]]
    assert v1 == pytest.approx(v2)


def test_unknown_piece_and_bad_option():
    with pytest.raises(ValueError):
        run_command(dict(kind='castle_structure', structure='decor_nope'))
    with pytest.raises(ValueError, match='non valida'):
        build('decor_banner', options={'end': 'zigzag'})


def test_mechanical_service_path():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    from forma.cad.geometry import build as mesh
    r = MechanicalService().execute(Project(), CastleStructureSettings(structure='decor_lantern'))
    assert r.objects and all(o['type'] == 'track_part' for o in r.objects)
    out = mesh(r.objects)
    assert out['errors'] == [] and len(out['meshes']) == len(r.objects)


# --- regression: banner hooks scale with the rod (was «Curva troppo stretta» for width > ~34 or rod Ø 5) ---
@pytest.mark.parametrize('rod', [0, 2, 3, 5, 8])
@pytest.mark.parametrize('width', [20, 34, 40, 60, 90, 120])
def test_banner_hooks_scale_with_width_and_rod(width, rod):
    parts, _ = build('decor_banner', width=width, length=max(72, width * 2.5),
                     options={'rod_diameter': rod, 'emblem': 'none'})
    assert len(parts) == 4 and all(len(p['_shape'].Solids()) == 1 for p in parts)
    cloth, rodp, *hooks = parts
    for h in hooks:                     # rod rests in the hook eyes and the hooks clear the sleeve
        (_, q), = ports([h], 'rod_seat')
        assert q['diameter'] > q['rod']
        assert overlap(h['_shape'], rodp['_shape']) < 1e-3
        assert overlap(h['_shape'], cloth['_shape']) < 1e-3


@pytest.mark.parametrize('rd', [1.6, 2, 3, 5, 8, 12])
def test_banner_rod_any_diameter(rd):
    parts, _ = build('decor_banner_rod', length=120, options={'rod_diameter': rd})
    rodp, *hooks = parts
    assert len(hooks) == 2 and all(len(p['_shape'].Solids()) == 1 for p in parts)
    assert all(overlap(h['_shape'], rodp['_shape']) < 1e-3 for h in hooks)


def test_banner_rod_rejects_impossible_sizes():
    with pytest.raises(ValueError, match='troppo corta'):
        build('decor_banner_rod', length=16, options={'rod_diameter': 8})
    with pytest.raises(ValueError, match='troppo piccola'):
        build('decor_banner_rod', options={'rod_diameter': 8, 'offset': 7})


def test_large_habitat_banner():
    parts, _ = build('decor_banner', width=60, length=200)
    assert len(parts) == 4 and all(p['_shape'].isValid() for p in parts)


def test_banner_relief_grows_with_width():
    from forma.cad.castle.decor import relief_depth
    ws = [20, 26, 40, 60, 80, 120, 200]
    ds = [relief_depth(w) for w in ws]
    assert all(b >= a for a, b in zip(ds, ds[1:])) and ds[0] < ds[3]
    assert min(ds) >= .6 and max(ds) <= 1.6
    rel = [build('decor_banner', width=w, length=max(72, w * 2.5), options={'emblem': 'cross', 'hooks': False, 'rod': False})[0][0]['decor_relief']
           for w in (26, 60)]
    assert rel[1] > rel[0] and rel[1] >= 1.2         # 60 x 200 habitat banner: clearly readable relief


def test_banner_emblem_inlay_part():
    parts, notes = build('decor_banner', width=60, length=200, options={'emblem_part': True})
    assert len(parts) == 5 and all(len(p['_shape'].Solids()) == 1 for p in parts)
    cloth, inlay = parts[0], parts[-1]
    assert inlay['mechanical_role'] == 'banner_emblem'
    (_, q), = ports([inlay], 'emblem_recess')
    assert q['depth'] > 0 and q['relief'] >= 1.2
    assert overlap(inlay['_shape'], cloth['_shape']) < 1e-3          # sits in its recess with clearance
    assert any('incollato' in n for n in notes)
    # inlay is thicker than the bare relief by the recess depth, i.e. it is really let into the cloth
    plain = build('decor_banner', width=60, length=200, options={'hooks': False, 'rod': False})[0][0]
    assert plain['_shape'].Volume() > cloth['_shape'].Volume()
