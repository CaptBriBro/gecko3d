"""Modular terrariums: framed modules stacked on (or beside) each other.

Units in mm, Z up; every module has its front at y = 0. A single component is a
terrarium with one module. ``0`` in an optional size means "automatic": the
generator derives it from the section of the members (see docs/TERRARIUM_KIT.md).
"""
from typing import Annotated, Literal
from pydantic import Field, model_validator
from .models import Model

FrameMaterial = Literal['fir', 'pine', 'beech', 'oak', 'plywood', 'aluminium', 'printed']
FrameJointKind = Literal['screw', 'dowel', 'mortise_tenon', 'half_lap', 'bracket']
DrawerJointKind = Literal['butt', 'rabbet', 'finger', 'dovetail']
ModuleKind = Literal['drawers', 'habitat', 'electronics', 'lid', 'legs']
Fill = Literal['open', 'glass', 'acrylic', 'wood', 'mesh', 'slats', 'door', 'double_door', 'sliding']
HORIZONTAL_FILLS = ('open', 'glass', 'acrylic', 'wood', 'mesh', 'slats')
MAX_MODULES = 10


class FrameJoint(Model):
    """How a rail is fixed into a post (or a door rail into its stile)."""
    kind: FrameJointKind = 'mortise_tenon'
    clearance: float = Field(default=.2, ge=0, le=1.5)          # mm per side
    tenon_length: float = Field(default=0, ge=0, le=80)
    tenon_thickness: float = Field(default=0, ge=0, le=60)
    dowel_diameter: float = Field(default=8, ge=3, le=20)
    dowel_length: float = Field(default=40, ge=10, le=120)
    screw_diameter: float = Field(default=4, ge=2, le=10)
    screw_length: float = Field(default=60, ge=10, le=200)
    count: int = Field(default=2, ge=1, le=4)                   # dowels or screws per rail end


class FrameSettings(Model):
    material: FrameMaterial = 'fir'
    post: float = Field(default=30, ge=15, le=100)              # square post section
    rail_height: float = Field(default=40, ge=15, le=150)
    groove: float = Field(default=8, ge=2, le=25)               # depth of the panel grooves
    panel_clearance: float = Field(default=.5, ge=0, le=2)
    joint: FrameJoint = Field(default_factory=FrameJoint)


class PanelHole(Model):
    """Opening in a fixed panel, measured from the panel centre as seen from outside (top: from above)."""
    shape: Literal['round', 'rect'] = 'round'
    x: float = Field(default=0, ge=-2000, le=2000)
    y: float = Field(default=0, ge=-2000, le=2000)
    width: float = Field(default=30, ge=3, le=1500)             # diameter when round
    height: float = Field(default=30, ge=3, le=1500)


class SideSettings(Model):
    """What closes one side of a module."""
    fill: Fill = 'open'
    thickness: float = Field(default=0, ge=0, le=25)            # pane / panel, 0 = by material
    pane: Literal['glass', 'acrylic', 'wood', 'mesh'] = 'glass'  # of doors and sliding windows (mesh: framed doors only)
    hinge: Literal['left', 'right'] = 'left'                    # seen from outside
    framed: bool = True                                         # door leaf with its own frame
    leaf_width: float = Field(default=25, ge=15, le=80)         # stiles and rails of the leaf
    gap: float = Field(default=2, ge=.5, le=8)                  # around door leaves
    leaf_panel: Literal['none', 'mesh', 'wood', 'glass', 'acrylic'] = 'none'   # second panel in the lower part of a framed leaf
    leaf_panel_height: float = Field(default=0, ge=0, le=2000)  # 0 = a third of the leaf
    fittings: bool = False                                      # show hinges and knob (off in designs saved before they existed)
    band: Literal['none', 'above', 'below'] = 'none'            # fixed strip above / below the main closure
    band_fill: Literal['open', 'glass', 'acrylic', 'wood', 'mesh'] = 'mesh'
    band_height: float = Field(default=80, ge=20, le=1500)
    slat_width: float = Field(default=45, ge=15, le=150)
    slat_gap: float = Field(default=20, ge=3, le=100)
    holes: list[PanelHole] = Field(default_factory=list, max_length=8)


class Sides(Model):
    front: SideSettings = Field(default_factory=SideSettings)
    back: SideSettings = Field(default_factory=SideSettings)
    left: SideSettings = Field(default_factory=SideSettings)
    right: SideSettings = Field(default_factory=SideSettings)
    top: SideSettings = Field(default_factory=SideSettings)
    bottom: SideSettings = Field(default_factory=SideSettings)

    @model_validator(mode='after')
    def horizontal(self):
        for name, label in (('top', 'Sopra'), ('bottom', 'Sotto')):
            if getattr(self, name).fill not in HORIZONTAL_FILLS:
                raise ValueError(f'{label}: porte e ante scorrevoli sono possibili solo sui lati verticali')
            if getattr(self, name).band != 'none':
                raise ValueError(f'{label}: la fascia fissa è possibile solo sui lati verticali')
        return self


class Shelf(Model):
    """Inner floor of a habitat, resting on battens."""
    height: float = Field(default=200, ge=20, le=2500)          # top face, from the module base
    width: float = Field(default=0, ge=0, le=2500)              # 0 = full
    depth: float = Field(default=0, ge=0, le=2000)
    side: Literal['left', 'right'] = 'left'                     # anchored to, when narrower
    thickness: float = Field(default=12, ge=4, le=40)


