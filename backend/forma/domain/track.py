"""Modular printable track systems (roller coaster, toy train, waterslide, car track).

All dimensions in mm, local Z up. Every catalogue piece starts at the origin
heading +X with a level, unbanked end; its other end is level and unbanked too,
at a height that is a multiple of the family ``height_step``. This is what makes
any two pieces of the same family connectable at different heights through the
stackable supports (foot + N risers + head).
"""
from typing import Literal
from pydantic import Field, model_validator
from .models import Model
from .fits import Fits

TrackFamily = Literal['coaster', 'train', 'waterslide', 'car', 'aquatic']
TrackLayoutMode = Literal['assembly', 'print']
ConnectorStyle = Literal['auto', 'dovetail', 'peg', 'puzzle']
OptionValue = float | bool | str
SupportMode = Literal['joints', 'full']


class TrackPath(Model):
    """Centreline of one piece, in the piece's local frame."""
    length: float = Field(default=120, ge=10, le=800)       # used when turn == 0 and loop == 0
    turn: float = Field(default=0, ge=-360, le=360)         # plan yaw change in degrees, + = left
    radius: float = Field(default=150, ge=20, le=1500)      # plan radius of the turn
    rise: float = Field(default=0, ge=-600, le=600)         # end Z minus start Z
    offset: float = Field(default=0, ge=-400, le=400)       # lateral shift (S-curve / lane change), + = left
    ease: float = Field(default=.5, ge=.05, le=.5)          # fraction of the piece used to blend the slope in/out
    wave: float = Field(default=0, ge=-300, le=300)         # hump (+) or dip (-) height mid piece, mm; ends stay level
    bank: float = Field(default=0, ge=-80, le=80)           # sustained roll in degrees (mid piece), ends level
    twist: float = Field(default=0, ge=-720, le=720)        # extra roll (corkscrew), multiple of 360
    loop: float = Field(default=0, ge=0, le=360)            # vertical loop angle: 0 or 360
    loop_radius: float = Field(default=80, ge=25, le=500)
    samples: int = Field(default=0, ge=0, le=200)           # 0 = automatic

    @model_validator(mode='after')
    def level_ends(self):
        if abs(self.twist) % 360 > 1e-6:
            raise ValueError('La torsione deve essere un multiplo di 360° per avere estremità in piano')
        if self.loop not in (0, 360):
            raise ValueError('Il giro della morte deve essere 0° o 360° (estremità in piano)')
        if self.loop and self.turn:
            raise ValueError('Giro della morte e curva in pianta non sono combinabili nello stesso pezzo')
        return self


class TrackSettings(Model):
    """One catalogue piece (or a custom one through ``path``)."""
    kind: Literal['modular_track'] = 'modular_track'
    family: TrackFamily = 'coaster'
    piece: str = Field(default='straight_m', min_length=1, max_length=60)
    path: TrackPath | None = None                          # override of the catalogue centreline
    connector: ConnectorStyle = 'auto'                     # auto = family default
    clearance: float = Field(default=.25, ge=.05, le=1)    # printing clearance on joints
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    ties: bool = True                                      # sleepers / cross ties where the family uses them
    elevation: float = Field(default=0, ge=0, le=800)      # height of the start deck underside above ground
    supports: bool = True                                  # add stackable supports under elevated ends
    support_mode: SupportMode = 'full'                     # 'joints' = only under joints, 'full' = also along inclined / long pieces
    support_span: float | None = Field(default=None, ge=60, le=600)   # max distance between mid-span supports (None = family)
    support_base: float = Field(default=0, ge=0, le=400)   # common plinth ("soglia comune"): every foot starts at this height
    bed: str | None = Field(default=None, max_length=40)   # print volume 'XxYxZ' (or one number): split oversized pieces
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: TrackLayoutMode = 'assembly'
    replace_group: str | None = Field(default=None, max_length=100)  # regenerate an existing group


class TrackSupportSettings(Model):
    """A free-standing stackable support: foot + (levels-1) risers + head."""
    kind: Literal['track_support'] = 'track_support'
    family: TrackFamily = 'coaster'
    levels: int = Field(default=2, ge=1, le=30)            # support height = levels * height_step
    style: str = Field(default='auto', max_length=40)
    clearance: float = Field(default=.25, ge=.05, le=1)
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: TrackLayoutMode = 'assembly'
    replace_group: str | None = Field(default=None, max_length=100)  # regenerate an existing group


class TrackVehicleSettings(Model):
    """A vehicle running on the family's track, with optional trailing modules."""
    kind: Literal['track_vehicle'] = 'track_vehicle'
    family: TrackFamily = 'coaster'
    style: str = Field(default='auto', max_length=40)      # catalogue id of the lead vehicle
    modules: int = Field(default=2, ge=0, le=8)            # trailing cars / wagons
    module_style: str = Field(default='auto', max_length=40)
    clearance: float = Field(default=.25, ge=.05, le=1)
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    options: dict[str, OptionValue] = Field(default_factory=dict)
    layout: TrackLayoutMode = 'assembly'
    replace_group: str | None = Field(default=None, max_length=100)  # regenerate an existing group


class TrackLayoutItem(Model):
    piece: str = Field(min_length=1, max_length=60)
    path: TrackPath | None = None
    options: dict[str, OptionValue] = Field(default_factory=dict)


class TrackLayoutSettings(Model):
    """A chained circuit: each piece starts where the previous one ends."""
    kind: Literal['track_layout'] = 'track_layout'
    family: TrackFamily = 'coaster'
    items: list[TrackLayoutItem] = Field(min_length=1, max_length=40)
    elevation: float = Field(default=0, ge=0, le=800)
    connector: ConnectorStyle = 'auto'
    clearance: float = Field(default=.25, ge=.05, le=1)
    fits: Fits | None = None                               # per-connector fits (None = legacy single clearance)
    ties: bool = True
    supports: bool = True
    support_mode: SupportMode = 'full'                     # 'joints' | 'full' (also along inclined / long pieces)
    support_span: float | None = Field(default=None, ge=60, le=600)   # max distance between mid-span supports (None = family)
    support_base: float = Field(default=0, ge=0, le=400)   # common plinth ("soglia comune") height of every foot
    vehicle: bool = False                                  # place the default vehicle on the first piece
    resting: list[tuple[float, float]] = Field(default_factory=list, max_length=80)   # stretches that lie on the ground (in pieces: 1.5 = half way along the second): no supports there
    bed: str | None = Field(default=None, max_length=40)   # print volume 'XxYxZ' (or one number): split oversized pieces
    layout: TrackLayoutMode = 'assembly'
    replace_group: str | None = Field(default=None, max_length=100)  # regenerate an existing group
