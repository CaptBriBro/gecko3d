"""Explicit planar reference repair, never against the final solid."""
from copy import deepcopy
import math
import pytest
from pydantic import TypeAdapter
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.mechanical import FaceRebindSettings,MechanicalCommand
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService


def scene():
    bridge=Bridge([], '');cad=bridge.install()['cad']
    body=cad.parametric(dict(kind='rectangle',width=20,length=10),height=2,features=[dict(kind='box_add',x=-5,y=0,z=2,width=4,length=4,height=2)])
    cad.advanced_cad(body,dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2),face=dict(point=(-5,0,4),normal=(0,0,1)))
    return bridge,cad,body


def broken():
    bridge,_,_=scene();o=deepcopy(bridge.export()['objects'][0]);o['timeline']['features'][0]['enabled']=False
    return Project(cad_objects=[o]),o['id'],o['timeline']['features'][1]['id']


def cmd(oid,fid,point=(3,0,2),normal=(0,0,1)):
    return FaceRebindSettings(object_id=oid,feature_id=fid,face=dict(point=point,normal=normal))


def test_repair_broken_reference():
    p,oid,fid=broken();before=p.model_dump(mode='json');service=MechanicalService()
    with pytest.raises(ValueError):CadService().measure(p.cad_objects,oid)
    preview=service.rebind_preview(p,oid,fid)
    assert preview['meshes'][0]['id']==oid and not preview['errors']
    r=service.execute(p,cmd(oid,fid));assert p.model_dump(mode='json')==before
    new=r.objects[0];old=p.cad_objects[0];assert new['id']==oid
    assert new['timeline']['features'][0]==old['timeline']['features'][0]
    a,b=new['timeline']['features'][1],old['timeline']['features'][1]
    assert a['id']==fid and a['face_reference']!=b['face_reference']
    assert {k:v for k,v in a.items() if k!='face_reference'}=={k:v for k,v in b.items() if k!='face_reference'}
    assert CadService().measure(r.objects,oid)['volume_mm3']==pytest.approx(400-.5*math.pi)


@pytest.mark.parametrize('point,normal',[((0,0,1),(0,0,1)),((3,0,2),(0,0,-1)),((99,0,2),(0,0,1))])
def test_invalid_pick_no_mutation(point,normal):
    p,oid,fid=broken();before=p.model_dump(mode='json')
    with pytest.raises(ValueError):MechanicalService().execute(p,cmd(oid,fid,point,normal))
    assert p.model_dump(mode='json')==before


def test_prefix_not_final_mesh():
    bridge,cad,body=scene();o=deepcopy(bridge.export()['objects'][0]);fid=o['timeline']['features'][1]['id']
    # The center of the original through-hole is absent from the final face.
    p=Project(cad_objects=[o]);r=MechanicalService().execute(p,cmd(o['id'],fid,(-5,0,4)))
    assert CadService().measure(r.objects,o['id'])['volume_mm3']==pytest.approx(432-.5*math.pi)


@pytest.mark.parametrize('which',['missing','plain','disabled','managed','scaled'])
def test_reject_unsupported_target(which):
    p,oid,fid=broken();o=p.cad_objects[0]
    if which=='missing':fid='missing'
    elif which=='plain':fid=o['timeline']['features'][0]['id']
    elif which=='disabled':o['timeline']['features'][1]['enabled']=False
    elif which=='managed':o['generated_group']='enclosure'
    else:o['scale']=[2,1,1]
    with pytest.raises(ValueError):MechanicalService().rebind_preview(p,oid,fid)
    with pytest.raises(ValueError):MechanicalService().execute(p,cmd(oid,fid))


def test_downstream_invalid_rolls_back():
    p,oid,fid=broken();o=p.cad_objects[0]
    o['timeline']['features'].append(dict(id='later',kind='oriented_extrude_cut',section=dict(plane=dict(origin=(50,0,0)),profile=dict(kind='circle',radius=1)),height=2))
    before=p.model_dump(mode='json')
    assert MechanicalService().rebind_preview(p,oid,fid)['meshes']
    with pytest.raises(ValueError):MechanicalService().execute(p,cmd(oid,fid))
    assert p.model_dump(mode='json')==before


def test_python_and_command_schema():
    bridge,cad,body=scene();fid=bridge.export()['objects'][0]['timeline']['features'][1]['id']
    assert cad.preview_face_rebind(body,fid)['meshes']
    obj=cad.rebind_face(body,fid,dict(point=(-5.8,0,4),normal=(0,0,1)))
    assert obj.id==body.id
    assert TypeAdapter(MechanicalCommand).validate_python(cmd(body.id,fid).model_dump()).kind=='face_rebind'


def test_rotated_translated_prefix_pick():
    p,oid,fid=broken();o=p.cad_objects[0];o['rotation']=[0,0,math.pi/2];o['position']=[10,20,5]
    r=MechanicalService().execute(p,cmd(oid,fid,(10,23,7)))
    ref=r.objects[0]['timeline']['features'][1]['face_reference']
    assert ref['anchor']['uv']==pytest.approx([.65,.5])
    assert CadService().measure(r.objects,oid)['volume_mm3']==pytest.approx(400-.5*math.pi)


def test_pattern_keeps_source_id_and_rebuilds():
    p,oid,fid=broken();o=p.cad_objects[0]
    o['timeline']['features'].append(dict(id='replica',kind='feature_pattern',source_id=fid,mode='linear',vector=(3,0,0),count=2))
    r=MechanicalService().execute(p,cmd(oid,fid,(0,0,2)))
    assert r.objects[0]['timeline']['features'][2]['source_id']==fid
    assert CadService().measure(r.objects,oid)['volume_mm3']==pytest.approx(400-math.pi)
    before=p.model_dump(mode='json')
    with pytest.raises(ValueError):MechanicalService().execute(p,cmd(oid,fid,(8,0,2)))
    assert p.model_dump(mode='json')==before
