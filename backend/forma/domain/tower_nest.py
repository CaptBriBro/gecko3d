"""Bounded cylindrical nest prototype; dimensions in mm."""
from typing import Literal
from pydantic import Field
from .models import Model

class TowerChamber(Model):
    height: float=Field(ge=3,le=100)
    depth: float=Field(default=0,ge=0,le=75) # 0: retain nominal shaft
    rounding: float=Field(default=2,ge=0,le=12)
    start_angle: float=Field(default=0,ge=-360,le=360)
    sweep: float=Field(default=360,ge=90,le=360)

class TowerSidePort(Model):
    angle: float=Field(default=0,ge=-360,le=360)
    z: float=Field(ge=0,le=240) # measured from bottom of tube
    diameter: float=Field(default=8,ge=4,le=25)

class TowerNestSettings(Model):
    kind: Literal['tower_nest']='tower_nest'
    diameter: float=Field(default=80,ge=40,le=160)
    tube_height: float=Field(default=120,ge=40,le=240)
    tube_wall: float=Field(default=2,ge=1,le=5)
    base_height: float=Field(default=10,ge=6,le=25)
    base_margin: float=Field(default=6,ge=3,le=20)
    seat_depth: float=Field(default=3,ge=1,le=8)
    lid_thickness: float=Field(default=4,ge=2,le=10)
    clearance: float=Field(default=.25,ge=.1,le=.8)
    top_chamber_height: float=Field(default=8,ge=3,le=30)
    core_style: Literal['shelves','organic']='shelves'
    organic_chambers: list[TowerChamber]=Field(default_factory=list,max_length=15)
    side_ports: list[TowerSidePort]=Field(default_factory=list,max_length=8)
    chamber_rounding: float=Field(default=2,ge=0,le=12)
    passage_twist: float=Field(default=180,ge=-360,le=360)
    levels: int=Field(default=7,ge=2,le=16)
    shelf_thickness: float=Field(default=3,ge=1.5,le=8)
    shaft_diameter: float=Field(default=14,ge=6,le=35)
    passage_diameter: float=Field(default=12,ge=4,le=30)
    passage_offset: float=Field(default=24,ge=5,le=70)
    top_port: bool=True
    top_plug: bool=True
    top_port_diameter: float=Field(default=12,ge=4,le=35)
    top_port_wall: float=Field(default=2,ge=1.5,le=5)
    top_port_height: float=Field(default=10,ge=4,le=30)
    top_port_x: float=Field(default=0,ge=-60,le=60)
    top_port_y: float=Field(default=0,ge=-60,le=60)
    bottom_port: bool=False
    bottom_port_diameter: float=Field(default=10,ge=4,le=35)
    bottom_port_x: float=Field(default=24,ge=-70,le=70)
    bottom_port_y: float=Field(default=0,ge=-70,le=70)
    layout: Literal['assembly','print','exploded']='assembly'
