"""Spatial study of an approved hybrid recipe. All lengths in mm, Z up."""
from pydantic import Field,model_validator
from typing import Literal
from .models import Model,Project
from .hybrid import HybridRecipe

class SupportPad(Model):
    board: str
    x: float=Field(ge=-1000,le=1000)
    y: float=Field(ge=-1000,le=1000)
    width: float=Field(default=4,ge=2,le=30)
    length: float=Field(default=4,ge=2,le=30)
    pilot_diameter: float=Field(default=0,ge=0,le=8)
    pilot_depth: float=Field(default=2,ge=.5,le=20)
    confirmed_hole: bool=False
    @model_validator(mode='after')
    def pilot(self):
        if self.pilot_diameter and (not self.confirmed_hole or min(self.width,self.length)-self.pilot_diameter<1.6):
            raise ValueError('Pilota: foro basetta confermato e bordo residuo ≥0,8 mm richiesti')
        return self

class CableOpening(Model):
    side: Literal['left','right','front','back']
    offset: float=Field(default=0,ge=-1000,le=1000)
    z: float=Field(ge=0,le=1000) # center above inside floor
    width: float=Field(default=8,ge=2,le=80)
    height: float=Field(default=6,ge=2,le=80)

class HybridSpatialSettings(Model):
    diameter: float=Field(default=1,gt=0,le=10)
    clearance: float=Field(default=.5,ge=0,le=10)
    bend_radius: float=Field(default=3,gt=0,le=30)
    max_length: float=Field(default=500,gt=0,le=3000)
    max_candidates: int=Field(default=800,ge=1,le=2000)
    max_bridge_span: float=Field(default=3,gt=0,le=5)
    bridge_diameter: float=Field(default=.6,gt=0,le=2)
    case_clearance: float=Field(default=3,ge=1,le=30)
    wall: float=Field(default=2,ge=1,le=12)
    floor: float=Field(default=2,ge=1,le=12)
    lid: float=Field(default=2,ge=1,le=12)
    max_outer: tuple[float,float,float]=(300,300,150)
    supports: list[SupportPad]=Field(default_factory=list,max_length=32)
    openings: list[CableOpening]=Field(default_factory=list,max_length=8)
    allow_unmodeled: bool=False
    @model_validator(mode='after')
    def dimensions(self):
        if self.bend_radius<=self.diameter/2:raise ValueError('Raggio curvatura maggiore del raggio del filo')
        if any(not 10<=v<=1000 for v in self.max_outer):raise ValueError('Limiti contenitore: 10–1000 mm')
        return self

class HybridSpatialRequest(Model):
    project: Project
    recipe: HybridRecipe
    settings: HybridSpatialSettings=Field(default_factory=HybridSpatialSettings)

class HybridSpatialApplyRequest(HybridSpatialRequest):
    snapshot: str=Field(pattern=r'^[0-9a-f]{64}$')
    confirmed: bool=False
