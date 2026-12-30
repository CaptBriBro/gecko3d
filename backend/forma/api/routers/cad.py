from typing import Annotated
from fastapi import APIRouter, Depends, Header
from fastapi.responses import Response
from ..dependencies import get_cad, get_mechanical, get_joints
from ..schemas import MeshRequest, MeshReport, ScriptRequest, ScriptReport, ExportRequest
from ...services.cad import CadService

router = APIRouter(prefix='/cad', tags=['cad'])
Service = Annotated[CadService, Depends(get_cad)]


from .progress import tracked

ProgressId = Annotated[str | None, Header(alias='X-Progress-Id', max_length=100)]
ProgressSpan = Annotated[str | None, Header(alias='X-Progress-Span', max_length=40)]


@router.post('/mesh', response_model=MeshReport)
def mesh(request: MeshRequest, service: Service, x_progress_id: ProgressId = None, x_progress_span: ProgressSpan = None):
    # sync endpoint: FastAPI runs it in the threadpool, /api/progress stays responsive
    with tracked(x_progress_id, x_progress_span, 'Preparazione dell’anteprima 3D'):
        return service.mesh(request.objects, check_interference=request.check_interference, encoding=request.encoding)


@router.post('/script', response_model=ScriptReport)
def script(request: ScriptRequest, service: Service):
    return service.script(request.objects, request.selected, request.script, request.project)


@router.post('/export')
def export(request: ExportRequest, service: Service):
    data = service.export(request.objects, request.ids, request.format, request.project)
    return Response(data, media_type='application/octet-stream', headers={
        'Content-Disposition': f'attachment; filename="forma.{request.format}"'})

from ...domain.joints import JointRequest, JointResult
from ...services.joints import JointService

@router.post('/joint', response_model=JointResult)
def joint(request: JointRequest, service: Annotated[JointService, Depends(get_joints)]):
    return service.generate(request)

from ...domain.mechanical import MechanicalRequest, MechanicalResult
from ...services.mechanical import MechanicalService

@router.post('/mechanical', response_model=MechanicalResult)
def mechanical(request:MechanicalRequest, service:Annotated[MechanicalService,Depends(get_mechanical)], x_progress_id: ProgressId = None, x_progress_span: ProgressSpan = None):
    with tracked(x_progress_id, x_progress_span, 'Generazione dei pezzi'):
        return service.execute(request.project,request.command)

from ...domain.sketch import SketchSolveRequest, SketchSolveResult
from ...cad.sketch import solve_polygon

@router.post('/sketch/solve', response_model=SketchSolveResult)
def solve_sketch(request: SketchSolveRequest):
    """Stateless sketch preview; no project writes."""
    return solve_polygon(request.points, request.constraints)

from pydantic import BaseModel, Field, ConfigDict
from ...domain.limits import MAX_SCENE_OBJECTS

class FaceMeasureRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    objects: list[dict] = Field(max_length=MAX_SCENE_OBJECTS)
    object_id: str = Field(min_length=1,max_length=100)
    other_id: str | None = Field(default=None,min_length=1,max_length=100)

@router.post('/measure/faces')
def measure_faces(request: FaceMeasureRequest, service: Service):
    return service.measure_faces(request.objects,request.object_id,request.other_id)

from ...domain.mixed_sketch import MixedProfile, MixedSolveResult
from ...cad.mixed_sketch import solve_mixed

@router.post('/sketch/mixed/solve', response_model=MixedSolveResult)
def solve_mixed_sketch(request: MixedProfile):
    return solve_mixed(request)

from ...domain.mechanical import FaceRebindRequest

@router.post('/face/rebind/preview', response_model=MeshReport)
def rebind_preview(request:FaceRebindRequest, service:Annotated[MechanicalService,Depends(get_mechanical)]):
    """Mesh of the prefix only; never a modified project or export."""
    return service.rebind_preview(request.project,request.object_id,request.feature_id)
