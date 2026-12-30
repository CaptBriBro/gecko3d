import math
from itertools import combinations
import pytest
from forma.cad.tower_nest import generate
from forma.cad.access import AccessKernel as A
from forma.cad.joints import JointKernel as J
from forma.domain.tower_nest import TowerNestSettings
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.xyz_ports import plan

CHAMBERS=[dict(height=17,depth=28,rounding=3,start_angle=-35,sweep=290),dict(height=25,depth=29,rounding=2,start_angle=140,sweep=290),dict(height=19,depth=30,rounding=3,start_angle=-35,sweep=290),dict(height=20,depth=29,rounding=4,start_angle=140,sweep=290)]
BASE=dict(core_style='organic',levels=5,bottom_port=True,organic_chambers=CHAMBERS)

def test_organic_parts_and_passages():
    s=TowerNestSettings(**BASE,side_ports=[dict(angle=0,z=12,diameter=8)])
    parts,_=generate(s);core=A.shape(parts[2]);z=s.base_height-s.seat_depth
    assert [o['mechanical_role'] for o in parts]==['base','tube','core','lid','plug']
    assert all(sh.isValid() and len(sh.Solids())==1 for sh in map(A.shape,parts))
    assert len([f for f in parts[2]['timeline']['features'] if f['kind']=='revolve_cut'])==4
    assert core.BoundingBox().zlen==pytest.approx(96)
    pos=0
    for i in range(5):
        assert core.intersect(J.cylinder((-1)**i*24,0,z+pos,12,3)).Volume()<1e-5
        if i<4:pos+=3+CHAMBERS[i]['height']
    assert any(f.geomType()=='TORUS' for f in core.Faces())

def test_automatic_and_twist():
    s=TowerNestSettings(core_style='organic',levels=4,passage_twist=90,top_plug=False)
    p,_=generate(s);assert len(p)==4
    fs=[f for f in p[2]['timeline']['features'] if f['kind']=='cylinder_cut']
    assert fs[1]['y']==pytest.approx(24);assert fs[2]['x']==pytest.approx(-24)

@pytest.mark.parametrize('change',[dict(organic_chambers=CHAMBERS[:2]),dict(organic_chambers=[dict(c,height=40) for c in CHAMBERS]),dict(organic_chambers=[dict(c,depth=37) for c in CHAMBERS]),dict(organic_chambers=[dict(c,rounding=12) for c in CHAMBERS]),dict(organic_chambers=[dict(c,sweep=90) for c in CHAMBERS]),dict(side_ports=[dict(angle=0,z=2,diameter=8)]),dict(side_ports=[dict(angle=0,z=20,diameter=8)]),dict(side_ports=[dict(angle=0,z=12,diameter=8),dict(angle=1,z=12,diameter=8)])])
def test_invalid(change):
    with pytest.raises(ValueError):generate(TowerNestSettings(**{**BASE,**change}))

def test_recipe_oop_regeneration():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad']
    C=cad.define_assembly_generator('Organic','tower_nest',core_style='organic',levels=3,top_plug=False)
    a=C(name='A');ids=[p.id for p in a.parts];a.update(chamber_rounding=3,passage_twist=90)
    assert [p.id for p in a.parts]==ids
    assert a.parameters['chamber_rounding']==3

def test_explicit_recipe_oop():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad']
    C=cad.define_assembly_generator('Custom','tower_nest',**BASE)
    a=C(name='A');assert len(a.parts)==5
    assert 'organic_chambers' not in a.parameters

def test_vertical_compatibility():
    box=dict(kind='box_closure',width=100,length=80,height=30,wall=4,floor=3,lid=3,style='recess_adjustable',layout='assembly',vertical_ports=[dict(face='upper',x=12,y=0,diameter=14)])
    tower=dict(kind='tower_nest',core_style='organic',levels=3,bottom_port=True)
    ad=dict(lower_diameter=14,upper_diameter=10,bore=7,lower_insert=2,upper_insert=2,bridge_height=5)
    p=plan(box,tower,ad);assert p['offset']==pytest.approx([-12,0,35])

def test_side_port_through_tube():
    import cadquery as cq
    s=TowerNestSettings(**BASE,side_ports=[dict(angle=0,z=12,diameter=8)])
    p,_=generate(s);z=s.base_height-s.seat_depth
    probe=cq.Solid.makeCylinder(4,10,cq.Vector(34,0,z+12),cq.Vector(1,0,0))
    assert A.shape(p[1]).intersect(probe).Volume()<1e-5
    assert A.shape(p[2]).intersect(probe).Volume()<1e-5
