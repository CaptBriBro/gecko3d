import math
import pytest
import cadquery as cq
from forma.cad.geometry import solid
from forma.cad.drives import DriveKernel
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings, IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.enclosure import EnclosureService


def test_clamp_shapes():
    for profile in ('round','d','hex','keyed'):
        s=DriveSettings(style='clamp_hub',width=32,thickness=10,bore=6,bore_shape=profile,bore_clearance=.15)
        o=DriveKernel.generate(s)[0];sh=solid(o,{},{});assert sh.isValid() and len(sh.Solids())==1
        screw=o['timeline']['features'][-1]
        assert screw['axis']=='y' and screw['diameter']==3.2
        assert not sh.isInside(cq.Vector(screw['x'],0,5),1e-6)
        assert not sh.isInside(cq.Vector(screw['x'],2,5),1e-6)
        assert sh.isInside(cq.Vector(screw['x'],2,1),1e-6)
        assert sh.isInside(cq.Vector(-8,0,5),1e-6)


def test_clamp_invalid_dimensions():
    with pytest.raises(ValueError):DriveKernel.generate(DriveSettings(style='clamp_hub',width=12,thickness=10,bore=6))
    with pytest.raises(ValueError):DriveKernel.generate(DriveSettings(style='clamp_hub',width=32,thickness=10,bore=6,bore_shape='d',bore_flat_depth=4.5))


def test_bearing_seat_and_reference():
    s=DriveSettings(style='bearing_mount');r=MechanicalService().execute(Project(),s)
    a,b=r.objects;assert r.printable_ids==[a['id']] and r.reference_ids==[b['id']]
    h,ref=[solid(o,{}, {}) for o in r.objects]
    assert h.isValid() and ref.isValid() and h.intersect(ref).Volume()<1e-6
    assert h.isInside(cq.Vector(9,0,1),1e-6) and not h.isInside(cq.Vector(9,0,5),1e-6)
    assert not h.isInside(cq.Vector(0,0,1),1e-6)
    assert h.isInside(cq.Vector(13,0,5),1e-6)
    assert ref.BoundingBox().zmin==pytest.approx(3)
    assert ref.BoundingBox().zlen==pytest.approx(7)


def test_bearing_rejects_bad_wall_and_fastener():
    for params in ({'width':23},{'bearing_inner':20},{'hole_spacing_x':12,'hole_spacing_y':12}):
        with pytest.raises(ValueError):DriveKernel.generate(DriveSettings(style='bearing_mount',**params))


def test_modes_and_class_copy():
    p=Project();cmd=DriveSettings(style='clamp_hub',width=28,thickness=10,bore=6,bore_shape='d')
    direct=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.drive(style='clamp_hub',width=28,thickness=10,bore=6,bore_shape='d')
    assert bridge.export()['objects']==direct.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Mozzo',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Mozzo',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==direct.objects
    Bearing=cad.define_assembly_generator('Bearing','drive',style='bearing_mount');a=Bearing(location=(60,0,0));b=a.copy(location=(120,0,0),bearing_clearance=.25)
    assert a.parameters['bearing_clearance']==.15 and b.parameters['bearing_clearance']==.25
    b.update(bearing_height=8);assert a.parameters['bearing_height']==7


@pytest.mark.parametrize('u',[0,.5,1])
def test_iris_drive_post(u):
    s=IrisSettings(layout='assembly',blade_profile='curved',drive_post_diameter=3,actuation=u)
    r=MechanicalService().execute(Project(),s);assert len(r.objects)==28
    d=next(o for o in r.objects if o['mechanical_role']=='driver');f=d['timeline']['features'][-1]
    assert f['label']=='Presa esterna attuatore' and f['diameter']==3
    assert d['rotation'][2]==pytest.approx(math.radians(18)*u)
    assert solid(d,{},{}).isValid()
    check=InterferenceService(budget=300).check(r.objects);assert check.complete and not check.issues


def test_post_does_not_change_default_and_guard():
    r=MechanicalService().execute(Project(),IrisSettings(layout='assembly'))
    d=next(o for o in r.objects if o['mechanical_role']=='driver');assert all(f['kind']!='cylinder_add' for f in d['timeline']['features'])
    with pytest.raises(ValueError):MechanicalService().execute(Project(),IrisSettings(layout='assembly',drive_post_diameter=12,drive_post_height=2))
