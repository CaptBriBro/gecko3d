"""Parametric independent enclosure cartridge, all dimensions in mm.
No boolean attachment to an organic mesh; fit report is envelope-only.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from io import BytesIO
import json, math
import cadquery as cq
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class MountPost(Strict):
    xy_mm:tuple[float,float]
    diameter_mm:float=Field(default=6,gt=0,le=30)
    height_mm:float=Field(default=5,gt=0,le=100)
    pilot_mm:float=Field(default=2.5,ge=0,le=20)
    pilot_depth_mm:float=Field(default=3,ge=0,le=100)
    @model_validator(mode='after')
    def dimensions(self):
        if bool(self.pilot_mm)!=bool(self.pilot_depth_mm):raise ValueError('Foro e profondità devono essere entrambi presenti o assenti')
        if self.pilot_mm and (self.diameter_mm-self.pilot_mm<1.6 or self.height_mm-self.pilot_depth_mm<.8):raise ValueError('Parete o fondo del pilota insufficienti')
        return self

class CartridgeRecipe(Strict):
    width_mm:float=Field(default=80,ge=20,le=300)
    depth_mm:float=Field(default=55,ge=20,le=300)
    height_mm:float=Field(default=24,ge=8,le=150)
    wall_mm:float=Field(default=2.5,ge=1,le=15)
    floor_mm:float=Field(default=3,ge=1,le=20)
    corner_mm:float=Field(default=4,ge=0,le=30)
    lid_mm:float=Field(default=3,ge=1,le=20)
    lip_depth_mm:float=Field(default=2.5,ge=0,le=15)
    lip_wall_mm:float=Field(default=1.2,ge=.8,le=10)
    fit_clearance_mm:float=Field(default=.35,ge=.1,le=3)
    screw_xy_mm:list[tuple[float,float]]=Field(default_factory=lambda:[(-31,-18),(31,-18),(-31,18),(31,18)],min_length=2,max_length=12)
    boss_diameter_mm:float=Field(default=7,ge=3,le=30)
    screw_clearance_mm:float=Field(default=3.4,ge=1,le=20)
    screw_pilot_mm:float=Field(default=2.6,ge=.8,le=15)
    screw_depth_mm:float=Field(default=8,ge=1,le=50)
    head_diameter_mm:float=Field(default=6,ge=0,le=30)
    head_depth_mm:float=Field(default=1.5,ge=0,le=15)
    posts:list[MountPost]=Field(default_factory=lambda:[MountPost(xy_mm=(x,y)) for x in (-19,19) for y in (-10,10)],max_length=24)
    frame_opening_mm:tuple[float,float]|None=None
    panel_overlap_mm:float=Field(default=2,ge=.8,le=10)
    panel_thickness_mm:float=Field(default=1,ge=.5,le=10)
    panel_clearance_mm:float=Field(default=.25,ge=.1,le=2)
    @model_validator(mode='after')
    def dimensions(self):
        w,d,h=self.width_mm,self.depth_mm,self.height_mm;wi,di=w-2*self.wall_mm,d-2*self.wall_mm
        if min(wi,di)<8 or not self.floor_mm<h or self.corner_mm>=min(w,d)/2:raise ValueError('Dimensioni guscio incompatibili')
        if self.lip_depth_mm and (self.lip_depth_mm>=h-self.floor_mm or min(wi,di)-2*(self.fit_clearance_mm+self.lip_wall_mm)<=2):raise ValueError('Labbro incompatibile')
        if self.screw_pilot_mm>=self.screw_clearance_mm or self.boss_diameter_mm-self.screw_pilot_mm<2 or self.screw_depth_mm>h-self.floor_mm-.8:raise ValueError('Boss o pilota viti incompatibili')
        if bool(self.head_diameter_mm)!=bool(self.head_depth_mm) or (self.head_depth_mm and (self.head_diameter_mm<=self.screw_clearance_mm or self.head_depth_mm>self.lid_mm-.8)):raise ValueError('Lamatura incompatibile')
        if self.frame_opening_mm:
            a,b=self.frame_opening_mm; ledge=self.panel_overlap_mm+self.panel_clearance_mm
            if min(a,b)<4 or a+2*ledge>w-2*self.wall_mm or b+2*ledge>d-2*self.wall_mm or self.panel_thickness_mm>self.lid_mm-.8:raise ValueError('Pannello o cornice incompatibili')
        return self

@dataclass
class Cartridge:
    body:object
    lid:object
    panel:object|None
    report:dict

def _box(w,d,h,z,r=0):
    s=cq.Workplane('XY').box(w,d,h,centered=(True,True,False))
    if r>1e-8:s=s.edges('|Z').fillet(r)
    return s.val().translate((0,0,z))

def _cyl(xy,d,h,z):return cq.Solid.makeCylinder(d/2,h,cq.Vector(*xy,z))
def _valid(s,name):
    s=s.clean()
    if not s.isValid() or len(s.Solids())!=1 or s.Volume()<=1e-6:raise ValueError(name+' non è un solido unico valido')
    return s

def _overlap(a,b):return a.intersect(b).Volume()

def build_cartridge(recipe:CartridgeRecipe)->Cartridge:
    r=CartridgeRecipe.model_validate(recipe.model_dump());w,d,h=r.width_mm,r.depth_mm,r.height_mm;f=r.floor_mm;t=r.wall_mm;c=r.corner_mm;wi,di=w-2*t,d-2*t;ci=max(0,c-t)
    eps=.05; outer=_box(w,d,h,0,c); cavity=_box(wi,di,h-f+eps,f,ci);body=outer.cut(cavity);lid=_box(w,d,r.lid_mm,h,c)
    ring=None;panel=None
    if r.lip_depth_mm:
        a,b=wi-2*r.fit_clearance_mm,di-2*r.fit_clearance_mm;cr=max(0,ci-r.fit_clearance_mm);lw=r.lip_wall_mm
        ring=_box(a,b,r.lip_depth_mm+eps,h-r.lip_depth_mm,cr).cut(_box(a-2*lw,b-2*lw,r.lip_depth_mm+3*eps,h-r.lip_depth_mm-eps,max(0,cr-lw)))
        lid=lid.fuse(ring)
    seats=[];pilots=[];lid_holes=[];head_holes=[];disks=[]
    for xy in r.screw_xy_mm:
        x,y=xy;diam=max(r.boss_diameter_mm,r.head_diameter_mm,r.screw_clearance_mm)
        disks.append((xy,diam/2))
        head_check=_cyl(xy,max(r.head_diameter_mm,r.screw_clearance_mm)+1.6,r.lid_mm,h)
        if abs(_overlap(head_check,lid)-head_check.Volume())>1e-6:raise ValueError('Foro troppo vicino al bordo del coperchio')
        boss=_cyl(xy,r.boss_diameter_mm,h-f+eps,f-eps)
        if abs(_overlap(boss,outer)-boss.Volume())>1e-6 or _overlap(boss,cavity)<boss.Volume()-math.pi*(r.boss_diameter_mm/2)**2*eps-1e-6:raise ValueError('Torretta fuori dal vano o a contatto con parete')
        if ring is not None and _overlap(boss,ring)>1e-7:raise ValueError('Torretta interferisce con labbro')
        seats.append(boss);pilots.append(_cyl(xy,r.screw_pilot_mm,r.screw_depth_mm+eps,h-r.screw_depth_mm));lid_holes.append(_cyl(xy,r.screw_clearance_mm,r.lid_mm+2*eps,h-eps))
        if r.head_depth_mm:head_holes.append(_cyl(xy,r.head_diameter_mm,r.head_depth_mm+eps,h+r.lid_mm-r.head_depth_mm))
    for p in r.posts:
        if p.height_mm>=h-f-.8:raise ValueError('Distanziale troppo alto')
        disks.append((p.xy_mm,p.diameter_mm/2));s=_cyl(p.xy_mm,p.diameter_mm,p.height_mm+eps,f-eps)
        if _overlap(s,cavity)<s.Volume()-math.pi*(p.diameter_mm/2)**2*eps-1e-6:raise ValueError('Distanziale fuori dal vano o a contatto con parete')
        if ring is not None and _overlap(s,ring)>1e-7:raise ValueError('Distanziale interferisce con labbro')
        seats.append(s)
        if p.pilot_mm:pilots.append(_cyl(p.xy_mm,p.pilot_mm,p.pilot_depth_mm+eps,f+p.height_mm-p.pilot_depth_mm))
    for i,(p,a) in enumerate(disks):
        for q,b in disks[:i]:
            if math.dist(p,q)<a+b+.5:raise ValueError('Fissaggi troppo vicini')
    if r.frame_opening_mm:
        a,b=r.frame_opening_mm;k=r.panel_overlap_mm;pc=r.panel_clearance_mm;pt=r.panel_thickness_mm
        opening=_box(a,b,r.lid_mm+r.lip_depth_mm+2*eps,h-r.lip_depth_mm-eps)
        recess=_box(a+2*(k+pc),b+2*(k+pc),pt+eps,h+r.lid_mm-pt)
        if any(_overlap(_cyl(xy,max(r.head_diameter_mm,r.screw_clearance_mm)+1.6,r.lid_mm,h),recess)>1e-7 for xy in r.screw_xy_mm):raise ValueError('Sede pannello interferisce con viti')
        if ring is not None and _overlap(opening,ring)>1e-7:raise ValueError('Apertura interferisce con labbro')
        lid=lid.cut(opening,recess);panel=_box(a+2*k,b+2*k,pt,h+r.lid_mm-pt)
    body=_valid(body.fuse(*seats).cut(*pilots),'Corpo');lid=_valid(lid.cut(*(lid_holes+head_holes)),'Coperchio')
    if _overlap(body,lid)>1e-6:raise ValueError('Interferenza corpo/coperchio')
    if panel is not None:
        panel=_valid(panel,'Pannello')
        if _overlap(lid,panel)>1e-6 or _overlap(body,panel)>1e-6:raise ValueError('Interferenza pannello')
    for xy in r.screw_xy_mm:
        probe=_cyl(xy,min(r.screw_pilot_mm,r.screw_clearance_mm)*.8,r.screw_depth_mm+r.lid_mm-.1,h-r.screw_depth_mm+.05)
        if _overlap(body,probe)>1e-7 or _overlap(lid,probe)>1e-7:raise ValueError('Foro viti non libero')
    report={'recipe':r.model_dump(mode='json'),'outer_size_mm':[w,d,h+r.lid_mm],'internal_size_mm':[wi,di,h-f],'screw_count':len(r.screw_xy_mm),'post_count':len(r.posts),'volumes_mm3':{'body':body.Volume(),'lid':lid.Volume(),**({'panel':panel.Volume()} if panel else {})},'nominal_assembly_interference_mm3':_overlap(body,lid),'screw_probes_verified':True,'organic_attachment_verified':False,'note':'Cartuccia CAD indipendente; fori pilota non filettati, pannello opzionale senza ritenzione, non verifica resistenza, tenuta o montaggio reale.'}
    return Cartridge(body,lid,panel,report)

def check_enclosure_fit(recipe:CartridgeRecipe,dev8_report:dict,installation_clearance_mm:float=.5):
    """Uses only the prior report's nominal rectangular cavity. No mesh inspection."""
    if not math.isfinite(installation_clearance_mm) or installation_clearance_mm<0:raise ValueError('Gioco installazione non valido')
    size=dev8_report['assembly_size_mm'];c=dev8_report['placement']['clearance_mm']
    if len(size)!=3 or any(not math.isfinite(v) or v<=0 for v in size) or not math.isfinite(c) or c<0:raise ValueError('Report non valido')
    cavity=[v+2*c for v in size];need=[recipe.width_mm,recipe.depth_mm,recipe.height_mm+recipe.lid_mm];remaining=[a-b-2*installation_clearance_mm for a,b in zip(cavity,need)]
    return {'fits_nominal_envelope':min(remaining)>=0,'cavity_mm':cavity,'required_cavity_mm':[v+2*installation_clearance_mm for v in need],'remaining_mm':remaining,'organic_attachment_verified':False,'note':'Assi del vano allineati; non controlla apertura, accesso, mesh o ancoraggio.'}

def export_cartridge(recipe:CartridgeRecipe)->bytes:
    import trimesh
    kit=build_cartridge(recipe);out=BytesIO();checks={}
    with TemporaryDirectory() as tmp,ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,obj in [('body',kit.body),('lid',kit.lid),('panel',kit.panel)]:
            if obj is None:continue
            for ext in ('step','stl'):
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(obj,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    back=cq.importers.importStep(str(p)).val();vol=back.Volume();ok=back.isValid() and len(back.Solids())==1;tol=1e-5
                else:
                    back=trimesh.load(p,force='mesh');vol=float(back.volume);ok=back.is_volume and back.body_count==1;tol=.01
                if not ok or abs(vol-obj.Volume())>max(.1,obj.Volume()*tol):raise ValueError('Reimportazione non valida: '+p.name)
                checks[p.name]={'valid':True,'volume_mm3':vol};z.write(p,p.name)
        kit.report['reimport']=checks;z.writestr('report.json',json.dumps(kit.report,indent=2,allow_nan=False));z.writestr('recipe.json',recipe.model_dump_json(indent=2))
    return out.getvalue()
