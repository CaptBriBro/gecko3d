"""Local demonstration: explicit save, reopen SQLite, selective output, publish direct asset.
Provider is a stub returning a fixed plan, not an AI-generated design.
Run from repo root: PYTHONPATH=backend python examples/unified-checkpoint-demo/generate.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
from hashlib import sha256
import json
import trimesh
from forma.services.catalog import ComponentCatalog
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.services.document_context import DocumentContextService
from forma.services.assistant import ProjectAssistantService
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import UnifiedDesigner
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowPlan,WorkflowRequest
from forma.services.unified_evidence import MultimodalWorkflow,EvidenceRequest
from forma.services.workflow_store import WorkflowStore,CheckpointSave,CheckpointAction
from forma.services.lattice_manufacturing import mesh_from_glb
from forma.services.history import ProjectFingerprint
from forma.llm.registry import ProviderRegistry
ROOT=Path(__file__).parent

def write(name,value):
    p=ROOT/name
    p.write_bytes(value) if isinstance(value,bytes) else p.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False))
    return p

with TemporaryDirectory() as tmp:
    tmp=Path(tmp);cad=CadService();assembly=AssemblyService(CircuitService(),cad);assistant=ProjectAssistantService(DocumentContextService(),ProviderRegistry(),assembly,cad,EnclosureService(assembly.layout));archive=OrganicArchive(tmp/'organic')
    p=ComponentCatalog().demo();base=ProjectFingerprint.base(p)
    src=(ROOT.parent/'unified-designer-demo'/'lattice-source.glb').read_bytes();a=archive.add(p.id,src,name='Forma organica sintetica',mm_per_unit=20)
    plan=WorkflowPlan.model_validate({'message':'Guscio, analisi e preparazione alla stampa','steps':[
        {'id':'shell','title':'Crea guscio','asset_from':'root','action':{'kind':'shell','options':{'wall_mm':3,'pitch_mm':1}}},
        {'id':'analysis','title':'Analisi','asset_from':'shell','action':{'kind':'manufacturing_analysis','options':{'voxel_mm':1,'minimum_thickness_mm':3}}},
        {'id':'print','title':'Stampa','asset_from':'shell','after':['analysis'],'action':{'kind':'print_job','options':{'bed_mm':[220,220,250],'build_axis':'-x'}}}]})
    calls=[]
    def generate(*args):calls.append(True);return plan.model_dump(mode='json')
    profile=SimpleNamespace(id='local-demo-stub',adapter='chat_completions',model='manual-plan',base_url='https://example.invalid/v1',vision=True)
    registry=SimpleNamespace(profiles={profile.id:profile},resolve=lambda *args:SimpleNamespace(generate_structured=generate))
    w=UnifiedWorkflow(UnifiedDesigner(assistant,registry,archive));ev=MultimodalWorkflow(w)
    e=EvidenceRequest(project=p,instruction='Esempio manuale: guscio 3 mm, voxel 1 mm, scala confermata 20 mm/unità.',asset_id=a.id,profile_id=profile.id,selections=[{'kind':'image'},{'kind':'pdf','pages':[1]}]);files=[(n,(ROOT.parent/'unified-evidence-demo'/n).read_bytes()) for n in ('reference.png','requirements.pdf')]
    pack=ev.prepare(e,files);proposal=ev.generate(e.model_copy(update={'consent':True,'transfer_hash':pack['transfer_hash']}),files,with_receipt=True);receipt=proposal['evidence']
    c=WorkflowRequest(project=p,instruction=e.instruction,asset_id=a.id,plan=proposal['plan']);store=WorkflowStore(tmp/'checkpoints.sqlite3')
    r=w.review(c);assert r['next']['id']=='shell' and not r['next']['review']['blockers'];c=c.model_copy(update={'approved':[r['next']['approval_hash']]})
    saved=store.save(p.id,CheckpointSave(name='Demo guscio',request=c,evidence=receipt),w);write('checkpoint-r1.json',saved)
    # New instance and connection, no provider replay.
    store=WorkflowStore(tmp/'checkpoints.sqlite3');loaded=store.get(p.id,saved['id']);assert loaded==saved
    resumed=store.resume(p.id,saved['id'],1,w);assert resumed['next']['id']=='analysis';write('resumed-r1.json',resumed)
    act=CheckpointAction(expected_revision=1,selected=['shell'],confirmed=True);partial=store.select(p.id,saved['id'],act,w);write('selected-shell.zip',partial)
    with ZipFile(BytesIO(partial)) as z:
        assert z.testzip() is None and not any(n.startswith('steps/analysis/') for n in z.namelist());shell=z.read('steps/shell/model.glb');write('shell.glb',shell);assert json.loads(z.read('checkpoint.json'))['evidence']==receipt.model_dump(mode='json')
    published=store.publish(p.id,saved['id'],act,w,p);retry=store.publish(p.id,saved['id'],act,w,p);assert retry['reused'] and retry['asset']==published['asset'] and published['asset'].parent_id==a.id
    for _ in range(2):
        r=w.review(c);assert not r['next']['review']['blockers'];c=c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]})
    r2=store.save(p.id,CheckpointSave(name='Demo guscio',request=c,expected_revision=1,evidence=receipt),w,saved['id']);assert r2['revision']==2 and store.resume(p.id,saved['id'],2,w)['complete'];write('checkpoint-r2.json',r2)
    final=store.select(p.id,saved['id'],CheckpointAction(expected_revision=2,selected=['print'],confirmed=True),w);write('selected-print.zip',final)
    with ZipFile(BytesIO(final)) as z:
        assert z.testzip() is None and 'steps/shell/model.glb' not in z.namelist();assert 'steps/shell/review.json' in z.namelist()
        with ZipFile(BytesIO(z.read('steps/print/kit.zip'))) as kit:
            assert kit.testzip() is None
            for name in ('print.3mf','print.stl'):write(name,kit.read(name))
    checks={}
    for name in ('shell.glb','print.3mf','print.stl'):
        f=ROOT/name;m=mesh_from_glb(f.read_bytes(),20) if f.suffix=='.glb' else trimesh.load(f,force='mesh');assert m.is_volume;checks[name]={'volume_mm3':float(m.volume),'faces':len(m.faces),'bounds_mm':m.bounds.tolist()}
    assert len(archive.list(p.id))==2 and archive.read(p.id,a.id)[1]==src and ProjectFingerprint.base(p)==base and len(calls)==1
    report={'saved_revision_1':saved['revision'],'approved_at_save':saved['approved_count'],'next_after_reopen':resumed['next']['id'],'saved_revision_2':r2['revision'],'approved_final':r2['approved_count'],'published_asset':published['asset'].model_dump(mode='json'),'publish_retry_reused':retry['reused'],'original_unchanged':True,'provider_stub_calls':len(calls),'remote_calls':0,'reimport':checks,'selected_shell_sha256':sha256(partial).hexdigest(),'selected_print_sha256':sha256(final).hexdigest()}
    write('report.json',report);write('source.glb',src);print(json.dumps(report,indent=2))
