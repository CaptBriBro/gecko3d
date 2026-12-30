"""Forma adapter + HTTP contract for mimir tripo3d. MCP session and network are fakes."""
import asyncio
from types import SimpleNamespace
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp_remoto import ClienteMcp
from modelli_3d.esempi import triangolo_glb
from tripo3d import SERVER_TRIPO, Trasferimenti
from forma.services.organic_assets import OrganicArchive
from forma.services.tripo_progetto import TripoProgetto

PNG=b'\x89PNG\r\n\x1a\n'+b'x'*20
URL='https://cdn.tripo-storage.example/m.glb?sig=SEGRETO'
SCHEMI={'tripo_upload_image':{'type':'object','properties':{'content_type':{'type':'string'},'size_bytes':{'type':'integer'}}},
        'tripo_image_to_3d':{'type':'object','properties':{'input':{'type':'string'},'model':{'type':'string','enum':['v3.5']},'texture':{'type':'boolean'},'pbr':{'type':'boolean'}},'required':['input','model']},
        'tripo_task_status':{'type':'object','properties':{'task_id':{'type':'string'}},'required':['task_id']},
        'tripo_task_list':{'type':'object','properties':{'limit':{'type':'integer'}}}}


class Sessione:
    def __init__(self):self.calls=[]
    async def list_tools(self,**k):return SimpleNamespace(tools=[SimpleNamespace(name=n,inputSchema=s) for n,s in SCHEMI.items()],nextCursor=None)
    async def call_tool(self,name,arguments):
        self.calls.append((name,arguments))
        if name=='tripo_upload_image':return {'upload_grant':{'upload_url':'https://up.tripo-storage.example/1','required_headers':{}},'file_token':'file_1'}
        if name=='tripo_image_to_3d':return {'data':{'task_id':'task-1','status':'queued'}}
        if name=='tripo_task_status':return {'data':{'task_id':arguments['task_id'],'status':'success','name':'Vaso','output':{'model_url':URL}}}
        return {'data':{'tasks':[{'task_id':'task-1','status':'success','output':{'model_url':URL}},{'task_id':'task-2','status':'running'}]}}


def rete(metodo,url,*,host_ammessi,**kw):
    return SimpleNamespace(status_code=200,headers={},content=triangolo_glb(punti=((0,0,0),(2,0,0),(0,1,0))) if metodo=='GET' else b'')


class Gestore:
    def __init__(self,cliente):self.cliente=cliente;self.collegato=False
    def richiedi_cliente(self):
        if not self.collegato:raise ValueError("Account non collegato: collegare prima l'account")
        return self.cliente
    def stato_pubblico(self):return {'stato':'collegato' if self.collegato else 'scollegato','errore':None,'url_login':None,'login_ricordato':False,'tool':[]}
    async def collega(self,attendi_s=0):self.collegato=True;return self.stato_pubblico()
    async def scollega(self,dimentica=False):self.collegato=False;return self.stato_pubblico()


@pytest.fixture
def app(tmp_path):
    from forma.api.routers import tripo, organic
    s=Sessione();c=ClienteMcp(s,SERVER_TRIPO);asyncio.run(c.discover());g=Gestore(c)
    t=TripoProgetto(tmp_path,tmp_path/'organic',gestore=g)
    t.flusso._trasf=Trasferimenti(('up.tripo-storage.example','cdn.tripo-storage.example'),invia=rete)
    a=FastAPI();a.include_router(tripo.router);a.include_router(organic.router)
    from forma.api.errors import install_error_handlers;install_error_handlers(a)
    from forma.domain.models import Project
    a.state.settings=SimpleNamespace(organic_data=tmp_path/'organic');a.state.tripo=t
    a.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:Project(id=id)))
    return TestClient(a),s,t


def test_not_connected_then_generation_flow(app):
    client,s,t=app
    r=client.post('/tripo/generate/propose',files={'front':('f.png',PNG,'image/png')});assert r.status_code==400 and 'collegare' in r.json()['detail']
    assert client.post('/tripo/connect').json()['stato']=='collegato'
    plan=client.post('/tripo/generate/propose',files={'front':('f.png',PNG,'image/png')}).json()
    assert plan['tool']=='tripo_image_to_3d' and plan['opzioni']['model']=='v3.5' and not any(n=='tripo_image_to_3d' for n,_ in s.calls)
    assert client.post('/tripo/generate/approve',data={'plan_id':plan['id']}).status_code==400
    st=client.post('/tripo/generate/approve',data={'plan_id':plan['id'],'confirmed':'true'}).json();assert st['id']=='task-1'
    assert client.get('/tripo/tasks/task-1').json()['pronto']


def test_import_scale_and_library_flags(app):
    client,s,t=app;client.post('/tripo/connect')
    plan=client.post('/tripo/import/propose',data={'ref':'task-1'}).json();assert plan['tipo']=='download' and plan['nome']=='Vaso'
    ref=client.post('/tripo/import/approve',data={'project_id':'p','plan_id':plan['id'],'size_mm':'120','confirmed':'true'}).json()
    assert ref['source']=='tripo' and ref['tripo_ref']=='task-1' and ref['mm_per_unit']==60 and ref['name']=='Vaso'
    assert t.impostazioni.leggi().lato_reale_mm_predefinito==120
    lib=client.get('/tripo/library',params={'project_id':'p'}).json()
    assert [(v['id'],v['importato']) for v in lib['voci']]==[('task-1',True),('task-2',False)] and 'SEGRETO' not in str(lib)


def test_storage_host_approval(app):
    client,s,t=app;client.post('/tripo/connect')
    t.impostazioni.aggiorna(host_storage_ammessi=[]);t.flusso._trasf=None
    plan=client.post('/tripo/import/propose',data={'ref':'task-1'}).json()
    r=client.post('/tripo/import/approve',data={'project_id':'p','plan_id':plan['id'],'size_mm':'50','confirmed':'true'})
    assert r.status_code==409 and r.json()['host']=='cdn.tripo-storage.example' and 'sig' not in r.text
    assert 'cdn.tripo-storage.example' in client.post('/tripo/storage-hosts/approve',data={'host':'cdn.tripo-storage.example'}).json()['host_storage_ammessi']


def test_settings_roundtrip_and_validation(app):
    client,s,t=app
    st=client.get('/tripo/settings').json();st['qualita_texture']='detailed'
    assert client.put('/tripo/settings',json=st).json()['qualita_texture']=='detailed'
    assert client.get('/tripo/status').json()['settings']['qualita_texture']=='detailed'
    st['lato_reale_mm_predefinito']=-3;assert client.put('/tripo/settings',json=st).status_code==422


def test_provider_crash_hides_message(app):
    client,s,t=app;client.post('/tripo/connect')
    async def boom(*a,**k):raise RuntimeError('https://signed?secret=x')
    t.flusso.stato=boom
    r=client.get('/tripo/tasks/x');assert r.status_code==502 and 'secret' not in r.text and 'RuntimeError' in r.text
