"""Unified design workflow; explicit provider transfer and application are separate."""
from fastapi import APIRouter,Request
from fastapi.responses import Response, JSONResponse
from ...services.organic_assets import OrganicArchive
from ...services.unified_designer import UnifiedDesigner,UnifiedContext,GenerateRequest,BindRequest,ReviewRequest,ExecuteRequest
router=APIRouter(prefix='/unified',tags=['unified'])

def service(request,c):
    s=request.app.state.services;s.projects.get(c.project.id)
    root=request.app.state.settings.organic_data
    return UnifiedDesigner(s.assistant,s.providers,OrganicArchive(root) if root is not None else None)

@router.post('/prepare')
def prepare(request:Request,c:UnifiedContext):return service(request,c).prepare(c)
@router.post('/bind')
def bind(request:Request,c:BindRequest):return service(request,c).bind(c)
@router.post('/generate')
def generate(request:Request,c:GenerateRequest):return service(request,c).generate(c)
@router.post('/review')
def review(request:Request,c:ReviewRequest):return service(request,c).review(c)
@router.post('/preview-mesh')
def preview_mesh(request:Request,c:ExecuteRequest):return Response(service(request,c).preview_mesh(c),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
@router.post('/execute')
def execute(request:Request,c:ExecuteRequest):
    result=service(request,c).execute(c)
    if isinstance(result,bytes):return Response(result,media_type='application/zip',headers={'Content-Disposition':'attachment; filename="unified-design.zip"','Cache-Control':'no-store'})
    return result

# Multi-step workflows use the same local engines and never publish intermediate assets.
from ...services.unified_workflow import UnifiedWorkflow,WorkflowRequest,WorkflowPreview,WorkflowSourcePreview,WorkflowExport,WorkflowGenerate,WorkflowPlan

@router.get('/workflow/schema')
def workflow_schema():return WorkflowPlan.model_json_schema()
@router.post('/workflow/prepare')
def workflow_prepare(request:Request,c:UnifiedContext):return UnifiedWorkflow(service(request,c)).prepare(c)
@router.post('/workflow/generate')
def workflow_generate(request:Request,c:WorkflowGenerate):return UnifiedWorkflow(service(request,c)).generate(c)
@router.post('/workflow/review')
def workflow_review(request:Request,c:WorkflowRequest):return UnifiedWorkflow(service(request,c)).review(c)
@router.post('/workflow/preview')
def workflow_preview(request:Request,c:WorkflowPreview):return Response(UnifiedWorkflow(service(request,c)).preview(c),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
@router.post('/workflow/source-preview')
def workflow_source_preview(request:Request,c:WorkflowSourcePreview):return Response(UnifiedWorkflow(service(request,c)).source_preview(c),media_type='model/gltf-binary',headers={'Cache-Control':'no-store'})
@router.post('/workflow/export')
def workflow_export(request:Request,c:WorkflowExport):return Response(UnifiedWorkflow(service(request,c)).export(c),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="unified-workflow.zip"','Cache-Control':'no-store'})

# Selected multimodal files stay in memory; preparation never calls a provider.
from fastapi import File, Form, UploadFile
from ...core.errors import InvalidInput
from ...services.unified_evidence import (EvidenceRequest,EvidenceSelection,MultimodalWorkflow,tripo_handoff,MAX_FILE,MAX_TOTAL)

async def _evidence_files(files):
    if not 1<=len(files)<=6:raise InvalidInput('Selezionare da 1 a 6 allegati')
    result=[];size=0
    for f in files:
        data=await f.read(MAX_FILE+1);size+=len(data)
        if len(data)>MAX_FILE or size>MAX_TOTAL:raise InvalidInput('Budget allegati superato')
        result.append((f.filename or 'file',data))
    return result

@router.post('/workflow/evidence/{action}')
async def workflow_evidence(request:Request,action:str,context_json:str=Form(...),files:list[UploadFile]=File(...)):
    from starlette.concurrency import run_in_threadpool
    if action not in ('prepare','generate','generate-receipt') or len(context_json)>4_000_000:raise InvalidInput('Richiesta evidenze non valida')
    c=EvidenceRequest.model_validate_json(context_json);data=await _evidence_files(files)
    engine=MultimodalWorkflow(UnifiedWorkflow(service(request,c)))
    result=await run_in_threadpool(engine.prepare,c,data) if action=='prepare' else await run_in_threadpool(engine.generate,c,data,with_receipt=action=='generate-receipt')
    from fastapi.encoders import jsonable_encoder
    return JSONResponse(jsonable_encoder(result),headers={'Cache-Control':'no-store'})

@router.post('/workflow/tripo-handoff')
async def workflow_tripo_handoff(request:Request,project_id:str=Form(...),confirmed:bool=Form(False),files:list[UploadFile]=File(...)):
    from starlette.concurrency import run_in_threadpool
    request.app.state.services.projects.get(project_id);data=await _evidence_files(files)
    kit=await run_in_threadpool(tripo_handoff,data,[EvidenceSelection(kind='image') for _ in data],project_id,confirmed=confirmed)
    return Response(kit,media_type='application/zip',headers={'Content-Disposition':'attachment; filename="tripo-handoff.zip"','Cache-Control':'no-store'})

# Persistent local checkpoints. Replay never contacts a provider.
from ...services.workflow_store import WorkflowStore, CheckpointSave, CheckpointAction

def _checkpoint_services(request,project_id):
    p=request.app.state.services.projects.get(project_id)
    root=request.app.state.settings.organic_data
    if root is None:raise InvalidInput('Persistenza workflow non configurata')
    from pathlib import Path
    return WorkflowStore(Path(root)/'_workflow_checkpoints.sqlite3'), UnifiedWorkflow(service(request,UnifiedContext(project=p,instruction='Checkpoint locale'))), p

@router.get('/workflow/checkpoints/{project_id}')
def checkpoint_list(request:Request,project_id:str):
    store,_,_=_checkpoint_services(request,project_id)
    return JSONResponse(store.list(project_id),headers={'Cache-Control':'no-store'})

@router.get('/workflow/checkpoints/{project_id}/{checkpoint_id}')
def checkpoint_get(request:Request,project_id:str,checkpoint_id:str):
    store,_,_=_checkpoint_services(request,project_id)
    return JSONResponse(store.get(project_id,checkpoint_id),headers={'Cache-Control':'no-store'})

@router.post('/workflow/checkpoints/{project_id}')
def checkpoint_create(request:Request,project_id:str,c:CheckpointSave):
    store,engine,_=_checkpoint_services(request,project_id)
    return JSONResponse(store.save(project_id,c,engine),headers={'Cache-Control':'no-store'})

@router.put('/workflow/checkpoints/{project_id}/{checkpoint_id}')
def checkpoint_update(request:Request,project_id:str,checkpoint_id:str,c:CheckpointSave):
    store,engine,_=_checkpoint_services(request,project_id)
    return JSONResponse(store.save(project_id,c,engine,checkpoint_id),headers={'Cache-Control':'no-store'})

@router.post('/workflow/checkpoints/{project_id}/{checkpoint_id}/{action}')
def checkpoint_action(request:Request,project_id:str,checkpoint_id:str,action:str,c:CheckpointAction):
    store,engine,p=_checkpoint_services(request,project_id)
    if action=='resume':
        from fastapi.encoders import jsonable_encoder
        return JSONResponse(jsonable_encoder(store.resume(project_id,checkpoint_id,c.expected_revision,engine)),headers={'Cache-Control':'no-store'})
    if action=='export':return Response(store.select(project_id,checkpoint_id,c,engine),media_type='application/zip',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="workflow-selected.zip"'})
    if action=='publish':
        from fastapi.encoders import jsonable_encoder
        return JSONResponse(jsonable_encoder(store.publish(project_id,checkpoint_id,c,engine,p)),headers={'Cache-Control':'no-store'})
    raise InvalidInput('Azione checkpoint non valida')
