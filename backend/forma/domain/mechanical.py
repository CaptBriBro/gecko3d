from .fastener_kits import GasketFlangeSettings, PortPlugSettings, RetainingFrameSettings
from .accessories import VentGrilleSettings, TubeHolderSettings, SensorBezelSettings
from .xyz_ports import VerticalPort, TubeAdapterSettings
from .face import SideCartridge
from .door_cartridge import DoorCartridgeSettings
from .nest_connector import NestConnectorSettings, JointKeySettings
from .tower_nest import TowerNestSettings
from .track import TrackSettings, TrackSupportSettings, TrackVehicleSettings, TrackLayoutSettings
from .castle import CastleBrickSettings, CastleStructureSettings, CastleLayoutSettings
from .fit_coupon import FitCouponSettings
from .terrarium import TerrariumSettings
from .scenery import ScenerySettings
from .robot import RobotSettings
from .outworld import OutworldSettings
from .nest import NestSettings, SideRail
"""Shared, bounded mechanical commands for UI, scripting and structured AI."""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .models import Model, Project
from .joints import JointSettings
from .access import HatchSettings,PortalSettings,FastenerSettings,MountHatchSettings,CoupleBoxesSettings,FaceFastenerSettings,FaceHatchSettings,FaceCartridgeSettings,FaceOpeningSettings,FaceGridSettings,FaceJointSettings,FaceUpdateSettings,FaceRemoveSettings,FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings

Positive = Annotated[float, Field(gt=0, le=1000)]
class ShaftSettings(Model):
    bore_shape: Literal['round','d','double_d','square','hex','keyed','spline'] = 'round'
    bore_flat_depth: float = Field(default=1,gt=0,le=1000)
    bore_clearance: float = Field(default=0,ge=0,le=2)
    bore_angle: float = Field(default=0,ge=-360,le=360)
    bore_key_width: float = Field(default=2,gt=0,le=30)
    bore_key_depth: float = Field(default=1,gt=0,le=15)
    bore_spline_count: int = Field(default=6,ge=3,le=16)
    @model_validator(mode='after')
    def shaft_fit(self):
        if self.bore_shape=='d' and self.bore_flat_depth>=self.bore:raise ValueError('Spianatura D deve essere minore del diametro')
        if self.bore_shape=='double_d' and self.bore_flat_depth>=self.bore/2:raise ValueError('Doppia D: spianatura minore del raggio')
        if self.style in ('linear_actuator','motor_kit','rack','lead_screw','bearing_mount','toothed_belt','worm_pair') and (self.bore_shape!='round' or self.bore_clearance):raise ValueError('Profilo albero disponibile sulle ruote e pulegge, non su questo stile')
        return self
class GearSettings(ShaftSettings):
    kind: Literal['gear'] = 'gear'
    style: Literal['spur','rack','pair'] = 'spur'
    teeth: int = Field(default=24,ge=12,le=48)
    driven_teeth: int = Field(default=18,ge=12,le=48)
    module: float = Field(default=1,ge=.5,le=5)
    pressure_angle: float = Field(default=20,ge=14.5,le=25)
    thickness: Positive = 5
    bore: Positive = 5
    backlash: float = Field(default=.15,ge=0,le=1)
class MotorMountSettings(Model):
    kind: Literal['motor_mount'] = 'motor_mount'
    motor_type: Literal['servo','stepper','linear'] = 'stepper'
    width: Positive = 42
    length: Positive = 42
    thickness: Positive = 4
    hole_spacing_x: Positive = 31
    hole_spacing_y: Positive = 31
    hole_diameter: Positive = 3.4
    center_opening: Positive = 22
