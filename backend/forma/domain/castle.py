"""Printable castle kit: realistic stone bricks and quick structure generators.

Units in mm, Z up. Everything sits on one modular grid so bricks, walls and
towers always combine:
    module  plan unit (brick length step, wall thickness step, grid of the layout)
    course  height of one stone course (structures are an integer number of courses)
Stone variation is deterministic from ``seed``: the same recipe always gives the
same stones, so parts regenerate identically from their recipe.
"""
from typing import Literal
from pydantic import Field
from .models import Model
from .fits import Fits

MasonryStyle = Literal['ashlar', 'rubble', 'brick', 'rusticated', 'smooth', 'fieldstone', 'drystone', 'worn']
Interlock = Literal['none', 'pins', 'studs', 'tongue']
CastleLayoutMode = Literal['assembly', 'print', 'exploded']
OptionValue = float | bool | str


class Masonry(Model):
    """How stone surfaces look (shared by bricks and structures)."""
    style: MasonryStyle = 'ashlar'
    module: float = Field(default=8, ge=3, le=40)          # plan grid unit, mm
    course: float = Field(default=6, ge=2, le=30)          # course height, mm
    joint: float = Field(default=.6, ge=0, le=3)           # mortar joint width / groove
    joint_depth: float = Field(default=.5, ge=0, le=3)
    bevel: float = Field(default=.6, ge=0, le=4)           # stone edge chamfer / round
    roughness: float = Field(default=.5, ge=0, le=1)       # 0 = clean cut, 1 = weathered
    size_variation: float = Field(default=.35, ge=0, le=1) # mix of stone lengths along a course
    seed: int = Field(default=1, ge=0, le=1_000_000)
    inserts: float = Field(default=0, ge=0, le=.6)         # share of stones replaced by bricks / other stones
    insert_kind: Literal['brick', 'stone'] = 'brick'
    two_tone: bool = False                                 # mortar, stones and some darker stones as separate colours
    plaster: float = Field(default=0, ge=0, le=1)          # share of the wall still covered by plaster (0 = none)
    plaster_depth: float = Field(default=.8, ge=.4, le=3)  # plaster thickness over the stones, mm


class CastleServices(Model):
    """Interiors and utilities routed through castle structures (lights, cables, water, electronics).

    Service ports sit at fixed grid positions on every connector, so a cable or
    tube run continues from a wall into the next tower (see docs/CASTLE_KIT.md).
    """
    interior: bool = False                                   # hollow interior instead of solid core
    floors: int = Field(default=0, ge=0, le=12)              # removable floor levels inside towers/keeps
    stairs: Literal['none', 'spiral', 'straight'] = 'none'
    roof_access: bool = False                                # removable roof / top hatch for access
    cable_shaft: bool = False                                # vertical cable shaft in tower core / wall
    raceway: bool = False                                    # horizontal cable channel through walls and connectors
    cable_diameter: float = Field(default=6, ge=2, le=20)    # max cable bundle diameter, mm
    min_bend_radius: float = Field(default=8, ge=0, le=60)   # cable bend radius for routed channels, mm
    lights: Literal['none', 'windows', 'torches', 'all'] = 'none'
    led_diameter: float = Field(default=5, ge=3, le=10)      # LED body diameter (3 mm / 5 mm), with clearance added
    light_pipes: bool = False                                # small channels for fibre / light-pipe windows
    water: bool = False                                      # internal tube passage (fountains, waterfalls, moat feed)
    tube_diameter: float = Field(default=6, ge=3, le=16)     # outer diameter of silicone tubing, mm
    electronics_bay: bool = False                            # removable bay for a controller board
    bay_size: tuple[float, float, float] = (40, 25, 12)      # board envelope W x L x H, mm (user-confirmed)
    battery: Literal['none', 'coin_cr2032', 'aa_2', 'aa_3', 'li_18650'] = 'none'
    usb_port: bool = False                                   # opening for a USB connector on the base


