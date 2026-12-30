"""Bounded portable project ZIP v1. Project-local GLB IDs are preserved in a new namespace.
No extraction of user paths, no remote access, no imported approval tokens.
"""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED, BadZipFile
import json, math, zlib
from ..core.errors import InvalidInput, Conflict, NotFound
from ..domain.models import Project
from .portable_project import clean_name
from .organic_assets import OrganicArchive, OrganicAsset, inspect_glb, atomic_write, MAX_ASSETS, MAX_BYTES
from .workflow_store import WorkflowStore, MAX_RECORDS, MAX_RECORD
from .unified_workflow import WorkflowRequest
from .history import ProjectFingerprint
from . import bundle_dependencies as D
from . import restore_journal as J
from . import bundle_spatial as S
from ..domain.builder import DatasheetAsset
from ..domain.limits import MAX_PORTABLE_BYTES
from ..domain.models import uid

MAX_TOTAL=128*1024*1024
MAX_ZIP=MAX_TOTAL+1024*1024
MAX_PORTABLE=MAX_PORTABLE_BYTES
MAX_MANIFEST=1024*1024
MAX_ENTRIES=MAX_ASSETS+D.MAX_LINKS+5
SCOPE='project-glb-workflows-guided-measures'
SCOPE_V2='project-glb-workflows-guided-measures-step-pdf'
SCOPE_V3='project-glb-workflows-guided-measures-step-pdf-spatial'

def encode(x):return ProjectFingerprint.encode(x).encode()
def hash_bytes(b):return sha256(b).hexdigest()
def parse(b):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise InvalidInput('Chiave JSON duplicata nel backup.')
            d[k]=v
        return d
    def no_constant(_):raise InvalidInput('Numero non finito nel backup.')
    def finite_float(v):
        n=float(v)
        if not math.isfinite(n):raise InvalidInput('Numero non finito nel backup.')
        return n
    try:return json.loads(b,object_pairs_hook=unique,parse_constant=no_constant,parse_float=finite_float)
    except (ValueError,UnicodeError,RecursionError) as e:raise InvalidInput('JSON del backup non valido.') from e

def require(ok,message):
    if not ok:raise InvalidInput(message)

def validate_portable(raw):
    require(len(raw)<=MAX_PORTABLE,'File delle misure troppo grande.')
    e=parse(raw)
    require(isinstance(e,dict) and set(e)=={'format','version','payload','sha256'} and e['format']=='forma-portable' and type(e['version']) is int and e['version']==1 and isinstance(e['payload'],str),'Formato misure non supportato.')
    require(hash_bytes(e['payload'].encode())==e['sha256'],'Impronta delle misure discordante.')
    p=parse(e['payload'])
    require(isinstance(p,dict) and set(p)=={'project','drafts','created','scope'} and p['scope']=='project-and-guided-drafts' and isinstance(p['drafts'],list) and len(p['drafts'])<=3,'Misure non valide.')
    project=Project.model_validate(p['project']);require(not project.assistant_history,'Cronologia non supportata.')
    kinds=set()
    for r in p['drafts']:
        require(isinstance(r,dict) and set(r)=={'version','projectId','revision','updated','data'} and type(r['version']) is int and r['version']==1 and type(r['revision']) is int and 0<=r['revision']<=2**53-1 and isinstance(r['updated'],str) and len(encode(r))<=16384 and isinstance(r['data'],dict) and r['projectId']==project.id,'Misure di un altro progetto o formato non valido.')
        kind=r['data'].get('kind');require(kind in ('cad','box','electronics-case') and kind not in kinds,'Attività duplicata o non supportata.');kinds.add(kind)
    return project,len(kinds)

def validate_project(project,allow_dependencies=False,allow_spatial=False):
    D.check_project(project,allow_dependencies,allow_spatial)