class DriveSettings(ShaftSettings):
    kind: Literal['drive'] = 'drive'
    style: Literal['helical','bevel','rack_pinion','pulley_pair','timing_pulley','linear_actuator','motor_kit','planetary','shaft_adapter','lead_screw','clamp_hub','bearing_mount','toothed_belt','worm_pair'] = 'rack_pinion'
    teeth: int = Field(default=20,ge=12,le=32)
    driven_teeth: int = Field(default=24,ge=12,le=48)
    module: float = Field(default=1,ge=.5,le=3)
    pressure_angle: float = Field(default=20,ge=14.5,le=25)
    thickness: float = Field(default=5,ge=3,le=20)
    bore: float = Field(default=5,ge=1,le=30)
    backlash: float = Field(default=.25,ge=.05,le=1)
    drive_angle: float = Field(default=0,ge=-3600,le=3600)
    secondary_bore: float = Field(default=6,ge=1,le=30)
    secondary_shape: Literal['round','d','double_d','square','hex','keyed','spline'] = 'd'
    secondary_flat_depth: float = Field(default=1,gt=0,le=30)
    socket_depth: float = Field(default=6,ge=2,le=30)
    set_screw_diameter: float = Field(default=0,ge=0,le=6)
    thread_pitch: float = Field(default=3,ge=1.5,le=8)
    thread_depth: float = Field(default=.8,ge=.3,le=3)
    thread_profile: Literal['triangle','trapezoid'] = 'triangle'
    clamp_gap: float = Field(default=1.2,ge=.5,le=5)
    clamp_screw: float = Field(default=3.2,ge=1.5,le=8)
    bearing_outer: float = Field(default=22,ge=5,le=100)
    bearing_inner: float = Field(default=8,ge=2,le=80)
    bearing_height: float = Field(default=7,ge=2,le=30)
    bearing_backing: float = Field(default=3,ge=1.5,le=15)
    bearing_retainer: float = Field(default=0,ge=0,le=10)
    belt_teeth: int = Field(default=52,ge=30,le=100)
    bearing_clearance: float = Field(default=.15,ge=0,le=1)
    timing_pitch: float = Field(default=3,ge=2,le=8)
    timing_depth: float = Field(default=.8,ge=.4,le=2)
    planet_teeth: int = Field(default=16,ge=12,le=24)
    helix_angle: float = Field(default=20,ge=-35,le=35)
    top_scale: float = Field(default=.65,ge=.4,le=.95)
    center_distance: float = Field(default=45,ge=10,le=300)
    belt_thickness: float = Field(default=1.5,ge=.5,le=4)
    clearance: float = Field(default=.25,ge=.1,le=1)
    stroke: float = Field(default=30,ge=5,le=150)
    travel: float = Field(default=10,ge=0,le=150)
    motor_type: Literal['servo','stepper','linear'] = 'stepper'
    width: Positive = 42
    length: Positive = 42
    hole_spacing_x: Positive = 31
    hole_spacing_y: Positive = 31
    hole_diameter: Positive = 3.4
    center_opening: Positive = 22
    motor_depth: float = Field(default=35,ge=5,le=150)
    layout: Literal['assembly','print'] = 'assembly'
    @model_validator(mode='after')
    def fit(self):
        if self.drive_angle and self.style!='rack_pinion':raise ValueError('Angolo di comando disponibile solo per pignone-cremagliera')
        if self.style in ('linear_actuator','lead_screw') and self.travel>self.stroke:raise ValueError('Corsa fuori limite')
        if self.style=='lead_screw' and (self.stroke+self.thickness)/self.thread_pitch>14:raise ValueError('Massimo 14 spire di corsa utile e dado per il prototipo')
        if self.style=='motor_kit' and self.bore>=self.center_opening:raise ValueError('Albero troppo grande per la flangia')
        return self
class IrisSettings(Model):
    kind: Literal['iris'] = 'iris'
    outer_diameter: float = Field(default=80,ge=30,le=240)
    aperture: float = Field(default=40,ge=10,le=160)
    blades: int = Field(default=6,ge=4,le=10)
    plate_thickness: float = Field(default=3,ge=1,le=8)
    blade_thickness: float = Field(default=1,ge=.5,le=3)
    pivot_diameter: float = Field(default=2.5,ge=1.5,le=5)
    clearance: float = Field(default=.25,ge=.1,le=1)
    driver_travel: float = Field(default=18,ge=5,le=35)
    blade_swing: float = Field(default=50,ge=15,le=75)
    actuation: float = Field(default=0,ge=0,le=1)
    drive_post_diameter: float = Field(default=0,ge=0,le=12)
    drive_post_height: float = Field(default=7,ge=2,le=30)
    servo_linkage: bool = False
    servo_offset: float = Field(default=30,ge=15,le=100)
    servo_crank: float = Field(default=12,ge=5,le=40)
    servo_link_length: float = Field(default=0,ge=0,le=200)
    servo_width: float = Field(default=20,ge=8,le=60)
    servo_length: float = Field(default=12,ge=8,le=60)
    servo_depth: float = Field(default=20,ge=5,le=80)
    servo_shaft_diameter: float = Field(default=4,ge=1.5,le=10)
    servo_shaft_shape: Literal['round','d'] = 'round'
    servo_flat_depth: float = Field(default=1,gt=0,le=5)
    servo_angle_limit: float = Field(default=120,ge=15,le=180)
    blade_profile: Literal['classic','curved'] = 'classic'
    layout: Literal['print','assembly','exploded'] = 'print'
    replace_group: str | None = Field(default=None,max_length=100)
    @model_validator(mode='after')
    def fit(self):
        if self.servo_linkage and self.servo_shaft_shape=='d' and self.servo_flat_depth>=self.servo_shaft_diameter:raise ValueError('Spianatura albero servo eccessiva')
        if self.servo_linkage and not self.drive_post_diameter:raise ValueError('Azionamento servo: definire diametro presa disco')
        if self.outer_diameter-self.aperture<4*self.pivot_diameter+8:raise ValueError('Corona iride troppo stretta.')
        return self
