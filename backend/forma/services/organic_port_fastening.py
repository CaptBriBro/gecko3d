"""Nominal bolt geometry on a machined bottom cap; no thread or load rating."""
import numpy as np
import cadquery as cq
from pydantic import Field,model_validator
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from ..cad.organic_mounting import Strict
from .mesh_editing import load,_topology,_healthy,_loops,_cap,_encode
from .mesh_cavity import _winding

class PortFastening(Strict):
    pitch_radius_mm:float=Field(default=8.5,ge=2,le=28)
    clearance_mm:float=Field(default=3.2,ge=1,le=12)
    pilot_mm:float=Field(default=2.4,ge=.8,le=10)
    pilot_depth_mm:float=Field(default=5,ge=1,le=30)
    head_diameter_mm:float=Field(default=5.5,ge=2,le=20)
    head_height_mm:float=Field(default=2,ge=.5,le=10)
    land_mm:float=Field(default=1,ge=.5,le=10)
    @model_validator(mode='after')
    def dimensions(self):
        if self.pilot_mm>=self.clearance_mm or self.head_diameter_mm<self.clearance_mm+1 or self.pilot_depth_mm<self.pilot_mm:
            raise ValueError('Quote vite o pilota incompatibili')
        return self

def validate_flange(p,f):
    rr=f.pitch_radius_mm;head=f.head_diameter_mm/2;hole=f.clearance_mm/2;gland=p.diameter_mm/2+1+p.gland_width_mm
    if rr-hole<gland+f.land_mm or rr+max(head,hole)+f.land_mm>p.flange_diameter_mm/2 or rr-head<p.nozzle_diameter_mm/2+f.land_mm:
        raise ValueError('Flangia insufficiente: interferenza vite, gola, ugello o bordo')

def drilled_fitting(shape,gasket,p,f):
    validate_flange(p,f)
    for y in (-f.pitch_radius_mm,f.pitch_radius_mm):
        drill=cq.Solid.makeCylinder(f.clearance_mm/2,p.flange_thickness_mm+.2,cq.Vector(0,y,-p.flange_thickness_mm-.1))
        expected=np.pi*(f.clearance_mm/2)**2*p.flange_thickness_mm
        if abs(shape.intersect(drill).Volume()-expected)>max(.001,expected*1e-6) or gasket.intersect(drill).Volume()>1e-6:raise ValueError('Foro flangia non attraversa materiale pieno o invade gola')
        shape=shape.cut(drill).clean()
        if shape.intersect(drill).Volume()>1e-7:raise ValueError('Foro passante ostruito')
    if not shape.isValid() or len(shape.Solids())!=1:raise ValueError('Flangia forata non valida')
    return shape

def blind_bottom(data,scale,z,centers,f,*,normal_sign=-1):
    """Rebuild a planar Z patch with cylindrical blind pilots directed inward.
    Default -Z preserves the previous external port behavior; +Z is an interior floor.
    Keep all other active triangles, including channel walls and exterior UVs.
    """
    if normal_sign not in (-1,1):raise ValueError("Normale piano non valida")
    inward=-normal_sign
    doc,raw,mi,parts=load(data);before,points,_=_topology(parts);_healthy(before,True)
    zp=float(np.float32(z/scale));tol=max(1e-8,np.ptp(points,axis=0).max()*2e-6)
    kept=[];patch=[]
    for a,faces,mat in parts:
        tri=a['POSITION'][faces];on=np.all(np.abs(tri[:,:,2]-zp)<=tol,axis=1)
        if on.any():
            selected=tri[on].astype(float);norm=np.cross(selected[:,1]-selected[:,0],selected[:,2]-selected[:,0])
            if np.any(norm[:,2]*normal_sign<=0) or np.any(selected[:,:,2]!=zp):raise ValueError('Piano fondo non esatto')
            patch.extend(Polygon(t[:,:2]*scale) for t in selected)
        if (~on).any():kept.append((a,faces[~on],mat))
    if not patch or not kept:raise ValueError('Piano fondo assente')
    region=unary_union(patch);tri=np.concatenate([a['POSITION'][ff] for a,ff,_ in kept]).astype(float)*scale
    full=np.concatenate([a['POSITION'][ff] for a,ff,_ in parts]).astype(float)*scale
    topo,pts,edges=_topology(kept);_healthy(topo);loops=_loops(pts,edges);rad=f.pilot_mm/2;new=[];rows=[]
    # Normal -Z means positive XY order for a hole.
    ang=inward*np.arange(64)*2*np.pi/64
    for i,(x,y) in enumerate(centers):
        if any(np.linalg.norm(np.array([x,y])-q)<=2*(rad+f.land_mm) for q in centers[:i]):raise ValueError('Piloti troppo vicini')
        if not region.contains(Point(x,y).buffer(rad+f.land_mm,quad_segs=64)):raise ValueError('Pilota fuori dalla superficie utile')
        end=z+inward*f.pilot_depth_mm
        lo=np.array([x-rad-f.land_mm,y-rad-f.land_mm,min(z,end)-f.land_mm]);hi=np.array([x+rad+f.land_mm,y+rad+f.land_mm,max(z,end)+f.land_mm])
        if np.any(np.all((tri.max(1)>=lo)&(tri.min(1)<=hi),axis=1)) or abs(_winding(full,(x,y,z+inward*f.pilot_depth_mm/2))-1)>1e-4:raise ValueError('Margine pilota da condotto, cavità o superficie non verificabile')
        top=np.column_stack(((x+rad*np.cos(ang))/scale,(y+rad*np.sin(ang))/scale,np.full(64,zp))).astype('<f4');bottom=top.copy();bottom[:,2]=np.float32(zp+inward*f.pilot_depth_mm/scale)
        loops.append(top.astype(float));ts=[]
        for k in range(64):
            j=(k+1)%64;ts.extend([[top[j],top[k],bottom[k]],[top[j],bottom[k],bottom[j]]])
        center=np.array([x/scale,y/scale,bottom[0,2]],dtype='<f4')
        for k in range(64):ts.append([center,bottom[(k+1)%64],bottom[k]])
        t=np.asarray(ts,dtype='<f4');n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);n/=np.linalg.norm(n,axis=1)[:,None]
        new.append(({'POSITION':t.reshape(-1,3),'NORMAL':np.repeat(n,3,axis=0)},np.arange(t.size//3).reshape(-1,3),-1))
        rows.append(dict(center_mm=[x,y,z],pilot_mm=f.pilot_mm,depth_mm=f.pilot_depth_mm,clearance_mm=f.clearance_mm))
    cap=_cap(loops,np.array([0.,0.,float(normal_sign)]),tol);final=kept+[cap]+new;after,_,_=_topology(final);_healthy(after,True)
    removed=(before['signed_volume_local3']-after['signed_volume_local3'])*scale**3;expected=len(centers)*32*rad**2*np.sin(2*np.pi/64)*f.pilot_depth_mm
    if abs(removed-expected)>max(.03,expected*.001):raise ValueError('Bilancio volume piloti incompatibile')
    tt=np.concatenate([a['POSITION'][ff] for a,ff,_ in final]).astype(float)*scale
    for x,y in centers:
        for zz,w in [(z+inward*.2,0),(z+inward*f.pilot_depth_mm*.8,0),(z+inward*(f.pilot_depth_mm+f.land_mm*.4),1)]:
            if abs(_winding(tt,(x,y,zz))-w)>1e-4:raise ValueError('Sonda pilota cieco non valida')
    return _encode(doc,raw,mi,final),rows,float(removed)
