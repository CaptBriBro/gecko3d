"""Deterministic package placement contracts, shared by manual and AI workflows."""
from typing import Literal
from pydantic import Field
from .models import Model, Project
from .layout import LayoutReport

class PlacementSettings(Model):
    objective: Literal['compact','wiring','ports'] = 'compact'
    gap: float = Field(default=3,ge=1,le=30)
    allow_rotate: bool = True
    allow_stack: bool = False
    vertical_gap: float = Field(default=5,ge=2,le=50)
    max_height: float | None = Field(default=None,ge=5,le=1000)
    max_width: float | None = Field(default=None,ge=5,le=1000)
    max_length: float | None = Field(default=None,ge=5,le=1000)

class PlacementRequest(Model):
    project: Project
    settings: PlacementSettings = Field(default_factory=PlacementSettings)

class PlacementMetrics(Model):
    width:float
    length:float
    area:float
    height:float = 0
    volume:float = 0
    levels:int = 1
    cable_mm:float
    port_gap_mm:float
    blocked_ports:int
    errors:int
    unrouted:int
    fits:bool

class PlacementCandidate(Model):
    name:str
    project:Project
    metrics:PlacementMetrics
    layout:LayoutReport
    warnings:list[str] = Field(default_factory=list)

class PlacementResult(Model):
    base_hash:str
    before:PlacementMetrics
    candidates:list[PlacementCandidate]
    note:str

class PlacementApply(Model):
    project:Project
    settings:PlacementSettings
    base_hash:str
    candidate_name:str

from .spatial_package import PackagePose

class PackagePoseRequest(Model):
    project: Project
    unit: str = Field(min_length=1,max_length=150)
    pose: PackagePose | None = None

from .package_optimizer import SpatialOptimizeSettings, SpatialCaseSettings

class SpatialOptimizeRequest(Model):
    project: Project
    settings: SpatialOptimizeSettings = Field(default_factory=SpatialOptimizeSettings)

class SpatialCaseRequest(Model):
    project: Project
    settings: SpatialCaseSettings = Field(default_factory=SpatialCaseSettings)

from .spatial_connections import SpatialMateSettings, SpatialRouteSettings
class SpatialMateRequest(Model):
    project: Project
    settings: SpatialMateSettings
class SpatialRouteRequest(Model):
    project: Project
    settings: SpatialRouteSettings

from .spatial_dependencies import SpatialDependencySettings
class SpatialDependencyRequest(Model):
    project: Project
    settings: SpatialDependencySettings = Field(default_factory=SpatialDependencySettings)
