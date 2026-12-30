import math
from copy import deepcopy
import pytest
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project
from forma.domain.mechanical import SketchUpdateSettings
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService
from test_sketch_constraints import POINTS,C


def change(width):
    return [dict(c,value=width) if c['kind']=='length' and c['a']==0 else c for c in C]


def body():
    o=create('parametric');o['timeline']=dict(profile=dict(kind='polygon',points=POINTS,constraints=C),height=2,features=[])
    return o


def test_update_keeps_identity_and_original():
    o=body();p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    r=MechanicalService().execute(p,SketchUpdateSettings(object_id=o['id'],constraints=change(20)))
    assert p.model_dump(mode='json')==before
    assert r.objects[0]['id']==o['id']
    assert CadService().measure(r.objects,o['id'])['volume_mm3']==pytest.approx(200)


def test_conflict_does_not_change_project():
    o=body();p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    with pytest.raises(ValueError):
        MechanicalService().execute(p,SketchUpdateSettings(object_id=o['id'],constraints=C+[dict(kind='length',a=0,value=20)]))
    assert p.model_dump(mode='json')==before


def test_managed_body_rejected():
    o=body();o['generated_group']='enclosure';p=Project(cad_objects=[o])
    with pytest.raises(ValueError,match='autonomo'):
        MechanicalService().execute(p,SketchUpdateSettings(object_id=o['id'],constraints=change(20)))


def test_python_update():
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(dict(kind='polygon',points=POINTS,constraints=C),height=2)
    new=cad.update_sketch(o,change(20));assert new.id==o.id
    assert cad.measure(o)['volume_mm3']==pytest.approx(200)


def test_failed_downstream_keeps_project():
    o=body();o['timeline']['features']=[dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=(8,2,0)),profile=dict(kind='circle',radius=1)),height=2)]
    p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    with pytest.raises(ValueError):
        MechanicalService().execute(p,SketchUpdateSettings(object_id=o['id'],constraints=change(4)))
    assert p.model_dump(mode='json')==before


def test_angles_box():
    o=create('box',dict(width=2,depth=3,height=4));r=CadService().measure_faces([o],o['id'])
    assert len(r['faces'])==6 and len(r['angles'])==15
    assert sorted(round(a['normal_angle_deg']) for a in r['angles'])==[90]*12+[180]*3
    assert sorted(round(a['plane_angle_deg']) for a in r['angles'])==[0]*3+[90]*12


def test_angles_world_rotation():
    a=create('box');b=create('box');b['rotation']=[0,0,math.pi/4]
    r=CadService().measure_faces([a,b],a['id'],b['id'])
    assert any(v['normal_angle_deg']==pytest.approx(45) for v in r['angles'])
    assert any(v['normal_angle_deg']==pytest.approx(135) for v in r['angles'])


def test_curved_faces_excluded():
    a=create('cylinder');r=CadService().measure_faces([a],a['id'])
    assert len(r['faces'])==2 and len(r['angles'])==1
    assert r['angles'][0]['normal_angle_deg']==pytest.approx(180)


def test_associative_cut_tracks_resized_face():
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(dict(kind='polygon',points=POINTS,constraints=C),height=2)
    feature=dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2)
    cad.advanced_cad(o,feature,face=dict(point=(5,2.5,2),normal=(0,0,1),x_dir=(1,0,0)))
    assert cad.measure(o)['volume_mm3']==pytest.approx(100-.5*math.pi)
    r=cad.update_sketch(o,change(20));assert r.id==o.id
    assert cad.measure(o)['volume_mm3']==pytest.approx(200-.5*math.pi)
    f=bridge.export()['objects'][0]['timeline']['features'][0]
    assert f['face_reference']['fractions']==pytest.approx([.5,.5,1])


def test_associative_add_on_translated_body():
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(dict(kind='rectangle',width=10,length=6),height=2,location=(3,4,0))
    feature=dict(kind='oriented_extrude_add',section=dict(profile=dict(kind='circle',radius=1)),height=2)
    cad.advanced_cad(o,feature,face=dict(point=(3,4,2),normal=(0,0,1)))
    assert cad.measure(o)['volume_mm3']==pytest.approx(120+2*math.pi)


def test_associative_invalid_pick():
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(dict(kind='rectangle',width=10,length=6),height=2)
    before=deepcopy(bridge.export()['objects'])
    feature=dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=1)),height=2)
    with pytest.raises(ValueError):cad.advanced_cad(o,feature,face=dict(point=(0,0,1),normal=(0,0,1)))
    assert bridge.export()['objects']==before

@pytest.mark.parametrize('key,value',[('reference_kind','electronics'),('joint_recipes',{'joint':{'lower_id':'x','upper_id':'y'}}),('generated_group','case')])
def test_advanced_rejects_managed_body(key,value):
    from forma.domain.mechanical import AdvancedCadSettings
    o=body();o[key]=value;p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    cmd=AdvancedCadSettings(object_id=o['id'],feature=dict(kind='oriented_extrude_add',section=dict(profile=dict(kind='circle',radius=1),plane=dict(origin=(5,2.5,2))),height=1))
    with pytest.raises(ValueError,match='autonomo'):MechanicalService().execute(p,cmd)
    assert p.model_dump(mode='json')==before


def test_both_commands_reject_joint_partner():
    from forma.domain.mechanical import AdvancedCadSettings
    o=body();a=body();a['joint_recipes']={'j':dict(lower_id=a['id'],upper_id=o['id'])};p=Project(cad_objects=[a,o])
    commands=[SketchUpdateSettings(object_id=o['id'],constraints=change(20)),AdvancedCadSettings(object_id=o['id'],feature=dict(kind='oriented_extrude_add',section=dict(profile=dict(kind='circle',radius=1)),height=1))]
    for cmd in commands:
        with pytest.raises(ValueError,match='autonomo'):MechanicalService().execute(p,cmd)


def test_removing_constraints_preserves_solved_geometry():
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(dict(kind='polygon',points=POINTS,constraints=C),height=2)
    cad.update_sketch(o,[])
    assert cad.measure(o)['volume_mm3']==pytest.approx(100)
    assert not bridge.export()['objects'][0]['timeline']['profile']['constraints']


def test_reference_missing_after_upstream_change():
    from forma.cad.parametric import TimelineKernel
    o=body();o['timeline']['features']=[dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2,face_reference=dict(fractions=(.5,.5,.5),normal=(0,0,1),x_dir=(1,0,0)))]
    with pytest.raises(ValueError,match='Faccia spostata'):
        TimelineKernel.build(o['timeline'])
