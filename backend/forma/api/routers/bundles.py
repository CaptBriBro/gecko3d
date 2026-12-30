"""Local project bundles. Uploads are read with bounded size, never extracted."""
from pathlib import Path
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response, JSONResponse
from fastapi.encoders import jsonable_encoder
from ...core.errors import InvalidInput
from ...services.organic_assets import OrganicArchive
from ...services.workflow_store import WorkflowStore
from ...services.project_bundle import MAX_ZIP, MAX_PORTABLE, validate_portable, build_bundle, read_bundle, restore_bundle

from ...services.bundle_dependencies import Dependencies
from ...services.restore_journal import database_scope

def linked_services(request):
    s=request.app.state.services
    return Dependencies(s.library.repository,s.archive) if hasattr(s,'library') and hasattr(s,'archive') else None

router=APIRouter(tags=['projects'])

def services(request):
    root=request.app.state.settings.organic_data
    if root is None:raise InvalidInput('Archivio locale non configurato.')
    return request.app.state.services.projects,OrganicArchive(root),WorkflowStore(Path(root)/'_workflow_checkpoints.sqlite3')

@router.post('/project-bundles/export')
def export(request:Request,file:UploadFile=File(...)):
    projects,archive,store=services(request);raw=file.file.read(MAX_PORTABLE+1);p,_=validate_portable(raw);projects.get(p.id)
    data=build_bundle(p,raw,archive,store,linked_services(request))
    return Response(data,media_type='application/zip',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="progetto.forma.zip"'})

@router.post('/project-bundles/check')
def check(file:UploadFile=File(...)):
    b=read_bundle(file.file.read(MAX_ZIP+1))
    return JSONResponse({'summary':b['summary'],'portable':b['portable']},headers={'Cache-Control':'no-store'})

@router.post('/project-bundles/restore',status_code=201)
def restore(request:Request,file:UploadFile=File(...),name:str=Form(...),confirmed:bool=Form(False),expected_sha:str=Form(...)):
    projects,archive,store=services(request)
    result=restore_bundle(file.file.read(MAX_ZIP+1),name,confirmed,expected_sha,projects,archive,store,linked_services(request),scope=database_scope(getattr(request.app.state.settings,'database_url',None)))
    return JSONResponse(jsonable_encoder({'project':result['project'],'summary':result['summary']}),status_code=201,headers={'Cache-Control':'no-store'})
