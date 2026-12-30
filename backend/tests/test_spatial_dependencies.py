import pytest
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.spatial_dependencies import SpatialDependencyService
from forma.domain.spatial_dependencies import fingerprint
from forma.services.package_optimizer import SpatialPackageOptimizer
from test_spatial_connections import fixture,svc,MATE

LINK=dict(name='link',start=dict(port=dict(instance_id='a',name='P'),offset=5),end=dict(port=dict(instance_id='b',name='Q'),offset=5),diameter=1,clearance=.5)
PLAN=dict(cables=[LINK],case=dict(clearance=3,cable_saddles=True))

def service():return SpatialDependencyService(svc().spatial.assembly)
def planar():
    p=fixture();p.package_poses={'module:b':PackagePose()};return p

def test_linked_cable_and_case_update():
    s=service();p=planar();original=p.model_dump_json();r=s.regenerate(p,dict(plan=PLAN));q=r['project'];assert p.model_dump_json()==original
    assert r['stages']==['cable:link','case'];assert q.spatial_dependencies and not s.connections.study(q)['spatial']['dependencies']['stale']
    a=q.spatial_cables[0];ids=[o['id'] for o in q.cad_objects]
    q=Project.model_validate_json(q.model_dump_json());r2=s.regenerate(q,dict(poses={'module:b':dict(translation=(0,18,0))}));out=r2['project'];b=out.spatial_cables[0]
    assert a.points[0]==b.points[0] and b.points[-1][1]==pytest.approx(a.points[-1][1]+18)
    assert r2['case']['outer_dimensions'][1]>r['case']['outer_dimensions'][1]
    assert [o['id'] for o in out.cad_objects]==ids and out.nets==q.nets
    assert all(c['clear'] for c in s.connections.study(out)['spatial']['cables'])
    assert fingerprint(out,out.spatial_dependencies.plan)==out.spatial_dependencies.fingerprint

def test_mate_follows_root():
    s=service();r=s.regenerate(fixture(),dict(plan=dict(mates=[MATE],case=dict(clearance=3))));q=r['project'];a=s.connections.study(q)['spatial']['ports'];r2=s.regenerate(q,dict(poses={'module:a':dict(translation=(0,12,0))}));b=s.connections.study(r2['project'])['spatial']['ports']
    assert all(y['center'][1]-x['center'][1]==pytest.approx(12) for x,y in zip(a,b));assert r2['stages']==['mate:module:b','case']
    with pytest.raises(ValueError,match='Posa dipendente'):s.regenerate(q,dict(poses={'module:b':dict(translation=(0,3,0))}))

def test_graph_reverse_order_and_cycle():
    p=planar();p.components[1].ports.append(Port(name='R',side='left',width=4,height=3,bottom=1,confirmed=True));p.components.append(Component(id='c',name='Third',width=10,length=10,height=6,ports=[Port(name='S',side='left',width=4,height=3,bottom=1,confirmed=True)]));p.instances.append(Instance(id='c',component_id='c',label='C',x=90));s=service()
    second=dict(fixed=dict(instance_id='b',name='R'),moving=dict(instance_id='c',name='S'),gap=2,compatibility_confirmed=True)
    r=s.regenerate(p,dict(plan=dict(mates=[second,MATE])));assert r['stages']==['mate:module:b','mate:module:c']
    bad=dict(fixed=MATE['moving'],moving=MATE['fixed'],gap=2,compatibility_confirmed=True)
    before=p.model_dump_json()
    with pytest.raises(ValueError,match='Ciclo'):s.regenerate(p,dict(plan=dict(mates=[MATE,bad])))
    assert p.model_dump_json()==before

def test_stale_then_refresh():
    s=service();q=s.regenerate(planar(),dict(plan=PLAN))['project'];q.instances[1].x+=8
    assert s.connections.study(q)['spatial']['dependencies']['stale']
    out=s.regenerate(q,{})['project'];assert not s.connections.study(out)['spatial']['dependencies']['stale'];assert out.spatial_cables[0].points[-1][0]==pytest.approx(64)

def test_manual_case_edit_and_unmanaged_guard():
    s=service();p=planar();q=s.regenerate(p,dict(plan=PLAN))['project'];q.cad_objects[0]['name']='Lavorazione personale';before=q.model_dump_json()
    with pytest.raises(ValueError,match='Case gestito modificato'):s.regenerate(q,{})
    assert before==q.model_dump_json()
    unmanaged=SpatialPackageOptimizer(s.connections.spatial.assembly).case(p)['project']
    with pytest.raises(ValueError,match='Case non gestito'):s.regenerate(unmanaged,dict(plan=PLAN))

def test_rollback_bad_terminal_and_lock():
    s=service();q=s.regenerate(planar(),dict(plan=PLAN))['project'];before=q.model_dump_json()
    bad={**LINK,'start':{**LINK['start'],'offset':.1}}
    with pytest.raises(ValueError,match='Terminale'):s.regenerate(q,dict(plan=dict(cables=[bad],case=dict(clearance=3))))
    assert q.model_dump_json()==before
    q.instances[1].placement_locked=True;before=q.model_dump_json()
    with pytest.raises(ValueError,match='bloccata'):s.regenerate(q,dict(poses={'module:b':dict(translation=(0,18,0))}))
    assert q.model_dump_json()==before

def test_plan_replace_explicitly_removes_only_managed_outputs():
    s=service();q=s.regenerate(planar(),dict(plan=PLAN))['project'];out=s.regenerate(q,dict(plan={}))['project'];assert not out.spatial_cables and not out.cad_objects and out.spatial_dependencies is None

def test_shared_python_and_structured_assistant():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.assistant import AssistantDraft,AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.enclosure import EnclosureService
    from forma.services.history import ProjectFingerprint
    p=planar();settings=dict(plan=PLAN);bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];r=cad.regenerate_spatial_dependencies(**settings);assert not bridge.export()['project']['spatial_cables'];cad.regenerate_spatial_dependencies(apply=True,**settings);q=Project.model_validate(bridge.export()['project'])
    proposal=AssistantProposal(draft=AssistantDraft(message='test',operations=[dict(kind='regenerate_spatial_dependencies',settings=settings)]),base_hash=ProjectFingerprint.base(p),instruction='test',model='manual');out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert ProjectFingerprint.state(q)==ProjectFingerprint.state(out)
