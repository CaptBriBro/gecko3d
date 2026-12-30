"""World-space rigid pose of one complete physical electronics unit."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field
from math import radians
from .rigid import euler_matrix, apply

Coord = Annotated[float, Field(ge=-1000, le=1000)]
Angle = Annotated[float, Field(ge=-360, le=360)]

class PackagePose(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    pivot: tuple[Coord, Coord, Coord] = (0,0,0)
    rotation: tuple[Angle, Angle, Angle] = (0,0,0)
    translation: tuple[Coord, Coord, Coord] = (0,0,0)

    def matrix(self):
        return euler_matrix(tuple(radians(a) for a in self.rotation))

    def point(self, point):
        return tuple(a+b+c for a,b,c in zip(self.pivot,self.translation,apply(self.matrix(),tuple(x-y for x,y in zip(point,self.pivot)))))

    def direction(self, vector):
        return apply(self.matrix(),vector)


def unit_key(instance):
    return 'carrier:'+instance.carrier if instance.carrier else 'module:'+instance.id
