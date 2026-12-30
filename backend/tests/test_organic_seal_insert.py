from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.services.organic_seal import GasketSpec,SealRequest,prepare_seal,study_seal,preview_seal,export_seal
from forma.services.organic_insert import InsertRecipe,study_insert,preview_insert,export_insert
from forma.services.organic_mounting import MountingRequest
from forma.services.fluidic import FluidRecipe
from forma.services.mesh_cavity import CavitySpec,CavityOptions,cavity_glb,_winding
from forma.services.mesh_editing import CutPlane,cut_glb,load
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube

def recipe(**kw):return SealRequest(**({'mounting':MountingRequest(center_mm=(100,100,100),angle_deg=15)}|kw))
def fluid(z):return FluidRecipe(inner_diameter_mm=3,wall_mm=2,separation_mm=2,nodes=[{'id':'a','point_mm':[85,100,z]},{'id':'b','point_mm':[115,100,z]}],edges=[{'first':'a','second':'b'}])
def test_gland_geometry_and_texture():
    src=cube();d,b,l,_,q,free,inst,*_=prepare_seal(src,100,recipe());assert q['groove_verified'] and not q['seal_verified'];assert q['nominal_squeeze_pct']==pytest.approx(20);assert q['nominal_fill_pct']==pytest.approx(78.125);assert q['removed_mm3']==pytest.approx(q['gland_volume_mm3'],rel=1e-5);assert free.Volume()==pytest.approx(inst.Volume());assert q['installed_proxy_width_mm']==pytest.approx(3.125)
    o,raw=unpack(src);dd,bb=unpack(d);assert bb[:len(raw)]==raw and dd['meshes'][0]['primitives'][0]==o['meshes'][0]['primitives'][0] and dd['textures']==o['textures']
    for side in (b,l):assert load(side)[3]
@pytest.mark.parametrize('kw',[dict(free_height_mm=1),dict(free_width_mm=3.5),dict(centerline_mm=(3,5))])
def test_reject_gland_parameters(kw):
    with pytest.raises(ValueError):GasketSpec(**kw)
@pytest.mark.parametrize('g',[GasketSpec(centerline_mm=(60,40)),GasketSpec(centerline_mm=(220,220))])
def test_reject_fit(g):
    with pytest.raises(ValueError):study_seal(cube(),100,recipe(gasket=g))
def test_hydraulic_isolation():
    d,b,l,_,r,*_=prepare_seal(cube(),100,recipe(hydraulic=fluid(60)));assert r['hydraulic']['removed_mm3']>0 and not r['hydraulic']['open_ports'];tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(b)[3]])*100;assert _winding(tri,(100,100,60))==pytest.approx(0,abs=1e-4);assert _winding(tri,(100,100,65))==pytest.approx(1,abs=1e-4)
    for z in (100,130):
        with pytest.raises(ValueError):study_seal(cube(),100,recipe(hydraulic=fluid(z)))
def test_seal_export_and_approval():
    src=cube();r=recipe();q=study_seal(src,100,r);assert unpack(preview_seal(src,100,r))[0]['extras']['forma_reference_only']
    with pytest.raises(ValueError):export_seal(src,100,r,q['snapshot'],False)
    with pytest.raises(ValueError):export_seal(src,101,r,q['snapshot'],True)
    with ZipFile(BytesIO(export_seal(src,100,r,q['snapshot'],True))) as z:
        assert z.testzip() is None and 'REFERENCE-gasket/gasket-free.step' in z.namelist()
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume
@pytest.fixture(scope='module')
def cavity():
    d,_=cavity_glb(cube(),20,CavityOptions(cavities=[CavitySpec(id='void',center_mm=(20,20,20),size_mm=(30,30,20),clearance_mm=0)]));_,b,_=cut_glb(d,CutPlane(offset=1.2));return d,b

def insert(**kw):return InsertRecipe(**({'center_xy_mm':(20,20),'floor_z_mm':10,'size_mm':(20,20)}|kw))
def test_insert_geometry_and_export(cavity):
    _,b=cavity;r=insert();q=study_insert(b,20,r);assert q['vertical_insertion_verified'] and not q['anchored'];assert q['volume_mm3']==pytest.approx(1400);assert unpack(preview_insert(b,20,r))[0]['extras']['forma_reference_only']
    with ZipFile(BytesIO(export_insert(b,20,r,q['snapshot'],True))) as z:assert z.testzip() is None and trimesh.load(BytesIO(z.read('support-insert.stl')),file_type='stl').is_volume
@pytest.mark.parametrize('kw',[dict(floor_z_mm=11),dict(center_xy_mm=(8,20)),dict(size_mm=(30,30)),dict(rail_height_mm=20)])
def test_insert_reject(cavity,kw):
    with pytest.raises(ValueError):study_insert(cavity[1],20,insert(**kw))
def test_insert_closed_or_stale(cavity):
    with pytest.raises(ValueError):study_insert(cavity[0],20,insert())
    q=study_insert(cavity[1],20,insert())
    with pytest.raises(ValueError):export_insert(cavity[1],20,insert(rail_height_mm=6),q['snapshot'],True)
def test_api(tmp_path,cavity):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='solid',mm_per_unit=100);b=store.add('p',cavity[1],name='opened',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    for kind,asset,r in [('seal',a,recipe()),('insert',b,insert())]:
        base={'project_id':'p','asset_id':asset.id,'kind':kind,'recipe_json':r.model_dump_json()};res=c.post('/organic/seal-insert',data=base);assert res.status_code==200,res.text;t=res.json()['snapshot'];res=c.post('/organic/seal-insert',data={**base,'action':'export','snapshot':t,'confirmed':'true'});assert res.status_code==200,res.text;assert ZipFile(BytesIO(res.content)).testzip() is None
    assert len(store.list('p'))==2 and store.read('p',a.id)[1]==src
