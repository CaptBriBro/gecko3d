import pytest
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.spatial_connections import SpatialConnections
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.enclosure import EnclosureService
from forma.services.history import ProjectFingerprint
from math import dist

def fixture():
    return Project(package_mode=True,components=[Component(id='a',name='Socket',width=20,length=16,height=6,ports=[Port(name='P',side='right',width=4,height=3,bottom=1,confirmed=True)]),Component(id='b',name='Plug',width=12,length=10,height=6,ports=[Port(name='Q',side='right',width=4,height=3,bottom=1,confirmed=True)])],instances=[Instance(id='a',component_id='a',label='A',x=0),Instance(id='b',component_id='b',label='B',x=45)],package_poses={'module:b':PackagePose(pivot=(45,0,3),rotation=(90,20,35),translation=(0,4,10))})

def svc():return SpatialConnections(AssemblyService(CircuitService(),CadService()))
MATE=dict(fixed=dict(instance_id='a',name='P'),moving=dict(instance_id='b',name='Q'),compatibility_confirmed=True,gap=2)
ROUTE=dict(name='C1',start=(-16,0,5),end=(16,0,5),diameter=1,clearance=.5)

def test_mate_rigid_pose():
    p=fixture();r=svc().mate(p,MATE);q=r['project'];a,b=r['fixed'],r['moving_after'];assert dist(a['center'],b['center'])==pytest.approx(2);assert b['normal']==pytest.approx(tuple(-v for v in a['normal']));assert b['up']==pytest.approx(a['up']);assert not svc().study(q)['collisions'];assert p.package_poses['module:b'].rotation==(90,20,35);assert p.nets==q.nets

def test_mate_rejections():
    p=fixture()
    with pytest.raises(ValueError,match='compatibilità'):svc().mate(p,{**MATE,'compatibility_confirmed':False})
    p.instances[1].placement_locked=True
    with pytest.raises(ValueError,match='bloccata'):svc().mate(p,MATE)
    p.instances[1].placement_locked=False;p.components[1].ports[0].confirmed=False
    with pytest.raises(ValueError,match='non confermata'):svc().mate(p,MATE)

def test_route_and_save():
    p=fixture();r=svc().route(p,ROUTE);q=r['project'];assert r['report']['clear'];assert r['report']['length_mm']>32;assert len(r['path']['points'])>=4;assert not p.spatial_cables;assert q.spatial_cables[0].name=='C1';preview=svc().study(q);assert preview['spatial']['cables'][0]['clear'];assert any(m['id']=='spatial-cable:0' for m in preview['meshes'])
    q2=Project.model_validate(q.model_dump(mode='json'));assert q2.spatial_cables==q.spatial_cables
    with pytest.raises(ValueError,match='già presente'):svc().route(q,ROUTE)
    r2=svc().route(q,{**ROUTE,'replace':True});assert len(r2['project'].spatial_cables)==1

def test_route_invalid_terminal():
    with pytest.raises(ValueError,match='Terminale'):svc().route(fixture(),{**ROUTE,'start':(0,0,5)})

def test_stored_route_rechecked():
    p=fixture();q=svc().route(p,ROUTE)['project'];q.instances[0].x=-16
    r=svc().study(q);assert not r['spatial']['cables'][0]['clear'];assert 'a' in r['spatial']['cables'][0]['obstacles']

def test_case_around_saved_cable():
    p=fixture();q=svc().route(p,ROUTE)['project'];r=SpatialPackageOptimizer(svc().spatial.assembly).case(q,dict(clearance=2));assert svc().study(r['project'])['spatial']['cables'][0]['clear']

@pytest.mark.parametrize('kind,settings',[('mate_spatial_ports',MATE),('route_spatial_cable',ROUTE)])
def test_shared_paths(kind,settings):
    p=fixture();b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];getattr(cad,kind)(apply=True,**settings);q=Project.model_validate(b.export()['project']);proposal=AssistantProposal(draft=AssistantDraft(message='test',operations=[dict(kind=kind,settings=settings)]),base_hash=ProjectFingerprint.base(p),instruction='test',model='manual');out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert ProjectFingerprint.state(q)==ProjectFingerprint.state(out)
