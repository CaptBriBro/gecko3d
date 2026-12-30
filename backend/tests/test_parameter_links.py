"""Cross-instance parameter links: geometry, graph, persistence and rollback."""
from copy import deepcopy
import pytest
from pydantic import TypeAdapter, ValidationError
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from forma.services.templates import TemplateService
from forma.services.history import ProjectFingerprint, ProjectHistory
from forma.cad.geometry import solid
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantProposal
from forma.services.assistant import ProjectPatchEngine

adapter=TypeAdapter(TemplateCommand)
service=TemplateService()

def apply(p,kind,**kw):
    return service.execute(p,adapter.validate_python(dict(kind=kind,**kw)))[0]

def record(p,name):return next(i for i in p.cad_assembly_instances if i.name==name)
def row(p,name):return next(o for o in p.cad_objects if o['id']==record(p,name).members[0])
def width(p,name):return solid(row(p,name),{o['id']:o for o in p.cad_objects},{}).BoundingBox().xlen

def scene(formulas=None):
    obj=create('box',{'width':10,'depth':8,'height':3},(0,0,1.5),'Plate')
    p=apply(Project(cad_objects=[obj]),'assembly_define',name='Plate',object_ids=[obj['id']],formulas=formulas or {})
    for i,name in enumerate(('A','B','C')):
        p=apply(p,'assembly_instantiate',template='Plate',name=name,location=(30*(i+1),0,0))
    return p

def link(p,target,source,parameter='m1_width',source_parameter='m1_width',scale=1,offset=0):
    return apply(p,'assembly_parameter_link',instance=target,parameter=parameter,link=dict(source_instance=source,source_parameter=source_parameter,scale=scale,offset=offset))

def test_chain_geometry_stable_ids_and_serialization():
    p=link(link(scene(),'B','A',scale=2,offset=1),'C','B',scale=.5)
    assert width(p,'B')==pytest.approx(21) and width(p,'C')==pytest.approx(10.5)
    ids={i.id:i.members for i in p.cad_assembly_instances}
    p=Project.model_validate_json(p.model_dump_json())
    p=apply(p,'assembly_update',instance='A',values={'m1_width':15})
    assert width(p,'A')==pytest.approx(15) and width(p,'B')==pytest.approx(31) and width(p,'C')==pytest.approx(15.5)
    assert ids=={i.id:i.members for i in p.cad_assembly_instances}
    assert record(p,'B').parameter_links['m1_width'].source_instance==record(p,'A').id
    assert row(p,'C')['position']==[90,0,0]

@pytest.mark.parametrize('bad',[('A','A'),('A','C')])
def test_cycles(bad):
    p=link(link(scene(),'B','A'),'C','B');before=p.model_dump_json()
    with pytest.raises(ValueError,match='Ciclo'):link(p,*bad)
    assert p.model_dump_json()==before

@pytest.mark.parametrize('target,source,param,src',[('B','absent','m1_width','m1_width'),('B','A','unknown','m1_width'),('B','A','m1_width','unknown')])
def test_unknown_links(target,source,param,src):
    with pytest.raises(ValueError):link(scene(),target,source,param,src)

def test_derived_source_and_target():
    p=scene({'m1_depth':'m1_width / 2'})
    p=link(p,'B','A',source_parameter='m1_depth',scale=3)
    p=apply(p,'assembly_update',instance='A',values={'m1_width':20})
    assert width(p,'B')==pytest.approx(30) and row(p,'B')['params']['depth']==pytest.approx(15)
    with pytest.raises(ValueError,match='derivata'):link(p,'C','A',parameter='m1_depth')

def test_manual_override_copy_unlink_and_delete_guards():
    p=link(scene(),'B','A',scale=2)
    with pytest.raises(ValueError,match='Parametro collegato'):apply(p,'assembly_update',instance='B',values={'m1_width':22})
    with pytest.raises(ValueError,match='già collegato'):link(p,'B','C')
    for kind in ('assembly_delete','assembly_detach'):
        for name in ('A','B'):
            with pytest.raises(ValueError,match='collegamenti parametrici'):apply(p,kind,instance=name)
    p=apply(p,'assembly_copy',instance='B',name='Independent',location=(120,0,0))
    assert not record(p,'Independent').parameter_links and width(p,'Independent')==pytest.approx(20)
    p=apply(p,'assembly_parameter_unlink',instance='B',parameter='m1_width')
    p=apply(p,'assembly_update',instance='A',values={'m1_width':13})
    assert width(p,'B')==pytest.approx(20) and width(p,'Independent')==pytest.approx(20)
    p=apply(p,'assembly_delete',instance='A')
    assert len(p.cad_assembly_instances)==3

def test_rollback_invalid_downstream_geometry():
    p=link(link(scene(),'B','A'),'C','B',scale=-1,offset=20);before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='A',values={'m1_width':25})
    assert p.model_dump_json()==before and width(p,'B')==pytest.approx(10)

def test_rollback_dirty_downstream_and_unlink_preserves_fingerprint():
    p=link(scene(),'B','A');i=record(p,'B');fingerprint=i.fingerprint
    row(p,'B')['params']['width']=13;before=p.model_dump_json()
    with pytest.raises(ValueError,match='modificate direttamente'):apply(p,'assembly_update',instance='A',values={'m1_width':15})
    assert p.model_dump_json()==before
    p=apply(p,'assembly_parameter_unlink',instance='B',parameter='m1_width')
    assert record(p,'B').fingerprint==fingerprint and row(p,'B')['params']['width']==13
    with pytest.raises(ValueError,match='modificate direttamente'):apply(p,'assembly_update',instance='B',values={'m1_width':20})

