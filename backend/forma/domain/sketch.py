"""Bounded, serializable constraints on closed polygon vertices/edges."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class SketchConstraint(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    kind: Literal['fix','horizontal','vertical','length','parallel','perpendicular','equal','angle','distance']
    a: int = Field(ge=0, le=31)
    b: int | None = Field(default=None, ge=0, le=31)
    value: float | None = Field(default=None, ge=-20000, le=20000)
    point: tuple[float,float] | None = None

    @model_validator(mode='after')
    def arguments(self):
        pair=self.kind in ('parallel','perpendicular','equal','angle','distance')
        scalar=self.kind in ('length','angle','distance')
        if pair != (self.b is not None) or (pair and self.a==self.b):
            raise ValueError('Indici del vincolo non validi')
        if scalar != (self.value is not None) or (self.kind=='fix') != (self.point is not None):
            raise ValueError('Parametri del vincolo non validi')
        if self.kind in ('length','distance') and self.value<=0:
            raise ValueError('Quota positiva richiesta')
        if self.kind=='angle' and not -180<=self.value<=180:
            raise ValueError('Angolo in gradi fuori intervallo')
        if self.point is not None and any(not -10000<=v<=10000 for v in self.point):
            raise ValueError('Punto fisso fuori intervallo')
        return self

class SketchSolveRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    points: list[tuple[float,float]] = Field(min_length=3, max_length=32)
    constraints: list[SketchConstraint] = Field(default_factory=list, max_length=96)

class SketchSolveResult(BaseModel):
    points: list[tuple[float,float]]
    degrees_of_freedom: int
    rank: int
    max_residual: float
    fully_constrained: bool
