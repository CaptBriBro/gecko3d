import pytest
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.services.history import ProjectFingerprint
from forma.services.assistant import ProjectPatchEngine
from forma.services.enclosure import EnclosureService
from forma.domain.assistant import AssistantDraft,AssistantProposal

def fixture():
    p=Project(package_mode=True,components=[Component(id='v',name='Scheda',width=20,length=30,height=4,ports=[Port(name='USB',side='right',width=6,height=3,bottom=.5,confirmed=True)]),Component(id='b',name='Batteria',width=16,length=12,height=6)],instances=[Instance(id='v',component_id='v',label='Scheda',x=0,y=0),Instance(id='b',component_id='b',label='Batteria',x=-26,y=0)])
    p.package_poses={'module:v':PackagePose(rotation=(90,0,0),translation=(0,0,18))}
    return p

def svc():return SpatialPackageOptimizer(AssemblyService(CircuitService(),CadService()))
SETTINGS=dict(clearance=4,floor_supports=True,vertical_guides=True,port_openings=True,check_extraction=True)

def test_mounts_and_rotated_port():
    p=fixture();r=svc().case(p,SETTINGS);q=r['project'];m=r['mounting'];assert m['supports']==['module:v','module:b'];assert m['guides']==['module:v'];assert m['openings']==['v/USB'];assert all(e['clear'] for e in m['extraction']);assert not p.cad_objects
    assert svc().ready(svc().spatial.preview(q));a=q.cad_objects[0];features=a['timeline']['features'];f=next(f for f in features if f['label']=='Apertura v/USB');assert f['height']==pytest.approx(6.8);assert f['length']==pytest.approx(3.8);assert solid(a,{a['id']:a},{}).isValid()

def test_unconfirmed_port_and_tight_guide_skipped():
    p=fixture();p.components[0].ports[0].confirmed=False;r=svc().case(p,{**SETTINGS,'clearance':1});assert not r['mounting']['openings'];assert not r['mounting']['guides'];assert any('non confermate' in w for w in r['warnings'])

def test_cable_collision_and_clear_route():
    p=fixture();r=svc().case(p,{**SETTINGS,'cable_paths':[dict(name='libero',points=[(-19,4,10),(-13,4,10)],diameter=1,clearance=.2),dict(name='ostruito',points=[(-26,0,3),(-26,0,12)],diameter=1,clearance=.2)]});a,b=r['mounting']['cables'];assert a['clear'] and a['length_mm']==6;assert not b['clear'] and 'b' in b['obstacles'];assert not p.cad_objects

def test_stacked_extraction_blocked():
    p=fixture();p.instances[1].x=0;p.package_poses={'module:b':PackagePose(translation=(0,0,12))};r=svc().case(p,dict(check_extraction=True));a=next(e for e in r['mounting']['extraction'] if e['unit']=='module:v');assert not a['clear'] and 'b' in a['obstacles']

def test_python_and_assistant():
    p=fixture();b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];r=cad.preview_spatial_case(**SETTINGS);assert r['mounting']['guides'];assert not Project.model_validate(b.export()['project']).cad_objects;cad.generate_spatial_case(**SETTINGS);expected=svc().case(p,SETTINGS)['project'];assert ProjectFingerprint.state(Project.model_validate(b.export()['project']))==ProjectFingerprint.state(expected)
    proposal=AssistantProposal(draft=AssistantDraft(message='Case',operations=[dict(kind='generate_spatial_case',settings=SETTINGS)]),base_hash=ProjectFingerprint.base(p),instruction='Case',model='manual');out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert ProjectFingerprint.state(out)==ProjectFingerprint.state(expected)

def test_internal_port_no_external_opening():
    p=fixture();p.instances[0].internal_ports=['USB'];r=svc().case(p,SETTINGS);assert not r['mounting']['openings']

def test_blocked_port_and_unsupported_incline():
    p=fixture();p.instances[1].x=21;p.package_poses['module:b']=PackagePose(translation=(0,-5,12));r=svc().case(p,SETTINGS);assert not r['mounting']['openings'];assert any('corridoio ostruito' in w for w in r['warnings'])
    p=fixture();p.package_poses['module:v']=PackagePose(rotation=(45,0,0),translation=(0,0,18));r=svc().case(p,SETTINGS);assert 'module:v' not in r['mounting']['supports'] and not r['mounting']['guides'] and not r['mounting']['openings']
