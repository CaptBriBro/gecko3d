from .xyz_ports import VerticalPort
from .face import SideCartridge
"""Modular nest settings, in mm. Opposite X ports, local Z up."""
from typing import Annotated, Literal
from pydantic import Field, BaseModel, ConfigDict
from .models import Model

class WallEntrance(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    position: float=Field(ge=0,le=3000)
    width: float=Field(ge=3,le=40)
    height: float=Field(ge=2,le=30)

class LineWall(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    kind: Literal['line']='line'
    start: tuple[float,float]
    end: tuple[float,float]
    thickness: float=Field(default=2,ge=1,le=8)
    entrances: list[WallEntrance]=Field(default_factory=list,max_length=8)

class ArcWall(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    kind: Literal['arc']='arc'
    center: tuple[float,float]
    radius: float=Field(ge=2,le=250)
    start_angle: float=Field(ge=-360,le=360)
    sweep: float=Field(ge=-270,le=270)
    thickness: float=Field(default=2,ge=1,le=8)
    entrances: list[WallEntrance]=Field(default_factory=list,max_length=8)

class SplineWall(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    kind: Literal['spline']='spline'
    points: tuple[tuple[float,float],tuple[float,float],tuple[float,float],tuple[float,float]]
    thickness: float=Field(default=2,ge=1,le=8)
    entrances: list[WallEntrance]=Field(default_factory=list,max_length=8)

PathWall=Annotated[LineWall | ArcWall | SplineWall,Field(discriminator='kind')]

class FloorLevel(BaseModel):
    """Rectangular raised floor with optional integral full-width ramp."""
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    center: tuple[float,float]
    width: float=Field(ge=3,le=240)
    length: float=Field(ge=3,le=190)
    rise: float=Field(ge=.5,le=80)
    ramp_side: Literal['none','left','right','bottom','top']='none'
    ramp_length: float=Field(default=12,ge=2,le=150)

class SideRail(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    side: Literal['left','right','bottom','top']
    role: Literal['male','female']
    style: Literal['dovetail','rectangular']='dovetail'
    offset: float=Field(default=0,ge=-120,le=120)
    width: float=Field(default=10,ge=4,le=30)
    depth: float=Field(default=4,ge=2,le=10)
    flare: float=Field(default=2,ge=.5,le=5)
    height: float=Field(default=12,ge=4,le=80)
    z: float=Field(default=3,ge=1,le=80)
    insertion: Literal['bottom','top']='bottom'
    grip_height: float=Field(default=3,ge=1,le=12)
    grip_overhang: float=Field(default=1,ge=.5,le=10)
    retainer_diameter: float=Field(default=0,ge=0,le=4)
    retainer_pilot: float=Field(default=1.8,ge=1,le=3)
    retainer_depth: float=Field(default=3,ge=1,le=8)
    retainer_mode: Literal['screw','bayonet']='screw'
    retainer_lug: float=Field(default=.65,ge=.6,le=2)


class NestMagnet(Model):
    face: Literal['top','left','right','top_side','bottom_side']='top'
    u: float=Field(default=0,ge=-250,le=250)
    v: float=Field(default=0,ge=-250,le=250)
    mirror_x: bool=False
    mirror_y: bool=False


class NestSettings(Model):
    lid_countersink_diameter: float=Field(default=0,ge=0,le=15)
    lid_countersink_depth: float=Field(default=1,ge=.2,le=8)
    seal_width: float=Field(default=0,ge=0,le=12)
    seal_inset: float=Field(default=3,ge=1,le=40)
    seal_depth: float=Field(default=1,ge=.5,le=8)
    seal_clearance: float=Field(default=.1,ge=0,le=.8)
    kind: Literal['modular_nest']='modular_nest'
    width: float=Field(default=100,ge=60,le=250)
    length: float=Field(default=64,ge=30,le=200)
    height: float=Field(default=26,ge=16,le=100)
    wall: float=Field(default=3,ge=2,le=8)
    floor: float=Field(default=2,ge=1,le=8)
    lid: float=Field(default=2.5,ge=1,le=8)
    corner_radius: float=Field(default=0,ge=0,le=100)
    inner_corner_radius: float=Field(default=-1,ge=-1,le=100)
    opening_width: float=Field(default=12,ge=4,le=40)
    opening_height: float=Field(default=8,ge=3,le=30)
    left_offset: float=Field(default=0,ge=-80,le=80)
    right_offset: float=Field(default=0,ge=-80,le=80)
    left_bottom: float=Field(default=8,ge=2,le=70)
    right_bottom: float=Field(default=8,ge=2,le=70)
    overlap_depth: float=Field(default=7,ge=3,le=20)
    collar: float=Field(default=2.4,ge=1.6,le=6)
    clearance: float=Field(default=.25,ge=.1,le=1)
    gate_thickness: float=Field(default=1.8,ge=1,le=5)
    gate_overlap: float=Field(default=1.5,ge=1,le=5)
    gate_rail: float=Field(default=1.5,ge=1,le=4)
    gate_grip: float=Field(default=5,ge=2,le=15)
    left_enabled: bool=True
    right_enabled: bool=True
    top_enabled: bool=False
    bottom_enabled: bool=False
    top_offset: float=Field(default=0,ge=-120,le=120)
    bottom_offset: float=Field(default=0,ge=-120,le=120)
    top_bottom: float=Field(default=8,ge=2,le=70)
    bottom_bottom: float=Field(default=8,ge=2,le=70)
    top_open: bool=False
    bottom_open: bool=False
    left_open: bool=False
    right_open: bool=False
    lock_screw: bool=True
    lock_diameter: float=Field(default=2.4,ge=1,le=5)
    lock_pilot: float=Field(default=1.8,ge=.8,le=4)
    lock_depth: float=Field(default=1.5,ge=.5,le=4)
    chambers: int=Field(default=3,ge=1,le=8)
    chamber_mode: Literal['straight','maze','grid','free','paths']='straight'
    maze_offset: float=Field(default=12,ge=-80,le=80)
    chamber_widths: list[float] | None=Field(default=None,min_length=1,max_length=8)
    chamber_splits: list[float] | None=Field(default=None,max_length=7)
    chamber_passages: list[tuple[float,float,float]] | None=Field(default=None,max_length=7)
    grid_columns: int=Field(default=2,ge=1,le=8)
    grid_rows: int=Field(default=2,ge=1,le=8)
    grid_x_splits: list[float] | None=Field(default=None,max_length=7)
    grid_y_splits: list[float] | None=Field(default=None,max_length=7)
    # (axis, column, row, offset from cell midpoint, width, height).
    # Width 0 = solid wall; -1 = omit that wall segment.
    grid_edges: list[tuple[Literal['x','y'],int,int,float,float,float]] | None=Field(default=None,max_length=112)
    # (start X,Y,end X,Y,thickness,entrance centre from start,width,height).
    # width=0 creates a solid wall. Coordinates are local mm from box centre.
    free_walls: list[tuple[float,float,float,float,float,float,float,float]] | None=Field(default=None,max_length=24)
    side_rails: list[SideRail] | None=Field(default=None,max_length=8)
    vertical_ports: list[VerticalPort] | None=Field(default=None,max_length=8)
    side_cartridges: list[SideCartridge] | None=Field(default=None,max_length=4)
    stack_posts: bool=False
    stack_top: bool=True
    stack_bottom: bool=True
    stack_post_diameter: float=Field(default=12,ge=8,le=30)
    stack_pin_diameter: float=Field(default=6,ge=3,le=20)
    stack_pin_length: float=Field(default=5,ge=3,le=20)
    stack_socket_depth: float=Field(default=7,ge=3,le=25)
    stack_offset_y: float=Field(default=18,ge=5,le=90)
    stack_gap: float=Field(default=3,ge=.5,le=20)
    hydration_enabled: bool=False
    hydration_x: float=Field(default=0,ge=-120,le=120)
    hydration_y: float=Field(default=0,ge=-95,le=95)
    hydration_width: float=Field(default=25,ge=10,le=100)
    hydration_length: float=Field(default=18,ge=10,le=100)
    hydration_height: float=Field(default=10,ge=5,le=50)
    hydration_wall: float=Field(default=1.5,ge=1,le=5)
    hydration_floor: float=Field(default=2,ge=1,le=5)
    hydration_plate: float=Field(default=1.5,ge=1,le=4)
    hydration_hole: float=Field(default=2,ge=.8,le=5)
    hydration_holes: int=Field(default=3,ge=1,le=8)
    floor_levels: list[FloorLevel] | None=Field(default=None,max_length=12)
    path_walls: list[PathWall] | None=Field(default=None,max_length=24)
    chamber_wall: float=Field(default=2,ge=1,le=5)
    passage_width: float=Field(default=8,ge=3,le=40)
    passage_height: float=Field(default=6,ge=2,le=30)
    passage_offset: float=Field(default=0,ge=-80,le=80)
    rim_width: float=Field(default=7,ge=4,le=15)
    rim_thickness: float=Field(default=4,ge=2,le=10)
    screw_style: Literal['rail','boss']='rail'
    screw_boss_diameter: float=Field(default=8,ge=3,le=24)
    screw_pilot_depth: float=Field(default=6,ge=1,le=30)
    lid_holes: list[tuple[float,float]] | None=Field(default=None,max_length=12)
    screw_count: int=Field(default=2,ge=0,le=6)
    screw_diameter: float=Field(default=3.2,ge=1,le=8)
    pilot_diameter: float=Field(default=2.2,ge=.8,le=6)
    screw_edge: float=Field(default=9,ge=3,le=40)
    lid_mode: Literal['surface','recess','frame']='surface'
    lid_recess_depth: float=Field(default=-1,ge=-1,le=30)
    lid_rim: float=Field(default=1.2,ge=.8,le=12)
    lid_rim_sides: tuple[float,float,float,float] | None=None
    lid_fit_clearance: float=Field(default=.25,ge=.1,le=2)
    lid_support_thickness: float=Field(default=4,ge=1,le=15)
    panel_thickness: float=Field(default=2,ge=.5,le=10)
    panel_fit_clearance: float=Field(default=-1,ge=-1,le=2)
    panel_inset: float=Field(default=10,ge=2,le=35)
    panel_inset_sides: tuple[float,float,float,float] | None=None
    panel_gap: float=Field(default=0,ge=0,le=2)
    panel_support_overlap: float=Field(default=1.5,ge=.8,le=10)
    frame_width: float=Field(default=14,ge=2,le=40)
    frame_width_sides: tuple[float,float,float,float] | None=None
    opaque_cover: bool=False
    opaque_cover_thickness: float=Field(default=2,ge=.8,le=8)
    magnet_enabled: bool=False
    magnet_faces: list[Literal['top','left','right','top_side','bottom_side']]=Field(default_factory=lambda:['top'],max_length=5)
    magnet_count: int=Field(default=4,ge=1,le=12)
    magnet_diameter: float=Field(default=5,ge=1.5,le=15)
    magnet_depth: float=Field(default=1.6,ge=.4,le=6)
    magnet_clearance: float=Field(default=.15,ge=0,le=.8)
    magnet_edge: float=Field(default=18,ge=4,le=120)
    magnet_z: float=Field(default=0,ge=0,le=100)
    magnet_items: list[NestMagnet] | None=Field(default=None,max_length=24)
    layout: Literal['assembly','print','exploded']='assembly'


def nominal_mating_offset(a,b,axis='x'):
    """Pure dimension/port compatibility, no B-rep or insertion claim."""
    for key in ('opening_width','opening_height','collar','clearance','overlap_depth'):
        if abs(getattr(a,key)-getattr(b,key))>1e-8:raise ValueError('Interfacce incompatibili: '+key)
    if a.lock_screw!=b.lock_screw or (a.lock_screw and any(abs(getattr(a,k)-getattr(b,k))>1e-8 for k in ('lock_diameter','lock_pilot','lock_depth'))):raise ValueError('Fissaggio innesto incompatibile')
    if axis=='x':
        enabled=a.right_enabled and b.left_enabled;za,zb=a.right_bottom,b.left_bottom
        offset=((a.width+b.width)/2+a.clearance,a.right_offset-b.left_offset,0)
    elif axis=='y':
        enabled=a.top_enabled and b.bottom_enabled;za,zb=a.top_bottom,b.bottom_bottom
        offset=(a.top_offset-b.bottom_offset,(a.length+b.length)/2+a.clearance,0)
    else:raise ValueError('Asse innesto: x oppure y')
    if not enabled:raise ValueError('Attacchi richiesti disabilitati')
    if abs(za-zb)>1e-8:raise ValueError('Quote verticali incompatibili su un piano comune')
    return offset


def assembly_nest_settings(definition,instance):
    if definition.source!='generator' or definition.recipe.get('kind')!='modular_nest':raise ValueError('Innesto persistente: seleziona istanze della classe formicaio')
    s=NestSettings.model_validate({**definition.recipe,**instance.values})
    if s.layout!='assembly':raise ValueError('Innesto persistente: usa disposizione assembly')
    if instance.slider or instance.revolute or instance.gear_coupling:raise ValueError('Innesto persistente incompatibile con giunti')
    return s
