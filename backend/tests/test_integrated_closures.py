from itertools import combinations
import pytest
from forma.cad.access import AccessKernel as A
from forma.cad.closures import ClosureKernel
from forma.cad.xyz_ports import plan
from forma.cad.bpy_bridge import Bridge
from forma.cad.accessories import generate
from forma.domain.accessories import VentGrilleSettings
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.models import Project
from test_spatial_mounting import fixture,svc
BASE=dict(style='flange',layout='assembly',width=100,length=80,height=30,wall=6,seal_width=2,seal_inset=3)
def check(rows):
    shapes=list(map(A.shape,rows));assert all(sh.isValid() and len(sh.Solids())==1 for sh in shapes)
    assert all(a.intersect(b).Volume()<1e-5 for a,b in combinations(shapes,2))
@pytest.mark.parametrize('settings',[{},dict(corner_radius=8),dict(style='recess_adjustable',seal_inset=3.5),dict(style='panel_frame',wall=4,panel_inset=14,frame_width=17,seal_inset=16)])
def test_box_gasket(settings):
    s=BoxClosureSettings(**{**BASE,**settings});rows,_=ClosureKernel.generate(s);check(rows)
    body,seal=rows[0],rows[-1];assert seal['mechanical_role']=='gasket';assert seal['timeline']['height']==s.seal_depth
    cover=next((x for x in rows if x['mechanical_role']=='panel'),rows[1])
    assert A.shape(seal).BoundingBox().zmax==pytest.approx(cover['assembly_pose']['position'][2])
    assert any(f['label']=='Gola guarnizione integrata' for f in body['timeline']['features'])
@pytest.mark.parametrize('bad',[dict(wall=2),dict(seal_inset=1),dict(seal_clearance=.8,seal_width=1),dict(style='snap')])
def test_invalid_seal(bad):
    with pytest.raises(ValueError):ClosureKernel.generate(BoxClosureSettings(**{**BASE,**bad}))
def test_nest_seal_and_oop():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];C=cad.define_assembly_generator('Nido','modular_nest',wall=6,seal_width=2,seal_inset=3)
    a=C();ids=[p.id for p in a.parts];a.update(width=110);assert ids==[p.id for p in a.parts]
    project=Project.model_validate(b.export()['project']);Project.model_validate_json(project.model_dump_json())
    before=b.export()['project'];
    with pytest.raises(ValueError):a.update(seal_inset=1)
    assert b.export()['project']==before
def test_plug_both_sides():
    s=BoxClosureSettings(**BASE,vertical_ports=[dict(face='upper',x=-10,plugged=True),dict(face='lower',x=10,plugged=True)])
    rows=ClosureKernel.generate(s)[0];check(rows);roles={o['mechanical_role']:o for o in rows}
    assert A.shape(roles['port_plug_upper_0']).BoundingBox().zmax>30
    assert A.shape(roles['port_plug_lower_1']).BoundingBox().zmin<0
def test_closed_port_refuses_mate():
    a={**BASE,'kind':'box_closure','vertical_ports':[dict(face='upper',plugged=True)]};b={**BASE,'kind':'box_closure','vertical_ports':[dict(face='lower')]}
    with pytest.raises(ValueError,match='chiuso da tappo'):plan(a,b,{})
def test_retainer():
    rows=generate(VentGrilleSettings(retainer_thickness=3))[0];check(rows);assert rows[1]['position'][2]==4
    with pytest.raises(ValueError):generate(VentGrilleSettings(retainer_thickness=3,mesh_depth=0))
def test_ecad_seal():
    s=dict(wall=6,seal_width=2,seal_inset=3,clearance=4);p=fixture();a=svc().case(p,s)['project'];b=svc().case(p,s)['project']
    assert [o['generated_role'] for o in a.cad_objects]==['body','lid','gasket']
    assert a.model_dump_json()==b.model_dump_json()

def test_countersinks_in_box():
    s=BoxClosureSettings(**BASE,lid_countersink_diameter=6,lid_countersink_depth=1)
    rows=ClosureKernel.generate(s)[0];check(rows)
    features=rows[1]['timeline']['features'];assert sum(f['kind']=='loft_cut' for f in features)==6
    with pytest.raises(ValueError):ClosureKernel.generate(s.model_copy(update={'lid_countersink_depth':s.lid}))

def test_planar_ecad():
    from forma.services.catalog import ComponentCatalog
    from forma.services.enclosure import EnclosureService
    p=ComponentCatalog().demo();p.enclosure.lid_style='screws';p.enclosure.wall=6;p.enclosure.lid=3;p.enclosure.seal_width=2;p.enclosure.lid_countersink_diameter=6
    s=EnclosureService();r=s.generate(p);assert len(r['objects'])==3
    assert sum(f['kind']=='loft_cut' for f in r['objects'][1]['timeline']['features'])==4
    p.cad_objects=r['objects'];p.enclosure.wall=7
    q=s.generate(p);assert q['printable_ids']==r['printable_ids']

def test_spatial_dependency_gasket():
    from test_spatial_dependencies import service,planar
    s=service();r=s.regenerate(planar(),dict(plan=dict(case=dict(wall=6,seal_width=2,seal_inset=3,clearance=3))));q=r['project'];assert len(q.spatial_dependencies.case_hashes)==3
    q2=s.regenerate(q,dict(poses={'module:b':dict(translation=(0,12,0))}))['project'];assert set(q2.spatial_dependencies.case_hashes)==set(q.spatial_dependencies.case_hashes)

def test_closed_port_update_rollback():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];C=cad.define_assembly_generator('Box','box_closure',**BASE)
    a=C(vertical_ports=[dict(face='upper',diameter=14)]);c=C(vertical_ports=[dict(face='lower',diameter=14)])
    c.mate_vertical(a,adapter=dict(lower_diameter=14,upper_diameter=14,bore=9,lower_insert=2,upper_insert=2,bridge_height=5))
    before=b.export()['project']
    with pytest.raises(ValueError,match='chiuso da tappo'):a.update(vertical_ports=[dict(face='upper',diameter=14,plugged=True)])
    assert b.export()['project']==before

def test_outworld_plugs_and_exploded():
    from forma.cad.outworld import generate as arena
    from forma.domain.outworld import OutworldSettings
    s=OutworldSettings(vertical_ports=[dict(face='upper',x=-20,plugged=True),dict(face='lower',x=20,plugged=True)])
    rows=arena(s)[0];check(rows);assert len(rows)==9
    assert len(arena(s.model_copy(update={'layout':'exploded'}))[0])==9
