from typing import Annotated
from fastapi import APIRouter, Depends
from pydantic import Field
from ..dependencies import get_firmware
from ...core.errors import NotFound
from ...domain.firmware import HttpProbe, RobotControls, StepRequest, Strict, Value
from ...domain.models import Project
from ...services.firmware import FirmwareService

router = APIRouter(prefix='/firmware', tags=['firmware'])
Service = Annotated[FirmwareService, Depends(get_firmware)]


class ProjectRequest(Strict):
    project: Project


class AddRequest(ProjectRequest):
    model: str = Field(max_length=60)
    params: dict[str, Value] = Field(default_factory=dict, max_length=40)
    gpio: dict[str, str] = Field(default_factory=dict, max_length=10)
    auto_wire: bool = True


class ExampleRequest(ProjectRequest):
    example_id: str = Field(max_length=60)


class RobotRequest(ProjectRequest):
    group: str = Field(max_length=100)
    sketch: bool = True                    # write the starting program too


class CommandsRequest(ProjectRequest):
    group: str = Field(max_length=100)
    controls: RobotControls | None = None   # None = the standard ones
    rewrite: bool = False                  # put back the starting program of the robot


class BuildRequest(ProjectRequest):
    fqbn: str = Field(max_length=200)


class UploadRequest(BuildRequest):
    port: str = Field(min_length=1, max_length=200)


def files(project: Project):
    return project.firmware.files if project.firmware else []


@router.get('/library')
def library(s: Service):
    return s.library()


@router.get('/status')
def status(s: Service):
    return s.status()


@router.post('/add')
def add(r: AddRequest, s: Service):
    return s.add(r.project, r.model, r.params, r.gpio, r.auto_wire)


@router.post('/example')
def example(r: ExampleRequest, s: Service):
    return s.example(r.project, r.example_id)


@router.post('/robot')
def robot(r: RobotRequest, s: Service):
    return s.robot(r.project, r.group, r.sketch)


@router.post('/robot/commands')
def commands(r: CommandsRequest, s: Service):
    return s.commands(r.project, r.group, r.controls, r.rewrite)


@router.post('/check')
def check(r: ProjectRequest, s: Service):
    return s.check(r.project)


@router.post('/sessions')
def start(r: ProjectRequest, s: Service):
    return s.start(r.project)


@router.post('/sessions/{id}/step')
def step(id: str, r: StepRequest, s: Service):
    return s.step(id, r)


@router.post('/sessions/{id}/reset')
def reset(id: str, s: Service):
    return s.reset(id)


@router.post('/sessions/{id}/http')
def request(id: str, r: HttpProbe, s: Service):
    return s.request(id, r)


@router.delete('/sessions/{id}')
def stop(id: str, s: Service):
    s.stop(id)
    return {'ok': True}


@router.get('/ports')
def ports(s: Service):
    return s.board.ports()


@router.post('/build')
def build(r: BuildRequest, s: Service):
    return {'job_id': s.board.start(files(r.project), r.fqbn)}


@router.post('/upload')
def upload(r: UploadRequest, s: Service):
    return {'job_id': s.board.start(files(r.project), r.fqbn, r.port)}


@router.get('/jobs/{id}')
def job(id: str, s: Service):
    j = s.board.job(id)
    if j is None:
        raise NotFound('Lavoro non trovato')
    return j
