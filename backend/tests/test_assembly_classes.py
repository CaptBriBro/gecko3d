import pytest
from copy import deepcopy
from pydantic import TypeAdapter
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from forma.services.templates import TemplateService
from forma.services.assembly_classes import AssemblyClassService
from forma.cad.model import create
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint
from forma.services.mechanical import MechanicalService
from forma.domain.mechanical import IrisSettings

service=TemplateService();adapter=TypeAdapter(TemplateCommand)
def apply(p,kind,**kw):return service.execute(p,adapter.validate_python(dict(kind=kind,**kw)))
def record(p,name):return next(i for i in p.cad_assembly_instances if i.name==name)
def rows(p,name):
    byid={o['id']:o for o in p.cad_objects};return [byid[k] for k in record(p,name).members]
def pair():
    a=create('box',{'width':10,'depth':8,'height':3},(2,0,1.5),'Plate');b=create('cylinder',{'radius':1,'height':5},(2,0,1.5),'Tool');b['visible']=False;a['cuts']=[b['id']]
    p=Project(cad_objects=[a,b]);return apply(p,'assembly_define',name='Pair',object_ids=[a['id'],b['id']])[0]

def test_snapshot_remaps_boolean_ids_and_instance_independence():
    p=pair();d=p.cad_assembly_templates[0];assert AssemblyClassService.defaults(d)['m1_width']==10
    p,_=apply(p,'assembly_instantiate',template='Pair',name='A',location=[20,0,0],values={'m1_width':12})
    p,_=apply(p,'assembly_copy',instance='A',name='B',location=[40,0,0],values={'m2_radius':2})
    p,_=apply(p,'assembly_update',instance='A',values={'m1_width':15});a,b=rows(p,'A'),rows(p,'B');byid={o['id']:o for o in p.cad_objects}
    assert a[0]['cuts']==[a[1]['id']] and b[0]['cuts']==[b[1]['id']] and a[1]['id']!=b[1]['id']
    assert solid(a[0],byid,{}).BoundingBox().xlen==pytest.approx(15) and solid(b[0],byid,{}).BoundingBox().xlen==pytest.approx(12)
    assert a[1]['params']['radius']==1 and b[1]['params']['radius']==2
    assert p.cad_objects[0]['params']['width']==10 and d.members[0]['params']['width']==10
    assert Project.model_validate_json(p.model_dump_json())==p
    fresh,_=apply(Project(),'assembly_import',definition=d.model_dump(mode='json'));fresh,_=apply(fresh,'assembly_instantiate',template='Pair',name='Imported');assert len(fresh.cad_objects)==2

def test_parent_translation_cycle_and_direct_edits():
    p=pair();p,_=apply(p,'assembly_instantiate',template='Pair',name='A',location=[10,0,0]);p,_=apply(p,'assembly_instantiate',template='Pair',name='B',location=[40,0,0]);p,_=apply(p,'assembly_attach',instance='B',parent='A',offset=[20,5,0]);assert record(p,'B').location==(30,5,0)
    p,_=apply(p,'assembly_update',instance='A',location=[20,0,10]);assert record(p,'B').location==(40,5,10) and rows(p,'B')[0]['position']==[40,5,10]
    with pytest.raises(ValueError,match='Ciclo'):apply(p,'assembly_attach',instance='A',parent='B')
    rows(p,'B')[0]['params']['width']=13
    with pytest.raises(ValueError,match='modificate direttamente'):apply(p,'assembly_update',instance='B',values={'m1_width':14})
    p,_=apply(p,'assembly_detach',instance='B');assert len(p.cad_assembly_instances)==1 and any(o['name'].startswith('B /') and o['params'].get('width')==13 for o in p.cad_objects)

def test_snapshot_rejects_missing_cut_and_external_dependency():
    p=pair()
    with pytest.raises(ValueError,match='utensili'):apply(p,'assembly_define',name='Bad',object_ids=[p.cad_objects[0]['id']])
    p,_=apply(p,'assembly_instantiate',template='Pair',name='A');o=create('box');o['cuts']=[record(p,'A').members[0]];p.cad_objects.append(o)
    with pytest.raises(ValueError,match='Dipendenze esterne'):apply(p,'assembly_update',instance='A',values={'m1_width':14})

def test_python_and_llm_parity():
    p=pair();b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install();exec('Pair=cad.assembly_class("Pair")\na=Pair(name="A",m1_width=12)\nb=a.copy(name="B",m1_width=15,location=(30,0,0))\na.attach(b,offset=(25,0,0))\na.update(location=(10,0,0))\nassert isinstance(a,Pair) and len(a.parts)==2 and b.location==(35,0,0) and b.parameters["m1_width"]==15\n',scope);p=Project.model_validate(b.export()['project']);b2=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b2.install();exec('a=cad.assembly_instance("A")\nassert a.parameters["m1_width"]==12\na.update(m1_width=13)',scope);assert record(Project.model_validate(b2.export()['project']),'A').values['m1_width']==13
    cmd=dict(kind='assembly_update',instance='A',values={'m1_width':14});direct,_=apply(p,**cmd)
    proposal=AssistantProposal.model_validate({'draft':{'message':'Update','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Update','model':'manual'});ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct

def test_iris_generator_rebuild_variable_topology():
    p=Project();r=MechanicalService().execute(p,IrisSettings(blades=4,layout='assembly'));p.cad_objects=r.objects
    p,_=apply(p,'assembly_define',name='Iride',object_ids=r.printable_ids);assert p.cad_assembly_templates[0].source=='generator'
    p,_=apply(p,'assembly_instantiate',template='Iride',name='I4',location=[100,0,0]);assert len(rows(p,'I4'))==20
    p,_=apply(p,'assembly_copy',instance='I4',name='I5',values={'blades':5},location=[200,0,0]);assert len(rows(p,'I5'))==24
    old_ids=set(record(p,'I5').members);p,_=apply(p,'assembly_update',instance='I5',values={'blades':6});assert len(rows(p,'I5'))==28 and len(rows(p,'I4'))==20 and old_ids<=set(record(p,'I5').members)
    assert p.cad_assembly_templates[0].recipe['blades']==4 and len([o for o in p.cad_objects if o.get('mechanical_group')])==20

def test_delete_instance_and_clear_preserve_class():
    p=pair();p,_=apply(p,'assembly_instantiate',template='Pair',name='A');p,_=apply(p,'assembly_copy',instance='A',name='B');p,_=apply(p,'assembly_attach',instance='B',parent='A')
    with pytest.raises(ValueError,match='figli'):apply(p,'assembly_delete',instance='A')
    p,_=apply(p,'assembly_delete',instance='B');assert len(p.cad_objects)==4 and len(p.cad_assembly_templates)==1
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install();exec('cad.clear()\nPair=cad.assembly_class("Pair")\na=Pair(name="New")\nassert len(a.parts)==2',scope);out=Project.model_validate(b.export()['project']);assert len(out.cad_objects)==2 and len(out.cad_assembly_instances)==1
