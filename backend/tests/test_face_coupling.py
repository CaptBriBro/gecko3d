import math
from copy import deepcopy
import pytest
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid
from forma.cad.model import create,validate
from forma.domain.models import Project
from forma.domain.access import FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings
from forma.services.mechanical import MechanicalService
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint


def shapes(objs):
    byid={o['id']:o for o in objs};cache={};return [solid(o,byid,cache) for o in objs]

def boxes():
    p=Project();a=create('box',dict(width=30,depth=30,height=12),(0,0,6));b=create('box',dict(width=30,depth=30,height=12),(60,0,6));p.cad_objects=[a,b]
    return p,dict(first_id=a['id'],second_id=b['id'],first_face=dict(point=(15,0,6),normal=(1,0,0),x_dir=(0,0,1)),second_face=dict(point=(60,0,12),normal=(0,0,1),x_dir=(1,0,0)))

@pytest.mark.parametrize('style',['peg','tongue','trapezoid','magnet','screw'])
def test_two_oriented_faces(style):
    p,args=boxes();r=MechanicalService().execute(p,FaceCoupleSettings(**args,style=style,diameter=4,width=6,length=5,depth=2,wall_b=12));a,b=shapes(r.objects)
    assert a.isValid() and b.isValid() and a.intersect(b).Volume()<1e-5
    assert r.objects[1]['position']!=p.cad_objects[1]['position']
    assert r.objects[1]['rotation']!=[0,0,0]
    assert {o['id'] for o in r.objects}=={o['id'] for o in p.cad_objects}
    assert Project.model_validate({**p.model_dump(),'cad_objects':r.objects})
    assert p.cad_objects[0]['type']=='box'
    if style=='magnet':assert a.Volume()<10800 and b.Volume()<10800
    if style=='screw':assert not b.isInside(cq.Vector(20,0,6))

def test_update_realign_remove_and_atomic():
    p,args=boxes();s=MechanicalService();r=s.execute(p,FaceCoupleSettings(**args,depth=2,diameter=4));p.cad_objects=r.objects
    ids=[o['timeline']['features'][-1]['id'] for o in r.objects]
    p.cad_objects[0]['timeline']['profile']['width']=36
    q=s.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'diameter':5,'clearance':.4,'separation':12}))
    assert [o['timeline']['features'][-1]['id'] for o in q.objects]==ids
    assert q.objects[1]['position'][0]-r.objects[1]['position'][0]==pytest.approx(15)
    p.cad_objects=q.objects;original=deepcopy(p.cad_objects)
    with pytest.raises(ValueError):s.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'diameter':40}))
    assert p.cad_objects==original
    with pytest.raises(ValueError):validate([p.cad_objects[0]])
    x=s.execute(p,FaceCoupleRemoveSettings(coupling_id=r.joint_id));assert not any(o['timeline']['features'] for o in x.objects)

def portal_scene():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad']
    def shell(x):return cad.parametric(profile=dict(kind='rectangle',width=48,length=50),height=34,features=[dict(kind='box_cut',width=38,length=40,z=5,height=30)],location=(x,0,0))
    a,c=shell(0),shell(80)
    kwargs=dict(first_face=dict(point=(24,0,18),normal=(1,0,0),x_dir=(0,1,0)),second_face=dict(point=(56,0,18),normal=(-1,0,0),x_dir=(0,1,0)),style='portal',width=16,length=12,depth=2,wall_a=5,wall_b=5)
    return b,cad,a,c,kwargs

def test_portal_and_script():
    b,cad,a,c,kwargs=portal_scene();cad.face_couple(a,c,**kwargs);cid=cad.face_couplings(a)[0]['coupling_id'];objs=b.export()['objects'];aa,bb=shapes(objs)
    probe=cq.Solid.makeBox(11,15,11,cq.Vector(18,-7.5,12.5))
    assert aa.intersect(probe).Volume()<1e-5 and bb.intersect(probe).Volume()<1e-5
    assert aa.intersect(bb).Volume()<1e-5
    cad.update_face_coupling(cid,separation=10);a1,b1=shapes(b.export()['objects']);assert a1.intersect(b1).Volume()<1e-5
    cad.remove_face_coupling(cid);assert not cad.face_couplings(a)

def test_reject_bad_surface_and_thin_wall():
    p,args=boxes();s=MechanicalService()
    with pytest.raises(ValueError):s.execute(p,FaceCoupleSettings(**{**args,'first_face':dict(point=(14,0,6),normal=(1,0,0))}))
    with pytest.raises(ValueError):s.execute(p,FaceCoupleSettings(**args,style='magnet',diameter=30))
    b,cad,a,c,kwargs=portal_scene()
    with pytest.raises(ValueError):cad.face_couple(a,c,**{**kwargs,'depth':5})

def test_reusable_preset():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];a=cad.box(30,30,12,location=(0,0,6));c=cad.box(30,30,12,location=(60,0,6))
    joint=cad.face_coupling_preset(style='trapezoid',width=6,length=5,depth=2)
    other=joint.copy(clearance=.4);assert joint.defaults['clearance']==.25
    other(a,c,dict(point=(15,0,6),normal=(1,0,0)),dict(point=(60,0,12),normal=(0,0,1)))
    assert cad.face_couplings(a)[0]['clearance']==.4

def test_structured_proposal_matches_python_and_service():
    from forma.services.enclosure import EnclosureService
    p,args=boxes();cmd=FaceCoupleSettings(**args,style='tongue',width=6,length=5,depth=2)
    expected=MechanicalService().execute(p,cmd)
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=b.install()['cad']
    cad.face_couple(args['first_id'],args['second_id'],args['first_face'],args['second_face'],style='tongue',width=6,length=5,depth=2)
    assert b.export()['objects']==expected.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Paired faces',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Paired faces',model='manual')
    result,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert result.cad_objects==expected.objects
