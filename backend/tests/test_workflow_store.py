"""Persistence tests with real local engines and real sqlite3, no remote calls."""
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import json,sqlite3
import pytest
from forma.core.errors import Conflict, InvalidInput, NotFound
from forma.services.workflow_store import WorkflowStore,CheckpointSave,CheckpointAction
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowRequest
from forma.services.history import ProjectFingerprint
from test_unified_workflow import env,step,plan,request,chain,approve

@pytest.fixture
def setup(env,tmp_path):
    s,p,a,src=env;w=UnifiedWorkflow(s);return WorkflowStore(tmp_path/'workflow.sqlite3'),w,p,a,src

def save(store,w,c,name='Example',id=None,revision=None):
    return store.save(c.project.id,CheckpointSave(name=name,request=c,expected_revision=revision),w,id)

def action(r,*ids,confirmed=True):return CheckpointAction(expected_revision=r['revision'],selected=list(ids),confirmed=confirmed)

def test_persistent_resume(env,setup):
    store,w,p,a,src=setup;c=request(env,chain());c1,r=approve(w,c);saved=save(store,w,c1)
    reopened=WorkflowStore(store.path);assert reopened.get(p.id,saved['id'])==saved;assert reopened.list(p.id)[0]['approved_count']==1
    r2=reopened.resume(p.id,saved['id'],1,w);assert r2['next']['id']=='analysis' and r2['next']['source_sha256']==r['next']['review']['report']['derived_sha256']
    assert w.unified.archive.read(p.id,a.id)[1]==src and len(w.unified.archive.list(p.id))==1
    assert ProjectFingerprint.base(p)==ProjectFingerprint.base(c1.project)

def test_cas_and_edit(env,setup):
    store,w,p,_,_=setup;c=request(env,chain());c1,_=approve(w,c);r=save(store,w,c1)
    c2=c.model_copy(update={'instruction':'Changed'})
    updated=save(store,w,c2,id=r['id'],revision=1);assert updated['revision']==2 and updated['approved_count']==0
    with pytest.raises(Conflict):save(store,w,c1,id=r['id'],revision=1)
    with pytest.raises(Conflict):store.resume(p.id,r['id'],1,w)
    assert store.resume(p.id,r['id'],2,w)['next']['id']=='shell'

def test_reject_stale_token_and_cross_project(env,setup):
    store,w,p,_,_=setup;c=request(env,chain());c1,_=approve(w,c)
    with pytest.raises(Conflict):save(store,w,c1.model_copy(update={'instruction':'Changed'}))
    with pytest.raises(InvalidInput):store.save('other',CheckpointSave(name='x',request=c),w)
    r=save(store,w,c1)
    with pytest.raises(NotFound):store.get('other',r['id'])
    assert not store.list('other')

def test_corruption(env,setup):
    store,w,p,_,_=setup;r=save(store,w,request(env,chain()))
    with sqlite3.connect(store.path) as con:con.execute('UPDATE checkpoints SET payload=? WHERE id=?',('{}',r['id']))
    with pytest.raises(Conflict,match='danneggiato'):store.get(p.id,r['id'])

def test_selective_export_prefix(env,setup):
    store,w,p,a,src=setup;c=request(env,chain());c1,r=approve(w,c);r=save(store,w,c1)
    with ZipFile(BytesIO(store.select(p.id,r['id'],action(r,'shell'),w))) as z:
        assert z.testzip() is None and 'steps/shell/model.glb' in z.namelist() and z.read('inputs/source.glb')==src
        m=json.loads(z.read('manifest.json'));assert m['selected_steps']==['shell'] and not m['complete'] and m['approved_count']==1
        assert not any(n.startswith('steps/analysis/') for n in z.namelist())
    for ids in [[],['print'],['shell','shell']]:
        with pytest.raises(InvalidInput):store.select(p.id,r['id'],action(r,*ids),w)
    with pytest.raises(InvalidInput):store.select(p.id,r['id'],action(r,'shell',confirmed=False),w)
    assert len(w.unified.archive.list(p.id))==1

def test_select_only_second_mesh(env,setup):
    store,w,p,_,_=setup;c=request(env,plan(step('a','segment',{},asset_from='root'),step('b','segment',{},asset_from='a')))
    c,_=approve(w,c);c,_=approve(w,c);r=save(store,w,c)
    with ZipFile(BytesIO(store.select(p.id,r['id'],action(r,'b'),w))) as z:
        assert 'steps/a/model.glb' not in z.namelist() and 'steps/a/review.json' in z.namelist() and 'steps/b/model.glb' in z.namelist()
    with pytest.raises(InvalidInput,match='diretti'):store.publish(p.id,r['id'],action(r,'b'),w,p)

