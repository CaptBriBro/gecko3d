from typing import Annotated
from fastapi import APIRouter,Depends
from ..dependencies import get_placement
from ...domain.models import Project
from ...domain.placement import PlacementRequest,PlacementResult,PlacementApply
from ...services.placement import PlacementService
router=APIRouter(prefix='/placement',tags=['smart assembly'])
@router.post('/optimize',response_model=PlacementResult)
def optimize(request:PlacementRequest,service:Annotated[PlacementService,Depends(get_placement)]):return service.optimize(request.project,request.settings)
@router.post('/apply',response_model=Project)
def apply(request:PlacementApply,service:Annotated[PlacementService,Depends(get_placement)]):return service.apply(request)

from ...domain.placement import PackagePoseRequest
from ...services.spatial_package import SpatialPackageService

@router.post("/pose",response_model=Project)
def pose(request:PackagePoseRequest):
    return SpatialPackageService.set_pose(request.project,request.unit,request.pose)

from ..dependencies import get_assembly
from ...services.assembly import AssemblyService
from ...services.package_optimizer import SpatialPackageOptimizer
from ...domain.placement import SpatialOptimizeRequest, SpatialCaseRequest

@router.post('/spatial-optimize')
def spatial_optimize(request:SpatialOptimizeRequest, assembly:Annotated[AssemblyService,Depends(get_assembly)]):
    return SpatialPackageOptimizer(assembly).optimize(request.project,request.settings)

@router.post('/spatial-case')
def spatial_case(request:SpatialCaseRequest, assembly:Annotated[AssemblyService,Depends(get_assembly)]):
    return SpatialPackageOptimizer(assembly).case(request.project,request.settings)

from ...domain.placement import SpatialMateRequest, SpatialRouteRequest
from ...services.spatial_connections import SpatialConnections
@router.post('/spatial-mate')
def spatial_mate(request:SpatialMateRequest, assembly:Annotated[AssemblyService,Depends(get_assembly)]):
    return SpatialConnections(assembly).mate(request.project,request.settings)
@router.post('/spatial-route')
def spatial_route(request:SpatialRouteRequest, assembly:Annotated[AssemblyService,Depends(get_assembly)]):
    return SpatialConnections(assembly).route(request.project,request.settings)

from ...domain.placement import SpatialDependencyRequest
from ...services.spatial_dependencies import SpatialDependencyService
@router.post('/spatial-dependencies')
def spatial_dependencies(request:SpatialDependencyRequest, assembly:Annotated[AssemblyService,Depends(get_assembly)]):
    return SpatialDependencyService(assembly).regenerate(request.project,request.settings)
