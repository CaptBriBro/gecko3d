"""Offline spatial backup demonstration with actual CAD exports and SQLite persistence.
Run from root: PYTHONPATH=backend python examples/spatial-bundle-demo/generate.py
The demonstration uses a small direct SQLite repository, not SQLModel.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json, sqlite3
import cadquery as cq
import trimesh
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.domain.spatial_dependencies import is_stale
from forma.services.spatial_dependencies import SpatialDependencyService
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore, CheckpointSave
from forma.services.unified_workflow import WorkflowRequest
from forma.services.project_bundle import build_bundle, read_bundle, restore_bundle, hash_bytes, encode
from forma.services.restore_journal import ReadOnlyProjects, database_scope

OUT=Path(__file__).resolve().parent
class DemoRepo(ReadOnlyProjects):
    def create(self,p):
        with sqlite3.connect(self.path) as con:con.execute('INSERT INTO projects VALUES (?,?,?)',(p.id,p.revision,p.model_dump_json()))
        return p
    def load(self,pid):
        with self.connect() as con:return Project.model_validate_json(con.execute('SELECT payload FROM projects WHERE id=?',(pid,)).fetchone()[0])

def generate():
    cad=CadService();spatial=SpatialDependencyService(AssemblyService(CircuitService(),cad))
    p=Project(name='Due moduli con cavo e contenitore',package_mode=True,components=[Component(id='a',name='Socket',width=20,length=16,height=6,ports=[Port(name='P',side='right',width=4,height=3,bottom=1,confirmed=True)]),Component(id='b',name='Plug',width=12,length=10,height=6,ports=[Port(name='Q',side='right',width=4,height=3,bottom=1,confirmed=True)])],instances=[Instance(id='a',component_id='a',label='A',x=0),Instance(id='b',component_id='b',label='B',x=45)],package_poses={'module:b':PackagePose()})
    p=spatial.regenerate(p,dict(plan=dict(cables=[dict(name='link',start=dict(port=dict(instance_id='a',name='P'),offset=5),end=dict(port=dict(instance_id='b',name='Q'),offset=5),diameter=1,clearance=.5)],case=dict(clearance=3,cable_saddles=True))))['project']
    payload=encode(dict(project=p.model_dump(mode='json'),drafts=[],scope='project-and-guided-drafts',created='2026-12-09T00:00:00Z')).decode();portable=encode(dict(format='forma-portable',version=1,payload=payload,sha256=hash_bytes(payload.encode())))
    with TemporaryDirectory() as td:
        root=Path(td);a=OrganicArchive(root/'source');s=WorkflowStore(a.root/'checkpoints.sqlite3')
        request=WorkflowRequest(project=p,instruction='Tubo',plan=dict(message='Tubo',steps=[dict(id='tube',title='Tubo',action=dict(kind='bent_tube',options=dict(points_mm=[[0,0,0],[30,0,0],[30,30,0]],inner_diameter_mm=4,wall_mm=2,bend_radius_mm=10)))]))
        s.save(p.id,CheckpointSave(name='Snapshot spaziale',request=request),SimpleNamespace(unified=SimpleNamespace(_source=lambda _:None)))
        raw=build_bundle(p,portable,a,s);b=read_bundle(raw);(OUT/'example.forma.zip').write_bytes(raw)
        target=OrganicArchive(root/'target');t=WorkflowStore(target.root/'checkpoints.sqlite3');db=root/'projects.sqlite3'
        with sqlite3.connect(db) as con:con.execute('CREATE TABLE projects (id TEXT PRIMARY KEY, revision INTEGER, payload TEXT)')
        repo=DemoRepo(db);q=restore_bundle(raw,'Copia recuperata',True,hash_bytes(raw),repo,target,t,scope=database_scope('sqlite:///'+str(db)))['project'];q=repo.load(q.id)
        r=spatial.regenerate(q,dict(poses={'module:b':dict(translation=(0,18,0))}))['project'];assert not is_stale(q) and not is_stale(r) and p.cad_objects==q.cad_objects and p.spatial_cables==q.spatial_cables
        record=t.get(q.id,t.list(q.id)[0]['id']);assert not is_stale(Project.model_validate(record['request']['project'])) and not record['request']['approved']
        reports=[]
        for name,obj in [('restored',q),('moved',r)]:
            (OUT/(name+'-project.json')).write_text(obj.model_dump_json(indent=2))
            for i,ident in enumerate(obj.spatial_dependencies.case_hashes):
                path=OUT/f'{name}-part-{i+1}.step';path.write_bytes(cad.export(obj.cad_objects,[ident],'step',obj));solid=cq.importers.importStep(str(path)).val();assert solid.isValid() and solid.Volume()>0
                stl=path.with_suffix('.stl');stl.write_bytes(cad.export(obj.cad_objects,[ident],'stl',obj));mesh=trimesh.load(stl,force='mesh');assert mesh.is_watertight and abs(mesh.volume-solid.Volume())/solid.Volume()<.01
                reports.append(dict(file=path.name,volume_mm3=solid.Volume(),stl_watertight=bool(mesh.is_watertight),stl_volume_mm3=float(mesh.volume)))
        report=dict(summary=b['summary'],source_and_copy_identical_cad=True,source_and_copy_identical_cables=True,source_id=p.id,copy_id=q.id,fingerprint_changed=p.spatial_dependencies.fingerprint!=q.spatial_dependencies.fingerprint,restored_stale=is_stale(q),moved_stale=is_stale(r),restored_cable_end=q.spatial_cables[0].points[-1],moved_cable_end=r.spatial_cables[0].points[-1],parts=reports,notes='SQLite diretto di prova, non SQLModel. Geometria CAD reale, nessuna prova fisica.')
        (OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':generate()
