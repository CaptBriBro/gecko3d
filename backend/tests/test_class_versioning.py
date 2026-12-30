"""Explicit version lineage, conservative migration and rollback."""
from copy import deepcopy
import pytest
from pydantic import ValidationError
from forma.domain.models import Project
from forma.services.history import ProjectFingerprint
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from test_composite_classes import apply,base,instance,parts,child

def start():
    p=apply(base(),'assembly_composite',name='Unit',parameters={'width':10,'out':0},formulas={'out':'width'},children=[child('plate',expressions={'m1_width':'out'})])
    return apply(p,'assembly_instantiate',template='Unit',name='A',location=(40,0,0))
def revise(p):return apply(p,'assembly_revise',template='Unit',name='UnitV2',changes={'formulas':{'out':'width * 2'}})
def migrate(p,target='UnitV2',**values):return apply(p,'assembly_migrate',instance='A',template=target,values=values)
def volume(p,name='A'):
    rows=parts(p,name);return sum(solid(o,{q['id']:q for q in rows},{}).Volume() for o in rows)

def test_pin_and_migrate_and_reverse():
    p=start();before=p.model_dump_json();ids=instance(p,'A').members
    q=revise(p);assert p.model_dump_json()==before
    assert q.cad_assembly_templates[-1].predecessor_id==instance(p,'A').template_id
    assert volume(q)==pytest.approx(240)
    q=apply(q,'assembly_instantiate',template='UnitV2',name='B',location=(80,0,0));assert volume(q,'B')==pytest.approx(480)
    q=Project.model_validate_json(q.model_dump_json());r=migrate(q)
    assert instance(r,'A').id==instance(p,'A').id and instance(r,'A').members==ids
    assert volume(r)==pytest.approx(480) and volume(q)==pytest.approx(240)
    assert volume(migrate(r,'Unit'))==pytest.approx(240)

def test_parameter_propagation():
    p=revise(start());p=apply(p,'assembly_instantiate',template='Plate',name='B',location=(80,0,0))
    p=apply(p,'assembly_parameter_link',instance='B',parameter='m1_width',link={'source_instance':'A','source_parameter':'out'})
    p=migrate(p,width=12)
    assert instance(p,'B').values['m1_width']==24 and volume(p,'B')==pytest.approx(576)

def test_old_composite_pinned_to_original_child():
    p=revise(start());p=apply(p,'assembly_composite',name='Device',parameters={'size':10},children=[child('unit','Unit',expressions={'width':'size'})]);p=apply(p,'assembly_instantiate',template='Device',name='D',location=(120,0,0))
    p=apply(p,'assembly_update',instance='D',values={'size':12});assert volume(p,'D')==pytest.approx(288)

@pytest.mark.parametrize('changes',[{'id':'fake'},{'source':'generator'},{'formulas':{'out':'width'}},{'formulas':{'out':'width/0'}}])
def test_bad_revision(changes):
    p=start();before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_revise',template='Unit',name='Bad',changes=changes)
    assert p.model_dump_json()==before

def test_migration_incompatible_schema_and_structure():
    p=start();q=apply(p,'assembly_revise',template='Unit',name='Added',changes={'parameters':{'width':10,'out':0,'extra':1}})
    with pytest.raises(ValueError,match='Interfaccia'):migrate(q,'Added')
    q=apply(p,'assembly_revise',template='Unit',name='Other',changes={'children':[child('different',expressions={'m1_width':'out'})]})
    with pytest.raises(ValueError,match='Struttura'):migrate(q,'Other')
    with pytest.raises(ValueError,match='stessa classe'):migrate(q,'Plate')

def test_failure_is_atomic_and_dirty_protected():
    p=revise(start());before=p.model_dump_json()
    with pytest.raises(ValueError):migrate(p,width=-2)
    assert p.model_dump_json()==before
    parts(p,'A')[0]['params']['width']=13;before=p.model_dump_json()
    with pytest.raises(ValueError,match='modificate direttamente'):migrate(p)
    assert p.model_dump_json()==before

