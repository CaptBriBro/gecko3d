"""Portable multipart class recipes and independent instance state."""
from typing import Annotated, Literal
import ast, math
from pydantic import Field, StrictFloat, StrictInt, StrictStr, StrictBool, JsonValue, model_validator
from .parametric import ParametricModel
from .formulas import Formulas, FormulaEngine
from .rigid import rotate_point
from .spatial_dependencies import SpatialDependencySettings

Name=Annotated[str,Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,79}$')]
Key=Annotated[str,Field(min_length=1,max_length=150)]
Vec=tuple[float,float,float]
Value=StrictInt|StrictFloat|StrictStr|StrictBool|list[JsonValue]|None
Values=Annotated[dict[Name,Value],Field(max_length=128)]
class Anchor(ParametricModel):
    # Coordinates in the unrotated class reference frame; numeric expressions in mm.
    point: tuple[float|str,float|str,float|str]
    def resolve(self,values):
        key='anchor_result'
        while key in values:key+='x'
        out=[]
        for v in self.point:
            if isinstance(v,str):
                if not 1<=len(v)<=200:raise ValueError('Formula punto troppo lunga o vuota')
                v=FormulaEngine.resolve({**values,key:0},{key:v})[key]
            if not math.isfinite(v) or abs(v)>100000:raise ValueError('Coordinata punto fuori limite')
            out.append(v)
        return tuple(out)
class PointMate(ParametricModel):
    own: Name
    target: Name
    offset: Vec=(0,0,0)
class NestMate(ParametricModel):
    axis: Literal['x','y']='x'

class ModuleMate(ParametricModel):
    """Translation-only geometric relation; a Z sleeve belongs to the moving module."""
    mode: Literal['rail','key','vertical']
    axis: Literal['x','y','z']
    lower_index: int=Field(default=0,ge=0,le=7)
    upper_index: int=Field(default=0,ge=0,le=7)
    adapter: dict|None=None
    offset: Vec=(0,0,0)
    signature: str=''
    adapter_offset: Vec|None=None
    key_parts: dict[Key,tuple[Vec,Vec]]=Field(default_factory=dict,max_length=40)
    @model_validator(mode='after')
    def mode_fields(self):
        if self.mode=='vertical':
            if self.axis!='z' or self.adapter is None or self.key_parts:raise ValueError('Attacco verticale richiede raccordo e asse Z')
            from .xyz_ports import TubeAdapterSettings
            self.adapter=TubeAdapterSettings.model_validate(self.adapter).model_dump(mode='json',exclude={'kind'})
        elif self.axis=='z' or self.adapter is not None or self.lower_index or self.upper_index or self.adapter_offset is not None or (self.mode=='rail' and self.key_parts):raise ValueError('Guida laterale: asse X/Y senza raccordo')
        return self

NETWORK_MATES=(NestMate,ModuleMate)

def module_recipe(definition,instance):
    if definition.source!='generator' or definition.recipe.get('kind') not in ('modular_nest','box_closure','modular_outworld','tower_nest'):
        raise ValueError('Classe modulo non supportata')
    if instance.slider or instance.revolute or instance.gear_coupling:raise ValueError('Modulo con giunto incompatibile')
    recipe={**definition.recipe,**instance.values}
    if recipe.get('layout','assembly')!='assembly':raise ValueError('Richiesta posa assembly')
    return recipe

