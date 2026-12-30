"""Typed, non-executable proposal contract for incremental project design."""
from typing import Annotated, Literal
from pydantic import Field
from .models import Model, Project, CableOpening, Endpoint
from .design import DocumentSummary

Identifier = Annotated[str, Field(min_length=1,max_length=100)]
ShortText = Annotated[str, Field(min_length=1,max_length=150)]
Coordinate = Annotated[float, Field(ge=-500,le=500)]
Rotation = Literal[0,90,180,270]

class MoveInstance(Model):
    kind: Literal['move_instance']
    instance_id: Identifier
    x: Coordinate
    y: Coordinate
    rotation: Rotation
    elevation: float | None = Field(default=None,ge=0,le=500)

class AddInstance(Model):
    kind: Literal['add_instance']
    component_id: Identifier
    alias: Annotated[str, Field(pattern=r'^[A-Za-z][A-Za-z0-9_-]{0,39}$')]
    label: ShortText
    x: Coordinate
    y: Coordinate
    rotation: Rotation = 0

class RemoveInstance(Model):
    kind: Literal['remove_instance']
    instance_id: Identifier

class SetNet(Model):
    kind: Literal['set_net']
    net_id: Identifier | None = None
    name: ShortText
    endpoints: list[Endpoint] = Field(min_length=2,max_length=100)

class RemoveNet(Model):
    kind: Literal['remove_net']
    net_id: Identifier

class SetMethod(Model):
    kind: Literal['set_method']
    method: Literal['pcb','perfboard','jumper']

class EnclosurePatch(Model):
    seal_width: float | None=Field(default=None,ge=0,le=12)
    seal_inset: float | None=Field(default=None,ge=1,le=40)
    seal_depth: float | None=Field(default=None,ge=.5,le=8)
    seal_clearance: float | None=Field(default=None,ge=0,le=.8)
    lid_countersink_diameter: float | None=Field(default=None,ge=0,le=15)
    lid_countersink_depth: float | None=Field(default=None,ge=.2,le=8)
    corner_radius: float | None = Field(default=None,ge=0,le=100)
    inner_corner_radius: float | None = Field(default=None,ge=-1,le=100)
    clearance: float | None = Field(default=None,ge=.1,le=20)
    wall: float | None = Field(default=None,ge=.6,le=20)
    floor: float | None = Field(default=None,ge=.6,le=20)
    headroom: float | None = Field(default=None,ge=.2,le=100)
    support: float | None = Field(default=None,ge=0,le=50)
    lid: float | None = Field(default=None,ge=.6,le=20)
    lid_style: Literal['flat','lip','screws','snap','hinge','recess','slide'] | None = None
    lip_height: float | None = Field(default=None,ge=.5,le=10)
    lid_clearance: float | None = Field(default=None,ge=.1,le=2)
    screw_diameter: float | None = Field(default=None,ge=1.5,le=8)
    snap_beam_length: float | None = Field(default=None,ge=6,le=40)
    snap_beam_thickness: float | None = Field(default=None,ge=0.8,le=4)
    snap_beam_width: float | None = Field(default=None,ge=4,le=30)
    snap_hook_depth: float | None = Field(default=None,ge=0.3,le=2)
    hinge_pin_diameter: float | None = Field(default=None,ge=1.5,le=8)
    retention: bool | None = None
    retention_clearance: float | None = Field(default=None,ge=.1,le=2)
    retention_width: float | None = Field(default=None,ge=.6,le=4)
    cable_opening: CableOpening | None = None

class SetEnclosure(Model):
    kind: Literal['set_enclosure']
    changes: EnclosurePatch
    clear_cable_opening: bool = False

class GenerateEnclosure(Model):
    kind: Literal['generate_enclosure']

class SetPackageMode(Model):
    kind: Literal['set_package_mode']
    enabled: bool

class AssignCarrier(Model):
    kind: Literal['assign_carrier']
    instance_id: Identifier
    carrier: str | None = None
    carrier_method: Literal['pcb','perfboard'] = 'pcb'
    cable_pins: list[str] = Field(default_factory=list,max_length=200)
    internal_ports: list[str] = Field(default_factory=list,max_length=20)
    placement_locked: bool = False

