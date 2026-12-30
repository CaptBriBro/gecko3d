"""Terrarium kit, second part: divided sides, tub, slats, stands, feet and wall fittings."""
import pytest

from forma.cad import terrarium as T
from test_terrarium import build, cmd, module, world


def role(parts, *roles):
    return [p for p in parts if p['terrarium_role'] in roles]


def box(p):
    return world(p).BoundingBox()


# ----------------------------------------------------------- divided sides and doors
@pytest.mark.parametrize('side', ['front', 'back', 'left', 'right'])
@pytest.mark.parametrize('band', ['above', 'below'])
@pytest.mark.parametrize('fill', ['double_door', 'sliding', 'glass', 'open'])
def test_a_fixed_strip_above_or_below_any_closure(side, band, fill):
    parts, _ = build(cmd([module(lip_height=0, sides={side: dict(fill=fill, band=band, band_height=70)})]))
    rail = next(p for p in parts if 'divisorio' in p['name'])
    mesh = next(p for p in parts if p['name'].endswith('(fascia)'))
    assert 'Rete' in mesh['name'] and (box(mesh).zmax > box(rail).zmax if band == 'above' else box(mesh).zmin < box(rail).zmin)


@pytest.mark.parametrize('joint', ['mortise_tenon', 'dowel', 'half_lap', 'screw'])
def test_strips_on_every_side_and_split_leaves_with_every_joint(joint):
    side = dict(fill='door', band='above', band_fill='wood', band_height=60, leaf_panel='mesh', fittings=True)
    build(cmd([module(height=600, lip_height=50, sides={s: side for s in ('front', 'back', 'left', 'right')})], frame=dict(joint=dict(kind=joint))))


@pytest.mark.parametrize('pane', ['glass', 'acrylic', 'wood', 'mesh'])
@pytest.mark.parametrize('lower', ['none', 'glass', 'acrylic', 'wood', 'mesh'])
def test_a_leaf_takes_any_panel_above_and_below(pane, lower):
    parts, _ = build(cmd([module(lip_height=0, sides=dict(front=dict(fill='door', pane=pane, leaf_panel=lower)))]))
    panes = sorted((p for p in role(parts, 'pane')), key=lambda p: box(p).zmin)
    assert len(panes) == (1 if lower == 'none' else 2)
    assert all(bool(p.get('manufacturing_reference')) == (m in ('glass', 'mesh')) for p, m in zip(panes[::-1], (pane, lower)))


def test_hinges_stay_on_the_frame_and_the_knob_follows_the_leaf():
    m = module(lip_height=0, sides=dict(front=dict(fill='door', fittings=True)))
    (a, _), (b, _) = build(cmd([m])), build(cmd([m], opening=1))
    assert [p['position'] for p in role(a, 'hinge')] == [p['position'] for p in role(b, 'hinge')] and len(role(a, 'hinge')) == 2
    assert role(a, 'knob')[0]['position'] != role(b, 'knob')[0]['position']


def test_a_shelf_avoids_the_rail_of_a_divided_side():
    for h in (300, 330, 345, 360, 390):
        build(cmd([module(height=600, sides=dict(back=dict(fill='wood', band='above', band_height=200)), shelves=[dict(height=h)])]))


def test_wall_devices_use_the_larger_panel_of_a_divided_side():
    parts, notes = build(cmd([module(height=600, sides=dict(back=dict(fill='wood', band='below', band_height=70)), equipment=[dict(type='camera', mount='back')])]))
    assert not [n for n in notes if n.startswith('⚠')]
    assert box(role(parts, 'device')[0]).zmin > 40 + 70


@pytest.mark.parametrize('kind,sides,text', [
    ('habitat', dict(front=dict(fill='sliding', pane='mesh')), 'battente'),
    ('habitat', dict(front=dict(fill='door', pane='mesh', framed=False)), 'telaio'),
    ('habitat', dict(back=dict(fill='wood', band='above', band_height=900)), 'troppo alta'),
    ('electronics', dict(front=dict(band='above')), 'solo nel vano'),
    ('habitat', dict(top=dict(fill='mesh', band='above')), 'lati verticali'),
    ('habitat', dict(front=dict(fill='door', leaf_panel='mesh', leaf_panel_height=900)), 'pannello basso'),
])
def test_impossible_sides_are_explained(kind, sides, text):
    with pytest.raises(ValueError, match=text):
        T.plan(cmd([module(kind, sides=sides)]))


