"""Synthetic component + PDF, actual STEP/PDF validation, repository doubles.
From root: PYTHONPATH=backend:backend/tests python examples/bundle-dependencies-demo/generate.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from forma.assembly.step import StepGeometry
from forma.services.project_bundle import read_bundle,restore_bundle,hash_bytes
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore
from test_bundle_dependencies import fixture,deps,Repo
ROOT=Path(__file__).parent
with TemporaryDirectory() as d:
    root=Path(d);p,a,s,src,raw,step,doc=fixture(root/'original');b=read_bundle(raw);target=deps()
    r=restore_bundle(raw,'Recovered component',True,hash_bytes(raw),Repo(p),OrganicArchive(root/'copy'),WorkflowStore(root/'copy/checkpoints.sqlite3'),target)
    q=r['project'];assert q.components==p.components and q.id!=p.id
    sb=target.steps.get_asset(step.asset_id);ref,pdf=target.documents.get(doc.sha256)
    assert sb==src.steps.get_asset(step.asset_id) and (ref,pdf)==src.documents.get(doc.sha256)
    shape=StepGeometry(target.steps).load(step);assert shape.isValid() and abs(shape.Volume()-6)<1e-8
    with target.documents.reader.open(pdf) as f:assert len(f)==1 and 'Example component' in f[0].get_text()
    (ROOT/'example.forma.zip').write_bytes(raw);(ROOT/'restored.step').write_bytes(sb);(ROOT/'restored.pdf').write_bytes(pdf)
    (ROOT/'restored-project.json').write_text(q.model_dump_json(indent=2))
    report={'summary':b['summary'],'new_project_id':q.id,'original_project_id':p.id,'step_dimensions_mm':[step.width,step.length,step.height],'step_volume_mm3':shape.Volume(),'pdf_pages':ref.pages,'step_identical':True,'pdf_identical':True,'repository':'in-memory doubles; real STEP/PDF parsers and SQLite checkpoint store'}
    (ROOT/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
