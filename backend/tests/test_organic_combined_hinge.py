from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import pytest
import trimesh
from forma.services.organic_hinge import (AnchoredHingeRequest,ClosureBridgeSpec,prepare_hinge,study_hinge_attachment,export_hinge_attachment,preview_hinge_attachment)
from forma.services.organic_seal import GasketSpec
from forma.services.organic_ports import PortSpec,PortFastening
from forma.services.organic_mounting import MountingRequest
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_editing import analyze_glb

ROOT=Path(__file__).resolve().parents[2]/'examples'/'organic-mounting-demo'
@pytest.fixture(scope='module')
def source():
    return (ROOT/'original.glb').read_bytes(),MountingRequest.model_validate_json((ROOT/'integrated'/'recipe.json').read_text())

def req(source,**kw):
    return AnchoredHingeRequest(**({'mounting':source[1],'face_x_mm':75,'bridge':ClosureBridgeSpec(y_mm=32),'gasket':GasketSpec(),'opening_deg':30}|kw))

def combined(source,**kw):return req(source,**({'ports':PortSpec(flange_diameter_mm=26),'port_fastening':PortFastening()}|kw))

def test_combined_seal(source):
    b,l,w,q=prepare_hinge(source[0],110,req(source));assert q['seal']['nominal_squeeze_pct']==pytest.approx(20) and q['seal']['nominal_fill_pct']==pytest.approx(78.125)
    assert q['closed_gasket_hardware_clear'] and q['groove_probes_after_drilling'] and not q['gasket_motion_verified'];assert q['ports'] is None
    assert {'gasket-perimeter-free','gasket-perimeter-proxy','closure-bridge'}<=w.keys()
    for p in (b,l):assert analyze_glb(p)['closed_edge_manifold']

def test_combined_ports(source):
    b,l,w,q=prepare_hinge(source[0],110,combined(source,opening_deg=90));assert q['ports']['open_ports'] and q['ports']['fastening']['fastener_count']==4
    assert q['port_centerline_after_drilling'] and q['port_hardware_clear_at_samples'] and q['sampled_angles_deg']==list(range(0,91,15));assert len(q['pilot_holes'])+len(q['bridge']['pilot_holes'])==4
    assert not q['physical_attachment_verified'] and not q['seal']['seal_verified']
    assert set(['port-1','port-2','gasket-port-1','gasket-port-2'])<=w.keys()
    for part in (b,l):
        orig,raw=unpack(source[0]);d,bb=unpack(part);assert bb[:len(raw)]==raw and d['textures']==orig['textures'];assert analyze_glb(part)['closed_edge_manifold']

def test_reject_tight_flank(source):
    with pytest.raises(ValueError,match='gola'):study_hinge_attachment(source[0],110,req(source,face_x_mm=65))

def test_invalid_combinations(source):
    with pytest.raises(ValueError,match='guarnizione'):combined(source,gasket=None)
    with pytest.raises(ValueError,match='senza porte'):req(source,port_fastening=PortFastening())
    with pytest.raises(ValueError,match='Flangia'):combined(source,ports=PortSpec())

def test_approval_and_export(source):
    r=combined(source,opening_deg=0);q=study_hinge_attachment(source[0],110,r)
    for other,confirm in [(r,False),(combined(source,opening_deg=15),True),(req(source,opening_deg=0),True)]:
        with pytest.raises(ValueError,match='Approvazione'):export_hinge_attachment(source[0],110,other,q['snapshot'],confirm)
    with ZipFile(BytesIO(export_hinge_attachment(source[0],110,r,q['snapshot'],True))) as z:
        assert z.testzip() is None
        assert {'ports/port-1.step','hinge/closure-bridge.step','REFERENCE-gasket/gasket-perimeter-proxy.step','REFERENCE-gasket/gasket-perimeter-free.stl'}<=set(z.namelist())
        for n in z.namelist():
            if n.endswith('.stl'):assert trimesh.load(BytesIO(z.read(n)),file_type='stl').is_volume
        d,_=unpack(z.read('REFERENCE-only.glb'));assert d['extras']['forma_reference_only'];assert not any('gasket-perimeter-free' in n.get('name','') for n in d['nodes'])
        assert json.loads(z.read('report.json'))['port_centerline_after_drilling']

def test_combined_http(source,tmp_path):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    src,m=source;pid=m.electronics.project.id if m.electronics else 'p';store=OrganicArchive(tmp_path);a=store.add(pid,src,name='source',mm_per_unit=110);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':pid,'asset_id':a.id,'recipe_json':req(source,opening_deg=0).model_dump_json()};res=c.post('/organic/hinge-attachment',data=base);assert res.status_code==200,res.text
    assert res.json()['groove_probes_after_drilling'];res=c.post('/organic/hinge-attachment',data={**base,'action':'preview'});assert res.status_code==200 and unpack(res.content)[0]['extras']['forma_reference_only'];assert store.read(pid,a.id)[1]==src
