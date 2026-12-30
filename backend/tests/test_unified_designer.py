"""Real local engines; provider test double only. No live network or DB."""
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import json
import pytest
from pydantic import ValidationError
from forma.core.errors import Conflict, InvalidInput
from forma.domain.models import Project
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import (UnifiedDesigner,UnifiedContext,UnifiedDraft,BindRequest,ReviewRequest,ExecuteRequest,GenerateRequest)
from forma.services.history import ProjectFingerprint
from forma.services.catalog import ComponentCatalog
from test_assistant import service as old_service
from test_mesh_editing import cube
from test_mesh_grid import BASE
from test_hybrid_spatial import study_fixture

@pytest.fixture
def env(tmp_path):
    p=ComponentCatalog().demo();store=OrganicArchive(tmp_path);src=cube();ref=store.add(p.id,src,name='Cube',mm_per_unit=20)
    old=old_service();svc=UnifiedDesigner(old,old.providers,store)
    return svc,p,ref,src

def context(p,a=None,**kw):return dict(project=p,instruction='Ricetta confermata',asset_id=a.id if a else None,**kw)
def bind(s,p,a,action):
    c=context(p,a);pr=s.bind(BindRequest(**c,draft=UnifiedDraft(message='Proposta di prova',action=action)))
    return ReviewRequest(**c,proposal=pr)
def approve(s,c):
    r=s.review(c);return r,ExecuteRequest(**c.model_dump(),review_hash=r['review_hash'],confirmed=True)

@pytest.mark.parametrize('bad',[{'message':'test','action':{'kind':'python','options':{'code':'print(1)'}}},{'message':'test','action':{'kind':'segment','options':{'url':'https://example.org'}}},{'message':'test','action':None},{'message':'test','questions':['missing'],'action':{'kind':'segment','options':{}}},{'message':'test','action':{'kind':'project_patch','options':{'message':'x','operations':[]}}}])
def test_invalid_drafts(bad):
    with pytest.raises(ValidationError):UnifiedDraft.model_validate(bad)

def test_missing_source_and_questions(env):
    s,p,a,_=env
    with pytest.raises(InvalidInput,match='Seleziona'):bind(s,p,None,{'kind':'segment','options':{}})
    c=context(p,a);pr=s.bind(BindRequest(**c,draft=UnifiedDraft(message='Manca misura',questions=['Quale diametro?'])))
    with pytest.raises(InvalidInput,match='domande'):s.review(ReviewRequest(**c,proposal=pr))

def test_prepare_and_provider_requires_consent(env):
    s,p,a,src=env;calls=[]
    class Provider:
        model='fake-structured'
        def generate_structured(self,system,user,images,schema):
            calls.append((system,user,images));assert not images and schema is UnifiedDraft
            assert 'untrusted' in system and a.id in user and 'schema' in json.loads(user)
            return {'message':'Segmenta','action':{'kind':'segment','options':{'method':'connected'}}}
    s.providers=SimpleNamespace(resolve=lambda profile,vision:Provider())
    pack=s.prepare(UnifiedContext(**context(p,a)));c=GenerateRequest(**context(p,a),profile_id='test',transfer_hash=pack['transfer_hash'])
    assert pack['asset'].sha256==a.sha256 and not calls
    with pytest.raises(InvalidInput,match='Conferma'):s.generate(c)
    assert not calls
    with pytest.raises(Conflict,match='Contesto da inviare'):s.generate(c.model_copy(update={'consent':True,'transfer_hash':'0'*64}))
    assert not calls
    pr=s.generate(c.model_copy(update={'consent':True}));assert len(calls)==1 and pr.model=='fake-structured'
    assert pr.context_hash==pack['context_hash'] and len(s.archive.list(p.id))==1
    assert s.review(ReviewRequest(**context(p,a),proposal=pr))['kind']=='segment'

