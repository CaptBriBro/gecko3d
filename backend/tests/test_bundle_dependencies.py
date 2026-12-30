import json
from types import SimpleNamespace
import pytest
import cadquery as cq
import pymupdf
from forma.core.errors import NotFound,InvalidInput
from forma.assembly.step import StepGeometry
from forma.services.document_archive import DocumentArchive
from forma.services.bundle_dependencies import Dependencies
from forma.services.project_bundle import build_bundle,read_bundle,restore_bundle,hash_bytes,encode
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore
from forma.services.catalog import ComponentCatalog
from test_project_bundle import portable,Repo,change

class Steps:
    def __init__(self):self.blobs={}
    def get_asset(self,h):
        if h not in self.blobs:raise NotFound('STEP missing')
        return self.blobs[h]
    def put_asset(self,h,b):self.blobs.setdefault(h,b)
class Docs:
    def __init__(self):self.blobs={}
    def get(self,h):
        if h not in self.blobs:raise NotFound('PDF missing')
        return self.blobs[h]
    def put(self,r,b):self.blobs.setdefault(r.sha256,(r,b));return self.blobs[r.sha256][0]

def deps():return Dependencies(Steps(),DocumentArchive(Docs()))

def fixture(root):
    root.mkdir(exist_ok=True,parents=True);src=deps();path=root/'component.step'
    cq.exporters.export(cq.Workplane('XY').box(2,3,1),str(path));step=StepGeometry(src.steps).import_asset(path.read_bytes(),'component.step')
    with pymupdf.open() as pdf:
        page=pdf.new_page();page.insert_text((72,72),'Example component: dimensions 2 x 3 x 1 mm');data=pdf.tobytes()
    doc=src.documents.save(data,'datasheet.pdf');p=ComponentCatalog().demo();d=p.model_dump(mode='json');d['components'][0].update(step_model=step.model_dump(mode='json'),datasheet_ids=[doc.sha256]);p=type(p).model_validate(d)
    a=OrganicArchive(root/'organic');s=WorkflowStore(a.root/'checkpoints.sqlite3');raw=build_bundle(p,portable(p),a,s,src)
    return p,a,s,src,raw,step,doc

@pytest.fixture
def example(tmp_path):return fixture(tmp_path)

def test_document_roundtrip(example,tmp_path):
    p,a,s,src,raw,step,doc=example;b=read_bundle(raw);assert b['summary']['step_files']==b['summary']['pdf_files']==1
    target=deps();r=restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(p),OrganicArchive(tmp_path/'other'),WorkflowStore(tmp_path/'other/db.sqlite'),target);q=r['project'];assert q.id!=p.id and q.components==p.components
    assert target.steps.get_asset(step.asset_id)==src.steps.get_asset(step.asset_id)
    assert target.documents.get(doc.sha256)==src.documents.get(doc.sha256)
    assert abs(StepGeometry(target.steps).load(step).Volume()-6)<1e-8
    with target.documents.reader.open(target.documents.get(doc.sha256)[1]) as pdf:assert 'Example component' in pdf[0].get_text()

def test_legacy_and_missing_dependencies(example):
    p,a,s,src,raw,step,doc=example
    with pytest.raises(InvalidInput):build_bundle(p,portable(p),a,s)
    src.steps.blobs.clear()
    with pytest.raises(NotFound):build_bundle(p,portable(p),a,s,src)
    with pytest.raises(InvalidInput):restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(p),a,s)

def test_rehashed_pdf_metadata_rejected(example):
    *_,raw,step,doc=example
    def corrupt(b):
        rows=json.loads(b);rows[0]['pages']+=1;return encode(rows)
    with pytest.raises(InvalidInput,match='pagine'):read_bundle(change(raw,'documents.json',corrupt))

def test_rehashed_step_bytes_rejected(example):
    *_,raw,step,doc=example
    with pytest.raises(InvalidInput,match='STEP danneggiato'):read_bundle(change(raw,'steps/'+step.asset_id+'.step',lambda b:b+b' '))

def test_existing_shared_blob_not_overwritten(example):
    p,a,s,src,raw,step,doc=example;target=deps();target.steps.blobs[step.asset_id]=b'bad';repo=Repo(p)
    with pytest.raises(InvalidInput,match='STEP locale'):restore_bundle(raw,'Copy',True,hash_bytes(raw),repo,a,s,target)
    assert target.steps.blobs[step.asset_id]==b'bad' and len(repo.rows)==1 and not target.documents.repository.blobs

