"""Ordered outer loop and optional inner loops, with stable entity identifiers and strict DTOs."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Coord = Annotated[float, Field(ge=-10000, le=10000)]
Radius = Annotated[float, Field(ge=0.001, le=10000)]
Point = tuple[Coord, Coord]
Id = Annotated[str, Field(min_length=1, max_length=64)]

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

class Segment(Strict):
    kind: Literal['segment'] = 'segment'
    id: Id
    start: Point
    end: Point

class Arc(Strict):
    kind: Literal['arc'] = 'arc'
    id: Id
    center: Point
    radius: Radius
    start_angle: float = Field(ge=-3600, le=3600)
    sweep: float = Field(ge=-359.99, le=359.99)

    @model_validator(mode='after')
    def nonzero(self):
        if abs(self.sweep)<0.01: raise ValueError('Arco: apertura minima 0.01 gradi')
        return self

class SketchCircle(Strict):
    kind: Literal['circle'] = 'circle'
    id: Id
    center: Point
    radius: Radius

Entity = Annotated[Segment | Arc | SketchCircle, Field(discriminator='kind')]

class PointRef(Strict):
    entity: Id
    point: Literal['start','end','center']

class Coincident(Strict):
    kind: Literal['coincident'] = 'coincident'
    a: PointRef
    b: PointRef

class Tangent(Strict):
    kind: Literal['tangent'] = 'tangent'
    a: Id
    b: Id

class Fixed(Strict):
    kind: Literal['fix'] = 'fix'
    a: PointRef
    point: Point

class RadiusConstraint(Strict):
    kind: Literal['radius'] = 'radius'
    a: Id
    value: Radius

class LengthConstraint(Strict):
    kind: Literal['length'] = 'length'
    a: Id
    value: Annotated[float, Field(ge=0.001, le=20000)]

class AxisConstraint(Strict):
    kind: Literal['horizontal','vertical']
    a: Id

Constraint = Annotated[Coincident | Tangent | Fixed | RadiusConstraint | LengthConstraint | AxisConstraint, Field(discriminator='kind')]

class MixedProfile(Strict):
    kind: Literal['mixed'] = 'mixed'
    entities: list[Entity] = Field(min_length=1, max_length=24)
    holes: list[Annotated[list[Entity], Field(min_length=1, max_length=24)]] = Field(default_factory=list, max_length=8)
    constraints: list[Constraint] = Field(default_factory=list, max_length=72)

    @model_validator(mode='after')
    def references(self):
        loops=[self.entities,*self.holes]
        all_entities=[e for loop in loops for e in loop]
        if len(all_entities)>24: raise ValueError('Massimo 24 entità complessive')
        es={e.id:e for e in all_entities}
        if len(es)!=len(all_entities): raise ValueError('ID entità duplicato')
        pairs=set()
        for loop in loops:
            if any(isinstance(e,SketchCircle) for e in loop):
                if len(loop)!=1: raise ValueError('Una circonferenza completa deve essere un contorno autonomo')
            elif len(loop)<2: raise ValueError('Contorno misto: almeno due entità')
            pairs.update((e.id,loop[(i+1)%len(loop)].id) for i,e in enumerate(loop))
        def get(key):
            if key not in es: raise ValueError('Entità del vincolo inesistente')
            return es[key]
        def point(ref):
            e=get(ref.entity)
            if (ref.point=='center' and isinstance(e,Segment)) or (ref.point!='center' and isinstance(e,SketchCircle)):
                raise ValueError('Punto incompatibile con entità')
        for c in self.constraints:
            if isinstance(c,(Coincident,Fixed)):
                point(c.a)
                if isinstance(c,Coincident):
                    point(c.b)
                    if c.a==c.b: raise ValueError('Coincidenza con se stesso')
            elif isinstance(c,Tangent):
                get(c.a);get(c.b)
                if c.a==c.b or (c.a,c.b) not in pairs: raise ValueError('Tangenza: coppia consecutiva orientata richiesta')
            elif isinstance(c,RadiusConstraint):
                if isinstance(get(c.a),Segment): raise ValueError('Raggio richiede arco o cerchio')
            elif not isinstance(get(c.a),Segment): raise ValueError('Vincolo richiede segmento')
        return self

class MixedSolveResult(Strict):
    entities: list[Entity]
    holes: list[list[Entity]] = Field(default_factory=list)
    degrees_of_freedom: int
    rank: int
    max_residual: float
    fully_constrained: bool
