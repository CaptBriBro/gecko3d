"""Explicit, reviewable geometric connections; no inferred electrical compatibility."""
from pydantic import BaseModel, ConfigDict, Field
from .spatial_package import Coord

class PortRef(BaseModel):
    model_config=ConfigDict(extra='forbid')
    instance_id: str=Field(min_length=1,max_length=150)
    name: str=Field(min_length=1,max_length=150)

class SpatialMateSettings(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    fixed: PortRef
    moving: PortRef
    compatibility_confirmed: bool=False
    gap: float=Field(default=0,ge=0,le=30)

class SpatialRouteSettings(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    name: str=Field(min_length=1,max_length=80)
    start: tuple[Coord,Coord,Coord]
    end: tuple[Coord,Coord,Coord]
    diameter: float=Field(default=1,gt=0,le=20)
    clearance: float=Field(default=.5,ge=0,le=10)
    min_bend_radius: float=Field(default=0,ge=0,le=50)
    replace: bool=False
    margin: float=Field(default=5,ge=1,le=50)
