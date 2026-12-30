"""Run from repo root: PYTHONPATH=backend:backend/tests python examples/guided-workflow-demo/verify.py.
Uses demo fixture helpers; no live provider, database or browser. Exports real models.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
import json
import trimesh
from forma.services.unified_workflow import UnifiedWorkflow, WorkflowRequest, WorkflowPreview, WorkflowExport
from forma.services.unified_designer import UnifiedDesigner
from forma.services.organic_assets import OrganicArchive
from forma.services.catalog import ComponentCatalog
from test_assistant import service
from test_mesh_editing import cube
ROOT=Path(__file__).parent
samples=json.loads((ROOT/'templates.json').read_text()); results={}
with TemporaryDirectory() as tmp:
    project=ComponentCatalog().demo();archive=OrganicArchive(Path(tmp));source=cube();asset=archive.add(project.id,source,name='Example cube',mm_per_unit=20);old=service();w=UnifiedWorkflow(UnifiedDesigner(old,old.providers,archive))
    (ROOT/'source.glb').write_bytes(source)
    for key,sample in samples.items():
        c=WorkflowRequest(project=project,instruction=sample['instruction'],asset_id=asset.id if key!='tube' else None,plan=sample['plan'])
        for step in c.plan.steps:
            r=w.review(c);assert not r['next']['review']['blockers'],r; c=c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]})
        done=w.review(c);assert done['complete'];kit=w.export(WorkflowExport(**c.model_dump(),confirmed=True));(ROOT/f'{key}-kit.zip').write_bytes(kit)
        with ZipFile(BytesIO(kit)) as z:
            assert z.testzip() is None
            if key=='shell':
                b=w.preview(WorkflowPreview(**{**c.model_dump(),'approved':[]},review_hash=done['completed'][0]['approval_hash']));assert sha256(b).hexdigest()==done['completed'][0]['output_asset']['sha256'];assert b==z.read('steps/shell/model.glb');(ROOT/'shell.glb').write_bytes(b)
                with ZipFile(BytesIO(z.read('steps/print/kit.zip'))) as p:
                    assert p.testzip() is None;(ROOT/'print.3mf').write_bytes(p.read('print.3mf'))
            if key=='tube':
                with ZipFile(BytesIO(z.read('steps/tube/kit.zip'))) as p:
                    assert p.testzip() is None
                    for n in p.namelist():
                        if n.endswith('part.stl') or n.endswith('part.step'):(ROOT/('tube-'+Path(n).name)).write_bytes(p.read(n))
        results[key]={'approved':done['approved_count'],'outputs':[n['review']['output'] for n in done['completed']],'reports':[n['review']['report'] for n in done['completed']]}
        assert len(archive.list(project.id))==1 and archive.read(project.id,asset.id)[1]==source
    results['historical_preview_verified']=True
    results['reimported']={}
    for name in ['source.glb','shell.glb','print.3mf','tube-part.stl']:
        m=trimesh.load(ROOT/name,force='mesh');assert m.is_watertight and m.volume>0,name
        results['reimported'][name]={'faces':len(m.faces),'bounds':m.bounds.tolist(),'volume_in_file_units':float(m.volume)}
    (ROOT/'report.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
    print('All three examples approved and exported; historical preview identical; 4 meshes reimported.')
