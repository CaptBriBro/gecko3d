"""Thin HTTP adapters for the contextual project assistant."""
from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool
from ..dependencies import get_assistant
from ..uploads import read_pdfs
from ...domain.assistant import (AssistantContext, AssistantPackage, AssistantProposal, AssistantDraft,
                                PreviewRequest, AssistantPreview, ApplyRequest)
from ...domain.models import Project
from ...services.assistant import ProjectAssistantService

router=APIRouter(prefix='/assistant',tags=['assistant'])
Service=Annotated[ProjectAssistantService,Depends(get_assistant)]

@router.post('/prepare',response_model=AssistantPackage)
async def prepare(service: Service, context: str=Form(...), files: list[UploadFile]=File(default=[]), selections: list[str]=Form(default=[])):
    uploads=await read_pdfs(files,service.documents,required=False)
    return await run_in_threadpool(service.prepare,AssistantContext.model_validate_json(context),uploads,selections)

@router.post('/generate',response_model=AssistantProposal)
async def generate(service: Service, context: str=Form(...), files: list[UploadFile]=File(default=[]), selections: list[str]=Form(default=[])):
    uploads=await read_pdfs(files,service.documents,required=False)
    return await run_in_threadpool(service.generate,AssistantContext.model_validate_json(context),uploads,selections)

@router.post('/validate-draft',response_model=AssistantDraft)
def validate_draft(draft: AssistantDraft): return draft

@router.post('/preview',response_model=AssistantPreview)
def preview(request: PreviewRequest,service: Service): return service.preview(request)

@router.post('/apply',response_model=Project)
def apply(request: ApplyRequest,service: Service): return service.apply(request)

@router.post('/undo',response_model=Project)
def undo(project: Project,service: Service): return service.undo(project)