# ----------------------------------------------------------------------- slats
@pytest.mark.parametrize('side', ['bottom', 'top', 'back', 'left'])
def test_slats_are_evenly_spread(side):
    parts, _ = build(cmd([module(sides={side: dict(fill='slats', slat_width=40, slat_gap=20)})]))
    lo, hi = ('ymin', 'ymax') if side == 'left' else ('xmin', 'xmax')
    rows = sorted((getattr(box(p), lo), getattr(box(p), hi)) for p in role(parts, 'slat'))
    gaps = [b[0] - a[1] for a, b in zip(rows, rows[1:])]
    assert len(rows) > 3 and min(gaps) == pytest.approx(max(gaps), abs=.01) and min(gaps) >= 20


def test_slats_leave_room_for_support_beams():
    build(cmd([module('legs', 'g', width=900, sides=dict(top=dict(fill='slats'))), module(id='v', on='g', width=400, depth=350, height=300)]))


# ------------------------------------------------------------------------- tub
@pytest.mark.parametrize('pull', ['front', 'back', 'left', 'right'])
@pytest.mark.parametrize('fill', ['open', 'door', 'double_door'])
@pytest.mark.parametrize('opening', [0, 1])
def test_a_tub_slides_out_of_any_side_without_touching(pull, fill, opening):
    m = module(width=870, depth=620, height=560, lip_height=0, sides={'front': dict(fill='glass'), pull: dict(fill=fill)}, tub=dict(pull=pull))
    parts, _ = build(cmd([m], opening=opening))
    tub, guides = role(parts, 'tub')[0], [p for p in parts if p['name'].endswith(('davanti', 'dietro', 'sinistra', 'destra')) and 'Guida' in p['name']]
    assert len(guides) == 2
    if not opening:                                    # the rim rests on both runners
        for g in guides:
            assert world(tub).translate((0, 0, -1)).intersect(world(g)).Volume() > 500


@pytest.mark.parametrize('pull', ['front', 'back', 'left', 'right'])
@pytest.mark.parametrize('opening', [0, 1])
def test_a_small_bowl_slides_on_floor_runners(pull, opening):
    m = module(width=800, depth=450, height=450, lip_height=0, sides={'front': dict(fill='glass'), pull: dict(fill='open')},
               tub=dict(pull=pull, guides='floor', width=300, depth=200, height=90))
    parts, _ = build(cmd([m], opening=opening))
    tub, skids, edges = role(parts, 'tub')[0], [p for p in parts if 'Pattino' in p['name']], [p for p in parts if 'Sponda' in p['name']]
    assert len(skids) == len(edges) == 2 and any('Fermo' in p['name'] for p in parts)
    if not opening:
        assert all(world(tub).translate((0, 0, -1)).intersect(world(s)).Volume() > 500 for s in skids)
        across = (0, 3.5, 0) if pull in ('left', 'right') else (3.5, 0, 0)          # the edges keep it straight
        assert sum(world(tub).translate(across).intersect(world(e)).Volume() for e in edges) > 50


def test_floor_runners_need_a_floor_and_room():
    base = dict(lip_height=0, sides=dict(front=dict(fill='open')))
    with pytest.raises(ValueError, match='pannello sotto'):
        T.plan(cmd([module(**{**base, 'sides': dict(front=dict(fill='open'), bottom=dict(fill='open')), 'tub': dict(guides='floor', width=300)})]))
    with pytest.raises(ValueError, match='sotto il bordo'):
        T.plan(cmd([module(**base, tub=dict(guides='floor', rim=6))]))


def test_a_wide_tub_asks_for_a_door_folded_flat():
    m = next(p for p in T.catalog()['presets'] if p['id'] == 'tub')['modules'][0]
    parts, notes = build(cmd([m], opening=1))
    assert any('180°' in n for n in notes)
    b = box(role(parts, 'tub')[0])
    assert (b.ylen, b.zlen) == (pytest.approx(550), pytest.approx(200)) and b.xmax > 870 + 400


