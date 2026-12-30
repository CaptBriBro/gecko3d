from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_enclosures
from ..schemas import EnclosureReport
from ...domain.models import Project
from ...services.enclosure import EnclosureService

router = APIRouter(prefix='/enclosure', tags=['enclosures'])


@router.post('/generate', response_model=EnclosureReport)
def generate(project: Project, service: Annotated[EnclosureService, Depends(get_enclosures)]):
    return service.generate(project)

from ...services.guided_case_access import GuidedCaseRequest,generate_accesses

@router.post('/guided-access')
def guided_access(c:GuidedCaseRequest,service:Annotated[EnclosureService,Depends(get_enclosures)]):
    return generate_accesses(c,service)
