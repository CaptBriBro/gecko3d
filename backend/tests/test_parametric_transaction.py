"""Atomic source-first updates across independent and linked assembly instances."""
from copy import deepcopy
import pytest
from forma.domain.models import Project
from forma.domain.spatial_dependencies import is_stale,require_exportable_scene
from test_parameter_links import scene,apply,record,row,width,link
from test_electronic_parameters import fixture,bind
from test_spatial_dependencies import planar,service,PLAN


def tx(p,updates=(),**kwargs):
    return apply(p,'assembly_transaction',updates=[dict(instance=k,values=v) for k,v in updates],**kwargs)


def test_two_sources_avoid_invalid_intermediate():
    p=apply(scene(),'assembly_parameter_link',instance='C',parameter='m1_width',link=dict(expression='a-b+2',sources={'a':dict(source_instance='A',source_parameter='m1_width'),'b':dict(source_instance='B',source_parameter='m1_width')}))
    before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='B',values={'m1_width':20})
    q=tx(p,[('B',{'m1_width':20}),('A',{'m1_width':25})]);assert width(q,'C')==pytest.approx(7)
    assert p.model_dump_json()==before
    assert {i.id:i.members for i in p.cad_assembly_instances}=={i.id:i.members for i in q.cad_assembly_instances}
    assert tx(p,[('A',{'m1_width':25}),('B',{'m1_width':20})])==q


def test_linked_and_local_changes_same_rebuild():
    p=link(scene(),'B','A',scale=2);q=tx(p,[('B',{'m1_depth':12}),('A',{'m1_width':15})])
    assert width(q,'B')==pytest.approx(30) and row(q,'B')['params']['depth']==12


@pytest.mark.parametrize('bad',[ [('A',{'m1_width':12}),('A',{'m1_depth':5})], [('missing',{'m1_width':12})], [('B',{'m1_width':12})], [('A',{'unknown':12})], [('A',{'m1_width':-1})] ])
def test_rollback_bad_updates(bad):
    p=link(scene(),'B','A');before=p.model_dump_json()
    with pytest.raises(ValueError):tx(p,bad)
    assert p.model_dump_json()==before


def test_duplicate_alias_and_dirty_guard():
    p=scene();before=p.model_dump_json()
    with pytest.raises(ValueError,match='duplicata'):tx(p,[('A',{'m1_width':11}),(record(p,'A').id,{'m1_width':12})])
    assert p.model_dump_json()==before
    row(p,'B')['params']['width']=13
    with pytest.raises(ValueError,match='modificate direttamente'):tx(p,[('A',{'m1_width':11}),('B',{'m1_width':12})])


def test_ecad_refresh_and_cad_update_same_transaction():
    p=bind(fixture(),expression='pcb-a+2');p.components[0].width=30
    before=p.model_dump_json()
    with pytest.raises(ValueError):tx(p,[('A',{'m1_width':25})])
    q=tx(p,[('A',{'m1_width':25})],refresh_electronics=True)
    assert width(q,'B')==pytest.approx(7);assert p.model_dump_json()==before
    require_exportable_scene(q.cad_objects,q)


def test_spatial_refresh_and_rollback():
    p=service().regenerate(planar(),dict(plan=PLAN))['project'];before=p.model_dump_json()
    q=tx(p,spatial={'poses':{'module:b':{'translation':[0,18,0]}}})
    assert not is_stale(q);assert q.spatial_cables[0].points[-1][1]==pytest.approx(p.spatial_cables[0].points[-1][1]+18)
    assert p.model_dump_json()==before
    p.cad_objects[0]['name']='manual';before=p.model_dump_json()
    with pytest.raises(ValueError,match='Case gestito modificato'):tx(p,spatial={})
    assert p.model_dump_json()==before


def test_python_preview_and_stale_base():
    from forma.cad.bpy_bridge import Bridge
    p=scene();bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad'];updates=[dict(instance='A',values={'m1_width':15})]
    before=bridge.export()['project'];preview=cad.parametric_transaction(updates);assert not preview['applied'];assert bridge.export()['project']==before
    assert cad.parametric_transaction(updates,apply=True,expected_base=preview['base_hash'])['applied']
    assert width(Project.model_validate(bridge.export()['project']),'A')==pytest.approx(15)
    with pytest.raises(ValueError,match='obsoleta'):cad.parametric_transaction(updates,apply=True,expected_base=preview['base_hash'])


def test_structured_proposal_parity():
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=scene();cmd=dict(kind='assembly_transaction',updates=[dict(instance='A',values={'m1_width':15})]);proposal=AssistantProposal.model_validate(dict(draft=dict(message='Batch',operations=[dict(kind='template',command=cmd)]),base_hash=ProjectFingerprint.base(p),instruction='Batch',model='manual'))
    out,_,_=ProjectPatchEngine(None).build(p,proposal)
    assert out==tx(p,[('A',{'m1_width':15})])