def module_signature(a,b,mate):
    import hashlib,json
    return hashlib.sha256(json.dumps([a,b,mate.mode,mate.axis,mate.adapter,mate.lower_index,mate.upper_index],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def module_adapter_id(instance_id):
    from uuid import uuid5,NAMESPACE_URL
    return str(uuid5(NAMESPACE_URL,'forma-module-adapter:'+instance_id))

def module_key_id(instance_id,index,role):
    from uuid import uuid5,NAMESPACE_URL
    return str(uuid5(NAMESPACE_URL,f'forma-module-key:{instance_id}:{index}:{role}'))

def module_ports(parent,child,mate):
    if isinstance(mate,ModuleMate) and mate.mode=='vertical':
        return [(parent,'z+',mate.lower_index),(child,'z-',mate.upper_index)]
    return [(parent,mate.axis+'+',0),(child,mate.axis+'-',0)]

def module_nominal_pose(a,b,mate,parent,child,byid):
    """Independent nominal check on reload, using recipes and saved seating faces.

    This is not a B-rep sweep. The service validates geometry on creation/change.
    """
    def body_check(recipe,instance):
        role='base' if recipe['kind']=='tower_nest' else 'body'
        part=next((byid[k] for k in instance.members if k in byid and byid[k].get('mechanical_role')==role),None)
        if part is None or any(abs(x-y)>1e-7 for x,y in zip(part['position'],instance.location)):
            raise ValueError('Posizione modulo incoerente: corpo')
    body_check(a,parent);body_check(b,child)
    if mate.mode!='vertical':
        left,right=('right','left') if mate.axis=='x' else ('top','bottom')
        ar=sorted((r for r in a.get('side_rails',[]) or [] if r['side']==left),key=lambda r:r.get('offset',0))
        br=sorted((r for r in b.get('side_rails',[]) or [] if r['side']==right),key=lambda r:r.get('offset',0))
        if not ar or len(ar)!=len(br):raise ValueError('Guide persistenti mancanti')
        delta=ar[0].get('offset',0)-br[0].get('offset',0)
        gap=a.get('clearance',.25)
        return (((a['width']+b['width'])/2+gap,delta,0) if mate.axis=='x' else (delta,(a['length']+b['length'])/2+gap,0)),None
    def port(recipe,instance,face,index):
        if recipe['kind']=='tower_nest':
            if index!=0:raise ValueError('Torre: indice attacco non valido')
            if face=='lower' and recipe['bottom_port']:
                return recipe['bottom_port_x'],recipe['bottom_port_y'],0,recipe['bottom_port_diameter'],recipe['base_height']-recipe['seat_depth']
            if face=='upper' and recipe['top_port'] and not recipe['top_plug']:
                return recipe['top_port_x'],recipe['top_port_y'],recipe['base_height']-recipe['seat_depth']+recipe['tube_height']+recipe['lid_thickness']+recipe['top_port_height'],recipe['top_port_diameter'],recipe['top_port_height']
            raise ValueError('Attacco torre non disponibile')
        ports=[p for p in recipe.get('vertical_ports',[]) or [] if p['face']==face]
        if not 0<=index<len(ports):raise ValueError('Attacco Z non presente')
        p=ports[index]
        if p.get('plugged',False):raise ValueError('Attacco Z chiuso da tappo')
        if face=='lower':return p['x'],p['y'],0,p['diameter'],recipe['floor']
        roles={byid[k].get('mechanical_role'):byid[k] for k in instance.members if k in byid}
        part=roles.get('panel',roles.get('lid'))
        if not part or 'assembly_pose' not in part:raise ValueError('Sede superiore mancante')
        depth=part['timeline']['height'];z=part['assembly_pose']['position'][2]-instance.location[2]+depth
        return p['x'],p['y'],z,p['diameter'],depth
    x,y,z,d,t=port(a,parent,'upper',mate.lower_index);u,v,w,e,k=port(b,child,'lower',mate.upper_index)
    s=mate.adapter
    if abs(d-s['lower_diameter'])>1e-8 or abs(e-s['upper_diameter'])>1e-8 or s['lower_insert']>t+1e-8 or s['upper_insert']>k+1e-8:
        raise ValueError('Raccordo persistente incompatibile')
    return (x-u,y-v,z+s['bridge_height']-w),(x,y,z)

class CompositeChild(ParametricModel):
    id: Name
    template_id: Key
    values: Values=Field(default_factory=dict)
    expressions: Formulas=Field(default_factory=dict)
    location: Anchor=Field(default_factory=lambda: Anchor(point=(0,0,0)))
    @model_validator(mode='after')
    def inputs(self):
        if set(self.values)&set(self.expressions):raise ValueError('Parametro figlio definito due volte')
        return self

class AssemblyDefinition(ParametricModel):
    id: Key
    name: Name
    version: Literal[1,2]=1
    predecessor_id: Key|None=None
    source: Literal['snapshot','generator','composite']
    members: list[dict]=Field(default_factory=list,max_length=100)
    recipe: dict=Field(default_factory=dict)
    formulas: Formulas=Field(default_factory=dict)
    bindings: dict[Name,list[str]]=Field(default_factory=dict,max_length=100)
    anchors: dict[Name,Anchor]=Field(default_factory=dict,max_length=32)
    parameters: Values=Field(default_factory=dict)
    children: list[CompositeChild]=Field(default_factory=list,max_length=32)
    @model_validator(mode='after')
    def format(self):
        if self.source=='composite':
            if self.version!=2 or not self.children or self.members or self.recipe or self.bindings:raise ValueError('Definizione composita non valida')
            if len({c.id for c in self.children})!=len(self.children):raise ValueError('ID figli duplicati')
            if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e9 for v in self.parameters.values()):raise ValueError('Parametri pubblici numerici richiesti')
        elif self.version!=1 or self.children or self.parameters:raise ValueError('Campi compositi non ammessi')
        if self.source=='snapshot' and (not self.members or self.recipe):raise ValueError('Snapshot richiede parti, non ricetta')
        if self.source=='generator' and (self.members or self.bindings or not self.recipe):raise ValueError('Generatore richiede una sola ricetta')
        paths=[p for v in self.bindings.values() for p in v]
        if any(not v or len(v)>100 for v in self.bindings.values()) or len(set(paths))!=len(paths):raise ValueError('Binding duplicati o vuoti')
        return self
class SliderConstraint(ParametricModel):
    axis: Vec
    origin: Vec
    minimum: float = Field(ge=-10000,le=10000)
    maximum: float = Field(ge=-10000,le=10000)
    travel: float = Field(ge=-10000,le=10000)
    @model_validator(mode='after')
    def limits(self):
        if not math.isclose(math.hypot(*self.axis),1,abs_tol=1e-8):raise ValueError('Asse del giunto non unitario')
        if not self.minimum<=self.travel<=self.maximum or self.minimum>=self.maximum:raise ValueError('Corsa fuori limite o intervallo non valido')
        return self
    def position(self,parent):
        return tuple(p+o+a*self.travel for p,o,a in zip(parent,self.origin,self.axis))
class RevoluteConstraint(ParametricModel):
    pivot: Vec=(0,0,0) # relative to parent translation
    axis: Vec=(0,0,1)
    origin: Vec # zero-angle location relative to parent
    minimum: float=Field(ge=-3600,le=3600)
    maximum: float=Field(ge=-3600,le=3600)
    angle: float=Field(default=0,ge=-3600,le=3600)
    @model_validator(mode='after')
    def limits(self):
        if not math.isclose(math.hypot(*self.axis),1,abs_tol=1e-8):raise ValueError('Asse del giunto non unitario')
        if not self.minimum<self.maximum or not self.minimum<=0<=self.maximum or not self.minimum<=self.angle<=self.maximum:raise ValueError('Limiti angolari non validi')
        return self
    @staticmethod
    def rotate(point,pivot,angle,axis=(0,0,1)):
        return rotate_point(point,pivot,axis,math.radians(angle))
    def position(self,parent):
        return tuple(a+b for a,b in zip(parent,self.rotate(self.origin,self.pivot,self.angle,self.axis)))
class GearCoupling(ParametricModel):
    driver: Key
    driver_teeth: int=Field(ge=4,le=500)
    driven_teeth: int=Field(ge=4,le=500)
    internal: bool=False
    driver_zero: float
    driven_zero: float
    def angle(self,driver_angle):
        return self.driven_zero+(driver_angle-self.driver_zero)*self.driver_teeth/self.driven_teeth*(1 if self.internal else -1)
class ParameterLink(ParametricModel):
    source_instance: Key
    source_parameter: Name
    scale: float=Field(default=1,ge=-1000000,le=1000000)
    offset: float=Field(default=0,ge=-1000000000,le=1000000000)

    def evaluate(self, value):
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
            raise ValueError('Sorgente del collegamento non numerica')
        result=value*self.scale+self.offset
        if not math.isfinite(result) or abs(result)>1e9:
            raise ValueError('Risultato collegamento fuori limite')
        return result

class FormulaSource(ParametricModel):
    source_instance: Key
    source_parameter: Name

class ElectronicFormulaSource(ParametricModel):
    electronic_instance: Key
    dimension: Literal['width','length','height','pcb_thickness']
    captured_value: float=Field(default=0,ge=0,le=500)
    component_id: Key|None=None

class FormulaLink(ParametricModel):
    expression: str=Field(min_length=1,max_length=200)
    sources: dict[Name,FormulaSource|ElectronicFormulaSource]=Field(min_length=1,max_length=16)

    @model_validator(mode='after')
    def validate_expression(self):
        try: tree=ast.parse(self.expression,mode='eval')
        except SyntaxError as e: raise ValueError('Formula non valida') from e
        names={node.id for node in ast.walk(tree) if isinstance(node,ast.Name)}
        if names!=set(self.sources):raise ValueError('Alias formula non corrispondenti alle sorgenti')
        # Validate syntax without evaluating at artificial values (division could be zero).
        allowed=(ast.Expression,ast.Constant,ast.Name,ast.Load,ast.BinOp,ast.UnaryOp,ast.Add,ast.Sub,ast.Mult,ast.Div,ast.UAdd,ast.USub)
        nodes=list(ast.walk(tree))
        if len(nodes)>80 or any(not isinstance(node,allowed) for node in nodes):raise ValueError('Formula non consentita o troppo complessa')
        for node in nodes:
            if isinstance(node,ast.Constant) and (type(node.value) not in (int,float) or abs(node.value)>1e9):raise ValueError('Costante formula non valida')
        return self

ParameterBinding=ParameterLink|FormulaLink

def binding_sources(link):
    return [ref for ref in link.sources.values() if isinstance(ref,FormulaSource)] if isinstance(link,FormulaLink) else [link]

def binding_value(link,instances):
    if isinstance(link,FormulaLink):
        values={alias:src.captured_value if isinstance(src,ElectronicFormulaSource) else instances[src.source_instance].values[src.source_parameter] for alias,src in link.sources.items()}
        key='formula_result'
        while key in values:key+='x'
        return FormulaEngine.resolve({**values,key:0},{key:link.expression})[key]
    return link.evaluate(instances[link.source_instance].values[link.source_parameter])

class AssemblyInstance(ParametricModel):
    id: Key
    template_id: Key
    name: Key
    values: Values=Field(default_factory=dict)
    location: Vec=(0,0,0)
    members: list[Key]=Field(min_length=1,max_length=100)
    fingerprint: str=Field(pattern=r'^[0-9a-f]{64}$')
    parent: Key|None=None
    slider: SliderConstraint|None=None
    revolute: RevoluteConstraint|None=None
    gear_coupling: GearCoupling|None=None
    mate: PointMate|NestMate|ModuleMate|None=None
    parameter_links: dict[Name,ParameterBinding]=Field(default_factory=dict,max_length=100)
class DefineAssembly(ParametricModel):
    kind: Literal['assembly_define']='assembly_define'
    name: Name
    object_ids: list[Key]=Field(min_length=1,max_length=100)
    bindings: dict[Name,list[str]]|None=None
    use_generator: bool=True
    formulas: Formulas=Field(default_factory=dict)
class DefineGenerator(ParametricModel):
    kind: Literal['assembly_generator']='assembly_generator'
    name: Name
    recipe: dict
    formulas: Formulas=Field(default_factory=dict)
class DefineComposite(ParametricModel):
    kind: Literal['assembly_composite']='assembly_composite'
    name: Name
    parameters: Values=Field(default_factory=dict)
    children: list[CompositeChild]=Field(min_length=1,max_length=32)
    formulas: Formulas=Field(default_factory=dict)


class ReviseAssembly(ParametricModel):
    kind: Literal['assembly_revise']='assembly_revise'
    template: Key
    name: Name
    changes: dict=Field(min_length=1,max_length=7)

class MigrateAssembly(ParametricModel):
    kind: Literal['assembly_migrate']='assembly_migrate'
    instance: Key
    template: Key
    values: Values=Field(default_factory=dict)


def revision_root(definitions, key):
    seen=set()
    while True:
        if key in seen:raise ValueError('Ciclo fra revisioni di classe')
        if key not in definitions:raise ValueError('Revisione precedente mancante: '+key)
        seen.add(key);d=definitions[key]
        if d.predecessor_id is None:return key
        parent=definitions.get(d.predecessor_id)
        if parent is None:raise ValueError('Revisione precedente mancante: '+d.predecessor_id)
        if d.source!=parent.source or d.version!=parent.version:raise ValueError('Formato incompatibile fra revisioni')
        key=d.predecessor_id


def validate_revision_graph(definitions):
    for key in definitions:revision_root(definitions,key)


def validate_composite_graph(definitions):
    """Check every path, including unused definitions; cap expansion before CAD work."""
    memo={};active=set()
    def visit(key):
        if key in active:raise ValueError('Ciclo fra definizioni composite')
        if key in memo:return memo[key]
        if key not in definitions:raise ValueError('Definizione figlia mancante: '+key)
        d=definitions[key];active.add(key)
        if d.source!='composite':result=(1,1)
        else:
            entries=[visit(c.template_id) for c in d.children]
            result=(1+max(x[0] for x in entries),sum(x[1] for x in entries))
            if result[0]>8 or result[1]>100:raise ValueError('Composizione troppo grande o profonda')
        active.remove(key);memo[key]=result;return result
    for key in definitions:visit(key)

class InstantiateAssembly(ParametricModel):
    kind: Literal['assembly_instantiate']='assembly_instantiate'
    template: Key
    values: Values=Field(default_factory=dict)
    name: Key|None=None
    location: Vec=(0,0,0)
class UpdateAssembly(ParametricModel):
    kind: Literal['assembly_update']='assembly_update'
    instance: Key
    values: Values=Field(default_factory=dict)
    location: Vec|None=None
class LinkParameter(ParametricModel):
    kind: Literal['assembly_parameter_link']='assembly_parameter_link'
    instance: Key
    parameter: Name
    link: ParameterBinding

class RefreshElectronicParameters(ParametricModel):
    kind: Literal['assembly_electronic_refresh']='assembly_electronic_refresh'

class TransactionUpdate(ParametricModel):
    instance: Key
    values: Values=Field(min_length=1)

class ParametricTransaction(ParametricModel):
    kind: Literal['assembly_transaction']='assembly_transaction'
    updates: list[TransactionUpdate]=Field(default_factory=list,max_length=32)
    refresh_electronics: StrictBool=False
    # Explicit request only; {} reuses an existing spatial plan.
    spatial: SpatialDependencySettings|None=None

    @model_validator(mode='after')
    def nonempty(self):
        if not (self.updates or self.refresh_electronics or self.spatial is not None):
            raise ValueError('Transazione vuota')
        return self

class UnlinkParameter(ParametricModel):
    kind: Literal['assembly_parameter_unlink']='assembly_parameter_unlink'
    instance: Key
    parameter: Name


def parameter_order(instances, definitions, *, check_values=False):
    """Validate links and return stable source-first order (one node per instance)."""
    done=set();active=set();order=[]
    def visit(key):
        if key in active:raise ValueError('Ciclo fra parametri di assemblaggio')
        if key in done:return
        active.add(key);i=instances[key]
        d=definitions.get(i.template_id)
        if d is None:raise ValueError('Definizione assemblaggio mancante')
        for target,link in sorted(i.parameter_links.items()):
            if target not in i.values or target in d.formulas:
                raise ValueError('Destinazione sconosciuta o derivata')
            value=i.values[target]
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
                raise ValueError('Destinazione del collegamento non numerica')
            for ref in binding_sources(link):
                source=instances.get(ref.source_instance)
                if source is None or ref.source_parameter not in source.values:
                    raise ValueError('Sorgente collegamento mancante')
                v=source.values[ref.source_parameter]
                if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v):
                    raise ValueError('Sorgente del collegamento non numerica')
                visit(source.id)
            # During propagation old downstream values may be transiently inconsistent.
            if check_values:
                expected=binding_value(link,instances)
                if not math.isclose(value,expected,rel_tol=0,abs_tol=1e-8):
                    raise ValueError('Valore collegato non sincronizzato: '+target)
        active.remove(key);done.add(key);order.append(key)
    for key in sorted(instances):visit(key)
    return order

