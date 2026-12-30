import pytest
from forma.domain.models import Project,Component,Instance,Pin
from forma.domain.package_optimizer import SpatialOptimizeSettings
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid
from forma.cad.model import create
from forma.domain.spatial_package import PackagePose

def fixture():
    cs=[Component(id='sensor',name='Sensore',width=26,length=34,height=5,pins=[Pin(number='1',name='SIG',kind='passive')]),Component(id='battery',name='Batteria',width=16,length=10,height=6,pins=[Pin(number='1',name='SIG',kind='passive')])]
    return Project(package_mode=True,components=cs,instances=[Instance(id='s',component_id='sensor',label='S',x=0,y=0),Instance(id='b',component_id='battery',label='B',x=65,y=0)])

def svc():return SpatialPackageOptimizer(AssemblyService(CircuitService(),CadService()))

def test_orthogonal_pack_compacts_and_preserves_input():
    p=fixture();r=svc().optimize(p,dict(max_width=30,max_length=20,max_height=50,gap=2))
    q=r['project'];assert not p.package_poses and p.instances==q.instances and p.nets==q.nets
    assert r['after']['volume']<r['before']['volume'] and r['after']['length']<=20
    assert q.package_poses['module:s'].rotation!=(0,0,0)
    assert svc().ready(svc().spatial.preview(q))
    assert Project.model_validate_json(q.model_dump_json())==q
    assert svc().optimize(p,dict(max_width=30,max_length=20,max_height=50,gap=2))['project']==q

def test_no_vertical_impossible_and_atomic():
    p=fixture();hash=ProjectFingerprint.state(p)
    with pytest.raises(ValueError,match='Nessuna disposizione'):svc().optimize(p,dict(max_width=30,max_length=20,max_height=50,allow_vertical=False))
    assert ProjectFingerprint.state(p)==hash

def test_locked_unit_and_fixed_cad():
    p=fixture();p.instances[1].placement_locked=True;p.package_poses={'module:b':PackagePose(translation=(-65,0,0))}
    p.cad_objects=[create('box',{'width':10,'depth':10,'height':5},(20,0,3),'Obstacle')]
    r=svc().optimize(p);q=r['project'];assert r['locked']==['module:b'];assert q.package_poses['module:b']==p.package_poses['module:b'];assert q.cad_objects==p.cad_objects
    assert svc().ready(svc().spatial.preview(q))

def test_case_actual_solids_and_bounds():
    p=svc().optimize(fixture())['project'];r=svc().case(p,dict(clearance=2,wall=2,floor=2,lid=2));q=r['project'];assert len(q.cad_objects)==2 and not p.cad_objects
    byid={o['id']:o for o in q.cad_objects};a,b=[solid(o,byid,{}) for o in q.cad_objects]
    assert a.isValid() and b.isValid() and a.intersect(b).Volume()<1e-6
    assert svc().ready(svc().spatial.preview(q));assert q.package_poses==p.package_poses
    assert svc().dims(svc().spatial.bounds([a,b]))==pytest.approx(r['outer_dimensions'])
    with pytest.raises(ValueError,match='Case esistente'):svc().case(q)
    with pytest.raises(ValueError,match='case esistente'):svc().optimize(q)

def test_case_rejects_collision():
    p=fixture();p.instances[1].x=0
    with pytest.raises(ValueError,match='sovrapposizioni'):svc().case(p)

def test_shared_python_and_assistant():
    p=fixture();settings={'max_width':30,'max_length':20,'max_height':50};q=svc().optimize(p,settings)['project']
    b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];r=cad.optimize_spatial_package(**settings)
    assert not Project.model_validate(b.export()['project']).package_poses
    cad.optimize_spatial_package(apply=True,**settings)
    assert ProjectFingerprint.state(Project.model_validate(b.export()['project']))==ProjectFingerprint.state(q)
    cad.generate_spatial_case();expected=svc().case(q)['project'];assert ProjectFingerprint.state(Project.model_validate(b.export()['project']))==ProjectFingerprint.state(expected)
    proposal=AssistantProposal(draft=AssistantDraft(message='Compatta',operations=[dict(kind='optimize_spatial_package',settings=settings),dict(kind='generate_spatial_case')]),base_hash=ProjectFingerprint.base(p),instruction='Compatta',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert ProjectFingerprint.state(out)==ProjectFingerprint.state(expected)
