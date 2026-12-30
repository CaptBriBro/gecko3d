from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import base64,json
import pytest
from PIL import Image,PngImagePlugin
import fitz
from forma.core.errors import Conflict,InvalidInput
from forma.services.unified_evidence import (EvidenceSelection,EvidenceRequest,MultimodalWorkflow,collect,tripo_handoff,read_handoff)
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowPlan
from test_unified_designer import env

def picture(color='red'):
    b=BytesIO();meta=PngImagePlugin.PngInfo();meta.add_text('secret','not transferred');Image.new('RGB',(180,120),color).save(b,format='PNG',pnginfo=meta);return b.getvalue()
def pdf():
    with fitz.open() as d:
        for text in ['Quote confermate: 40 mm','Pagina riservata: NON INVIARE','Foro nominale 4 mm']:
            p=d.new_page();p.insert_text((50,50),text)
        return d.tobytes()

def test_normalize_image():
    src=picture();r,ims=collect([EvidenceSelection(kind='image')],[('reference.png',src)]);assert r[0]['images'][0]['width']==180 and len(ims)==1
    assert b'not transferred' not in ims[0] and ims[0]!=src
    with Image.open(BytesIO(ims[0])) as im:assert im.getpixel((1,1))==(255,0,0)

def test_pdf_selected_text_only():
    r,ims=collect([EvidenceSelection(kind='pdf',pages=[3,1])],[('draw.pdf',pdf())]);assert not ims and [p['page'] for p in r[0]['pages']]==[3,1];assert 'NON INVIARE' not in str(r) and '40 mm' in str(r)

def test_pdf_render_selected_page():
    r,ims=collect([EvidenceSelection(kind='pdf',pages=[1],render_pages=True)],[('draw.pdf',pdf())]);assert len(ims)==1 and r[0]['images'][0]['label']=='e1 pagina 1';assert r[0]['images'][0]['height']<=1600

@pytest.mark.parametrize('kind,data,pages',[('image',b'invalid',[]),('pdf',b'not pdf',[1]),('pdf',pdf(),[4]),('image',b'',[])])
def test_invalid_file(kind,data,pages):
    with pytest.raises(InvalidInput):collect([EvidenceSelection(kind=kind,pages=pages)],[('bad',data)])

def test_consent_payload_and_destination(env):
    s,p,a,_=env;calls=[]
    prof=SimpleNamespace(id='vision',adapter='chat_completions',model='stub',base_url='https://example.test/v1',vision=True)
    def gen(system,user,images,schema):
        calls.append((system,user,images));assert schema is WorkflowPlan;return {'message':'Need confirmed scale','questions':['Scala?']}
    s.providers=SimpleNamespace(profiles={'vision':prof},resolve=lambda profile,vision:SimpleNamespace(generate_structured=gen));w=MultimodalWorkflow(UnifiedWorkflow(s))
    c=EvidenceRequest(project=p,instruction='Valuta riferimento',asset_id=a.id,profile_id='vision',selections=[{'kind':'image'},{'kind':'pdf','pages':[1]}]);files=[('pic.png',picture()),('drawing.pdf',pdf())];pack=w.prepare(c,files);assert not calls
    assert 'NON INVIARE' not in pack['user'] and len(pack['images'])==1
    with pytest.raises(InvalidInput):w.generate(c,files)
    approved=c.model_copy(update={'consent':True,'transfer_hash':pack['transfer_hash']})
    with pytest.raises(Conflict):w.generate(approved,[('pic.png',picture('blue')),files[1]])
    prof.base_url='https://changed.test/v1'
    with pytest.raises(Conflict):w.generate(approved,files)
    prof.base_url='https://example.test/v1';assert not calls
    assert w.generate(approved,files).questions==['Scala?'];assert calls[0]==(pack['system'],pack['user'],pack['images'])
    prof.vision=False
    with pytest.raises(InvalidInput):w.prepare(c,files)

