"""Physical realization DTOs, independent of HTTP and LLM providers."""
from typing import Literal
from pydantic import Field
from .models import Model, Endpoint, LayoutSettings

class LayoutIssue(Model):
    severity: Literal['warning','error']
    code: str
    message: str

class BoardBounds(Model):
    xmin: float
    ymin: float
    xmax: float
    ymax: float
    thickness: float
    bottom_z: float

class Pad(Model):
    endpoint: Endpoint
    label: str
    x: float
    y: float
    net_id: str | None = None
    hole: tuple[int,int] | None = None
    width: float = 1.3
    length: float = 1.3
    rotation: float = 0
    shape: str = "circle"
    layers: list[str] = Field(default_factory=lambda:["F.Cu","B.Cu"])
    drill: float | None = None
    verified_footprint: bool = False

class CopperSegment(Model):
    layer: Literal["F.Cu","B.Cu"]
    points: list[tuple[float,float]]

class CarrierLayout(Model):
    id: str
    method: Literal["pcb","perfboard"]
    instance_ids: list[str]
    bounds: BoardBounds
    mounting_z: float
    fabrication_exportable: bool = False

class PhysicalConnection(Model):
    carrier: str | None = None
    net_id: str
    net: str
    color: str
    start: Endpoint
    end: Endpoint
    start_label: str
    end_label: str
    status: Literal['planned','unrouted']
    kind: Literal['copper','soldered_wire','jumper']
    points: list[tuple[float,float,float]] = Field(default_factory=list)
    copper: list[CopperSegment] = Field(default_factory=list)
    vias: list[tuple[float,float]] = Field(default_factory=list)
    length_mm: float = 0
    cut_length_mm: float | None = None

class LayoutReport(Model):
    method: Literal['pcb','perfboard','jumper']
    settings: LayoutSettings
    board: BoardBounds | None = None
    carriers: list[CarrierLayout] = Field(default_factory=list)
    mounting_by_instance: dict[str,float] = Field(default_factory=dict)
    grouped: bool = False
    pads: list[Pad] = Field(default_factory=list)
    connections: list[PhysicalConnection] = Field(default_factory=list)
    issues: list[LayoutIssue] = Field(default_factory=list)
    mounting_z: float
    bounds: tuple[float,float,float,float] | None = None
    max_z: float
    complete: bool = False
    production_ready: bool = False
    fabrication_exportable: bool = False
    note: str
