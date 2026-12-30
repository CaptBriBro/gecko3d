import json
from io import BytesIO
from zipfile import ZipFile
import pytest
from forma.core.errors import InvalidInput
from forma.services.project_bundle import build_bundle, read_bundle, restore_bundle, hash_bytes, encode
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore, CheckpointSave
from forma.services.unified_workflow import WorkflowRequest
from forma.domain.spatial_dependencies import is_stale, fingerprint, digest
from forma.services.portable_project import copy_blockers
from forma.services.bundle_spatial import validate_spatial, rebind
from test_project_bundle import portable, Repo
from test_spatial_dependencies import service, planar, PLAN
from test_unified_workflow import plan, step
from types import SimpleNamespace

@pytest.fixture(scope='module')
def spatial():
    return service().regenerate(planar(),dict(plan=PLAN))['project']

@pytest.fixture
def storage(tmp_path):
    return OrganicArchive(tmp_path/'organic'),WorkflowStore(tmp_path/'checkpoints.sqlite3')

def test_spatial_roundtrip(spatial,storage):
    a,s=storage;p=spatial;before=p.model_dump_json();raw=build_bundle(p,portable(p),a,s)
    with ZipFile(BytesIO(raw)) as z:assert json.loads(z.read('manifest.json'))['version']==3
    b=read_bundle(raw);assert b['summary']['spatial_plans']==1
    q=restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(p),a,s)['project']
    assert q.id!=p.id and q.revision==0 and q.spatial_dependencies.fingerprint!=p.spatial_dependencies.fingerprint
    assert not is_stale(q) and q.cad_objects==p.cad_objects and q.spatial_cables==p.spatial_cables and q.package_poses==p.package_poses
    assert p.model_dump_json()==before and copy_blockers(p)

def test_spatial_checkpoint_rebound(spatial,storage):
    a,s=storage;p=spatial
    c=WorkflowRequest(project=p,instruction='Tube',plan=plan(step('tube','bent_tube',{'points_mm':[[0,0,0],[30,0,0],[30,30,0]],'inner_diameter_mm':4,'wall_mm':2,'bend_radius_mm':10})))
    s.save(p.id,CheckpointSave(name='Snapshot',request=c),SimpleNamespace(unified=SimpleNamespace(_source=lambda _:None)))
    raw=build_bundle(p,portable(p),a,s);assert read_bundle(raw)['summary']['spatial_plans']==2
    q=restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(p),a,s)['project'];r=s.get(q.id,s.list(q.id)[0]['id']);c2=WorkflowRequest.model_validate(r['request'])
    assert c2.project.id==q.id and not is_stale(c2.project) and c2.approved==[] and c2.project.spatial_dependencies==q.spatial_dependencies

def test_stale_source_never_rebound(spatial,storage):
    a,s=storage;p=spatial.model_copy(deep=True);p.instances[1].x+=8
    for f in (lambda:build_bundle(p,portable(p),a,s),lambda:rebind(p,'new','Copy')):
        with pytest.raises(InvalidInput,match='OBSOLETE'):f()

def test_modified_case_never_rebound(spatial):
    p=spatial.model_copy(deep=True);p.cad_objects[0]['name']='manual edit'
    with pytest.raises(InvalidInput):validate_spatial(p)

def test_missing_linked_cable_even_if_rehashed(spatial):
    p=spatial.model_copy(deep=True);p.spatial_cables=[];p.spatial_dependencies.fingerprint=fingerprint(p,p.spatial_dependencies.plan)
    with pytest.raises(InvalidInput,match='Output spaziali'):validate_spatial(p)

def test_unknown_reference_stays_blocked(spatial,storage):
    a,s=storage;p=spatial.model_copy(deep=True);p.cad_objects[0]['asset_id']='external';p.spatial_dependencies.case_hashes[p.cad_objects[0]['id']]=digest(p.cad_objects[0]);p.spatial_dependencies.fingerprint=fingerprint(p,p.spatial_dependencies.plan)
    with pytest.raises(InvalidInput,match='Riferimenti'):build_bundle(p,portable(p),a,s)

def test_old_manifest_cannot_enable_spatial(spatial,storage):
    a,s=storage;p=spatial;raw=build_bundle(p,portable(p),a,s)
    from forma.services.project_bundle import SCOPE_V2
    with ZipFile(BytesIO(raw)) as z:d={n:z.read(n) for n in z.namelist()}
    m=json.loads(d['manifest.json']);m.update(version=2,scope=SCOPE_V2);d['manifest.json']=encode(m);out=BytesIO()
    with ZipFile(out,'w') as z:
        for n,b in d.items():z.writestr(n,b)
    with pytest.raises(InvalidInput,match='Dipendenze spaziali'):read_bundle(out.getvalue())

def test_recovered_case_export_and_regeneration(spatial,storage,tmp_path):
    import cadquery as cq
    from forma.services.cad import CadService
    a,s=storage;p=spatial;raw=build_bundle(p,portable(p),a,s);q=restore_bundle(raw,'Copy',True,hash_bytes(raw),Repo(p),a,s)['project'];ids=list(q.spatial_dependencies.case_hashes)
    svc=CadService();data=svc.export(q.cad_objects,ids,'step',q);path=tmp_path/'case.step';path.write_bytes(data);shape=cq.importers.importStep(str(path)).val();assert shape.isValid() and shape.Volume()>0
    r=service().regenerate(q,dict(poses={'module:b':dict(translation=(0,18,0))}))['project'];assert not is_stale(r) and r.spatial_cables!=q.spatial_cables
