from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
import json
import pytest
from forma.services.mesh_grid import SurfaceOpeningOptions,opening_glb
from forma.services.mesh_editing import analyze_glb
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowSourcePreview,WorkflowExport
from forma.core.errors import Conflict,InvalidInput
from test_mesh_grid import shell,winding
from test_mesh_editing import cube
from test_unified_workflow import env,approve,request,step,plan

BASE=dict(center_mm=(20,20,40),normal=(0,0,1),x_dir=(1,0,0),width_mm=12,height_mm=8,front_mm=3,depth_mm=14,voxel_mm=.6,border_mm=2)
def options(**kw):return SurfaceOpeningOptions(**{**BASE,**kw})

@pytest.mark.parametrize('shape,area',[('rectangle',96),('ellipse',75.398)])
def test_single_opening_preserves_far_wall(shell,shape,area):
    out,r=opening_glb(shell,20,options(shape=shape));assert r['holes']==1 and r['skipped']==0
    assert r['projected_area_mm2']==pytest.approx(area,rel=.001)
    assert r['removed_voxel_mm3']>0 and analyze_glb(out)['closed_edge_manifold']
    assert abs(winding(out,(20,20,38)))<1e-5 and abs(winding(out,(20,20,2))-1)<1e-5
    assert abs(winding(out,(32,20,38))-1)<1e-5
    assert opening_glb(shell,20,options(shape=shape))[0]==out

@pytest.mark.parametrize('changes',[{'width_mm':60},{'center_mm':(2,20,40)},{'center_mm':(20,20,32)},{'depth_mm':2.4},{'normal':(0,0,-1)}])
def test_reject_incomplete_or_wrong_wall(shell,changes):
    with pytest.raises(ValueError):opening_glb(shell,20,options(**changes))

def test_solid_rejected():
    with pytest.raises(ValueError):opening_glb(cube(),20,options())

def test_subvoxel_opening_rejected():
    with pytest.raises(ValueError):options(width_mm=1)

def test_bound_opening_replay(env):
    s,p,a,src=env;w=UnifiedWorkflow(s)
    def recipe(binding=None):
        n=step('opening','surface_opening',BASE,asset_from='shell',surface_required=True)
        if binding:n['surface_source']=binding
        return plan(step('shell','shell',{'wall_mm':3,'pitch_mm':.6},asset_from='root'),n)
    c,_=approve(w,request(env,recipe()));raw=w.source_preview(WorkflowSourcePreview(**c.model_dump(),target_id='opening'))
    with pytest.raises(InvalidInput,match='Seleziona'):w.review(c)
    b={'sha256':sha256(raw).hexdigest(),'mm_per_unit':20};q,_=approve(w,request(env,recipe(b)));q,r=approve(w,q)
    assert r['next']['review']['report']['holes']==1 and w.review(q)['complete']
    with ZipFile(BytesIO(w.export(WorkflowExport(**q.model_dump(),confirmed=True)))) as z:
        assert z.testzip() is None and json.loads(z.read('plan.json'))['steps'][1]['surface_source']==b
        assert z.read('inputs/source.glb')==src
    wrong,_=approve(w,request(env,recipe({**b,'mm_per_unit':10})))
    with pytest.raises(Conflict,match='selezionala'):w.review(wrong)
    assert len(s.archive.list(p.id))==1

def test_opening_checkpoint_roundtrip(env,tmp_path):
    from forma.services.workflow_store import WorkflowStore,CheckpointSave
    s,p,a,_=env;w=UnifiedWorkflow(s);c,_=approve(w,request(env,plan(step('shell','shell',{'wall_mm':3,'pitch_mm':.6},asset_from='root'),step('opening','surface_opening',BASE,asset_from='shell',surface_required=True))))
    raw=w.source_preview(WorkflowSourcePreview(**c.model_dump(),target_id='opening'));b={'sha256':sha256(raw).hexdigest(),'mm_per_unit':20}
    q,_=approve(w,request(env,plan(step('shell','shell',{'wall_mm':3,'pitch_mm':.6},asset_from='root'),step('opening','surface_opening',BASE,asset_from='shell',surface_required=True,surface_source=b))))
    store=WorkflowStore(tmp_path/'opening.sqlite3');saved=store.save(p.id,CheckpointSave(name='Finestra',request=q),w)
    reopened=WorkflowStore(store.path);assert reopened.get(p.id,saved['id'])['request']['plan']['steps'][1]['surface_source']==b
    r=reopened.resume(p.id,saved['id'],1,w);assert r['next']['review']['report']['holes']==1

def test_previous_grid_bytes_unchanged():
    from pathlib import Path
    from forma.services.mesh_grid import MeshGridOptions,grid_glb
    root=Path(__file__).resolve().parents[2]/'examples/guided-integration-demo'
    p=json.loads((root/'bound-plan.json').read_text());o=MeshGridOptions.model_validate(p['steps'][1]['action']['options'])
    b,r=grid_glb((root/'shell.glb').read_bytes(),20.0,o);assert b==(root/'grid.glb').read_bytes()
