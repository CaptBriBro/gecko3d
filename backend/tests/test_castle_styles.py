"""Castle styles (cad/castle/styles.py): catalogue, look-only resolution, restyle via replace_group."""
import pytest

from forma.domain.castle import (CastleBrickSettings, CastleLayoutSettings, CastleStructureSettings, Masonry,
                                 StoneModifier)
from forma.cad.castle import catalog, generate
from forma.cad.castle import styles as SY
from forma.cad.castle import structures as ST
from forma.cad.castle.layouts import plan_layout

IDS = ['fiabesco', 'habitat', 'classico', 'gotico', 'rustico', 'mattoni',
       'calcare', 'borgo', 'scrostato', 'presepe', 'secco']
QUICK = dict(kind='castle_layout', preset='quick',
             quick=dict(perimeter=[(0, 0), (240, 0), (240, 160), (0, 160)], gate_edge=0, keep=False))


def _placements(cmd):
    P, _ = plan_layout(SY.resolve_style(cmd))
    return P, [(i.st.structure, round(i.x, 6), round(i.y, 6), round(i.rot, 6), round(i.z, 6)) for i in P.items]


def test_catalogue_serves_the_styles():
    styles = catalog()['styles']
    assert [s['id'] for s in styles] == IDS
    for s in styles:
        assert s['label'] and s['description'] and len(s['preview']) == 4
        assert set(s['masonry']) == set(SY.MASONRY_KEYS) and 'module' not in s['masonry']
        assert s['roof'] in ('peaked', 'flat') and s['crenellation'] in ('guelfa', 'ghibellina')
        assert s['arch'] in ('round', 'pointed') and s['decor'] in ('banners', 'flags', 'none')
        assert set(s['colors']) == {'stone', 'stone_dark', 'roof', 'wood', 'cloth', 'metal', 'brick', 'plaster', 'mortar'}
        assert s['modifier_preset'] in {p['id'] for p in catalog()['modifier_presets']}
        Masonry(**s['masonry'])  # valid values
    with pytest.raises(ValueError, match='Stile castello sconosciuto'):
        SY.get_style('barocco')


@pytest.mark.parametrize('sid', IDS)
def test_style_keeps_the_plan_and_changes_the_look(sid):
    P0, ref = _placements(CastleLayoutSettings.model_validate(QUICK))
    cmd = CastleLayoutSettings.model_validate({**QUICK, 'style': sid})
    P, pos = _placements(cmd)
    assert pos == ref                                    # same footprint, same structures, same placements
    s = SY.get_style(sid)
    assert P.m.model_dump(include=set(SY.MASONRY_KEYS)) == s['masonry']
    assert (P.m.module, P.m.course) == (P0.m.module, P0.m.course)
    towers = [i.st for i in P.items if i.st.structure in SY.PEAKED_ROOFS]
    assert towers and all(t.roof == SY.style_roofs(s)[t.structure] for t in towers)
    walls = [i.st for i in P.items if i.st.structure == 'wall']
    assert all(w.options['merlon_style'] == s['crenellation'] and w.options['arch'] == s['arch'] for w in walls)
    # resolution is idempotent and keeps the user's explicit field set (recipe 'explicit' unchanged)
    r = SY.resolve_style(cmd)
    assert r.model_fields_set == cmd.model_fields_set and SY.resolve_style(r) == r


def test_explicit_user_fields_win_over_the_style():
    cmd = CastleLayoutSettings.model_validate({**QUICK, 'style': 'rustico', 'masonry': dict(roughness=.1, module=10)})
    r = SY.resolve_style(cmd)
    assert r.masonry.roughness == .1 and r.masonry.module == 10       # user values kept
    assert r.masonry.style == 'rubble' and r.masonry.joint == 1.0     # the rest from the style
    st = CastleStructureSettings(structure='round_tower', style='gotico', roof='none', options=dict(arch='round'),
                                 clearance=.35)
    rs = SY.resolve_style(st)
    assert rs.roof == 'none' and rs.options['arch'] == 'round' and rs.clearance == .35
    assert rs.options['merlon_style'] == 'ghibellina' and rs.options['window'] == 'pointed'
    # decor and moat pieces keep their own options
    d = SY.resolve_style(CastleStructureSettings(structure='decor_lantern', style='gotico'))
    assert 'merlon_style' not in d.options


def test_designed_brick_keeps_outline_and_takes_the_style_modifiers():
    outline = [(0, 0), (20, 0), (24, 8), (0, 8)]
    b = CastleBrickSettings(shape='custom', outline=outline, length=3, variants=4, interlock='studs', style='rustico')
    r = SY.resolve_style(b)
    assert r.outline == b.outline and r.variants == 4 and r.interlock == 'studs'
    assert r.options['modifier_preset'] == 'rustico' and r.options['modifier_sig'] == SY.modifier_signature(r.modifiers)
    assert r.masonry.style == 'rubble'
    # user-tuned modifiers stay
    mine = [StoneModifier(kind='crack', amount=.4, count=2)]
    r2 = SY.resolve_style(b.model_copy(update=dict(modifiers=mine)))
    assert r2.modifiers == mine
    # a brick inside a castle built in 'bricks' mode takes the style unless locked
    st = CastleStructureSettings(structure='wall', style='mattoni', brick=CastleBrickSettings(shape='custom', outline=outline))
    assert SY.resolve_style(st).brick.options['modifier_preset'] == 'mattone'
    locked = CastleBrickSettings(shape='custom', outline=outline, options=dict(lock_modifiers=True))
    st2 = CastleStructureSettings(structure='wall', style='mattoni', brick=locked)
    assert SY.resolve_style(st2).brick.modifiers is None
    # a plain modifier preset (no castle style)
    r3 = SY.resolve_style(CastleBrickSettings(options=dict(modifier_preset='bugnato')))
    assert r3.modifiers[0].kind == 'bossage'


