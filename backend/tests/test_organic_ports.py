from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.services.organic_ports import PortSpec,PortRequest,prepare_ports,study_ports,preview_ports,export_ports,fitting
from forma.services.organic_seal import SealRequest,_tri
from forma.services.organic_mounting import MountingRequest
from forma.services.mesh_cavity import _winding
from forma.services.mesh_segmentation import unpack
from test_mesh_editing import cube

@pytest.fixture(scope='module')
def sample():
    p=Path(__file__).resolve().parents[2]/'examples/organic-seal-demo';s=SealRequest.model_validate_json((p/'seal/recipe.json').read_text());s.hydraulic=None;return (p/'original.glb').read_bytes(),110,PortRequest(seal=s)

def modify(r,**kw):return PortRequest.model_validate({**r.model_dump(),'ports':{**r.ports.model_dump(),**kw}})

def test_fitting():
    p=PortSpec();s,g=fitting(p);assert s.isValid() and g.isValid() and s.intersect(g).Volume()<1e-6
    assert g.Volume()==pytest.approx(np.pi*8*1.4*1.5)

@pytest.mark.parametrize('kw',[dict(bore_mm=3),dict(flange_diameter_mm=8),dict(gasket_height_mm=3),dict(gasket_width_mm=2),dict(spacing_mm=15),dict(crown_z_mm=-124)])
def test_invalid_dimensions(kw):
    with pytest.raises(ValueError):PortSpec(**kw)

def test_actual_ports(sample):
    src,scale,r=sample;b,l,k,q,*_=prepare_ports(src,scale,r);assert q['open_ports'] and not q['seal_verified'] and not q['retention_verified']
    assert len(q['ports'])==2 and q['nominal_gasket_squeeze_pct']==pytest.approx(20) and q['nominal_gasket_fill_pct']==pytest.approx(87.5)
    assert q['retained_centerline_mm']==pytest.approx(60+36-24+6*np.pi)
    assert q['retained_lumen_cad_mm3']==pytest.approx(q['retained_centerline_mm']*np.pi*4)
    a=_tri(b,scale)
    for p,w in [((-18,0,-129),0),((18,0,-129),0),((0,0,-100),0),((0,0,-110),1),((0,0,-55),0)]:assert _winding(a,p)==pytest.approx(w,abs=1e-4)
    d,raw=unpack(src);dd,bb=unpack(b);assert bb[:len(raw)]==raw and d['textures']==dd['textures']
    assert q['seal']['mounting']['electronics'] is not None

@pytest.mark.parametrize('kw',[dict(bottom_z_mm=-75,crown_z_mm=-45),dict(center_xy_mm=(100,100)),dict(crown_z_mm=-80),dict(bottom_z_mm=-165)])
def test_geometry_rejection(sample,kw):
    src,s,r=sample
    with pytest.raises(ValueError):study_ports(src,s,modify(r,**kw))

def test_export(sample):
    src,s,r=sample;q=study_ports(src,s,r);doc,_=unpack(preview_ports(src,s,r));assert doc['extras']['forma_reference_only']
    with pytest.raises(ValueError):export_ports(src,s,r,q['snapshot'],False)
    with pytest.raises(ValueError):export_ports(src,s,modify(r,spacing_mm=38),q['snapshot'],True)
    with ZipFile(BytesIO(export_ports(src,s,r,q['snapshot'],True))) as z:
        assert z.testzip() is None and 'parts/port-1.step' in z.namelist() and 'parts/port-2.stl' in z.namelist()
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume

def test_old_channel_rejected(sample):
    from forma.services.fluidic import FluidRecipe
    _,_,r=sample;d=r.model_dump();d['seal']['hydraulic']=FluidRecipe(nodes=[{'id':'a','point_mm':[-15,0,-100]},{'id':'b','point_mm':[15,0,-100]}],edges=[{'first':'a','second':'b'}]).model_dump()
    with pytest.raises(ValueError):PortRequest.model_validate(d)

def test_route_and_archive(sample,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src,s,r=sample;pid=r.seal.mounting.electronics.project.id;store=OrganicArchive(tmp_path);a=store.add(pid,src,name='organic',mm_per_unit=s)
    app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':pid,'asset_id':a.id,'recipe_json':r.model_dump_json()};res=c.post('/organic/ports',data=base);assert res.status_code==200,res.text
    res=c.post('/organic/ports',data={**base,'action':'export','snapshot':res.json()['snapshot'],'confirmed':'true'});assert res.status_code==200,res.text;assert ZipFile(BytesIO(res.content)).testzip() is None;assert len(store.list(pid))==1 and store.read(pid,a.id)[1]==src
