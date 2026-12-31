"""Single canonical project model; lengths in millimetres, joint angles in degrees."""
import math
from typing import Literal
from uuid import uuid4
from pydantic import Field, model_validator, ConfigDict
from sqlmodel import SQLModel
from .assets import Footprint, StepReference
from .documents import RegionBox
from .builder import Keepout, PackageRecipe
from .templates import TemplateDefinition
from .assembly_classes import AssemblyDefinition, AssemblyInstance, NestMate, ModuleMate, NETWORK_MATES, module_recipe, module_signature, module_adapter_id, module_ports, module_nominal_pose, parameter_order, validate_composite_graph, validate_revision_graph
from .spatial_package import PackagePose, unit_key
from .package_optimizer import SpatialCablePath
from .spatial_dependencies import SpatialDependencyState
from .fits import Fits
from .firmware import FirmwareProject
from .limits import MAX_SCENE_OBJECTS

class Model(SQLModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)

def uid(): return str(uuid4())

class Evidence(Model):
    page: int = Field(ge=1)
    excerpt: str
    confirmed: bool = False
    document: str | None = None
    sha256: str | None = Field(default=None,pattern=r"^[0-9a-f]{64}$")
    box: RegionBox | None = None

class Pin(Model):
    number: str
    name: str
    kind: Literal['power_in','power_out','ground','input','output','bidirectional','passive','unknown'] = 'unknown'
    voltage: float | None = Field(default=None, ge=0)
    x: float = 0
    y: float = 0
    evidence: Evidence | None = None
    pad_evidence: Evidence | None = None

class Port(Model):
    name: str = 'USB-C'
    side: Literal['front','back','left','right'] = 'front'
    offset: float = 0
    width: float = Field(default=11.5, gt=0, le=500)
    height: float = Field(default=5.2, gt=0, le=500)
    bottom: float = Field(default=0, ge=0, le=500)
    confirmed: bool = False
    evidence: Evidence | None = None

class Component(Model):
    id: str = Field(default_factory=uid)
    name: str = Field(min_length=1,max_length=150)
    width: float = Field(gt=0,le=500)
    length: float = Field(gt=0,le=500)
    height: float = Field(gt=0,le=200)
    pcb_thickness: float = Field(default=1,gt=0,le=20)
    source: str = ''
    verified: bool = False
    evidence: list[Evidence] = Field(default_factory=list,max_length=20)
    pins: list[Pin] = Field(default_factory=list,max_length=200)
    ports: list[Port] = Field(default_factory=list,max_length=20)
    footprint: Footprint | None = None
    step_model: StepReference | None = None
    datasheet_ids: list[str] = Field(default_factory=list,max_length=20)
    keepouts: list[Keepout] = Field(default_factory=list,max_length=20)
    package_recipe: PackageRecipe | None = None
    @model_validator(mode='after')
    def unique_pins(self):
        import re
        if any(not re.fullmatch(r'[0-9a-f]{64}',x) for x in self.datasheet_ids) or len(set(self.datasheet_ids))!=len(self.datasheet_ids):raise ValueError('Identificatori PDF non validi')
        if len({p.number for p in self.pins})!=len(self.pins): raise ValueError('Pin numbers must be unique')
        if self.step_model and any(a+0.001<b for a,b in zip((self.width,self.length,self.height),(self.step_model.width,self.step_model.length,self.step_model.height))): raise ValueError('STEP exceeds component envelope')
        return self

class Instance(Model):
    id: str = Field(default_factory=uid)
    component_id: str
    label: str
    x: float = 0
    y: float = 0
    rotation: Literal[0,90,180,270] = 0
    carrier: str | None = Field(default=None,pattern=r"^[A-Za-z0-9_-]{1,40}$")
    carrier_method: Literal["pcb","perfboard"] = "pcb"
    cable_pins: list[str] = Field(default_factory=list,max_length=200)
    internal_ports: list[str] = Field(default_factory=list,max_length=20)
    placement_locked: bool = False
    elevation: float = Field(default=0,ge=0,le=500)  # Offset of the whole physical unit in Z (mm).