def test_brick_restyle_builds_and_keeps_shape():
    base = dict(kind='castle_brick', shape='ashlar', length=2, variants=2, masonry=dict(style='smooth'))
    a, _ = generate(CastleBrickSettings.model_validate({**base, 'style': 'classico'}))
    b, _ = generate(CastleBrickSettings.model_validate({**base, 'style': 'mattoni'}))
    assert len(a) == len(b) == 2
    assert a[0]['track_recipe']['command']['style'] == 'classico'
    assert a[0]['color'] != b[0]['color']


def test_ghibelline_merlons_cut_swallow_tails():
    m = Masonry(style='smooth')
    g, _ = ST.build_structure(CastleStructureSettings(structure='wall', length=96, height=12, masonry=m,
                                                      options=dict(merlon_style='ghibellina', exact_length=True)))
    q, _ = ST.build_structure(CastleStructureSettings(structure='wall', length=96, height=12, masonry=m,
                                                      options=dict(exact_length=True)))
    vg, vq = sum(p['_shape'].Volume() for p in g), sum(p['_shape'].Volume() for p in q)
    assert all(p['_shape'].isValid() for p in g) and vg < vq - 1
    t, _ = ST.build_structure(CastleStructureSettings(structure='round_tower', radius=24, height=12, masonry=m,
                                                      options=dict(merlon_style='ghibellina', sides='none')))
    assert all(p['_shape'].isValid() for p in t)


def test_restyle_with_replace_group_keeps_the_group():
    from forma.domain.models import Project
    from forma.services.mechanical import MechanicalService
    svc = MechanicalService()
    cmd = CastleStructureSettings(structure='round_tower', radius=20, height=16, style='fiabesco',
                                  masonry=Masonry(style='smooth'), options=dict(sides='none'))
    r1 = svc.execute(Project(), cmd)
    group = r1.objects[0]['mechanical_group']
    assert r1.objects[0]['mechanical_recipe']['options']['merlon_style'] == 'guelfa'
    roof1 = next(o for o in r1.objects if 'Tetto' in o['name'])
    other = dict(r1.objects[0], id='other-object', mechanical_group='other-group')
    project = Project(cad_objects=r1.objects + [other])
    # restyle: same recipe, new style, look fields reset (geometry and user choices kept)
    recipe = SY.restyle_payload(r1.objects[0]['track_recipe']['explicit'], 'gotico')
    r2 = svc.execute(project, CastleStructureSettings.model_validate({**recipe, 'replace_group': group}))
    mine = [o for o in r2.objects if o.get('mechanical_group') == group]
    assert len(r2.objects) == len(mine) + 1 and any(o['id'] == 'other-object' for o in r2.objects)
    assert len(mine) == len(r1.objects)
    assert all(o['mechanical_recipe']['style'] == 'gotico' for o in mine)
    assert mine[0]['mechanical_recipe']['options']['merlon_style'] == 'ghibellina'
    assert mine[0]['mechanical_recipe']['radius'] == 20
    roof2 = next(o for o in mine if 'Tetto' in o['name'])
    assert roof2['color'] == SY.get_style('gotico')['colors']['roof'] != roof1['color']


def test_restyle_payload_keeps_user_changes_and_tuned_modifiers():
    full = SY.resolve_style(CastleStructureSettings(structure='round_tower', style='fiabesco',
                                                    options=dict(sides='none'))).model_dump(mode='json')
    full['masonry']['roughness'] = .95          # the user changed this one after choosing the style
    full['options']['window'] = 'bifora'
    r = SY.restyle_payload(full, 'classico')
    assert r['style'] == 'classico' and r['masonry']['roughness'] == .95 and r['options']['window'] == 'bifora'
    assert 'roof' not in r and 'merlon_style' not in r['options'] and r['radius'] == full['radius']
    rr = SY.resolve_style(CastleStructureSettings.model_validate(r))
    assert rr.roof == 'none' and rr.masonry.roughness == .95 and rr.masonry.bevel == .5
    # bricks: preset stacks are replaced, user-tuned kept (unless asked), locked never
    b = SY.resolve_style(CastleBrickSettings(shape='custom', outline=[(0, 0), (16, 0), (16, 8), (0, 8)], variants=3,
                                             style='fiabesco')).model_dump(mode='json')
    assert SY.restyle_payload(b, 'mattoni')['modifiers'] is None
    tuned = {**b, 'modifiers': [dict(kind='crack', amount=.5, count=2)]}
    assert SY.restyle_payload(tuned, 'mattoni')['modifiers'] == tuned['modifiers']
    assert SY.restyle_payload(tuned, 'mattoni', replace_modifiers=True)['modifiers'] is None
    locked = {**b, 'options': {**b['options'], 'lock_modifiers': True}}
    assert SY.restyle_payload(locked, 'mattoni', replace_modifiers=True)['modifiers'] == b['modifiers']
    out = SY.resolve_style(CastleBrickSettings.model_validate(SY.restyle_payload(b, 'mattoni')))
    assert out.outline == [(0, 0), (16, 0), (16, 8), (0, 8)] and out.variants == 3
    assert out.options['modifier_preset'] == 'mattone' and out.masonry.style == 'brick'
    # a castle without style: every look value is replaced
    lay = CastleLayoutSettings.model_validate(QUICK).model_dump(mode='json')
    rl = SY.resolve_style(CastleLayoutSettings.model_validate(SY.restyle_payload(lay, 'mattoni')))
    assert rl.masonry.style == 'brick' and rl.quick.perimeter == CastleLayoutSettings.model_validate(QUICK).quick.perimeter
