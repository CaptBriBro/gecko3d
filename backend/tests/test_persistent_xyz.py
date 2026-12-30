"""Real kernel: persistent vertical/rail links, lists, rollback and reload."""
from copy import deepcopy
import pytest
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.assembly_classes import module_adapter_id

ADAPTER=dict(lower_diameter=14,upper_diameter=16,bore=9,lower_insert=2,upper_insert=2,bridge_height=5)
BOX=dict(width=100,length=80,height=30,wall=4,floor=3,lid=3,style='recess_adjustable',layout='assembly')
PORTS=[dict(face='upper',diameter=14,x=12,y=0),dict(face='lower',diameter=16,x=-10,y=0)]

def kit():
    b=Bridge([], '',Project().model_dump(mode='json'));return b,b.install()['cad']

def test_vertical_chain_and_reload():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS)
    a=C(name='A');c=C(name='B',location=(300,0,0));d=C(name='C',location=(600,0,0))
    c.mate_vertical(a,ADAPTER);d.mate_vertical(c,ADAPTER)
    assert c.location==pytest.approx((22,0,35));assert d.location==pytest.approx((44,0,70))
    ids=[p.id for p in c.parts];assert module_adapter_id(c.id) in ids
    a.update(height=35);assert c.location==pytest.approx((22,0,40));assert d.location==pytest.approx((44,0,75));assert [p.id for p in c.parts]==ids
    c.update(height=32);assert d.location==pytest.approx((44,0,77));assert [p.id for p in c.parts]==ids
    a.update(location=(2,3,4));assert c.location==pytest.approx((24,3,44));assert d.location==pytest.approx((46,3,81))
    p=Project.model_validate(b.export()['project']);assert Project.model_validate_json(p.model_dump_json())==p
    before=deepcopy(b.export());bad=deepcopy(PORTS);bad[0]['diameter']=15
    with pytest.raises(ValueError,match='Diametri raccordo incompatibili'):a.update(vertical_ports=bad)
    assert b.export()==before
    c.release_mate();assert module_adapter_id(c.id) not in [p.id for p in c.parts];old=c.location;a.update(height=36);assert c.location==old

def test_list_per_instance_copy_and_rollback():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS)
    a=C(name='A');c=C(name='B',location=(300,0,0));p=deepcopy(PORTS);p[0]['x']=20
    c.update(vertical_ports=p);assert a.parameters['vertical_ports'][0]['x']==12;assert c.parameters['vertical_ports'][0]['x']==20
    d=c.copy(name='C',location=(600,0,0));assert d.parameters['vertical_ports']==c.parameters['vertical_ports']
    before=deepcopy(b.export())
    with pytest.raises(ValueError):c.update(vertical_ports=[dict(face='upper',diameter=14,x=49)])
    assert b.export()==before

def test_tower_above_box():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS);T=cad.define_assembly_generator('Tower','tower_nest',bottom_port=True)
    a=C(name='A');t=T(name='T',location=(300,0,0));t.mate_vertical(a,dict(ADAPTER,upper_diameter=10,bore=7));assert t.location==pytest.approx((-12,0,35))
    a.update(height=33);assert t.location==pytest.approx((-12,0,38))

def test_occupied_and_tamper():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS);a=C(name='A');c=C(name='B',location=(300,0,0));d=C(name='C',location=(600,0,0));c.mate_vertical(a,ADAPTER)
    before=deepcopy(b.export())
    with pytest.raises(ValueError,match='Attacco modulo già occupato'):d.mate_vertical(a,ADAPTER)
    assert b.export()==before
    with pytest.raises(ValueError,match='Ciclo'):a.mate_vertical(c,ADAPTER)
    assert b.export()==before
    p=deepcopy(before['project']);next(i for i in p['cad_assembly_instances'] if i['id']==c.id)['location'][2]+=1
    with pytest.raises(ValueError,match='Posizione modulo incoerente'):Project.model_validate(p)

def test_rail_mixed():
    b,cad=kit();rail=dict(style='dovetail',width=10,depth=4,flare=2,height=12,z=3)
    C=cad.define_assembly_generator('Box','box_closure',**{**BOX,'wall':8},side_rails=[dict(rail,side='right',role='male')]);A=cad.define_assembly_generator('Arena','modular_outworld',width=120,length=100,side_rails=[dict(rail,side='left',role='female')]);a=C(name='A');c=A(name='B',location=(300,0,0));c.mate_rail(a);assert c.location==pytest.approx((110.25,0,0));a.update(width=110);assert c.location==pytest.approx((115.25,0,0))

@pytest.mark.parametrize('axis',["x","y"])
def test_key_persistent(axis):
    b,cad=kit();common=dict(width=100,length=110,height=30,wall=3,corner_radius=6,chambers=1,left_enabled=False,right_enabled=False,top_enabled=False,bottom_enabled=False,screw_count=0,lock_screw=False)
    side1,side2=('right','left') if axis=='x' else ('top','bottom')
    C=cad.define_assembly_generator('Nest','modular_nest',**common,side_rails=[dict(side=side1,role='female',offset=y) for y in (-25,25)])
    a=C(name='A');c=C(name='B',location=(300,0,0),side_rails=[dict(side=side2,role='female',offset=y) for y in (-25,25)])
    c.mate_key(a,axis=axis);before=deepcopy(b.export()['project']);rec=next(i for i in before['cad_assembly_instances'] if i['id']==c.id);ids=set(rec['mate']['key_parts']);assert len(ids)==2
    a.update(**({'width':110} if axis=='x' else {'length':120}));assert c.location==pytest.approx((105.25,0,0) if axis=='x' else (0,115.25,0));assert ids<=set(p.id for p in c.parts)
    Project.model_validate(b.export()['project']);c.release_mate();assert not ids.intersection(p.id for p in c.parts)

def test_old_instance_lists_and_transaction():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS);a=C(name='A');p=b.export()['project'];rec=next(i for i in p['cad_assembly_instances'] if i['id']==a.id)
    rec['values']={k:v for k,v in rec['values'].items() if not isinstance(v,list)} # shape of legacy scalar-only records
    b=Bridge(deepcopy(p['cad_objects']),'',p);cad=b.install()['cad'];a=cad.assembly_instance('A')
    assert a.parameters['vertical_ports'][0]['x']==12
    from forma.services.templates import TemplateService
    from forma.domain.assembly_classes import ParametricTransaction
    ports=deepcopy(PORTS);ports[0]['x']=18
    q,_=TemplateService().execute(Project.model_validate(p),ParametricTransaction(updates=[dict(instance=a.id,values={'vertical_ports':ports})]))
    assert q.cad_assembly_instances[0].values['vertical_ports'][0]['x']==18

def test_offset_tamper_and_reread():
    b,cad=kit();C=cad.define_assembly_generator('Box','box_closure',**BOX,vertical_ports=PORTS);a=C(name='A');c=C(name='B',location=(300,0,0));c.mate_vertical(a,ADAPTER)
    p=deepcopy(b.export()['project']);rec=next(i for i in p['cad_assembly_instances'] if i['id']==c.id);rec['mate']['offset'][2]+=1
    with pytest.raises(ValueError,match='Offset modulo incoerente'):Project.model_validate(p)
    p=deepcopy(b.export()['project']);b=Bridge(deepcopy(p['cad_objects']),'',p);cad=b.install()['cad'];a=cad.assembly_instance('A');c=cad.assembly_instance('B');a.update(height=32);assert c.location==pytest.approx((22,0,37))
