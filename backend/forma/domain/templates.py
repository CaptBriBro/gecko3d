"""Versioned, serializable definitions: numeric parameters bound to CAD recipe fields."""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .parametric import ParametricModel
from .formulas import Formulas

Name = Annotated[str, Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,79}$')]
Identifier = Annotated[str, Field(min_length=1,max_length=100)]
Vec = tuple[float,float,float]
Values = Annotated[dict[Name,float], Field(max_length=100)]
Bindings = Annotated[dict[Name,list[Annotated[str,Field(min_length=1,max_length=160)]]],Field(max_length=100)]

class TemplateDefinition(ParametricModel):
    id: Identifier
    name: Name
    version: Literal[1] = 1
    body: dict
    bindings: Bindings
    formulas: Formulas = Field(default_factory=dict)
    @model_validator(mode='after')
    def limits(self):
        if any(not 1<=len(v)<=40 for v in self.bindings.values()):raise ValueError('Ogni parametro richiede 1–40 campi')
        if len({p for paths in self.bindings.values() for p in paths})!=sum(map(len,self.bindings.values())):raise ValueError('Un campo non può appartenere a due parametri')
        return self

class DefineTemplate(ParametricModel):
    kind: Literal['define'] = 'define'
    object_id: Identifier
    name: Name
    bindings: Bindings | None = None
    formulas: Formulas = Field(default_factory=dict)

class InstantiateTemplate(ParametricModel):
    kind: Literal['instantiate'] = 'instantiate'
    template: Identifier
    values: Values = Field(default_factory=dict)
    name: str | None = Field(default=None,min_length=1,max_length=150)
    location: Vec = (0,0,0)
    rotation: Vec | None = None

class ModifyInstance(ParametricModel):
    kind: Literal['modify'] = 'modify'
    object_id: Identifier
    values: Values = Field(default_factory=dict)

class CopyInstance(ParametricModel):
    kind: Literal['copy'] = 'copy'
    object_id: Identifier
    values: Values = Field(default_factory=dict)
    name: str | None = Field(default=None,min_length=1,max_length=150)
    location: Vec | None = None

class DetachInstance(ParametricModel):
    kind: Literal['detach'] = 'detach'
    object_id: Identifier

class ImportTemplate(ParametricModel):
    kind: Literal['import'] = 'import'
    definition: TemplateDefinition

from .assembly_classes import AssemblyCommands

TemplateCommand = Annotated[AssemblyCommands|DefineTemplate|InstantiateTemplate|ModifyInstance|CopyInstance|DetachInstance|ImportTemplate,Field(discriminator='kind')]
