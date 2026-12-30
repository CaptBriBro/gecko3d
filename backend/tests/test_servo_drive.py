import math
import pytest
from forma.cad.geometry import solid
from forma.cad.iris_drive import IrisDriveKernel
from forma.domain.models import Project
from forma.domain.mechanical import IrisSettings,DriveSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from forma.cad.bpy_bridge import Bridge
from forma.cad.drives import DriveKernel
from forma.cad.timing import TimingKernel

SERVO=dict(blade_profile='curved',layout='assembly',drive_post_diameter=3,drive_post_height=12,servo_linkage=True,servo_shaft_shape='d')
@pytest.mark.parametrize('u',[0,.25,.5,.75,1])
def test_servo_link_pose(u):
    s=IrisSettings(**SERVO,actuation=u);r=MechanicalService().execute(Project(),s)
    assert len(r.printable_ids)==31 and len(r.reference_ids)==2
    rows={o['mechanical_role']:o for o in r.objects}
    post=next(f for f in rows['driver']['timeline']['features'] if f.get('label')=='Presa esterna attuatore')
    p=IrisDriveKernel.solve(s,post,u)
    assert math.dist(p['crank'],p['post'])==pytest.approx(p['length'])
    assert math.dist(p['crank'],p['motor'])==pytest.approx(s.servo_crank)
    assert rows['servo_arm']['position'][:2]==pytest.approx(p['motor'])
    assert rows['servo_link']['position'][:2]==pytest.approx(p['crank'])
    assert all(solid(o,{},{}).isValid() for o in r.objects)
    report=InterferenceService(budget=400).check(r.objects);assert report.complete and not report.issues

def test_servo_bad_geometry():
    for params in ({'drive_post_height':5},{'servo_link_length':5},{'servo_offset':15,'servo_width':60}):
        with pytest.raises(ValueError):MechanicalService().execute(Project(),IrisSettings(**(SERVO|params)))

def test_servo_class_and_script():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];C=cad.define_assembly_generator('ServoIris','iris',**SERVO)
    a=C();a.update(actuation=.5);assert len(a.parts)==33 and a.parameters['actuation']==.5
    before=len(b.export()['objects']);curve=cad.iris_motion(steps=2,**SERVO)
    assert len(curve)==2 and all(r['report']['complete'] and not r['report']['issues'] for r in curve)
    assert len(b.export()['objects'])==before

def test_bearing_retainer():
    r=MechanicalService().execute(Project(),DriveSettings(style='bearing_mount',bearing_retainer=3));assert len(r.printable_ids)==2 and len(r.reference_ids)==1
    assert r.objects[-1]['mechanical_role']=='bearing_retainer'
    assert solid(r.objects[-1],{},{}).BoundingBox().zlen==pytest.approx(3)
    assert not InterferenceService().check(r.objects).issues

def test_belt_real_tooth_profile():
    s=DriveSettings(style='toothed_belt',teeth=20,belt_teeth=52);outer,inner,center=TimingKernel.toothed_loop(52,20,3,.8,1.5)
    assert len(inner)==52*6 and center==48
    o=DriveKernel.generate(s)[0];assert solid(o,{},{}).isValid() and not o.get('manufacturing_reference')
    assert len(o['timeline']['features'][0]['points'])==312
    with pytest.raises(ValueError):DriveKernel.generate(DriveSettings(style='toothed_belt',belt_teeth=30,teeth=28))

def test_worm_prototype_gap():
    rows=DriveKernel.generate(DriveSettings(style='worm_pair',bore=6,driven_teeth=24));a,b=[solid(o,{}, {}) for o in rows]
    assert a.isValid() and b.isValid() and a.distance(b)>.1
    assert 'non trasmette moto' in ' '.join(DriveKernel.warnings(DriveSettings(style='worm_pair')))
