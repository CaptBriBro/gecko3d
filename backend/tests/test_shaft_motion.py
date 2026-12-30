import math
import pytest
from forma.cad.shaft import ShaftKernel
from forma.domain.parametric import ShaftBore
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.mechanical import GearSettings, DriveSettings
from forma.services.mechanical import MechanicalService
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.enclosure import EnclosureService

@pytest.mark.parametrize('shape,flat,area',[('round',1,math.pi*9),('d',3,math.pi*9/2),('square',1,36),('hex',1,18*math.sqrt(3))])
def test_exact_shaft_area(shape,flat,area):
    f=ShaftBore(shape=shape,diameter=6,flat_depth=flat,angle=27)
    tool=ShaftKernel.cutter(f,0,4)
    assert tool.Volume()==pytest.approx(area*4,rel=1e-8)
    assert tool.isValid()
    r=MechanicalService().execute(Project(),GearSettings(teeth=24,bore=6,bore_shape=shape,bore_flat_depth=flat,bore_angle=27))
    assert solid(r.objects[0],{},{}).isValid()
    if shape=='d':assert any(face.geomType()=='CYLINDER' for face in solid(r.objects[0],{},{}).Faces())

def test_d_flat_and_clearance():
    f=ShaftBore(shape='d',diameter=6,flat_depth=1,clearance=.2)
    tool=ShaftKernel.cutter(f,0,5);bb=tool.BoundingBox()
    assert bb.xlen==pytest.approx(6.4);assert bb.ymin==pytest.approx(-2.2);assert bb.ymax==pytest.approx(3.2)
    assert ShaftKernel.cutter(ShaftBore(shape='double_d',diameter=6,flat_depth=1),0,1).BoundingBox().ylen==pytest.approx(4)
    with pytest.raises(ValueError):ShaftBore(shape='double_d',diameter=6,flat_depth=3)
    with pytest.raises(ValueError):MechanicalService().execute(Project(),GearSettings(teeth=12,bore=7,bore_shape='square'))

def test_rack_angle():
    for a in [-30,0,30]:
        rows=MechanicalService().execute(Project(),DriveSettings(drive_angle=a)).objects
        assert rows[0]['position'][0]==pytest.approx(math.radians(a)*10)
        assert solid(rows[0],{},{}).intersect(solid(rows[1],{},{})).Volume()<1e-5
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(drive_angle=1000))

def test_shaft_class_and_ai():
    p=Project();cmd=GearSettings(bore_shape='d',bore=6,bore_flat_depth=1.5)
    direct=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.gear(bore_shape='d',bore=6,bore_flat_depth=1.5)
    assert bridge.export()['objects']==direct.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='D',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='D',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==direct.objects
    Gear=cad.define_assembly_generator('GearD','gear',bore_shape='d',bore=6,bore_flat_depth=1.5)
    a=Gear(name='A',location=(40,0,0));b=a.copy(name='B',bore_shape='double_d',bore_flat_depth=1,location=(80,0,0));b.update(bore=7)
    assert a.parameters['bore']==6 and b.parameters['bore']==7 and b.parameters['bore_shape']=='double_d'
    assert b.parts[0].d['timeline']['features'][0]['shape']=='double_d'

@pytest.mark.parametrize('style',['helical','bevel','pulley_pair','planetary','rack_pinion'])
def test_drive_profiles(style):
    rows=MechanicalService().execute(Project(),DriveSettings(style=style,bore_shape='d')).objects
    assert any(f['kind']=='shaft_bore' for o in rows for f in o['timeline']['features'])
    if style=='planetary':assert all(o['timeline']['features'][0]['kind']=='hole' for o in rows if o['mechanical_role']=='planet')
