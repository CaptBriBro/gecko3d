from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_STORED
from types import SimpleNamespace
import json
import pytest
from forma.core.errors import InvalidInput, NotFound
from forma.services.project_bundle import build_bundle, read_bundle, restore_bundle, encode, hash_bytes, MAX_ZIP
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore, CheckpointSave
from forma.services.unified_workflow import UnifiedWorkflow, WorkflowRequest, WorkflowPreview
from test_unified_workflow import env, step, plan, approve
from forma.services.portable_project import copy_blockers

class Repo:
    def __init__(self,p):self.rows={p.id:p};self.fail=False
    def get(self,i):
        if i not in self.rows:raise NotFound('Missing')
        return self.rows[i]
    def create(self,p):
        if self.fail:raise InvalidInput('Write failure')
        assert p.id not in self.rows;self.rows[p.id]=p;return p

def portable(p):
    body=encode({'project':p.model_dump(mode='json',exclude={'assistant_history'})|{'assistant_history':[]},'drafts':[],'scope':'project-and-guided-drafts','created':'2026-12-09T00:00:00Z'}).decode()
    return encode({'format':'forma-portable','version':1,'payload':body,'sha256':hash_bytes(body.encode())})

@pytest.fixture
def example(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);archive=s.archive;store=WorkflowStore(archive.root/'_workflow_checkpoints.sqlite3')
    c=WorkflowRequest(project=p,instruction='Quote',asset_id=a.id,plan=plan(step('segment','segment',{},asset_from='root')))
    c,r=approve(w,c);derived=w.preview(WorkflowPreview(**{**c.model_dump(),'approved':[]},review_hash=c.approved[0]));child=archive.add(p.id,derived,name='Derived',mm_per_unit=a.mm_per_unit,stage='segment',parent_id=a.id)
    store.save(p.id,CheckpointSave(name='Segmenta',request=c),w)
    raw=build_bundle(p,portable(p),archive,store);return s,p,a,child,store,raw,derived

def change(raw,name,transform,rehash=True):
    with ZipFile(BytesIO(raw)) as z:d={n:z.read(n) for n in z.namelist()}
    d[name]=transform(d[name]);m=json.loads(d['manifest.json']);
    if rehash:m['files'][name]={'size':len(d[name]),'sha256':hash_bytes(d[name])};d['manifest.json']=encode(m)
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for n,b in d.items():z.writestr(n,b)
    return out.getvalue()

def test_bundle_roundtrip_and_replay(example):
    s,p,a,child,store,raw,derived=example;b=read_bundle(raw);assert b['summary']['assets']==2 and b['summary']['workflows']==1 and b['summary']['approvals_to_recheck']==1
    repo=Repo(p);r=restore_bundle(raw,'Copy',True,hash_bytes(raw),repo,s.archive,store);q=r['project'];assert q.id!=p.id and q.revision==0 and q.name=='Copy';assert s.archive.list(q.id)==s.archive.list(p.id);assert s.archive.read(q.id,child.id)[1]==derived
    record=store.get(q.id,store.list(q.id)[0]['id']);assert record['request']['approved']==[] and record['evidence'] is None and record['request']['asset_id']==a.id
    w=UnifiedWorkflow(s);c=WorkflowRequest.model_validate(record['request']);review=w.review(c);new=w.preview(WorkflowPreview(**c.model_dump(),review_hash=review['next']['approval_hash']));assert new==derived;assert store.list(p.id)[0]['approved_count']==1

def test_corruption_and_wrong_confirmation(example):
    s,p,a,child,store,raw,_=example;repo=Repo(p)
    for confirmed,sha in [(False,hash_bytes(raw)),(True,'0'*64)]:
        with pytest.raises(InvalidInput):restore_bundle(raw,'copy',confirmed,sha,repo,s.archive,store)
    with pytest.raises(InvalidInput):read_bundle(change(raw,'blobs/'+a.sha256+'.glb',lambda b:b[:-1]+bytes([b[-1]^1]),False))
    assert len(repo.rows)==1

def test_traversal_and_duplicate_entries(example):
    *_,raw,derived=example
    with ZipFile(BytesIO(raw)) as z:d={n:z.read(n) for n in z.namelist()}
    m=json.loads(d['manifest.json']);d['../escape']=b'x';m['files']['../escape']={'size':1,'sha256':hash_bytes(b'x')};d['manifest.json']=encode(m)
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for n,b in d.items():z.writestr(n,b)
    with pytest.raises(InvalidInput):read_bundle(out.getvalue())
    out=BytesIO(raw)
    with pytest.warns(UserWarning):
        with ZipFile(out,'a') as z:z.writestr('manifest.json',b'{}')
    with pytest.raises(InvalidInput):read_bundle(out.getvalue())

