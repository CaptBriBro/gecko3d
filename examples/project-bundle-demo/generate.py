"""Demonstrate the actual bundle service on a two-step shell/opening workflow.
PYTHONPATH=backend:backend/tests python examples/project-bundle-demo/generate.py
The project repository is a test double; the checkpoint store is real SQLite.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
import json
import trimesh
from forma.core.errors import NotFound
from forma.services.project_bundle import validate_portable, build_bundle, read_bundle, restore_bundle, hash_bytes
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore, CheckpointSave
from forma.services.unified_designer import UnifiedDesigner
from forma.services.unified_workflow import UnifiedWorkflow, WorkflowRequest, WorkflowSourcePreview, WorkflowExport
from test_assistant import service
ROOT=Path(__file__).parent
class Repo:
    def __init__(self,p):self.projects={p.id:p}
    def get(self,i):
        if i not in self.projects:raise NotFound('Missing')
        return self.projects[i]
    def create(self,p):assert p.id not in self.projects;self.projects[p.id]=p;return p

def approve(w,c):
    r=w.review(c);assert not r['next']['review']['blockers'],r;return c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]})

portable=(ROOT.parent/'portable-backup-demo/example.forma.json').read_bytes();p,_=validate_portable(portable);src=(ROOT.parent/'guided-opening-demo/source.glb').read_bytes();plan=json.loads((ROOT.parent/'guided-opening-demo/rectangle-plan.json').read_text())
with TemporaryDirectory() as t:
    a=OrganicArchive(Path(t)/'source');store=WorkflowStore(a.root/'_workflow_checkpoints.sqlite3');old=service();w=UnifiedWorkflow(UnifiedDesigner(old,old.providers,a));ref=a.add(p.id,src,name='Modello iniziale',mm_per_unit=20)
    c=WorkflowRequest(project=p,instruction='Esempio apertura rettangolare su guscio',asset_id=ref.id,plan=plan);c=approve(w,c);shell=w.source_preview(WorkflowSourcePreview(**c.model_dump(),target_id='opening'));assert hash_bytes(shell)==plan['steps'][1]['surface_source']['sha256']
    c=approve(w,c);kit=w.export(WorkflowExport(**c.model_dump(),confirmed=True))
    with ZipFile(BytesIO(kit)) as z:opening=z.read('steps/opening/model.glb');assert z.read('steps/shell/model.glb')==shell
    ref2=a.add(p.id,shell,name='Guscio',mm_per_unit=20,stage='processed',parent_id=ref.id);ref3=a.add(p.id,opening,name='Finestra',mm_per_unit=20,stage='processed',parent_id=ref2.id);record=store.save(p.id,CheckpointSave(name='Svuota e apri una finestra',request=c),w)
    raw=build_bundle(p,portable,a,store);(ROOT/'example.forma.zip').write_bytes(raw);b=read_bundle(raw)
    # Simulate another installation with an empty archive and independent SQLite database.
    dest=OrganicArchive(Path(t)/'destination');ds=WorkflowStore(dest.root/'_workflow_checkpoints.sqlite3');repo=Repo(p);out=restore_bundle(raw,'Copia recuperata',True,hash_bytes(raw),repo,dest,ds);q=out['project'];assert dest.list(q.id)==a.list(p.id)
    dr=ds.get(q.id,ds.list(q.id)[0]['id']);assert dr['approved_count']==0 and dr['id']!=record['id'];assert store.get(p.id,record['id'])['approved_count']==2
    rw=UnifiedWorkflow(UnifiedDesigner(old,old.providers,dest));rc=WorkflowRequest.model_validate(dr['request']);rc=approve(rw,rc);rc=approve(rw,rc);result=rw.export(WorkflowExport(**rc.model_dump(),confirmed=True));(ROOT/'restored-workflow.zip').write_bytes(result)
    with ZipFile(BytesIO(result)) as z:assert z.read('steps/opening/model.glb')==opening and z.read('steps/shell/model.glb')==shell
    reimports={}
    for r,n in [(ref,'source.glb'),(ref2,'shell.glb'),(ref3,'opening.glb')]:
        data=dest.read(q.id,r.id)[1];assert data==a.read(p.id,r.id)[1];(ROOT/n).write_bytes(data);m=trimesh.load(BytesIO(data),file_type='glb',force='mesh');assert m.is_volume;reimports[n]={'sha256':hash_bytes(data),'faces':len(m.faces),'volume_mm3':float(m.volume)*20**3}
    report={'summary':b['summary'],'original_project':p.id,'restored_project':q.id,'restored_revision':q.revision,'original_approvals':2,'restored_approvals_before_review':0,'after_review':len(rc.approved),'identical_recomputed_glb':True,'reimported':reimports,'measurements_preserved':json.loads(out['portable'])==json.loads(portable),'parent_chain':[r.id for r in [ref,ref2,ref3]],'repository':'test double; checkpoint SQLite real'}
    (ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print(json.dumps(report,indent=2,ensure_ascii=False))