def test_duplicate_restore_reuses_shared_blobs(example):
    p,a,s,src,raw,step,doc=example;repo=Repo(p);target=deps()
    q=restore_bundle(raw,'Copy 1',True,hash_bytes(raw),repo,a,s,target)['project'];r=restore_bundle(raw,'Copy 2',True,hash_bytes(raw),repo,a,s,target)['project'];assert q.id!=r.id and len(target.steps.blobs)==len(target.documents.repository.blobs)==1

def test_document_evidence_remains_blocked(example):
    p,a,s,src,raw,step,doc=example;d=p.model_dump(mode='json');d['components'][0]['evidence']=[{'page':1,'excerpt':'test','sha256':doc.sha256}];q=type(p).model_validate(d)
    with pytest.raises(InvalidInput,match='Riferimenti'):build_bundle(q,portable(q),a,s,src)

def test_v2_http_isolated(example):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.bundles import router
    from forma.api.errors import install_error_handlers
    p,a,s,src,raw,step,doc=example;app=FastAPI();app.include_router(router);install_error_handlers(app);repo=Repo(p)
    app.state.services=SimpleNamespace(projects=repo,library=SimpleNamespace(repository=src.steps),archive=src.documents);app.state.settings=SimpleNamespace(organic_data=a.root);client=TestClient(app)
    response=client.post('/project-bundles/export',files={'file':('measures.json',portable(p))});assert response.status_code==200,response.text
    f={'file':('backup.zip',response.content)};r=client.post('/project-bundles/check',files=f);assert r.status_code==200 and r.json()['summary']['pdf_files']==1
    r=client.post('/project-bundles/restore',files=f,data={'name':'Copy','confirmed':'true','expected_sha':hash_bytes(response.content)});assert r.status_code==201,r.text

def test_committed_project_not_deleted_after_ambiguous_error(example):
    p,a,s,src,raw,step,doc=example
    class Ambiguous(Repo):
        def create(self,p):super().create(p);raise RuntimeError('lost response')
    repo=Ambiguous(p);target=deps()
    with pytest.raises(RuntimeError):restore_bundle(raw,'Copy',True,hash_bytes(raw),repo,a,s,target)
    q=next(v for k,v in repo.rows.items() if k!=p.id);assert a._project(q.id).is_dir()
    assert StepGeometry(target.steps).load(step).Volume()>0

def test_dependencies_from_saved_checkpoint_snapshot(example):
    from forma.services.workflow_store import CheckpointSave
    from forma.services.unified_workflow import WorkflowRequest
    from test_unified_workflow import plan,step as workflow_step
    p,a,s,src,raw,step,doc=example
    base=p.model_copy(update={'components':[c.model_copy(update={'step_model':None,'datasheet_ids':[]}) for c in p.components]})
    c=WorkflowRequest(project=p,instruction='Controllo',plan=plan(workflow_step('tube','bent_tube',{'points_mm':[[0,0,0],[30,0,0],[30,30,0]],'inner_diameter_mm':4,'wall_mm':2,'bend_radius_mm':10})))
    # No approved geometry; only the real SQLite persistence path is exercised.
    engine=SimpleNamespace(unified=SimpleNamespace(_source=lambda _:None));s.save(p.id,CheckpointSave(name='Snapshot',request=c),engine)
    raw=build_bundle(base,portable(base),a,s,src);b=read_bundle(raw);assert b['summary']['step_files']==b['summary']['pdf_files']==1 and b['summary']['workflows']==1
    target=deps();q=restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(base),a,s,target)['project'];record=s.get(q.id,s.list(q.id)[0]['id']);assert record['request']['project']['components'][0]['step_model']['asset_id']==step.asset_id and record['request']['approved']==[]
    assert target.steps.get_asset(step.asset_id)==src.steps.get_asset(step.asset_id)

def test_actual_dev12_example_still_readable():
    from pathlib import Path
    raw=(Path(__file__).resolve().parents[2]/'examples/project-bundle-demo/example.forma.zip').read_bytes();b=read_bundle(raw);assert b['summary']['assets']==3 and b['summary']['workflows']==1 and b['summary']['step_files']==b['summary']['pdf_files']==0