class SplitSettings(Model):
    kind: Literal['split'] = 'split'
    object_id: str
    bed_x: Positive = 220
    bed_y: Positive = 220
    bed_z: Positive = 250
    margin: float = Field(default=2,ge=0,le=20)
    pin_diameter: float = Field(default=4,ge=2,le=12)
    pin_depth: float = Field(default=5,ge=2,le=20)
    clearance: float = Field(default=.25,ge=.1,le=1)
    pins_per_seam: int = Field(default=2,ge=1,le=4)
class BoxClosureSettings(Model):
    lid_countersink_diameter: float=Field(default=0,ge=0,le=15)
    lid_countersink_depth: float=Field(default=1,ge=.2,le=8)
    seal_width: float=Field(default=0,ge=0,le=12)
    seal_inset: float=Field(default=3,ge=1,le=40)
    seal_depth: float=Field(default=1,ge=.5,le=8)
    seal_clearance: float=Field(default=.1,ge=0,le=.8)
    kind: Literal['box_closure'] = 'box_closure'
    side_rails: list[SideRail] | None=Field(default=None,max_length=8)
    vertical_ports: list[VerticalPort] | None=Field(default=None,max_length=8)
    side_cartridges: list[SideCartridge] | None=Field(default=None,max_length=4)
    style: Literal['snap','hinge','recess','slide','flange','recess_adjustable','panel_frame'] = 'snap'
    width: float = Field(default=60,ge=25,le=300)
    length: float = Field(default=44,ge=25,le=300)
    height: float = Field(default=24,ge=10,le=200)
    wall: float = Field(default=2.4,ge=1.6,le=10)
    floor: float = Field(default=2,ge=1,le=10)
    lid: float = Field(default=2.4,ge=1.2,le=10)
    clearance: float = Field(default=.25,ge=.1,le=1)
    corner_radius: float=Field(default=0,ge=0,le=100)
    inner_corner_radius: float=Field(default=-1,ge=-1,le=100)
    lid_recess_depth: float=Field(default=-1,ge=-1,le=30)
    lid_rim: float=Field(default=1.2,ge=.8,le=12)
    lid_fit_clearance: float=Field(default=.25,ge=.1,le=2)
    lid_support_thickness: float=Field(default=4,ge=1,le=15)
    panel_thickness: float=Field(default=2,ge=.5,le=10)
    panel_fit_clearance: float=Field(default=-1,ge=-1,le=2)
    panel_inset: float=Field(default=10,ge=2,le=35)
    panel_gap: float=Field(default=0,ge=0,le=2)
    panel_support_overlap: float=Field(default=1.5,ge=.8,le=10)
    frame_width: float=Field(default=14,ge=2,le=40)
    frame_holes: list[tuple[float,float]] | None=Field(default=None,max_length=12)
    frame_screw_count: int=Field(default=2,ge=0,le=6)
    frame_screw_diameter: float=Field(default=3.2,ge=1,le=8)
    frame_pilot_diameter: float=Field(default=2.2,ge=.8,le=6)
    frame_pilot_depth: float=Field(default=2,ge=.8,le=10)
    frame_screw_edge: float=Field(default=12,ge=3,le=60)
    beam_length: float = Field(default=12,ge=6,le=40)
    beam_thickness: float = Field(default=1.5,ge=.8,le=4)
    beam_width: float = Field(default=10,ge=4,le=30)
    hook_depth: float = Field(default=.8,ge=.3,le=2)
    pin_diameter: float = Field(default=3,ge=1.5,le=8)
    flange_x: float = Field(default=8,ge=2,le=40)
    flange_y: float = Field(default=8,ge=2,le=40)
    flange_thickness: float = Field(default=3,ge=1,le=20)
    flange_hole_diameter: float = Field(default=3.4,ge=.5,le=15)
    flange_edge_distance: float = Field(default=4,ge=.5,le=40)
    flange_corner_distance: float = Field(default=8,ge=.5,le=150)
    flange_front_count: int = Field(default=2,ge=0,le=12)
    flange_back_count: int = Field(default=2,ge=0,le=12)
    flange_left_count: int = Field(default=1,ge=0,le=12)
    flange_right_count: int = Field(default=1,ge=0,le=12)
    flange_holes: list[tuple[float,float]] | None = Field(default=None,max_length=48)
    layout: Literal['print','assembly','exploded'] = 'print'
    replace_group: str | None = Field(default=None,max_length=100)
    @model_validator(mode='after')
    def fit(self):
        if min(self.width,self.length)-2*self.wall<8 or self.height-self.floor<3:
            raise ValueError('Dimensioni interne insufficienti')
        return self