def test_project_patch_history_and_no_mutation(env):
    s,p,_,_=env;before=ProjectFingerprint.base(p)
    c=bind(s,p,None,{'kind':'project_patch','options':{'message':'Rinomina','operations':[{'kind':'rename_project','name':'Unified demo'}]}})
    r,e=approve(s,c);assert r['output']=='project' and not r['blockers']
    result=s.execute(e);assert result['project'].name=='Unified demo' and len(result['project'].assistant_history)==1
    assert ProjectFingerprint.base(p)==before and ProjectFingerprint.state(s.assistant.undo(result['project']))==ProjectFingerprint.state(p)

def test_review_and_apply_segment(env):
    s,p,a,src=env;c=bind(s,p,a,{'kind':'segment','options':{'method':'crease','angle':45}});r,e=approve(s,c)
    assert r['output']=='asset' and len(s.archive.list(p.id))==1
    preview=s.preview_mesh(e);assert len(s.archive.list(p.id))==1
    result=s.execute(e);child=result['asset'];assert child.parent_id==a.id and child.stage=='segment' and s.archive.read(p.id,child.id)[1]==preview
    assert s.archive.read(p.id,a.id)[1]==src and child.sha256==r['report']['derived_sha256']

def test_stale_review_context_and_action(env):
    s,p,a,_=env;c=bind(s,p,a,{'kind':'segment','options':{}});r,e=approve(s,c)
    with pytest.raises(InvalidInput,match='Approvazione'):s.execute(e.model_copy(update={'confirmed':False}))
    with pytest.raises(Conflict,match='obsoleta'):s.execute(e.model_copy(update={'review_hash':'0'*64}))
    with pytest.raises(Conflict,match='Contesto'):s.execute(e.model_copy(update={'instruction':'changed'}))
    raw=e.model_dump();raw['project']['name']='changed'
    with pytest.raises(Conflict,match='Contesto'):s.execute(ExecuteRequest.model_validate(raw))
    raw=e.model_dump();raw['proposal']['draft']['action']['options']['method']='crease'
    with pytest.raises(Conflict,match='obsoleta'):s.execute(ExecuteRequest.model_validate(raw))
    assert len(s.archive.list(p.id))==1

def test_cross_project_asset_rejected(env):
    s,p,a,_=env
    with pytest.raises(ValueError,match='Asset non trovato'):bind(s,Project(name='Other'),a,{'kind':'segment','options':{}})

@pytest.mark.parametrize('kind,options',[('shell',{'wall_mm':3,'pitch_mm':1}),('cavity',{'cavities':[{'id':'pcb','center_mm':[20,20,20],'size_mm':[10,10,8]}]}),('lattice',{'period_mm':16,'voxel_mm':1,'skin_mm':3,'threshold_low':.4,'threshold_high':.4}),('open_channel',{'points_mm':[[-8,10,20],[48,10,20]],'inner_diameter_mm':4,'wall_mm':2,'separation_mm':2,'voxel_mm':.5})])
def test_mesh_dispatch(env,kind,options):
    s,p,a,src=env;c=bind(s,p,a,{'kind':kind,'options':options});r,e=approve(s,c)
    child=s.execute(e)['asset'];assert child.parent_id==a.id and r['report']['derived_sha256']==child.sha256 and s.archive.read(p.id,a.id)[1]==src

def test_grid_dispatch_on_shell(env):
    s,p,a,_=env;c=bind(s,p,a,{'kind':'shell','options':{'wall_mm':3,'pitch_mm':.6}});_,e=approve(s,c);a=s.execute(e)['asset']
    c=bind(s,p,a,{'kind':'surface_grid','options':{**BASE,'pattern':'square'}});r,e=approve(s,c)
    assert s.execute(e)['asset'].parent_id==a.id

def test_enclosure_dispatch(env):
    s,_,_,src=env;p,recipe=study_fixture(True);a=s.archive.add(p.id,src,name='Cube',mm_per_unit=100)
    c=bind(s,p,a,{'kind':'organic_enclosure','recipe':recipe.model_dump(),'placement':{'center_mm':[100,100,100],'split':False}});r,e=approve(s,c)
    assert r['report']['cavity']['texture_preserved'] and s.execute(e)['asset'].parent_id==a.id

