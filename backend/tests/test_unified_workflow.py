"""Multi-node integration tests with real local engines; provider stub only."""
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import json
import pytest
from pydantic import ValidationError
from forma.core.errors import Conflict, InvalidInput
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowPlan,WorkflowRequest,WorkflowPreview,WorkflowExport,WorkflowGenerate
from forma.services.unified_designer import UnifiedContext
from forma.services.history import ProjectFingerprint
from test_unified_designer import env

def step(id,kind,options,**kw):return dict(id=id,title=id,action={'kind':kind,'options':options},**kw)
def plan(*steps):return WorkflowPlan(message='Piano di prova',steps=list(steps))
def request(env,p,approved=()):
    s,project,ref,_=env
    return WorkflowRequest(project=project,instruction='Quote confermate',asset_id=ref.id,plan=p,approved=list(approved))
def chain():return plan(step('shell','shell',{'wall_mm':3,'pitch_mm':1},asset_from='root'),step('analysis','manufacturing_analysis',{'voxel_mm':1,'minimum_thickness_mm':3},asset_from='shell'),step('print','print_job',{'bed_mm':[100,100,100]},asset_from='shell',after=['analysis']))
def approve(w,c):
    r=w.review(c);assert not r['next']['review']['blockers'];return c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]}),r

def test_chain_preview_and_export(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);c=request(env,chain());before=ProjectFingerprint.base(p)
    c1,r=approve(w,c);mesh=w.preview(WorkflowPreview(**c.model_dump(),review_hash=r['next']['approval_hash']));assert mesh[:4]==b'glTF'
    assert w.review(c)==r and len(s.archive.list(p.id))==1
    c2,r2=approve(w,c1);assert r2['next']['source_sha256']==r['next']['review']['report']['derived_sha256']
    c3,r3=approve(w,c2);assert r3['next']['source_sha256']==r2['next']['source_sha256'];assert w.review(c3)['complete']
    with ZipFile(BytesIO(w.export(WorkflowExport(**c3.model_dump(),confirmed=True)))) as z:
        assert z.testzip() is None and z.read('steps/shell/model.glb')==mesh and z.read('inputs/source.glb')==src
        assert json.loads(z.read('inputs/project.json'))['id']==p.id
        m=json.loads(z.read('manifest.json'));assert m['complete'] and len(m['completed'])==3
        with ZipFile(BytesIO(z.read('steps/print/kit.zip'))) as kit:assert kit.testzip() is None and 'print.3mf' in kit.namelist()
    assert ProjectFingerprint.base(p)==before and s.archive.read(p.id,a.id)[1]==src and len(s.archive.list(p.id))==1

def test_project_patch_chaining(env):
    s,p,_,_=env;w=UnifiedWorkflow(s)
    patch=lambda name:{'message':'rename','operations':[{'kind':'rename_project','name':name}]}
    c=request(env,plan(step('a','project_patch',patch('First')),step('b','project_patch',patch('Second'),project_from='a')))
    c,r=approve(w,c);c,r2=approve(w,c);assert r2['next']['project_state']==r['next']['review']['report']['result_hash']
    with ZipFile(BytesIO(w.export(WorkflowExport(**c.model_dump(),confirmed=True)))) as z:assert json.loads(z.read('steps/b/project.json'))['name']=='Second'
    assert p.name!='Second'

def test_branches(env):
    s,p,_,_=env;w=UnifiedWorkflow(s);c=request(env,plan(step('a','segment',{},asset_from='root'),step('b','segment',{'method':'crease'},asset_from='root')))
    c,r=approve(w,c);c,r2=approve(w,c);done=w.review(c);assert done['completed'][0]['output_asset']['id']!=done['completed'][1]['output_asset']['id'] and done['completed'][0]['source_sha256']==done['completed'][1]['source_sha256']

@pytest.mark.parametrize('bad',[
    [step('a','segment',{},asset_from='a')],
    [step('a','segment',{},asset_from='root'),step('a','segment',{},asset_from='root')],
    [step('root','segment',{},asset_from='root')],
    [step('a','segment',{},asset_from='root'),step('b','segment',{},asset_from='root',project_from='a')],
    [step('a','manufacturing_analysis',{},asset_from='root'),step('b','segment',{},asset_from='a')],
    [step('a','reducer',{},asset_from='root')],
    [step('a','reducer',{},after=['b']),step('b','reducer',{})],
    [step('../a','reducer',{})],
    [step('a','project_patch',{'message':'missing','operations':[]})],
])
def test_bad_graph(bad):
    with pytest.raises(ValidationError):plan(*bad)

def test_obsolete_tokens(env):
    s,_,_,_=env;w=UnifiedWorkflow(s);c=request(env,chain());c1,r=approve(w,c)
    for change in [{'instruction':'Changed'},{'approved':['0'*64]},{'plan':plan(*[s.model_dump() for s in c.plan.steps[:-1]])}]:
        with pytest.raises(Conflict):w.review(c1.model_copy(update=change))
    with pytest.raises(Conflict):w.preview(WorkflowPreview(**c.model_dump(),review_hash='0'*64))
    with pytest.raises(InvalidInput):w.export(WorkflowExport(**c1.model_dump(),confirmed=True))
    with pytest.raises(InvalidInput):w.export(WorkflowExport(**c1.model_dump(),confirmed=False))

