"""Use actual replayed geometry, not client-supplied mesh bytes."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
import json
import pytest
from forma.core.errors import Conflict, InvalidInput
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowPlan,WorkflowSourcePreview,WorkflowExport
from test_unified_workflow import env,approve,request,step,plan
from test_mesh_grid import BASE

def make_plan(binding=None,required=True,wall=3):
    g=step('grid','surface_grid',{**BASE,'pattern':'square'},asset_from='shell',surface_required=required)
    if binding:g['surface_source']=binding
    return plan(step('shell','shell',{'wall_mm':wall,'pitch_mm':.6},asset_from='root'),g)

def source(w,c):return w.source_preview(WorkflowSourcePreview(**c.model_dump(),target_id='grid'))

def test_derived_selection_replay_and_export(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);c=request(env,make_plan())
    with pytest.raises(InvalidInput,match='approva'):source(w,c)
    c1,_=approve(w,c);raw=source(w,c1);binding={'sha256':sha256(raw).hexdigest(),'mm_per_unit':20}
    with pytest.raises(InvalidInput,match='Seleziona la superficie'):w.review(c1)
    # The plan changes: old approvals cannot be transferred, even though mesh bytes match.
    edited=request(env,make_plan(binding));
    with pytest.raises(Conflict):w.review(edited.model_copy(update={'approved':c1.approved}))
    e1,_=approve(w,edited);assert source(w,e1)==raw
    e2,r=approve(w,e1);assert r['next']['source_sha256']==binding['sha256'];assert r['next']['review']['report']['holes']==9
    assert w.review(e2)['complete']
    with ZipFile(BytesIO(w.export(WorkflowExport(**e2.model_dump(),confirmed=True)))) as z:
        assert z.testzip() is None and z.read('steps/shell/model.glb')==raw
        assert json.loads(z.read('plan.json'))['steps'][1]['surface_source']==binding
        assert z.read('inputs/source.glb')==src
    assert len(s.archive.list(p.id))==1 and s.archive.read(p.id,a.id)[1]==src

@pytest.mark.parametrize('which',['geometry','scale','hash'])
def test_changed_source_rejected(env,which):
    s,p,a,src=env;w=UnifiedWorkflow(s);c,_=approve(w,request(env,make_plan()));b={'sha256':sha256(source(w,c)).hexdigest(),'mm_per_unit':20}
    if which=='scale':b['mm_per_unit']=10
    if which=='hash':b['sha256']='0'*64
    changed=request(env,make_plan(b,wall=4 if which=='geometry' else 3));changed,_=approve(w,changed)
    with pytest.raises(Conflict,match='selezionala di nuovo'):w.review(changed)

def test_legacy_plan_serialization_unchanged():
    p=make_plan(required=False)
    assert all('surface_required' not in s and 'surface_source' not in s for s in p.model_dump(mode='json')['steps'])
    assert WorkflowPlan.model_validate_json(p.model_dump_json())==p

def test_invalid_surface_binding_kind():
    with pytest.raises(ValueError):plan(step('a','segment',{},asset_from='root',surface_required=True))

def test_source_preview_http(env,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from types import SimpleNamespace
    from forma.api.routers.unified import router
    from forma.api.errors import install_error_handlers
    s,p,a,src=env;app=FastAPI();app.include_router(router);install_error_handlers(app)
    app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:p),assistant=s.assistant,providers=s.providers)
    cli=TestClient(app);c,_=approve(UnifiedWorkflow(s),request(env,make_plan()));r=cli.post('/unified/workflow/source-preview',json={**c.model_dump(mode='json'),'target_id':'grid'});assert r.status_code==200,r.text[:200];assert r.content[:4]==b'glTF' and r.headers['cache-control']=='no-store'

@pytest.mark.parametrize('style',['flat','lip'])
def test_electronics_enclosure_real_cad(style):
    from forma.domain.models import Project
    from forma.services.enclosure import EnclosureService
    from forma.services.cad import CadService
    from forma.cad.geometry import solid
    p=Project.model_validate_json((Path(__file__).resolve().parents[2]/'examples/guided-electronics-demo/final.json').read_text());before=p.model_dump_json()
    q=Project.model_validate({**p.model_dump(),'enclosure':{**p.enclosure.model_dump(),'clearance':2,'headroom':5,'lid_style':style}})
    r=EnclosureService().generate(q);assert len(r['printable_ids'])==2 and all(x>0 for x in r['dimensions_mm']);objs=r['objects'];byid={o['id']:o for o in objs}
    assert all(solid(o,byid,{}).Volume()>0 for o in objs);assert not CadService().mesh(objs)['errors'];assert CadService().export(objs,r['printable_ids'],'step').startswith(b'ISO-10303-21');assert p.model_dump_json()==before and q.instances==p.instances and q.nets==p.nets

def test_bound_selection_checkpoint_roundtrip(env,tmp_path):
    from forma.services.workflow_store import WorkflowStore,CheckpointSave
    s,p,a,src=env;w=UnifiedWorkflow(s);c,_=approve(w,request(env,make_plan()));binding={'sha256':sha256(source(w,c)).hexdigest(),'mm_per_unit':20}
    q,_=approve(w,request(env,make_plan(binding)));store=WorkflowStore(tmp_path/'surface.sqlite3');saved=store.save(p.id,CheckpointSave(name='Superficie',request=q),w)
    reopened=WorkflowStore(store.path);assert reopened.get(p.id,saved['id'])['request']['plan']['steps'][1]['surface_source']==binding
    r=reopened.resume(p.id,saved['id'],1,w);assert r['next']['source_sha256']==binding['sha256'] and r['next']['review']['report']['holes']==9
