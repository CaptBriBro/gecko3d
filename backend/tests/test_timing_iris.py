import math
import pytest
from shapely.geometry import Polygon, Point
from shapely.affinity import rotate
from forma.cad.iris import IrisKernel
from forma.cad.timing import TimingKernel
from forma.cad.geometry import solid
from forma.domain.mechanical import DriveSettings,IrisSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from forma.cad.bpy_bridge import Bridge
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.enclosure import EnclosureService


def test_timing_pitch_and_reference():
    p=Project(); s=DriveSettings(style='timing_pulley',teeth=20,driven_teeth=24,timing_pitch=3,bore=5,bore_shape='d')
    r=MechanicalService().execute(p,s)
    assert len(r.printable_ids)==2 and len(r.reference_ids)==1
    a,b,c=r.objects
    assert len(a['timeline']['profile']['points'])==20*8
    assert len(b['timeline']['profile']['points'])==24*8
    for o,z in ((a,20),(b,24)):
        pts=o['timeline']['profile']['points']; rr=[math.hypot(*v) for v in pts]
        assert max(rr)==pytest.approx(z*3/(2*math.pi))
        assert max(rr)-min(rr)==pytest.approx(.8)
    assert TimingKernel.belt_length(10,10,40)==pytest.approx(80+20*math.pi)
    assert all(solid(o,{},{}).isValid() for o in r.objects)


def test_timing_guards():
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(style='timing_pulley',timing_pitch=2,timing_depth=1))
    with pytest.raises(ValueError):MechanicalService().execute(Project(),DriveSettings(style='timing_pulley',center_distance=10))


def test_timing_modes():
    p=Project();cmd=DriveSettings(style='timing_pulley',teeth=16,driven_teeth=20)
    direct=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.drive(style='timing_pulley',teeth=16,driven_teeth=20)
    assert bridge.export()['objects']==direct.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Timing',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Timing',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==direct.objects


def test_trapezoid():
    cmd=DriveSettings(style='lead_screw',bore=6,width=16,stroke=6,travel=1.5,thread_profile='trapezoid')
    r=MechanicalService().execute(Project(),cmd);a,b=r.objects
    assert a['timeline']['features'][0]['thread_profile']==b['timeline']['features'][0]['thread_profile']=='trapezoid'
    assert a['rotation'][2]==pytest.approx(-math.pi)
    assert b['position'][2]==pytest.approx(7.5)
    assert all(solid(o,{},{}).isValid() for o in r.objects)


@pytest.mark.parametrize('u',[0,.5,1])
def test_iris_poses(u):
    s=IrisSettings(layout='assembly',actuation=u);r=MechanicalService().execute(Project(),s);rows=r.objects
    assert len(rows)==28
    driver=next(o for o in rows if o['mechanical_role']=='driver')
    assert driver['rotation'][2]==pytest.approx(math.radians(18)*u)
    slots=[rotate(Polygon(f['points']),driver['rotation'][2],origin=(0,0),use_radians=True) for f in driver['timeline']['features'] if f['kind']=='polygon_cut']
    followers=[o for o in rows if o['mechanical_role']=='follower']
    assert all(slot.covers(Point(*o['position'][:2]).buffer(s.pivot_diameter/2,quad_segs=24)) for slot,o in zip(slots,followers))
    area=IrisKernel.projected_open_area(rows,s.aperture)
    assert 0<area<=math.pi*400
    if u==1:assert area<800
    report=InterferenceService(budget=250).check(rows)
    assert report.complete and not report.issues


def test_iris_class_update():
    p=Project();bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad']
    Iris=cad.define_assembly_generator('Iris','iris',layout='assembly',blades=4)
    a=Iris(name='A');b=a.copy(name='B',location=(100,0,0));b.update(actuation=.75)
    assert a.parameters['actuation']==0 and b.parameters['actuation']==.75
    assert len(a.parts)==len(b.parts)==20
