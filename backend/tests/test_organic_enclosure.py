import json
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import numpy as np
import pytest
import trimesh
from forma.cad.model import create
from forma.services.organic_enclosure import (OrganicEnclosureRequest,EnclosurePlacement,study_enclosure,preview_enclosure,apply_enclosure,export_enclosure,snapshot)
from forma.services.mesh_editing import load,analyze_glb
from forma.services.mesh_segmentation import unpack
from forma.services.mesh_cavity import _winding,CavityOptions,CavitySpec,cavity_glb
from test_mesh_editing import cube,F
from test_hybrid_spatial import study_fixture

@pytest.fixture(scope='module')
def setup():
    p,r=study_fixture(True)
    extra=create('box',{'width':6,'depth':6,'height':5},(30,16,5),'Supporto CAD separato');extra['id']='support'
    p.cad_objects=[extra]
    o=EnclosurePlacement(center_mm=(100,100,100),angle_deg=25,cad_ids=['support'])
    return cube(),100,OrganicEnclosureRequest(project=p,recipe=r,placement=o)

def changed(req,**kw):
    raw=req.model_dump();raw['placement'].update(kw);return OrganicEnclosureRequest.model_validate(raw)

def test_assembly_transform_and_cavity(setup):
    data,s,req=setup;r=study_enclosure(data,s,req)
    assert {e['kind'] for e in r['entries']}=={'board','body','wire','cad'}
    assert len([e for e in r['entries'] if e['kind']=='wire'])==3
    rot=np.asarray(r['rotation']);t=np.asarray(r['translation_mm']);lo,hi=np.asarray(r['project_bounds_mm']);center=(hi+lo)/2
    assert np.allclose(rot@center+t,req.placement.center_mm)
    assert r['split']['above_assembly_mm']==.5
    assert r['cavity']['topology']['closed_edge_manifold'] and r['cavity']['texture_preserved'] and not r['attachment_verified']
    d,r2=apply_enclosure(data,s,req,r['snapshot'],True);assert r2==r
    orig,b=unpack(data);doc,raw=unpack(d);assert raw[:len(b)]==b and orig['textures']==doc['textures'] and orig['meshes'][0]['primitives'][0]==doc['meshes'][0]['primitives'][0]
    assert doc['extras']['forma_enclosure']['snapshot']==r['snapshot']
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(d)[3]])*s
    for e in r['entries']:
        b=np.array(e['bounds']);p=rot@((b[:3]+b[3:])/2)+t;assert _winding(tri,p)==pytest.approx(0,abs=1e-5)

def test_preview_and_exports(setup):
    data,s,req=setup;r=study_enclosure(data,s,req);overlay=preview_enclosure(data,s,req);doc,_=unpack(overlay)
    assert doc['extras']['forma_reference_only'] and sum(n.get('extras',{}).get('forma_reference_only',False) for n in doc['nodes'])==len(r['entries'])
    kit=ZipFile(BytesIO(export_enclosure(data,s,req,r['snapshot'],True)));assert kit.testzip() is None
    for name in ('lid','body'):
        mesh=trimesh.load(BytesIO(kit.read(name+'.stl')),file_type='stl');assert mesh.is_volume
        assert analyze_glb(kit.read(name+'.glb'))['closed_edge_manifold']
    assert json.loads(kit.read('report.json'))['snapshot']==r['snapshot']
    assert 'REFERENCE-only.glb' in kit.namelist() and 'CAD-references/cad-01.step' in kit.namelist()

def test_approval_and_snapshot(setup):
    data,s,req=setup;t=snapshot(data,s,req)
    for other,scale,confirmed in [(req,s,False),(changed(req,angle_deg=26),s,True),(req,s+1,True)]:
        with pytest.raises(ValueError,match='Approvazione'):apply_enclosure(data,scale,other,t,confirmed)
    raw=req.model_dump();raw['project']['name']='modified';other=OrganicEnclosureRequest.model_validate(raw)
    with pytest.raises(ValueError,match='obsoleto'):export_enclosure(data,s,other,t,True)

@pytest.mark.parametrize('kw',[dict(center_mm=(0,0,0)),dict(cad_ids=['missing']),dict(wall_mm=30,center_mm=(30,100,100))])
def test_reject_fit(setup,kw):
    data,s,req=setup
    with pytest.raises(ValueError):study_enclosure(data,s,changed(req,**kw))

def test_reject_cad_collision(setup):
    data,s,req=setup;raw=req.model_dump();raw['project']['cad_objects'][0]['position']=[0,0,15]
    with pytest.raises(ValueError,match='interferenza'):study_enclosure(data,s,OrganicEnclosureRequest.model_validate(raw))

def test_preexisting_void_and_split_guard(setup):
    data,s,req=setup;d,_=cavity_glb(data,s,CavityOptions(cavities=[CavitySpec(id='old',center_mm=(100,100,170),size_mm=(10,10,10))]))
    with pytest.raises(ValueError,match='Separazione'):study_enclosure(d,s,req)
    assert study_enclosure(d,s,changed(req,split=False))['split'] is None

def test_block_incomplete_or_unmodeled(setup):
    data,s,req=setup;raw=req.model_dump();raw['recipe']['wires']=[]
    with pytest.raises(ValueError,match='ECAD non completo'):study_enclosure(data,s,OrganicEnclosureRequest.model_validate(raw))
    raw=req.model_dump();raw['settings']['allow_unmodeled']=True
    with pytest.raises(ValueError,match='studio completo'):study_enclosure(data,s,OrganicEnclosureRequest.model_validate(raw))

def test_api_archive(setup,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    data,s,req=setup;store=OrganicArchive(tmp_path);pid=req.project.id;a=store.add(pid,data,name='source',mm_per_unit=s)
    app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:req.project))
    cli=TestClient(app);base={'project_id':pid,'asset_id':a.id,'recipe_json':req.model_dump_json()}
    r=cli.post('/organic/enclosure',data=base);assert r.status_code==200,r.text;t=r.json()['snapshot'];assert len(store.list(pid))==1
    r=cli.post('/organic/enclosure',data={**base,'action':'apply','snapshot':t,'confirmed':'true'});assert r.status_code==200,r.text;assert r.json()['asset']['parent_id']==a.id and len(store.list(pid))==2 and store.read(pid,a.id)[1]==data