def validate_checkpoint(record,pid,refs,allow_dependencies=False,allow_spatial=False):
    require(isinstance(record,dict) and set(record)=={'name','request','previous_approved'},'Checkpoint non valido.')
    name=clean_name(record['name']) if isinstance(record['name'],str) else None
    require(name is not None,'Nome checkpoint non valido.')
    c=WorkflowRequest.model_validate(record['request'])
    require(c.project.id==pid and not c.approved and not c.project.assistant_history,'Identità checkpoint o approvazioni non valide.')
    require(type(record['previous_approved']) is int and 0<=record['previous_approved']<=len(c.plan.steps),'Conteggio approvazioni non valido.')
    validate_project(c.project,allow_dependencies,allow_spatial)
    require(c.asset_id is None or c.asset_id in refs,'Sorgente GLB del workflow mancante.')
    # These actions can reference project-specific evidence/spatial definitions: dedicated migration required.
    require(all(s.action.kind not in ('project_patch','organic_enclosure') for s in c.plan.steps),'Workflow con modifica progetto o ricetta ibrida: migrazione non ancora supportata.')
    require(len(encode(record))<=MAX_RECORD,'Checkpoint troppo grande.')
    return name,c

def validate_assets(refs,blobs):
    require(len(refs)<=MAX_ASSETS and len({r.id for r in refs})==len(refs),'Asset duplicati o limite superato.')
    byid={r.id:r for r in refs};seen=set()
    require(set(blobs)=={r.sha256 for r in refs},'Elenco blob GLB incoerente.')
    meta={}
    for r in refs:
        require(not any(ord(c)<32 or ord(c)==127 for c in r.name),'Nome asset non valido.')
        require((r.stage=='original')==(r.parent_id is None),'Gerarchia asset non valida.')
        require(r.parent_id is None or r.parent_id in byid,'Genitore GLB mancante.')
        path=set();cur=r
        while cur.parent_id is not None:
            require(cur.id not in path,'Ciclo nella gerarchia GLB.');path.add(cur.id);require(cur.parent_id in byid,'Genitore GLB mancante.');cur=byid[cur.parent_id]
        b=blobs[r.sha256];require(len(b)==r.size,'Dimensione GLB discordante.')
        if r.sha256 not in seen:
            require(hash_bytes(b)==r.sha256,'Impronta GLB discordante.');meta[r.sha256]=inspect_glb(b);seen.add(r.sha256)
        require(all(getattr(r,k)==v for k,v in meta[r.sha256].items()),'Metadati GLB discordanti.')
    return byid

def build_bundle(project,portable,archive,store,deps=None):
    snapshot,measure_count=validate_portable(portable)
    require(snapshot==project,'Il progetto nel file misure non coincide con lo snapshot richiesto.')
    validate_project(project,deps is not None,True)
    refs=archive.list(project.id);require(len(refs)<=MAX_ASSETS,'Troppi asset.')
    blobs={};total=len(portable)
    for r in refs:
        if r.sha256 not in blobs:
            require(total+r.size<=MAX_TOTAL,'Backup troppo grande (128 MiB non compressi).')
            actual,b=archive.read(project.id,r.id);require(actual==r,'Asset modificato durante il backup.');blobs[r.sha256]=b;total+=len(b)
    byid=validate_assets(refs,blobs)
    records=[];snapshots=[project];summaries=store.list(project.id);require(len(summaries)<=MAX_RECORDS,'Troppi checkpoint.')
    for summary in summaries:
        r=store.get(project.id,summary['id']);require(r['sha256']==summary['sha256'] and r['revision']==summary['revision'],'Checkpoint modificato durante il backup.')
        c=WorkflowRequest.model_validate(r['request']);data=c.model_dump(mode='json');data['approved']=[];data['project']['assistant_history']=[]
        rec={'name':r['name'],'request':data,'previous_approved':len(c.approved)};validate_checkpoint(rec,project.id,byid,deps is not None,True);snapshots.append(c.project);total+=len(encode(rec));require(total<=MAX_TOTAL,'Backup troppo grande (128 MiB non compressi).');records.append(rec)
    # Best-effort consistency check; not a common transaction with concurrent editing.
    require(archive.list(project.id)==refs and store.list(project.id)==summaries,'Asset o workflow cambiati durante il backup. Riprovare.')
    files={'measurements.forma.json':portable,'assets.json':encode([r.model_dump(mode='json') for r in refs]),'workflows.json':encode(records),**{'blobs/'+h+'.glb':b for h,b in blobs.items()}}
    spatial=any(S.has_spatial(p) for p in snapshots)
    steps,pdfs=D.collect(snapshots,deps,MAX_TOTAL-sum(map(len,files.values())),spatial) if deps is not None else ({},{})
    version=3 if spatial else 2 if steps or pdfs else 1
    if version>=2:
        files['documents.json']=encode([ref.model_dump(mode='json') for ref,_ in pdfs.values()])
        files.update({'steps/'+h+'.step':b for h,b in steps.items()})
        files.update({'pdfs/'+h+'.pdf':b for h,(_,b) in pdfs.items()})
    require(sum(map(len,files.values()))<=MAX_TOTAL,'Backup troppo grande (128 MiB non compressi).')
    manifest={'format':'forma-project-bundle','version':version,'scope':SCOPE_V3 if version==3 else SCOPE_V2 if version==2 else SCOPE,'files':{n:{'size':len(b),'sha256':hash_bytes(b)} for n,b in files.items()}}
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=3) as z:
        z.writestr('manifest.json',encode(manifest))
        for n,b in sorted(files.items()):z.writestr(n,b)
    result=out.getvalue();require(len(result)<=MAX_ZIP,'Archivio troppo grande.');return result

