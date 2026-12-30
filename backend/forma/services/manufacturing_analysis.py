"""Bounded voxel screening and deterministic axial drain proposals.
Not a structural solver, wall-thickness certification or slicer.
"""
from hashlib import sha256
from typing import Literal
from math import tan, radians
import numpy as np
from scipy import ndimage as ndi
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .mesh_grid import _raster
from .mesh_editing import load,_topology,_healthy
from .mesh_rigging import scene_world

class AnalysisOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    voxel_mm:float=Field(default=1,ge=.1,le=5)
    minimum_thickness_mm:float=Field(default=3,gt=0,le=100)
    build_axis:Literal['+x','-x','+y','-y','+z','-z']='+z'
    overhang_deg:float=Field(default=45,ge=0,le=75)
    section_axis:Literal['x','y','z']='z'
    section_mm:float|None=None
    @model_validator(mode='after')
    def resolution(self):
        if self.minimum_thickness_mm<3*self.voxel_mm-1e-9:raise ValueError('Spessore soglia minimo 3 voxel')
        return self


def thickness_screen(occ,h,threshold):
    # Discrete ball: every voxel centre at distance <= radius must be solid.
    # It is an opening proxy, not a continuous lower bound.
    dist=ndi.distance_transform_edt(occ,sampling=h)
    rad=threshold/2
    centers=dist>rad+1e-9
    covered=(ndi.distance_transform_edt(~centers,sampling=h)<=rad+1e-9)&occ if centers.any() else np.zeros_like(occ)
    return occ&~covered


def unsupported_screen(occ,h,direction,angle):
    """Material not directly supported by the immediately preceding voxel layer.
    Reach in plane is h*tan(angle), angle from vertical. First layer excluded.
    No generated support volume, bridging or extrusion simulation.
    """
    axis='xyz'.index(direction[1]);a=np.moveaxis(occ,axis,-1)
    if direction[0]=='-':a=a[...,::-1]
    result=np.zeros_like(a);active=np.flatnonzero(a.any(axis=(0,1)));reach=h*tan(radians(angle))
    if len(active):
        for k in range(active[0]+1,active[-1]+1):
            prev=a[...,k-1]
            result[...,k]=a[...,k]&~(ndi.distance_transform_edt(~prev,sampling=h)<=reach+1e-9) if prev.any() else a[...,k]
    if direction[0]=='-':result=result[...,::-1]
    return np.moveaxis(result,-1,axis)


