"""Interiors of hollow towers really assemble: floors rest on ledges and fit through the open
bottom (bayonet), hatch lids sit in their hatch, cable routes are open end to end; plus the
print-volume warning and the error safety net (independent review, dec 2026)."""
import math

import cadquery as cq
import pytest

from forma.cad import castle
from forma.cad.castle import structures as ST
from forma.domain.castle import CastleStructureSettings, CastleServices


def _world(p):
    s = p['_shape']
    rx, ry, rz = p.get('rotation', [0, 0, 0])
    s = s.rotate((0, 0, 0), (1, 0, 0), math.degrees(rx)).rotate((0, 0, 0), (0, 1, 0), math.degrees(ry))
    return s.rotate((0, 0, 0), (0, 0, 1), math.degrees(rz)).translate(cq.Vector(*p['position']))


def _tower(**sv):
    s = CastleStructureSettings(structure='round_tower', radius=40, height=24, roof='none',
                                masonry=dict(style='smooth'), services=CastleServices(interior=True, **sv))
    parts, notes = ST.build_structure(s)
    return parts, notes


def _inside(shapes, pts):
    return [q for q in pts if any(s.isInside(cq.Vector(*q), 1e-4) for s in shapes)]


@pytest.fixture(scope='module')
def tower_floors():
    return _tower(floors=2, cable_shaft=True, raceway=True)


def test_hatch_lid_sits_in_its_hatch_and_nothing_overlaps(tower_floors):
    parts, _ = tower_floors
    w = [(p['name'], _world(p)) for p in parts]
    for i, (a, sa) in enumerate(w):
        for b, sb in w[i + 1:]:
            assert sa.intersect(sb).Volume() < 1e-2, (a, b)
    lids = [p for p in parts if p['name'] == 'Solaio botola']
    assert len(lids) == 2 and all(abs(p['position'][0]) > 5 for p in lids)   # at the hatch, not at the centre


def test_floors_rest_on_bayonet_tabs_and_pass_them_from_below(tower_floors):
    parts, notes = tower_floors
    tower = _world(next(p for p in parts if p['name'] == 'Torre tonda'))
    floors = [p for p in parts if p['name'] == 'Solaio']
    assert len(floors) == 2 and any('baionetta' in n for n in notes)
    for p in floors:
        z, yaw = p['position'][2], math.degrees(p['rotation'][2])

        def at(a, zz, p=p):
            return p['_shape'].rotate((0, 0, 0), (0, 0, 1), a).translate(cq.Vector(p['position'][0], p['position'][1], zz))
        assert at(yaw, z).intersect(tower).Volume() < 1e-2
        assert at(yaw, z - .4).intersect(tower).Volume() > 5          # really carried by the tabs
        ins = yaw + 60                                                    # notches on the tabs
        assert max(at(ins, zz).intersect(tower).Volume() for zz in [z - 7 + .5 * k for k in range(15)]) < 1e-2


def test_cable_routes_are_open_end_to_end(tower_floors):
    parts, notes = tower_floors
    shapes = [_world(p) for p in parts]
    assert any('passaggio cavi' in n for n in notes)
    # vertical: shaft axis (tower centre, no roof hatch) through both floors up to the walkway
    assert not _inside(shapes, [(0, 0, z) for z in range(1, 120)])
    # horizontal: from the service port on the wall face into the hollow interior
    assert not _inside(shapes, [(40.5 - k * .5, 0, 24) for k in range(40)])


def test_spiral_stair_screws_through_the_floors():
    parts, notes = _tower(floors=2, stairs='spiral')
    w = {p['name']: [] for p in parts}
    for p in parts:
        w[p['name']].append(_world(p))
    stair = w['Scala a chiocciola'][0]
    others = w['Torre tonda'] + w['Solaio']
    assert all(stair.intersect(o).Volume() < 1e-2 for o in others)
    clr = ST.Ctx(ST.resolve(CastleStructureSettings(structure='round_tower', radius=40))).fit('seat', legacy=.25)
    spt = max(8, math.ceil(2 * math.pi * (40 - 16 - clr - .3) / 8.))
    for j in (1, 2.5, 4):   # lowered and turned back along its helix: still free
        s = stair.rotate((0, 0, 0), (0, 0, 1), -j * 360 / spt).translate(cq.Vector(0, 0, -6 * j))
        assert all(s.intersect(o).Volume() < 1e-2 for o in others)


