"""Serializable, dimension-driven sketch and ordered local features, millimetres."""
import math
from typing import Annotated, Literal
from uuid import uuid4
from pydantic import Field, ConfigDict, model_validator
from sqlmodel import SQLModel
from .sketch import SketchConstraint
from .mixed_sketch import MixedProfile
from .face import FaceReference, FastenerParameters, HatchParameters, OpeningParameters, GridParameters, CouplingParameters, MountedCartridgeParameters

Length = Annotated[float, Field(gt=0, le=10000)]
Coord = Annotated[float, Field(ge=-10000, le=10000)]

class ParametricModel(SQLModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

class Rectangle(ParametricModel):
    kind: Literal['rectangle'] = 'rectangle'
    x: Coord = 0
    y: Coord = 0
    width: Length = 30
    length: Length = 20

class Circle(ParametricModel):
    kind: Literal['circle'] = 'circle'
    x: Coord = 0
    y: Coord = 0
    radius: Length = 10

class Polygon(ParametricModel):
    kind: Literal['polygon'] = 'polygon'
    points: list[tuple[Coord, Coord]] = Field(min_length=3, max_length=800)
    constraints: list[SketchConstraint] = Field(default_factory=list, max_length=96)
    @model_validator(mode='after')
    def distinct(self):
        if self.constraints and len(self.points)>32:
            raise ValueError('Massimo 32 vertici per sketch vincolato')
        if len(set(self.points)) != len(self.points):
            raise ValueError('Vertici duplicati nello schizzo')
        return self

Profile = Annotated[Rectangle | Circle | Polygon | MixedProfile, Field(discriminator='kind')]

class FeatureBase(ParametricModel):
    id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=100)
    enabled: bool = True
    label: str | None = Field(default=None, max_length=160)

FeatureFace = Literal['+Z', '-Z', '+X', '-X', '+Y', '-Y']

class Hole(FeatureBase):
    kind: Literal['hole'] = 'hole'
    face: FeatureFace = '+Z'
    x: Coord = 0
    y: Coord = 0
    diameter: Length = 3.2
    through: bool = True
    depth: Length = 2
    start_depth: float = Field(default=0, ge=0, le=1000)
    mirror_x: bool = False
    mirror_y: bool = False

class ShaftBore(FeatureBase):
    kind: Literal['shaft_bore'] = 'shaft_bore'
    face: FeatureFace = '+Z'
    shape: Literal['round','d','double_d','square','hex','keyed','spline'] = 'd'
    x: Coord = 0
    y: Coord = 0
    diameter: Length = 5
    flat_depth: float = Field(default=1,gt=0,le=1000)
    clearance: float = Field(default=0,ge=0,le=2)
    angle: float = Field(default=0,ge=-360,le=360)
    key_width: float = Field(default=2,gt=0,le=30)
    key_depth: float = Field(default=1,gt=0,le=15)
    spline_count: int = Field(default=6,ge=3,le=16)
    blind_depth: float | None = Field(default=None,gt=0,le=1000)
    side: Literal['top','bottom'] = 'top'
    mirror_x: bool = False
    mirror_y: bool = False
    @model_validator(mode='after')
    def fit(self):
        if self.shape in ('keyed','spline') and self.key_width>=self.diameter:raise ValueError('Larghezza cava deve essere minore del diametro')
        if self.shape=='spline' and self.key_width+2*self.clearance>=self.diameter*math.sin(math.pi/self.spline_count):raise ValueError('Cave scanalate sovrapposte')
        if self.shape=='d' and self.flat_depth>=self.diameter:raise ValueError('Spianatura D deve essere minore del diametro')
        if self.shape=='double_d' and self.flat_depth>=self.diameter/2:raise ValueError('Doppia D: spianatura minore del raggio')
        return self

class HelicalThread(FeatureBase):
    kind: Literal['thread_add','thread_cut']
    diameter: float = Field(default=6,ge=3,le=30)
    pitch: float = Field(default=3,ge=1.5,le=8)
    thread_depth: float = Field(default=.8,ge=.3,le=3)
    thread_profile: Literal['triangle','trapezoid'] = 'triangle'
    clearance: float = Field(default=.2,ge=0,le=.6)
    @model_validator(mode='after')
    def fit(self):
        if self.clearance>=self.pitch*.15:raise ValueError('Gioco filettatura eccessivo per il passo')
        return self

class Pocket(FeatureBase):
    kind: Literal['pocket'] = 'pocket'
    face: FeatureFace = '+Z'
    x: Coord = 0
    y: Coord = 0
    width: Length = 8
    length: Length = 6
    depth: Length = 1
    start_depth: float = Field(default=0, ge=0, le=1000)
    through: bool = False
    mirror_x: bool = False
    mirror_y: bool = False

class Boss(FeatureBase):
    kind: Literal['boss'] = 'boss'
    face: FeatureFace = '+Z'
    x: Coord = 0
    y: Coord = 0
    diameter: Length = 7
    height: Length = 4
    mirror_x: bool = False
    mirror_y: bool = False

