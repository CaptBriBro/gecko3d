"""Explicit, bounded simulation models. No user-authored SPICE directives."""
from typing import Literal
from pydantic import Field, model_validator
from .models import Model, Project

class SpiceElement(Model):
    instance_id: str
    kind: Literal['resistor','voltage','current','capacitor','inductor','diode','npn','pnp']
    positive_pin: str
    negative_pin: str
    base_pin: str | None = None
    value: float = Field(ge=-1e12,le=1e12)
    ac_magnitude: float = Field(default=0,ge=0,le=1e6)
    ac_phase_deg: float = Field(default=0,ge=-360,le=360)
    emission: float = Field(default=1,ge=.5,le=10)
    beta: float = Field(default=100,ge=1,le=1e4)
    @model_validator(mode='after')
    def parameters(self):
        if self.positive_pin==self.negative_pin: raise ValueError('Pin distinti')
        if self.kind in ('npn','pnp'):
            if self.base_pin is None or self.base_pin in (self.positive_pin,self.negative_pin): raise ValueError('BJT: collettore, base, emettitore distinti')
        elif self.base_pin is not None: raise ValueError('Base solo per BJT')
        limits={'resistor':(1e-6,1e12),'capacitor':(1e-15,1e3),'inductor':(1e-12,1e6),'diode':(1e-30,1e-3),'npn':(1e-30,1e-3),'pnp':(1e-30,1e-3)}
        if self.kind in limits and not limits[self.kind][0]<=self.value<=limits[self.kind][1]: raise ValueError('Valore SI fuori intervallo per '+self.kind)
        if self.kind not in ('voltage','current') and (self.ac_magnitude or self.ac_phase_deg): raise ValueError('Eccitazione AC solo per sorgenti')
        return self

class SpiceRecipe(Model):
    ground_net_id: str
    elements: list[SpiceElement] = Field(min_length=1,max_length=100)
    analysis: Literal['dc','ac','transient']='dc'
    f_start: float=Field(default=10,ge=1e-6,le=1e12)
    f_stop: float=Field(default=10000,ge=1e-6,le=1e12)
    dt: float=Field(default=.0001,ge=1e-12,le=1000)
    steps: int=Field(default=100,ge=2,le=512)
    @model_validator(mode='after')
    def settings(self):
        if len({e.instance_id for e in self.elements})!=len(self.elements): raise ValueError('Modelli duplicati')
        if self.analysis=='ac' and self.f_stop<=self.f_start: raise ValueError('Frequenza finale maggiore di iniziale')
        return self

class SpiceRequest(Model):
    project: Project
    recipe: SpiceRecipe
