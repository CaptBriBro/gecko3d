"""Local SQLite checkpoints. No provider calls; approvals are replayed, not trusted.
One revision per explicit save, CAS for concurrent editors. No saved attachments or secrets.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile
import json
from pydantic import Field
from ..core.errors import Conflict, InvalidInput, NotFound
from ..domain.limits import MAX_PROJECT_BYTES
from .history import ProjectFingerprint
from .unified_designer import Strict, digest
from .unified_evidence import EvidenceReceipt, receipt_context
from .unified_workflow import WorkflowRequest, StepId, MAX_STEPS

MAX_RECORD=MAX_PROJECT_BYTES
MAX_RECORDS=32

class CheckpointSave(Strict):
    name:str=Field(min_length=1,max_length=120)
    request:WorkflowRequest
    expected_revision:int|None=Field(default=None,ge=1)
    evidence:EvidenceReceipt|None=None

class CheckpointAction(Strict):
    expected_revision:int=Field(ge=1)
    confirmed:bool=False
    selected:list[StepId]=Field(default_factory=list,max_length=MAX_STEPS)

class WorkflowStore:
    def __init__(self,path):self.path=Path(path)
    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        con=sqlite3.connect(self.path,timeout=10)
        try:
            con.row_factory=sqlite3.Row
            con.execute('CREATE TABLE IF NOT EXISTS checkpoints (project_id TEXT NOT NULL, id TEXT NOT NULL, name TEXT NOT NULL, revision INTEGER NOT NULL, updated TEXT NOT NULL, payload TEXT NOT NULL, sha TEXT NOT NULL, PRIMARY KEY(project_id,id))')
            yield con
            con.commit()
        except BaseException:
            con.rollback();raise
        finally:con.close()
    @staticmethod
    def decode(row):
        if row is None:raise NotFound('Workflow non trovato in questo progetto')
        raw=row['payload']
        if sha256(raw.encode()).hexdigest()!=row['sha']:raise Conflict('Checkpoint danneggiato')
        doc=json.loads(raw);c=WorkflowRequest.model_validate(doc['request']);evidence=EvidenceReceipt.model_validate(doc['evidence']).model_dump(mode='json') if doc['evidence'] is not None else None
        if doc['version']!=1:raise Conflict('Versione checkpoint non supportata')
        if c.project.id!=row['project_id']:raise Conflict('Identità checkpoint discordante')
        if evidence and (evidence['context_hash']!=receipt_context(c) or evidence['plan_hash']!=digest(c.plan.model_dump(mode='json'))):raise Conflict('Manifest evidenze discordante')
        return dict(id=row['id'],name=row['name'],revision=row['revision'],updated=row['updated'],sha256=row['sha'],request=c.model_dump(mode='json'),evidence=evidence,approved_count=len(c.approved),total=len(c.plan.steps))
    def get(self,pid,id):
        with self.db() as con:return self.decode(con.execute('SELECT * FROM checkpoints WHERE project_id=? AND id=?',(pid,id)).fetchone())
    def list(self,pid):
        with self.db() as con:
            return [{k:v for k,v in self.decode(row).items() if k not in ('request','evidence')} for row in con.execute('SELECT * FROM checkpoints WHERE project_id=? ORDER BY updated DESC,id',(pid,))]
    def save(self,pid,value,engine,id=None):
        c=WorkflowRequest.model_validate(value.request.model_dump());name=value.name.strip()
        if not name or any(ord(x)<32 for x in name) or c.project.id!=pid:raise InvalidInput('Nome o progetto checkpoint non valido')
        e=value.evidence
        if e and (e.context_hash!=receipt_context(c) or e.plan_hash!=digest(c.plan.model_dump(mode='json'))):raise Conflict('Manifest evidenze obsoleto; rimuovere o rigenerare')
        raw=ProjectFingerprint.encode({'version':1,'request':c.model_dump(mode='json'),'evidence':e.model_dump(mode='json') if e else None})
        if len(raw.encode())>MAX_RECORD:raise InvalidInput('Checkpoint troppo grande')
        if id is None and value.expected_revision is not None or id is not None and value.expected_revision is None:raise InvalidInput('Revisione attesa non valida')
        if id is not None and self.get(pid,id)['revision']!=value.expected_revision:raise Conflict('Checkpoint modificato: ricaricare')
        # Only replay already approved nodes; a draft can be saved before geometry is feasible.
        if c.approved:engine.checkpoint(c)
        else:engine.unified._source(c)
        sha=sha256(raw.encode()).hexdigest();now=datetime.now(timezone.utc).isoformat()
        with self.db() as con:
            con.execute('BEGIN IMMEDIATE')
            if id is None:
                if con.execute('SELECT count(*) FROM checkpoints WHERE project_id=?',(pid,)).fetchone()[0]>=MAX_RECORDS:raise InvalidInput('Limite checkpoint per progetto raggiunto')
                id=uuid4().hex;con.execute('INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?)',(pid,id,name,1,now,raw,sha))
            else:
                result=con.execute('UPDATE checkpoints SET name=?,revision=revision+1,updated=?,payload=?,sha=? WHERE project_id=? AND id=? AND revision=?',(name,now,raw,sha,pid,id,value.expected_revision))
                if result.rowcount!=1:raise Conflict('Checkpoint modificato: ricaricare')
            return self.decode(con.execute('SELECT * FROM checkpoints WHERE project_id=? AND id=?',(pid,id)).fetchone())
    def checked(self,pid,id,revision):
        r=self.get(pid,id)
        if r['revision']!=revision:raise Conflict('Checkpoint modificato: ricaricare')
        return WorkflowRequest.model_validate(r['request'])
    def resume(self,pid,id,revision,engine):
        c=self.checked(pid,id,revision)
        return engine.review(c)
    def select(self,pid,id,action,engine):
        record=self.get(pid,id)
        if record['revision']!=action.expected_revision:raise Conflict('Checkpoint modificato: ricaricare')
        c=WorkflowRequest.model_validate(record['request'])
        buf=BytesIO(engine.export_selected(c,action.selected,action.confirmed))
        with ZipFile(buf,'a') as z:
            z.writestr('checkpoint.json',ProjectFingerprint.encode({k:v for k,v in record.items() if k!='request'}).encode())
        return buf.getvalue()
    def publish(self,pid,id,action,engine,current):
        # Single asset, direct source only: avoid fabricating intermediate archive lineage.
        c=self.checked(pid,id,action.expected_revision)
        if action.confirmed is not True or len(action.selected)!=1:raise InvalidInput('Confermare un solo nodo mesh')
        step=next((s for s in c.plan.steps if s.id==action.selected[0]),None)
        if step is None or step.asset_from!='root' or step.project_from!='root' or not c.asset_id:raise InvalidInput('Pubblicazione solo per derivati diretti della radice; esportare gli altri nodi')
        if ProjectFingerprint.state(current)!=ProjectFingerprint.state(c.project):raise Conflict('Progetto salvato diverso dallo snapshot: pubblicazione bloccata')
        kit=engine.export_selected(c,action.selected,True)
        with ZipFile(BytesIO(kit)) as z:
            path='steps/'+step.id+'/model.glb'
            if path not in z.namelist():raise InvalidInput('Il nodo non produce una mesh')
            data=z.read(path);m=json.loads(z.read('manifest.json'));rec=next(r for r in m['completed'] if r['id']==step.id);ref=rec['output_asset']
        if sha256(data).hexdigest()!=ref['sha256']:raise Conflict('Impronta derivato discordante')
        # No client supplied ZIP or path. The source must still exist in the archive.
        a=engine.unified.archive
        parent,_=a.read(pid,c.asset_id)
        if parent.sha256!=rec['source_sha256']:raise Conflict('Radice modificata')
        name='Workflow '+id+' / '+step.id+' / r'+str(action.expected_revision)
        # Serialize publication through this checkpoint store, recheck CAS after replay.
        # Other archive routes and the project database do not share this transaction.
        with self.db() as con:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute('SELECT revision FROM checkpoints WHERE project_id=? AND id=?',(pid,id)).fetchone()
            if row is None or row['revision']!=action.expected_revision:raise Conflict('Checkpoint modificato durante il ricalcolo')
            for old in a.list(pid):
                if old.name==name and old.sha256==ref['sha256'] and old.parent_id==parent.id and old.mm_per_unit==parent.mm_per_unit:return {'asset':old,'reused':True,'node':step.id}
            published=a.add(pid,data,name=name,mm_per_unit=parent.mm_per_unit,source='local',stage=ref['stage'],parent_id=parent.id)
            return {'asset':published,'reused':False,'node':step.id}
