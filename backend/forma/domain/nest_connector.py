"""Removable double-ended structural key, in millimetres."""
from typing import Literal
from pydantic import Field
from .models import Model

class NestConnectorSettings(Model):
    kind: Literal['nest_connector']='nest_connector'
    style: Literal['dovetail','rectangular']='dovetail'
    width: float=Field(default=10,ge=4,le=30)
    depth: float=Field(default=4,ge=2,le=10)
    flare: float=Field(default=2,ge=.5,le=5)
    height: float=Field(default=12,ge=4,le=80)
    clearance: float=Field(default=.25,ge=.1,le=.8)
    grip_height: float=Field(default=0,ge=0,le=12)
    grip_overhang: float=Field(default=1,ge=0,le=10)
    retainer_diameter: float=Field(default=0,ge=0,le=4)
    retainer_pilot: float=Field(default=1.8,ge=1,le=3)
    retainer_depth: float=Field(default=3,ge=1,le=8)
    retainer_mode: Literal['screw','bayonet']='screw'
    retainer_lug: float=Field(default=.65,ge=.6,le=2)
    retainer_cover: float=Field(default=2.5,ge=1,le=10)

class JointKeySettings(NestConnectorSettings):
    """General-library spelling; legacy nest_connector remains supported."""
    kind: Literal['joint_key']='joint_key'
