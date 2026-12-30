import math
from copy import deepcopy
import pytest
import cadquery as cq
from forma.cad.surface_grid import perforate
from forma.domain.face import GridParameters,FaceReference
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid

REF=FaceReference(fractions=(.5,.5,1),normal=(0,0,1),x_dir=(1,0,0))
def plate(w=50,h=40,t=3):return cq.Workplane('XY').rect(w,h).extrude(t).val()

@pytest.mark.parametrize('pattern',['hex','square','round'])
def test_exact_grid(pattern):
    p=plate();out,r=perforate(p,REF,GridParameters(pattern=pattern))
    assert out.isValid() and len(out.Solids())==1
    assert p.Volume()-out.Volume()==pytest.approx(r['removed_mm3'],abs=1e-5)
    assert 0<r['open_fraction']<1 and r['holes']>0
    assert not out.isInside(cq.Vector(0,0,1.5))
    assert out.isInside(cq.Vector(24,0,1.5))
    assert out.isInside(cq.Vector(4.5,0,1.5))

def test_border_and_density():
    p=plate();_,a=perforate(p,REF,GridParameters(pattern='square',pitch=10,border=2));_,b=perforate(p,REF,GridParameters(pattern='square',pitch=10,border=8));_,c=perforate(p,REF,GridParameters(pattern='square',pitch=15,border=2))
    assert b['holes']<a['holes'] and c['cells_per_cm2']<a['cells_per_cm2']

def test_wall_depth_and_no_cells():
    for params in [dict(depth=2),dict(depth=4),dict(border=25),dict(pitch=2,web=1.6)]:
        with pytest.raises(ValueError):perforate(plate(),REF,GridParameters(**params))

def test_nonrectangular_and_existing_hole():
    p=cq.Workplane('XY').circle(24).extrude(3).val().cut(cq.Solid.makeCylinder(3,3,cq.Vector(0,0,0)))
    ref=FaceReference(fractions=(.7,.5,1),normal=(0,0,1),x_dir=(1,0,0))
    out,r=perforate(p,ref,GridParameters(pattern='hex',angle=30,border=2))
    assert out.isValid() and not out.isInside(cq.Vector(0,0,1)) and out.isInside(cq.Vector(4,0,1)) and r['holes']>0

def test_side_face_bridge_update_remove_and_rollback():
    p=Project();b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];a=cad.box(3,45,36,location=(1.5,0,18));cad.face_grid(a,point=(3,0,18),normal=(1,0,0),x_dir=(0,1,0),pattern='square',pitch=10,depth=3)
    o=b.export()['objects'][0];f=cad.face_features(a)[0];assert f['kind']=='face_grid'
    s=solid(o,{o['id']:o},{});assert s.isValid() and not s.isInside(cq.Vector(1.5,0,18))
    cad.update_face_feature(a,f['id'],web=3.0);o2=b.export()['objects'][0];assert o2['timeline']['features'][0]['id']==f['id'] and solid(o2,{o2['id']:o2},{}).Volume()>s.Volume()
    snapshot=deepcopy(b.export()['objects']);
    with pytest.raises(ValueError):cad.update_face_feature(a,f['id'],depth=1)
    assert b.export()['objects']==snapshot
    cad.remove_face_feature(a,f['id']);o3=b.export()['objects'][0];assert solid(o3,{o3['id']:o3},{}).Volume()==pytest.approx(3*45*36)

def test_shell_wall_only():
    # Open box with 3mm walls and bottom; perforate side without machining opposite side.
    p=cq.Workplane('XY').box(44,40,30,centered=(True,True,False)).val().cut(cq.Workplane('XY',origin=(0,0,3)).box(38,34,30,centered=(True,True,False)).val())
    ref=FaceReference(fractions=(1,.5,.5),normal=(1,0,0),x_dir=(0,1,0));out,r=perforate(p,ref,GridParameters(pattern='round',pitch=10,depth=3,border=5))
    assert not out.isInside(cq.Vector(21,0,15)) and out.isInside(cq.Vector(-21,0,15))

@pytest.mark.parametrize('pattern',['diamond','triangle','voronoi'])
def test_advanced_planar_pattern(pattern):
    p=plate();out,r=perforate(p,REF,GridParameters(pattern=pattern,protect_radius=3))
    assert out.isValid() and r['holes']>0 and out.isInside(cq.Vector(0,0,1.5))
    assert p.Volume()-out.Volume()==pytest.approx(r['removed_mm3'],abs=1e-5)


def test_two_pitch_zones_and_keepout():
    p=plate(60,40);out,r=perforate(p,REF,GridParameters(pattern='square',pitch=12,pitch_right=7,protect_radius=4,protect_x=12,protect_y=0))
    assert out.isValid() and r['pitch_right_mm']==7 and out.isInside(cq.Vector(12,0,1.5)) and out.isInside(cq.Vector(0,0,1.5))
    assert p.Volume()-out.Volume()==pytest.approx(r['removed_mm3'],abs=1e-5)
