"""Printable scenery: hills, caves, trees and village pieces.

Units in mm, Z up; every piece stands on z = 0 and is centred on the origin.
``0`` in an optional size means "automatic". The same settings and seed always
give the same shapes (saved scenes regenerate parts by index): new options must
default to what the old recipes produced. See docs/SCENERY_KIT.md.
"""
from typing import Literal
from pydantic import Field, model_validator
from .models import Model
from .track import TrackLayoutSettings
from .village import Bench, Fountain, Lamp, Paving, Village

Surface = Literal['grass', 'rock', 'terraces']
Outline = Literal['organic', 'rect']
TreeKind = Literal['broadleaf', 'conifer', 'cypress', 'palm', 'bare', 'bush']
TREE_KINDS = ('broadleaf', 'conifer', 'cypress', 'palm', 'bare', 'bush')
Vehicle = Literal['none', 'train', 'car', 'coaster', 'waterslide']
# what grows on the wood; 'one' keeps the ready shape of the kind (a bare tree has no crown anyway)
Leaves = Literal['one', 'tufts', 'none']
MAX_TREES = 40
MAX_PADS = 6


class Pad(Model):
    """Flat place on a hill for a castle, a tower, a house or a piece of track."""
    x: float = Field(default=0, ge=-600, le=600)          # from the centre of the hill
    y: float = Field(default=0, ge=-600, le=600)
    shape: Literal['round', 'rect'] = 'round'
    width: float = Field(default=40, ge=8, le=800)        # diameter when round
    depth: float = Field(default=40, ge=8, le=800)
    height: float = Field(default=0, ge=0, le=300)        # 0 = the level of the ground there
    turn: float = Field(default=0, ge=-180, le=180)


class HillPath(Model):
    """Path that climbs around the hill, from the foot to the top."""
    enabled: bool = False
    width: float = Field(default=14, ge=4, le=120)
    start: float = Field(default=300, ge=0, le=360)       # where it starts at the foot, degrees (270 = front)
    sweep: float = Field(default=200, ge=-540, le=540)    # how much it turns while climbing


class Hill(Model):
    width: float = Field(default=180, ge=30, le=1200)
    depth: float = Field(default=150, ge=30, le=1200)
    height: float = Field(default=50, ge=4, le=300)
    outline: Outline = 'organic'
    irregularity: float = Field(default=.5, ge=0, le=1)
    steepness: float = Field(default=.4, ge=0, le=1)
    peaks: int = Field(default=1, ge=1, le=6)
    roughness: float = Field(default=.35, ge=0, le=1)
    surface: Surface = 'grass'
    terrace_height: float = Field(default=6, ge=2, le=60)
    edge: float = Field(default=2, ge=.8, le=40)          # thickness of the rim: equal rims match side by side
    top: float = Field(default=0, ge=0, le=900)           # flat top: width, 0 = none
    top_depth: float = Field(default=0, ge=0, le=900)     # 0 = as wide
    top_shape: Literal['round', 'rect'] = 'round'
    pads: list[Pad] = Field(default_factory=list, max_length=MAX_PADS)
    path: HillPath = Field(default_factory=HillPath)
    hollow: bool = False
    wall: float = Field(default=3, ge=1.2, le=20)         # thickness left by the hollow
    seed: int = Field(default=1, ge=0, le=999999)


