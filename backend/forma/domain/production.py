"""Manufacturing and explicitly declared electrical simulation recipes."""
from typing import Literal
from pydantic import Field, model_validator
from .models import Model, Project
from .hybrid import HybridRecipe
from .prototyping import PrototypeRecipe
from .hybrid_spatial import HybridSpatialSettings

class ProductionRequest(Model):
    project: Project
    recipe: HybridRecipe | PrototypeRecipe
    spatial: HybridSpatialSettings | None = None
    slack: float = Field(default=.15,ge=0,le=1)
    allowance_mm: float = Field(default=5,ge=0,le=100) # extra at each end
    @model_validator(mode='after')
    def mode(self):
        if self.spatial is not None and not isinstance(self.recipe,HybridRecipe):
            raise ValueError('Studio spaziale disponibile per ricetta ibrida')
        if isinstance(self.recipe,PrototypeRecipe) and any(b.kind=='terminal_block' for b in self.recipe.boards):
            raise ValueError('Carrier espliciti richiedono ricetta ibrida')
        return self

class DCElement(Model):
    instance_id: str
    kind: Literal['resistor','voltage','current']
    positive_pin: str
    negative_pin: str
    value: float = Field(ge=-1e12,le=1e12)
    @model_validator(mode='after')
    def check_value(self):
        if self.positive_pin==self.negative_pin:raise ValueError('Pin positivo e negativo distinti')
        if self.kind=='resistor' and not 1e-6<=self.value<=1e12:raise ValueError('Resistenza in ohm: 1e-6–1e12')
        return self

class DCRecipe(Model):
    ground_net_id: str
    elements: list[DCElement] = Field(min_length=1,max_length=200)
    @model_validator(mode='after')
    def unique(self):
        if len({e.instance_id for e in self.elements})!=len(self.elements):raise ValueError('Un modello per istanza')
        return self

class DCRequest(Model):
    project: Project
    recipe: DCRecipe
