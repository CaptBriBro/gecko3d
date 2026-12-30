import math
from copy import deepcopy
import pytest
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid,build,transform
from forma.cad.model import create,validate
from forma.cad.parametric import TimelineKernel
from forma.domain.models import Project
from forma.domain.access import FaceFastenerSettings
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.mechanical import MechanicalService
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint
from forma.services.enclosure import EnclosureService
from forma.services.templates import TemplateService
from forma.services.cad import CadService


def bridge():
    p=Project();b=Bridge([], '',p.model_dump(mode='json'));return b,b.install()['cad']
def shapes(objects):
    byid={o['id']:o for o in objects};cache={};return [solid(o,byid,cache) for o in objects]
def linked_hatch():
    b,cad=bridge();a=cad.box(4,100,80,location=(2,0,40));cad.face_hatch(a,point=(4,0,40),normal=(1,0,0),x_dir=(0,0,1));return b,cad,a

def test_side_fastener_rebuild_resize_and_template():
    b,cad=bridge();a=cad.box(30,25,8,location=(0,0,4));cad.face_fastener(a,point=(15,0,4),normal=(1,0,0),diameter=3,depth=2)
    o=b.export()['objects'][0];s=shapes([o])[0];expected=math.pi*(3.3/2)**2*2.15
    assert 6000-s.Volume()==pytest.approx(expected,abs=1e-5)
    # The hole moves with the +X plane when the base width changes.
    o=deepcopy(o);o['timeline']['profile']['width']=42;s=shapes([o])[0]
    assert 42*25*8-s.Volume()==pytest.approx(expected,abs=1e-5)
    assert not s.isInside(cq.Vector(20,0,4));assert s.isInside(cq.Vector(15,0,4))
    Template=cad.define_template(a,'SideMount');c=Template(width=42,location=(80,0,0));out=b.export()['objects'];assert all(s.isValid() for s in shapes(out))
    assert c.parameters['width']==42

@pytest.mark.parametrize('angle',[math.pi/2,math.pi/4])
def test_world_pick_rotated_primitive_preserves_pose(angle):
    b,cad=bridge();a=cad.box(20,30,8,location=(5,7,9));a.rotation_euler=(0,angle,0)
    before=b.export()['objects'][0];original=shapes([before])[0];normal=(math.sin(angle),0,math.cos(angle));point=tuple(x+4*y for x,y in zip((5,7,9),normal))
    cad.face_fastener(a,point=point,normal=normal,diameter=4,depth=2)
    after=shapes(b.export()['objects'])[0];expected=math.pi*2.15**2*2.15
    assert original.Volume()-after.Volume()==pytest.approx(expected,abs=1e-5)
    assert original.intersect(after).Volume()==pytest.approx(after.Volume(),abs=1e-5)
    assert not after.isInside(cq.Vector(*(x-y for x,y in zip(point,normal))))

def test_sloped_polygon_opening_and_invalid_face():
    b,cad=bridge();a=cad.parametric(profile={'kind':'polygon','points':[[-20,-20],[20,-20],[20,0],[0,20],[-20,20]]},height=20)
    n=(2**-.5,2**-.5,0);cad.face_opening(a,point=(10,10,10),normal=n,x_dir=(0,0,1),width=8,length=8,depth=2,through=False)
    o=b.export()['objects'][0];s=shapes([o])[0];assert s.isValid();assert not s.isInside(cq.Vector(9.5,9.5,10))
    with pytest.raises(ValueError):cad.face_opening(a,point=(0,0,0),normal=(0,0,1),width=3,length=3,depth=1)
    cylinder=cad.parametric(profile={"kind":"circle","radius":10},height=8)
    with pytest.raises(ValueError):cad.face_fastener(cylinder,point=(10,0,4),normal=(1,0,0))

