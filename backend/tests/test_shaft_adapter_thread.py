import math
import pytest
from forma.cad.shaft import ShaftKernel
from forma.domain.parametric import ShaftBore
from forma.domain.mechanical import GearSettings,DriveSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.enclosure import EnclosureService

@pytest.mark.parametrize('shape,width',[('keyed',2),('spline',1.2)])
def test_keyway(shape,width):
    tool=ShaftKernel.cutter(ShaftBore(shape=shape,diameter=6,key_width=width,key_depth=1,spline_count=6),0,4)
    assert tool.isValid() and len(tool.Solids())==1
    assert tool.Volume()>math.pi*9*4
    assert tool.BoundingBox().xmax==pytest.approx(4)
    rows=MechanicalService().execute(Project(),GearSettings(bore=6,bore_shape=shape,bore_key_width=width)).objects
    assert solid(rows[0],{},{}).isValid()

def test_bad_key():
    with pytest.raises(ValueError):ShaftBore(shape='spline',diameter=5,key_width=3,spline_count=8)
    with pytest.raises(ValueError):MechanicalService().execute(Project(),GearSettings(teeth=12,bore=5,bore_shape='keyed',bore_key_depth=3))

def test_adapter_web_and_radial_holes():
    r=MechanicalService().execute(Project(),DriveSettings(style='shaft_adapter',width=16,bore=6,bore_shape='keyed',secondary_bore=5,secondary_shape='d',socket_depth=6,thickness=5,set_screw_diameter=2))
    s=solid(r.objects[0],{},{}); assert s.isValid()
    import cadquery as cq
    assert not s.isInside(cq.Vector(0,0,2)) and not s.isInside(cq.Vector(0,0,15))
    assert s.isInside(cq.Vector(0,0,8.5))
    assert not s.isInside(cq.Vector(7,0,3)) and not s.isInside(cq.Vector(7,0,14))
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(style='shaft_adapter',width=8,bore=6))

@pytest.mark.parametrize('travel',[0,1.5,7,9])
def test_lead_screw(travel):
    r=MechanicalService().execute(Project(),DriveSettings(style='lead_screw',bore=6,width=16,stroke=9,travel=travel,thread_pitch=3,clearance=.25))
    a,b=[solid(o,{}, {}) for o in r.objects]
    assert a.isValid() and b.isValid()
    assert a.Volume()>math.pi*9*23
    assert b.Volume()<math.pi*(64-3.25**2)*5
    assert a.intersect(b).Volume()<1e-5
    assert r.objects[1]['position'][2]==pytest.approx(6+travel)
    assert r.objects[0]['rotation'][2]==pytest.approx(-2*math.pi*travel/3)

def test_limit():
    with pytest.raises(ValueError):DriveSettings(style='lead_screw',stroke=9,travel=10)
    with pytest.raises(ValueError):DriveSettings(style='lead_screw',stroke=150,travel=0,thread_pitch=1.5)

def test_adapter_class_and_ai():
    p=Project();cmd=DriveSettings(style='shaft_adapter',width=16,bore=6,bore_shape='keyed',secondary_bore=5)
    direct=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.drive(style='shaft_adapter',width=16,bore=6,bore_shape='keyed',secondary_bore=5)
    assert bridge.export()['objects']==direct.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Adapter',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Adapter',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==direct.objects
    Adapter=cad.define_assembly_generator('Adapter','drive',style='shaft_adapter',width=16,bore=6,bore_shape='keyed',secondary_bore=5)
    a=Adapter(name='A',location=(40,0,0));b=a.copy(name='B',secondary_bore=7,location=(80,0,0));b.update(socket_depth=8)
    assert a.parameters['secondary_bore']==5 and b.parameters['secondary_bore']==7 and b.parameters['socket_depth']==8


def test_thread_boolean_limitation():
    # Known counterexample: nonmatching phase has an interior overlap witness.
    import cadquery as cq
    from forma.cad.thread import ThreadKernel
    r=MechanicalService().execute(Project(),DriveSettings(style='lead_screw',bore=6,width=16,stroke=9,travel=0,clearance=.25))
    a,b=[solid(o,{}, {}) for o in r.objects]
    p=cq.Vector(3.55,0,9)
    assert a.isInside(p,1e-5) and not b.isInside(p,1e-5)
    assert b.translate((0,0,1.5)).isInside(p,1e-5)
    assert not ThreadKernel.pose_witnesses(a,b,6,3,.8,0,5)
