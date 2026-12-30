from pathlib import Path
import numpy as np
import pytest
from pydantic import ValidationError
from forma.services.manufacturing_analysis import AnalysisOptions,analyze_manufacturing,thickness_screen,unsupported_screen
from forma.services.mesh_lattice import LatticeOptions,AutoDrain,SolidZone,lattice_glb
from forma.services.mesh_editing import analyze_glb
from test_mesh_editing import cube,F
from test_lattice_manufacturing import SRC,DRAINS


def opts(**kw):return LatticeOptions(**(dict(period_mm=16,voxel_mm=1,skin_mm=3,auto_drain=AutoDrain())|kw))

@pytest.mark.parametrize('width,expected',[(2,True),(5,False)])
def test_thickness_flat_wall(width,expected):
    v=np.zeros((32,32,12),bool);v[3:29,3:29,3:3+width]=True;flag=thickness_screen(v,1,3)
    assert bool(flag[16,16,3+width//2])==expected
    assert not np.any(flag&~v)

def test_support_step():
    a=np.zeros((12,12,10),bool);a[4:8,4:8,2:5]=True;a[2:10,2:10,5:7]=True
    up=unsupported_screen(a,1,'+z',0);down=unsupported_screen(a,1,'-z',0)
    assert up.sum()==48 and not down.any();assert not unsupported_screen(a,1,'+z',75).any()

def test_analysis_cube():
    r=analyze_manufacturing(cube(),20,AnalysisOptions());assert r['source_volume_mm3']==pytest.approx(64000);assert r['support']['flagged_voxels']==0 and r['closed_voids']['components']==0
    assert set(np.array(r['section']['codes']).ravel())<={0,1,2,3,4};assert len(r['orientation']['orientations'])==6
    assert r['thickness']['flagged_fraction']<.1

def test_reject_invalid_analysis():
    with pytest.raises(ValidationError):AnalysisOptions(voxel_mm=1,minimum_thickness_mm=2)
    with pytest.raises(ValueError):analyze_manufacturing(cube(F[:-1]),20,AnalysisOptions())
    with pytest.raises(ValueError,match='fuori inviluppo'):analyze_manufacturing(cube(),20,AnalysisOptions(section_mm=100))

@pytest.fixture(scope='module')
def auto():return lattice_glb(SRC.read_bytes(),20,opts())

def test_auto_drain_complete(auto):
    d,r=auto;assert r['automatic_drainage']['ports']<=3 and r['automatic_drainage']['candidate_trials']<=96
    assert r['drainage']['all_new_voids_exterior'] and not r['texture_preserved'];assert analyze_glb(d)['closed_edge_manifold']
    assert all(sum(a!=b for a,b in zip(p['start_mm'],p['end_mm']))==1 for p in r['automatic_drainage']['drains'])

def test_reanalysis_reconstructed(auto):
    d,r=auto;a=analyze_manufacturing(d,20,AnalysisOptions());assert a['closed_voids']['components']==0 and a['source_volume_mm3']==pytest.approx(r['material_volume_mm3'],rel=1e-6)
    assert a['thickness']['flagged_voxels']>0 and a['support']['flagged_voxels']>0

def test_deterministic_manual_replay(auto):
    _,r=auto;_,again=lattice_glb(SRC.read_bytes(),20,opts());assert again['automatic_drainage']==r['automatic_drainage']
    _,manual=lattice_glb(SRC.read_bytes(),20,opts(auto_drain=None,drains=r['automatic_drainage']['drains']));assert manual['material_volume_mm3']==pytest.approx(r['material_volume_mm3']);assert manual['drainage']==r['drainage']

def test_port_budget_and_partial():
    with pytest.raises(ValueError,match='non risolto'):lattice_glb(SRC.read_bytes(),20,opts(auto_drain=AutoDrain(max_ports=1)))
    _,r=lattice_glb(SRC.read_bytes(),20,opts(auto_drain=AutoDrain(max_ports=1),require_all_drained=False));assert r['automatic_drainage']['ports']==1 and r['drainage']['trapped_void_voxels']>0

def test_directions_and_keepout():
    _,r=lattice_glb(SRC.read_bytes(),20,opts(auto_drain=AutoDrain(directions=['-x','+x','-y','+y']),keepouts=[SolidZone(center_mm=(-16,-5.7,-.7),size_mm=(3,3,3))]));assert r['drainage']['all_new_voids_exterior'];assert all(p['start_mm'][2]==p['end_mm'][2] for p in r['drainage']['ports'])

@pytest.mark.parametrize('kw',[dict(auto_drain=AutoDrain(diameter_mm=2)),dict(drains=DRAINS),dict(target_removed_fraction=.15)])
def test_auto_options(kw):
    with pytest.raises(ValidationError):opts(**kw)

def test_analysis_api(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);a=store.add('p',cube(),name='source',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None))
    r=TestClient(app).post('/organic/manufacturing-analysis',data=dict(project_id='p',asset_id=a.id,options_json=AnalysisOptions().model_dump_json()));assert r.status_code==200,r.text;assert r.json()['source_sha256']==a.sha256 and len(store.list('p'))==1
