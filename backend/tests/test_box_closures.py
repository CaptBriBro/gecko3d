import pytest
from forma.cad.closures import ClosureKernel
from forma.cad.parametric import TimelineKernel
from forma.cad.geometry import transform,solid
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.services.enclosure import EnclosureService
from forma.services.catalog import ComponentCatalog
from forma.cad.bpy_bridge import Bridge
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.services.assistant import ProjectPatchEngine
from forma.services.history import ProjectFingerprint


def posed(parts):
    return [transform(TimelineKernel.build(p['timeline']),{**p,**p['assembly_pose']}) for p in parts]

@pytest.mark.parametrize('style,count',[('snap',2),('hinge',3),('recess',2),('slide',2)])
def test_kit(style,count):
    parts,notes=ClosureKernel.generate(BoxClosureSettings(style=style));assert len(parts)==count
    shapes=posed(parts)
    assert all(x.isValid() and len(x.Solids())==1 for x in shapes)
    assert all(x.intersect(y).Volume()<1e-5 for i,x in enumerate(shapes) for y in shapes[i+1:])
    assert all(abs(solid(p,{},{}).BoundingBox().zmin)<1e-5 for p in parts)
    if style=='snap':
        # A rigid lifting attempt catches on the retaining shoulder: insertion needs flex.
        assert shapes[0].intersect(shapes[1].translate((0,0,1))).Volume()>1
    if style=='hinge':
        y=44/2+3.25+.25
        for angle in (0,-15,-30,-45,-60,-75,-90):
            moved=shapes[1].rotate((0,y,24),(1,y,24),angle)
            assert all(x.intersect(moved).Volume()<1e-5 for x in (shapes[0],shapes[2]))
    if style=='recess': assert shapes[1].BoundingBox().zmax==pytest.approx(23.75)
    if style=='slide':
        for dist in (44,33,22,11,0):assert shapes[0].intersect(shapes[1].translate((0,-dist,0))).Volume()<1e-5

@pytest.mark.parametrize('style',['snap','hinge','recess','slide'])
def test_electronic_case(style):
    p=ComponentCatalog().demo();p.enclosure.lid_style=style;p.enclosure.wall=2.4;p.enclosure.headroom=12;p.enclosure.snap_beam_length=8
    r=EnclosureService().generate(p);parts=r['objects'];assert len(parts)==(3 if style=='hinge' else 2)
    assert all(x.intersect(y).Volume()<1e-5 for i,x in enumerate(posed(parts)) for y in posed(parts)[i+1:])
    assert all(solid(o,{},{}).isValid() for o in parts)
    p.cad_objects=parts;p.enclosure.wall+=.2
    assert EnclosureService().generate(p)['printable_ids']==r['printable_ids']


def test_same_command_in_script_ai_and_class():
    p=Project();cmd=BoxClosureSettings(style='snap',layout='assembly');svc=MechanicalService();expected=svc.execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];parts=cad.box_closure(style='snap',layout='assembly')
    assert bridge.export()['objects']==expected.objects
    proposal=AssistantProposal(draft=AssistantDraft(message='Box',operations=[{'kind':'mechanical','command':cmd.model_dump(mode='json')}]),base_hash=ProjectFingerprint.base(p),instruction='Box',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal);assert out.cad_objects==expected.objects
    changed=cad.regenerate_box_closure(parts[0],style='hinge');assert len(changed)==3
    Box=cad.define_assembly_generator('ReusableBox','box_closure',style='recess',layout='assembly')
    a=Box(width=60,location=(100,0,0));b=a.copy(width=75,location=(200,0,0));b.update(width=80)
    assert a.parameters['width']==60 and b.parameters['width']==80 and len(a.parts)==len(b.parts)==2
    assert len(bridge.export()['objects'])==7


def test_invalid_snap_and_recess_rejected():
    with pytest.raises(ValueError,match='Snap'):ClosureKernel.generate(BoxClosureSettings(style='snap',wall=1.6,hook_depth=1.2))
    with pytest.raises(ValueError,match='Battuta'):ClosureKernel.generate(BoxClosureSettings(style='recess',wall=1.6,clearance=.8))
