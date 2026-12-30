"""Bounded planar face references and shared machining parameters."""
from typing import Annotated, Literal
import math
from pydantic import Field, ConfigDict, model_validator
from sqlmodel import SQLModel

Scalar=Annotated[float,Field(ge=-100000,le=100000)]
Vec=tuple[Scalar,Scalar,Scalar]
Fraction=Annotated[float,Field(ge=0,le=1)]
class FaceModel(SQLModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class FacePick(FaceModel):
    point: Vec
    normal: Vec
    x_dir: Vec|None=None
    @model_validator(mode='after')
    def vectors(self):
        if math.hypot(*self.normal)<1e-8:raise ValueError('Normale nulla')
        if self.x_dir is not None and math.hypot(*self.x_dir)<1e-8:raise ValueError('Direzione U nulla')
        return self

class PlanarFaceAnchor(FaceModel):
    """Versioned geometric descriptor, not a persistent OCCT topology ID."""
    version: Literal[1] = 1
    uv: tuple[Fraction,Fraction]
    plane_fraction: Fraction
    footprint: tuple[Fraction,Fraction,Fraction,Fraction]
    outer_edges: tuple[str,...] = Field(min_length=1,max_length=512)
    inner_edges: tuple[tuple[str,...],...] = Field(default=(),max_length=128)

    @model_validator(mode='after')
    def bounds(self):
        u0,u1,v0,v1=self.footprint
        if u1<=u0 or v1<=v0:raise ValueError('Impronta faccia degenere')
        if any(not loop or len(loop)>512 for loop in self.inner_edges):raise ValueError('Contorno faccia non valido')
        return self

class FaceReference(FaceModel):
    fractions: tuple[Fraction,Fraction,Fraction]
    normal: Vec
    x_dir: Vec
    anchor: PlanarFaceAnchor | None = None

class FastenerParameters(FaceModel):
    style: Literal['magnet_round','magnet_rect','pilot','heat_insert','counterbore','nut_trap','countersink']='magnet_round'
    x: float=Field(default=0,ge=-1000,le=1000)
    y: float=Field(default=0,ge=-1000,le=1000)
    diameter: float=Field(default=6,ge=1,le=40)
    length: float=Field(default=6,ge=1,le=40)
    depth: float=Field(default=2,ge=.3,le=40)
    clearance: float=Field(default=.15,ge=0,le=1)
    bore: float=Field(default=3.2,ge=.5,le=20)
    backing: float=Field(default=.8,ge=.5,le=8)
    boss_diameter: float=Field(default=10,ge=2,le=60)
    boss_height: float=Field(default=0,ge=0,le=30)
    mirror_x: bool=False
    mirror_y: bool=False

class HatchParameters(FaceModel):
    opening_width: float=Field(default=36,ge=12,le=150)
    opening_length: float=Field(default=24,ge=12,le=150)
    overlap: float=Field(default=6,ge=3,le=15)
    frame_thickness: float=Field(default=4,ge=2,le=12)
    panel_thickness: float=Field(default=3,ge=1.5,le=10)
    rail_wall: float=Field(default=2.4,ge=1.5,le=6)
    clearance: float=Field(default=.25,ge=.1,le=1)
    stop: Literal['screw','open']='screw'
    magnet: Literal['none','round']='round'
    magnet_diameter: float=Field(default=4,ge=2,le=12)
    magnet_thickness: float=Field(default=1.5,ge=.5,le=5)
    glue_clearance: float=Field(default=.15,ge=0,le=.5)
    layout: Literal['print','assembly','open']='assembly'

class GridParameters(FaceModel):
    pattern: Literal['square','hex','round','diamond','triangle','voronoi']='hex'
    pitch: float=Field(default=9,ge=2,le=100)
    web: float=Field(default=1.6,ge=.5,le=40)
    border: float=Field(default=3,ge=.5,le=100)
    depth: float=Field(default=3,ge=.5,le=50)
    angle: float=Field(default=0,ge=-180,le=180)
    pitch_right: float=Field(default=0,ge=0,le=100) # zero = uniform
    protect_x: float=Field(default=0,ge=-1000,le=1000)
    protect_y: float=Field(default=0,ge=-1000,le=1000)
    protect_radius: float=Field(default=0,ge=0,le=500)
    seed: int=Field(default=0,ge=0,le=2**31-1)
    @model_validator(mode='after')
    def grid_dimensions(self):
        if min(self.pitch,self.pitch_right or self.pitch)-self.web<.5:raise ValueError('Passo troppo piccolo rispetto alla nervatura')
        return self

class OpeningParameters(FaceModel):
    width: float=Field(default=18,ge=2,le=200)
    length: float=Field(default=12,ge=2,le=200)
    depth: float=Field(default=4,ge=.5,le=100)
    border: float=Field(default=1,ge=.5,le=10)
    through: bool=True

class CartridgeParameters(FaceModel):
    opening_width: float=Field(default=12,ge=4,le=80)
    opening_length: float=Field(default=10,ge=4,le=80)
    overlap: float=Field(default=4,ge=2,le=15)
    frame_thickness: float=Field(default=4,ge=2,le=12)
    panel_thickness: float=Field(default=2.5,ge=1.5,le=8)
    rail_wall: float=Field(default=2,ge=1.5,le=6)
    clearance: float=Field(default=.25,ge=.1,le=.8)
    pin_diameter: float=Field(default=3,ge=2,le=6)
    pin_embed: float=Field(default=2.5,ge=1,le=8)
    pin_lock: Literal['free','bayonet','bayonet_guarded']='free'
    pin_lug: float=Field(default=1,ge=.6,le=2)
    pin_unlock_stroke: float=Field(default=1.4,ge=1.2,le=3)
    pin_captive: bool=False
    grip_height: float=Field(default=3,ge=1,le=8)
    mount_diameter: float=Field(default=3.2,ge=0,le=6)
    variant: Literal['open','blind']='blind'

class MountedCartridgeParameters(CartridgeParameters):
    wall_depth: float=Field(default=4,ge=1,le=80)
    recess_depth: float=Field(default=0,ge=0,le=12)
    recess_clearance: float=Field(default=.25,ge=.1,le=1)
    pilot_diameter: float=Field(default=2.2,ge=.5,le=5)
    pilot_depth: float=Field(default=2,ge=.5,le=30)

class SideCartridge(MountedCartridgeParameters):
    wall_depth: float|None=Field(default=None,ge=1,le=80)
    side: Literal['left','right','top','bottom']='right'
    extract_direction: Literal['up','down']='up'
    offset: float=Field(default=0,ge=-150,le=150)
    z: float=Field(default=26,ge=0,le=200)

class FacePartRecipe(FaceModel):
    host_id: str
    feature_id: str
    role: Literal['panel','stop','cartridge_frame','cartridge_insert','cartridge_pin','cartridge_keeper_left','cartridge_keeper_right']


def cartridge_roles(params):
    roles={'cartridge_frame','cartridge_insert','cartridge_pin'}
    if params.get('pin_captive',False):roles.update(('cartridge_keeper_left','cartridge_keeper_right'))
    return roles

def check_face_links(objects):
    """Protect linked hatch children against orphaning, duplicate roles and cuts."""
    expected={};actual={}
    for o in objects:
        for f in o.get('timeline',{}).get('features',[]):
            if f.get('kind') in ('face_fastener','face_opening','face_grid','face_hatch','face_cartridge','face_joint') and any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Lavorazione su faccia: modifica le quote, non la scala del solido')
            if f.get('kind') in ('face_hatch','face_cartridge'):
                if not f.get('enabled',True) or o.get('cuts'):raise ValueError('Sportello montato: rimuovi il gruppo tramite il comando dedicato; niente tagli esterni sul supporto')
                expected[(o['id'],f['id'])]=(cartridge_roles(f) if f['kind']=='face_cartridge' else {'panel','stop'} if f.get('stop','screw')=='screw' else {'panel'})
        if o.get('type')=='face_part':
            r=FacePartRecipe.model_validate(o.get('face_part_recipe'));key=(r.host_id,r.feature_id)
            roles=actual.setdefault(key,set())
            if r.role in roles:raise ValueError('Ruolo sportello duplicato')
            roles.add(r.role)
            if o.get('cuts') or any(abs(v)>1e-8 for v in o['position']+o['rotation']) or any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Parte sportello dipendente: modifica il corpo sorgente o la ricetta')
    if expected!=actual:raise ValueError('Parti sportello collegate mancanti o orfane: usa aggiornamento/rimozione dedicati')
    child_ids={o['id'] for o in objects if o.get('type')=='face_part'}
    if any(child_ids.intersection(o.get('cuts',[])) for o in objects):raise ValueError('Una parte sportello collegata non può essere un utensile booleano esterno')

class CouplingParameters(FaceModel):
    style: Literal['peg','tongue','trapezoid','magnet','portal','screw','dovetail','snap','gasket','hinge']='peg'
    diameter: float=Field(default=6,ge=1,le=40)
    width: float=Field(default=12,ge=2,le=100)
    length: float=Field(default=8,ge=2,le=100)
    depth: float=Field(default=3,ge=.5,le=30)
    clearance: float=Field(default=.25,ge=.05,le=1)
    backing: float=Field(default=1,ge=.5,le=8)
    taper: float=Field(default=.65,ge=.3,le=1)
    collar: float=Field(default=2,ge=1,le=8)
    wall_a: float=Field(default=5,ge=1,le=50)
    wall_b: float=Field(default=5,ge=1,le=50)
    separation: float=Field(default=0,ge=0,le=100)
    angle: float=Field(default=0,ge=0,le=360)

    @model_validator(mode="after")
    def motion_fields(self):
        if self.style == "hinge" and self.angle > 90:raise ValueError("Apertura cerniera max 90°")
        if self.style not in ("hinge","snap") and self.angle:raise ValueError("Angolo disponibile solo per cerniera o snap-fit")
        if self.style in ("hinge","snap") and self.separation:raise ValueError("Separazione non disponibile per questo giunto")
        return self


def check_coupling_links(objects):
    pairs={}
    for o in objects:
        features=[f for f in o.get('timeline',{}).get('features',[]) if f.get('kind')=='face_coupling']
        if len(features)>1:
            tail=o['timeline']['features'][next(i for i,f in enumerate(o['timeline']['features']) if f.get('kind')=='face_coupling'):]
            if any(f.get('kind')!='face_coupling' for f in tail):raise ValueError('Giunzioni multiple: mantieni le lavorazioni accoppiate in coda alla timeline')
        for f in features:
            if not f.get('enabled',True) or o.get('cuts') or any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Giunzione accoppiata: usa i comandi dedicati, senza scala o tagli esterni')
            if o.get('template_id'):raise ValueError('Giunzione accoppiata non ammessa in classe a corpo singolo')
            pairs.setdefault(f['coupling_id'],[]).append((o,f))
    coupled_ids={o['id'] for pair in pairs.values() for o,_ in pair}
    if any(coupled_ids.intersection(o.get('cuts',[])) for o in objects):raise ValueError('Corpo accoppiato non utilizzabile come utensile booleano esterno')
    pins={}
    for o in objects:
        if o.get("coupling_pin"):
            cid=o["coupling_pin"]
            if cid in pins or o["type"]!="cylinder" or o.get("cuts") or o.get("template_id") or any(abs(v-1)>1e-8 for v in o["scale"]):raise ValueError("Perno cerniera collegato non valido")
            pins[cid]=o
    if set(pins)!={cid for cid,pair in pairs.items() if pair[0][1].get("style")=="hinge"}:raise ValueError("Perno cerniera mancante o orfano")
    if any({p["id"] for p in pins.values()}.intersection(o.get("cuts",[])) for o in objects):raise ValueError("Perno collegato non utilizzabile come utensile")
    for pair in pairs.values():
        if len(pair)!=2 or len({o['id'] for o,_ in pair})!=2 or {f['role'] for _,f in pair}!={'a','b'}:raise ValueError('Giunzione faccia-faccia orfana: modifica/rimuovi la coppia insieme')
        instance=pair[0][0].get('assembly_instance_id')
        if pair[1][0].get('assembly_instance_id')!=instance:raise ValueError('Giunzione tra istanze diverse non supportata')
        params=[CouplingParameters.model_validate({k:v for k,v in f.items() if k in CouplingParameters.model_fields}).model_dump() for _,f in pair]
        if instance and (params[0]['angle'] or params[0]['separation']):raise ValueError('Classe accoppiata: solo posa chiusa')
        if params[0]!=params[1]:raise ValueError('Parametri non coerenti tra le due facce: usa aggiornamento coppia')
        if params[0]["style"]=="hinge":
            pin=pins[pair[0][1]["coupling_id"]];p=pin["params"]
            if pin.get("assembly_instance_id")!=instance:raise ValueError("Perno in istanza diversa")
            if abs(p["radius"]-params[0]["diameter"]/2)>1e-8 or abs(p["height"]-params[0]["width"]-2)>1e-8:raise ValueError("Quote perno non coerenti: aggiorna la coppia")

    # A multi-edge connected component is a rigid closed assembly in v2.4.
    remaining=set(pairs)
    while remaining:
        group={remaining.pop()}; bodies={o['id'] for cid in group for o,_ in pairs[cid]}
        while True:
            more={cid for cid in remaining if any(o['id'] in bodies for o,_ in pairs[cid])}
            if not more:break
            remaining-=more;group|=more;bodies|={o['id'] for cid in more for o,_ in pairs[cid]}
        if len(group)>1 and any(f.get('angle',0) or f.get('separation',0) for cid in group for _,f in pairs[cid]):
            raise ValueError('Gruppo con più giunzioni: supportata soltanto la posa chiusa; sgancia prima i vincoli')
