from itertools import combinations
import pytest
from pydantic import TypeAdapter
from forma.cad.outworld import generate
from forma.cad.access import AccessKernel as A
from forma.cad.joints import JointKernel as J
from forma.domain.outworld import OutworldSettings
from forma.domain.mechanical import MechanicalCommand
from forma.cad.xyz_ports import plan
from forma.cad.rail_joints import side_connection_plan
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

NEST=dict(kind='modular_nest',width=100,length=80,height=30,wall=4,floor=3,lid=3,chambers=1,left_enabled=False,right_enabled=False,layout='assembly')
RAIL=dict(width=10,depth=4,flare=2,height=12,z=3)

def test_parts_and_fit():
    s=OutworldSettings();rows,_=generate(s)
    assert [o['mechanical_role'] for o in rows]==['body','roof_frame','lid','sheet_front','sheet_back','sheet_left','sheet_right']
    shapes=list(map(A.shape,rows));assert all(sh.isValid() and len(sh.Solids())==1 for sh in shapes)
    assert max(a.intersect(b).Volume() for a,b in combinations(shapes,2))<1e-5
    bb=shapes[3].BoundingBox();assert bb.xlen==pytest.approx(99.5);assert bb.ylen==pytest.approx(3);assert bb.zlen==pytest.approx(61.5)
    assert shapes[0].BoundingBox().zmax==pytest.approx(80)

def test_four_screw_holes():
    s=OutworldSettings();r,_=generate(s)
    assert sum(f.get('label')=='Pilota montante' for f in r[0]['timeline']['features'])==4
    assert sum(f.get('label')=='Foro vite cornice' for f in r[1]['timeline']['features'])==4
    pilot=next(f for f in r[0]['timeline']['features'] if f.get('label')=='Pilota montante')
    assert A.shape(r[0]).intersect(J.cylinder(pilot['x'],pilot['y'],s.height-s.pilot_depth,s.pilot_diameter,s.pilot_depth)).Volume()<1e-5

def test_side_ports_all_faces():
    rows,_=generate(OutworldSettings(side_ports=[dict(side=x,diameter=8) for x in ('left','right','top','bottom')]))
    assert len([f for f in rows[0]['timeline']['features'] if str(f.get('label','')).startswith('Passaggio laterale')])==4

@pytest.mark.parametrize('cfg',[dict(panel_thickness=8,rim=8),dict(seat_depth=6,roof_thickness=8),dict(height=35,base_height=30),dict(screw_diameter=6),dict(side_ports=[dict(z=5,diameter=10)]),dict(side_ports=[dict(),dict(offset=4)]),dict(side_ports=[dict()],side_rails=[dict(side='right',role='male')]),dict(vertical_ports=[dict(face='upper',x=49,diameter=14)]),dict(vertical_ports=[dict(face='upper',x=0,y=32,diameter=8)]),dict(side_rails=[dict(side='right',role='female',insertion='top')])])
def test_reject(cfg):
    with pytest.raises(ValueError):generate(OutworldSettings(**cfg))

def test_vertical_connection_nest():
    a=dict(NEST,vertical_ports=[dict(face='upper',diameter=14)])
    b=dict(kind='modular_outworld',vertical_ports=[dict(face='lower',diameter=16)])
    p=plan(a,b,dict(lower_diameter=14,upper_diameter=16,bore=9))
    assert p['offset']==pytest.approx([0,0,38]);assert not p['structural']

def test_upper_lower_ports():
    r,_=generate(OutworldSettings(vertical_ports=[dict(face='upper',diameter=14),dict(face='lower',diameter=16)]))
    assert A.shape(r[0]).intersect(J.cylinder(0,0,0,16,3)).Volume()<1e-5
    assert A.shape(r[2]).intersect(J.cylinder(0,0,86.5,14,2.5)).Volume()<1e-5

def test_side_connection_nest():
    a=dict(kind='modular_outworld',side_rails=[dict(RAIL,side='right',role='male')])
    b=dict(NEST,side_rails=[dict(RAIL,side='left',role='female')])
    p=side_connection_plan(a,b);assert p['offset']==pytest.approx([110.25,0,0]);assert p['mechanical_only']

def test_side_connection_reject():
    a=dict(kind='modular_outworld',side_rails=[dict(RAIL,side='right',role='female')])
    b=dict(NEST,side_rails=[dict(RAIL,side='left',role='female')])
    with pytest.raises(ValueError):side_connection_plan(a,b)

def test_api_and_oop():
    assert isinstance(TypeAdapter(MechanicalCommand).validate_python(dict(kind='modular_outworld')),OutworldSettings)
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];assert len(cad.modular_outworld())==7
    C=cad.define_assembly_generator('Arena','modular_outworld',side_ports=[dict(side='right')]);a=C(name='A');ids=[p.id for p in a.parts];a.update(width=130);assert ids==[p.id for p in a.parts]
    assert a.parameters['width']==130

def test_exploded_pose():
    r,_=generate(OutworldSettings(layout='exploded'))
    assert r[1]['position'][2]>r[1]['assembly_pose']['position'][2]
