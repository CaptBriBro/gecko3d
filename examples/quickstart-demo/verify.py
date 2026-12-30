"""Real local quickstart demonstration. No AI, remote service, GUI or physical hardware."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from io import BytesIO
import json, math
import cadquery as cq
import trimesh
from forma.services.cad import CadService
from forma.services.catalog import ComponentCatalog
from forma.services.electronics import CircuitService
from forma.domain.models import Project
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import UnifiedDesigner
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowRequest,WorkflowPreview
from test_assistant import service
ROOT=Path(__file__).parent
recipes=json.loads((ROOT/'recipes.json').read_text());cad=CadService();report={'cad':{}}
for o in recipes:
    r=cad.mesh([o]);assert not r['errors'] and len(r['meshes'])==1
    kind=o['type'];m=cad.measure([o],o['id']);report['cad'][kind]=m
    for fmt in ('stl','step'):(ROOT/f'{kind}.{fmt}').write_bytes(cad.export([o],[o['id']],fmt))
    sm=trimesh.load(ROOT/f'{kind}.stl',force='mesh');assert sm.is_volume and math.isclose(sm.volume,m['volume_mm3'],rel_tol=.01)
    assert math.isclose(cq.importers.importStep(str(ROOT/f'{kind}.step')).val().Volume(),m['volume_mm3'],rel_tol=1e-8)
p=ComponentCatalog().demo();stamp=p.model_dump_json();result=CircuitService().analyze(p);assert p.model_dump_json()==stamp
bad=p.model_dump();a,b=p.instances;bad['nets']=[{'name':'Errore di prova','endpoints':[{'instance_id':a.id,'pin':'3V3'},{'instance_id':b.id,'pin':'GND'}]}];bad=Project.model_validate(bad);bad_result=CircuitService().analyze(bad);assert any(w['severity']=='error' for w in bad_result['warnings']);report['circuit']={'sample':result,'deliberate_fault':bad_result,'original_unchanged':True,'note':'No physical circuit connected. Deliberate logical fault only.'}
source=(ROOT.parent/'guided-workflow-demo'/'source.glb').read_bytes();(ROOT/'source.glb').write_bytes(source)
with TemporaryDirectory() as tmp:
    archive=OrganicArchive(Path(tmp));asset=archive.add(p.id,source,name='Example cube',mm_per_unit=20,source='local',stage='original');assistant=service();w=UnifiedWorkflow(UnifiedDesigner(assistant,assistant.providers,archive));sample=json.loads((ROOT.parent/'guided-workflow-demo'/'templates.json').read_text())['shell'];c=WorkflowRequest(project=p,instruction=sample['instruction'],asset_id=asset.id,plan=sample['plan']);r=w.review(c);assert not r['next']['review']['blockers'];data=w.preview(WorkflowPreview(**c.model_dump(),review_hash=r['next']['approval_hash']));(ROOT/'shell-preview.glb').write_bytes(data);assert archive.read(p.id,asset.id)[1]==source and len(archive.list(p.id))==1;c=c.model_copy(update={'approved':[r['next']['approval_hash']]});assert w.review(c)['next']['id']=='analysis';m=trimesh.load(BytesIO(data),file_type='glb',force='mesh');assert m.is_volume
    report['organic']={'original_sha256':asset.sha256,'preview_sha256':sha256(data).hexdigest(),'scale_mm_per_unit':20,'original_unchanged':True,'next_node':'analysis','preview_faces':len(m.faces),'review':r['next']['review']['report']}
(ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print('2 STEP, 2 STL, 1 GLB preview validated; circuit and deliberate fault checked; original retained.')
