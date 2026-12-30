"""Composite recipes: recursive geometry, safe formulas and transaction guards."""
from copy import deepcopy
import pytest
from pydantic import TypeAdapter, ValidationError
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from forma.services.templates import TemplateService
from forma.services.history import ProjectFingerprint
from forma.cad.geometry import solid
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantProposal
from forma.services.assistant import ProjectPatchEngine

adapter=TypeAdapter(TemplateCommand)
def apply(p,kind,**kw):return TemplateService().execute(p,adapter.validate_python(dict(kind=kind,**kw)))[0]
def instance(p,name):return next(i for i in p.cad_assembly_instances if i.name==name)
def parts(p,name):
    byid={o['id']:o for o in p.cad_objects};return [byid[k] for k in instance(p,name).members]
def child(id,template='Plate',**kw):return dict(id=id,template_id=template,**kw)
def base():
    o=create('box',{'width':10,'depth':8,'height':3},(0,0,0),'Plate')
    return apply(Project(cad_objects=[o]),'assembly_define',name='Plate',object_ids=[o['id']])
def composite(p=None):
    return apply(p or base(),'assembly_composite',name='Pair',parameters={'width':10,'gap':4,'span':0},formulas={'span':'width + gap'},children=[child('left',expressions={'m1_width':'width'}),child('right',expressions={'m1_width':'width'},location={'point':('span',0,0)})])
def nested():
    p=composite();return apply(p,'assembly_composite',name='Device',parameters={'size':10},children=[child('pair','Pair',expressions={'width':'size'}),child('cover',expressions={'m1_width':'size * 2'},location={'point':(0,0,8)})])
def create_device():return apply(nested(),'assembly_instantiate',template='Device',name='A',location=(40,0,0))
def test_nested_update_persistent_ids_and_copy():
    p=create_device();before=instance(p,'A').members;assert len(before)==3
    assert [o['params']['width'] for o in parts(p,'A')]==[10,10,20]
    p=Project.model_validate_json(p.model_dump_json());p=apply(p,'assembly_update',instance='A',values={'size':15})
    a=parts(p,'A');assert [o['params']['width'] for o in a]==[15,15,30]
    assert [o['position'] for o in a]==[[40,0,0],[59,0,0],[40,0,8]]
    assert before==instance(p,'A').members and all(o['assembly_instance_id']==instance(p,'A').id for o in a)
    assert sum(solid(o,{q['id']:q for q in a},{}).Volume() for o in a)==pytest.approx(1440)
    p=apply(p,'assembly_copy',instance='A',name='B',values={'size':5},location=(100,0,0));assert not set(before)&set(instance(p,'B').members)
    assert [o['params']['width'] for o in parts(p,'B')]==[5,5,10]
    assert len(p.cad_assembly_instances)==2

def test_rollback_invalid_geometry_and_dirty():
    p=create_device();before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='A',values={'size':-1})
    assert p.model_dump_json()==before
    parts(p,'A')[1]['params']['width']=13;before=p.model_dump_json()
    with pytest.raises(ValueError,match='modificate direttamente'):apply(p,'assembly_update',instance='A',values={'size':14})
    assert p.model_dump_json()==before

@pytest.mark.parametrize('bad',[child('x','Unknown'),child('x',expressions={'m1_width':'unknown'}),child('x',expressions={'m1_width':'1/0'}),child('x',expressions={'m1_width':'abs(width)'}),child('x',expressions={'unknown':'width'}),child('x',values={'m1_width':1},expressions={'m1_width':'width'}),child('x',expressions={'m1_width':'-1'})])
def test_invalid_child(bad):
    p=base();before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_composite',name='Bad',parameters={'width':10},children=[bad])
    assert p.model_dump_json()==before

def test_cycles_missing_and_duplicate_on_load():
    p=nested();data=p.model_dump(mode='json');pair,device=data['cad_assembly_templates'][-2:]
    pair['children'][0]['template_id']=device['id']
    with pytest.raises(ValidationError,match='Ciclo'):Project.model_validate(data)
    pair['children'][0]['template_id']='missing'
    with pytest.raises(ValidationError,match='mancante'):Project.model_validate(data)
    with pytest.raises(ValueError,match='duplicati'):apply(p,'assembly_composite',name='Bad',children=[child('same'),child('same')])