class JointCommand(Model):
    kind: Literal['joint'] = 'joint'
    settings: JointSettings
from .parametric import AdvancedFeature, OrientedExtrusion
from .face import FacePick

class AdvancedCadSettings(Model):
    kind: Literal['advanced_cad'] = 'advanced_cad'
    object_id: str = Field(min_length=1,max_length=100)
    feature: AdvancedFeature
    face: FacePick | None = None

    @model_validator(mode='after')
    def face_selection(self):
        if self.face is not None and (not isinstance(self.feature,OrientedExtrusion) or self.feature.face_reference is not None):
            raise ValueError('Selezione faccia disponibile solo per estrusione orientata senza riferimento già definito')
        if self.face is None and isinstance(self.feature,OrientedExtrusion) and self.feature.face_reference is not None:
            raise ValueError('Selezionare la faccia reale anziché fornire un riferimento precalcolato')
        return self

    @model_validator(mode='before')
    @classmethod
    def stable_input(cls,data):
        if isinstance(data,dict) and isinstance(data.get('feature'),dict):
            return {**data,'feature':{**data['feature'],'id':'advanced-command'}}
        return data

from .sketch import SketchConstraint

class SketchUpdateSettings(Model):
    kind: Literal['sketch_update'] = 'sketch_update'
    object_id: str = Field(min_length=1,max_length=100)
    constraints: list[SketchConstraint] = Field(max_length=96)

from .mixed_sketch import MixedProfile

class MixedSketchUpdateSettings(Model):
    kind: Literal['mixed_sketch_update'] = 'mixed_sketch_update'
    object_id: str = Field(min_length=1,max_length=100)
    profile: MixedProfile

class FaceRebindTarget(Model):
    object_id: str = Field(min_length=1,max_length=100)
    feature_id: str = Field(min_length=1,max_length=100)

class FaceRebindRequest(FaceRebindTarget):
    project: Project

class FaceRebindSettings(FaceRebindTarget):
    kind: Literal['face_rebind'] = 'face_rebind'
    face: FacePick

MechanicalCommand = Annotated[RobotSettings|ScenerySettings|TerrariumSettings|FitCouponSettings|CastleBrickSettings|CastleStructureSettings|CastleLayoutSettings|TrackSettings|TrackSupportSettings|TrackVehicleSettings|TrackLayoutSettings|GasketFlangeSettings|PortPlugSettings|RetainingFrameSettings|VentGrilleSettings|TubeHolderSettings|SensorBezelSettings|OutworldSettings|TubeAdapterSettings|DoorCartridgeSettings|JointKeySettings|NestConnectorSettings|TowerNestSettings|NestSettings|FaceRebindSettings|MixedSketchUpdateSettings|SketchUpdateSettings|AdvancedCadSettings|GearSettings|DriveSettings|MotorMountSettings|IrisSettings|SplitSettings|BoxClosureSettings|HatchSettings|MountHatchSettings|PortalSettings|CoupleBoxesSettings|FastenerSettings|FaceFastenerSettings|FaceHatchSettings|FaceCartridgeSettings|FaceOpeningSettings|FaceGridSettings|FaceJointSettings|FaceUpdateSettings|FaceRemoveSettings|FaceCoupleSettings|FaceCoupleUpdateSettings|FaceCoupleRemoveSettings|JointCommand,Field(discriminator='kind')]
class MechanicalRequest(Model):
    project: Project
    command: MechanicalCommand
class IrisCurveSample(Model):
    actuation: float = Field(ge=0,le=1)
    area_mm2: float = Field(ge=0)
class MechanicalResult(Model):
    objects: list[dict]
    printable_ids: list[str]
    reference_ids: list[str] = Field(default_factory=list)
    warnings: list[str]
    joint_id: str | None = None
    iris_curve: list[IrisCurveSample] | None = None
class SplitPieceRecipe(Model):
    source_id: str
    source_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    bounds: tuple[float,float,float,float,float,float]
    holes: list[tuple[int,float,float,float,float,float]] = Field(default_factory=list,max_length=24)
    # axis, center x/y/z, diameter, total axial length
    @model_validator(mode='after')
    def valid(self):
        if any(self.bounds[i]>=self.bounds[i+3] for i in range(3)) or any(h[0] not in (0,1,2) or h[4]<=0 or h[5]<=0 for h in self.holes):raise ValueError('Ricetta sezionamento non valida')
        return self
