import math
import pytest
from shapely.geometry import Polygon, Point
from shapely.affinity import rotate
from forma.cad.iris import IrisKernel
from forma.cad.iris_profile import curved_profile
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.mechanical import IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from forma.cad.bpy_bridge import Bridge


def test_optimized_curve_and_legacy_default():
    assert IrisSettings().blade_profile=='classic'
    s=IrisSettings(blade_profile='curved',layout='assembly')
    result=MechanicalService().execute(Project(),s)
    assert len(result.printable_ids)==28
    assert len(result.iris_curve)==21
    values=[v.area_mm2 for v in result.iris_curve]
    assert values[0]==pytest.approx(math.pi*400,rel=.001)
    assert values[-1]<.01
    assert all(b<=a+.05 for a,b in zip(values,values[1:]))
    assert all(solid(o,{},{}).isValid() for o in result.objects)


@pytest.mark.parametrize('u',[0,.25,.5,.75,1])
def test_curved_assembled_samples(u):
    s=IrisSettings(blade_profile='curved',layout='assembly',actuation=u)
    r=MechanicalService().execute(Project(),s)
    driver=next(o for o in r.objects if o['mechanical_role']=='driver')
    slots=[rotate(Polygon(f['points']),driver['rotation'][2],origin=(0,0),use_radians=True) for f in driver['timeline']['features'] if f['kind']=='polygon_cut']
    followers=[o for o in r.objects if o['mechanical_role']=='follower']
    assert all(slot.covers(Point(*o['position'][:2]).buffer(s.pivot_diameter/2,quad_segs=24)) for slot,o in zip(slots,followers))
    assert IrisKernel.projected_open_area(r.objects,s.aperture)==pytest.approx(r.iris_curve[round(u*20)].area_mm2,abs=1e-6)
    report=InterferenceService(budget=300).check(r.objects)
    assert report.complete and not report.issues


def test_curved_read_only_script_and_independent_class():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    curve=cad.iris_curve(steps=5,blade_profile='curved')
    assert len(curve)==5 and curve[-1]['area_mm2']<.01 and not bridge.export()['objects']
    Iris=cad.define_assembly_generator('IrisCurva','iris',blade_profile='curved',layout='assembly')
    a=Iris(name='A');b=a.copy(name='B',location=(100,0,0),actuation=1)
    assert a.parameters['actuation']==0 and b.parameters['actuation']==1
    assert len(a.parts)==len(b.parts)==28
    assert set(o.id for o in a.parts).isdisjoint(o.id for o in b.parts)
    b.update(actuation=.5)
    assert a.parameters['actuation']==0
    assert b.parameters['actuation']==.5


def test_curve_limits_and_infeasible_profile():
    s=IrisSettings(blade_profile='curved',layout='assembly')
    r=MechanicalService().execute(Project(),s)
    with pytest.raises(ValueError):IrisKernel.aperture_curve(r.objects,s,1)
    with pytest.raises(ValueError):curved_profile(6,20,21,20.5,4,1.5,math.radians(50))


def test_curved_profiles_not_all_close():
    # Four blades at the same dimensions should not be advertised as closed.
    from forma.cad.iris_profile import _area
    p=Polygon(curved_profile(4,20,37.6,28.8,5.456,1.5,math.radians(50)))
    assert _area(p,28.8,math.radians(50),4,Point(0,0).buffer(20,quad_segs=96))>100


def test_curved_structured_proposal():
    from forma.domain.assistant import AssistantDraft,AssistantProposal
    from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
    from forma.services.enclosure import EnclosureService
    p=Project();cmd=IrisSettings(blade_profile='curved',layout='assembly',actuation=1)
    direct=MechanicalService().execute(p,cmd)
    proposal=AssistantProposal(draft=AssistantDraft(message='Iride curva',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Iride curva',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert out.cad_objects==direct.objects
