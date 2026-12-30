"""HTTP request translation; all design logic lives in DesignService."""
from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool
from ..dependencies import get_design, get_providers, get_assembly
from ...domain.design import DesignDraft, DesignProposal, PromptPackage, ReviewRequest, DesignResult, DesignApplyRequest
from ...domain.models import Project
from ...services.design import DesignService
from ...services.assembly import AssemblyService
from ...llm.registry import ProviderRegistry
from ..uploads import read_pdfs

router=APIRouter(tags=['design'])
Design=Annotated[DesignService,Depends(get_design)]


@router.get('/llm/profiles')
def profiles(registry: Annotated[ProviderRegistry,Depends(get_providers)]):
    return registry.list()


@router.post('/design/prepare',response_model=PromptPackage)
async def prepare(service: Design, files: list[UploadFile]=File(...), selections: list[str]=Form(...), instructions: str=Form(...), method: str=Form(...), vision: bool=Form(False)):
    uploads=await read_pdfs(files,service.documents)
    return await run_in_threadpool(service.prepare,uploads,selections,instructions,method,vision)


@router.post('/design/generate',response_model=DesignProposal)
async def generate(service: Design, files: list[UploadFile]=File(...), selections: list[str]=Form(...), instructions: str=Form(...), method: str=Form(...), profile_id: str=Form(...), vision: bool=Form(False)):
    uploads=await read_pdfs(files,service.documents)
    return await run_in_threadpool(service.generate,profile_id,uploads,selections,instructions,method,vision)


@router.post('/design/validate-draft',response_model=DesignDraft)
def validate_draft(draft: DesignDraft):
    return draft


@router.post('/design/review',response_model=DesignResult)
def review(request: ReviewRequest, service: Design):
    return service.review(request)


@router.post('/design/apply',response_model=Project)
def apply(request: DesignApplyRequest, service: Design):
    return service.apply(request)


@router.post('/assembly/preview')
def preview(project: Project, service: Annotated[AssemblyService,Depends(get_assembly)]):
    return service.preview(project)
