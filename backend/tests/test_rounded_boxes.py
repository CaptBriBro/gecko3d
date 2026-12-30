import math
import pytest
from forma.cad.nest import NestKernel as N
from forma.cad.access import AccessKernel as A
from forma.cad.closures import ClosureKernel as C
from forma.cad.rounded_box import RoundedBox as R
from forma.domain.nest import NestSettings as S
from forma.domain.mechanical import BoxClosureSettings as B
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

@pytest.mark.parametrize('style',['flange','snap','recess','slide','hinge'])
def test_rounded_closure(style):
 s=B(style=style,corner_radius=5,layout='assembly')
 parts,_=C.generate(s)
 shapes=[A.shape(p) for p in parts]
 assert all(a.isValid() and len(a.Solids())==1 for a in shapes)
 assert all(a.intersect(b).Volume()<1e-5 for i,a in enumerate(shapes) for b in shapes[i+1:])
 assert parts[0]['timeline']['profile']['kind']=='mixed'
 assert parts[1]['timeline']['profile']['kind']=='mixed'

def test_exact_rounded_nest_volume():
 s=S(width=100,length=64,corner_radius=10,inner_corner_radius=8,left_enabled=False,right_enabled=False,chambers=1,screw_count=0,screw_style='boss')
 parts,_=N.generate(s)
 area=lambda w,l,r:w*l-(4-math.pi)*r*r
 assert A.shape(parts[0]).Volume()==pytest.approx(area(s.width,s.length,10)*s.height-area(s.width-2*s.wall,s.length-2*s.wall,8)*(s.height-s.floor))
 assert A.shape(parts[1]).Volume()==pytest.approx(area(s.width,s.length,10)*s.lid)

def test_incompatible_radii_and_holes():
 for args in [dict(corner_radius=12,inner_corner_radius=1),dict(corner_radius=44),dict(corner_radius=15,screw_style='boss',lid_holes=[(-48,-29)])]:
  with pytest.raises(ValueError):N.generate(S(**args))
 with pytest.raises(ValueError):C.generate(B(style='flange',corner_radius=15,flange_holes=[(35,27)]))

def test_free_walls_diagonal_and_position():
 s=S(width=120,length=90,chamber_mode='free',corner_radius=8,screw_style='boss',left_enabled=False,right_enabled=False,screw_count=0,free_walls=[(-40,-20,40,20,2,30,8,6),(0,20,0,42,2,0,0,0)])
 p,_=N.generate(s);fs=p[0]['timeline']['features'];f=next(f for f in fs if f.get('label')=='Ingresso parete libera 1')
 pts=f['section']['profile']['points'];cx=sum(a for a,b in pts)/4;cy=sum(b for a,b in pts)/4
 assert cx==pytest.approx(-40+30*80/math.hypot(80,40));assert cy==pytest.approx(-20+30*40/math.hypot(80,40))
 assert A.shape(p[0]).isValid()
 with pytest.raises(ValueError,match='Ingresso fuori'):N.generate(s.model_copy(update={'free_walls':[(-40,-20,40,20,2,2,8,6)]}))

def test_per_instance_radius():
 p=Project();cad=Bridge([], '',p.model_dump(mode='json')).install()['cad'];C=cad.define_assembly_generator('RoundedBox','box_closure',style='flange',layout='assembly',corner_radius=0)
 a=C(name='A');b=C(name='B',location=(200,0,0));ids=[x.id for x in b.parts];b.update(corner_radius=5)
 assert a.parameters['corner_radius']==0 and b.parameters['corner_radius']==5 and [x.id for x in b.parts]==ids


def test_free_walls_class_and_radius_update():
 p=Project();cad=Bridge([], '',p.model_dump(mode='json')).install()['cad'];C=cad.define_assembly_generator('FreeNest','modular_nest',width=100,length=64,corner_radius=3,chamber_mode='free',free_walls=[(0,-29,0,29,2,20,7,5)],left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0)
 a=C();ids=[x.id for x in a.parts];a.update(corner_radius=6)
 assert 'free_walls' not in a.parameters and a.parameters['corner_radius']==6 and [x.id for x in a.parts]==ids


def test_rounded_portal_pair():
 from forma.domain.access import PortalSettings
 p,_=A.portal(PortalSettings(corner_radius_a=3,corner_radius_b=5))
 assert all(o['timeline']['profile']['kind']=='mixed' for o in p)
 assert all(A.shape(o).isValid() for o in p)
 with pytest.raises(ValueError):A.portal(PortalSettings(corner_radius_b=16))

def test_rounded_nests_mate_with_different_radii():
 a=S(corner_radius=4,screw_style='boss',right_open=True)
 b=S(width=120,corner_radius=6,screw_style='boss',left_open=True,chambers=2)
 assert N.mating_offset(a,b)==pytest.approx((110.25,0,0))
