"""General framed panel enclosure; lengths in millimetres."""
from typing import Literal
from pydantic import Field
from .models import Model
from .xyz_ports import VerticalPort
from .nest import SideRail

class OutworldPort(Model):
    side: Literal['left','right','top','bottom']='right'
    offset: float=Field(default=0,ge=-150,le=150)
    z: float=Field(default=12,ge=0,le=100)
    diameter: float=Field(default=10,ge=4,le=35)

class OutworldSettings(Model):
    kind: Literal['modular_outworld']='modular_outworld'
    width: float=Field(default=120,ge=50,le=300)
    length: float=Field(default=100,ge=50,le=300)
    height: float=Field(default=80,ge=35,le=250) # underside of top frame
    base_height: float=Field(default=24,ge=8,le=70)
    floor: float=Field(default=3,ge=1.5,le=10)
    rim: float=Field(default=10,ge=6,le=25)
    corner_radius: float=Field(default=4,ge=0,le=12)
    panel_thickness: float=Field(default=3,ge=1,le=8)
    clearance: float=Field(default=.25,ge=.1,le=.8)
    seat_depth: float=Field(default=3,ge=1,le=8)
    roof_thickness: float=Field(default=9,ge=4,le=20)
    hatch_thickness: float=Field(default=2.5,ge=1,le=8)
    hatch_overlap: float=Field(default=2,ge=1,le=8)
    hatch_grip: float=Field(default=5,ge=0,le=15)
    screw_diameter: float=Field(default=3.2,ge=1.5,le=6)
    pilot_diameter: float=Field(default=2.2,ge=1,le=5)
    pilot_depth: float=Field(default=5,ge=2,le=15)
    side_ports: list[OutworldPort]=Field(default_factory=list,max_length=8)
    side_rails: list[SideRail]=Field(default_factory=list,max_length=8)
    vertical_ports: list[VerticalPort]=Field(default_factory=list,max_length=8)
    vent_count: int=Field(default=0,ge=0,le=24)
    vent_width: float=Field(default=1,ge=.5,le=5)
    vent_length: float=Field(default=15,ge=3,le=100)
    vent_pitch: float=Field(default=3,ge=1,le=15)
    vent_x: float=Field(default=0,ge=-150,le=150)
    vent_y: float=Field(default=0,ge=-150,le=150)
    layout: Literal['assembly','exploded','print']='assembly'
