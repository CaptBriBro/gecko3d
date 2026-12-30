"""Explicit migration of component STEP/PDF dependencies and validated spatial snapshots.
Unbound evidence and other unknown references remain blocked.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import PurePath
from ..core.errors import InvalidInput, NotFound
from ..domain.builder import DatasheetAsset
from ..domain.models import Project
from ..assembly.step import StepGeometry
from .pdf_pages import PDFPageReader
from .portable_project import copy_blockers
from .bundle_spatial import validate_spatial, has_spatial

MAX_LINKS=128
PDF_LIMIT=12_000_000
STEP_LIMIT=StepGeometry.MAX_BYTES

@dataclass
class Dependencies:
    steps: object
    documents: object

def require(ok,message):
    if not ok:raise InvalidInput(message)

def check_project(p,allow=False,allow_spatial=False):
    stripped=p
    if allow:
        stripped=p.model_copy(update={'components':[c.model_copy(update={'step_model':None,'datasheet_ids':[]}) for c in p.components]})
    if allow_spatial and has_spatial(p):
        validate_spatial(p)
        # Inspect the full original snapshot for unknown external references.
        # Only the spatial-specific blocker is waived, not the recursive guard.
    reasons=copy_blockers(stripped)
    if allow_spatial:
        reasons=[r for r in reasons if r!='Dipendenze spaziali persistenti: occorre una migrazione dedicata.']
    from .history import ProjectFingerprint
    from .portable_project import MAX_SNAPSHOT_BYTES
    require(len(ProjectFingerprint.encode(p.model_dump(mode='json')).encode())<=MAX_SNAPSHOT_BYTES,'Progetto troppo grande.')
    require(not reasons,'Backup non supportato: '+' '.join(reasons))

def references(projects,allow_spatial=False):
    steps={};pdfs=set()
    for p in projects:
        check_project(p,True,allow_spatial)
        for c in p.components:
            if c.step_model:
                r=c.step_model
                # one payload may be referenced in several orientations
                variants=steps.setdefault(r.asset_id,{})
                k=(r.rotation,r.width,r.length,r.height,r.solids)
                variants[k]=r
            pdfs.update(c.datasheet_ids)
    require(len(steps)+len(pdfs)<=MAX_LINKS and sum(map(len,steps.values()))<=MAX_LINKS*2,'Troppe dipendenze STEP/PDF.')
    return steps,pdfs

def validate(projects,steps,pdfs,allow_spatial=False):
    srefs,prefs=references(projects,allow_spatial)
    require(set(steps)==set(srefs) and set(pdfs)==prefs,'Dipendenze STEP/PDF mancanti o non richieste.')
    for h,data in steps.items():
        require(len(data)<=STEP_LIMIT and sha256(data).hexdigest()==h,'STEP danneggiato.')
        class Reader:
            def get_asset(self,id):return data
        for ref in srefs[h].values():StepGeometry(Reader()).load(ref)
    for h,(ref,data) in pdfs.items():
        require(ref.sha256==h and ref.size==len(data) and sha256(data).hexdigest()==h and len(data)<=PDF_LIMIT,'PDF danneggiato o metadati discordanti.')
        require(PurePath(ref.filename).name==ref.filename and '/' not in ref.filename and '\\' not in ref.filename and not any(ord(c)<32 or ord(c)==127 for c in ref.filename),'Nome PDF non valido.')
        with PDFPageReader(PDF_LIMIT).open(data) as doc:require(len(doc)==ref.pages,'Conteggio pagine PDF discordante.')

def collect(projects,deps,budget,allow_spatial=False):
    srefs,prefs=references(projects,allow_spatial);steps={};pdfs={}
    if srefs or prefs:require(deps is not None,'Archivi STEP/PDF non disponibili.')
    for h in sorted(srefs):
        data=deps.steps.get_asset(h);budget-=len(data);require(budget>=0,'Backup troppo grande.');steps[h]=data
    for h in sorted(prefs):
        ref,data=deps.documents.get(h);budget-=len(data);require(budget>=0,'Backup troppo grande.');pdfs[h]=(ref,data)
    validate(projects,steps,pdfs,allow_spatial);return steps,pdfs

def install(steps,pdfs,deps):
    if not steps and not pdfs:return
    require(deps is not None,'Archivi STEP/PDF non disponibili per il ripristino.')
    # Verify existing shared content first. Never overwrite or delete global blobs.
    for h,b in steps.items():
        try:existing=deps.steps.get_asset(h)
        except NotFound:continue
        require(existing==b,'STEP locale con impronta discordante.')
    for h,(ref,b) in pdfs.items():
        try:old,existing=deps.documents.get(h)
        except NotFound:continue
        require(existing==b and old.pages==ref.pages and old.size==ref.size,'PDF locale con impronta discordante.')
    for h,b in steps.items():
        deps.steps.put_asset(h,b);require(deps.steps.get_asset(h)==b,'STEP non archiviato correttamente.')
    for h,(ref,b) in pdfs.items():
        deps.documents.repository.put(ref,b);old,actual=deps.documents.get(h)
        require(actual==b and old.pages==ref.pages and old.size==ref.size,'PDF non archiviato correttamente.')