def test_linked_override_and_dependent_failure():
    p=revise(start());p=apply(p,'assembly_instantiate',template='Plate',name='B',location=(80,0,0));p=apply(p,'assembly_parameter_link',instance='A',parameter='width',link={'source_instance':'B','source_parameter':'m1_width'})
    with pytest.raises(ValueError,match='collegato'):migrate(p,width=12)
    p=apply(p,'assembly_instantiate',template='Plate',name='C',location=(120,0,0));p=apply(p,'assembly_parameter_link',instance='C',parameter='m1_width',link={'source_instance':'A','source_parameter':'out','scale':-1,'offset':15});before=p.model_dump_json()
    with pytest.raises(ValueError):migrate(p)
    assert p.model_dump_json()==before

def test_lineage_integrity_and_import():
    p=revise(start());data=p.model_dump(mode='json');r=data['cad_assembly_templates'][-1];r['predecessor_id']='missing'
    with pytest.raises(ValidationError,match='mancante'):Project.model_validate(data)
    r['predecessor_id']=r['id']
    with pytest.raises(ValidationError,match='Ciclo'):Project.model_validate(data)
    with pytest.raises(ValueError,match='mancante'):apply(Project(),'assembly_import',definition=p.cad_assembly_templates[-1].model_dump(mode='json'))
    q=Project()
    for d in p.cad_assembly_templates:q=apply(q,'assembly_import',definition=d.model_dump(mode='json'))
    assert q.cad_assembly_templates[-1].predecessor_id==p.cad_assembly_templates[-1].predecessor_id

def test_frozen_anchor_and_legacy_fingerprint():
    p=start();assert all('predecessor_id' not in d for d in ProjectFingerprint.snapshot(p)['cad_assembly_templates'])
    p=revise(p)
    for key in ('Unit','UnitV2'):
        with pytest.raises(ValueError,match='versionata'):apply(p,'assembly_anchor_define',template=key,name='origin',point=(0,0,0))

def test_python_and_llm():
    p=start();b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install()
    exec('Unit=cad.assembly_class("Unit")\nV2=Unit.revise("UnitV2", formulas={"out":"width*2"})\na=cad.assembly_instance("A")\na=a.migrate(V2)\nassert a.definition_id==V2.template_id and a.parameters["out"]==20\nassert "formulas" in Unit.compare_revision(V2)',scope)
    q=Project.model_validate(b.export()['project']);assert volume(q)==pytest.approx(480)
    r=revise(p);cmd=dict(kind='assembly_migrate',instance='A',template='UnitV2')
    proposal=AssistantProposal.model_validate({'draft':{'message':'Migration','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(r),'instruction':'Migration','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(r,proposal);assert ai==migrate(r)

def test_snapshot_revision_preserves_values_and_new_defaults():
    p=base();d=p.cad_assembly_templates[0];members=deepcopy(d.members);members[0]['params']['width']=20
    p=apply(p,'assembly_instantiate',template='Plate',name='A',values={'m1_width':12})
    p=apply(p,'assembly_revise',template='Plate',name='PlateV2',changes={'members':members})
    p=apply(p,'assembly_instantiate',template='PlateV2',name='B');assert volume(p,'B')==pytest.approx(480)
    q=migrate(p,'PlateV2');assert volume(q)==pytest.approx(288)
    q=migrate(q,'Plate',m1_width=8);assert volume(q)==pytest.approx(192)

def test_generator_revision_new_default_and_current_value():
    p=apply(Project(),'assembly_generator',name='Gear',recipe={'kind':'gear','teeth':16})
    p=apply(p,'assembly_instantiate',template='Gear',name='A');recipe=deepcopy(p.cad_assembly_templates[0].recipe);recipe['teeth']=20
    p=apply(p,'assembly_revise',template='Gear',name='GearV2',changes={'recipe':recipe})
    q=migrate(p,'GearV2');assert instance(q,'A').values['teeth']==16
    q=migrate(p,'GearV2',teeth=20);assert instance(q,'A').values['teeth']==20

def test_external_boolean_blocks_migration():
    from forma.cad.model import create
    p=revise(start());o=create('box');o['cuts']=[instance(p,'A').members[0]];p.cad_objects.append(o);before=p.model_dump_json()
    with pytest.raises(ValueError,match='Dipendenze esterne'):migrate(p)
    assert p.model_dump_json()==before