def read_bundle(raw):
    require(len(raw)<=MAX_ZIP,'Archivio troppo grande.')
    try:
        with ZipFile(BytesIO(raw)) as z:
            entries=z.infolist();names=[i.filename for i in entries]
            require(len(entries)<=MAX_ENTRIES and len(names)==len(set(names)) and 'manifest.json' in names,'Elenco ZIP non valido o duplicato.')
            require(all(not i.is_dir() and not i.flag_bits&1 and i.compress_type in (ZIP_DEFLATED,ZIP_STORED) and ((i.external_attr>>16)&0o170000) in (0,0o100000) for i in entries),'Tipo di voce ZIP non supportato.')
            require(sum(i.file_size for i in entries)<=MAX_TOTAL+MAX_MANIFEST and z.getinfo('manifest.json').file_size<=MAX_MANIFEST,'Limite decompressione superato.')
            m=parse(z.read('manifest.json'));require(isinstance(m,dict) and set(m)=={'format','version','scope','files'} and m['format']=='forma-project-bundle' and type(m['version']) is int and (m['version'],m['scope']) in ((1,SCOPE),(2,SCOPE_V2),(3,SCOPE_V3)) and isinstance(m['files'],dict),'Formato archivio non supportato.')
            files=m['files'];version=m['version'];required={'measurements.forma.json','assets.json','workflows.json'}
            if version>=2:required.add('documents.json')
            require(required<=set(files) and set(names)==set(files)|{'manifest.json'},'Manifest ZIP incoerente.')
            import re
            data={}
            for n,desc in files.items():
                require(n in required or re.fullmatch(r'blobs/[0-9a-f]{64}\.glb',n) is not None or (version>=2 and re.fullmatch(r'(steps/[0-9a-f]{64}\.step|pdfs/[0-9a-f]{64}\.pdf)',n) is not None),'Percorso ZIP non consentito.')
                limit=D.STEP_LIMIT if n.startswith('steps/') else D.PDF_LIMIT if n.startswith('pdfs/') else MAX_MANIFEST if n=='documents.json' else MAX_BYTES if n.startswith('blobs/') else MAX_PORTABLE if n=='measurements.forma.json' else MAX_MANIFEST if n=='assets.json' else MAX_RECORD*MAX_RECORDS
                i=z.getinfo(n);require(isinstance(desc,dict) and set(desc)=={'size','sha256'} and type(desc['size']) is int and desc['size']==i.file_size and i.file_size<=limit,'Dimensione dichiarata non valida.')
                b=z.read(i);require(len(b)==i.file_size and hash_bytes(b)==desc['sha256'],'Impronta di un file discordante.');data[n]=b
            require(sum(map(len,data.values()))<=MAX_TOTAL,'Limite decompressione superato.')
    except (BadZipFile,RuntimeError,EOFError,NotImplementedError,OSError,zlib.error) as e:raise InvalidInput('Archivio ZIP non leggibile o danneggiato.') from e
    project,measures=validate_portable(data['measurements.forma.json']);validate_project(project,version>=2,version==3)
    a=parse(data['assets.json']);require(isinstance(a,list) and len(a)<=MAX_ASSETS,'Elenco asset non valido.')
    refs=[OrganicAsset.model_validate(r) for r in a];blobs={n[6:-4]:b for n,b in data.items() if n.startswith('blobs/')};byid=validate_assets(refs,blobs)
    records=parse(data['workflows.json']);require(isinstance(records,list) and len(records)<=MAX_RECORDS,'Elenco workflow non valido.')
    checkpoints=[validate_checkpoint(r,project.id,byid,version>=2,version==3) for r in records]
    steps={};pdfs={}
    if version>=2:
        steps={n[6:-5]:b for n,b in data.items() if n.startswith('steps/')}
        docs=parse(data['documents.json']);require(isinstance(docs,list) and len(docs)<=D.MAX_LINKS,'Elenco PDF non valido.')
        refs_pdf=[DatasheetAsset.model_validate(r) for r in docs]
        require(len({r.sha256 for r in refs_pdf})==len(refs_pdf),'PDF duplicati.')
        rawpdf={n[5:-4]:b for n,b in data.items() if n.startswith('pdfs/')}
        require(set(rawpdf)=={r.sha256 for r in refs_pdf},'Blob PDF incoerenti.')
        pdfs={r.sha256:(r,rawpdf[r.sha256]) for r in refs_pdf}
        D.validate([project,*[c.project for _,c in checkpoints]],steps,pdfs,version==3)

    return {'project':project,'portable':data['measurements.forma.json'].decode(),'refs':refs,'blobs':blobs,'checkpoints':checkpoints,'steps':steps,'pdfs':pdfs,'summary':{'name':project.name,'assets':len(refs),'unique_blobs':len(blobs),'step_files':len(steps),'pdf_files':len(pdfs),'spatial_plans':sum(S.has_spatial(p) for p in [project,*[c.project for _,c in checkpoints]]),'workflows':len(records),'measurements':measures,'approvals_to_recheck':sum(r['previous_approved'] for r in records),'sha256':hash_bytes(raw)}}

