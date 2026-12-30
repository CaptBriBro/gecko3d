"""Reusable component design specifications; millimetres, centered XY, bottom Z=0."""
from typing import Literal
from pydantic import Field, model_validator
from sqlmodel import SQLModel
from .assets import AssetModel

class DatasheetAsset(AssetModel):
    sha256:str=Field(pattern=r'^[a-f0-9]{64}$')
    filename:str=Field(min_length=1,max_length=200)
    pages:int=Field(ge=1)
    size:int=Field(gt=0)

class Keepout(AssetModel):
    name:str=Field(min_length=1,max_length=100)
    kind:Literal['antenna','mechanical','other']='antenna'
    x:float=Field(default=0,ge=-500,le=500)
    y:float=Field(default=0,ge=-500,le=500)
    width:float=Field(gt=0,le=500)
    length:float=Field(gt=0,le=500)
    bottom:float=Field(default=0,ge=-100,le=200)
    height:float=Field(gt=0,le=200)

class PackageBlock(AssetModel):
    name:str=Field(min_length=1,max_length=100)
    kind:Literal['box','cylinder']='box'
    x:float=0
    y:float=0
    bottom:float=Field(default=1,ge=0,le=200)
    width:float=Field(gt=0,le=500)
    length:float=Field(gt=0,le=500)
    height:float=Field(gt=0,le=200)
    @model_validator(mode='after')
    def circle(self):
        if self.kind=='cylinder' and abs(self.width-self.length)>1e-6:raise ValueError('Cilindro: larghezza e lunghezza devono coincidere')
        return self

class PackageRecipe(AssetModel):
    blocks:list[PackageBlock]=Field(default_factory=list,max_length=40)
    port_depth:float=Field(default=1.5,gt=0,le=20)
    include_ports:bool=True

class PadArray(AssetModel):
    pattern:Literal['single','dual','grid']='dual'
    count:int=Field(default=8,ge=1,le=200)
    columns:int=Field(default=2,ge=1,le=50)
    pitch:float=Field(default=2.54,gt=0,le=50)
    row_spacing:float=Field(default=15.24,gt=0,le=500)
    kind:Literal['thru_hole','smd']='thru_hole'
    shape:Literal['circle','rect']='circle'
    width:float=Field(default=1.6,gt=0,le=20)
    length:float=Field(default=1.6,gt=0,le=20)
    drill:float=Field(default=.8,gt=0,le=20)
    side:Literal['front','back']='front'
    @model_validator(mode='after')
    def valid(self):
        if self.pattern=='dual' and self.count%2:raise ValueError('Due file: numero di pad pari')
        if self.pattern=='grid' and self.count%self.columns:raise ValueError('Griglia: numero di pad divisibile per colonne')
        if self.shape=='circle' and abs(self.width-self.length)>1e-6:raise ValueError('Pad circolare: diametri uguali')
        if self.kind=='thru_hole' and self.drill>=min(self.width,self.length):raise ValueError('Foro maggiore o uguale al pad')
        return self