def test_mixed_project_states_rejected(env):
    s,_,_,_=env;w=UnifiedWorkflow(s)
    c=request(env,plan(step('mesh','segment',{},asset_from='root'),step('patch','project_patch',{'message':'rename','operations':[{'kind':'rename_project','name':'new'}]}),step('print','print_job',{},asset_from='mesh',project_from='patch')))
    c,_=approve(w,c);c,_=approve(w,c)
    with pytest.raises(Conflict,match='altro stato'):w.review(c)

def test_missing_root_and_questions(env):
    s,_,_,_=env;w=UnifiedWorkflow(s);c=request(env,chain())
    with pytest.raises(InvalidInput,match='radice'):w.review(c.model_copy(update={'asset_id':None}))
    with pytest.raises(InvalidInput,match='domande'):w.review(c.model_copy(update={'plan':WorkflowPlan(message='Missing',questions=['Dimensione?'])}))

def test_provider_consent(env):
    s,p,a,_=env;w=UnifiedWorkflow(s);calls=[]
    def gen(system,user,images,schema):calls.append((user,images,schema));return chain().model_dump()
    s.providers=SimpleNamespace(resolve=lambda *args:SimpleNamespace(generate_structured=gen,model='stub'))
    ctx=UnifiedContext(project=p,instruction='test',asset_id=a.id);pack=w.prepare(ctx);r=WorkflowGenerate(**ctx.model_dump(),profile_id='test',transfer_hash=pack['transfer_hash'])
    with pytest.raises(InvalidInput):w.generate(r)
    with pytest.raises(Conflict):w.generate(r.model_copy(update={'consent':True,'transfer_hash':'0'*64}))
    assert not calls
    assert w.generate(r.model_copy(update={'consent':True}))==chain() and calls[0][1]==[]

def test_http(env,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.unified import router
    from forma.api.errors import install_error_handlers
    s,p,_,_=env;app=FastAPI();app.include_router(router);install_error_handlers(app)
    app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:p),assistant=s.assistant,providers=s.providers)
    cli=TestClient(app);c=request(env,plan(step('a','segment',{},asset_from='root'))).model_dump(mode='json')
    assert cli.get('/unified/workflow/schema').status_code==200
    r=cli.post('/unified/workflow/review',json=c);assert r.status_code==200,r.text;t=r.json()['next']['approval_hash']
    r=cli.post('/unified/workflow/preview',json={**c,'review_hash':t});assert r.status_code==200 and r.content[:4]==b'glTF'
    c['approved']=[t];assert cli.post('/unified/workflow/export',json=c).status_code==400
    r=cli.post('/unified/workflow/export',json={**c,'confirmed':True});assert r.status_code==200,r.text[:300];assert ZipFile(BytesIO(r.content)).testzip() is None and len(s.archive.list(p.id))==1


def test_source_change_and_cross_project(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);c=request(env,chain());c1,_=approve(w,c)
    other=s.archive.add(p.id,src,name='Other scale',mm_per_unit=10)
    with pytest.raises(Conflict):w.review(c1.model_copy(update={'asset_id':other.id}))
    from forma.domain.models import Project
    with pytest.raises(ValueError,match='Asset non trovato'):w.review(c.model_copy(update={'project':Project(name='Other')}))


def test_blocked_electrical_node_cannot_be_approved(env):
    s,p,_,_=env;w=UnifiedWorkflow(s);a,b=p.instances
    ops=[{'kind':'remove_net','net_id':n.id} for n in p.nets[:2]]+[{'kind':'set_net','name':'short','endpoints':[{'instance_id':a.id,'pin':'3V3'},{'instance_id':b.id,'pin':'GND'}]}]
    c=request(env,plan(step('patch','project_patch',{'message':'Invalid wiring','operations':ops})))
    r=w.review(c);assert r['next']['review']['blockers']
    c=c.model_copy(update={'approved':[r['next']['approval_hash']]})
    with pytest.raises(InvalidInput,match='bloccato'):w.review(c)
    with pytest.raises(InvalidInput,match='bloccato'):w.export(WorkflowExport(**c.model_dump(),confirmed=True))


def test_kit_divergence_no_publication(env,monkeypatch):
    s,p,a,src=env;w=UnifiedWorkflow(s);c=request(env,plan(step('r','reducer',{})));c,_=approve(w,c)
    buf=BytesIO()
    with ZipFile(buf,'w') as z:z.writestr('report.json','{"unexpected":true}')
    monkeypatch.setattr('forma.services.unified_designer.export_reducer',lambda options:buf.getvalue())
    with pytest.raises(Conflict,match='Rapporto del kit'):w.export(WorkflowExport(**c.model_dump(),confirmed=True))
    assert len(s.archive.list(p.id))==1 and s.archive.read(p.id,a.id)[1]==src


def test_shell_grid_chained(env):
    from test_mesh_grid import BASE
    s,p,_,_=env;w=UnifiedWorkflow(s);c=request(env,plan(step('shell','shell',{'wall_mm':3,'pitch_mm':.6},asset_from='root'),step('grid','surface_grid',{**BASE,'pattern':'square'},asset_from='shell')))
    c,r=approve(w,c);c,r2=approve(w,c)
    assert r2['next']['source_sha256']==r['next']['review']['report']['derived_sha256']
    assert w.review(c)['complete'] and len(s.archive.list(p.id))==1
