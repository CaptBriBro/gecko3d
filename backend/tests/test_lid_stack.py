"""Stepped seats and framed plates: real B-rep checks, no physical seal claims."""
import pytest
from copy import deepcopy
from itertools import combinations
from forma.cad.nest import NestKernel
from forma.cad.closures import ClosureKernel
from forma.cad.access import AccessKernel as A
from forma.cad.lid_stack import LidStack
from forma.cad.joints import JointKernel as J
from forma.domain.nest import NestSettings
from forma.domain.mechanical import BoxClosureSettings, MechanicalCommand
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from pydantic import TypeAdapter


def valid_parts(parts):
    shapes={p['mechanical_role']:A.shape(p) for p in parts}
    for s in shapes.values():assert s.isValid() and len(s.Solids())==1
    for a,b in combinations(shapes.values(),2):assert a.intersect(b).Volume()<1e-5
    return shapes

@pytest.mark.parametrize('mode,role_count',[('recess',2),('frame',3)])
def test_generic_stepped_seats(mode,role_count):
    s=BoxClosureSettings(style='panel_frame' if mode=='frame' else 'recess_adjustable',width=100,length=80,height=30,wall=4,corner_radius=8,lid=3,lid_recess_depth=4,panel_thickness=2,panel_gap=.2,layout='assembly')
    p,_=ClosureKernel.generate(s);assert len(p)==role_count
    shapes=valid_parts(p);assert shapes['lid'].BoundingBox().zmin==pytest.approx(26);assert shapes['lid'].BoundingBox().zmax==pytest.approx(29)
    if mode=='frame':
        assert shapes['panel'].BoundingBox().zmin==pytest.approx(23.8)
        assert shapes['panel'].BoundingBox().zmax==pytest.approx(25.8)
        # Central vertical witness passes through frame but is blocked by plate.
        assert shapes['lid'].intersect(J.cylinder(0,0,26,2,3)).Volume()<1e-6
        assert shapes['panel'].intersect(J.cylinder(0,0,23.8,2,2)).Volume()==pytest.approx(2*3.141592653589793)
        # Screw holes remain in the frame and are aligned with pilots.
        body,lid=p[:2]
        pilots=[(v['x'],v['y']) for v in body['timeline']['features'] if v.get('label')=='Pilota vite cornice']
        holes=[(v['x'],v['y']) for v in lid['timeline']['features'] if v.get('label')=='Foro vite cornice']
        assert pilots==holes and len(holes)==4

@pytest.mark.parametrize('mode',['recess','frame'])
def test_nest_seats_with_gates(mode):
    s=NestSettings(lid_mode=mode,width=174,length=87,wall=4.5,corner_radius=8,screw_style='boss',chamber_mode='paths',path_walls=[],left_offset=18,right_offset=-18,screw_count=4,bottom_enabled=True,panel_inset=12)
    p,_=NestKernel.generate(s);shapes=valid_parts(p)
    assert shapes['lid'].BoundingBox().zmax==pytest.approx(s.height)
    if mode=='frame':
        assert shapes['panel'].BoundingBox().zmax==pytest.approx(s.height-s.lid)
        assert shapes['lid'].intersect(J.cylinder(0,0,s.height-s.lid,2,s.lid)).Volume()<1e-6
        assert len([v for v in p[-1]['timeline']['features'] if v.get('label')=='Fessura porticina pannello'])>=1
    else:assert 'panel' not in shapes
    pilots=[v for v in p[0]['timeline']['features'] if v.get('label')=='Pilota vite']
    assert len(pilots)==8 and all(v['z']+v['height']==pytest.approx(s.height-s.lid+.02) for v in pilots)

@pytest.mark.parametrize('kw',[dict(lid_recess_depth=1),dict(panel_inset=14,frame_width=4),dict(panel_inset=4),dict(lid_support_thickness=15,panel_thickness=10),dict(lid_rim=7,panel_inset=10)])
def test_bad_stack_rejected(kw):
    with pytest.raises(ValueError):ClosureKernel.generate(BoxClosureSettings(style='panel_frame',**kw))


def test_nest_rejects_screw_over_panel():
    with pytest.raises(ValueError,match='Vite troppo vicina'):NestKernel.generate(NestSettings(lid_mode='frame',screw_style='boss',lid_holes=[(0,0)]))


def test_new_fields_legacy_default_and_command():
    assert NestSettings().lid_mode=='surface'
    assert TypeAdapter(MechanicalCommand).validate_python(dict(kind='box_closure',style='panel_frame')).style=='panel_frame'
    assert TypeAdapter(MechanicalCommand).validate_python(dict(kind='modular_nest',lid_mode='recess')).lid_mode=='recess'


def test_class_independent_lid_parameters_and_rollback():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    C=cad.define_assembly_generator('Framed','box_closure',style='panel_frame',layout='assembly',width=100,length=80,height=30)
    a=C(name='A');b=C(name='B',location=(140,0,0),panel_thickness=3)
    ids=[x.id for x in b.parts];b.update(panel_thickness=4,lid_recess_depth=4)
    assert [x.id for x in b.parts]==ids and a.parameters['panel_thickness']==2 and b.parameters['panel_thickness']==4
    before=deepcopy(bridge.export())
    with pytest.raises(ValueError):b.update(frame_width=2)
    assert bridge.export()==before


def test_generic_custom_frame_holes():
    s=BoxClosureSettings(style='panel_frame',width=100,length=80,height=30,frame_holes=[(-22,34),(15,-34)],layout='assembly')
    p,_=ClosureKernel.generate(s);valid_parts(p)
    assert [(v['x'],v['y']) for v in p[1]['timeline']['features'] if v.get('label')=='Foro vite cornice']==[(-22,34),(15,-34)]


def test_independent_panel_clearance_and_mating():
    s=NestSettings(lid_mode='frame',panel_fit_clearance=.4,chambers=1,screw_count=0,lock_screw=False)
    p,_=NestKernel.generate(s)
    pocket=next(v for v in p[0]['timeline']['features'] if v.get('label')=='Guida incassata pannello')
    assert pocket['width']==pytest.approx(s.width-2*s.panel_inset+.8)
    assert NestKernel.mating_offset(s,s)==pytest.approx((100.25,0,0))