def test_publish_direct_and_retry(env,setup):
    store,w,p,a,src=setup;c=request(env,chain());c,_=approve(w,c);r=save(store,w,c)
    with pytest.raises(Conflict):store.publish(p.id,r['id'],action(r,'shell'),w,p.model_copy(update={'name':'other'}))
    with pytest.raises(InvalidInput):store.publish(p.id,r['id'],action(r,'shell',confirmed=False),w,p)
    out=store.publish(p.id,r['id'],action(r,'shell'),w,p);ref=out['asset'];assert ref.parent_id==a.id and ref.mm_per_unit==a.mm_per_unit and not out['reused']
    out2=store.publish(p.id,r['id'],action(r,'shell'),w,p);assert out2['reused'] and out2['asset']==ref
    assert len(w.unified.archive.list(p.id))==2 and w.unified.archive.read(p.id,a.id)[1]==src

def test_save_draft_without_geometry(env,setup):
    store,w,p,_,_=setup;c=request(env,plan(step('a','shell',{'wall_mm':100,'pitch_mm':1},asset_from='root')))
    r=save(store,w,c);assert r['approved_count']==0

def test_http(env,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.unified import router
    from forma.api.errors import install_error_handlers
    s,p,a,_=env;w=UnifiedWorkflow(s);app=FastAPI();app.include_router(router);install_error_handlers(app)
    app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:p),assistant=s.assistant,providers=s.providers)
    cli=TestClient(app);base='/unified/workflow/checkpoints/'+p.id;c=request(env,plan(step('a','segment',{},asset_from='root')));c,_=approve(w,c)
    res=cli.post(base,json={'name':'HTTP','request':c.model_dump(mode='json')});assert res.status_code==200,res.text;r=res.json();url=base+'/'+r['id'];assert res.headers['cache-control']=='no-store'
    assert cli.get(base).json()[0]['id']==r['id'] and cli.get(url).json()==r
    args={'expected_revision':1,'confirmed':True,'selected':['a']}
    assert cli.post(url+'/resume',json=args).json()['complete']
    ex=cli.post(url+'/export',json=args);assert ex.status_code==200 and ZipFile(BytesIO(ex.content)).testzip() is None
    res=cli.post(url+'/publish',json=args);assert res.status_code==200,res.text;assert res.json()['asset']['parent_id']==a.id
    payload={'name':'Rename','request':c.model_dump(mode='json'),'expected_revision':1};assert cli.put(url,json=payload).status_code==200 and cli.put(url,json=payload).status_code==409

def test_receipt_is_bound_and_exported(env,setup):
    from forma.services.unified_evidence import EvidenceRequest, MultimodalWorkflow
    from test_unified_evidence import picture,pdf
    store,w,p,a,_=setup;calls=[]
    def gen(*args):calls.append(args);return chain().model_dump(mode='json')
    prof=SimpleNamespace(id='vision',adapter='chat_completions',model='stub',base_url='https://example.test/v1',vision=True)
    w.unified.providers=SimpleNamespace(profiles={'vision':prof},resolve=lambda *args:SimpleNamespace(generate_structured=gen));e=MultimodalWorkflow(w)
    ctx=EvidenceRequest(project=p,instruction='Quote confermate',asset_id=a.id,profile_id='vision',selections=[{'kind':'image'},{'kind':'pdf','pages':[1]}]);files=[('private-filename.png',picture()),('private.pdf',pdf())];pack=e.prepare(ctx,files)
    resp=e.generate(ctx.model_copy(update={'consent':True,'transfer_hash':pack['transfer_hash']}),files,with_receipt=True);assert len(calls)==1
    receipt=resp['evidence'];assert receipt.records[1].pages==[1] and receipt.records[0].images_sha256==[pack['records'][0]['images'][0]['sha256']]
    c=request(env,resp['plan']);c,_=approve(w,c);r=store.save(p.id,CheckpointSave(name='Evidence',request=c,evidence=receipt),w)
    assert r['evidence']==receipt.model_dump(mode='json') and 'private-filename' not in json.dumps(r['evidence']) and 'NON INVIARE' not in json.dumps(r['evidence'])
    with ZipFile(BytesIO(store.select(p.id,r['id'],action(r,'shell'),w))) as z:
        m=json.loads(z.read('checkpoint.json'));assert m['evidence']==r['evidence'] and 'request' not in m
    with pytest.raises(Conflict,match='evidenze'):store.save(p.id,CheckpointSave(name='Stale',request=c.model_copy(update={'instruction':'Changed','approved':[]}),evidence=receipt),w)
    assert len(calls)==1

def test_asset_missing_after_restart(env,setup):
    store,w,p,a,_=setup;c=request(env,chain());c,_=approve(w,c);r=save(store,w,c)
    (w.unified.archive._project(p.id)/'blobs'/(a.sha256+'.glb')).unlink()
    with pytest.raises(ValueError,match='mancante'):WorkflowStore(store.path).resume(p.id,r['id'],1,w)
    assert store.get(p.id,r['id'])['approved_count']==1

def test_concurrent_checkpoint_cas(env,setup):
    from concurrent.futures import ThreadPoolExecutor
    store,w,p,_,_=setup;c=request(env,chain());r=save(store,w,c)
    def update(name):
        try:return save(WorkflowStore(store.path),w,c,name,id=r['id'],revision=1)['revision']
        except Conflict:return 'conflict'
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(update,['A','B']))
    assert sorted(map(str,out))==['2','conflict'] and store.get(p.id,r['id'])['revision']==2