class Tub(Model):
    """Bought plastic tub on wooden guides, it slides out of one side. Outer sizes, rim included."""
    width: float = Field(default=0, ge=0, le=2500)              # along X, 0 = the largest that fits
    depth: float = Field(default=0, ge=0, le=1500)              # along Y, 0 = the largest that fits
    height: float = Field(default=150, ge=40, le=800)
    rim: float = Field(default=15, ge=6, le=60)                 # how far the rim sticks out of the body
    wall: float = Field(default=3, ge=1, le=10)
    pull: Literal['front', 'back', 'left', 'right'] = 'front'   # side it slides out from
    lift: float = Field(default=6, ge=2, le=200)                # air under the tub
    play: float = Field(default=2, ge=.5, le=10)                # per side
    guides: Literal['rim', 'floor'] = 'rim'                     # hangs by its rim / slides on two runners screwed to the floor


class DrawerSettings(Model):
    rows: int = Field(default=1, ge=1, le=6)
    columns: int = Field(default=2, ge=1, le=6)
    joint: DrawerJointKind = 'finger'
    clearance: float = Field(default=.2, ge=0, le=1)
    finger_width: float = Field(default=14, ge=5, le=60)
    front_thickness: float = Field(default=15, ge=9, le=30)
    side_thickness: float = Field(default=12, ge=9, le=25)
    bottom_thickness: float = Field(default=5, ge=3, le=12)
    side_gap: float = Field(default=2, ge=.5, le=6)
    handle: Literal['cutout', 'knob', 'none'] = 'cutout'


class ElectronicsSettings(Model):
    plate: bool = True                                          # perforated mounting plate
    plate_thickness: float = Field(default=6, ge=3, le=20)
    standoff: float = Field(default=10, ge=3, le=60)
    fans: int = Field(default=1, ge=0, le=4)
    fan_size: Literal[40, 60, 80, 92, 120] = 60
    vents: bool = True                                          # slots in the wooden side panels
    cable_holes: int = Field(default=2, ge=0, le=8)
    cable_diameter: float = Field(default=16, ge=5, le=60)


class Equipment(Model):
    """Lamp, sensor or board fixed inside a module. Sizes are nominal: check the real part."""
    type: str = Field(min_length=1, max_length=40)              # id of cad/terrarium/equipment.py
    label: str = Field(default='', max_length=60)
    mount: Literal['ceiling', 'floor', 'back', 'left', 'right', 'shelf'] = 'ceiling'
    shelf: int = Field(default=1, ge=1, le=6)                   # which shelf, when mounted on one
    x: float = Field(default=0, ge=-1500, le=1500)              # from the centre of the surface
    y: float = Field(default=0, ge=-1500, le=1500)
    turned: bool = False                                        # rotated by 90 degrees
    length: float = Field(default=0, ge=0, le=2400)             # 0 = catalogue size
    width: float = Field(default=0, ge=0, le=600)
    height: float = Field(default=0, ge=0, le=400)
    cable_hole: bool = True                                     # drill the wooden panel behind it


class TerrariumModule(Model):
    id: str = Field(min_length=1, max_length=60)
    kind: ModuleKind = 'habitat'
    label: str = Field(default='', max_length=60)
    width: float = Field(default=600, ge=120, le=2500)
    depth: float = Field(default=400, ge=120, le=1500)
    height: float = Field(default=450, ge=20, le=2500)
    on: str | None = None                                       # id of the module below; None = floor
    align_x: Literal['left', 'center', 'right'] = 'center'
    align_y: Literal['front', 'center', 'back'] = 'back'
    offset_x: float = Field(default=0, ge=-2500, le=2500)
    offset_y: float = Field(default=0, ge=-1500, le=1500)
    frame: FrameSettings | None = None                          # None = frame of the terrarium
    sides: Sides = Field(default_factory=Sides)
    lip_height: float = Field(default=0, ge=0, le=400)          # front board holding the substrate
    lip_vents: bool = False
    shelves: list[Shelf] = Field(default_factory=list, max_length=6)
    tub: Tub | None = None
    low_shelf: float = Field(default=0, ge=0, le=2000)          # stand: top face of the shelf between the legs, 0 = none
    feet: Literal['none', 'levelling', 'rubber', 'caster'] = 'none'   # only under a module standing on the floor
    feet_height: float = Field(default=0, ge=0, le=150)         # 0 = usual height
    drawers: DrawerSettings = Field(default_factory=DrawerSettings)
    electronics: ElectronicsSettings = Field(default_factory=ElectronicsSettings)
    equipment: list[Equipment] = Field(default_factory=list, max_length=16)


class StackJoint(Model):
    """Loose pins that keep stacked modules aligned (they can still be lifted apart)."""
    pins: bool = True
    diameter: float = Field(default=8, ge=4, le=16)
    length: float = Field(default=30, ge=10, le=80)
    clearance: float = Field(default=.3, ge=0, le=1.5)


class TerrariumSettings(Model):
    kind: Literal['terrarium'] = 'terrarium'
    replace_group: str | None = Field(default=None, max_length=100)
    frame: FrameSettings = Field(default_factory=FrameSettings)
    modules: list[TerrariumModule] = Field(min_length=1, max_length=MAX_MODULES)
    stack: StackJoint = Field(default_factory=StackJoint)
    opening: float = Field(default=0, ge=0, le=1)               # doors, windows and drawers shown open
    layout: Literal['assembly', 'print'] = 'assembly'
    bed: tuple[Annotated[float, Field(ge=60, le=1000)], Annotated[float, Field(ge=60, le=1000)], Annotated[float, Field(ge=60, le=1000)]] = (220, 220, 250)   # printer
    split: bool = True                                          # printed parts larger than it become pieces with dowels

    @model_validator(mode='after')
    def stackable(self):
        seen = set()
        for m in self.modules:
            if m.id in seen:
                raise ValueError(f'Modulo «{m.id}» presente due volte')
            if m.on is not None and m.on not in seen:
                raise ValueError('Ogni modulo deve appoggiare su uno che viene prima nell’elenco')
            seen.add(m.id)
        return self
