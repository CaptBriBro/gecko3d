"""Portable mechanical metadata. Binary assets are stored separately by content hash."""
from typing import Literal
from pydantic import Field, ConfigDict
from sqlmodel import SQLModel

class AssetModel(SQLModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class FootprintPad(AssetModel):
    number:str
    kind:Literal['thru_hole','smd','connect','np_thru_hole']
    shape:str
    x:float
    y:float
    width:float=Field(gt=0)
    length:float=Field(gt=0)
    rotation:float=0
    drill:list[float]=Field(default_factory=list,max_length=2)
    layers:list[str]=Field(default_factory=list)

class Footprint(AssetModel):
    name:str
    filename:str
    width:float=Field(gt=0,le=500)
    length:float=Field(gt=0,le=500)
    origin:list[float]=Field(min_length=2,max_length=2)
    pads:list[FootprintPad]=Field(min_length=1,max_length=500)
    warnings:list[str]=Field(default_factory=list)
    provisional:bool=False

class StepReference(AssetModel):
    asset_id:str=Field(pattern=r'^[a-f0-9]{64}$')
    filename:str
    width:float=Field(gt=0,le=500)
    length:float=Field(gt=0,le=500)
    height:float=Field(gt=0,le=200)
    rotation:Literal[0,90,180,270]=0
    solids:int=Field(ge=1)

class Collision(AssetModel):
    first:str
    second:str
    status:Literal['intersection','clear','possible','unavailable']
    method:Literal['BRep','envelope']
    volume_mm3:float|None=None
    message:str
