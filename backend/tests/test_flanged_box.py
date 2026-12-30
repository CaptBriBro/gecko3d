"""Perimeter flange: exact aligned holes, safe webs and reusable recipes."""
from math import pi
from copy import deepcopy
import pytest
from forma.cad.closures import ClosureKernel
from forma.cad.geometry import solid,transform
from forma.cad.parametric import TimelineKernel
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge


def test_flange_geometry_and_volume():
    s=BoxClosureSettings(style='flange',layout='assembly')
    parts,_=ClosureKernel.generate(s); pts=ClosureKernel.flange_positions(s)
    assert len(pts)==6
    a,b=[solid(o,{}, {}) for o in parts]
    assert all(x.isValid() and len(x.Solids())==1 for x in (a,b))
    W,L=s.width+2*s.flange_x,s.length+2*s.flange_y
    A=len(pts)*pi*(s.flange_hole_diameter/2)**2
    shell=s.width*s.length*s.height-(s.width-2*s.wall)*(s.length-2*s.wall)*(s.height-s.floor)
    assert a.Volume()==pytest.approx(shell+(W*L-s.width*s.length-A)*s.flange_thickness)
    assert b.Volume()==pytest.approx((W*L-A)*s.lid)
    assert a.intersect(b).Volume()<1e-6
    for o in parts:
        holes=[f for f in o['timeline']['features'] if f['kind']=='cylinder_cut']
        assert [(f['x'],f['y']) for f in holes]==pts


def test_asymmetric_and_custom_positions():
    s=BoxClosureSettings(style='flange',width=80,length=55,flange_x=10,flange_y=12,flange_front_count=3,flange_back_count=2,flange_left_count=0,flange_right_count=2)
    assert len(ClosureKernel.flange_positions(s))==7
    a,b=ClosureKernel.generate(s)[0]
    assert solid(a,{},{}).intersect(solid(b,{},{})).Volume()<1e-6
    q=s.model_copy(update={'flange_holes':[(-45,0),(0,32),(45,0)]})
    assert ClosureKernel.flange_positions(q)==q.flange_holes
    assert len(ClosureKernel.generate(q)[0][1]['timeline']['features'])==3
    q=s.model_copy(update={'flange_holes':[]});assert len(ClosureKernel.generate(q)[0][1]['timeline']['features'])==0


@pytest.mark.parametrize('bad',[dict(flange_holes=[(0,0)]),dict(flange_holes=[(37,0)]),dict(flange_holes=[(34,0),(34,1)]),dict(flange_hole_diameter=12),dict(flange_thickness=23),dict(flange_corner_distance=40),dict(flange_holes=[(float('nan'),0)])])
def test_reject_unsafe_holes(bad):
    with pytest.raises(ValueError):ClosureKernel.generate(BoxClosureSettings(style='flange',**bad))


def test_wide_flange_print_layout():
    s=BoxClosureSettings(style='flange',flange_x=30,flange_y=25,flange_edge_distance=12,flange_corner_distance=18)
    a,b=[solid(o,{}, {}) for o in ClosureKernel.generate(s)[0]]
    assert a.BoundingBox().xmax+10<b.BoundingBox().xmin
    assert a.BoundingBox().zmin==pytest.approx(0,abs=1e-6) and b.BoundingBox().zmin==pytest.approx(0,abs=1e-6)


def test_recipe_and_class():
    p=Project();settings=dict(style='flange',layout='assembly',flange_front_count=3)
    expected=MechanicalService().execute(p,BoxClosureSettings(**settings))
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];parts=cad.box_closure(**settings)
    assert bridge.export()['objects']==expected.objects
    Box=cad.define_assembly_generator('FlangedBox','box_closure',**settings)
    a=Box(width=80,location=(100,0,0));ids=[o.id for o in a.parts];a.update(width=90)
    assert [o.id for o in a.parts]==ids and a.parameters['width']==90
    Custom=cad.define_assembly_generator('CustomFlange','box_closure',style='flange',layout='assembly',flange_holes=[(-34,0),(34,0)])
    custom=Custom(location=(250,0,0));assert 'flange_holes' not in custom.parameters
    custom.update(height=28);assert len(custom.parts)==2