class CopyAssembly(ParametricModel):
    kind: Literal['assembly_copy']='assembly_copy'
    instance: Key
    values: Values=Field(default_factory=dict)
    name: Key|None=None
    location: Vec|None=None
class AttachAssembly(ParametricModel):
    kind: Literal['assembly_attach']='assembly_attach'
    instance: Key
    parent: Key|None=None
    offset: Vec|None=None
class DetachAssembly(ParametricModel):
    kind: Literal['assembly_detach']='assembly_detach'
    instance: Key
class DeleteAssembly(ParametricModel):
    kind: Literal['assembly_delete']='assembly_delete'
    instance: Key
class ImportAssembly(ParametricModel):
    kind: Literal['assembly_import']='assembly_import'
    definition: AssemblyDefinition
class DefineSlider(ParametricModel):
    kind: Literal['assembly_slider_define']='assembly_slider_define'
    instance: Key
    parent: Key
    axis: Vec=(0,0,1)
    minimum: float = Field(default=0,ge=-10000,le=10000)
    maximum: float = Field(default=20,ge=-10000,le=10000)
    travel: float = Field(default=0,ge=-10000,le=10000)
    origin: Vec|None=None
class SetSlider(ParametricModel):
    kind: Literal['assembly_slider_set']='assembly_slider_set'
    instance: Key
    travel: float = Field(ge=-10000,le=10000)