def test_handoff_roundtrip_and_tamper():
    files=[('pic.png',picture())];sels=[EvidenceSelection(kind='image')]
    with pytest.raises(InvalidInput):tripo_handoff(files,sels,'p')
    kit=tripo_handoff(files,sels,'p',confirmed=True);raw,e=read_handoff(kit,1);assert raw.startswith(b'\x89PNG') and e['bytes']==len(raw)
    with ZipFile(BytesIO(kit)) as z:m=z.read('manifest.json')
    b=BytesIO()
    with ZipFile(b,'w') as z:z.writestr('manifest.json',m);z.writestr('image-01.png',picture('blue'))
    with pytest.raises(InvalidInput):read_handoff(b.getvalue(),1)
    with pytest.raises(InvalidInput):read_handoff(b'bad',1)

def test_no_pdf_in_tripo():
    with pytest.raises(InvalidInput):tripo_handoff([('drawing.pdf',pdf())],[EvidenceSelection(kind='pdf',pages=[1])],'p',confirmed=True)

def test_api_multimodal_and_tripo(env):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.unified import router
    s,p,a,_=env;prof=SimpleNamespace(id='vision',adapter='chat_completions',model='stub',base_url='https://example.test/v1',vision=True)
    registry=SimpleNamespace(profiles={'vision':prof},resolve=lambda *args:SimpleNamespace(generate_structured=lambda *args:{'message':'Domanda','questions':['Scala?']}))
    app=FastAPI();app.include_router(router);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:p),assistant=s.assistant,providers=registry);app.state.settings=SimpleNamespace(organic_data=s.archive.root)
    cli=TestClient(app);c=EvidenceRequest(project=p,instruction='test',asset_id=a.id,profile_id='vision',selections=[{'kind':'image'}]);raw=picture();files=[('files',('ref.png',raw,'image/png'))]
    r=cli.post('/unified/workflow/evidence/prepare',data={'context_json':c.model_dump_json()},files=files);assert r.status_code==200,r.text
    c=c.model_copy(update={'consent':True,'transfer_hash':r.json()['transfer_hash']});r=cli.post('/unified/workflow/evidence/generate',data={'context_json':c.model_dump_json()},files=files);assert r.status_code==200 and r.json()['questions']==['Scala?']
    rr=cli.post('/unified/workflow/evidence/generate-receipt',data={'context_json':c.model_dump_json()},files=files);assert rr.status_code==200 and rr.json()['plan']['questions']==['Scala?'] and len(rr.json()['evidence']['records'])==1
    r=cli.post('/unified/workflow/tripo-handoff',data={'project_id':p.id,'confirmed':'true'},files=files);assert r.status_code==200 and read_handoff(r.content,1)[0].startswith(b'\x89PNG')


def test_text_only_profile_and_scan(env):
    s,p,a,_=env;prof=SimpleNamespace(id='text',adapter='chat_completions',model='stub',base_url='https://example.test/v1',vision=False)
    s.providers=SimpleNamespace(profiles={'text':prof})
    w=MultimodalWorkflow(UnifiedWorkflow(s));c=EvidenceRequest(project=p,instruction='test',asset_id=a.id,profile_id='text',selections=[{'kind':'pdf','pages':[1]}])
    with fitz.open() as doc:doc.new_page();raw=doc.tobytes()
    r=w.prepare(c,[('scan.pdf',raw)]);assert r['images']==[] and r['records'][0]['pages'][0]['no_text']
    with pytest.raises(InvalidInput):w.prepare(c.model_copy(update={'selections':[EvidenceSelection(kind='pdf',pages=[1],render_pages=True)]}),[('scan.pdf',raw)])

def test_budget_and_animated():
    from forma.services.unified_evidence import MAX_FILE
    with pytest.raises(InvalidInput):collect([EvidenceSelection(kind='image')],[('big',b'x'*(MAX_FILE+1))])
    b=BytesIO();Image.new('RGB',(16,16),'red').save(b,format='WEBP',save_all=True,append_images=[Image.new('RGB',(16,16),'blue')],duration=100)
    with pytest.raises(InvalidInput):collect([EvidenceSelection(kind='image')],[('animated.webp',b.getvalue())])