class Cave(Model):
    enabled: bool = False
    fits_for: Vehicle = 'none'                            # passage sized on the vehicles of the track kits
    width: float = Field(default=36, ge=8, le=300)        # free width at the floor
    height: float = Field(default=34, ge=8, le=250)       # free height in the middle
    through: bool = False
    depth: float = Field(default=70, ge=10, le=900)       # of a blind cave
    angle: float = Field(default=270, ge=0, le=360)       # side of the mouth, degrees (270 = front)
    offset: float = Field(default=0, ge=-400, le=400)     # sideways from the centre
    floor: float = Field(default=2, ge=0, le=60)          # 0 = open below, stands over the track
    chamber: float = Field(default=0, ge=0, le=400)       # width of the inner chamber, 0 = none
    vault: Literal['pointed', 'round'] = 'pointed'
    smooth: bool = False                                  # no sharp points inside (animals)
    rockiness: float = Field(default=.5, ge=0, le=1)
    wall: float = Field(default=5, ge=2, le=40)           # least rock around the cave
    stalagmites: int = Field(default=0, ge=0, le=24)
    stalactites: int = Field(default=0, ge=0, le=24)
    lid: bool = False                                     # the roof lifts off for cleaning

    @model_validator(mode='after')
    def consistent(self):
        if self.smooth and (self.stalagmites or self.stalactites):
            raise ValueError('Una tana liscia non può avere stalattiti o stalagmiti: hanno la punta.')
        if self.fits_for != 'none' and (self.stalagmites or self.stalactites):
            raise ValueError('In una galleria per i veicoli non ci sono stalattiti o stalagmiti: li urterebbero.')
        if self.chamber and self.fits_for != 'none':
            raise ValueError('La camera interna è per le grotte: in una galleria per i veicoli lasciala a 0.')
        return self


class Wood(Model):
    """Trunk and branches by numbers. Thickness and width are those of the tree (``trunk``, ``crown``)."""
    habit: Literal['fork', 'leader'] = 'fork'             # the trunk divides / goes on to the top with branches around
    clear: float = Field(default=.3, ge=.03, le=.9)       # share of the height without branches (or below the crown)
    taper: float = Field(default=.4, ge=0, le=.85)        # how much thinner the trunk is at its end
    bend: float = Field(default=.1, ge=0, le=1)           # leans to one side
    twist: float = Field(default=.15, ge=0, le=1)         # winds, with ridges on the bark
    stems: int = Field(default=1, ge=1, le=5)             # trunks from the same foot
    roots: float = Field(default=.5, ge=0, le=1)          # how much the foot spreads
    levels: int = Field(default=3, ge=0, le=4)            # how many times the branches divide, 0 = only the trunk
    forks: int = Field(default=3, ge=2, le=6)             # branches at every division (leader: at every turn)
    angle: float = Field(default=34, ge=10, le=80)        # between a branch and the one it leaves
    length: float = Field(default=.75, ge=.35, le=1.2)    # of a branch, compared with the one it leaves
    thin: float = Field(default=.68, ge=.4, le=.95)       # same for the thickness
    lift: float = Field(default=.1, ge=-1, le=1)          # the ends go down (-) or up (+)
    wild: float = Field(default=.35, ge=0, le=1)          # irregularity
    printable: bool = True                                # branches never flatter than 45 degrees


class Tree(Model):
    kind: TreeKind = 'broadleaf'
    height: float = Field(default=70, ge=12, le=400)
    crown: float = Field(default=0, ge=0, le=400)         # width of the crown, 0 = natural for the kind
    trunk: float = Field(default=0, ge=0, le=80)          # thickness of the trunk, 0 = automatic
    density: float = Field(default=.6, ge=0, le=1)
    shape: Literal['natural', 'tall', 'wide'] = 'natural'
    stand: Literal['disc', 'peg'] = 'disc'                # stands on its own / plugs into a hole
    seed: int = Field(default=1, ge=0, le=999999)
    leaves: Leaves = 'one'
    custom: bool = False                                  # trunk and branches from ``wood`` instead of the natural ones
    wood: Wood = Field(default_factory=Wood)
    tuft: float = Field(default=0, ge=0, le=200)          # width of a tuft of leaves, 0 = as wide as fits
    tuft_flat: float = Field(default=.4, ge=0, le=1)      # round ball ... flat cloud
    copies: int = Field(default=1, ge=1, le=9)            # different trees made together
    variation: float = Field(default=.4, ge=0, le=1)      # how different


