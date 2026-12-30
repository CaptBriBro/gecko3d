"""Independent exact CAD kits. Millimetres; no mesh booleans or automatic attachment.
Hinge rotates about local Z. Dovetail translates along local X. Sampled checks
are not continuous collision certification or mechanical load validation.
"""
from math import isfinite
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
import cadquery as cq

class HingeSpec(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    pin_diameter:float=Field(ge=2,le=30,default=5)
    radial_clearance:float=Field(ge=.05,le=2,default=.25)
    wall:float=Field(ge=1,le=15,default=2)
    central_length:float=Field(ge=3,le=80,default=10)
    knuckle_length:float=Field(ge=3,le=50,default=6)
    axial_clearance:float=Field(ge=.1,le=3,default=.3)
    leaf_length:float=Field(ge=6,le=100,default=12)
    leaf_thickness:float=Field(ge=2,le=20,default=3)
    mounting_diameter:float=Field(ge=1,le=15,default=3)
    @model_validator(mode='after')
    def dimensions(self):
        if self.mounting_diameter+2>min(self.central_length,self.leaf_length-2):raise ValueError('Materiale insufficiente intorno ai fori di fissaggio')
        if self.leaf_thickness>2*(self.pin_diameter/2+self.radial_clearance+self.wall):raise ValueError('Foglia troppo spessa per il barilotto')
        return self

class SliderSpec(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    rail_length:float=Field(ge=15,le=200,default=50)
    carriage_length:float=Field(ge=5,le=100,default=20)
    base_width:float=Field(ge=5,le=50,default=12)
    neck_width:float=Field(ge=2,le=45,default=7)
    height:float=Field(ge=3,le=30,default=5)
    wall:float=Field(ge=1,le=15,default=3)
    clearance:float=Field(ge=.1,le=2,default=.25)
    @model_validator(mode='after')
    def dimensions(self):
        if self.rail_length<=self.carriage_length or self.base_width-self.neck_width<=2*self.clearance+.5 or self.height<=2*self.clearance:raise ValueError('Dimensioni incompatibili con guida a coda di rondine')
        return self

def box(x,y,z,dx,dy,dz):return cq.Solid.makeBox(dx,dy,dz,cq.Vector(x,y,z))
def cyl(radius,height,z):return cq.Solid.makeCylinder(radius,height,cq.Vector(0,0,z))
def checked(shape):
    if not shape.isValid() or len(shape.Solids())!=1 or shape.Volume()<=0:raise ValueError('Kit CAD non valido o disconnesso')
    return shape

def hinge(spec=HingeSpec()):
    s=HingeSpec.model_validate(spec.model_dump() if isinstance(spec,HingeSpec) else spec)
    p=s.pin_diameter/2;b=p+s.radial_clearance;r=b+s.wall;h=s.central_length/2;k=s.knuckle_length;g=s.axial_clearance;t=s.leaf_thickness;l=s.leaf_length;end=h+g+k
    # Fixed leaf spine stays beyond the moving barrel; connections only at outer knuckles.
    x=-r-s.radial_clearance-l
    fixed=box(x,-t/2,-end,l,t,2*end)
    for z in (-end,h+g):
        ring=cyl(r,k,z).cut(cyl(b,k+.02,z-.01))
        connector=box(x,-t/2,z,l+s.radial_clearance+r-b-.2,t,k)
        fixed=fixed.fuse(ring,connector)
    fixed=fixed.cut(cyl(b,2*end+.02,-end-.01))
    moving=cyl(r,2*h,-h).fuse(box(b+.1,-t/2,-h,r-b+l-.1,t,2*h)).cut(cyl(b,2*h+.02,-h-.01))
    # transverse mounting holes (Y); no intersection with the bore.
    for side in (-1,1):
        drill=cq.Solid.makeCylinder(s.mounting_diameter/2,t+.02,cq.Vector(side*(r+s.radial_clearance+l/2) if side<0 else r+l/2,-t/2-.01,0),cq.Vector(0,1,0))
        if side<0:fixed=fixed.cut(drill)
        else:moving=moving.cut(drill)
    pin=cyl(p,2*end+.02,-end-.01).fuse(cyl(min(r-.1,p+1),max(1,s.wall/2),-end-max(1,s.wall/2)))
    return {n:checked(v.clean()) for n,v in [('fixed',fixed),('moving',moving),('pin',pin)]}

def slider(spec=SliderSpec()):
    from shapely.geometry import Polygon
    s=SliderSpec.model_validate(spec.model_dump() if isinstance(spec,SliderSpec) else spec)
    w,n,h,g=s.base_width/2,s.neck_width/2,s.height,s.clearance
    # Cross section in YZ, extruded along X. Open axial ends, no mechanical stops.
    pts=[(-w,0),(w,0),(n,h),(n,h+s.wall),(-n,h+s.wall),(-n,h)]
    def extrude(points,L):return cq.Workplane('YZ',origin=(-L/2,0,0)).polyline(points).close().extrude(L).val()
    male=extrude(pts,s.carriage_length)
    cavity=list(Polygon(pts).buffer(g,join_style=2).exterior.coords)[:-1]
    L=s.rail_length;outer=w+g+s.wall
    rail=box(-L/2,-outer,-g-s.wall,L,2*outer,h+g+s.wall).cut(extrude(cavity,L+.02))
    return {'rail':checked(rail.clean()),'carriage':checked(male.clean())}

def check_motion(parts,kind,minimum,maximum,step):
    if kind not in ('hinge','slider') or not all(isfinite(x) for x in (minimum,maximum,step)) or step<=0 or minimum>0 or maximum<0:raise ValueError('Intervallo di movimento non valido')
    from math import ceil
    count=ceil((maximum-minimum)/step)
    if count>72:raise ValueError('Massimo 73 pose campionate')
    expected={'fixed','moving','pin'} if kind=='hinge' else {'rail','carriage'}
    if set(parts)!=expected:raise ValueError('Parti del kit non valide')
    if kind=='slider':
        travel=(parts['rail'].BoundingBox().xlen-parts['carriage'].BoundingBox().xlen)/2
        if max(abs(minimum),abs(maximum))>travel+1e-6:raise ValueError('Corsa oltre la lunghezza di pieno ingaggio')
    values=sorted(set([0.]+[minimum+(maximum-minimum)*i/max(1,count) for i in range(count+1)]))
    if len(values)>73:raise ValueError('Massimo 73 pose campionate')
    samples=[]
    for value in values:
        posed=dict(parts)
        if kind=='hinge':posed['moving']=parts['moving'].rotate((0,0,0),(0,0,1),value)
        else:posed['carriage']=parts['carriage'].translate((value,0,0))
        names=list(posed);pairs=[]
        for i,a in enumerate(names):
            for b in names[i+1:]:
                volume=posed[a].intersect(posed[b]).Volume()
                if volume>1e-5:pairs.append({'parts':[a,b],'volume_mm3':volume})
        samples.append({'position':value,'interferences':pairs})
    return {'samples':samples,'clear_at_samples':not any(s['interferences'] for s in samples),'note':'Controllo B-rep campionato, non certificazione continua o strutturale.'}