def restore_bundle(raw,name,confirmed,expected_sha,projects,archive,store,deps=None,scope=None):
    require(confirmed is True,'Confermare il ripristino come nuova copia.')
    b=read_bundle(raw);require(b['summary']['sha256']==expected_sha,'Il file è cambiato dopo il controllo.')
    p=S.rebind(b['project'],uid(),clean_name(name));pid=p.id
    with J.restore_lock(archive):
        folder=archive._project(pid);require(not J.present(folder),'Identità archivio già presente.')
        try:projects.get(pid)
        except NotFound:pass
        else:raise Conflict('Identità progetto già presente.')
        token=uuid4().hex;ids=[uuid4().hex for _ in b['checkpoints']];staged=J.stage_path(archive,token)
        record=J.begin(store,pid,token,ids,scope)
        try:
            D.install(b['steps'],b['pdfs'],deps)
            staged.mkdir(mode=0o700)
            atomic_write(staged/J.MARKER,token.encode())
            for h,data in b['blobs'].items():atomic_write(staged/'blobs'/(h+'.glb'),data)
            for ref in b['refs']:atomic_write(staged/'entries'/(ref.id+'.json'),ref.model_dump_json(indent=2).encode())
            require(not J.present(folder),'Identità archivio già presente.')
            staged.rename(folder)
            with store.db() as con:
                con.execute('BEGIN IMMEDIATE');require(not con.execute('SELECT 1 FROM checkpoints WHERE project_id=?',(pid,)).fetchone(),'Identità checkpoint già presente.')
                for id,(title,c) in zip(ids,b['checkpoints']):
                    snapshot=S.rebind(c.project,pid,p.name)
                    request=WorkflowRequest.model_validate({**c.model_dump(mode='json'),'project':snapshot.model_dump(mode='json'),'approved':[]})
                    payload=ProjectFingerprint.encode({'version':1,'request':request.model_dump(mode='json'),'evidence':None})
                    con.execute('INSERT INTO checkpoints VALUES (?,?,?,?,?,?,?)',(pid,id,title,1,datetime.now(timezone.utc).isoformat(),payload,hash_bytes(payload.encode())))
            result=projects.create(p)
        except BaseException:
            # Keep the original error; journal remains if recovery is uncertain.
            try:J.recover_one(projects,archive,store,pid,record,scope)
            except Exception:pass
            raise
        # Publication succeeded. A failed cleanup leaves a recoverable journal, not a failed restore.
        try:J.recover_one(projects,archive,store,pid,record,scope)
        except Exception:pass
        return {'project':result,'summary':b['summary'],'portable':b['portable']}
