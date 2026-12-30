import pytest
from copy import deepcopy
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid
from forma.cad.model import validate
from forma.domain.models import Project
from forma.domain.access import FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings
from forma.services.mechanical import MechanicalService
from forma.services.assistant import ProjectPatchEngine
from forma.services.enclosure import EnclosureService
from forma.services.history import ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.cad.model import create

def scene(style):
    p=Project();a=create('box',dict(width=30,depth=30,height=12),(0,0,6));b=create('box',dict(width=30,depth=30,height=12),(60,0,6));p.cad_objects=[a,b]
    cmd=FaceCoupleSettings(first_id=a['id'],second_id=b['id'],first_face=dict(point=(0,0,12),normal=(0,0,1),x_dir=(1,0,0)),second_face=dict(point=(60,0,12),normal=(0,0,1),x_dir=(1,0,0)),style=style,width=16 if style=='hinge' else 10,length=15 if style=='hinge' else 2 if style=='snap' else 6,depth=8 if style=='snap' else 2,diameter=3,collar=1,clearance=.25)
    return p,cmd

def shapes(objs):
    byid={o['id']:o for o in objs};cache={};return [solid(o,byid,cache) for o in objs]

def valid(objs):
    ss=shapes(objs);assert all(s.isValid() and len(s.Solids())==1 for s in ss)
    assert all(a.intersect(b).Volume()<1e-5 for i,a in enumerate(ss) for b in ss[i+1:]);return ss

@pytest.mark.parametrize('style',['dovetail','snap','gasket','hinge'])
def test_advanced_styles(style):
    p,cmd=scene(style);s=MechanicalService();r=s.execute(p,cmd);ss=valid(r.objects)
    assert len(ss)==(3 if style=='hinge' else 2)
    assert p.cad_objects[0]['type']=='box'
    assert Project.model_validate({**p.model_dump(),'cad_objects':r.objects})
    if style=='dovetail':
        assert ss[0].intersect(ss[1].translate((0,0,1))).Volume()>1e-3
        p.cad_objects=r.objects;q=s.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'separation':21}));valid(q.objects)
    if style=='snap':
        assert any(ss[0].intersect(ss[1].translate((0,0,z))).Volume()>1e-3 for z in (1,2,3,4,5))
        assert any('flessione' in w for w in r.warnings)
    if style=='gasket':
        assert ss[0].Volume()==pytest.approx(10800-((12*8)-(10*6))*2)
        assert ss[1].Volume()==pytest.approx(10800)
    if style=='hinge':
        p.cad_objects=r.objects
        q=s.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'angle':47}));valid(q.objects)
        assert q.objects[2]['id']==r.objects[2]['id'] and q.objects[1]['rotation']!=r.objects[1]['rotation']
        with pytest.raises(ValueError):validate(q.objects[:2])
        p.cad_objects=q.objects;x=s.execute(p,FaceCoupleRemoveSettings(coupling_id=r.joint_id));assert len(x.objects)==2
        assert all(not o['timeline']['features'] for o in x.objects)

@pytest.mark.parametrize('style',['hinge','dovetail','snap','gasket'])
def test_atomic_bad_dimensions(style):
    p,cmd=scene(style);old=deepcopy(p.cad_objects)
    changes={'length':12} if style=='hinge' else {'length':35}
    with pytest.raises(ValueError):MechanicalService().execute(p,FaceCoupleSettings.model_validate({**cmd.model_dump(),**changes}))
    assert p.cad_objects==old

def test_hinge_structured_service_python_and_update_legacy():
    p,cmd=scene('hinge');expected=MechanicalService().execute(p,cmd)
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=b.install()['cad']
    args=cmd.model_dump(mode='json',exclude={'kind','first_id','second_id','first_face','second_face'})
    cad.face_couple(cmd.first_id,cmd.second_id,cmd.first_face.model_dump(),cmd.second_face.model_dump(),**args)
    assert b.export()['objects']==expected.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Hinge',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Hinge',model='manual')
    result,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert result.cad_objects==expected.objects
    p,cmd=scene('gasket');r=MechanicalService().execute(p,cmd);p.cad_objects=r.objects
    for o in p.cad_objects:o['timeline']['features'][-1].pop('angle')
    q=MechanicalService().execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'depth':1.5}));valid(q.objects)

def test_hinge_different_world_faces():
    p,cmd=scene('hinge')
    # A has a vertical mating face; B starts with a horizontal face.
    p.cad_objects[0]['params']['height']=30
    p.cad_objects[0]['position']=[0,0,15]
    cmd=FaceCoupleSettings.model_validate({**cmd.model_dump(),'first_face':dict(point=(15,0,15),normal=(1,0,0),x_dir=(0,0,1)),'angle':45})
    r=MechanicalService().execute(p,cmd);valid(r.objects)
    assert len(r.printable_ids)==3
