from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.services.organic_hinge import AnchoredHingeRequest,prepare_hinge,study_hinge_attachment,preview_hinge_attachment,export_hinge_attachment,_blind_on_x
from forma.services.organic_mounting import MountingRequest
from forma.services.mesh_editing import load,analyze_glb,CutPlane,cut_glb
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_cavity import _winding
from test_mesh_editing import cube

def recipe(**kw):return AnchoredHingeRequest(**({'mounting':MountingRequest(center_mm=(100,100,100),angle_deg=15),'face_x_mm':175,'hinge_y_mm':100}|kw))

def test_anchored_hinge_geometry():
    src=cube();b,l,parts,r=prepare_hinge(src,100,recipe());assert set(parts)=={'fixed','moving','pin','adapter-fixed','adapter-moving'};assert r['sampled_angles_deg']==list(range(0,91,15));assert r['cad_clear_at_samples'] and r['hardware_shell_halfspace_clear_at_samples'] and not r['physical_attachment_verified']
    for side,hole in zip((b,l),r['pilot_holes']):
        x,y,z=hole['center_mm'];tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(side)[3]])*100
        for pt,w in [((x-2,y,z),0),((x-6,y,z),1),((x-2,y+2,z),1)]:assert _winding(tri,pt)==pytest.approx(w,abs=1e-4)
        assert analyze_glb(side)['closed_edge_manifold']
        d,raw=unpack(side);orig,bin=unpack(src);assert raw[:len(bin)]==bin and d['textures']==orig['textures'] and any('TEXCOORD_0' in a for a,_,_ in load(side)[3])
    assert r['trim_removed_mm3']==pytest.approx(25*200*200,rel=1e-6)
    assert sum(p['removed_mm3'] for p in r['pilot_holes'])==pytest.approx(2*64/2*1.2**2*np.sin(2*np.pi/64)*5,rel=.001)

@pytest.mark.parametrize('kw',[dict(face_x_mm=120),dict(face_x_mm=20),dict(hinge_y_mm=197),dict(pilot_depth_mm=30,face_x_mm=145)])
def test_rejected_fit(kw):
    with pytest.raises(ValueError):study_hinge_attachment(cube(),100,recipe(**kw))

def test_invalid_dimensions():
    with pytest.raises(ValueError):recipe(pilot_mm=3)
    with pytest.raises(ValueError):recipe(opening_deg=91)
    with pytest.raises(ValueError):recipe(pad_width_mm=12)

def test_approval_and_zip():
    src=cube();r=recipe(opening_deg=30);q=study_hinge_attachment(src,100,r);token=q['snapshot']
    for rr,ok in [(r,False),(recipe(opening_deg=45),True)]:
        with pytest.raises(ValueError,match='Approvazione'):export_hinge_attachment(src,100,rr,token,ok)
    with ZipFile(BytesIO(export_hinge_attachment(src,100,r,token,True))) as z:
        assert z.testzip() is None and 'hinge/adapter-fixed.step' in z.namelist() and 'cartridge/cartridge-body.step' in z.namelist()
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume
        d,_=unpack(z.read('REFERENCE-only.glb'));assert d['extras']['forma_reference_only']

def test_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src=cube();store=OrganicArchive(tmp_path);a=store.add('p',src,name='source',mm_per_unit=100);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'recipe_json':recipe(opening_deg=0).model_dump_json()};res=c.post('/organic/hinge-attachment',data=base);assert res.status_code==200,res.text
    token=res.json()['snapshot'];res=c.post('/organic/hinge-attachment',data={**base,'action':'preview'});assert res.status_code==200;assert unpack(res.content)[0]['extras']['forma_reference_only']
    res=c.post('/organic/hinge-attachment',data={**base,'action':'export','snapshot':token,'confirmed':'true'});assert res.status_code==200 and ZipFile(BytesIO(res.content)).testzip() is None
    assert len(store.list('p'))==1 and store.read('p',a.id)[1]==src

def test_bridge_geometry_and_roundtrip():
    import cadquery as cq
    from forma.services.organic_hinge import ClosureBridgeSpec
    src=cube();r=recipe(bridge=ClosureBridgeSpec(y_mm=135),opening_deg=30);b,l,parts,q=prepare_hinge(src,100,r)
    assert q['bridge']['through_holes_verified'] and q['bridge']['remove_before_opening'] and not q['bridge']['retention_verified']
    plate=parts['closure-bridge'];assert plate.isValid()
    for side,row in zip((b,l),q['bridge']['pilot_holes']):
        x,y,z=row['center_mm'];tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(side)[3]])*100
        for pt,w in [((x-2,y,z),0),((x-6,y,z),1),((x-2,y+2,z),1)]:assert _winding(tri,pt)==pytest.approx(w,abs=1e-4)
        probe=cq.Solid.makeCylinder(1,4,cq.Vector(x-.5,y,z),cq.Vector(1,0,0));assert plate.intersect(probe).Volume()<1e-6
        assert analyze_glb(side)['closed_edge_manifold']
    with ZipFile(BytesIO(export_hinge_attachment(src,100,r,q['snapshot'],True))) as z:assert 'hinge/closure-bridge.step' in z.namelist() and trimesh.load(BytesIO(z.read('hinge/closure-bridge.stl')),file_type='stl').is_volume

@pytest.mark.parametrize('y',[100,197])
def test_bridge_reject_location(y):
    from forma.services.organic_hinge import ClosureBridgeSpec
    with pytest.raises(ValueError):prepare_hinge(cube(),100,recipe(bridge=ClosureBridgeSpec(y_mm=y),opening_deg=0))
