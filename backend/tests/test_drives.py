import math
import pytest
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings
from forma.services.mechanical import MechanicalService
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.enclosure import EnclosureService

@pytest.mark.parametrize('style,n',[('helical',1),('bevel',1),('rack_pinion',2),('pulley_pair',3),('linear_actuator',2),('motor_kit',3),('planetary',6)])
def test_drives(style,n):
    p=Project(); r=MechanicalService().execute(p,DriveSettings(style=style)); assert len(r.objects)==n
    shapes=[solid(o,{}, {}) for o in r.objects]
    assert all(s.isValid() and len(s.Solids())==1 for s in shapes)
    assert all(a.intersect(b).Volume()<1e-5 for i,a in enumerate(shapes) for b in shapes[i+1:])
    assert all(o['mechanical_recipe']['style']==style for o in r.objects)
    if style=='helical':assert r.objects[0]['timeline']['twist_degrees']>0
    if style=='bevel':assert r.objects[0]['timeline']['top_scale']==.65

def test_drive_python_ai_and_class_copy():
    p=Project(); cmd=DriveSettings(style='linear_actuator');r=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '', p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.drive(style='linear_actuator');assert bridge.export()['objects']==r.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Drive',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Drive',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==r.objects
    Act=cad.define_assembly_generator('Act','drive',style='linear_actuator');a=Act(name='A');b=a.copy(name='B',travel=20,location=(30,0,0));assert a.parameters['travel']==10 and b.parameters['travel']==20
    assert a.parts[1].d['position'][2]!=b.parts[1].d['position'][2]

def test_invalid_and_print():
    with pytest.raises(ValueError):DriveSettings(style='linear_actuator',travel=31)
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(style='pulley_pair',center_distance=20))
    r=MechanicalService().execute(Project(),DriveSettings(style='linear_actuator',layout='print'))
    a,b=[solid(o,{},{}).BoundingBox() for o in r.objects];assert a.xmax+4.99<=b.xmin and abs(a.zmin)<1e-6 and abs(b.zmin)<1e-6


def test_references_not_exported():
    from forma.services.cad import CadService
    r=MechanicalService().execute(Project(),DriveSettings(style='motor_kit'))
    assert len(r.printable_ids)==1 and len(r.reference_ids)==2
    with pytest.raises(ValueError):CadService().export(r.objects,r.reference_ids,'stl')
    assert CadService().export(r.objects,r.printable_ids,'step')
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(style='planetary',planet_teeth=15))