@pytest.mark.parametrize('kind,options',[('bent_tube',{'points_mm':[[0,0,0],[30,0,0],[30,30,0]]}),('reducer',{}),('print_job',{'bed_mm':[100,100,100]})])
def test_export_dispatch(env,kind,options):
    s,p,a,_=env;c=bind(s,p,a if kind=='print_job' else None,{'kind':kind,'options':options});r,e=approve(s,c)
    assert r['output']=='zip'
    with ZipFile(BytesIO(s.execute(e))) as z:
        assert z.testzip() is None and 'report.json' in z.namelist()
        assert ('print.3mf' if kind=='print_job' else 'part.step') in z.namelist()
    assert len(s.archive.list(p.id))==1

def test_analysis_read_only(env):
    s,p,a,_=env;c=bind(s,p,a,{'kind':'manufacturing_analysis','options':{'voxel_mm':1,'minimum_thickness_mm':3}});r,e=approve(s,c)
    assert r['output']=='report' and r['report']['material_voxels']>0 and s.execute(e)['output']=='report' and len(s.archive.list(p.id))==1

def test_routes(env,tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.unified import router
    from forma.api.errors import install_error_handlers
    s,p,a,_=env;app=FastAPI();app.include_router(router);install_error_handlers(app)
    app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:p),assistant=s.assistant,providers=s.providers)
    cli=TestClient(app);base=context(p,a);base['project']=p.model_dump(mode='json');draft={'message':'Segmenta','action':{'kind':'segment','options':{}}}
    res=cli.post('/unified/bind',json={**base,'draft':draft});assert res.status_code==200,res.text
    base['proposal']=res.json();res=cli.post('/unified/review',json=base);assert res.status_code==200,res.text
    base['review_hash']=res.json()['review_hash'];res=cli.post('/unified/execute',json=base);assert res.status_code==400 and len(s.archive.list(p.id))==1
    res=cli.post('/unified/preview-mesh',json=base);assert res.status_code==200 and res.content[:4]==b'glTF'
    res=cli.post('/unified/execute',json={**base,'confirmed':True});assert res.status_code==200,res.text
    assert res.json()['asset']['parent_id']==a.id

def test_cad_ecad_patch_review(env):
    s,p,_,_=env;i=p.instances[1]
    c=bind(s,p,None,{'kind':'project_patch','options':{'message':'Ripositiona U2 e rigenera il case','operations':[{'kind':'move_instance','instance_id':i.id,'x':22,'y':5,'rotation':90},{'kind':'set_enclosure','changes':{'wall':2.2}},{'kind':'generate_enclosure'}]}})
    r,e=approve(s,c);assert not r['blockers'];q=s.execute(e)['project']
    assert q.instances[1].x==22 and q.enclosure.wall==2.2 and len(q.cad_objects)==2 and not p.cad_objects

def test_project_electrical_blockers(env):
    s,p,_,_=env;a,b=p.instances
    ops=[{'kind':'remove_net','net_id':n.id} for n in p.nets[:2]]+[{'kind':'set_net','name':'short','endpoints':[{'instance_id':a.id,'pin':'3V3'},{'instance_id':b.id,'pin':'GND'}]}]
    c=bind(s,p,None,{'kind':'project_patch','options':{'message':'Unsafe change','operations':ops}});r,e=approve(s,c);assert r['blockers']
    with pytest.raises(InvalidInput,match='bloccanti'):s.execute(e)

def test_selected_asset_fingerprint(env):
    s,p,a,src=env;c=bind(s,p,a,{'kind':'segment','options':{}});r,e=approve(s,c)
    other=s.archive.add(p.id,src,name='Other scale',mm_per_unit=10)
    with pytest.raises(Conflict,match='Contesto'):s.execute(e.model_copy(update={'asset_id':other.id}))
    assert len(s.archive.list(p.id))==2


def test_export_report_must_match_review(env,monkeypatch):
    s,p,_,_=env;c=bind(s,p,None,{'kind':'reducer','options':{}});_,e=approve(s,c)
    buf=BytesIO()
    with ZipFile(buf,'w') as z:z.writestr('report.json','{"unexpected":true}')
    monkeypatch.setattr('forma.services.unified_designer.export_reducer',lambda options:buf.getvalue())
    with pytest.raises(Conflict,match='Rapporto del kit'):s.execute(e)
