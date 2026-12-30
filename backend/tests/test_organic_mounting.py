import json
from io import BytesIO
from zipfile import ZipFile
import cadquery as cq
import pytest
from pydantic import ValidationError
from forma.cad.organic_mounting import CartridgeRecipe,MountPost,build_cartridge,check_enclosure_fit,export_cartridge

def recipe(**kw):return CartridgeRecipe(**kw)
def test_defaults():
    r=recipe();m=build_cartridge(r);assert m.body.isValid() and m.lid.isValid() and m.panel is None
    assert m.report['screw_count']==4 and m.report['post_count']==4 and m.report['screw_probes_verified']
    assert m.body.intersect(m.lid).Volume()<1e-7
    assert m.body.BoundingBox().zmax==pytest.approx(r.height_mm)
    assert m.lid.BoundingBox().zmin==pytest.approx(r.height_mm-r.lip_depth_mm)

def test_pilot_blind_depth():
    r=recipe();m=build_cartridge(r);x,y=r.screw_xy_mm[0]
    def contains(s,x,y,z):return s.isInside(cq.Vector(x,y,z),1e-6)
    assert not contains(m.body,x,y,r.height_mm-1)
    assert contains(m.body,x,y,r.height_mm-r.screw_depth_mm-.5)
    p=r.posts[0];x,y=p.xy_mm;assert not contains(m.body,x,y,r.floor_mm+p.height_mm-1)
    assert contains(m.body,x,y,r.floor_mm+p.height_mm-p.pilot_depth_mm-.5)
    assert not contains(m.lid,*r.screw_xy_mm[0],r.height_mm+1)

def test_frame_panel():
    r=recipe(frame_opening_mm=(48,25));m=build_cartridge(r);assert m.panel is not None
    assert m.panel.Volume()==pytest.approx(52*29*1)
    assert m.panel.intersect(m.lid).Volume()<1e-7
    assert m.panel.BoundingBox().zmax==pytest.approx(r.height_mm+r.lid_mm)
    assert not m.lid.isInside(cq.Vector(0,0,r.height_mm+.5),1e-6)
    assert m.lid.isInside(cq.Vector(25,0,r.height_mm+.5),1e-6)

def test_custom_two_screws_no_lip_no_posts():
    m=build_cartridge(recipe(screw_xy_mm=[(-30,0),(30,0)],posts=[],lip_depth_mm=0,corner_mm=0));assert m.report['screw_count']==2 and m.report['post_count']==0
    assert m.lid.BoundingBox().zmin==pytest.approx(24)

@pytest.mark.parametrize('kw',[{'wall_mm':15,'width_mm':20},{'screw_pilot_mm':4},{'head_depth_mm':3},{'frame_opening_mm':(100,20)},{'corner_mm':30},{'lip_depth_mm':24}])
def test_invalid_dimensions(kw):
    with pytest.raises(ValidationError):recipe(**kw)

@pytest.mark.parametrize('kw',[{'screw_xy_mm':[(39,0),(-30,0)]},{'screw_xy_mm':[(0,0),(1,0)]},{'screw_xy_mm':[(34,0),(-30,0)]},{'posts':[MountPost(xy_mm=(0,0),height_mm=23)]},{'posts':[MountPost(xy_mm=(31,18))]},{'frame_opening_mm':(64,34)},{'head_diameter_mm':25}])
def test_invalid_geometry(kw):
    with pytest.raises(ValueError):build_cartridge(recipe(**kw))

def test_fit():
    r=recipe();a=check_enclosure_fit(r,{'assembly_size_mm':[69.62,26.08,30.15],'placement':{'clearance_mm':1}});assert not a['fits_nominal_envelope']
    assert a['required_cavity_mm']==[81,56,28]
    b=check_enclosure_fit(r,{'assembly_size_mm':[90,60,30],'placement':{'clearance_mm':1}});assert b['fits_nominal_envelope'] and not b['organic_attachment_verified']

@pytest.mark.parametrize('opening',[None,(48,25)])
def test_export(opening):
    with ZipFile(BytesIO(export_cartridge(recipe(frame_opening_mm=opening)))) as z:
        assert z.testzip() is None
        p=json.loads(z.read('report.json'));assert len(p['reimport'])==(6 if opening else 4);assert all(x['valid'] for x in p['reimport'].values())