class SymbolPlace(Model):
    """Where a component's symbol sits on the schematic sheet (sheet units, 10 = one grid step). Drawing only."""
    x: float = Field(default=0, ge=-20000, le=20000)
    y: float = Field(default=0, ge=-20000, le=20000)
    rotation: Literal[0,90,180,270] = 0

class Endpoint(Model):
    instance_id: str
    pin: str

class Net(Model):
    id: str = Field(default_factory=uid)
    name: str
    color: str = '#64b9e8'
    endpoints: list[Endpoint] = Field(min_length=2,max_length=100)

class CableOpening(Model):
    side: Literal['front','back','left','right'] = 'back'
    offset: float = Field(default=0,ge=-500,le=500)
    width: float = Field(default=6,gt=0,le=100)
    height: float = Field(default=4,gt=0,le=100)
    bottom: float = Field(default=3,ge=0,le=500)

class EnclosureSettings(Model):
    seal_width: float=Field(default=0,ge=0,le=12)
    seal_inset: float=Field(default=3,ge=1,le=40)
    seal_depth: float=Field(default=1,ge=.5,le=8)
    seal_clearance: float=Field(default=.1,ge=0,le=.8)
    lid_countersink_diameter: float=Field(default=0,ge=0,le=15)
    lid_countersink_depth: float=Field(default=1,ge=.2,le=8)
    corner_radius: float = Field(default=0,ge=0,le=100)
    inner_corner_radius: float = Field(default=-1,ge=-1,le=100)
    clearance: float = Field(default=.4,ge=.1,le=20)
    wall: float = Field(default=1.8,ge=.6,le=20)
    floor: float = Field(default=1.6,ge=.6,le=20)
    headroom: float = Field(default=3,ge=.2,le=100)
    support: float = Field(default=1.2,ge=0,le=50)
    retention: bool = False
    retention_clearance: float = Field(default=.25,ge=.1,le=2)
    retention_width: float = Field(default=1.2,ge=.6,le=4)
    lid: float = Field(default=1.8,ge=.6,le=20)
    lid_style: Literal['flat','lip','screws','snap','hinge','recess','slide'] = 'lip'
    lip_height: float = Field(default=1.4,ge=.5,le=10)
    lid_clearance: float = Field(default=.25,ge=.1,le=2)
    screw_diameter: float = Field(default=3,ge=1.5,le=8)
    snap_beam_length: float = Field(default=12,ge=6,le=40)
    snap_beam_thickness: float = Field(default=1.5,ge=0.8,le=4)
    snap_beam_width: float = Field(default=10,ge=4,le=30)
    snap_hook_depth: float = Field(default=0.8,ge=0.3,le=2)
    hinge_pin_diameter: float = Field(default=3,ge=1.5,le=8)
    cable_opening: CableOpening | None = None

class LayoutSettings(Model):
    pcb_layers: Literal[1,2] = 2
    via_diameter: float = Field(default=.8,ge=.5,le=3)
    via_drill: float = Field(default=.4,ge=.2,le=2)
    min_annular_ring: float = Field(default=.1, ge=.05, le=1)
    min_drill_clearance: float = Field(default=.2, ge=.1, le=3)
    board_margin: float = Field(default=3, ge=1, le=25)
    board_thickness: float = Field(default=1.6, ge=.5, le=5)
    track_width: float = Field(default=.4, ge=.2, le=3)
    clearance: float = Field(default=.35, ge=.2, le=3)
    pad_diameter: float = Field(default=1.3, ge=.5, le=4)
    wire_diameter: float = Field(default=1.2, ge=.3, le=5)
    wire_slack: float = Field(default=.15, ge=0, le=1)
    perf_pitch: float = Field(default=2.54, ge=1, le=5)
    perf_tolerance: float = Field(default=.25, ge=.05, le=.5)

class AssistantHistoryEntry(Model):
    id: str = Field(default_factory=uid)
    timestamp: str
    instruction: str = Field(max_length=5000)
    message: str = Field(max_length=5000)
    model: str = Field(max_length=200)
    changes: list[str] = Field(max_length=600)
    before: str = Field(max_length=1000000)
    after_hash: str = Field(pattern=r'^[0-9a-f]{64}$')

