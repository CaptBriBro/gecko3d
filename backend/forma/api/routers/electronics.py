from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_circuits
from ..schemas import CircuitReport
from ...domain.models import Project
from ...services.electronics import CircuitService

router = APIRouter(prefix='/circuit', tags=['electronics'])


@router.post('/check', response_model=CircuitReport)
def check(project: Project, service: Annotated[CircuitService, Depends(get_circuits)]):
    return service.analyze(project)
