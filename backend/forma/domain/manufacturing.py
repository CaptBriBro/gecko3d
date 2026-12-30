"""Assembly package DTOs. This is a planning report, not fabrication certification."""
from typing import Literal
from .models import Model
from .layout import LayoutIssue, PhysicalConnection

class BOMItem(Model):
    component_id: str
    name: str
    quantity: int
    references: list[str]
    source: str
    verified: bool

class MaterialItem(Model):
    description: str
    quantity: int
    unit: str
    note: str

class AssemblyStep(Model):
    title: str
    instruction: str

class ManufacturingReport(Model):
    project_name: str
    revision: int
    method: Literal['pcb','perfboard','jumper']
    bom: list[BOMItem]
    materials: list[MaterialItem]
    connections: list[PhysicalConnection]
    issues: list[LayoutIssue]
    steps: list[AssemblyStep]
    planned_connections: int
    unresolved_connections: int
    total_wire_mm: float
    ready_for_review: bool
    production_ready: bool = False
