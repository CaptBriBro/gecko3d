"""Exercise exact quickstart recipes against the existing real backend engines."""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
import math,json
import pytest
import cadquery as cq
import trimesh
from forma.services.cad import CadService
from forma.services.catalog import ComponentCatalog
from forma.services.electronics import CircuitService
from forma.services.organic_assets import OrganicArchive
from forma.domain.models import Project
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowRequest,WorkflowPreview
from test_unified_designer import env
from test_unified_workflow import approve
ROOT=Path(__file__).resolve().parents[2]
RECIPES=json.loads((ROOT/'examples/quickstart-demo/recipes.json').read_text())
@pytest.mark.parametrize('obj',RECIPES,ids=['box','cylinder'])
def test_quickstart_real_cad(obj,tmp_path):
    s=CadService();r=s.mesh([obj]);assert not r['errors'] and len(r['meshes'])==1
    measure=s.measure([obj],obj['id']);v=12000 if obj['type']=='box' else math.pi*15**2*10
    assert measure['volume_mm3']==pytest.approx(v);assert measure['bounds_mm']==pytest.approx([40,30,10] if obj['type']=='box' else [30,30,10])
    raw=s.export([obj],[obj['id']],'stl');m=trimesh.load(BytesIO(raw),file_type='stl',force='mesh');assert m.is_volume and m.volume==pytest.approx(v,rel=.01);assert m.bounds[0,2]==pytest.approx(0,abs=1e-6)
    f=tmp_path/'part.step';f.write_bytes(s.export([obj],[obj['id']],'step'));assert cq.importers.importStep(str(f)).val().Volume()==pytest.approx(v)

def test_quickstart_read_only_circuit_and_short():
    p=ComponentCatalog().demo();before=p.model_dump_json();r=CircuitService().analyze(p)
    assert p.model_dump_json()==before and any('non confermate' in w['message'] for w in r['warnings'])
    d=p.model_dump();a,b=p.instances;d['nets']=[{'name':'Errore di prova','endpoints':[{'instance_id':a.id,'pin':'3V3'},{'instance_id':b.id,'pin':'GND'}]}]
    bad=Project.model_validate(d);stamp=bad.model_dump_json();result=CircuitService().analyze(bad)
    assert any(w['severity']=='error' and 'corto' in w['message'] for w in result['warnings']);assert bad.model_dump_json()==stamp

def test_quickstart_local_import_and_workflow_handoff(env):
    s,p,old,src=env;w=UnifiedWorkflow(s);a=s.archive.add(p.id,src,name='Imported example',mm_per_unit=20,source='local',stage='original')
    assert a.parent_id is None and a.sha256==sha256(src).hexdigest() and a.mm_per_unit==20
    sample=json.loads((ROOT/'examples/guided-workflow-demo/templates.json').read_text())['shell']
    c=WorkflowRequest(project=p,instruction=sample['instruction'],asset_id=a.id,plan=sample['plan']);c1,r=approve(w,c)
    b=w.preview(WorkflowPreview(**c.model_dump(),review_hash=r['next']['approval_hash']));assert b[:4]==b'glTF';assert w.review(c1)['next']['id']=='analysis'
    assert s.archive.read(p.id,a.id)[1]==src and s.archive.read(p.id,old.id)[1]==src and len(s.archive.list(p.id))==2
