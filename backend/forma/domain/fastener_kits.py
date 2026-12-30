"""Nominal universal closure recipes, in mm. No material/force assumptions."""
from typing import Literal
from pydantic import Field
from .models import Model

class GasketFlangeSettings(Model):
    kind: Literal['gasket_flange']='gasket_flange'
    width: float=Field(default=70,ge=20,le=250)
    length: float=Field(default=50,ge=20,le=250)
    thickness: float=Field(default=5,ge=2,le=20)
    corner_radius: float=Field(default=8,ge=0,le=50)
    rim: float=Field(default=10,ge=4,le=40)
    groove_width: float=Field(default=3,ge=1,le=12)
    groove_depth: float=Field(default=1.5,ge=.5,le=8)
    gasket_height: float=Field(default=2,ge=.5,le=10)
    clearance: float=Field(default=.15,ge=0,le=.8)

class PortPlugSettings(Model):
    kind: Literal['port_plug']='port_plug'
    diameter: float=Field(default=14,ge=4,le=60)
    insert_depth: float=Field(default=4,ge=1,le=30)
    clearance: float=Field(default=.25,ge=.05,le=1)
    flange_margin: float=Field(default=3,ge=1,le=12)
    flange_thickness: float=Field(default=3,ge=1,le=10)
    grip_width: float=Field(default=8,ge=2,le=40)
    grip_height: float=Field(default=4,ge=0,le=15)

class RetainingFrameSettings(Model):
    kind: Literal['retaining_frame']='retaining_frame'
    width: float=Field(default=50,ge=15,le=200)
    length: float=Field(default=30,ge=15,le=200)
    thickness: float=Field(default=3,ge=1,le=12)
    opening_width: float=Field(default=32,ge=2,le=190)
    opening_length: float=Field(default=12,ge=2,le=190)
    mount_diameter: float=Field(default=3.2,ge=0,le=8)
    mount_inset: float=Field(default=4.5,ge=1,le=30)