class ReleaseSlider(ParametricModel):
    kind: Literal['assembly_slider_release']='assembly_slider_release'
    instance: Key
class DefineRevolute(ParametricModel):
    kind: Literal['assembly_revolute_define']='assembly_revolute_define'
    instance: Key
    parent: Key
    pivot: Vec|None=None
    axis: Vec=(0,0,1)
    minimum: float=Field(default=-180,ge=-3600,le=3600)
    maximum: float=Field(default=180,ge=-3600,le=3600)
class SetRevolute(ParametricModel):
    kind: Literal['assembly_revolute_set']='assembly_revolute_set'
    instance: Key
    angle: float=Field(ge=-3600,le=3600)
class ReleaseRevolute(ParametricModel):
    kind: Literal['assembly_revolute_release']='assembly_revolute_release'
    instance: Key
class CoupleGears(ParametricModel):
    kind: Literal['assembly_gear_couple']='assembly_gear_couple'
    instance: Key
    driver: Key
    driver_teeth: int=Field(ge=4,le=500)
    driven_teeth: int=Field(ge=4,le=500)
    internal: bool=False
class UncoupleGears(ParametricModel):
    kind: Literal['assembly_gear_uncouple']='assembly_gear_uncouple'
    instance: Key
class DefineAnchor(ParametricModel):
    kind: Literal['assembly_anchor_define']='assembly_anchor_define'
    template: Key
    name: Name
    point: tuple[float|str,float|str,float|str]
