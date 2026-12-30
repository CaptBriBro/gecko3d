"""Bounded, replayable DAG of local design actions. Reviews are side-effect free.
No database writes, asset publication or remote geometry actions. A confirmed export
contains the reviewed snapshots and intermediate artifacts; import is explicit.
"""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from typing import Annotated
from pydantic import Field, model_validator, model_serializer
from ..core.errors import Conflict, InvalidInput
from ..domain.assistant import PreviewRequest
from ..domain.assistant import AssistantContext
from .history import ProjectFingerprint
from .organic_assets import OrganicAsset, inspect_glb
from .unified_designer import (Strict, Action, UnifiedContext, UnifiedDraft, UnifiedDesigner,
    BindRequest, ReviewRequest, ExecuteRequest, ASSET_ACTIONS, MESH_ACTIONS, digest, SYSTEM)

ROOT='root'
ASSET_OUTPUTS=set(MESH_ACTIONS)|{'organic_enclosure'}
MAX_STEPS=8
MAX_BYTES=128*1024*1024
StepId=Annotated[str,Field(pattern=r'^[a-z][a-z0-9_-]{0,31}$')]
Hash=Annotated[str,Field(pattern=r'^[0-9a-f]{64}$')]

class SurfaceSource(Strict):
    sha256:Hash
    mm_per_unit:float=Field(gt=0,le=1000000)

class WorkflowStep(Strict):
    id:StepId
    title:str=Field(min_length=1,max_length=200)
    project_from:StepId=ROOT
    asset_from:StepId|None=None
    after:list[StepId]=Field(default_factory=list,max_length=MAX_STEPS)
    action:Action
    surface_source:SurfaceSource|None=None
    surface_required:bool=False

    @model_serializer(mode="wrap")
    def serialize(self,handler):
        # Preserve canonical hashes of pre-dev.7 plans without a binding.
        data=handler(self)
        if self.surface_source is None:data.pop("surface_source",None)
        if not self.surface_required:data.pop("surface_required",None)
        return data

class WorkflowPlan(Strict):
    message:str=Field(min_length=1,max_length=5000)
    questions:list[str]=Field(default_factory=list,max_length=20)
    warnings:list[str]=Field(default_factory=list,max_length=20)
    steps:list[WorkflowStep]=Field(default_factory=list,max_length=MAX_STEPS)
    @model_validator(mode='after')
    def graph(self):
        if bool(self.steps)==bool(self.questions):raise ValueError('Fornire un piano oppure domande, non entrambi')
        if any(len(x)>2000 for x in self.questions+self.warnings):raise ValueError('Messaggio troppo lungo')
        prior={}
        for s in self.steps:
            if s.id==ROOT or s.id in prior:raise ValueError('ID nodo duplicato o riservato')
            if s.project_from!=ROOT and prior.get(s.project_from)!='project_patch':raise ValueError('Dipendenza progetto non valida: '+s.id)
            if s.action.kind in ASSET_ACTIONS:
                if s.asset_from is None or (s.asset_from!=ROOT and prior.get(s.asset_from) not in ASSET_OUTPUTS):raise ValueError('Dipendenza asset non valida: '+s.id)
            elif s.asset_from is not None:raise ValueError('Azione senza ingresso asset: '+s.id)
            if len(set(s.after))!=len(s.after) or any(x not in prior for x in s.after):raise ValueError('Dipendenza after non precedente: '+s.id)
            if (s.surface_source is not None or s.surface_required) and s.action.kind not in ("surface_grid","surface_opening"):raise ValueError("Riferimento superficie ammesso solo per griglia o apertura")
            # Validate nested project drafts, including missing questions/operations.
            UnifiedDraft(message=s.title,action=s.action)
            prior[s.id]=s.action.kind
        return self

class WorkflowRequest(UnifiedContext):
    plan:WorkflowPlan
    approved:list[Hash]=Field(default_factory=list,max_length=MAX_STEPS)

class WorkflowPreview(WorkflowRequest):
    review_hash:Hash

class WorkflowSourcePreview(WorkflowRequest):
    target_id:StepId

class WorkflowExport(WorkflowRequest):
    confirmed:bool=False