class Fillet(FeatureBase):
    kind: Literal['fillet'] = 'fillet'
    radius: Length = 1
    edges: Literal['vertical','top','bottom','all'] = 'vertical'

class Chamfer(FeatureBase):
    kind: Literal['chamfer'] = 'chamfer'
    distance: Length = .5
    edges: Literal['vertical','top','bottom','all'] = 'top'

class BoxFeature(FeatureBase):
    kind: Literal['box_add','box_cut']
    x: Coord = 0
    y: Coord = 0
    z: Coord = 0
    width: Length = 4
    length: Length = 4
    height: Length = 2

class CylinderFeature(FeatureBase):
    kind: Literal['cylinder_add','cylinder_cut']
    axis: Literal['x','y','z'] = 'z'
    x: Coord = 0
    y: Coord = 0
    z: Coord = 0
    diameter: Length = 4
    height: Length = 2

class PolygonCut(FeatureBase):
    kind: Literal['polygon_cut'] = 'polygon_cut'
    points: list[tuple[Coord, Coord]] = Field(min_length=3, max_length=800)

class PrismFeature(FeatureBase):
    kind: Literal['prism_add','prism_cut']
    plane: Literal['xy','xz'] = 'xy'
    points: list[tuple[Coord, Coord]] = Field(min_length=3, max_length=800)
    z: Coord = 0
    height: Length = 2

class FaceFastenerFeature(FeatureBase,FastenerParameters):
    kind: Literal['face_fastener']='face_fastener'
    reference: FaceReference

class FaceHatchFeature(FeatureBase,HatchParameters):
    kind: Literal['face_hatch']='face_hatch'
    reference: FaceReference

class FaceCartridgeFeature(FeatureBase,MountedCartridgeParameters):
    kind: Literal['face_cartridge']='face_cartridge'
    reference: FaceReference

class FaceGridFeature(FeatureBase,GridParameters):
    kind: Literal['face_grid']='face_grid'
    reference: FaceReference

class FaceOpeningFeature(FeatureBase,OpeningParameters):
    kind: Literal['face_opening']='face_opening'
    reference: FaceReference

class FaceCouplingFeature(FeatureBase,CouplingParameters):
    kind: Literal['face_coupling']='face_coupling'
    reference: FaceReference
    coupling_id: str = Field(min_length=1,max_length=100)
    role: Literal['a','b']

class FaceJointFeature(FeatureBase,CouplingParameters):
    kind: Literal['face_joint']='face_joint'
    reference: FaceReference
    role: Literal['a','b']='a'
    mirror_x: bool = False
    mirror_y: bool = False

Vec3 = tuple[Coord, Coord, Coord]

class SketchPlane(ParametricModel):
    origin: Vec3 = (0, 0, 0)
    normal: Vec3 = (0, 0, 1)
    x_dir: Vec3 = (1, 0, 0)

    @model_validator(mode='after')
    def basis(self):
        n, u = self.normal, self.x_dir
        if math.hypot(*n) < 1e-8 or math.hypot(*u) < 1e-8:
            raise ValueError('Direzione del piano nulla')
        if abs(sum(a*b for a,b in zip(n,u))) > 1e-6*math.hypot(*n)*math.hypot(*u):
            raise ValueError('Asse X e normale devono essere ortogonali')
        return self

class SketchSection(ParametricModel):
    plane: SketchPlane = Field(default_factory=SketchPlane)
    profile: Profile

class OrientedExtrusion(FeatureBase):
    kind: Literal['oriented_extrude_add','oriented_extrude_cut']
    section: SketchSection
    height: Length = 2
    face_reference: FaceReference | None = None

    @model_validator(mode='after')
    def face_plane(self):
        if self.face_reference is not None and self.section.plane != SketchPlane():
            raise ValueError('Profilo associativo: usare piano locale canonico; riferimento faccia separato')
        return self

class RevolveFeature(FeatureBase):
    kind: Literal['revolve_add','revolve_cut']
    section: SketchSection
    axis_start: Vec3
    axis_end: Vec3
    angle: float = Field(default=360,gt=0,le=360)
    @model_validator(mode='after')
    def axis(self):
        if math.dist(self.axis_start,self.axis_end)<1e-8:raise ValueError('Asse di rivoluzione nullo')
        return self

class LoftFeature(FeatureBase):
    kind: Literal['loft_add','loft_cut']
    sections: list[SketchSection] = Field(min_length=2,max_length=64)
    ruled: bool = False

