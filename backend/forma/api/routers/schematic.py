from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_schematic
from ...domain.schematic import SchematicRequest, SchematicResult
from ...services.schematic import SchematicService

router=APIRouter(prefix='/schematic',tags=['schematic'])

@router.post('/edit',response_model=SchematicResult)
def edit(request: SchematicRequest, service: Annotated[SchematicService,Depends(get_schematic)]):
    return service.edit(request.project,request.command)

from ...domain.models import Project
from ...domain.prototyping import PrototypeRequest
from ...services.erc import ERCService
from ...services.prototyping import PrototypeService

@router.post('/erc')
def erc(project: Project):
    return ERCService().check(project)

@router.post('/prototype/check')
def check_prototype(request: PrototypeRequest):
    return PrototypeService().check(request.project,request.recipe)

from ...domain.prototyping import PrototypeRoutingRequest
from ...services.prototype_routing import route_prototype

@router.post('/prototype/route')
def suggest_prototype_routes(request: PrototypeRoutingRequest):
    return route_prototype(request.project, request.recipe, request.options)

from ...domain.prototyping import PrototypeApprovalRequest
from ...services.prototype_routing import approve_prototype

@router.post('/prototype/approve')
def approve_prototype_routes(request: PrototypeApprovalRequest):
    return approve_prototype(request.project,request.recipe,request.options,request.approval_token,confirmed=request.confirmed,allow_partial=request.allow_partial)

from ...domain.hybrid import HybridRequest,HybridApprovalRequest
from ...services.hybrid import check_hybrid,route_hybrid,approve_hybrid

@router.post('/hybrid/check')
def check_hybrid_recipe(request: HybridRequest):
    return check_hybrid(request.project,request.recipe)

@router.post('/hybrid/route')
def route_hybrid_recipe(request: HybridRequest):
    return route_hybrid(request.project,request.recipe,request.options)

@router.post('/hybrid/approve')
def approve_hybrid_recipe(request: HybridApprovalRequest):
    return approve_hybrid(request.project,request.recipe,request.options,request.approval_token,confirmed=request.confirmed,allow_partial=request.allow_partial)

from ...domain.hybrid_spatial import HybridSpatialRequest
from ...services.hybrid_spatial import plan_spatial

@router.post('/hybrid/spatial')
def study_hybrid_spatial(request: HybridSpatialRequest):
    return plan_spatial(request.project,request.recipe,request.settings)

from ...domain.hybrid_spatial import HybridSpatialApplyRequest
from ...services.hybrid_spatial import apply_spatial_case

@router.post('/hybrid/spatial/apply')
def insert_hybrid_case(request: HybridSpatialApplyRequest):
    return apply_spatial_case(request.project,request.recipe,request.settings,request.snapshot,confirmed=request.confirmed)