class Moat(Model):
    """Water moat segments (watertight channel) and their plumbing."""
    width: float = Field(default=40, ge=10, le=400)          # water surface width, mm
    depth: float = Field(default=12, ge=3, le=120)           # water depth, mm
    floor: float = Field(default=2.4, ge=1.2, le=10)         # floor / wall thickness, mm (watertight print)
    bank: Literal['stone', 'earth', 'plain'] = 'stone'
    seal: Literal['groove', 'overlap', 'none'] = 'groove'    # joint sealing: gasket/silicone groove or overlap lip
    tube_diameter: float = Field(default=6, ge=3, le=16)     # pump tubing outer diameter, mm
    flow: Literal['loop', 'cascade', 'still'] = 'loop'


StoneModifierKind = Literal[
    'bevel',         # chamfer of the edges (amount = mm)
    'round_edges',   # rounded edges (amount = radius mm)
    'chip_corners',  # broken corners (amount = chip size mm, count per stone)
    'chip_edges',    # small nicks along edges
    'bossage',       # rusticated bulging face (amount = bulge mm)
    'erode',         # weathered, softened silhouette on visible faces
    'crack',         # thin cracks across a face (count, amount = depth mm)
    'tool_marks',    # chisel / tooling grooves on the face (count, amount = depth mm)
    'pits',          # small pits / holes in the stone (count, amount = diameter mm)
    'taper',         # slightly trapezoidal stone (amount = mm per side)
    'warp',          # irregular, non-parallel visible face (amount = mm)
    'size_jitter',   # random size change of the visible face only (amount = mm)
]


class StoneModifier(Model):
    """One step of the modifier stack applied to a brick, in order.

    Randomness is seeded: (masonry.seed, variant index, modifier position, seed_offset)
    so every variant is slightly different yet regenerates identically.
    """
    kind: StoneModifierKind
    enabled: bool = True
    amount: float = Field(default=.6, ge=0, le=10)           # mm, meaning per kind
    randomness: float = Field(default=.5, ge=0, le=1)        # 0 = identical on every variant
    count: int = Field(default=3, ge=0, le=40)               # for chips, cracks, pits, marks
    faces: Literal['visible', 'front', 'top', 'all'] = 'visible'   # never alters grid contact faces unless 'all'
    seed_offset: int = Field(default=0, ge=0, le=100000)


class CastleBrickSettings(Model):
    """One (or a set of) printable stone bricks from the brick catalogue."""
    kind: Literal['castle_brick'] = 'castle_brick'
    shape: str = Field(default='ashlar', min_length=1, max_length=60)   # catalogue id
    length: int = Field(default=2, ge=1, le=12)            # in modules
    depth: int = Field(default=1, ge=1, le=6)              # in modules
    height: int = Field(default=1, ge=1, le=8)             # in courses
    radius: float = Field(default=0, ge=0, le=1000)        # curved bricks (round towers), outer radius
    variants: int = Field(default=1, ge=1, le=24)          # how many different random stones
    outline: list[tuple[float, float]] | None = Field(default=None, min_length=3, max_length=64)  # shape='custom': plan outline, mm
    outline_radius: float = Field(default=0, ge=0, le=20)  # exact fillet on every outline corner, mm
    modifiers: list[StoneModifier] | None = Field(default=None, max_length=16)  # None = style defaults from masonry
    interlock: Interlock = 'pins'
    clearance: float = Field(default=.2, ge=0, le=1)
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    masonry: Masonry = Field(default_factory=Masonry)
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: CastleLayoutMode = 'print'
    style: str | None = Field(default=None, max_length=40)       # castle style id (cad/castle/styles.py): fills unset look fields
    replace_group: str | None = Field(default=None, max_length=100)


