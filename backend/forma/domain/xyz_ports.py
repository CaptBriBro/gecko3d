"""Circular communication ports; top/bottom mean physical +/-Z, not XY sides."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
from .models import Model

class VerticalPort(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    face: Literal['upper','lower']='upper'
    x: float=Field(default=0,ge=-250,le=250)
    y: float=Field(default=0,ge=-250,le=250)
    diameter: float=Field(default=14,ge=4,le=60)
    plugged: bool=False
    plug_clearance: float=Field(default=.25,ge=.05,le=1)
    plug_flange_margin: float=Field(default=2,ge=1,le=12)

class TubeAdapterSettings(Model):
    kind: Literal['tube_adapter']='tube_adapter'
    lower_diameter: float=Field(default=14,ge=4,le=60)
    upper_diameter: float=Field(default=14,ge=4,le=60)
    bore: float=Field(default=9,ge=2,le=56)
    lower_insert: float=Field(default=2,ge=.5,le=30)
    upper_insert: float=Field(default=2,ge=.5,le=30)
    bridge_height: float=Field(default=5,ge=1,le=60)
    flange_margin: float=Field(default=2,ge=1,le=10)
    clearance: float=Field(default=.25,ge=.1,le=.8)
    layout: Literal['assembly','print']='assembly'
