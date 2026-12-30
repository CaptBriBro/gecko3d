"""Portable project snapshot copy. No external asset migration or implicit overwrite."""
from pydantic import BaseModel, ConfigDict, Field
from ..domain.limits import MAX_PROJECT_BYTES
from ..domain.models import Project, uid
from ..core.errors import InvalidInput
from .history import ProjectFingerprint

MAX_SNAPSHOT_BYTES=MAX_PROJECT_BYTES

class NewProjectRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name:str=Field(min_length=1,max_length=120)

class CopyProjectRequest(NewProjectRequest):
    project:Project
    confirmed:bool=False

def clean_name(name:str)->str:
    result=name.strip()
    if not result or len(result)>120 or any(ord(c)<32 for c in result):raise InvalidInput('Inserisci un nome valido per il progetto (massimo 120 caratteri).')
    return result

def copy_blockers(project:Project)->list[str]:
    """Known project-linked dependencies are not remapped by a snapshot copy."""
    reasons=[]
    if len(ProjectFingerprint.encode(project.model_dump(mode='json')).encode())>MAX_SNAPSHOT_BYTES:return [f'Progetto troppo grande per la copia portabile (massimo {MAX_SNAPSHOT_BYTES//1024**2} MiB).']
    if any(c.step_model is not None for c in project.components):reasons.append('Modelli STEP esterni: archiviazione binaria non inclusa.')
    if any(c.datasheet_ids for c in project.components):reasons.append('Datasheet collegati: PDF non inclusi.')
    def linked(v):
        if isinstance(v,dict):
            if any(v.get(k) for k in ('document','sha256','asset_id','document_id','project_id','source_project_id')):return True
            return any(linked(x) for x in v.values())
        if isinstance(v,list):return any(linked(x) for x in v)
        return False
    data=project.model_dump(mode='json',exclude={'assistant_history'})
    if linked(data):reasons.append('Riferimenti a documenti, asset o progetti esterni: copia non automatica.')
    if project.spatial_dependencies is not None or any(o.get('spatial_managed_case') for o in project.cad_objects):reasons.append('Dipendenze spaziali persistenti: occorre una migrazione dedicata.')
    return reasons

def make_copy(request:CopyProjectRequest)->Project:
    if request.confirmed is not True:raise InvalidInput('Conferma la creazione di una nuova copia.')
    p=request.project
    blockers=copy_blockers(p)
    if blockers:raise InvalidInput(' '.join(blockers))
    data=p.model_dump(mode='json');data.update(id=uid(),name=clean_name(request.name),revision=0,assistant_history=[])
    return Project.model_validate(data)