class CastleStructureSettings(Model):  # noqa: E302
    """A whole castle element: wall, tower, keep, gatehouse, drawbridge, bridge…"""
    kind: Literal['castle_structure'] = 'castle_structure'
    structure: str = Field(default='wall', min_length=1, max_length=60)  # catalogue id
    length: float = Field(default=120, ge=10, le=1200)     # mm (walls, bridges)
    width: float = Field(default=60, ge=10, le=800)        # mm (square towers, keeps, gatehouses)
    radius: float = Field(default=30, ge=8, le=400)        # mm (round towers)
    height: int = Field(default=16, ge=2, le=200)          # in courses
    thickness: int = Field(default=2, ge=1, le=12)         # wall thickness in modules
    crenellations: bool = True
    arrow_slits: int = Field(default=2, ge=0, le=24)       # per face / per tower
    windows: int = Field(default=0, ge=0, le=24)
    door: bool = False
    roof: Literal['none', 'cone', 'pyramid', 'flat'] = 'none'
    machicolations: bool = False
    walkway: bool = True
    build: Literal['monolithic', 'sections', 'bricks'] = 'monolithic'
    connector: Literal['none', 'dovetail', 'pins'] = 'dovetail'
    clearance: float = Field(default=.2, ge=0, le=1)
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    masonry: Masonry = Field(default_factory=Masonry)
    services: CastleServices = Field(default_factory=CastleServices)
    moat: Moat = Field(default_factory=Moat)                 # used by moat_* structures
    brick: 'CastleBrickSettings | None' = None               # designed brick (outline + modifiers) for build='bricks' and masonry look
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: CastleLayoutMode = 'assembly'
    style: str | None = Field(default=None, max_length=40)       # castle style id (cad/castle/styles.py): fills unset look fields
    replace_group: str | None = Field(default=None, max_length=100)


class CastlePlacement(Model):
    structure: CastleStructureSettings
    x: float = Field(default=0, ge=-5000, le=5000)
    y: float = Field(default=0, ge=-5000, le=5000)
    rotation: float = Field(default=0, ge=-360, le=360)    # degrees about Z


class QuickBuild(Model):
    """Fast castle from a drawn perimeter: walls on the edges, towers on the corners."""
    perimeter: list[tuple[float, float]] = Field(min_length=2, max_length=24)  # plan points, mm (snapped to module)
    closed: bool = True                                    # closed ring of walls
    tower: str = Field(default='round_tower', max_length=60)       # structure id at corners ('none' = plain corner)
    tower_radius: float = Field(default=30, ge=8, le=400)
    tower_extra_courses: int = Field(default=4, ge=0, le=60)       # towers taller than walls
    wall_height: int = Field(default=16, ge=2, le=200)             # courses
    wall_thickness: int = Field(default=2, ge=1, le=12)            # modules
    gate_edge: int = Field(default=0, ge=-1, le=23)                # edge index with gatehouse + drawbridge, -1 = none
    keep: bool = False                                     # add a keep in the centroid
    long_wall_tower_every: float = Field(default=0, ge=0, le=2000) # intermediate towers on long edges (0 = off)
    brick: 'CastleBrickSettings | None' = None             # designed brick used for 'bricks' build / masonry look


class CastleLayoutSettings(Model):
    """A whole castle from a preset, a quick-build perimeter, or placed structures."""
    kind: Literal['castle_layout'] = 'castle_layout'
    preset: str = Field(default='custom', max_length=60)   # e.g. 'square_castle', 'motte_bailey', 'quick'
    size: float = Field(default=240, ge=60, le=2000)       # preset footprint, mm
    quick: QuickBuild | None = None                        # preset 'quick': generate from the perimeter
    items: list[CastlePlacement] = Field(default_factory=list, max_length=40)
    masonry: Masonry = Field(default_factory=Masonry)
    services: CastleServices = Field(default_factory=CastleServices)
    moat: bool = False                                       # surround preset castles with a moat
    moat_settings: Moat = Field(default_factory=Moat)
    fits: Fits | None = None                                 # per-connector fits, propagated to every structure
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: CastleLayoutMode = 'assembly'
    style: str | None = Field(default=None, max_length=40)       # castle style id (cad/castle/styles.py): fills unset look fields
    replace_group: str | None = Field(default=None, max_length=100)


QuickBuild.model_rebuild()
CastleStructureSettings.model_rebuild()
CastlePlacement.model_rebuild()
CastleLayoutSettings.model_rebuild()
