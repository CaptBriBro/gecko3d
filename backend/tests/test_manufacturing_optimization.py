import json
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import pytest
import trimesh
from pydantic import ValidationError
from forma.services.mesh_lattice import LatticeOptions,AutoDrain,ReinforcementZone,lattice_glb
from forma.services.manufacturing_optimization import PrintJobOptions,prepare_print_job,export_print_job,clearance_probe
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_editing import analyze_glb
from test_mesh_editing import cube
from test_lattice_manufacturing import SRC

ZONE=ReinforcementZone(center_mm=(0,0,0),size_mm=(12,12,12),transition_mm=5,threshold_boost=.35)
def options(**kw):return LatticeOptions(**(dict(period_mm=16,voxel_mm=1,skin_mm=3,auto_drain=AutoDrain(),final_target_removed_fraction=.11,target_tolerance=.003,drain_probe_diameter_mm=3)|kw))

@pytest.fixture(scope='module')
def optimized():return lattice_glb(SRC.read_bytes(),20,options(reinforcements=[ZONE]))

def test_final_target_and_report(optimized):
    d,r=optimized;t=r['final_target'];assert abs(r['removed_fraction']-.11)<=.003 and t['error_fraction']<=.003 and len(t['trials'])<=12
    assert r['drainage']['all_new_voids_exterior'] and not r['texture_preserved'] and analyze_glb(d)['closed_edge_manifold']
    doc,_=unpack(d);assert doc['meshes'][0]['extras']['forma_lattice']['final_target']['solved_threshold']==t['solved_threshold']
    assert r['options']['final_target_removed_fraction']==.11
    assert r['reinforcement_regions'][0]['eligible_core_voxels']>0
    assert r['drainage']['clearance_probe']['unreachable_center_voxels']>0

def test_replay_final_target(optimized):
    _,r=optimized;t=r['final_target']['solved_threshold'];_,rr=lattice_glb(SRC.read_bytes(),20,options(final_target_removed_fraction=None,threshold_low=t,threshold_high=t,reinforcements=[ZONE]))
    assert rr['removed_fraction']==pytest.approx(r['removed_fraction']);assert rr['drainage']==r['drainage']

def test_reinforcement_preserves_material():
    src=SRC.read_bytes();base=dict(period_mm=16,voxel_mm=1,skin_mm=3);weak=ReinforcementZone(center_mm=(0,0,0),size_mm=(12,12,12),transition_mm=5,threshold_boost=.01)
    _,a=lattice_glb(src,20,LatticeOptions(**base,reinforcements=[weak]));d,b=lattice_glb(src,20,LatticeOptions(**base,reinforcements=[ZONE]));assert b['removed_mm3']<a['removed_mm3'] and b['reinforcement_regions'][0]['retained_eligible_fraction']>a['reinforcement_regions'][0]['retained_eligible_fraction'];assert b['texture_preserved'];doc,raw=unpack(src);dd,bb=unpack(d);assert bb[:len(raw)]==raw and dd['meshes'][0]['primitives'][0]==doc['meshes'][0]['primitives'][0]

@pytest.mark.parametrize('kw',[dict(auto_drain=None),dict(threshold_high=.5),dict(require_all_drained=False),dict(target_removed_fraction=.15),dict(drain_probe_diameter_mm=1)])
def test_invalid_options(kw):
    with pytest.raises(ValidationError):options(**kw)

def test_unreachable_target():
    # Stub only candidate geometry calls to check bounded search and rejection, not geometry.
    from unittest.mock import patch
    with patch('forma.services.mesh_lattice.lattice_glb',side_effect=ValueError('invalid')) as call:
        from forma.services.manufacturing_optimization import calibrate_drained
        with pytest.raises(ValueError,match='12 tentativi'):calibrate_drained(b'',20,options())
        assert call.call_count==12

def test_probe_restricts_narrow_passage():
    remain=np.ones((24,24,24),bool);remain[7:17,7:17,7:17]=False;remain[:7,11,11]=False;new=np.zeros_like(remain);new[7:17,7:17,7:17]=True
    a=clearance_probe(remain,new,1,3);assert a['eligible_center_voxels']>0 and a['accessible_center_voxels']==0
    remain[:7,9:14,9:14]=False;b=clearance_probe(remain,new,1,3);assert b['accessible_center_voxels']==b['eligible_center_voxels']

@pytest.mark.parametrize('axis',['+x','-x','+y','-y','+z','-z'])
def test_print_pose(axis):
    m,r=prepare_print_job(cube(),20,PrintJobOptions(build_axis=axis,bed_mm=(100,120,100)))
    assert r['fits_bed'] and not r['slicer_executed'];assert np.allclose(m.bounds,[[30,40,0],[70,80,40]]);assert m.volume==pytest.approx(64000)
    matrix=np.asarray(r['transform_local_mm_to_bed']);v=np.zeros(3);v['xyz'.index(axis[1])]=1 if axis[0]=='+' else -1;assert np.allclose(matrix[:3,:3]@v,[0,0,1]);assert np.linalg.det(matrix[:3,:3])==pytest.approx(1)

def test_print_bed_reject():
    with pytest.raises(ValueError,match='oltre volume'):prepare_print_job(cube(),20,PrintJobOptions(bed_mm=(45,50,50)))
    with pytest.raises(ValidationError):PrintJobOptions(nozzle_mm=.2,layer_mm=.3)

def test_print_export(optimized):
    d,r=optimized;o=PrintJobOptions(build_axis='-x');z=ZipFile(BytesIO(export_print_job(d,20,o)));assert z.testzip() is None
    a=json.loads(z.read('report.json'));assert not a['slicer_executed'] and a['volume_mm3']==pytest.approx(r['material_volume_mm3'],rel=1e-6)
    for ext in ['3mf','stl']:
        m=trimesh.load(BytesIO(z.read('print.'+ext)),file_type=ext,force='mesh');assert m.is_volume and np.allclose(m.bounds,a['bounds_mm'],atol=.0002);assert m.volume==pytest.approx(a['volume_mm3'],rel=1e-5)

def test_print_job_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);a=store.add('p',cube(),name='source',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base=dict(project_id='p',asset_id=a.id,options_json=PrintJobOptions().model_dump_json());r=c.post('/organic/print-job',data=base);assert r.status_code==200,r.text;assert r.json()['source_sha256']==a.sha256
    r=c.post('/organic/print-job',data={**base,'action':'export'});assert r.status_code==200 and ZipFile(BytesIO(r.content)).testzip() is None and len(store.list('p'))==1
