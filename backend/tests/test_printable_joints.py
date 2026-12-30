from copy import deepcopy
import pytest
from forma.cad.model import create
from forma.cad.geometry import solid
from forma.cad.parametric import TimelineKernel
from forma.domain.models import Project
from forma.domain.joints import JointSettings, JointRequest
from forma.domain.mechanical import JointCommand
from forma.services.joints import JointService
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge
from forma.services.history import ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.enclosure import EnclosureService


def bodies():
    return Project(cad_objects=[create('box',dict(width=32,depth=24,height=8),(0,0,4),'Lower'),create('box',dict(width=32,depth=24,height=8),(45,0,4),'Upper')])


def command(p,**kw):
    return JointCommand(settings=JointSettings(lower_id=p.cad_objects[0]['id'],upper_id=p.cad_objects[1]['id'],**kw))


@pytest.mark.parametrize('kind',['peg','screw','tongue','trapezoid'])
def test_primitive_joint_exact_fit(kind):
    p=bodies();before=p.model_dump(mode='json');r=MechanicalService().execute(p,command(p,kind=kind,angle=31,diameter=4,depth=3,width=9,length=6))
    a,b=r.objects
    assert p.model_dump(mode='json')==before
    assert a['type']==b['type']=='parametric' and a['position']==[0,0,0] and b['position']==[45,0,0]
    sa,sb=[TimelineKernel.build(o['timeline']) for o in (a,b)]
    assert sa.isValid() and sb.isValid() and sa.intersect(sb.translate((0,0,8))).Volume()<1e-5
    assert r.joint_id in a['joint_recipes']
    if kind!='screw':assert sa.Volume()>32*24*8
    assert sb.Volume()<32*24*8
    assert a['joint_recipes'][r.joint_id]['kind']==kind


def test_paired_regeneration_preserves_other_joint_and_recipes():
    p=bodies();svc=MechanicalService();r=svc.execute(p,command(p,kind='tongue',x=-8,width=6,length=4))
    p.cad_objects=r.objects;first=r.joint_id
    r=svc.execute(p,command(p,kind='peg',x=8));second=r.joint_id;p.cad_objects=r.objects
    original=deepcopy(p.model_dump(mode='json'));r=svc.execute(p,command(p,kind='trapezoid',x=-8,width=7,length=4,clearance=.4,replace_joint_id=first))
    assert p.model_dump(mode='json')==original and r.joint_id==first
    assert all(len(o['timeline']['features'])==2 for o in r.objects)
    assert all(any(f['id'].startswith(second) for f in o['timeline']['features']) for o in r.objects)
    assert r.objects[0]['joint_recipes'][first]['clearance']==.4
    p.cad_objects=r.objects;assert Project.model_validate_json(p.model_dump_json()).cad_objects==p.cad_objects
    with pytest.raises(ValueError):svc.execute(p,command(p,kind='trapezoid',x=-8,width=40,replace_joint_id=first))
    assert len(p.cad_objects[0]['timeline']['features'])==2


def test_auto_and_script_llm_equivalence():
    p=bodies();c=command(p,kind='trapezoid',automatic=True,count=2,width=5,length=4,angle=20);svc=MechanicalService();r=svc.execute(p,c)
    assert all(len(o['timeline']['features'])==2 for o in r.objects)
    bridge=Bridge(p.model_dump(mode='json')['cad_objects'],'',p.model_dump(mode='json'));cad=bridge.install()['cad'];preset=cad.joint_preset(kind='trapezoid',automatic=True,count=2,width=5,length=4,angle=20);a,b=preset(*bridge.objects)
    assert bridge.export()['objects']==r.objects
    pr=AssistantProposal(draft=AssistantDraft(message='Joint',operations=[{'kind':'mechanical','command':c.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Joint',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,pr);assert out.cad_objects==r.objects
    cad.update_joint(a,b,r.joint_id,clearance=.35)
    assert cad.joint_recipes(a)[r.joint_id]['clearance']==.35


def test_conversion_preserves_base_and_rejects_bad_pair():
    from forma.cad.joints import JointKernel
    for o in [create('box',dict(width=32,depth=24,height=8),(3,4,5)),create('cylinder',dict(radius=15,height=8),(3,4,5)),create('extrusion',dict(points=[[-4,-3],[4,-3],[4,3],[-4,3]],height=8),(3,4,5))]:
        a=JointKernel.prepare(o);s,t=[solid(x,{}, {}) for x in (a,o)]
        assert abs(s.Volume()-t.Volume())<1e-5 and abs(s.intersect(t).Volume()-t.Volume())<1e-5
    p=bodies();r=MechanicalService().execute(p,command(p));p.cad_objects=r.objects
    p.cad_objects.append(create('box',dict(width=32,depth=24,height=8),(90,0,4)))
    with pytest.raises(ValueError,match='coppia'):JointService().generate(JointRequest(project=p,settings=JointSettings(lower_id=p.cad_objects[0]['id'],upper_id=p.cad_objects[2]['id'],replace_joint_id=r.joint_id)))
    p.cad_objects[0]['template_id']='fake'
    with pytest.raises(ValueError,match='autonomo'):JointKernel.prepare(p.cad_objects[0])
