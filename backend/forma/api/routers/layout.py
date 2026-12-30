from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_layout
from ...domain.models import Project
from ...domain.layout import LayoutReport
from ...services.layout import LayoutService

router=APIRouter(prefix='/layout',tags=['physical layout'])

@router.post('/plan',response_model=LayoutReport)
def plan(project: Project, service: Annotated[LayoutService,Depends(get_layout)]):
    return service.plan(project)

@router.post('/fabrication')
def fabrication(project: Project, service: Annotated[LayoutService,Depends(get_layout)]):
    from fastapi.responses import Response
    return Response(service.fabrication(project),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="forma-pcb.zip"'})

@router.post('/carriers/{carrier}/fabrication')
def carrier_fabrication(carrier: str,project: Project,service: Annotated[LayoutService,Depends(get_layout)]):
    from fastapi.responses import Response
    from ...services.package_layout import PackageLayoutService
    if not project.package_mode:raise ValueError('Attiva modalità package.')
    return Response(PackageLayoutService(service).fabrication(project,carrier),media_type='application/zip')