class WorkflowGenerate(UnifiedContext):
    profile_id:str=Field(min_length=1,max_length=200)
    transfer_hash:Hash
    consent:bool=False

WORKFLOW_SYSTEM='''You are Forma Unified Workflow Planner. Return ONLY the WorkflowPlan JSON schema supplied. At most eight ordered nodes; each has a unique lowercase id, project_from root or a previous project_patch id; mesh-dependent actions have asset_from root or a previous mesh-producing id, all other actions omit it. after is an optional list of earlier node ids for review gates; it does not pass geometry or reports as parameters. A derived mesh is tied to the exact project state that produced it; do not combine it with a different project snapshot. Branches are allowed, never infer missing dimensions or pin data. Omit surface_source and surface_required; only the local surface picker can supply a source binding. The user must review each node and export explicitly; no dynamic code, file upload, network action or Tripo invocation. If missing facts, return steps:[] and questions. The following single-action rules apply separately to each node (the overall response is WorkflowPlan, not UnifiedDraft):\n'''+SYSTEM

class _VirtualArchive:
    def __init__(self,project_id,root_ref,root_data):
        self.project_id=project_id;self.items={}
        if root_ref:self.items[root_ref.id]=(root_ref,root_data)
    def read(self,project_id,asset_id):
        if project_id!=self.project_id or asset_id not in self.items:raise InvalidInput('Asset virtuale non disponibile')
        return self.items[asset_id]
    def add_virtual(self,plan_hash,step,parent,data):
        content_hash=sha256(data).hexdigest();id=digest({'plan':plan_hash,'step':step.id,'asset':content_hash})[:32]
        if id in self.items:raise Conflict('Identità derivato duplicata')
        ref=OrganicAsset(id=id,sha256=content_hash,name='Workflow '+step.id,size=len(data),source='local',stage='segment' if step.action.kind=='segment' else 'processed',parent_id=parent.id,mm_per_unit=parent.mm_per_unit,**inspect_glb(data))
        self.items[id]=(ref,data);return ref

