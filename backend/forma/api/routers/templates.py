from typing import Annotated
from fastapi import APIRouter,Depends
from ...domain.models import Model,Project
from ...domain.templates import TemplateCommand
from ...services.templates import TemplateService
from ..dependencies import get_templates

class TemplateRequest(Model):
    project: Project
    command: TemplateCommand
from ...domain.interference import InterferenceReport,SweepReport

class TemplateResult(Model):
    project: Project
    selected: str
    interference: InterferenceReport | None = None
router=APIRouter(prefix='/cad/templates',tags=['cad templates'])
@router.post('/execute',response_model=TemplateResult)
def execute(request:TemplateRequest, service:Annotated[TemplateService,Depends(get_templates)]):
    project,selected,interference=service.execute_report(request.project,request.command)
    return TemplateResult(project=project,selected=selected,interference=interference)

from pydantic import Field
class SweepRequest(Model):
    project: Project
    instance: str
    steps: int = Field(default=5,ge=2,le=9)
    minimum_clearance: float=Field(default=0,ge=0,le=100)

@router.post('/sweep',response_model=SweepReport)
def sweep(request:SweepRequest,service:Annotated[TemplateService,Depends(get_templates)]):
    return service.sweep(request.project,request.instance,request.steps,request.minimum_clearance)

class ClearanceRequest(Model):
    project: Project
    minimum_clearance: float=Field(default=0.25,ge=0,le=100)
    focus: list[str]|None=None

@router.post('/clearance',response_model=InterferenceReport)
def clearance(request:ClearanceRequest,service:Annotated[TemplateService,Depends(get_templates)]):
    return service.clearance(request.project,request.minimum_clearance,request.focus)
