from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.services.organic_insert import InsertRecipe,_prepare_insert,study_insert,export_insert
from forma.services.organic_access import AccessRecipe,prepare_access,study_access,export_access
from forma.services.mesh_cavity import cavity_glb,CavityOptions,CavitySpec,_winding
from forma.services.mesh_editing import load,cut_glb,CutPlane,analyze_glb
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube

@pytest.fixture(scope='module')
def body():
    d,_=cavity_glb(cube(),20,CavityOptions(cavities=[CavitySpec(id='void',center_mm=(20,20,20),size_mm=(20,20,20),clearance_mm=0)]));_,b,_=cut_glb(d,CutPlane(offset=1.2));return b

def insert(**kw):
    return InsertRecipe(**({'center_xy_mm':(20,20),'floor_z_mm':10,'size_mm':(16,16),'rail_width_mm':1,'anchors':{'xy_mm':[[-4,0],[4,0]],'head_diameter_mm':4.4,'land_mm':.5,'pilot_depth_mm':4}}|kw))
def access(**kw):
    return AccessRecipe(**({'center_xy_mm':(20,20),'rim_z_mm':24,'size_mm':(36,36),'anchors':{'xy_mm':[[-14,0],[14,0],[0,-14],[0,14]],'head_diameter_mm':4.4,'land_mm':.5,'pilot_depth_mm':4}}|kw))
def tri(data):return np.concatenate([a['POSITION'][f] for a,f,_ in load(data)[3]])*20

def test_anchors_and_uv(body):
    s,q,d=_prepare_insert(body,20,insert());assert q['fastening_geometry_verified'] and not q['anchored'] and len(q['anchor_rows'])==2
    assert q['removed_shell_mm3']==pytest.approx(2*32*1.2**2*np.sin(2*np.pi/64)*4,rel=.001)
    t=tri(d)
    for x in (16,24):
        assert _winding(t,(x,20,8))==pytest.approx(0,abs=1e-4);assert _winding(t,(x,20,5))==pytest.approx(1,abs=1e-4)
    old,raw=unpack(body);new,b=unpack(d);assert b[:len(raw)]==raw and new['textures']==old['textures'] and analyze_glb(d)['closed_edge_manifold']
    assert s.Volume()==pytest.approx(16*16*2+2*16*1*5-2*np.pi*1.6**2*2)

@pytest.mark.parametrize('anchors',[{'xy_mm':[[-4,5],[4,5]]},{'xy_mm':[[0,0],[1,0]]},{'xy_mm':[[-4,0],[4,0]],'pilot_depth_mm':12},{'xy_mm':[[-4,0],[4,0]],'head_height_mm':9}])
def test_bad_anchors(body,anchors):
    with pytest.raises(ValueError):study_insert(body,20,insert(anchors=anchors))

def test_access_geometry(body):
    d,s,q=prepare_access(body,20,access());assert q['opening_area_mm2']==pytest.approx(400);assert len(q['anchor_rows'])==4 and q['vertical_removal_verified'];assert s.Volume()==pytest.approx(36*36*3-4*np.pi*1.6**2*3);assert analyze_glb(d)['closed_edge_manifold'];t=tri(d)
    assert _winding(t,(6,20,22))==pytest.approx(0,abs=1e-4);assert _winding(t,(6,20,19))==pytest.approx(1,abs=1e-4);assert _winding(t,(20,20,23))==pytest.approx(0,abs=1e-4)
@pytest.mark.parametrize('kw',[{'rim_z_mm':23},{'size_mm':(20,20)},{'size_mm':(50,50)},{'center_xy_mm':(5,5)},{'anchors':{'xy_mm':[[-7,0],[7,0]]}}])
def test_access_reject(body,kw):
    with pytest.raises(ValueError):study_access(body,20,access(**kw))

def test_closed_source():
    with pytest.raises(ValueError):study_access(cube(),20,access(rim_z_mm=40))
@pytest.mark.parametrize('recipe,study,export,stem',[(insert,study_insert,export_insert,'support-insert'),(access,study_access,export_access,'service-cover')])
def test_export_and_stale(body,recipe,study,export,stem):
    r=recipe();q=study(body,20,r)
    with pytest.raises(ValueError):export(body,20,r,q['snapshot'],False)
    with pytest.raises(ValueError):export(body,21,r,q['snapshot'],True)
    with ZipFile(BytesIO(export(body,20,r,q['snapshot'],True))) as z:
        assert z.testzip() is None and stem+'.step' in z.namelist();assert unpack(z.read('REFERENCE-only.glb'))[0]['extras']['forma_reference_only']
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume

def test_route(body,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);a=store.add('p',body,name='body',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    for kind,r in [('insert',insert()),('access',access())]:
        base={'project_id':'p','asset_id':a.id,'kind':kind,'recipe_json':r.model_dump_json()};res=c.post('/organic/seal-insert',data=base);assert res.status_code==200,res.text;t=res.json()['snapshot'];res=c.post('/organic/seal-insert',data={**base,'action':'export','snapshot':t,'confirmed':'true'});assert res.status_code==200,res.text;assert ZipFile(BytesIO(res.content)).testzip() is None
    assert store.read('p',a.id)[1]==body and len(store.list('p'))==1
