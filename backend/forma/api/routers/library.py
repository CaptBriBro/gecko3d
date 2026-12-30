from typing import Annotated
from fastapi import APIRouter,Depends,File,Form,UploadFile
from starlette.concurrency import run_in_threadpool
from ..dependencies import get_library
from ...domain.models import Component,Project
from ..schemas import LibrarySaveRequest,FootprintRequest,StepRequest,LibraryAddRequest
from ...domain.assets import Footprint,StepReference
from ...services.library import LibraryService

router=APIRouter(prefix='/library',tags=['library'])
Service=Annotated[LibraryService,Depends(get_library)]
@router.get('/components',response_model=list[Component])
def components(service:Service):return service.all()
@router.post('/components',response_model=Component)
def save(request:LibrarySaveRequest,service:Service):return service.save(request.component,request.replace)
@router.post('/footprint',response_model=Footprint)
async def footprint(service:Service,file:UploadFile=File(...)):
    try:return await run_in_threadpool(service.footprint,await file.read(service.footprints.MAX_BYTES+1),file.filename or 'component.kicad_mod')
    finally:await file.close()
@router.post('/step',response_model=StepReference)
async def step(service:Service,file:UploadFile=File(...),rotation:int=Form(0)):
    try:return await run_in_threadpool(service.import_step,await file.read(service.step.MAX_BYTES+1),file.filename or 'component.step',rotation)
    finally:await file.close()
@router.post('/apply-footprint',response_model=Component)
def apply_footprint(request:FootprintRequest,service:Service):return service.apply_footprint(request.component,request.footprint)
@router.post('/apply-step',response_model=Component)
def apply_step(request:StepRequest,service:Service):return service.apply_step(request.component,request.step_model)
@router.post('/project',response_model=Project)
def add(request:LibraryAddRequest,service:Service):return service.add_to_project(request.project,request.component,request.replace)