def test_bridge_too_low_is_a_clear_error():
    with pytest.raises(ValueError, match='Ponte troppo basso'):
        castle.run_command(dict(kind='castle_structure', structure='bridge', length=10, width=10, height=2))


def test_raw_kernel_failure_becomes_italian_error(monkeypatch):
    from OCP.Standard import Standard_Failure

    def boom(ctx):
        raise Standard_Failure()
    monkeypatch.setitem(ST._FN, 'stairs', boom)
    with pytest.raises(ValueError, match='Geometria non costruibile'):
        castle._run_now(CastleStructureSettings(structure='stairs'))


def test_print_volume_warning():
    parts = [dict(name='Torre tonda', _shape=cq.Solid.makeBox(200, 200, 512)), dict(name='Muro', _shape=cq.Solid.makeBox(100, 30, 80))]
    (n,) = castle.bed_notes(parts)
    assert '«Torre tonda» 200×200×512' in n and 'Muro' not in n and 'sezioni' in n
    (n,) = castle.bed_notes([dict(name='Mastio', _shape=cq.Solid.makeBox(320, 320, 100))], '256')
    assert 'fit_bed' in n and 'tessere' in n
    assert castle.bed_notes(parts, '600x600x600') == []
    assert castle.parse_bed('250x210x220') == (250, 210, 220)
    with pytest.raises(ValueError, match='Piano di stampa'):
        castle.parse_bed('grande')


def test_keep_routes_its_services():
    s = CastleStructureSettings(structure='keep', width=88, height=34, masonry=dict(style='smooth'),
                                options=dict(sides='E,W'),
                                services=CastleServices(raceway=True, water=True, light_pipes=True, cable_shaft=True))
    parts, notes = ST.build_structure(s)
    assert any('porte servizi standard sulle sedi del primo livello' in n for n in notes)
    assert any('passaggio cavi' in n and 'ogni livello superiore' in n for n in notes)
    lv = [_world(p) for p in parts if 'livello' in p['name']]
    from forma.cad.castle import services as SV
    lay = SV.port_layout(ST.Ctx(s).m, s.services)
    for k in ('water', 'cable', 'light'):              # E port -> into the hall, nothing in the way
        v = lay[k]['v']
        assert not _inside(lv, [(44.5 - j * .5, 0, v) for j in range(40)]), k
    # the cable passage of every upper floor is open, and the passages are in line
    z = [p['_shape'].BoundingBox().zmin for p in parts if 'livello' in p['name']]
    holes = [[q for q in [(0, y * .5, zz + 1.5) for y in range(0, 80)] if not _inside(lv, [q])] for zz in sorted(z)[1:]]
    assert holes and all(h for h in holes)
    assert {round(h[0][1]) for h in holes} == {round(holes[0][0][1])}


def test_habitat_tower_door_is_hamster_sized():
    s = CastleStructureSettings(structure='round_tower', radius=100, height=32, roof='none',
                                masonry=dict(module=20, course=16, style='smooth'),
                                options=dict(habitat=True, door_side='S', sides='E'))
    parts, notes = ST.build_structure(s)
    (n,) = [n for n in notes if n.startswith('Habitat: passaggio')]
    w = float(n.split('arco ')[1].split(' ×')[0])
    assert w >= 50 and not any('Portone' in p['name'] or 'anta' in p['name'].lower() for p in parts)
    s2 = s.model_copy(update=dict(options=dict(door_side='S', sides='E')))
    _, notes2 = ST.build_structure(s2)
    (n2,) = [n for n in notes2 if n.startswith('Porta ') and n.split()[1][0].isdigit()]
    assert float(n2.split()[1]) < w


