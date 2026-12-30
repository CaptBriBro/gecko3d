"""Printable mating feature request. Both parts use local XY and Z-up."""
from typing import Literal
from pydantic import Field
from .models import Model, Project

class JointSettings(Model):
    lower_id:str
    upper_id:str
    kind:Literal['peg','screw','tongue','trapezoid']='peg'
    automatic:bool=False
    count:int=Field(default=2,ge=1,le=4)
    x:float=Field(default=0,ge=-1000,le=1000)
    y:float=Field(default=0,ge=-1000,le=1000)
    diameter:float=Field(default=3,ge=1.5,le=20)
    width:float=Field(default=8,ge=2,le=40)
    length:float=Field(default=5,ge=2,le=40)
    taper:float=Field(default=.65,ge=.3,le=.95)
    angle:float=Field(default=0,ge=-360,le=360)
    replace_joint_id:str|None=Field(default=None,pattern=r'^joint-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
    depth:float=Field(default=3,ge=.5,le=30)
    clearance:float=Field(default=.25,ge=.1,le=2)

class JointRequest(Model):
    project:Project
    settings:JointSettings

class JointResult(Model):
    objects:list[dict]
    joint_id:str
    assembly_offset_z:float
    warnings:list[str]
