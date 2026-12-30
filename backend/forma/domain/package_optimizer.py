"""Bounded spatial packing settings, shared by GUI, Python and assistant."""
from pydantic import BaseModel, ConfigDict, Field

class SpatialOptimizeSettings(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    gap: float=Field(default=2,ge=.2,le=20)
    max_width: float=Field(default=150,ge=5,le=500)
    max_length: float=Field(default=150,ge=5,le=500)
    max_height: float=Field(default=80,ge=5,le=500)
    allow_vertical: bool=True
    allow_stack: bool=True

# Explicit geometric routes, not netlist connections.
from .spatial_package import Coord
class SpatialCablePath(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    name: str=Field(min_length=1,max_length=80)
    points: list[tuple[Coord,Coord,Coord]]=Field(min_length=2,max_length=16)
    diameter: float=Field(default=2,gt=0,le=20)
    clearance: float=Field(default=.5,ge=0,le=10)
    min_bend_radius: float=Field(default=0,ge=0,le=50)

class SpatialCaseSettings(BaseModel):
    seal_width: float=Field(default=0,ge=0,le=12)
    seal_inset: float=Field(default=3,ge=1,le=40)
    seal_depth: float=Field(default=1,ge=.5,le=8)
    seal_clearance: float=Field(default=.1,ge=0,le=.8)
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    corner_radius: float = Field(default=0,ge=0,le=100)
    inner_corner_radius: float = Field(default=-1,ge=-1,le=100)
    clearance: float=Field(default=2,ge=.5,le=20)
    wall: float=Field(default=2,ge=.6,le=20)
    floor: float=Field(default=2,ge=.6,le=20)
    lid: float=Field(default=2,ge=.6,le=20)
    floor_supports: bool=False
    support_width: float=Field(default=2,ge=.8,le=10)
    vertical_guides: bool=False
    guide_clearance: float=Field(default=.3,ge=.1,le=3)
    guide_height: float=Field(default=4,ge=1,le=20)
    port_openings: bool=False
    port_clearance: float=Field(default=.4,ge=0,le=5)
    cable_saddles: bool=False
    saddle_width: float=Field(default=3,ge=1,le=12)
    saddle_wall: float=Field(default=1.5,ge=.8,le=5)
    check_extraction: bool=False
    cable_paths: list[SpatialCablePath]=Field(default_factory=list,max_length=6)