def test_invalid_parent_and_metadata_even_if_rehashed(example):
    s,p,a,child,store,raw,_=example
    def modify(b,key,value):
        r=json.loads(b);next(x for x in r if x['id']==child.id)[key]=value;return encode(r)
    for key,value in [('parent_id','f'*32),('parent_id',child.id),('meshes',999)]:
        with pytest.raises(InvalidInput):read_bundle(change(raw,'assets.json',lambda b:modify(b,key,value)))

def test_missing_source_and_reintroduced_approval(example):
    *_,raw,derived=example
    def modify(b,key,value):
        r=json.loads(b);r[0]['request'][key]=value;return encode(r)
    for key,value in [('asset_id','f'*32),('approved',['a'*64])]:
        with pytest.raises(InvalidInput):read_bundle(change(raw,'workflows.json',lambda b:modify(b,key,value)))

def test_rollback_on_known_create_failure(example):
    s,p,a,child,store,raw,_=example;repo=Repo(p);repo.fail=True;before=set(s.archive.root.iterdir())
    with pytest.raises(InvalidInput):restore_bundle(raw,'copy',True,hash_bytes(raw),repo,s.archive,store)
    assert set(s.archive.root.iterdir())-{s.archive.root/'_restore.lock'}==before-{s.archive.root/'_restore.lock'} and len(repo.rows)==1
    with store.db() as con:assert con.execute('SELECT DISTINCT project_id FROM checkpoints').fetchall()[0][0]==p.id and con.execute('SELECT count(*) FROM checkpoints').fetchone()[0]==1

def test_external_references_rejected(env):
    s,p,a,src=env;data=p.model_dump(mode='json');data['components'][0]['datasheet_ids']=['a'*64];q=type(p).model_validate(data)
    with pytest.raises(InvalidInput,match='Datasheet'):build_bundle(q,portable(q),s.archive,WorkflowStore(s.archive.root/'db.sqlite'))

def test_unsupported_workflow_blocks_export(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);store=WorkflowStore(s.archive.root/'db.sqlite');c=WorkflowRequest(project=p,instruction='Rename',plan=plan(step('patch','project_patch',{'message':'rename','operations':[{'kind':'rename_project','name':'New'}]})));store.save(p.id,CheckpointSave(name='Patch',request=c),w)
    with pytest.raises(InvalidInput,match='modifica progetto'):build_bundle(p,portable(p),s.archive,store)

def test_http_isolated(example):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.bundles import router
    from forma.api.errors import install_error_handlers
    s,p,a,child,store,raw,_=example;app=FastAPI();app.include_router(router);install_error_handlers(app);repo=Repo(p);app.state.services=SimpleNamespace(projects=repo);app.state.settings=SimpleNamespace(organic_data=s.archive.root);cli=TestClient(app)
    f={'file':('demo.forma.zip',raw,'application/zip')};r=cli.post('/project-bundles/check',files=f);assert r.status_code==200,r.text;assert r.json()['summary']['assets']==2
    r=cli.post('/project-bundles/restore',files=f,data={'name':'Copy','confirmed':'true','expected_sha':hash_bytes(raw)});assert r.status_code==201,r.text;assert r.json()['project']['id']!=p.id
    r=cli.post('/project-bundles/export',files={'file':('measurements.forma.json',portable(p),'application/json')});assert r.status_code==200,r.text;assert read_bundle(r.content)['summary']['assets']==2

def test_deduplicate_blobs_keep_distinct_refs(env):
    s,p,a,src=env;child=s.archive.add(p.id,src,name='Same bytes',mm_per_unit=20,stage='processed',parent_id=a.id)
    store=WorkflowStore(s.archive.root/'db.sqlite');raw=build_bundle(p,portable(p),s.archive,store);b=read_bundle(raw);assert b['summary']['assets']==2 and b['summary']['unique_blobs']==1
    q=restore_bundle(raw,'copy',True,hash_bytes(raw),Repo(p),s.archive,store)['project'];assert s.archive.read(q.id,child.id)[0].parent_id==a.id

def test_nonfinite_and_bad_zip(env):
    from forma.services.project_bundle import parse
    for data in (b'{"v":NaN}',b'{"v":1e999}',b'{"a":1,"a":2}'):
        with pytest.raises(InvalidInput):parse(data)
    with pytest.raises(InvalidInput):read_bundle(b'not a zip')

def test_uncompressed_budget_checked_before_read(example,monkeypatch):
    from forma.services import project_bundle as B
    *_,raw,derived=example
    monkeypatch.setattr(B,'MAX_TOTAL',8)
    monkeypatch.setattr(B,'MAX_MANIFEST',8)
    with pytest.raises(InvalidInput,match='decompressione'):read_bundle(raw)
