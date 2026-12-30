"""Demonstrate abrupt process exit before and after project commit in temporary SQLite files.
Uses the actual backup service/GLB archive and the offline recovery reader. Not the SQLModel repository.
Run from repository root with `PYTHONPATH=backend python examples/restore-recovery-demo/generate.py`.
"""
from pathlib import Path
from hashlib import sha256
import json, os, sqlite3, subprocess, sys, tempfile
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore
from forma.services.project_bundle import read_bundle
from forma.services.restore_journal import ReadOnlyProjects, database_scope, recover_pending

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'examples/project-bundle-demo/example.forma.zip'
CHILD='''
import os,sqlite3,sys
from pathlib import Path
from forma.services.project_bundle import restore_bundle,hash_bytes
from forma.services.organic_assets import OrganicArchive
from forma.services.workflow_store import WorkflowStore
from forma.services.restore_journal import ReadOnlyProjects,database_scope
class Crash(ReadOnlyProjects):
    def create(self,p):
        if sys.argv[4]=='True':
            with sqlite3.connect(self.path) as con:con.execute('INSERT INTO projects VALUES (?,?,?)',(p.id,p.revision,p.model_dump_json()))
        os._exit(77)
raw=Path(sys.argv[1]).read_bytes();db=Path(sys.argv[2]);a=OrganicArchive(Path(sys.argv[3]));s=WorkflowStore(a.root/'_workflow_checkpoints.sqlite3')
restore_bundle(raw,'Demo recupero',True,hash_bytes(raw),Crash(db),a,s,scope=database_scope('sqlite:///'+str(db)))
'''

def generate():
    raw=SOURCE.read_bytes();backup=read_bundle(raw);scenarios=[]
    for committed in (False,True):
        with tempfile.TemporaryDirectory() as temp:
            data=Path(temp);db=data/'projects.sqlite3';archive=OrganicArchive(data/'organic');store=WorkflowStore(archive.root/'_workflow_checkpoints.sqlite3')
            with sqlite3.connect(db) as con:con.execute('CREATE TABLE projects (id TEXT PRIMARY KEY, revision INTEGER, payload TEXT)')
            scope=database_scope('sqlite:///'+str(db));env=os.environ.copy();env['PYTHONPATH']=str(ROOT/'backend')+os.pathsep+env.get('PYTHONPATH','')
            r=subprocess.run([sys.executable,'-c',CHILD,str(SOURCE),str(db),str(archive.root),str(committed)],env=env,capture_output=True,timeout=60)
            assert r.returncode==77,r.stderr.decode()
            with store.db() as con:pid=con.execute('SELECT project_id FROM restore_journal').fetchone()[0]
            before=len(archive.list(pid));checkpoints_before=len(store.list(pid));assert before==len(backup['refs'])
            result=recover_pending(ReadOnlyProjects(db),archive,store,scope);assert result==[{'project_id':pid,'status':'preserved' if committed else 'cleaned'}]
            after=archive.list(pid);matches=sum(sha256(archive.read(pid,ref.id)[1]).hexdigest()==ref.sha256 and archive.read(pid,ref.id)[1]==backup['blobs'][ref.sha256] for ref in after)
            checkpoints_after=len(store.list(pid));assert checkpoints_after==(checkpoints_before if committed else 0)
            assert len(after)==(before if committed else 0) and matches==len(after)
            again=recover_pending(ReadOnlyProjects(db),archive,store,scope);assert not again
            scenarios.append({'exit_code':r.returncode,'project_committed':committed,'recovery':result[0]['status'],'glb_before':before,'glb_after':len(after),'glb_identical':matches,'checkpoints_before':checkpoints_before,'checkpoints_after':checkpoints_after,'second_recovery':again})
    return {'backup_sha256':sha256(raw).hexdigest(),'scenarios':scenarios,'note':'Real abrupt process exit and SQLite files; direct SQLite test repository, not SQLModel. Reused dev.12 example geometry.'}

if __name__=='__main__':
    report=generate();target=Path(__file__).with_name('report.json');target.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
