"""Village pieces of the scenery kit: paving, benches, street lamps, fountains and a whole square.

Sizes in mm; ``0`` = natural for the scale. The scale is the height of a person in the scene
(35 mm is about 1:50). See docs/SCENERY_KIT.md.
"""
from typing import Literal
from pydantic import Field, model_validator
from .models import Model

PavingShape = Literal['square', 'round', 'road', 'curve', 'cross', 'tee']
PavingPattern = Literal['cobble', 'slabs', 'herringbone', 'flagstone', 'fan', 'rings']
BenchStyle = Literal['slats', 'backless', 'stone']
LampStyle = Literal['single', 'double', 'wall']
FountainStyle = Literal['round', 'tiered', 'wall']


class Paving(Model):
    shape: PavingShape = 'square'
    pattern: PavingPattern = 'cobble'
    width: float = Field(default=120, ge=20, le=900)      # square: side; round: diameter; roads: width of the road
    depth: float = Field(default=120, ge=20, le=900)      # square: other side; roads: length
    radius: float = Field(default=100, ge=20, le=900)     # of the middle of a curve
    angle: float = Field(default=90, ge=15, le=180)       # of a curve
    thickness: float = Field(default=4, ge=2, le=30)      # up to the walking surface
    relief: float = Field(default=.7, ge=.3, le=3)        # depth of the joints between stones
    stone: float = Field(default=0, ge=0, le=80)          # size of the stones, 0 = natural for the scale
    joint: float = Field(default=.6, ge=.4, le=4)         # width of the joints
    wear: float = Field(default=.4, ge=0, le=1)           # uneven stones
    kerb: bool = False
    kerb_width: float = Field(default=0, ge=0, le=40)     # 0 = natural for the scale
    kerb_height: float = Field(default=0, ge=0, le=20)
    keys: bool = True                                     # sockets below for the keys that join the pieces
    seed: int = Field(default=1, ge=0, le=999999)


class Bench(Model):
    style: BenchStyle = 'slats'
    length: float = Field(default=0, ge=0, le=300)


class Lamp(Model):
    style: LampStyle = 'single'
    height: float = Field(default=0, ge=0, le=400)        # of a wall lamp: how far it reaches
    led: Literal['none', '3', '5'] = '3'                  # LED body in mm: seat, wire channel and exit
    lantern: float = Field(default=0, ge=0, le=60)        # width of the lantern


class Fountain(Model):
    style: FountainStyle = 'round'
    width: float = Field(default=0, ge=0, le=400)
    sides: Literal[0, 6, 8, 12] = 0                       # 0 = round
    tiers: int = Field(default=2, ge=1, le=3)             # upper bowls of a tiered fountain
    tube: float = Field(default=0, ge=0, le=20)           # outer diameter of the pump tube, 0 = none
    led: Literal['none', '3', '5'] = 'none'               # seat under the floor of the basin
    water: bool = False                                   # water surface as a separate part


class Village(Model):
    plaza: Literal['square', 'round'] = 'square'
    size: float = Field(default=0, ge=0, le=900)          # 0 = just enough for what is in it
    pattern: PavingPattern = 'rings'
    kerb: bool = True
    fountain: bool = True
    benches: int = Field(default=4, ge=0, le=12)
    lamps: int = Field(default=4, ge=0, le=12)
    trees: int = Field(default=4, ge=0, le=16)
    roads: int = Field(default=0, ge=0, le=4)             # leaving from the sides of a square plaza
    seed: int = Field(default=1, ge=0, le=999999)

    @model_validator(mode='after')
    def roads_need_sides(self):
        if self.roads and self.plaza == 'round':
            raise ValueError('Le strade si attaccano ai lati dritti: per averle scegli la piazza quadrata.')
        return self