def test_a_tub_offers_its_floor_to_other_pieces():
    parts, _ = T.run_command(cmd([module(lip_height=0, sides=dict(front=dict(fill='open')), tub=dict(height=150, wall=3))]))
    tub = role(parts, 'tub')[0]
    face = tub['snap_faces'][0]
    inside = world(tub)
    z = box(tub).zmax - face['depth']
    c = inside.BoundingBox().center
    import cadquery as cq
    assert not inside.isInside(cq.Vector(c.x, c.y, z + .5)) and inside.isInside(cq.Vector(c.x, c.y, z - .5))


@pytest.mark.parametrize('extra,text', [
    (dict(lip_height=60, sides=dict(front=dict(fill='door'))), 'frontalino'),
    (dict(sides=dict(front=dict(fill='sliding'))), 'battente'),
    (dict(sides=dict(front=dict(fill='door')), tub=dict(width=900)), 'non entra'),
    (dict(sides=dict(front=dict(fill='door')), tub=dict(height=600)), 'troppo alta'),
    (dict(sides=dict(front=dict(fill='door')), tub=dict(width=200)), 'troppo stretta'),
    (dict(sides=dict(front=dict(fill='door')), shelves=[dict(height=150)]), 'toccano'),
    (dict(sides=dict(front=dict(fill='door'), left=dict(fill='wood', band='below', band_height=60)), tub=dict(height=100)), 'toccano'),
])
def test_impossible_tubs_are_explained(extra, text):
    with pytest.raises(ValueError, match=text):
        T.plan(cmd([module(**{'lip_height': 0, 'tub': {}, **extra})]))


# --------------------------------------------------------------- stands and feet
def test_low_shelf_carries_tank_and_pump():
    m = module('legs', low_shelf=130, equipment=[dict(type='water_tank', mount='floor', x=-150), dict(type='pump', mount='floor', x=100)])
    parts, notes = build(cmd([m]))
    assert all(box(p).zmin == pytest.approx(130) for p in role(parts, 'device')) and not [n for n in notes if n.startswith('⚠')]
    build(cmd([m], frame=dict(material='aluminium', joint=dict(kind='bracket'))))
    with pytest.raises(ValueError, match='ripiano basso'):
        T.plan(cmd([{**m, 'low_shelf': 0}]))
    with pytest.raises(ValueError, match='non possibile'):
        T.plan(cmd([{**m, 'low_shelf': 20}]))


@pytest.mark.parametrize('kind,height', [('levelling', 30), ('rubber', 10), ('caster', 60)])
def test_feet_lift_the_whole_pile(kind, height):
    mods = [module('drawers', 'b', feet=kind), module(id='v', on='b', feet=kind)]
    parts, _ = build(cmd(mods))
    plan = T.plan(cmd(mods))
    assert len(role(parts, 'foot')) == 4 and min(box(p).zmin for p in parts) == pytest.approx(0, abs=.01)
    assert plan['size']['height'] == pytest.approx(300 + 450 + height) == pytest.approx(max(box(p).zmax for p in parts))
    assert [m['z'] for m in plan['modules']] == [height, height + 300]


# ----------------------------------------------------------------- wall fitting
@pytest.mark.parametrize('fill', ['wood', 'acrylic', 'glass', 'mesh'])
@pytest.mark.parametrize('mount', ['back', 'left', 'right'])
def test_tube_fitting_goes_through_the_wall(fill, mount):
    parts, notes = build(cmd([module(sides={mount: dict(fill=fill)}, equipment=[dict(type='tube_port', mount=mount, width=28)])]))
    body, ring = role(parts, 'port')
    assert not body.get('manufacturing_reference') and any('vetraio' in n for n in notes) == (fill == 'glass')
    axis = 1 if mount == 'back' else 0
    c = box(ring).center.toTuple()
    import cadquery as cq
    probe = cq.Solid.makeCylinder(13.9, 200, cq.Vector(*(v - (100 if i == axis else 0) for i, v in enumerate(c))), cq.Vector(*(1 if i == axis else 0 for i in range(3))))
    assert all(probe.intersect(world(p)).Volume() < .01 for p in parts)        # a clear way from inside to outside


def test_tube_fitting_out_of_the_wall_is_refused():
    with pytest.raises(ValueError, match='flangia'):
        T.plan(cmd([module(equipment=[dict(type='tube_port', mount='back', x=370)])]))