def test_gatehouse_light_pipe_routes_over_the_arch():
    s = CastleStructureSettings(structure='gatehouse', masonry=dict(style='smooth'),
                                services=CastleServices(raceway=True, water=True, light_pipes=True))
    parts, notes = ST.build_structure(s)
    assert not any('non inserito' in n for n in notes)
    assert all(len(p['_shape'].Solids()) == 1 for p in parts)


def test_square_tower_floors_go_in_through_sections():
    s = CastleStructureSettings(structure='square_tower', width=72, height=24, masonry=dict(style='smooth'),
                                services=CastleServices(interior=True, floors=2))
    parts, notes = ST.build_structure(s)
    secs = [p for p in parts if 'sezione' in p['name']]
    floors = [p for p in parts if p['name'].startswith('Solaio')]
    assert len(secs) == 3 and any('3 sezioni tagliate un corso sopra ogni solaio' in n for n in notes)
    w = [(p['name'], _world(p)) for p in secs + floors]
    for i, (a, sa) in enumerate(w):
        for b, sb in w[i + 1:]:
            assert sa.intersect(sb).Volume() < 1e-2, (a, b)
    tops = sorted(_world(p).BoundingBox().zmin for p in secs)[1:]
    for f in [_world(p) for p in floors if p['name'] == 'Solaio']:
        # each floor rests on a ledge and sits below the next cut: it goes in from the open top of its section
        assert f.translate(cq.Vector(0, 0, -.4)).intersect(w[0][1].fuse(*[x for _, x in w[1:len(secs)]])).Volume() > 1
        assert any(0 < t - f.BoundingBox().zmax for t in tops)


@pytest.fixture(scope='module')
def split_keep():
    s = CastleStructureSettings(structure='keep', width=120, height=30, roof='pyramid', masonry=dict(style='smooth'),
                                options=dict(fit_bed=True, bed='100x100x150', floor_courses=10))
    return ST.build_structure(s)


def test_wide_parts_are_split_into_tiles_that_fit_the_bed(split_keep):
    parts, notes = split_keep
    for p in parts:
        bb = p['_shape'].BoundingBox()
        dims = sorted((bb.xlen, bb.ylen, bb.zlen))
        assert dims[0] <= 100 and dims[1] <= 100 and dims[2] <= 150, (p['name'], dims)
        assert len(p['_shape'].Solids()) == 1 and p['_shape'].isValid(), p['name']
    assert any('tessere' in n and 'chiavi a farfalla' in n for n in notes)
    assert any(p['name'].startswith('Chiave a farfalla') for p in parts)
    assert sum('tessera' in p['name'] for p in parts) >= 12


def test_bed_split_keys_and_tiles_do_not_overlap(split_keep):
    parts, _ = split_keep
    lv = [p for p in parts if 'Mastio - livello 1' in p['name'] or p['name'].startswith('Chiave')]
    w = [(p['name'], _world(p)) for p in lv]
    for i, (a, sa) in enumerate(w):
        for b, sb in w[i + 1:]:
            assert sa.intersect(sb).Volume() < 1e-2, (a, b)


def test_roof_taller_than_the_bed_is_cut_in_horizontal_sections():
    s = CastleStructureSettings(structure='keep', width=120, height=30, roof='pyramid', masonry=dict(style='smooth'),
                                options=dict(fit_bed=True, bed='100x100x60', floor_courses=10))
    parts, notes = ST.build_structure(s)
    roof = [p for p in parts if p['name'].startswith('Tetto')]
    assert len({p['name'].split(' - ')[1] for p in roof}) >= 2 and any('sezioni orizzontali' in n for n in notes)
    for p in parts:
        bb = p['_shape'].BoundingBox()
        dims = sorted((bb.xlen, bb.ylen, bb.zlen))
        assert dims[0] <= 60 and dims[1] <= 100 and dims[2] <= 100, (p['name'], dims)
        assert len(p['_shape'].Solids()) == 1 and p['_shape'].isValid(), p['name']
