from typing import Annotated
from fastapi import APIRouter, Depends
from ..dependencies import get_projects
from ...domain.models import Project
from ...services.projects import ProjectService
from ...services.portable_project import NewProjectRequest,CopyProjectRequest,clean_name,make_copy,copy_blockers

router = APIRouter(tags=['projects'])
Service = Annotated[ProjectService, Depends(get_projects)]


@router.get('/projects', response_model=list[Project])
def list_projects(service: Service):
    return service.list()


@router.post('/projects', response_model=Project, status_code=201)
def create_project(project: Project, service: Service):
    return service.create(project)


@router.post('/projects/new', response_model=Project, status_code=201)
def new_project(request: NewProjectRequest, service: Service):
    return service.create(Project(name=clean_name(request.name)))


@router.post('/projects/copy-check')
def check_project_copy(project: Project):
    return {'blockers':copy_blockers(project)}


@router.post('/projects/restore-copy', response_model=Project, status_code=201)
def restore_project_copy(request: CopyProjectRequest, service: Service):
    return service.create(make_copy(request))


@router.get('/projects/{project_id}', response_model=Project)
def get_project(project_id: str, service: Service):
    return service.get(project_id)


@router.put('/projects/{project_id}', response_model=Project)
def save_project(project_id: str, project: Project, service: Service):
    return service.save(project_id, project)


@router.post('/demo', response_model=Project, status_code=201)
def create_demo(service: Service):
    return service.demo()
