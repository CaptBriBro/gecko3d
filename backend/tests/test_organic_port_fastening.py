from io import BytesIO
from zipfile import ZipFile
import numpy as np
import pytest
import trimesh
from forma.services.organic_ports import PortRequest,PortSpec,prepare_ports,study_ports,export_ports,fitting
from forma.services.organic_port_fastening import PortFastening,drilled_fitting,blind_bottom
from forma.services.organic_seal import _tri
from forma.services.mesh_cavity import _winding
from forma.services.mesh_segmentation import unpack
from test_organic_ports import sample

@pytest.fixture(scope='module')
def combined(sample):
    src,s,r=sample
    raw=r.model_dump();raw['ports']['flange_diameter_mm']=26;raw['fastening']={};raw['seal']['closure_seats']=[{'xy_mm':[-80,0],'kind':'magnet'},{'xy_mm':[80,0],'kind':'pin'}]
    return src,s,PortRequest.model_validate(raw)

@pytest.fixture(scope='module')
def prepared(combined):return prepare_ports(*combined)

@pytest.mark.parametrize('kw',[{'pilot_mm':3.3},{'head_diameter_mm':3.4},{'pilot_depth_mm':1.5}])
def test_invalid_fastener(kw):
    with pytest.raises(ValueError):PortFastening(**kw)

@pytest.mark.parametrize('diam,pitch',[(16,8.5),(26,5),(26,11)])
def test_flange_geometry_rejection(sample,diam,pitch):
    _,_,r=sample;raw=r.model_dump();raw['ports']['flange_diameter_mm']=diam;raw['fastening']={'pitch_radius_mm':pitch}
    with pytest.raises(ValueError):PortRequest.model_validate(raw)

def test_cad_flange_holes():
    import cadquery as cq
    p=PortSpec(flange_diameter_mm=26);f=PortFastening();s,g=fitting(p);d=drilled_fitting(s,g,p,f)
    assert s.Volume()-d.Volume()==pytest.approx(2*np.pi*(f.clearance_mm/2)**2*p.flange_thickness_mm)
    for y in [-8.5,8.5]:
        probe=cq.Solid.makeCylinder(1.5,4,cq.Vector(0,y,-4));assert d.intersect(probe).Volume()<1e-7
    assert d.intersect(g).Volume()<1e-7

def test_combined_actual(combined,prepared):
    src,s,r=combined;b,l,_,q,*_=prepared;assert q['fastening']['geometry_verified'] and q['fastening']['fastener_count']==4 and not q['retention_verified'];assert q['seal']['closure_geometry_verified'] and q['seal']['groove_verified'] and q['open_ports']
    assert q['fastening']['removed_mm3']==pytest.approx(4*32*1.2**2*np.sin(2*np.pi/64)*5,rel=.001)
    for h in q['fastening']['holes']:
        x,y,z=h['center_mm'];t=_tri(b,s);assert _winding(t,(x,y,z+2))==pytest.approx(0,abs=1e-4);assert _winding(t,(x,y,z+5.4))==pytest.approx(1,abs=1e-4)
    for row in q['seal']['closure_seats']:
        x,y=row['center_xy_mm'];z=q['seal']['split_mm'];assert _winding(_tri(b,s),(x,y,z-2))==pytest.approx(0,abs=1e-4);assert _winding(_tri(l,s),(x,y,z+2))==pytest.approx(0,abs=1e-4)
    d,raw=unpack(src);dd,bb=unpack(b);assert bb[:len(raw)]==raw and d['textures']==dd['textures']

def test_bad_closure_and_pilot(combined,prepared):
    src,s,r=combined;raw=r.model_dump();raw['seal']['closure_seats'][0]['xy_mm']=[54,0]
    with pytest.raises(ValueError,match='esterna alla gola'):study_ports(src,s,PortRequest.model_validate(raw))
    b=prepared[0]
    with pytest.raises(ValueError):blind_bottom(b,s,-130,[(-18,0)],PortFastening())

def test_roundtrip_and_approval(combined,prepared):
    src,s,r=combined;q=prepared[3]
    with pytest.raises(ValueError):export_ports(src,s,r,q['snapshot'],False)
    raw=r.model_dump();raw['fastening']['pilot_depth_mm']=6
    with pytest.raises(ValueError):export_ports(src,s,PortRequest.model_validate(raw),q['snapshot'],True)
    with ZipFile(BytesIO(export_ports(src,s,r,q['snapshot'],True))) as z:
        assert z.testzip() is None and len([n for n in z.namelist() if n.startswith('REFERENCE-closure/')])==3
        assert trimesh.load(BytesIO(z.read('organic-body.stl')),file_type='stl').is_volume
        assert trimesh.load(BytesIO(z.read('parts/port-1.stl')),file_type='stl').is_volume

def test_route_combined(combined,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src,s,r=combined;pid=r.seal.mounting.electronics.project.id;store=OrganicArchive(tmp_path);a=store.add(pid,src,name='organic',mm_per_unit=s)
    app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    res=c.post('/organic/ports',data={'project_id':pid,'asset_id':a.id,'recipe_json':r.model_dump_json()});assert res.status_code==200,res.text;assert res.json()['fastening']['fastener_count']==4;assert len(store.list(pid))==1 and store.read(pid,a.id)[1]==src
