import pytest
from copy import deepcopy
from pydantic import TypeAdapter
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from forma.services.templates import TemplateService
from forma.services.interference import InterferenceService

adapter=TypeAdapter(TemplateCommand); service=TemplateService()
def cmd(p,kind,**kw):return service.execute(p,adapter.validate_python(dict(kind=kind,**kw)))[0]
def instance(p,name):return next(i for i in p.cad_assembly_instances if i.name==name)
def row(p,name):return next(o for o in p.cad_objects if o['id']==instance(p,name).members[0])
def fixture():
    a=create('box',dict(width=8,depth=4,height=4),(-100,0,0),'Master')
    p=Project(cad_objects=[a]);p=cmd(p,'assembly_define',name='Part',object_ids=[a['id']])
    for name,loc in [('Fixed',(0,0,0)),('Driver',(20,0,0)),('Follower',(45,0,0))]:
        p=cmd(p,'assembly_instantiate',template='Part',name=name,location=loc)
    return p

def joint(p,name,**kwargs):return cmd(p,'assembly_revolute_define',instance=name,parent='Fixed',**kwargs)

def test_offcenter_rotation_and_regeneration():
    p=joint(fixture(),'Driver',pivot=(0,0,0),minimum=-90,maximum=90)
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=90)
    assert instance(p,'Driver').location==pytest.approx((0,20,0))
    assert row(p,'Driver')['rotation'][2]==pytest.approx(1.57079632679)
    o=row(p,'Driver');s=solid(o,{o['id']:o},{})
    assert s.BoundingBox().xlen==pytest.approx(4);assert s.BoundingBox().ylen==pytest.approx(8)
    p=cmd(p,'assembly_update',instance='Driver',values={'m1_width':12})
    o=row(p,'Driver');s=solid(o,{o['id']:o},{})
    assert s.BoundingBox().ylen==pytest.approx(12)
    p=cmd(p,'assembly_update',instance='Fixed',location=(10,5,0))
    assert instance(p,'Driver').location==pytest.approx((10,25,0))
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=0)
    assert row(p,'Driver')['position']==pytest.approx((30,5,0))
    assert row(p,'Driver')['rotation']==[0,0,0]
    assert Project.model_validate_json(p.model_dump_json())==p
    with pytest.raises(ValueError):cmd(p,'assembly_revolute_set',instance='Driver',angle=91)
    with pytest.raises(ValueError):cmd(p,'assembly_attach',instance='Follower',parent='Driver')
    p=cmd(p,'assembly_revolute_release',instance='Driver');assert instance(p,'Driver').revolute is None

def test_gear_ratio_atomic_limits_and_sweep():
    p=joint(fixture(),'Driver',minimum=-180,maximum=180);p=joint(p,'Follower',minimum=-60,maximum=60)
    p=cmd(p,'assembly_gear_couple',instance='Follower',driver='Driver',driver_teeth=20,driven_teeth=40)
    before=p.model_dump_json()
    r=service.sweep(p,'Driver',5);assert r['unit']=='deg' and not r['continuous'] and not r['complete']
    assert [s['error'] is not None for s in r['samples']]==[True,False,False,False,True]
    assert p.model_dump_json()==before
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=90)
    assert instance(p,'Follower').revolute.angle==-45
    assert row(p,'Follower')['rotation'][2]==pytest.approx(-.7853981634)
    before=p.model_dump_json()
    with pytest.raises(ValueError):cmd(p,'assembly_revolute_set',instance='Driver',angle=180)
    assert p.model_dump_json()==before
    with pytest.raises(ValueError):cmd(p,'assembly_revolute_set',instance='Follower',angle=0)
    with pytest.raises(ValueError):cmd(p,'assembly_delete',instance='Driver')
    with pytest.raises(ValueError):cmd(p,'assembly_gear_couple',instance='Driver',driver='Follower',driver_teeth=40,driven_teeth=20)
    p=cmd(p,'assembly_gear_uncouple',instance='Follower');p=cmd(p,'assembly_gear_couple',instance='Follower',driver='Driver',driver_teeth=20,driven_teeth=40,internal=True)
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=120)
    assert instance(p,'Follower').revolute.angle==-30 # phase at coupling retained

def test_clearance_separate_touch_and_hole():
    a=create('box',dict(width=10,depth=10,height=10),name='A');b=create('box',dict(width=10,depth=10,height=10),(10.2,0,0),'B')
    checker=InterferenceService();assert not checker.check([a,b]).issues
    r=checker.check([a,b],minimum_clearance=.3);assert r.complete and r.issues[0].status=='clearance';assert r.issues[0].distance_mm==pytest.approx(.2)
    b['position'][0]=10;assert checker.check([a,b],minimum_clearance=.1).issues[0].distance_mm==pytest.approx(0)
    b['position'][0]=9;assert checker.check([a,b],minimum_clearance=.1).issues[0].status=='intersection'
    tool=create('cylinder',dict(radius=2,height=12));tool['visible']=False;a['cuts']=[tool['id']]
    pin=create('cylinder',dict(radius=1.8,height=10));r=checker.check([a,tool,pin],minimum_clearance=.25)
    assert r.issues[0].distance_mm==pytest.approx(.2)
    assert not checker.check([a,tool,pin],minimum_clearance=.15).issues

def test_python_and_llm_parity():
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=fixture();command=dict(kind='assembly_revolute_define',instance='Driver',parent='Fixed',pivot=[0,0,0],minimum=-90,maximum=90)
    direct,_=service.execute(p,adapter.validate_python(command))
    proposal=AssistantProposal.model_validate({'draft':{'message':'Rotate','operations':[{'kind':'template','command':command}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Rotate','model':'manual'});ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install()
    exec('a=cad.assembly_instance("Fixed")\nb=cad.assembly_instance("Driver")\nb.constrain_revolute(a,pivot=(0,0,0),minimum=-90,maximum=90)\nb.rotate_to(90)\nassert b.revolute["angle"]==90\nassert b.sweep(steps=3,minimum_clearance=.25)["unit"]=="deg"\nassert cad.check_interferences(minimum_clearance=.25)["minimum_clearance_mm"]==.25',scope)
    assert instance(Project.model_validate(b.export()['project']),'Driver').location==pytest.approx((0,20,0))
