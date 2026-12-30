import json, os, sqlite3, subprocess, sys
from pathlib import Path
from uuid import uuid4
import pytest
from forma.core.errors import Conflict, NotFound
from forma.services import restore_journal as J
from forma.services.organic_assets import OrganicArchive, atomic_write
from forma.services.workflow_store import WorkflowStore
from forma.services.project_bundle import restore_bundle, hash_bytes
from forma.services.catalog import ComponentCatalog
from test_project_bundle import Repo

@pytest.fixture
def setup(tmp_path):
    a=OrganicArchive(tmp_path/'organic');s=WorkflowStore(a.root/'_workflow_checkpoints.sqlite3');p=ComponentCatalog().demo();return a,s,Repo(p),p

def pending(a,s,*,scope=None,published=True):
    pid=str(uuid4());token=uuid4().hex;ids=[uuid4().hex]
    with J.restore_lock(a):
        r=J.begin(s,pid,token,ids,scope);stage=J.stage_path(a,token);stage.mkdir();atomic_write(stage/J.MARKER,token.encode());atomic_write(stage/'blobs'/'example.glb',b'test')
        if published:stage.rename(a._project(pid))
        with s.db() as c:c.execute('INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?)',(pid,ids[0],'Test',1,'now','test','hash'))
    return pid,r

def count(s,pid):
    with s.db() as c:return c.execute('SELECT count(*) FROM checkpoints WHERE project_id=?',(pid,)).fetchone()[0]

@pytest.mark.parametrize('published',[False,True])
def test_interrupted_restore_cleanup(setup,published):
    a,s,repo,p=setup;pid,r=pending(a,s,published=published)
    original=a._project(p.id);original.mkdir();(original/'keep').write_text('keep')
    assert J.recover_pending(repo,a,s)==[{'project_id':pid,'status':'cleaned'}]
    assert not a._project(pid).exists() and not J.stage_path(a,r['token']).exists() and count(s,pid)==0
    assert (original/'keep').read_text()=='keep' and J.recover_pending(repo,a,s)==[]

def test_committed_project_preserved(setup):
    a,s,repo,p=setup;pid,r=pending(a,s);repo.create(p.model_copy(update={'id':pid}))
    assert J.recover_pending(repo,a,s)[0]['status']=='preserved'
    assert count(s,pid)==1 and (a._project(pid)/'blobs/example.glb').read_bytes()==b'test'
    assert not (a._project(pid)/J.MARKER).exists() and J.recover_pending(repo,a,s)==[]

def test_database_unreachable_and_scope_mismatch(setup):
    a,s,repo,p=setup;pid,r=pending(a,s,scope='db-a')
    assert J.recover_pending(repo,a,s,'db-b')[0]['status']=='pending'
    class Unavailable:
        def get(self,id):raise OSError('database unavailable')
    assert J.recover_pending(Unavailable(),a,s,'db-a')[0]['status']=='pending'
    assert a._project(pid).exists() and count(s,pid)==1
    assert J.recover_pending(repo,a,s,'db-a')[0]['status']=='cleaned'

def test_wrong_owner_and_foreign_row_preserved(setup):
    a,s,repo,p=setup;pid,r=pending(a,s);marker=a._project(pid)/J.MARKER;marker.write_text('different')
    assert J.recover_pending(repo,a,s)[0]['status']=='pending' and count(s,pid)==1
    marker.write_text(r['token']);foreign=uuid4().hex
    with s.db() as c:c.execute('INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?)',(pid,foreign,'other',1,'now','x','x'))
    assert J.recover_pending(repo,a,s)[0]['status']=='pending' and count(s,pid)==2 and a._project(pid).exists()

def test_concurrent_recovery_blocked(setup):
    a,s,repo,p=setup
    with J.restore_lock(a):
        with pytest.raises(Conflict):J.recover_pending(repo,a,s)

def test_corrupt_record_fails_closed(setup):
    a,s,repo,p=setup;pid,r=pending(a,s)
    with s.db() as c:c.execute('UPDATE restore_journal SET payload=? WHERE project_id=?',(json.dumps({**r,'token':'../escape'}),pid))
    assert J.recover_pending(repo,a,s)[0]['status']=='pending' and a._project(pid).exists() and count(s,pid)==1

@pytest.mark.parametrize('commit',[False,True])
def test_real_process_exit_and_offline_recovery(tmp_path,monkeypatch,capfd,commit):
    root=Path(__file__).resolve().parents[2];data=tmp_path/'data';data.mkdir();db=data/'projects.sqlite3';url='sqlite:///'+str(db)
    with sqlite3.connect(db) as con:con.execute('CREATE TABLE projects (id TEXT PRIMARY KEY, revision INTEGER, payload TEXT)')
    a=OrganicArchive(data/'organic');s=WorkflowStore(a.root/'_workflow_checkpoints.sqlite3')
    raw=root/'examples/project-bundle-demo/example.forma.zip'
    code="""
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
restore_bundle(raw,'Interrupted',True,hash_bytes(raw),Crash(db),a,s,scope=database_scope('sqlite:///'+str(db)))
"""
    env=os.environ.copy();env['PYTHONPATH']=str(root/'backend')+os.pathsep+env.get('PYTHONPATH','')
    r=subprocess.run([sys.executable,'-c',code,str(raw),str(db),str(a.root),str(commit)],env=env,capture_output=True,timeout=60)
    assert r.returncode==77,r.stderr.decode()
    with s.db() as c:pid=c.execute('SELECT project_id FROM restore_journal').fetchone()[0]
    assert a._project(pid).is_dir() and count(s,pid)==1
    monkeypatch.setenv('FORMA_DATA',str(data));monkeypatch.setenv('FORMA_DATABASE_URL',url)
    assert J.main()==0
    rows=json.loads(capfd.readouterr().out)
    assert rows==[{'project_id':pid,'status':'preserved' if commit else 'cleaned'}]
    assert a._project(pid).exists()==commit and count(s,pid)==int(commit)
    with sqlite3.connect(db) as con:assert con.execute('SELECT count(*) FROM projects').fetchone()[0]==int(commit)
    assert J.main()==0 and json.loads(capfd.readouterr().out)==[]

def test_missing_or_replaced_database_is_not_created(setup,tmp_path,monkeypatch,capfd):
    a,s,repo,p=setup;db=tmp_path/'projects.sqlite3';url='sqlite:///'+str(db)
    monkeypatch.setenv('FORMA_DATA',str(tmp_path));monkeypatch.setenv('FORMA_DATABASE_URL',url)
    assert J.main()==1 and not db.exists()
    with sqlite3.connect(db) as c:c.execute('CREATE TABLE projects (id TEXT PRIMARY KEY)')
    scope=J.database_scope(url);pid,r=pending(a,s,scope=scope)
    db.rename(tmp_path/'old.sqlite3')
    with sqlite3.connect(db) as c:c.execute('CREATE TABLE projects (id TEXT PRIMARY KEY)')
    assert J.main()==1 and a._project(pid).exists() and count(s,pid)==1
    assert 'Database diverso' in capfd.readouterr().out