class UnifiedWorkflow:
    def __init__(self,unified:UnifiedDesigner):self.unified=unified

    def prepare(self,c):
        ref,_=self.unified._source(c)
        old=self.unified.assistant.prepare(AssistantContext(project=c.project,instruction=c.instruction))
        context=old.user.rsplit('\nJSON SCHEMA:\n',1)[0]
        user=ProjectFingerprint.encode({'context':context,'selected_asset':ref.model_dump(mode='json') if ref else None,'schema':WorkflowPlan.model_json_schema()})
        if len(user)>450000:raise InvalidInput('Contesto workflow troppo lungo')
        return {'system':WORKFLOW_SYSTEM,'user':user,'transfer_hash':digest({'system':WORKFLOW_SYSTEM,'user':user}),'asset':ref,'note':'Solo testo e metadati, nessun file inviato. Approvare il contesto e il provider prima della generazione.'}

    def generate(self,c):
        if c.consent is not True:raise InvalidInput('Conferma esplicitamente l’invio')
        p=self.prepare(c)
        if c.transfer_hash!=p['transfer_hash']:raise Conflict('Contesto da inviare cambiato')
        provider=self.unified.providers.resolve(c.profile_id,False);fn=getattr(provider,'generate_structured',None)
        if not callable(fn):raise InvalidInput('Provider senza supporto strutturato')
        raw=fn(p['system'],p['user'],[],WorkflowPlan)
        return WorkflowPlan.model_validate(raw.model_dump() if hasattr(raw,'model_dump') else raw)

    def _run(self,c,*,export=False,preview_hash=None,selected=None,checkpoint=False,source_target=None):
        # Revalidate even Python callers using model_copy(update=...).
        c=WorkflowRequest.model_validate(c.model_dump(include=set(WorkflowRequest.model_fields)))
        if not c.plan.steps:raise InvalidInput('Risolvere le domande del piano')
        if len(c.approved)>len(c.plan.steps):raise InvalidInput('Troppe approvazioni')
        if export and selected is None and len(c.approved)!=len(c.plan.steps):raise InvalidInput('Approvare tutti i nodi prima di esportare')
        if preview_hash is not None and len(c.approved)==len(c.plan.steps):raise InvalidInput('Nessun nodo da visualizzare')
        if selected is not None and (not selected or len(set(selected))!=len(selected) or not set(selected)<= {s.id for s in c.plan.steps[:len(c.approved)]}):raise InvalidInput('Selezionare solo nodi approvati, senza duplicati')
        source_id=None
        if source_target is not None:
            target=next((s for s in c.plan.steps if s.id==source_target),None)
            if target is None or target.action.kind not in ('surface_grid','surface_opening') or target.asset_from in (None,ROOT):raise InvalidInput('Scegli una griglia o apertura su un risultato intermedio')
            source_id=target.asset_from
            if source_id not in {s.id for s in c.plan.steps[:len(c.approved)]}:raise InvalidInput('Controlla e approva prima il modello di partenza della griglia')
        root_ref,root_data=self.unified._source(c)
        plan_hash=digest({'version':1,'context':self.unified._context_hash(c,root_ref),'plan':c.plan.model_dump(mode='json')})
        if root_ref is None and any(s.asset_from==ROOT for s in c.plan.steps):raise InvalidInput('Selezionare asset radice')
        virtual=_VirtualArchive(c.project.id,root_ref,root_data)
        engine=UnifiedDesigner(self.unified.assistant,self.unified.providers,virtual)
        projects={ROOT:c.project};assets={ROOT:root_ref};asset_project={};records=[];files={};total=len(root_data or b'')
        def put(name,data):
            nonlocal total
            total+=len(data)
            if total>MAX_BYTES:raise InvalidInput('Budget artefatti workflow superato (128 MiB)')
            if export and (selected is None or not name.startswith('steps/') or name.split('/')[1] in selected or name.endswith('/review.json')):files[name]=data
        def json_bytes(obj):return ProjectFingerprint.encode(obj).encode('utf-8')
        if export:
            put('inputs/project.json',json_bytes(c.project.model_dump(mode='json')))
            put('inputs/context.json',json_bytes({'instruction':c.instruction,'asset_id':c.asset_id}))
            if root_ref:
                # Root bytes already count toward budget; keep original immutable bytes.
                files['inputs/source.glb']=root_data
                put('inputs/asset.json',json_bytes(root_ref.model_dump(mode='json')))
        steps=c.plan.steps[:len(c.approved)] if checkpoint or selected is not None else c.plan.steps
        for index,s in enumerate(steps):
            project=projects[s.project_from];ref=assets[s.asset_from] if s.asset_from else None
            state=ProjectFingerprint.state(project)
            if s.asset_from not in (None,ROOT) and asset_project[s.asset_from]!=state:raise Conflict('Asset derivato da un altro stato del progetto: '+s.id)
            if s.surface_required and s.surface_source is None:raise InvalidInput('Seleziona la superficie per '+s.id+' prima di calcolare la lavorazione')
            if s.surface_source is not None and (ref is None or ref.sha256!=s.surface_source.sha256 or ref.mm_per_unit!=s.surface_source.mm_per_unit):raise Conflict('La superficie di '+s.id+' appartiene a un modello cambiato: selezionala di nuovo')
            ctx=UnifiedContext(project=project,instruction=c.instruction+'\nNodo: '+s.id if len(c.instruction)<=4950 else c.instruction,asset_id=ref.id if ref else None)
            draft=UnifiedDraft(message=s.title,action=s.action)
            proposal=engine.bind(BindRequest(**ctx.model_dump(),draft=draft))
            rq=ReviewRequest(**ctx.model_dump(),proposal=proposal)
            result,artifact,_,_=engine._evaluate(rq)
            record={'id':s.id,'title':s.title,'project_from':s.project_from,'asset_from':s.asset_from,'after':s.after,'project_state':state,'source_sha256':ref.sha256 if ref else None,'review':result}
            # Every token binds all previous approvals, even independent branches.
            token=digest({'plan':plan_hash,'index':index,'prior':c.approved[:index],'node':record})
            record['approval_hash']=token
            if index==len(c.approved):
                if result['output']=='asset' and total+len(artifact)>MAX_BYTES:raise InvalidInput('Budget artefatti workflow superato (128 MiB)')
                if preview_hash is not None:
                    if token!=preview_hash:raise Conflict('Revisione del nodo obsoleta')
                    if result['blockers'] or result['output']!='asset':raise InvalidInput('Anteprima mesh non disponibile')
                    return artifact
                return {'plan_hash':plan_hash,'approved_count':index,'total':len(c.plan.steps),'complete':False,'completed':records,'next':record,'note':'Revisione in memoria. Approvare questo nodo solo dopo aver esaminato il rapporto.'}
            if token!=c.approved[index]:raise Conflict('Approvazione obsoleta al nodo '+s.id)
            if result['blockers']:raise InvalidInput('Nodo bloccato: '+s.id)
            prefix='steps/'+s.id+'/'
            if result['output']=='asset':
                child=virtual.add_virtual(plan_hash,s,ref,artifact);assets[s.id]=child;asset_project[s.id]=state
                record['output_asset']=child.model_dump(mode='json');put(prefix+'model.glb',artifact)
                if source_id==s.id:
                    if child.meshes!=1 or child.skins or child.animations:raise InvalidInput('Selezione disponibile solo su una mesh statica')
                    # No target geometry is evaluated. Same project state required for picking.
                    if target.project_from not in projects or ProjectFingerprint.state(projects[target.project_from])!=state:raise Conflict('La lavorazione usa uno stato progetto diverso dalla mesh')
                    return artifact
            elif result['output']=='project':
                candidate,check=engine.assistant._evaluate(PreviewRequest(project=project,proposal=artifact))
                if check.blockers or check.result_hash!=result['report']['result_hash'] or ProjectFingerprint.state(candidate)!=check.result_hash:raise Conflict('Snapshot progetto diverso dalla revisione')
                projects[s.id]=candidate;record['output_project_state']=check.result_hash
                put(prefix+'project.json',json_bytes(candidate.model_dump(mode='json')))
            elif result['output']=='zip' and export and (selected is None or s.id in selected):
                # Reuse the single-action export/report consistency gate.
                kit=engine.execute(ExecuteRequest(**rq.model_dump(),review_hash=result['review_hash'],confirmed=True))
                if not isinstance(kit,bytes):raise Conflict('Kit inatteso')
                put(prefix+'kit.zip',kit)
            put(prefix+'review.json',json_bytes(record));records.append(record)
        manifest={'plan_hash':plan_hash,'approved_count':len(records),'total':len(records),'complete':len(records)==len(c.plan.steps),'root_project_hash':ProjectFingerprint.base(c.project),'root_asset':root_ref.model_dump(mode='json') if root_ref else None,'completed':records,'next':None,'note':'Snapshot e derivati non pubblicati; nessuna modifica al progetto o all’archivio. Importazione manuale esplicita.'}
        if selected is not None:manifest['selected_steps']=list(selected)
        if not export:return manifest
        put('manifest.json',json_bytes(manifest));put('plan.json',json_bytes(c.plan.model_dump(mode='json')))
        put('README.txt',b'Forma workflow: local snapshots, virtual asset IDs, no automatic import. Inputs included for reproducibility. Inspect individual engineering reports. Geometry is not certified for manufacturing.\n')
        buf=BytesIO()
        with ZipFile(buf,'w',ZIP_DEFLATED,compresslevel=5) as z:
            for name,data in files.items():z.writestr(name,data)
        return buf.getvalue()

    def source_preview(self,c):return self._run(c,checkpoint=True,source_target=c.target_id)
    def review(self,c):return self._run(c)
    def preview(self,c):return self._run(c,preview_hash=c.review_hash)
    def export(self,c):
        if c.confirmed is not True:raise InvalidInput('Conferma esplicita esportazione richiesta')
        return self._run(c,export=True)

    def checkpoint(self,c):
        return self._run(c,checkpoint=True)

    def export_selected(self,c,selected,confirmed=False):
        if confirmed is not True:raise InvalidInput('Conferma esplicita esportazione richiesta')
        return self._run(c,export=True,selected=selected)