class Grove(Model):
    """Trees scattered on the hill, away from pads, path, cave and tile seams."""
    count: int = Field(default=0, ge=0, le=MAX_TREES)
    kinds: list[TreeKind] = Field(default_factory=lambda: ['broadleaf', 'conifer'], min_length=1, max_length=6)
    height: float = Field(default=32, ge=12, le=200)
    variation: float = Field(default=.3, ge=0, le=.8)
    distance: float = Field(default=16, ge=4, le=300)     # least distance between trunks
    density: float = Field(default=.6, ge=0, le=1)
    leaves: Leaves = 'one'
    custom: bool = False                                  # with the trunk and branches of ``tree.wood``


class Prop(Model):
    """One piece of the themed scenarios. Its controls are declared next to it, in cad/scenery/props."""
    piece: str = Field(default='rocks', max_length=40, pattern=r'^[a-z][a-z0-9_]*$')
    values: dict[str, bool | float | str] = Field(default_factory=dict, max_length=40)
    mount: Literal['flat', 'peg'] = 'flat'                # flat underneath / holes for dowels
    seed: int = Field(default=1, ge=0, le=999999)


class Rail(Model):
    """A track over this ground, with the place of its start seen from the ground (x, y, height of its table, degrees)."""
    group: str = Field(default='', max_length=120)        # which track of the scene
    track: TrackLayoutSettings
    at: tuple[float, float, float, float] = (0., 0., 0., 0.)


class RailRule(Model):
    """How ground and tracks suit each other."""
    who: Literal['ground', 'track', 'none'] = 'ground'    # who changes: the ground / the track, then the ground only makes its bed
    tunnel: bool = True                                   # a tunnel where there is enough rock above, else an open cutting
    portal: bool = True                                   # stone arches at the mouths (not on rock)
    fill: float = Field(default=45, ge=0, le=200)         # highest embankment; above it the track keeps its supports


class ScenerySettings(Model):
    kind: Literal['scenery'] = 'scenery'
    # cave = rock sized around the cave; sample = small piece to try the chosen clearance
    element: Literal['hill', 'cave', 'tree', 'paving', 'bench', 'lamp', 'fountain', 'village', 'sample', 'prop'] = 'hill'
    person: float = Field(default=35, ge=8, le=200)       # height of a person in the scene: scale of the village pieces
    hill: Hill = Field(default_factory=Hill)
    cave: Cave = Field(default_factory=Cave)
    grove: Grove = Field(default_factory=Grove)
    tree: Tree = Field(default_factory=Tree)
    paving: Paving = Field(default_factory=Paving)
    bench: Bench = Field(default_factory=Bench)
    lamp: Lamp = Field(default_factory=Lamp)
    fountain: Fountain = Field(default_factory=Fountain)
    village: Village = Field(default_factory=Village)
    prop: Prop = Field(default_factory=Prop)
    bed_x: float = Field(default=220, ge=60, le=1000)
    bed_y: float = Field(default=220, ge=60, le=1000)
    bed_z: float = Field(default=250, ge=60, le=1000)     # tallest print
    split: bool = True                                    # pieces with connectors when larger than the bed
    clearance: float = Field(default=.2, ge=.05, le=.6)   # empty space on each side of every joint, mm
    rail: RailRule = Field(default_factory=RailRule)
    rails: list[Rail] = Field(default_factory=list, max_length=6)   # filled by the scene, see cad/scenery/adapt.py
    layout: Literal['assembly', 'print'] = 'assembly'
    replace_group: str | None = Field(default=None, max_length=100)


class SceneGround(Model):
    """A hill or a rock of the scene. ``at``: x, y, z, degrees; ``reach``: how far it goes from there."""
    group: str = Field(max_length=120)
    command: ScenerySettings
    at: tuple[float, float, float, float]
    reach: float = Field(default=0, ge=0, le=3000)
    changed: bool = False                                 # its settings differ from the ones in the scene: always made again


class SceneTrack(Model):
    """``at``: start of the track (x, y), height of the table it stands on, degrees."""
    group: str = Field(max_length=120)
    command: TrackLayoutSettings
    at: tuple[float, float, float, float]


class AdaptRequest(Model):
    grounds: list[SceneGround] = Field(default_factory=list, max_length=60)
    tracks: list[SceneTrack] = Field(default_factory=list, max_length=20)