class SweepFeature(FeatureBase):
    kind: Literal['sweep_add','sweep_cut']
    section: SketchSection
    path: list[Vec3] = Field(min_length=2,max_length=32)
    @model_validator(mode='after')
    def path_check(self):
        if math.dist(self.path[0],self.section.plane.origin)>1e-6:
            raise ValueError('La traiettoria deve iniziare nell’origine del piano')
        if any(math.dist(a,b)<1e-6 for a,b in zip(self.path,self.path[1:])) or len(set(self.path))!=len(self.path):
            raise ValueError('Traiettoria con punti duplicati')
        d=[b-a for a,b in zip(self.path[0],self.path[1])]; n=self.section.plane.normal
        if abs(abs(sum(a*b for a,b in zip(d,n)))/(math.hypot(*d)*math.hypot(*n))-1)>1e-6:
            raise ValueError('Il profilo deve essere normale al primo segmento')
        return self

class PatternFeature(FeatureBase):
    kind: Literal['pattern_add','pattern_cut']
    section: SketchSection
    height: Length = 2
    mode: Literal['linear','circular','mirror'] = 'linear'
    vector: Vec3 = (5,0,0) # step, axis direction or mirror normal
    origin: Vec3 = (0,0,0)
    count: int = Field(default=2,ge=2,le=32)
    angle_step: float = Field(default=90,gt=0,lt=360)
    @model_validator(mode='after')
    def pattern_check(self):
        if math.hypot(*self.vector)<1e-6:raise ValueError('Vettore nullo')
        if self.mode=='circular' and (self.count-1)*self.angle_step>=360-1e-6:
            raise ValueError('Ripetizione circolare oltre un giro')
        if self.mode=='mirror' and self.count!=2:raise ValueError('Specchiatura: due utensili')
        return self

# Only autonomous, single-material-change operations can seed a delta pattern.
PATTERN_SOURCE_KINDS = frozenset({
    'hole','pocket','boss','box_add','box_cut','cylinder_add','cylinder_cut',
    'polygon_cut','prism_add','prism_cut','shaft_bore','fillet','chamfer',
    'oriented_extrude_add','oriented_extrude_cut','revolve_add','revolve_cut',
    'loft_add','loft_cut','sweep_add','sweep_cut',
})

class FeaturePattern(FeatureBase):
    kind: Literal['feature_pattern'] = 'feature_pattern'
    source_id: str = Field(min_length=1,max_length=100)
    mode: Literal['linear','circular','mirror'] = 'linear'
    vector: Vec3 = (5,0,0)
    origin: Vec3 = (0,0,0)
    count: int = Field(default=2,ge=2,le=32)
    angle_step: float = Field(default=90,gt=0,lt=360)

    @model_validator(mode='after')
    def pattern_check(self):
        if math.hypot(*self.vector)<1e-6:raise ValueError('Vettore nullo')
        if self.mode=='circular' and (self.count-1)*self.angle_step>=360-1e-6:
            raise ValueError('Ripetizione circolare oltre un giro')
        if self.mode=='mirror' and self.count!=2:raise ValueError('Specchiatura: origine e una copia')
        return self

class ShellFeature(FeatureBase):
    kind: Literal['shell'] = 'shell'
    thickness: Length = 1
    opening: Literal['+X','-X','+Y','-Y','+Z','-Z'] = '+Z'
    depth: float | None = Field(default=None, gt=0, le=10000)

AdvancedFeature = Annotated[OrientedExtrusion | RevolveFeature | LoftFeature | SweepFeature | PatternFeature | FeaturePattern | ShellFeature, Field(discriminator='kind')]

Feature = Annotated[OrientedExtrusion | RevolveFeature | LoftFeature | SweepFeature | PatternFeature | FeaturePattern | ShellFeature | FaceCouplingFeature | FaceJointFeature | FaceFastenerFeature | FaceHatchFeature | FaceCartridgeFeature | FaceOpeningFeature | FaceGridFeature | PrismFeature | ShaftBore | HelicalThread | Hole | Pocket | Boss | Fillet | Chamfer | BoxFeature | CylinderFeature | PolygonCut, Field(discriminator='kind')]

class BodyTimeline(ParametricModel):
    profile: Profile
    height: Length = 3
    twist_degrees: float = Field(default=0,ge=-90,le=90)
    top_scale: float = Field(default=1,ge=.2,le=2)
    features: list[Feature] = Field(default_factory=list, max_length=80)
    @model_validator(mode='after')
    def unique(self):
        if len({f.id for f in self.features}) != len(self.features):
            raise ValueError('ID lavorazione duplicato')
        previous = {}
        copies = 0
        for f in self.features:
            if isinstance(f,FeaturePattern):
                source=previous.get(f.source_id)
                if source is None or source.kind not in PATTERN_SOURCE_KINDS or source.id.startswith('auto-'):
                    raise ValueError('Sorgente pattern: lavorazione autonoma precedente supportata richiesta')
                if f.enabled and not source.enabled:
                    raise ValueError('Sorgente pattern disattivata')
                if f.enabled: copies+=f.count-1
            previous[f.id]=f
        if copies>96:raise ValueError('Massimo 96 copie associative attive per corpo')
        return self
