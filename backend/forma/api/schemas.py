"""HTTP request and response DTOs (SQLModel, non-table)."""
from typing import Literal
from pydantic import Field
from sqlmodel import SQLModel
from ..domain.limits import MAX_SCENE_OBJECTS
from ..domain.models import Evidence


class MeshRequest(SQLModel):
    objects: list[dict] = Field(max_length=MAX_SCENE_OBJECTS)
    check_interference: bool = True
    # 'b64': compact base64 float32 / uint32 mesh arrays (the studio); 'json': number arrays
    encoding: Literal['json', 'b64'] = 'json'


from ..domain.models import Project

class ScriptRequest(MeshRequest):
    project: Project | None = None
    selected: str = ''
    script: str = Field(max_length=200000)


class ExportRequest(MeshRequest):
    project: Project | None = None
    ids: list[str] = Field(max_length=MAX_SCENE_OBJECTS)
    format: Literal['stl', 'step'] = 'stl'


class PageText(SQLModel):
    page: int
    text: str


class DimensionCandidate(SQLModel):
    values_mm: list[float]
    evidence: Evidence


class DatasheetReport(SQLModel):
    filename: str
    page_count: int
    pages: list[PageText]
    pin_candidates: list[Evidence]
    dimension_candidates: list[DimensionCandidate]
    warnings: list[str]


class CircuitWarning(SQLModel):
    severity: Literal['warning', 'error']
    message: str


class Wire(SQLModel):
    net: str
    color: str
    points: list[list[float]]
    estimated_length_mm: float


class CircuitReport(SQLModel):
    warnings: list[CircuitWarning]
    wires: list[Wire]
    method: Literal['pcb','perfboard','jumper']
    note: str


class EnclosureReport(SQLModel):
    objects: list[dict]
    printable_ids: list[str]
    dimensions_mm: list[float]
    warnings: list[str]


from ..domain.interference import InterferenceReport

class MeshReport(SQLModel):
    meshes: list[dict]
    errors: list[str]
    interference: InterferenceReport | None = None


class ScriptReport(SQLModel):
    project: Project | None = None
    objects: list[dict]
    selected: str
    log: str = ''


from ..domain.models import Component, Project, Model
from ..domain.assets import Footprint, StepReference

class LibrarySaveRequest(Model):
    component:Component
    replace:bool=False

class FootprintRequest(Model):
    component:Component
    footprint:Footprint

class StepRequest(Model):
    component:Component
    step_model:StepReference

class LibraryAddRequest(LibrarySaveRequest):
    project:Project
