import pytest
from forma.cad.access import AccessKernel as K
from forma.cad.parametric import TimelineKernel
from forma.domain.access import HatchSettings,PortalSettings,FastenerSettings,MountHatchSettings,CoupleBoxesSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.enclosure import EnclosureService
from forma.services.history import ProjectFingerprint


def test_hatch_travel():
    s=HatchSettings();p,_=K.hatch(s);a,b,c=map(K.shape,p)
    assert all(v.isValid() and len(v.Solids())==1 for v in (a,b,c))
    travel=s.opening_length+s.overlap+s.clearance
    for i in range(9):
        q=b.translate((0,travel*i/8,0));assert a.intersect(q).Volume()<1e-5 and c.intersect(q).Volume()<1e-5
    assert a.intersect(b.translate((0,travel+2,0))).Volume()>1
    assert c.intersect(b.translate((0,-2,0))).Volume()>1
    with pytest.raises(ValueError):K.hatch(HatchSettings(overlap=3))

def test_portal_passage():
    import cadquery as cq
    p,_=K.portal(PortalSettings());a,b=map(K.shape,p)
    assert a.isValid() and b.isValid()
    bore=cq.Workplane('XY',origin=(4,0,8.5)).rect(16,24).extrude(15).val()
    assert a.intersect(bore).Volume()+b.intersect(bore).Volume()<1e-5
    for i in range(9):assert a.intersect(b.translate((7*i/8,0,0))).Volume()<1e-5
    with pytest.raises(ValueError):K.portal(PortalSettings(opening_width=100))

def bridge():
    p=Project();b=Bridge([], '',p.model_dump(mode='json'));return b,b.install()['cad']

@pytest.mark.parametrize('style',['magnet_round','magnet_rect','pilot','heat_insert','counterbore','nut_trap'])
def test_fastener(style):
    b,cad=bridge();body=cad.box(30,25,8);before=body.id
    cad.fastener(body,style=style,diameter=6,depth=2)
    o=b.export()['objects'][0];assert o['id']==before
    shape=TimelineKernel.build(o['timeline']);assert shape.isValid() and shape.Volume()<30*25*8
    with pytest.raises(ValueError):cad.fastener(body,style=style,x=14,depth=2)

def test_mount_and_class():
    b,cad=bridge();body=cad.box(80,100,4);ids=body.id
    cad.mount_hatch(body)
    assert b.export()['objects'][0]['id']==ids and len(b.export()['objects'])==3
    Hatch=cad.define_assembly_generator('Hatch','sliding_hatch',layout='assembly')
    a=Hatch(location=(100,0,0));c=a.copy(opening_width=42,location=(200,0,0));c.update(opening_width=46)
    assert a.parameters['opening_width']==36 and c.parameters['opening_width']==46
    tiny=cad.box(20,20,4)
    with pytest.raises(ValueError):cad.mount_hatch(tiny)

def test_couple_existing():
    b,cad=bridge();a=cad.parametric(profile={'kind':'rectangle','width':45,'length':48},height=32,features=[{'kind':'box_cut','x':0,'y':0,'z':2.4,'width':40.2,'length':43.2,'height':30}],name='A');c=cad.parametric(profile={'kind':'rectangle','width':40,'length':48},height=32,features=[{'kind':'box_cut','x':0,'y':0,'z':2.4,'width':35.2,'length':43.2,'height':30}],name='B')
    cad.couple_boxes(a,c)
    objects=b.export()['objects'];assert [o['id'] for o in objects]==[a.id,c.id]
    assert objects[1]['position'][0]==pytest.approx(42.75)
    assert all(TimelineKernel.build(o['timeline']).isValid() for o in objects)

def test_command_equivalence():
    p=Project();cmd=HatchSettings();expected=MechanicalService().execute(p,cmd)
    b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];cad.sliding_hatch();assert b.export()['objects']==expected.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Hatch',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Hatch',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==expected.objects
