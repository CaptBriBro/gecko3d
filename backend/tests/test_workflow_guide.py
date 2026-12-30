"""Validate frontend sample plans and re-open historical previews using real engines."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import pytest
from forma.services.unified_workflow import UnifiedWorkflow, WorkflowPlan, WorkflowRequest, WorkflowPreview, WorkflowExport
from forma.core.errors import Conflict
from test_unified_designer import env
from test_unified_workflow import approve, plan, step, request

SAMPLES=json.loads((Path(__file__).resolve().parents[2]/'examples/guided-workflow-demo/templates.json').read_text())

@pytest.mark.parametrize('name',['shell','tube','analysis'])
def test_guided_template_schema(name):
    p=WorkflowPlan.model_validate(SAMPLES[name]['plan']);assert p.steps and not p.questions

@pytest.mark.parametrize('name',['tube','analysis'])
def test_guided_sample_real_result(env,name):
    s,p,a,src=env;w=UnifiedWorkflow(s);sample=SAMPLES[name];c=WorkflowRequest(project=p,instruction=sample['instruction'],asset_id=a.id if name=='analysis' else None,plan=sample['plan'])
    c,r=approve(w,c);assert r['next']['review']['output']==('zip' if name=='tube' else 'report');assert w.review(c)['complete']
    if name=='tube':
        with ZipFile(BytesIO(w.export(WorkflowExport(**c.model_dump(),confirmed=True)))) as z:
            with ZipFile(BytesIO(z.read('steps/tube/kit.zip'))) as kit:assert kit.testzip() is None and any(n.endswith('.step') for n in kit.namelist())
    assert s.archive.read(p.id,a.id)[1]==src

def test_historical_preview_prefix_replay(env):
    s,p,a,src=env;w=UnifiedWorkflow(s);c=request(env,plan(step('a','segment',{},asset_from='root'),step('b','segment',{'method':'crease'},asset_from='a')))
    c1,r=approve(w,c);c2,r2=approve(w,c1);done=w.review(c2);assert done['complete']
    for i,rec in enumerate(done['completed']):
        data=w.preview(WorkflowPreview(**{**c2.model_dump(),'approved':c2.approved[:i]},review_hash=rec['approval_hash']))
        assert data[:4]==b'glTF';assert __import__('hashlib').sha256(data).hexdigest()==rec['output_asset']['sha256']
    assert w.review(c2)==done and len(s.archive.list(p.id))==1 and s.archive.read(p.id,a.id)[1]==src
    with pytest.raises(Conflict):w.preview(WorkflowPreview(**{**c2.model_dump(),'approved':[]},review_hash=done['completed'][1]['approval_hash']))