class OptimizePlacement(Model):
    kind: Literal['optimize_placement']
    objective: Literal['compact','wiring','ports'] = 'compact'
    gap: float = Field(default=3,ge=1,le=30)
    allow_rotate: bool = True
    allow_stack: bool = False
    max_width: float | None = Field(default=None,ge=5,le=1000)
    max_length: float | None = Field(default=None,ge=5,le=1000)
    vertical_gap: float = Field(default=5,ge=2,le=50)
    max_height: float | None = Field(default=None,ge=5,le=1000)

class RenameProject(Model):
    kind: Literal['rename_project']
    name: ShortText

from .mechanical import MechanicalCommand

class MechanicalOperation(Model):
    kind: Literal['mechanical']
    command: MechanicalCommand

from .templates import TemplateCommand

class TemplateOperation(Model):
    kind: Literal['template']
    command: TemplateCommand

from .spatial_package import PackagePose

class SetPackagePose(Model):
    kind: Literal["set_package_pose"]
    unit: Identifier
    pose: PackagePose | None = None

from .package_optimizer import SpatialOptimizeSettings, SpatialCaseSettings

class OptimizeSpatialPackage(Model):
    kind: Literal['optimize_spatial_package']
    settings: SpatialOptimizeSettings = Field(default_factory=SpatialOptimizeSettings)

class GenerateSpatialCase(Model):
    kind: Literal['generate_spatial_case']
    settings: SpatialCaseSettings = Field(default_factory=SpatialCaseSettings)

from .spatial_connections import SpatialMateSettings, SpatialRouteSettings
class MateSpatialPorts(Model):
    kind: Literal['mate_spatial_ports']
    settings: SpatialMateSettings
class RouteSpatialCable(Model):
    kind: Literal['route_spatial_cable']
    settings: SpatialRouteSettings
from .spatial_dependencies import SpatialDependencySettings
class RegenerateSpatialDependencies(Model):
    kind: Literal['regenerate_spatial_dependencies']
    settings: SpatialDependencySettings = Field(default_factory=SpatialDependencySettings)
Operation = Annotated[RegenerateSpatialDependencies|MateSpatialPorts|RouteSpatialCable|OptimizeSpatialPackage|GenerateSpatialCase|SetPackagePose|TemplateOperation|MechanicalOperation|MoveInstance|AddInstance|RemoveInstance|SetNet|RemoveNet|SetMethod|SetEnclosure|GenerateEnclosure|RenameProject|SetPackageMode|AssignCarrier|OptimizePlacement, Field(discriminator='kind')]

class AssistantDraft(Model):
    message: str = Field(min_length=1,max_length=5000)
    operations: list[Operation] = Field(default_factory=list,max_length=50)
    questions: list[str] = Field(default_factory=list,max_length=20)
    warnings: list[str] = Field(default_factory=list,max_length=20)

class ChatTurn(Model):
    role: Literal['user','assistant']
    text: str = Field(min_length=1,max_length=5000)

class AssistantContext(Model):
    project: Project
    instruction: str = Field(min_length=1,max_length=5000)
    conversation: list[ChatTurn] = Field(default_factory=list,max_length=12)
    vision: bool = False
    profile_id: str = ''

class AssistantPackage(Model):
    system: str
    user: str
    images: list[str]
    documents: list[DocumentSummary]
    base_hash: str

class AssistantProposal(Model):
    draft: AssistantDraft
    base_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    instruction: str = Field(min_length=1,max_length=5000)
    model: str = Field(max_length=200)

class PreviewRequest(Model):
    project: Project
    proposal: AssistantProposal

class AssistantPreview(Model):
    result_hash: str
    changes: list[str]
    warnings: list[str]
    blockers: list[str]
    assembly: dict
    cad: dict

class ApplyRequest(PreviewRequest):
    result_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    acknowledged: bool = False
