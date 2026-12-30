"""Bounded access kits and local +Z fastener machining commands, mm."""
from typing import Literal
from pydantic import Field
from .models import Model

from .face import FacePick, FastenerParameters, HatchParameters, OpeningParameters, GridParameters

class HatchSettings(HatchParameters):
    kind: Literal['sliding_hatch']='sliding_hatch'

class PortalSettings(Model):
    kind: Literal['box_portal']='box_portal'
    width_a: float=Field(default=45,ge=25,le=200)
    width_b: float=Field(default=40,ge=25,le=200)
    length: float=Field(default=48,ge=25,le=200)
    height: float=Field(default=32,ge=20,le=150)
    wall: float=Field(default=2.4,ge=1.6,le=6)
    corner_radius_a: float=Field(default=0,ge=0,le=100)
    corner_radius_b: float=Field(default=0,ge=0,le=100)
    inner_corner_radius_a: float=Field(default=-1,ge=-1,le=100)
    inner_corner_radius_b: float=Field(default=-1,ge=-1,le=100)
    opening_width: float=Field(default=24,ge=8,le=120)
    opening_height: float=Field(default=15,ge=8,le=100)
    overlap_depth: float=Field(default=7,ge=3,le=20)
    collar: float=Field(default=2.4,ge=1.6,le=6)
    clearance: float=Field(default=.25,ge=.1,le=1)
    locking: Literal['none','screw']='screw'
    layout: Literal['print','assembly','exploded']='assembly'

class FastenerSettings(FastenerParameters):
    kind: Literal['fastener']='fastener'
    object_id: str

class MountHatchSettings(HatchSettings):
    kind: Literal['mount_hatch']='mount_hatch'
    object_id: str
    x: float=Field(default=0,ge=-1000,le=1000)
    y: float=Field(default=0,ge=-1000,le=1000)

class CoupleBoxesSettings(PortalSettings):
    kind: Literal['couple_boxes']='couple_boxes'
    first_id: str
    second_id: str

class FaceFastenerSettings(FastenerParameters):
    kind: Literal['face_fastener']='face_fastener'
    object_id: str
    face: FacePick

class FaceHatchSettings(HatchParameters):
    kind: Literal['face_hatch']='face_hatch'
    object_id: str
    face: FacePick

from .face import MountedCartridgeParameters

class FaceCartridgeSettings(MountedCartridgeParameters):
    kind: Literal['face_cartridge']='face_cartridge'
    object_id: str
    face: FacePick

class FaceGridSettings(GridParameters):
    kind: Literal['face_grid']='face_grid'
    object_id: str
    face: FacePick

class FaceOpeningSettings(OpeningParameters):
    kind: Literal['face_opening']='face_opening'
    object_id: str
    face: FacePick

class FaceUpdateSettings(Model):
    kind: Literal['face_update']='face_update'
    object_id: str
    feature_id: str
    changes: dict[str,float|str|bool]=Field(max_length=25)

class FaceRemoveSettings(Model):
    kind: Literal['face_remove']='face_remove'
    object_id: str
    feature_id: str

from .face import CouplingParameters

class FaceJointSettings(CouplingParameters):
    kind: Literal['face_joint']='face_joint'
    object_id: str
    face: FacePick
    role: Literal['a','b']='a'
    mirror_x: bool = False
    mirror_y: bool = False

class FaceCoupleSettings(CouplingParameters):
    kind: Literal['face_couple']='face_couple'
    first_id: str
    second_id: str
    first_face: FacePick
    second_face: FacePick

class FaceCoupleUpdateSettings(Model):
    kind: Literal['face_couple_update']='face_couple_update'
    coupling_id: str
    changes: dict[str,float|str]=Field(default_factory=dict,max_length=20)

class FaceCoupleRemoveSettings(Model):
    kind: Literal['face_couple_remove']='face_couple_remove'
    coupling_id: str
