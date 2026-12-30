"""Local restore journal. Recovery is conservative: never delete shared blobs or a live project.
The OS lock is released on process exit; keep the lock file itself permanently.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json, os, re, shutil, sqlite3, sys
from ..core.errors import Conflict, NotFound
from .organic_assets import atomic_write

HEX = re.compile(r'[0-9a-f]{32}')
PID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')
MARKER = '.forma-restore-owner'

@contextmanager
def restore_lock(archive):
    archive.root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(archive.root/'_restore.lock', 'a+b') as f:
        f.seek(0, 2)
        if f.tell() == 0:
            f.write(b'0'); f.flush()
        f.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise Conflict('Un altro ripristino o recupero è in corso.') from e
        try:
            yield
        finally:
            f.seek(0)
            if os.name == 'nt':
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

def database_path(url):
    # Restrict automatic local recovery to plain, persistent SQLite URLs.
    if not isinstance(url,str) or not url.startswith('sqlite:///'):
        return None
    path=url[len('sqlite:///'):]
    if not path or path==':memory:' or '?' in path or '#' in path or path.startswith('file:'):
        return None
    return Path(path).resolve()

def database_scope(url):
    path=database_path(url)
    if path is not None:
        st=path.stat()  # do not bind a journal to a missing database
        return f'{path}|{st.st_dev}|{st.st_ino}'
    return url

def scope_hash(scope):
    return sha256(scope.encode()).hexdigest() if scope is not None else None

def table(con):
    con.execute('CREATE TABLE IF NOT EXISTS restore_journal (project_id TEXT PRIMARY KEY, payload TEXT NOT NULL)')

def begin(store, pid, token, ids, scope):
    record = dict(version=1, token=token, ids=ids, scope=scope_hash(scope))
    with store.db() as con:
        table(con)
        con.execute('BEGIN IMMEDIATE')
        if con.execute('SELECT 1 FROM checkpoints WHERE project_id=?',(pid,)).fetchone():
            raise Conflict('Identità checkpoint già presente.')
        con.execute('INSERT INTO restore_journal VALUES (?,?)',(pid,json.dumps(record)))
    return record

def finish(store, pid):
    with store.db() as con:
        table(con)
        con.execute('DELETE FROM restore_journal WHERE project_id=?',(pid,))

def stage_path(archive, token):
    return archive.root/('.restore-'+token)

def own(folder, token):
    marker=folder/MARKER
    return not folder.is_symlink() and marker.is_file() and not marker.is_symlink() and marker.read_bytes()==token.encode()

def present(path):
    return path.exists() or path.is_symlink()

def recover_one(projects, archive, store, pid, record, scope):
    # Never accept arbitrary paths from the journal, even if a local record is corrupt.
    if not isinstance(record,dict) or set(record)!={'version','token','ids','scope'} or record['version']!=1 or not isinstance(pid,str) or not PID.fullmatch(pid) or not isinstance(record['token'],str) or not HEX.fullmatch(record['token']) or not isinstance(record['ids'],list) or len(record['ids'])>32 or any(not isinstance(i,str) or not HEX.fullmatch(i) for i in record['ids']) or len(set(record['ids']))!=len(record['ids']):
        raise Conflict('Registro ripristino non valido; nessuna cancellazione.')
    if record['scope']!=scope_hash(scope):
        raise Conflict('Database diverso da quello del ripristino; nessuna cancellazione.')
    token=record['token']; staged=stage_path(archive,token); folder=archive._project(pid)
    try:
        projects.get(pid)
    except NotFound:
        pass
    else:
        # Commit may have succeeded before an exception or process termination.
        if not folder.is_dir() or folder.is_symlink() or present(staged):
            raise Conflict('Progetto esistente con archivio inatteso; verifica manuale.')
        if own(folder,token): (folder/MARKER).unlink()
        finish(store,pid)
        return 'preserved'
    # Only delete namespaces that this exact operation demonstrably owns.
    for path in (staged,folder):
        if present(path) and not own(path,token):
            raise Conflict('Proprietà archivio non verificabile; nessuna cancellazione.')
    with store.db() as con:
        con.execute('BEGIN IMMEDIATE')
        actual={r[0] for r in con.execute('SELECT id FROM checkpoints WHERE project_id=?',(pid,))}
        if not actual.issubset(record['ids']):
            raise Conflict('Checkpoint estranei al ripristino; nessuna cancellazione.')
        for path in (staged,folder):
            if present(path): shutil.rmtree(path)
        for row in record['ids']:
            con.execute('DELETE FROM checkpoints WHERE project_id=? AND id=?',(pid,row))
        con.execute('DELETE FROM restore_journal WHERE project_id=?',(pid,))
    return 'cleaned'

def recover_pending(projects,archive,store,scope=None):
    results=[]
    with restore_lock(archive):
        with store.db() as con:
            table(con)
            rows=con.execute('SELECT project_id,payload FROM restore_journal ORDER BY project_id').fetchall()
        for row in rows:
            pid=row['project_id']
            try:
                status=recover_one(projects,archive,store,pid,json.loads(row['payload']),scope)
            except Exception as e:
                results.append(dict(project_id=pid,status='pending',reason=str(e)))
            else:
                results.append(dict(project_id=pid,status=status))
    return results

class ReadOnlyProjects:
    """Check existence using the existing projects table; never create a database."""
    def __init__(self,path):
        self.path=path
        if not path.is_file():raise Conflict('Database progetti assente: recupero annullato.')
        with self.connect() as con:con.execute('SELECT id FROM projects LIMIT 1').fetchone()
    @contextmanager
    def connect(self):
        con=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=10)
        try:yield con
        finally:con.close()
    def get(self,pid):
        with self.connect() as con:
            if con.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone() is None:raise NotFound('Progetto non trovato.')
        return True

class ExistingCheckpointStore:
    def __init__(self,path):self.path=path
    @contextmanager
    def db(self):
        con=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=10)
        try:
            con.row_factory=sqlite3.Row
            yield con
            con.commit()
        except BaseException:
            con.rollback();raise
        finally:con.close()

def main():
    from ..core.config import Settings
    from .organic_assets import OrganicArchive
    try:
        settings=Settings.load();archive=OrganicArchive(settings.organic_data)
        path=database_path(settings.database_url)
        if path is None:raise Conflict('Recupero CLI disponibile soltanto per SQLite locale persistente.')
        projects=ReadOnlyProjects(path);scope=database_scope(settings.database_url)
        checkpoint_path=(archive.root/'_workflow_checkpoints.sqlite3').resolve()
        rows=recover_pending(projects,archive,ExistingCheckpointStore(checkpoint_path),scope) if checkpoint_path.is_file() else []
        print(json.dumps(rows,ensure_ascii=False,indent=2))
        return 1 if any(r['status']=='pending' for r in rows) else 0
    except (OSError, sqlite3.Error, Conflict) as e:
        print(f'Recupero non eseguito: {e}',file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
