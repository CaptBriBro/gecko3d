import json
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.cad.organic_mounting import CartridgeRecipe
from forma.services.organic_mounting import MountingRequest, MountingAnchor, study_mounting, preview_mounting, apply_mounting, export_mounting, mounting_snapshot
from forma.services.organic_enclosure import OrganicEnclosureRequest
from forma.services.mesh_cavity import cavity_glb,CavityOptions,CavitySpec,_winding
from forma.services.mesh_editing import load
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube
from test_hybrid_spatial import study_fixture

@pytest.fixture(scope='module')
def source():return cube(),100

def recipe(**kw):return MountingRequest(**({'center_mm':(100,100,100),'angle_deg':15}|kw))
def anchors():return [MountingAnchor(xy_mm=(0,-18)),MountingAnchor(xy_mm=(0,18))]

def test_mounting_real_pocket_and_texture(source):
    data,s=source;req=recipe();r=study_mounting(data,s,req);assert r['pocket_mm']==[82,57,29] and r['split_mm']==114
    d,_=apply_mounting(data,s,req,r['snapshot'],True);orig,b=unpack(data);doc,raw=unpack(d)
    assert raw[:len(b)]==b and orig['meshes'][0]['primitives'][0]==doc['meshes'][0]['primitives'][0] and orig['textures']==doc['textures']
    assert doc['extras']['forma_mounting']['snapshot']==r['snapshot']
    assert not r['organic_attachment_verified']

def test_anchors_and_pilot(source):
    data,s=source;req=recipe(anchor_height_mm=5,anchors=anchors());r=study_mounting(data,s,req);assert r['anchor_geometry_verified'] and r['anchor_count']==2 and r['pocket_mm']==[82,57,33]
    d,_=apply_mounting(data,s,req,r['snapshot'],True);tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(d)[3]])*s;rot=np.array(r['rotation']);t=np.array(r['translation_mm'])
    for p,w in [((0,-18,-1),0),((2.5,-18,-1),1),((0,-18,-4),1),((0,-18,1),0)]:assert _winding(tri,rot@p+t)==pytest.approx(w,abs=1e-4)

def test_export(source):
    data,s=source;req=recipe(anchor_height_mm=5,anchors=anchors(),cartridge=CartridgeRecipe(frame_opening_mm=(48,25)));r=study_mounting(data,s,req);z=ZipFile(BytesIO(export_mounting(data,s,req,r['snapshot'],True)));assert z.testzip() is None
    for name in ['organic-body','organic-lid','cartridge-body','cartridge-lid','cartridge-panel']:
        m=trimesh.load(BytesIO(z.read(name+'.stl')),file_type='stl');assert m.is_volume
    assert 'cartridge-panel.step' in z.namelist();doc,_=unpack(z.read('REFERENCE-only.glb'));assert doc['extras']['forma_reference_only']
    import cadquery as cq
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        f=Path(tmp)/'body.step';f.write_bytes(z.read('cartridge-body.step'));shape=cq.importers.importStep(str(f)).val();rot=np.array(r['rotation']);t=np.array(r['translation_mm']);assert shape.isValid()
        for anchor in req.anchors:
            x,y=anchor.xy_mm
            assert not shape.isInside(cq.Vector(*(rot@[x,y,1.5]+t)),1e-6)
            assert shape.isInside(cq.Vector(*(rot@[x+2.6,y,1.5]+t)),1e-6)
    assert json.loads(z.read('report.json'))['anchor_count']==2

def test_preview_and_approval(source):
    data,s=source;req=recipe();d,_=unpack(preview_mounting(data,s,req));assert d['extras']['forma_reference_only'];t=mounting_snapshot(data,s,req)
    for q,confirmed in [(req,False),(recipe(angle_deg=25),True)]:
        with pytest.raises(ValueError,match='Approvazione'):apply_mounting(data,s,q,t,confirmed)

@pytest.mark.parametrize('kw',[dict(center_mm=(1,1,1)),dict(anchor_height_mm=5,anchors=[MountingAnchor(xy_mm=(-31,-18))]),dict(anchor_height_mm=5,anchors=[MountingAnchor(xy_mm=(37,0))]),dict(anchor_height_mm=5,anchors=[MountingAnchor(xy_mm=(0,0)),MountingAnchor(xy_mm=(1,0))])])
def test_invalid_geometry(source,kw):
    with pytest.raises(ValueError):study_mounting(*source,recipe(**kw))

def test_old_cavity_guard(source):
    d,s=source;d,_=cavity_glb(d,s,CavityOptions(cavities=[CavitySpec(id='old',center_mm=(100,100,170),size_mm=(10,10,10))]))
    with pytest.raises(ValueError,match='superficie connessa'):study_mounting(d,s,recipe())

def ecad_recipe(**kw):
    p,r=study_fixture(True);e=OrganicEnclosureRequest(project=p,recipe=r);c=CartridgeRecipe(width_mm=94,depth_mm=58,height_mm=45,screw_xy_mm=[(-38,-20),(38,-20),(-38,20),(38,20)],posts=[])
    return recipe(**({'electronics':e,'electronics_center_mm':(0,0,24),'cartridge':c}|kw))

def test_electronics_checked(source):
    r=study_mounting(*source,ecad_recipe());assert r['electronics']['nominal_envelopes_clear'];assert len(r['electronics']['entries'])==10;assert {e['kind'] for e in r['electronics']['entries']}=={'board','body','wire'}

def test_electronics_outside(source):
    with pytest.raises(ValueError,match='Ingombro ECAD'):study_mounting(*source,ecad_recipe(electronics_center_mm=(0,0,5)))

def test_electronics_collision(source):
    c=CartridgeRecipe(width_mm=94,depth_mm=58,height_mm=45,screw_xy_mm=[(-38,-20),(38,-20),(-38,20),(38,20)],posts=[{'xy_mm':[-20,0],'height_mm':27}])
    with pytest.raises(ValueError,match='Interferenza nominale'):study_mounting(*source,ecad_recipe(cartridge=c))

def test_api(source,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    data,s=source;req=recipe();store=OrganicArchive(tmp_path);a=store.add('p',data,name='source',mm_per_unit=s)
    app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'recipe_json':req.model_dump_json()};r=c.post('/organic/mounting',data=base);assert r.status_code==200,r.text;t=r.json()['snapshot'];assert len(store.list('p'))==1
    r=c.post('/organic/mounting',data={**base,'action':'apply','snapshot':t,'confirmed':'true'});assert r.status_code==200,r.text;assert r.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==data
    r=c.post('/organic/cartridge-kit',data={'project_id':'p','recipe_json':req.cartridge.model_dump_json()});assert r.status_code==200 and ZipFile(BytesIO(r.content)).testzip() is None
