"""Reusable accessory recipes, millimetres. Nominal geometry only."""
from typing import Literal
from pydantic import Field
from .models import Model

class VentGrilleSettings(Model):
    kind: Literal['vent_grille']='vent_grille'
    retainer_thickness: float=Field(default=0,ge=0,le=12)
    width: float=Field(default=50,ge=15,le=150)
    length: float=Field(default=30,ge=15,le=150)
    thickness: float=Field(default=4,ge=2,le=12)
    rim: float=Field(default=9,ge=3,le=20)
    slot_count: int=Field(default=8,ge=1,le=24)
    slot_width: float=Field(default=2,ge=.5,le=10)
    mesh_depth: float=Field(default=1,ge=0,le=5)
    mesh_overlap: float=Field(default=1.5,ge=.8,le=5)
    mount_diameter: float=Field(default=3.2,ge=0,le=6)

class TubeHolderSettings(Model):
    kind: Literal['test_tube_holder']='test_tube_holder'
    tube_diameter: float=Field(default=16,ge=6,le=50)
    clearance: float=Field(default=.25,ge=.1,le=1)
    wall: float=Field(default=2.5,ge=1.5,le=8)
    height: float=Field(default=24,ge=6,le=80)
    base_thickness: float=Field(default=4,ge=2,le=12)
    flange_margin: float=Field(default=9,ge=3,le=20)
    outlet_diameter: float=Field(default=8,ge=0,le=35)
    mount_diameter: float=Field(default=3.2,ge=0,le=6)

class SensorBezelSettings(Model):
    kind: Literal['sensor_bezel']='sensor_bezel'
    device_width: float=Field(default=45,ge=10,le=120)
    device_length: float=Field(default=26,ge=10,le=120)
    window_width: float=Field(default=36,ge=4,le=120)
    window_length: float=Field(default=18,ge=4,le=120)
    thickness: float=Field(default=6,ge=2,le=20)
    seat_depth: float=Field(default=3,ge=.5,le=15)
    clearance: float=Field(default=.25,ge=.1,le=1)
    rim: float=Field(default=7,ge=3,le=20)
    mount_diameter: float=Field(default=3.2,ge=0,le=6)
