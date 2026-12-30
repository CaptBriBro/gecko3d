"""Local CAD-defined sealed cavities in static GLB; original exterior untouched.
Conservative AABB exclusion of all source triangles; not a global mesh certificate.
"""
from hashlib import sha256
from typing import Literal
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .mesh_editing import load, _topology, _healthy, _encode, MAX_EDIT_FACES
from .mesh_segmentation import unpack, pack, MAX_VERTICES
from .mesh_rigging import scene_world

class CavityPost(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    xy_mm:tuple[float,float]
    diameter_mm:float=Field(default=5,gt=0,le=50)
    pilot_mm:float=Field(default=0,ge=0,le=30)
    pilot_depth_mm:float=Field(default=0,ge=0,le=50)

class CavitySpec(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    id:str=Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_-]+$')
    name:str=Field(default='Componente',min_length=1,max_length=100)
    kind:Literal['box','cylinder']='box'
    center_mm:tuple[float,float,float] # center of nominal component, mesh local mm
    size_mm:tuple[float,float,float] # nominal component envelope
    clearance_mm:float=Field(default=.5,ge=0,le=20)
    angle_deg:float=Field(default=0,ge=-180,le=180)
    support_height_mm:float=Field(default=0,ge=0,le=50)
    posts:list[CavityPost]=Field(default_factory=list,max_length=16)
    @model_validator(mode='after')
    def dimensions(self):
        x,y,z=self.size_mm;c=self.clearance_mm;h=self.support_height_mm
        if min(x,y,z)<.5 or max(x,y,z)>500:raise ValueError('Ingombro componente non valido')
        if self.kind=='cylinder' and (abs(x-y)>1e-8 or self.posts):raise ValueError('Vano cilindrico: X=Y, nessun distanziale')
        if bool(self.posts)!=(h>0):raise ValueError('Altezza e distanziali devono essere dichiarati insieme')
        for i,p in enumerate(self.posts):
            r=p.diameter_mm/2;u,v=p.xy_mm
            if abs(u)>x/2 or abs(v)>y/2 or abs(u)+r>=x/2+c or abs(v)+r>=y/2+c:raise ValueError('Distanziale fuori dal vano o tangente alla parete')
            if bool(p.pilot_mm)!=bool(p.pilot_depth_mm) or (p.pilot_mm and (p.pilot_mm+1>=p.diameter_mm or p.pilot_depth_mm>=h-.3)):raise ValueError('Foro pilota incompatibile con distanziale')
            for q in self.posts[:i]:
                if np.linalg.norm(np.asarray(p.xy_mm)-q.xy_mm)<(p.diameter_mm+q.diameter_mm)/2+.2:raise ValueError('Distanziali sovrapposti o troppo vicini')
        return self

class CavityOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    wall_mm:float=Field(default=2,gt=0,le=100)
    partition_mm:float=Field(default=2,gt=0,le=100)
    cavities:list[CavitySpec]=Field(min_length=1,max_length=16)
    @model_validator(mode='after')
    def ids(self):
        if len({c.id for c in self.cavities})!=len(self.cavities):raise ValueError('ID vano duplicato')
        return self

def _shape(c):
    import cadquery as cq
    x,y,z=np.asarray(c.size_mm)+2*c.clearance_mm;h=c.support_height_mm
    floor=-z/2-h+(c.clearance_mm if c.posts else 0)
    top=z/2
    if c.kind=='box':s=cq.Workplane('XY').box(x,y,top-floor).val().translate((0,0,(top+floor)/2))
    else:s=cq.Solid.makeCylinder(x/2,z,cq.Vector(0,0,-z/2))
    for p in c.posts:
        u,v=p.xy_mm
        # Retain material from the floor; post top at nominal component underside.
        s=s.cut(cq.Solid.makeCylinder(p.diameter_mm/2,h+.1,cq.Vector(u,v,floor-.1)))
        if p.pilot_mm:
            s=s.fuse(cq.Solid.makeCylinder(p.pilot_mm/2,p.pilot_depth_mm+.1,cq.Vector(u,v,floor+h-p.pilot_depth_mm)))
    s=s.clean().rotate((0,0,0),(0,0,1),c.angle_deg).translate(c.center_mm)
    if not s.isValid() or len(s.Solids())!=1 or s.Volume()<=0:raise ValueError('Volume di sottrazione CAD non valido')
    return s

def _winding(tri,p):
    t=tri-p;a,b,c=t.transpose(1,0,2);la,lb,lc=np.linalg.norm(t,axis=2).T
    num=np.einsum('ij,ij->i',a,np.cross(b,c));den=la*lb*lc+np.einsum('ij,ij->i',a,b)*lc+np.einsum('ij,ij->i',b,c)*la+np.einsum('ij,ij->i',c,a)*lb
    return float(np.sum(2*np.arctan2(num,den))/(4*np.pi))

def cavity_glb(data:bytes,mm_per_unit:float,options:CavityOptions):
    import trimesh
    o=CavityOptions.model_validate(options.model_dump())
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala non valida')
    doc,raw,mi,parts=load(data);before,_,_=_topology(parts);_healthy(before,True)
    if before['signed_volume_local3']<=0:raise ValueError('Volume non positivo')
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*mm_per_unit
    low,high=tri.min(1),tri.max(1);tol=max(1e-5,float(np.max(np.abs(tri)))*2e-6)
    new=[];reports=[];bounds=[]
    for c in o.cavities:
        s=_shape(c);b=s.BoundingBox();lo=np.array([b.xmin,b.ymin,b.zmin]);hi=np.array([b.xmax,b.ymax,b.zmax]);margin=o.wall_mm+tol
        # Entire expanded envelope must avoid every source triangle AABB. This also
        # rejects a pre-existing void wholly contained by the new envelope.
        if np.any(np.all((high>=lo-margin)&(low<=hi+margin),axis=1)):raise ValueError(f'{c.id}: margine dalla superficie/vecchia cavità non verificabile (AABB conservativa)')
        w=_winding(tri,(lo+hi)/2)
        if abs(w-1)>1e-4:raise ValueError(f'{c.id}: vano non interamente nel materiale')
        for p,q in bounds:
            if np.linalg.norm(np.maximum(0,np.maximum(lo-q,p-hi)))<o.partition_mm+tol:raise ValueError(f'{c.id}: separazione tra vani insufficiente')
        bounds.append((lo,hi))
        vv,ff=s.tessellate(.035,.12);v=(np.array([p.toTuple() for p in vv])/mm_per_unit).astype('<f4');m=trimesh.Trimesh(vertices=v,faces=ff,process=True)
        if len(m.faces)>MAX_EDIT_FACES or not m.is_volume or m.body_count!=1:raise ValueError(f'{c.id}: triangolazione CAD non chiusa')
        v=np.asarray(m.vertices,dtype='<f4');f=np.asarray(m.faces[:,::-1]);volume=float(m.volume*mm_per_unit**3)
        if abs(volume-s.Volume())>max(.1,s.Volume()*.01):raise ValueError('Errore volume tessellazione')
        new.append(({'POSITION':v,'NORMAL':-np.asarray(m.vertex_normals,dtype='<f4')},f,-1))
        reports.append(dict(id=c.id,name=c.name,component_center_mm=list(c.center_mm),component_size_mm=list(c.size_mm),support_height_mm=c.support_height_mm,bounds_mm=[lo.tolist(),hi.tolist()],removed_mm3=volume,cad_void_mm3=s.Volume(),posts=len(c.posts),pilot_holes=sum(bool(p.pilot_mm) for p in c.posts),winding=w))
    if sum(len(f) for _,f,_ in parts+new)>MAX_EDIT_FACES or sum(len(a['POSITION']) for a,_,_ in parts+new)>MAX_VERTICES:raise ValueError('Derivato oltre limite di lavorazione')
    after,_,_=_topology(parts+new);_healthy(after,True)
    original=before['signed_volume_local3']*mm_per_unit**3;remaining=after['signed_volume_local3']*mm_per_unit**3;removed=sum(r['removed_mm3'] for r in reports)
    if remaining<=0 or abs(original-remaining-removed)>max(.01,original*1e-5):raise ValueError('Bilancio volume incompatibile')
    d,r=unpack(_encode(doc,raw,mi,new));d['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+d['meshes'][mi]['primitives']
    report=dict(source_sha256=sha256(data).hexdigest(),options=o.model_dump(),mm_per_unit=mm_per_unit,cavities=reports,source_volume_mm3=original,material_volume_mm3=remaining,removed_mm3=removed,topology=after,texture_preserved=True,note='Vani sigillati CAD tessellati; geometria esterna e UV invariate. Margini AABB conservativi, non certificazione globale. Apertura per montaggio con taglio separato; fori pilota nominali, non filettati. Nessun controllo di montabilità, tenuta o resistenza.')
    extras=d['meshes'][mi].get('extras',{});
    if not isinstance(extras,dict):raise ValueError('Extras della mesh non supportati')
    d['meshes'][mi]['extras']={**extras,'forma_cavity':report}
    return pack(d,r),report
