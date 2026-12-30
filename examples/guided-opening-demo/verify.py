"""Local demo: generate two alternative openings from the same approved shell, no remote calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
import json,copy
import trimesh
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowRequest,WorkflowSourcePreview,WorkflowExport
from forma.services.unified_designer import UnifiedDesigner
from forma.services.organic_assets import OrganicArchive
from forma.services.catalog import ComponentCatalog
from test_assistant import service
from test_mesh_editing import cube
ROOT=Path(__file__).parent
p=ComponentCatalog().demo();raw=cube();reports={}
with TemporaryDirectory() as tmp:
    a=OrganicArchive(Path(tmp));ref=a.add(p.id,raw,name='Synthetic cube',mm_per_unit=20);old=service();w=UnifiedWorkflow(UnifiedDesigner(old,old.providers,a))
    def request(plan):return WorkflowRequest(project=p,instruction='Esempio apertura su guscio, scala 20 mm/unità, selezione simulata.',asset_id=ref.id,plan=plan)
    def approve(c):
        r=w.review(c);assert not r['next']['review']['blockers'];return c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]}),r
    unbound=json.loads((ROOT/'plan-unbound.json').read_text());c,_=approve(request(unbound));shell=w.source_preview(WorkflowSourcePreview(**c.model_dump(),target_id='opening'));binding={'sha256':sha256(shell).hexdigest(),'mm_per_unit':20};(ROOT/'source.glb').write_bytes(raw);(ROOT/'shell.glb').write_bytes(shell)
    for shape in ('rectangle','ellipse'):
        plan=copy.deepcopy(unbound);plan['steps'][1]['surface_source']=binding;plan['steps'][1]['action']['options']['shape']=shape
        c,_=approve(request(plan));c,r=approve(c);assert w.review(c)['complete'];report=r['next']['review']['report'];assert report['holes']==1
        kit=w.export(WorkflowExport(**c.model_dump(),confirmed=True));(ROOT/f'{shape}-workflow.zip').write_bytes(kit)
        with ZipFile(BytesIO(kit)) as z:
            assert z.testzip() is None and z.read('inputs/source.glb')==raw and z.read('steps/shell/model.glb')==shell
            (ROOT/f'{shape}.glb').write_bytes(z.read('steps/opening/model.glb'));(ROOT/f'{shape}-plan.json').write_bytes(z.read('plan.json'))
        reports[shape]=report
    assert len(a.list(p.id))==1 and a.read(p.id,ref.id)[1]==raw
for name in ('source','shell','rectangle','ellipse'):
    mesh=trimesh.load(ROOT/f'{name}.glb',force='mesh');assert mesh.is_volume;reports[name+'_reimport']={'faces':len(mesh.faces),'volume_mm3':float(mesh.volume)*20**3}
(ROOT/'report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False));print('4 GLB solidi reimportati, 2 workflow ZIP verificati, originale immutato');print([(k,reports[k]['removed_voxel_mm3']) for k in ('rectangle','ellipse')])
