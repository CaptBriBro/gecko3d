import json
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import pytest
from pydantic import ValidationError
from forma.services.mesh_lattice import LatticeOptions,SolidZone,lattice_glb,export_lattice
from forma.services.mesh_editing import load,analyze_glb,CutPlane,cut_glb
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_cavity import cavity_glb,CavityOptions,CavitySpec,_winding
from test_mesh_editing import cube,F

@pytest.fixture(scope='module')
def gyroid():return lattice_glb(cube(),20,LatticeOptions())

def test_gyroid_texture_and_volume(gyroid):
    out,r=gyroid;d,b=unpack(cube());dd,bb=unpack(out)
    assert bb[:len(b)]==b and dd['meshes'][0]['primitives'][0]==d['meshes'][0]['primitives'][0] and dd['textures']==d['textures'] and dd['nodes']==d['nodes']
    assert r['texture_preserved'] and r['retained_material_voxel_connected'] and r['closed_void_components']>=1
    assert r['conditional_clearance_lower_mm']>=2.5 and r['removed_fraction']>.15
    assert r['source_volume_mm3']==pytest.approx(r['material_volume_mm3']+r['removed_mm3']);assert analyze_glb(out)['closed_edge_manifold']

def test_schwarz():
    out,r=lattice_glb(cube(),20,LatticeOptions(pattern='schwarz_p'));assert r['closed_void_components']>1 and analyze_glb(out)['closed_edge_manifold']

def test_denser_sheet_removes_less(gyroid):
    _,r=lattice_glb(cube(),20,LatticeOptions(threshold_low=.55,threshold_high=.55));assert r['removed_mm3']<gyroid[1]['removed_mm3']

def test_gradient_and_keepout():
    o=LatticeOptions(threshold_low=.25,threshold_high=.65,keepouts=[SolidZone(center_mm=(20,20,20),size_mm=(8,8,8))]);out,r=lattice_glb(cube(),20,o)
    bands=[b['retained_fraction'] for b in r['bands']];assert bands[0]<bands[1]<bands[2]
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    for p in [(20,20,20),(16,16,16),(24,24,24)]:assert _winding(tri,p)==pytest.approx(1,abs=1e-5)
    new=load(out)[3][-1][0]['POSITION']*20
    assert np.all(np.any(np.abs(new-20)>4,axis=1))

def test_existing_cavity_preserved():
    src,_=cavity_glb(cube(),20,CavityOptions(cavities=[CavitySpec(id='pcb',center_mm=(20,20,20),size_mm=(8,8,8))]));out,r=lattice_glb(src,20,LatticeOptions())
    d,b=unpack(src);dd,bb=unpack(out);assert bb[:len(b)]==b and dd['meshes'][0]['primitives'][:2]==d['meshes'][0]['primitives']
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    assert _winding(tri,(20,20,20))==pytest.approx(0,abs=1e-5);assert r['conditional_clearance_lower_mm']>=2.5

@pytest.mark.parametrize('kw',[{'period_mm':8},{'skin_mm':1},{'threshold_low':0},{'threshold_high':1},{'voxel_mm':0}])
def test_invalid_options(kw):
    with pytest.raises(ValidationError):LatticeOptions(**kw)

@pytest.mark.parametrize('data,scale,o',[(cube(F[:-1]),20,LatticeOptions()),(cube(),0,LatticeOptions()),(cube(),20,LatticeOptions(skin_mm=25)),(cube(),2000,LatticeOptions())])
def test_invalid_source(data,scale,o):
    with pytest.raises(ValueError):lattice_glb(data,scale,o)

def test_export_and_section(gyroid):
    import trimesh
    with ZipFile(BytesIO(export_lattice(cube(),20,LatticeOptions()))) as z:
        assert z.testzip() is None;report=json.loads(z.read('report.json'));m=trimesh.load(BytesIO(z.read('lattice.stl')),file_type='stl');assert m.is_volume and m.volume==pytest.approx(report['material_volume_mm3'],rel=1e-5)
    # True section of the output, not a separately generated illustrative lattice.
    a,b,r=cut_glb(gyroid[0],CutPlane(offset=.991));assert r['volume_error_local3']<1e-4;assert all(analyze_glb(d)['closed_edge_manifold'] for d in (a,b))

def test_route_and_lineage(tmp_path):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'options_json':LatticeOptions(pattern='schwarz_p',threshold_low=.55,threshold_high=.55).model_dump_json()}
    res=c.post('/organic/lattice',data={**base,'action':'study'});assert res.status_code==200 and res.json()['texture_preserved']
    res=c.post('/organic/lattice',data={**base,'action':'preview'});assert res.status_code==200 and len(store.list('p'))==1
    res=c.post('/organic/lattice',data={**base,'action':'save'});assert res.status_code==200 and res.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==src
    res=c.post('/organic/lattice',data={**base,'action':'export'});assert res.status_code==200 and ZipFile(BytesIO(res.content)).testzip() is None