def test_rollback_external_dependency():
    p=link(scene(),'B','A');obj=create('box');obj['cuts']=[row(p,'B')['id']];p.cad_objects.append(obj);before=p.model_dump_json()
    with pytest.raises(ValueError,match='Dipendenze esterne'):apply(p,'assembly_update',instance='A',values={'m1_width':15})
    assert p.model_dump_json()==before

def test_import_rejects_unsynchronized_or_missing_source():
    p=link(scene(),'B','A');data=p.model_dump(mode='json');i=next(x for x in data['cad_assembly_instances'] if x['name']=='B')
    i['values']['m1_width']=123
    with pytest.raises(ValidationError,match='non sincronizzato'):Project.model_validate(data)
    i['values']['m1_width']=10;i['parameter_links']['m1_width']['source_instance']='missing'
    with pytest.raises(ValidationError,match='Sorgente'):Project.model_validate(data)

def test_python_and_llm_parity():
    p=scene();bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=bridge.install()
    exec('a=cad.assembly_instance("A")\nb=cad.assembly_instance("B")\nb.link_parameter("m1_width",a,"m1_width",scale=2)\na.update(m1_width=12)\nassert b.parameters["m1_width"]==24\nassert b.parameter_links["m1_width"]["source_instance"]==a.id',scope)
    out=Project.model_validate(bridge.export()['project']);assert width(out,'B')==pytest.approx(24)
    cmd=dict(kind='assembly_parameter_link',instance='B',parameter='m1_width',link=dict(source_instance='A',source_parameter='m1_width',scale=2))
    direct=apply(p,**cmd)
    proposal=AssistantProposal.model_validate({'draft':{'message':'Link','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Link','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct
    recorded=ProjectHistory.record(p,direct,'link','link','manual',['link'])
    assert ProjectHistory.undo(recorded)==p

def test_legacy_empty_links_fingerprint_and_schema():
    p=scene();snapshot=ProjectFingerprint.snapshot(p)
    assert all('parameter_links' not in i for i in snapshot['cad_assembly_instances'])
    assert Project.model_validate(snapshot)==p

@pytest.mark.parametrize('bad',[float('inf'),float('nan'),1e12])
def test_invalid_scale(bad):
    with pytest.raises(ValidationError):link(scene(),'B','A',scale=bad)

def test_mate_reconciles_after_propagation():
    p=scene();p=apply(p,'assembly_anchor_define',template='Plate',name='edge',point=('m1_width / 2',0,0));p=apply(p,'assembly_anchor_define',template='Plate',name='origin',point=(0,0,0))
    p=link(p,'B','A',scale=2);p=apply(p,'assembly_anchor_mate',instance='C',parent='B',own='origin',target='edge')
    p=apply(p,'assembly_update',instance='A',values={'m1_width':14})
    assert record(p,'C').location==(74,0,0)

def test_associative_pattern_survives_class_feature_id_remap():
    from forma.domain.parametric import BodyTimeline
    from math import pi
    obj=create('parametric',{},(0,0,0),'Pattern')
    obj['timeline']=BodyTimeline.model_validate(dict(profile=dict(kind='rectangle',width=30,length=20),height=4,features=[dict(kind='hole',id='seed',x=-8,diameter=2),dict(kind='feature_pattern',id='copies',source_id='seed',vector=(8,0,0),count=3)])).model_dump(mode='json')
    p=apply(Project(cad_objects=[obj]),'assembly_define',name='Pattern',object_ids=[obj['id']]);p=apply(p,'assembly_instantiate',template='Pattern',name='A');r=row(p,'A');features=r['timeline']['features'];assert features[1]['source_id']==features[0]['id']!='seed'
    assert solid(r,{o['id']:o for o in p.cad_objects},{}).Volume()==pytest.approx(2400-12*pi)
    p=apply(p,'assembly_update',instance='A',values={'m1_feature_1_diameter':3});r=row(p,'A')
    assert r['timeline']['features'][0]['id']==features[0]['id']
    assert solid(r,{o['id']:o for o in p.cad_objects},{}).Volume()==pytest.approx(2400-27*pi)

def test_fan_in_and_independent_update():
    p=link(scene(),'C','A',scale=2);p=link(p,'C','B',parameter='m1_depth',source_parameter='m1_depth',offset=1)
    p=apply(p,'assembly_update',instance='B',values={'m1_depth':12})
    assert row(p,'C')['params']['width']==20 and row(p,'C')['params']['depth']==13
    p=apply(p,'assembly_update',instance='C',values={'m1_height':4})
    assert row(p,'C')['params']['height']==4 and row(p,'C')['params']['depth']==13


def test_generator_target_numeric_validation_and_rollback():
    p=scene()
    p=apply(p,'assembly_generator',name='Gear',recipe={'kind':'gear','teeth':20})
    p=apply(p,'assembly_instantiate',template='Gear',name='G',location=(140,0,0))
    p=link(p,'G','A',parameter='teeth',scale=2)
    p=apply(p,'assembly_update',instance='A',values={'m1_width':12})
    assert record(p,'G').values['teeth']==24
    before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='A',values={'m1_width':12.1})
    assert p.model_dump_json()==before
