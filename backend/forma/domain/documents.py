"""Coordinates are fractions of the unrotated PDF page, top-left origin."""
from typing import Literal
from pydantic import Field, model_validator
from sqlmodel import SQLModel
from pydantic import ConfigDict

class DocumentModel(SQLModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class RegionBox(DocumentModel):
    x0:float=Field(ge=0,le=1)
    y0:float=Field(ge=0,le=1)
    x1:float=Field(ge=0,le=1)
    y1:float=Field(ge=0,le=1)
    @model_validator(mode='after')
    def ordered(self):
        if self.x1-self.x0<.005 or self.y1-self.y0<.005:raise ValueError('Area troppo piccola o invertita')
        return self

class PageRegion(RegionBox):
    page:int=Field(ge=1)
    kind:Literal['pinout','dimensions','electrical','other']='other'

class PageSelection(DocumentModel):
    pages:str=Field(default='',max_length=200)
    regions:list[PageRegion]=Field(default_factory=list,max_length=8)

class ExtractedTable(DocumentModel):
    box:RegionBox
    rows:list[list[str]]
    truncated:bool=False

class PagePreview(DocumentModel):
    filename:str
    sha256:str
    page:int
    page_count:int
    width:int
    height:int
    image:str
    text:str
    tables:list[ExtractedTable]
    warnings:list[str]
