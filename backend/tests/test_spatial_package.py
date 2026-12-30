import pytest
from math import dist
from forma.domain.models import Project,Component,Instance,Port,Pin,Net,Endpoint
from forma.domain.spatial_package import PackagePose
from forma.services.spatial_package import SpatialPackageService
from forma.services.assembly import AssemblyService
from forma.services.cad import CadService
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
from forma.services.enclosure import EnclosureService
from forma.services.package_layout import PackageLayoutService
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge


def fixture():
    cs=[Component(id='a',name='Scheda A',width=20,length=30,height=4,pins=[Pin(number='1',name='SIG',kind='passive')],ports=[Port(name='USB',side='front',width=4,height=2,bottom=1,confirmed=True)]),Component(id='b',name='Scheda B',width=10,length=12,height=3,pins=[Pin(number='1',name='SIG',kind='passive')])]
    return Project(package_mode=True,components=cs,instances=[Instance(id='a',component_id='a',label='A',carrier='Main',cable_pins=['1']),Instance(id='b',component_id='b',label='B',x=40,carrier='Main',cable_pins=['1'])],nets=[Net(id='n',name='SIG',endpoints=[Endpoint(instance_id='a',pin='1'),Endpoint(instance_id='b',pin='1')])])


def service():return AssemblyService(CircuitService(),CadService())

def test_pose_is_rigid_and_canonical():
    p=fixture();pose=PackagePose(pivot=(5,2,3),rotation=(90,30,45),translation=(5,6,7));q=SpatialPackageService.set_pose(p,'carrier:Main',pose)
    assert not p.package_poses and q.package_poses['carrier:Main']==pose
    assert dist(pose.point((0,0,0)),pose.point((1,2,3)))==pytest.approx(dist((0,0,0),(1,2,3)))
    assert Project.model_validate_json(q.model_dump_json())==q
    reset=SpatialPackageService.set_pose(q,'carrier:Main',None)
    assert ProjectFingerprint.state(reset)==ProjectFingerprint.state(p)


def test_whole_carrier_rotation_and_port():
    p=fixture();q=SpatialPackageService.set_pose(p,'carrier:Main',{'rotation':(90,0,0),'translation':(0,0,25)})
    plain=service().preview(p);out=service().preview(q);r=out['spatial'];assert not out['errors'] and r['complete']
    assert len(r['units'])==1 and r['units'][0]['instance_ids']==['a','b']
    assert r['ports'][0]['normal']==pytest.approx((0,0,-1),abs=1e-8)
    assert r['ports'][0]['center'][2]==pytest.approx(10)
    assert len(out['wires'])==len(plain['wires'])==1
    assert sum(dist(a,b) for a,b in zip(out['wires'][0]['points'],out['wires'][0]['points'][1:]))==pytest.approx(sum(dist(a,b) for a,b in zip(plain['wires'][0]['points'],plain['wires'][0]['points'][1:])))
    assert not out['layout']['fabrication_exportable'] and not out['layout']['complete']


def test_cross_unit_routing_blocked_and_legacy_guards():
    p=fixture();p.instances[1].carrier=None
    q=SpatialPackageService.set_pose(p,'module:b',{'rotation':(0,90,0),'translation':(0,0,40)})
    r=service().preview(q);assert r['spatial']['unrouted_nets']==['n'] and not r['wires']
    layout=LayoutService(CircuitService())
    for fn in (layout.plan,EnclosureService(layout).generate,lambda p:PackageLayoutService(layout).fabrication(p,'Main')):
        with pytest.raises(ValueError,match='Pose 3D'):fn(q)


def test_locked_and_orphan_and_angle_validation():
    p=fixture();p.instances[1].placement_locked=True
    with pytest.raises(ValueError,match='bloccata'):SpatialPackageService.set_pose(p,'carrier:Main',{})
    with pytest.raises(ValueError,match='sconosciuta'):SpatialPackageService.set_pose(p,'carrier:Bad',{})
    with pytest.raises(ValueError):PackagePose(rotation=(361,0,0))
    with pytest.raises(ValueError):Project.model_validate({**p.model_dump(),'package_poses':{'module:missing':{}}})
    with pytest.raises(ValueError):PackagePose(translation=(float('nan'),0,0))


def test_cad_interference_and_conservative_clearance():
    p=fixture();p.instances[1].carrier=None
    p.cad_objects=[create('box',{'width':6,'depth':6,'height':6},(40,0,20),'Obstacle')]
    q=SpatialPackageService.set_pose(p,'module:b',{'translation':(0,0,15)})
    r=service().preview(q);assert r['spatial']['complete'] and r['spatial']['tested_pairs']>0
    assert any(x['first']=='b' and x['second'].startswith('cad:') and x['volume_mm3']>0 for x in r['collisions'])
    assert any(x['id']==p.cad_objects[0]['id'] for x in r['meshes'])
    q=SpatialPackageService.set_pose(q,'module:b',{'translation':(0,30,15)})
    assert not service().preview(q)['collisions']


def test_same_python_and_structured_ai_operation():
    p=fixture();pose={'rotation':(0,90,0),'translation':(0,0,25),'pivot':(0,0,0)}
    q=SpatialPackageService.set_pose(p,'carrier:Main',pose)
    b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];cad.package_pose('carrier:Main',**pose)
    assert ProjectFingerprint.state(Project.model_validate(b.export()['project']))==ProjectFingerprint.state(q)
    assert cad.package_study()['spatial']['complete']
    proposal=AssistantProposal(draft=AssistantDraft(message='Pose',operations=[dict(kind='set_package_pose',unit='carrier:Main',pose=pose)]),base_hash=ProjectFingerprint.base(p),instruction='Pose',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert ProjectFingerprint.state(out)==ProjectFingerprint.state(q)


def test_pose_mesh_and_brep_agree():
    pose=PackagePose(rotation=(33,-71,24),translation=(3,8,7),pivot=(1,3,5));s=SpatialPackageService.box(4,6,2,2,1,7)
    moved=SpatialPackageService.moved(s,pose,elevation=3)
    expected=pose.point((2,1,10))
    assert moved.Center().toTuple()==pytest.approx(expected)
    assert moved.Volume()==pytest.approx(s.Volume())