class OrganicPlacement(Model):
    """A GLB from the project's organic archive shown in the 3D scene. Visual reference only:
    not part of B-rep exports or CAD interference; the archive asset stays the source of truth."""
    id: str = Field(default_factory=uid, pattern=r'^[A-Za-z0-9_-]{1,64}$')
    asset_id: str = Field(pattern=r'^[0-9a-f]{32}$')
    name: str = Field(default='Modello 3D', min_length=1, max_length=160)
    location: tuple[float,float,float] = (0,0,0)
    rotation: tuple[float,float,float] = (0,0,0)
    visible: bool = True
    @model_validator(mode='after')
    def bounded(self):
        if any(abs(v)>100000 for v in self.location) or any(abs(v)>360 for v in self.rotation):raise ValueError('Posizione o rotazione del modello 3D fuori limite')
        return self

class Project(Model):
    id: str = Field(default_factory=uid)
    name: str = 'Nuovo progetto'
    revision: int = 0
    method: Literal['pcb','perfboard','jumper'] = 'jumper'
    package_mode: bool = False
    package_poses: dict[str,PackagePose] = Field(default_factory=dict,max_length=32)
    spatial_cables: list[SpatialCablePath] = Field(default_factory=list,max_length=6)
    spatial_dependencies: SpatialDependencyState | None = None
    components: list[Component] = Field(default_factory=list,max_length=100)
    instances: list[Instance] = Field(default_factory=list,max_length=100)
    nets: list[Net] = Field(default_factory=list,max_length=200)
    enclosure: EnclosureSettings = Field(default_factory=EnclosureSettings)
    layout: LayoutSettings = Field(default_factory=LayoutSettings)
    cad_objects: list[dict] = Field(default_factory=list,max_length=MAX_SCENE_OBJECTS)
    cad_templates: list[TemplateDefinition] = Field(default_factory=list,max_length=100)
    cad_assembly_templates: list[AssemblyDefinition] = Field(default_factory=list,max_length=100)
    cad_assembly_instances: list[AssemblyInstance] = Field(default_factory=list,max_length=100)
    assistant_history: list[AssistantHistoryEntry] = Field(default_factory=list,max_length=8)
    organic_placements: list[OrganicPlacement] = Field(default_factory=list,max_length=32)
    fits: Fits | None = None   # project default printing fits (tracks, castle…); commands may override
    firmware: FirmwareProject | None = None   # ESP32 sketch, simulated parts and environment
    schematic: dict[str,SymbolPlace] = Field(default_factory=dict,max_length=100)   # symbol positions by instance id; wires come from nets
    @model_validator(mode='after')
    def references(self):
        if len({p.id for p in self.organic_placements})!=len(self.organic_placements):raise ValueError('Modelli 3D in scena con ID duplicati')
        from .parametric import BodyTimeline
        template_ids={d.id for d in self.cad_templates}
        if len(template_ids)!=len(self.cad_templates) or len({d.name for d in self.cad_templates})!=len(self.cad_templates):raise ValueError('Classi duplicate')
        definitions={d.id:d for d in self.cad_assembly_templates}; ad=set(definitions); ai={i.id:i for i in self.cad_assembly_instances}
        if len(ad)!=len(self.cad_assembly_templates) or len(ai)!=len(self.cad_assembly_instances) or len({d.name for d in [*self.cad_templates,*self.cad_assembly_templates]})!=len(self.cad_templates)+len(self.cad_assembly_templates) or len({i.name for i in ai.values()})!=len(ai):raise ValueError("Classi o istanze duplicate")
        validate_revision_graph(definitions)
        validate_composite_graph(definitions)
        parameter_order(ai,definitions,check_values=True)
        from .electronic_parameters import validate_snapshots
        validate_snapshots(ai.values())
        occupied_nest_ports=set()
        cad_byid={o['id']:o for o in self.cad_objects}
        if len({key for i in ai.values() if isinstance(i.mate,NETWORK_MATES) for key in (i.id,i.parent)})>12:raise ValueError('Rete moduli: massimo 12 istanze collegate nel progetto')
        for i in ai.values():
            if i.revolute:
                if i.slider or i.parent not in ai or any(x.parent==i.id for x in ai.values()) or any(abs(a-b)>1e-7 for a,b in zip(i.location,i.revolute.position(ai[i.parent].location))):raise ValueError('Giunto rotazionale incoerente o non terminale')
            if i.gear_coupling:
                d=ai.get(i.gear_coupling.driver)
                if not i.revolute or not d or d.id==i.id or not d.revolute or d.parent!=i.parent or not math.isclose(i.revolute.angle,i.gear_coupling.angle(d.revolute.angle),abs_tol=1e-7):raise ValueError('Accoppiamento angolare incoerente')
            seen_drive={i.id};driver=i.gear_coupling.driver if i.gear_coupling else None
            while driver:
                if driver not in ai or driver in seen_drive:raise ValueError('Ciclo o motore mancante nella trasmissione')
                seen_drive.add(driver);driver=ai[driver].gear_coupling.driver if ai[driver].gear_coupling else None
            if i.slider and (i.parent not in ai or any(abs(a-b)>1e-7 for a,b in zip(i.location,i.slider.position(ai[i.parent].location)))):raise ValueError("Posizione giunto lineare incoerente")
            if i.template_id not in ad or len(set(i.members))!=len(i.members):raise ValueError("Definizione o parti assemblaggio non valide")
            if i.mate:
                parent_instance=ai.get(i.parent)
                if not parent_instance or parent_instance.revolute or i.slider or i.revolute:raise ValueError('Aggancio incompatibile con giunto o genitore')
                if isinstance(i.mate,NETWORK_MATES):
                    from .nest import assembly_nest_settings,nominal_mating_offset
                    if parent_instance.parent and not isinstance(parent_instance.mate,NETWORK_MATES):raise ValueError('Rete moduli: genitore con altro vincolo')
                    if parent_instance.template_id not in definitions:raise ValueError('Definizione genitore mancante')
                    ports=module_ports(parent_instance.id,i.id,i.mate)
                    if any(port in occupied_nest_ports for port in ports):raise ValueError('Attacco modulo già occupato')
                    occupied_nest_ports.update(ports)
                    if isinstance(i.mate,NestMate):
                        a=assembly_nest_settings(definitions[parent_instance.template_id],parent_instance)
                        b=assembly_nest_settings(definitions[i.template_id],i)
                        off=nominal_mating_offset(a,b,i.mate.axis)
                    else:
                        a=module_recipe(definitions[parent_instance.template_id],parent_instance)
                        b=module_recipe(definitions[i.template_id],i)
                        if i.mate.signature!=module_signature(a,b,i.mate):raise ValueError('Ricetta connessione non sincronizzata')
                        off,seat=module_nominal_pose(a,b,i.mate,parent_instance,i,cad_byid)
                        if any(abs(x-y)>1e-7 for x,y in zip(off,i.mate.offset)):raise ValueError('Offset modulo incoerente')
                        if i.mate.mode=='vertical':
                            aid=module_adapter_id(i.id)
                            part=next((o for o in self.cad_objects if o['id']==aid),None)
                            if not part or aid not in i.members or part.get('assembly_instance_id')!=i.id or not i.mate.adapter_offset:
                                raise ValueError('Raccordo persistente mancante')
                            if any(abs(x-y)>1e-7 for x,y in zip(seat,i.mate.adapter_offset)) or any(abs(x-y-v)>1e-7 for x,y,v in zip(part['position'],parent_instance.location,i.mate.adapter_offset)):
                                raise ValueError('Posizione raccordo incoerente')
                        if i.mate.mode=='key':
                            if not i.mate.key_parts:raise ValueError('Chiavi persistenti mancanti')
                            byid={o['id']:o for o in self.cad_objects}
                            for kid,(pos,rot) in i.mate.key_parts.items():
                                part=byid.get(kid)
                                if not part or kid not in i.members or part.get('assembly_instance_id')!=i.id or not part.get('mechanical_role','').startswith('connector_'):
                                    raise ValueError('Chiave persistente mancante')
                                if any(abs(x-y-v)>1e-7 for x,y,v in zip(part['position'],parent_instance.location,pos)) or any(abs(x-y)>1e-7 for x,y in zip(part['rotation'],rot)):
                                    raise ValueError('Posizione chiave incoerente')
                    if any(abs(x-y-v)>1e-7 for x,y,v in zip(i.location,parent_instance.location,off)):raise ValueError('Posizione modulo incoerente')
                else:
                    own=definitions[i.template_id].anchors.get(i.mate.own)
                    target=definitions[parent_instance.template_id].anchors.get(i.mate.target) if parent_instance.template_id in definitions else None
                    if not own or not target:raise ValueError('Punto di aggancio mancante')
                    a=own.resolve(i.values);b=target.resolve(parent_instance.values)
                    if any(abs(x+u-y-v-w)>1e-7 for x,u,y,v,w in zip(i.location,a,parent_instance.location,b,i.mate.offset)):raise ValueError('Posizione aggancio incoerente')
            seen={i.id};parent=i.parent
            while parent:
                if parent not in ai or parent in seen:raise ValueError("Gerarchia assemblaggio non valida")
                seen.add(parent);parent=ai[parent].parent
        for obj in self.cad_objects:
            if obj.get('template_id') is not None and obj['template_id'] not in template_ids:raise ValueError('Definizione CAD mancante')
            if obj.get('type')=='parametric': BodyTimeline.model_validate(obj.get('timeline'))
        from .face import check_face_links,check_coupling_links
        check_face_links(self.cad_objects)
        check_coupling_links(self.cad_objects)
        for obj in self.cad_objects:
            if obj.get('assembly_instance_id') and (obj.get('coupling_pin') or any(f.get('kind')=='face_coupling' for f in obj.get('timeline',{}).get('features',[]))):
                inst=ai.get(obj['assembly_instance_id'])
                if inst is None or obj['id'] not in inst.members:raise ValueError('Giunzione di classe: istanza o membro mancante')
        cs={c.id:c for c in self.components}; ins={i.id:i for i in self.instances}
        if len(cs)!=len(self.components) or len(ins)!=len(self.instances) or len({n.id for n in self.nets})!=len(self.nets): raise ValueError('Duplicate IDs')
        if any(i.component_id not in cs for i in self.instances): raise ValueError('Unknown component')
        groups={}
        for i in self.instances:
            c=cs[i.component_id]
            if i.carrier and groups.setdefault(i.carrier,(i.carrier_method,i.elevation))!=(i.carrier_method,i.elevation): raise ValueError("Modalità o quota Z carrier incoerente")
            if len(i.cable_pins)!=len(set(i.cable_pins)) or not set(i.cable_pins)<={p.number for p in c.pins}: raise ValueError("Pin cavo sconosciuto")
            if len(i.internal_ports)!=len(set(i.internal_ports)) or not set(i.internal_ports)<={p.name for p in c.ports}: raise ValueError("Porta interna sconosciuta")
        if self.spatial_cables and (not self.package_poses or not self.package_mode or len({c.name for c in self.spatial_cables})!=len(self.spatial_cables)):raise ValueError("Cavi spaziali: pose 3D attive e nomi univoci richiesti.")
        if self.package_poses:
            if not self.package_mode:raise ValueError('Pose 3D: attivare package misto.')
            if not set(self.package_poses)<={unit_key(i) for i in self.instances}:raise ValueError('Pose 3D: unità fisica mancante.')
        seen=set()
        for n in self.nets:
            for e in n.endpoints:
                if e.instance_id not in ins or e.pin not in {p.number for p in cs[ins[e.instance_id].component_id].pins}: raise ValueError('Unknown pin')
                k=(e.instance_id,e.pin)
                if k in seen: raise ValueError('A pin cannot belong to multiple nets or repeat in one net')
                seen.add(k)
        return self