def test_hatch_open_resize_and_move_linked_parts():
    b,cad,a=linked_hatch();original=b.export()['objects'];f=cad.face_features(a)[0];initial=shapes(original);assert len(initial)==3
    cad.update_face_feature(a,f['id'],layout='open');opened=b.export()['objects'];op=shapes(opened)
    assert [o['id'] for o in original]==[o['id'] for o in opened]
    panel_idx=next(i for i,o in enumerate(opened) if o.get('face_part_recipe',{}).get('role')=='panel')
    delta=op[panel_idx].BoundingBox().center-initial[panel_idx].BoundingBox().center
    assert delta.Length==pytest.approx(30.25,abs=1e-5)
    # Resizing the wall moves its positive X surface; changing host location moves every part.
    resized=deepcopy(opened);resized[0]['timeline']['profile']['width']=6
    # The actual wall depth must remain 4mm for the hatch: reject thick wall with blocked opening.
    with pytest.raises(ValueError):shapes(resized)
    resized=deepcopy(opened);resized[0]['timeline']['profile']['length']=120
    resized[0]['position'][2]+=10
    rs=shapes(resized);assert (rs[panel_idx].BoundingBox().center-op[panel_idx].BoundingBox().center).z==pytest.approx(10)
    assert all(v.isValid() for v in rs)
    cad.update_face_feature(a,f['id'],opening_width=40,stop='open');updated=b.export()['objects'];assert len(updated)==2
    assert updated[1]['id']==opened[panel_idx]['id'];assert all(v.isValid() for v in shapes(updated))
    with pytest.raises(ValueError):cad.define_template(a,'Dependent')
    cad.remove_face_feature(a,f['id']);assert len(b.export()['objects'])==1
    assert shapes(b.export()['objects'])[0].Volume()==pytest.approx(4*100*80)

def test_hatch_rollback_missing_reference_and_orphan():
    b,cad,a=linked_hatch();before=deepcopy(b.export()['objects']);f=cad.face_features(a)[0]
    with pytest.raises(ValueError):cad.update_face_feature(a,f['id'],opening_width=150)
    assert b.export()['objects']==before
    with pytest.raises(ValueError):validate(before[:-1])
    invalid=deepcopy(before);invalid[0]['timeline']['profile']['length']=20
    report=build(invalid);assert report['errors']
    with pytest.raises(ValueError):CadService().export(invalid,[invalid[1]['id']],'stl')

def test_face_command_equivalence():
    p=Project(cad_objects=[create('box',{'width':30,'depth':25,'height':8},(0,0,4))]);o=p.cad_objects[0]
    cmd=FaceFastenerSettings(object_id=o['id'],face={'point':(15,0,4),'normal':(1,0,0)},diameter=3,depth=2)
    expected=MechanicalService().execute(p,cmd)
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=b.install()['cad'];cad.face_fastener(o['id'],point=(15,0,4),normal=(1,0,0),diameter=3,depth=2)
    assert b.export()['objects']==expected.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Side pocket',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Side pocket',model='manual')
    result,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert result.cad_objects==expected.objects

def test_through_opening_on_side_and_incomplete_wall():
    b,cad=bridge();a=cad.parametric(profile={'kind':'rectangle','width':40,'length':48},height=32,features=[{'kind':'box_cut','width':32,'length':40,'height':30,'z':4}])
    with pytest.raises(ValueError):cad.face_opening(a,point=(20,0,16),normal=(1,0,0),x_dir=(0,1,0),width=16,length=10,depth=2)
    cad.face_opening(a,point=(20,0,16),normal=(1,0,0),x_dir=(0,1,0),width=16,length=10,depth=4)
    s=shapes(b.export()['objects'])[0];assert s.isValid();assert not s.isInside(cq.Vector(19,0,16));assert s.isInside(cq.Vector(19,9,16))

def test_hatch_rigid_transform_and_export():
    b,cad,a=linked_hatch();initial=b.export()['objects'];ss=shapes(initial);a.rotation_euler=(0,math.pi/4,0);a.location=(6,2,42)
    result=b.export()['objects'];rr=shapes(result)
    assert all(v.isValid() for v in rr)
    for i in range(len(ss)):
        assert rr[i].Volume()==pytest.approx(ss[i].Volume(),abs=1e-5)
    assert len(CadService().export(result,[result[1]['id']],'stl'))>100
    with pytest.raises(ValueError):cad.split(result[1]['id'],bed_x=20,bed_y=20,bed_z=20)
