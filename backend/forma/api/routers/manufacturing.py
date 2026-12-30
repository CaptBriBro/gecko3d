from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_manufacturing
from ...domain.models import Project
from ...domain.manufacturing import ManufacturingReport
from ...services.manufacturing import ManufacturingService

router=APIRouter(prefix='/manufacturing',tags=['manufacturing'])

@router.post('/report',response_model=ManufacturingReport)
def report(project: Project, service: Annotated[ManufacturingService,Depends(get_manufacturing)]):
    return service.report(project)

from ...domain.production import ProductionRequest,DCRequest
from ...services.production import production_report,export_production
from ...services.dc_simulation import simulate_dc
from fastapi.responses import Response

@router.post('/variant/report')
def variant_report(request: ProductionRequest):
    return production_report(request)

@router.post('/variant/export')
def variant_export(request: ProductionRequest):
    return Response(export_production(request),media_type='application/zip',headers={'Content-Disposition':'attachment; filename="forma-variant-review.zip"'})

@router.post('/dc')
def dc(request: DCRequest):
    return simulate_dc(request.project,request.recipe)

from ...domain.spice import SpiceRequest
from ...services.spice_simulation import simulate_spice, export_spice

@router.post('/spice/simulate')
def spice_simulate(request: SpiceRequest):
    return simulate_spice(request.project,request.recipe)

@router.post('/spice/export')
def spice_export(request: SpiceRequest):
    return {'spice':export_spice(request.project,request.recipe)}
