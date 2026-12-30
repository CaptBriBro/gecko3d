import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.mechanical import GearSettings,MotorMountSettings,IrisSettings,SplitSettings,JointCommand
from forma.domain.joints import JointSettings
from forma.domain.placement import PlacementSettings
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.services.placement import PlacementService
from forma.services.layout import LayoutService
from forma.services.electronics import CircuitService
from forma.cad.geometry import solid,build
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal

@pytest.mark.parametrize('command,n',[(GearSettings(),1),(GearSettings(style='pair'),2),(GearSettings(style='rack'),1),(MotorMountSettings(),1),(IrisSettings(),28)])
def test_mechanisms(command,n):
    p=Project();svc=MechanicalService();r=svc.execute(p,command);assert len(r.printable_ids)==n
    assert r==svc.execute(p,command)
    assert not build(r.objects)['errors']
    for o in r.objects:
        shape=solid(o,{},{});assert shape.isValid() and len(shape.Solids())==1
    if isinstance(command,GearSettings) and command.style=='pair':
        a,b=r.objects;assert solid(a,{},{}).intersect(solid(b,{},{})).Volume()<1e-5

def test_split_two_axes_and_stale():
    p=Project(cad_objects=[create('box',dict(width=280,depth=65,height=24),(0,0,12))]);s=p.cad_objects[0]
    result=MechanicalService().execute(p,SplitSettings(object_id=s['id'],bed_x=150,bed_y=50,bed_z=100,pins_per_seam=1))
    assert not result.objects[0]['visible'] and len([o for o in result.objects if o['type']=='split_piece'])==4
    byid={o['id']:o for o in result.objects};cache={}
    for o in result.objects[1:]:
        sh=solid(o,byid,cache);b=sh.BoundingBox();assert sh.isValid() and b.xlen<=146.001 and b.ylen<=46.001 and b.zlen<=96.001
        assert CadService().export(result.objects,[o['id']],'stl')
    result.objects[0]['params']['width']=281;assert build(result.objects)['errors']

def test_split_insufficient_material():
    p=Project(cad_objects=[create('box',dict(width=280,depth=2,height=2))]);s=p.cad_objects[0]
    with pytest.raises(ValueError,match='materiale insufficiente'):MechanicalService().execute(p,SplitSettings(object_id=s['id']))

def test_automatic_joint_and_python_ai_equivalence():
    def body(x):
        o=create('parametric',{},(x,0,0));o['timeline']={'profile':{'kind':'rectangle','width':30,'length':20},'height':8,'features':[]};return o
    p=Project(cad_objects=[body(0),body(40)]);a,b=p.cad_objects
    c=JointCommand(settings=JointSettings(lower_id=a['id'],upper_id=b['id'],automatic=True,count=2));manual=MechanicalService().execute(p,c)
    assert all(len(o['timeline']['features'])==2 for o in manual.objects)
    bridge=Bridge(p.model_dump(mode='json')['cad_objects'],'',p.model_dump(mode='json'));scope=bridge.install();scope['cad'].joint(*bridge.objects,automatic=True,count=2)
    assert bridge.export()['objects']==manual.objects
    pr=AssistantProposal(draft=AssistantDraft(message='Joint',operations=[{'kind':'mechanical','command':c.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Joint',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,pr);assert out.cad_objects==manual.objects

def test_connected_two_carriers_stack():
    cs=[]
    for name,w,l,x in [('A',32,25,-14.5),('B',12,10,4.5)]:
        fp=Footprint(name=name,filename=name+'.kicad_mod',width=w,length=l,origin=[0,0],pads=[FootprintPad(number='1',kind='thru_hole',shape='circle',x=x,y=0,width=1.6,length=1.6,drill=[.8],layers=['*.Cu'])])
        cs.append(Component(id=name,name=name,width=w,length=l,height=3,pins=[Pin(number='1',name='SIG',kind='passive',x=x,y=0)],footprint=fp,verified=True))
    p=Project(package_mode=True,components=cs,instances=[Instance(id=c.id,label=c.name,component_id=c.id,carrier=c.id,cable_pins=['1']) for c in cs],nets=[Net(name='SIG',endpoints=[Endpoint(instance_id=c.id,pin='1') for c in cs])]);p.enclosure.retention=True;p.enclosure.clearance=.8
    svc=PlacementService(LayoutService(CircuitService()));settings=PlacementSettings(allow_stack=True,vertical_gap=8,max_width=50,max_length=40,max_height=50);r=svc.optimize(p,settings);c=r.candidates[0]
    assert c.metrics.levels==2 and c.metrics.fits and c.metrics.errors==c.metrics.unrouted==0
    assert len(c.layout.carriers)==2 and len({c.bounds.bottom_z for c in c.layout.carriers})==2
    assert any(len({v[2] for v in connection.points})>1 for connection in c.layout.connections)
    case=EnclosureService().generate(c.project);assert not build(case['objects'])['errors']
    return None

def test_iris_group_recipe_assembly_and_regeneration():
    p=Project();svc=MechanicalService();r=svc.execute(p,IrisSettings(layout='assembly'))
    assert len(r.printable_ids)==28
    assert len({o['mechanical_group'] for o in r.objects})==1
    assert {o['mechanical_role'] for o in r.objects}=={'base','guide','driver','keeper','blade','pivot','follower','spacer'}
    driver=next(o for o in r.objects if o['mechanical_role']=='driver')
    assert len([f for f in driver['timeline']['features'] if f['kind']=='polygon_cut'])==6
    assert all(o['position']==o['assembly_pose']['position'] for o in r.objects)
    p.cad_objects=r.objects+[create('box',dict(width=2,depth=2,height=2),(150,0,1),'Independent')]
    group=r.objects[0]['mechanical_group'];new=svc.execute(p,IrisSettings(blades=5,replace_group=group,layout='exploded'))
    assert len(new.printable_ids)==24 and len(new.objects)==25 and new.objects[0]['name']=='Independent'
    assert not build(new.objects)['errors']
    assert all(o.get('mechanical_group')!=group for o in new.objects)
    assert all(o.get('mechanical_recipe',{}).get('replace_group') is None for o in new.objects)