def analyze_manufacturing(data,scale,options):
    from .lattice_manufacturing import manufacturing_report,mesh_from_glb
    o=AnalysisOptions.model_validate(options.model_dump());h=o.voxel_mm
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala non valida')
    doc,_,_,parts=load(data);top,_,_=_topology(parts);_healthy(top,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*scale
    # Marching-cubes geometry may align with a previously used raster phase.
    # Retry only ambiguous ray intersections with two fixed alternative phases.
    for phase in ((.173,.317,.271),(.137,.429,.293),(.381,.191,.413)):
        try:occ,axes,_,_,_=_raster(tri,h,phase);break
        except ValueError as exc:
            if 'Intersezioni non orientate' not in str(exc):raise
    else:raise ValueError('Intersezioni ambigue in tre fasi di campionamento')
    n=int(occ.sum());volume=top['signed_volume_local3']*scale**3
    if volume<=0 or not n or abs(n*h**3-volume)/volume>.1:raise ValueError('Raster incompatibile: ridurre voxel')
    thin=thickness_screen(occ,h,o.minimum_thickness_mm);unsupported=unsupported_screen(occ,h,o.build_axis,o.overhang_deg)
    air,_=ndi.label(~occ);outside=air==air[0,0,0];void=(~occ)&(~outside);_,void_count=ndi.label(void)
    k='xyz'.index(o.section_axis);coords=axes[k];active=np.flatnonzero(np.any(occ,axis=tuple(i for i in range(3) if i!=k)))
    index=int(active[len(active)//2]) if o.section_mm is None else int(np.argmin(abs(coords-o.section_mm)))
    if o.section_mm is not None and not coords[active[0]]-h/2<=o.section_mm<=coords[active[-1]]+h/2:raise ValueError('Sezione fuori inviluppo')
    # Bounded map for browser; raster budget is independent of report size.
    sl=np.take(occ,index,axis=k);t=np.take(thin,index,axis=k);u=np.take(unsupported,index,axis=k)
    stride=max(1,int(np.ceil(max(sl.shape)/160)));code=sl.astype(np.uint8)+t.astype(np.uint8)+2*u.astype(np.uint8)
    return dict(source_sha256=sha256(data).hexdigest(),options=o.model_dump(),mm_per_unit=scale,grid=list(occ.shape),raster_phase=list(phase),source_volume_mm3=float(volume),voxelization_error_fraction=abs(n*h**3-volume)/volume,material_voxels=n,thickness=dict(threshold_mm=o.minimum_thickness_mm,flagged_voxels=int(thin.sum()),flagged_fraction=float(thin.sum()/n),flagged_volume_mm3=float(thin.sum()*h**3)),support=dict(build_axis=o.build_axis,overhang_deg=o.overhang_deg,flagged_voxels=int(unsupported.sum()),flagged_fraction=float(unsupported.sum()/n)),closed_voids=dict(components=void_count,voxels=int(void.sum()),volume_mm3=float(void.sum()*h**3)),section=dict(axis=o.section_axis,coordinate_mm=float(coords[index]),step_mm=h*stride,axes=['xyz'[i] for i in range(3) if i!=k],origin_mm=[float(axes[i][0]) for i in range(3) if i!=k],codes=code[::stride,::stride].tolist()),orientation=manufacturing_report(mesh_from_glb(data,scale),o.overhang_deg),note='Screening voxel: copertura da sfere di diametro soglia (sfere discrete sui centri voxel), segnala anche spigoli e dettagli; non misura spessore esatto. Supporto layer precedente, non slicer o analisi ponti. Mappa campionata e coordinate locali; nessuna modifica della mesh.')


def plan_drains(o,tri,occ,axes,removed):
    """Greedy axis-only search, validate every accepted path with the manual engine.
    Bounded trials; no claim of global completeness or minimum number of ports.
    """
    from .mesh_lattice import Drain
    from .lattice_manufacturing import _drain_geometry
    cfg=o.auto_drain;h=o.voxel_mm;rad=cfg.diameter_mm/2;origin=np.array([a[0] for a in axes]);low,high=tri.min((0,1)),tri.max((0,1));dims=np.array(occ.shape)
    labels,n=ndi.label(removed)
    if n>128:raise ValueError('Troppe cavità per ricerca automatica: massimo 128')
    clear=ndi.distance_transform_edt(removed,sampling=h)
    # Greedy target the largest still isolated region first.
    sizes=np.bincount(labels.ravel());order=sorted(range(1,n+1),key=lambda k:(-sizes[k],k));selected=[];trials=0;ext=np.zeros_like(occ);failed=[]
    for k in order:
        region=labels==k
        if np.all(ext[region]):continue
        if len(selected)>=cfg.max_ports:break
        pts=np.argwhere(region);candidates=[]
        for di,direction in enumerate(cfg.directions):
            axis='xyz'.index(direction[1]);sign=1 if direction[0]=='+' else -1
            # Prefer short axial paths to the first solid voxel, not merely AABB depth.
            view=np.moveaxis(occ,axis,0);first=np.argmax(view if sign<0 else view[::-1],axis=0);first=first if sign<0 else dims[axis]-1-first
            other=[i for i in range(3) if i!=axis];entry=first[tuple(pts[:,other].T)];depth=np.abs(pts[:,axis]-entry)*h
            score=depth-.5*np.minimum(clear[tuple(pts.T)],rad)
            ranked=np.argsort(score,kind='stable');seen=set()
            for i in ranked:
                p=pts[i];key=tuple(p[other]//max(1,int(rad/h)))
                if key in seen:continue
                seen.add(key);b=origin+p*h;a=b.copy();a[axis]=(high[axis]+rad+3*h) if sign>0 else (low[axis]-rad-3*h)
                candidates.append((float(score[i]),di,tuple(a),tuple(b)))
                if len(seen)>=8:break
        accepted=False
        for _,_,a,b in sorted(candidates):
            if trials>=96:break
            trials+=1;d=Drain(start_mm=a,end_mm=b,diameter_mm=cfg.diameter_mm)
            try:
                c,_,void=_drain_geometry(o,tri,occ,axes,removed,selected+[d]);remain=occ&~(removed|c)
                if ndi.label(remain)[1]!=1:continue
                air,_=ndi.label(~remain);e=air==air[0,0,0];air26,_=ndi.label(~remain,structure=np.ones((3,3,3)));e26=air26==air26[0,0,0]
                if np.any(e26&void) or not np.all(e[c]) or not np.all(e[region]):continue
            except ValueError:continue
            selected.append(d);ext=e;accepted=True;break
        if not accepted:failed.append(k)
        if trials>=96:break
    trapped=int(np.count_nonzero(removed&~ext))
    if not selected or (o.require_all_drained and trapped):raise ValueError(f'Drenaggio automatico non risolto: {len(selected)} porte, {trapped} voxel residui, {trials} tentativi; cambiare direzioni/diametro o usare ricetta manuale')
    return selected,dict(strategy='bounded_axis_greedy',candidate_trials=trials,initial_components=n,ports=len(selected),unconnected_voxels=trapped,failed_component_ids=failed,drains=[d.model_dump() for d in selected],note='Ricerca assiale limitata a 96 tentativi e 8 linee candidate per direzione/componente; non ottimo globale. Verifica finale identica ai drenaggi manuali.')