class MateAnchors(ParametricModel):
    kind: Literal['assembly_anchor_mate']='assembly_anchor_mate'
    instance: Key
    parent: Key
    own: Name
    target: Name
    offset: Vec=(0,0,0)
class MateNest(ParametricModel):
    kind: Literal['assembly_nest_mate']='assembly_nest_mate'
    instance: Key
    parent: Key
    axis: Literal['x','y']='x'

class MateModule(ParametricModel):
    kind: Literal['assembly_module_mate']='assembly_module_mate'
    instance: Key
    parent: Key
    mode: Literal['rail','key','vertical']
    axis: Literal['x','y','z']
    adapter: dict|None=None
    lower_index: int=Field(default=0,ge=0,le=7)
    upper_index: int=Field(default=0,ge=0,le=7)

class ReleaseMate(ParametricModel):
    kind: Literal['assembly_anchor_release']='assembly_anchor_release'
    instance: Key
AssemblyCommands=ParametricTransaction|RefreshElectronicParameters|ReviseAssembly|MigrateAssembly|DefineComposite|LinkParameter|UnlinkParameter|DefineAnchor|MateAnchors|MateNest|MateModule|ReleaseMate|DefineRevolute|SetRevolute|ReleaseRevolute|CoupleGears|UncoupleGears|DefineSlider|SetSlider|ReleaseSlider|DefineAssembly|DefineGenerator|InstantiateAssembly|UpdateAssembly|CopyAssembly|AttachAssembly|DetachAssembly|DeleteAssembly|ImportAssembly