def test_parameter_link_with_composite():
    p=create_device();p=apply(p,'assembly_instantiate',template='Plate',name='B',location=(100,0,0))
    p=apply(p,'assembly_parameter_link',instance='A',parameter='size',link={'source_instance':'B','source_parameter':'m1_width','scale':2})
    p=apply(p,'assembly_update',instance='B',values={'m1_width':8});assert instance(p,'A').values['size']==16 and parts(p,'A')[-1]['params']['width']==32

def test_python_and_llm_parity():
    p=base();b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install()
    exec('Pair=cad.define_composite("Pair", [{"id":"a","template_id":"Plate","expressions":{"m1_width":"w"}}], {"w":12})\na=Pair(name="A")\na.update(w=16)\nassert a.parameters["w"]==16 and len(a.parts)==1',scope)
    p=Project.model_validate(b.export()['project']);assert parts(p,'A')[0]['params']['width']==16
    cmd=dict(kind='assembly_composite',name='New',parameters={'w':6},children=[child('a',expressions={'m1_width':'w'})]);direct=apply(p,**cmd)
    proposal=AssistantProposal.model_validate({'draft':{'message':'Composite','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Composite','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct

def test_import_requires_dependency_first():
    p=composite();a,b=p.cad_assembly_templates
    with pytest.raises(ValueError,match='mancante'):apply(Project(),'assembly_import',definition=b.model_dump(mode='json'))
    q=apply(Project(),'assembly_import',definition=a.model_dump(mode='json'));q=apply(q,'assembly_import',definition=b.model_dump(mode='json'));q=apply(q,'assembly_instantiate',template='Pair',name='A');assert len(parts(q,'A'))==2

def test_legacy_empty_fields_not_in_state_hash():
    p=base();d=ProjectFingerprint.snapshot(p)['cad_assembly_templates'][0];assert 'parameters' not in d and 'children' not in d and d['version']==1

def test_repeated_boolean_subassemblies_keep_internal_references():
    a=create('box',{'width':10,'depth':8,'height':3},(0,0,0),'Plate');b=create('cylinder',{'radius':1,'height':5},(0,0,0),'Tool');b['visible']=False;a['cuts']=[b['id']]
    p=apply(Project(cad_objects=[a,b]),'assembly_define',name='Drilled',object_ids=[a['id'],b['id']]);p=apply(p,'assembly_composite',name='Double',parameters={'radius':1},children=[child('left','Drilled',expressions={'m2_radius':'radius'}),child('right','Drilled',expressions={'m2_radius':'radius'},location={'point':(20,0,0)})]);p=apply(p,'assembly_instantiate',template='Double',name='A',location=(40,0,0));ids=instance(p,'A').members
    p=apply(p,'assembly_update',instance='A',values={'radius':2});rows=parts(p,'A');assert ids==instance(p,'A').members
    for i in (0,2):
        assert rows[i]['cuts']==[rows[i+1]['id']]
        assert solid(rows[i],{o['id']:o for o in rows},{}).Volume()==pytest.approx(240-12*3.141592653589793)

def test_generator_child_integer_mapping():
    p=apply(Project(),'assembly_generator',name='Gear',recipe={'kind':'gear','teeth':16})
    p=apply(p,'assembly_composite',name='Drive',parameters={'teeth':16},children=[child('gear','Gear',expressions={'teeth':'teeth'})]);p=apply(p,'assembly_instantiate',template='Drive',name='A')
    ids=instance(p,'A').members;p=apply(p,'assembly_update',instance='A',values={'teeth':20});assert ids==instance(p,'A').members
    before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='A',values={'teeth':20.5})
    assert p.model_dump_json()==before

def test_depth_guard_and_legacy_import_compatibility():
    p=base();name='Plate'
    for i in range(7):
        new=f'Layer{i}';p=apply(p,'assembly_composite',name=new,children=[child('part',name)]);name=new
    with pytest.raises(ValueError,match='profonda'):apply(p,'assembly_composite',name='TooDeep',children=[child('part',name)])

def test_external_reference_and_parent_movement():
    p=create_device();p=apply(p,'assembly_instantiate',template='Plate',name='Parent',location=(0,0,0));p=apply(p,'assembly_attach',instance='A',parent='Parent',offset=(40,0,0));p=apply(p,'assembly_update',instance='Parent',location=(5,0,0));assert parts(p,'A')[0]['position']==[45,0,0]
    o=create('box');o['cuts']=[instance(p,'A').members[0]];p.cad_objects.append(o);before=p.model_dump_json()
    with pytest.raises(ValueError,match='Dipendenze esterne'):apply(p,'assembly_update',instance='A',values={'size':12})
    assert p.model_dump_json()==before
