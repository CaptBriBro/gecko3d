"""Projected perforations on curved static shells, bounded voxel reconstruction.
All coordinates are local mesh millimetres. Original asset is never mutated.
"""
from hashlib import sha256
from typing import Literal
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy import ndimage as ndi
from shapely import contains_xy
from .mesh_editing import load, _topology, _healthy, _encode, MAX_EDIT_FACES
from .mesh_segmentation import unpack, pack
from .mesh_rigging import scene_world
from ..cad.grid_patterns import generate_cells as _cells

MAX_GRID=4_000_000
MAX_RAYS=250_000
MAX_WORK=8_000_000

class KeepOut(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    center_mm:tuple[float,float]
    radius_mm:float=Field(gt=0,le=500)

class MeshGridOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    center_mm:tuple[float,float,float]=(0,0,0)
    normal:tuple[float,float,float]=(0,0,1)
    x_dir:tuple[float,float,float]=(1,0,0)
    width_mm:float=Field(default=30,gt=0,le=500)
    height_mm:float=Field(default=30,gt=0,le=500)
    front_mm:float=Field(default=30,gt=0,le=500)
    depth_mm:float=Field(default=15,gt=0,le=500)
    voxel_mm:float=Field(default=.5,gt=0,le=5)
    pitch_mm:float=Field(default=9,gt=0,le=100)
    pitch_right_mm:float|None=Field(default=None,gt=0,le=100)
    web_mm:float=Field(default=2,gt=0,le=40)
    border_mm:float=Field(default=3,gt=0,le=100)
    angle_deg:float=Field(default=0,ge=-180,le=180)
    pattern:Literal['square','round','hex','diamond','triangle','voronoi']='hex'
    seed:int=Field(default=0,ge=0,le=2**31-1)
    keepouts:list[KeepOut]=Field(default_factory=list,max_length=32)
    @model_validator(mode='after')
    def dimensions(self):
        h=self.voxel_mm
        if min(self.pitch_mm,self.pitch_right_mm or self.pitch_mm)-self.web_mm<4*h-1e-9 or min(self.web_mm,self.border_mm)<3*h-1e-9:
            raise ValueError('Passo, nervatura o bordo troppo piccoli rispetto al voxel')
        if min(self.width_mm,self.height_mm)<=2*self.border_mm or self.depth_mm<4*h-1e-9:raise ValueError('Regione o profondità insufficiente')
        return self

class SurfaceOpeningOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    center_mm:tuple[float,float,float]=(0,0,0)
    normal:tuple[float,float,float]=(0,0,1)
    x_dir:tuple[float,float,float]=(1,0,0)
    shape:Literal['rectangle','ellipse']='rectangle'
    width_mm:float=Field(default=12,gt=0,le=500)
    height_mm:float=Field(default=8,gt=0,le=500)
    front_mm:float=Field(default=3,gt=0,le=500)
    depth_mm:float=Field(default=15,gt=0,le=500)
    voxel_mm:float=Field(default=.5,gt=0,le=5)
    border_mm:float=Field(default=3,gt=0,le=100)
    angle_deg:float=Field(default=0,ge=-180,le=180)
    @model_validator(mode='after')
    def dimensions(self):
        h=self.voxel_mm
        if min(self.width_mm,self.height_mm,self.depth_mm)<4*h-1e-9 or self.border_mm<3*h-1e-9:
            raise ValueError('Apertura, profondità o margine insufficienti rispetto al voxel')
        return self

def _opening_polygon(o):
    from shapely.geometry import Point,box
    from shapely.affinity import scale,rotate
    p=box(-o.width_mm/2,-o.height_mm/2,o.width_mm/2,o.height_mm/2) if o.shape=='rectangle' else scale(Point(0,0).buffer(1,quad_segs=64),o.width_mm/2,o.height_mm/2,origin=(0,0))
    return rotate(p,o.angle_deg,origin=(0,0))

def opening_glb(data:bytes,mm_per_unit:float,options:SurfaceOpeningOptions):
    """One whole projected opening on the first wall, no clipping or far-wall cut."""
    o=SurfaceOpeningOptions.model_validate(options.model_dump())
    return _projected_cut(data,mm_per_unit,o,opening=True)

def _frame(o):
    n=np.asarray(o.normal);x=np.asarray(o.x_dir);nn=np.linalg.norm(n)
    if nn<1e-10 or not np.isfinite(nn):raise ValueError('Normale non valida')
    n=n/nn;x=x-n*np.dot(x,n);xn=np.linalg.norm(x)
    if xn<1e-10 or not np.isfinite(xn):raise ValueError('Asse X parallelo alla normale')
    x=x/xn;return np.column_stack((x,np.cross(n,x),n))

def _raster(tri,h,phase=(.173,.317,.271)):
    """Intersect oriented triangles with parallel rays; signed crossings must alternate."""
    low=tri.min(axis=(0,1));high=tri.max(axis=(0,1))
    if np.max(np.abs(tri))/h>1e7:raise ValueError('Coordinate oltre limite')
    origin=np.floor(low/h)*h-h*3+np.array(phase)*h
    ds=np.ceil((high-origin)/h)+4
    if np.any(ds>MAX_GRID) or np.prod(ds)>MAX_GRID or ds[0]*ds[1]>MAX_RAYS:raise ValueError('Griglia oltre limite: aumentare voxel')
    nx,ny,nz=map(int,ds);axes=[origin[i]+np.arange(n)*h for i,n in enumerate((nx,ny,nz))]
    hits=[];zs=[];signs=[];work=0
    for t in tri:
        a,b,c=t;u=b-a;v=c-a;det=u[0]*v[1]-u[1]*v[0]
        if abs(det)<h*h*1e-12:continue
        lo=np.maximum(0,np.ceil((t.min(0)[:2]-origin[:2])/h).astype(int));hi=np.minimum([nx-1,ny-1],np.floor((t.max(0)[:2]-origin[:2])/h).astype(int))
        if np.any(hi<lo):continue
        work+=int(np.prod(hi-lo+1))
        if work>MAX_WORK:raise ValueError('Budget intersezioni superato')
        ii,jj=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1),indexing='ij');xx=axes[0][ii]-a[0];yy=axes[1][jj]-a[1]
        s=(xx*v[1]-yy*v[0])/det;q=(u[0]*yy-u[1]*xx)/det
        mask=(s>=-1e-10)&(q>=-1e-10)&(s+q<=1+1e-10)
        if mask.any():
            hits.append((ii[mask]*ny+jj[mask]));zs.append(a[2]+s[mask]*u[2]+q[mask]*v[2]);signs.append(np.full(mask.sum(),1 if det>0 else -1))
    if not hits:raise ValueError('Nessuna intersezione')
    ids=np.concatenate(hits);z=np.concatenate(zs);sg=np.concatenate(signs);order=np.lexsort((z,ids));ids=ids[order];z=z[order];sg=sg[order]
    occ=np.zeros((nx,ny,nz),bool);top=np.full((nx,ny),np.nan);bottom=top.copy();gap=top.copy()
    starts=np.r_[0,np.flatnonzero(np.diff(ids))+1,len(ids)]
    for a,b in zip(starts[:-1],starts[1:]):
        vals=[];dirs=[];k=a
        while k<b:
            e=k+1
            while e<b and abs(z[e]-z[k])<h*1e-7:e+=1
            ss=set(sg[k:e]);
            if len(ss)==1:vals.append(float(np.mean(z[k:e])));dirs.append(ss.pop())
            k=e
        if not vals:continue
        if len(vals)%2 or dirs!=[-1,1]*(len(vals)//2):raise ValueError('Intersezioni non orientate o geometria ambigua')
        i,j=divmod(int(ids[a]),ny)
        for l,r in zip(vals[::2],vals[1::2]):occ[i,j,np.searchsorted(axes[2],l):np.searchsorted(axes[2],r)]=True
        top[i,j]=vals[-1];bottom[i,j]=vals[-2];gap[i,j]=vals[-2]-vals[-3] if len(vals)>=4 else 0
    return occ,axes,top,bottom,gap

def grid_glb(data:bytes,mm_per_unit:float,options:MeshGridOptions):
    return _projected_cut(data,mm_per_unit,MeshGridOptions.model_validate(options.model_dump()))

def _projected_cut(data,mm_per_unit,o,opening=False):
    import trimesh
    from skimage.measure import marching_cubes
    h=o.voxel_mm
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala non valida')
    doc,raw,mi,parts=load(data);before,_,_=_topology(parts);_healthy(before,True)
    if before['signed_volume_local3']<=0:raise ValueError('Volume non positivo')
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    frame=_frame(o);center=np.asarray(o.center_mm);tri=(np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*mm_per_unit-center)@frame
    occ,axes,top,bottom,gap=_raster(tri,h);count=int(occ.sum())
    if not count:raise ValueError('Volume voxel vuoto')
    source_volume=before['signed_volume_local3']*mm_per_unit**3
    voxel_error=abs(count*h**3-source_volume)/source_volume
    if voxel_error>.10:raise ValueError('Scostamento volumetrico voxel oltre 10%: ridurre il passo')
    if ndi.label(occ)[1]!=1:raise ValueError('Materiale disconnesso alla risoluzione scelta')
    # Only the nearest wall interval; require a genuine gap behind it. Never cut the far wall.
    eligible=np.isfinite(top)&(top<=o.front_mm)&(bottom>=-o.depth_mm)&(top-bottom>=3*h)&(gap>=3*h)
    # Clearance from ineligible columns (e.g. silhouette, too steep/solid zones).
    eligible=ndi.distance_transform_edt(eligible,sampling=h)>=o.border_mm+2*h
    xx,yy=np.meshgrid(axes[0],axes[1],indexing='ij');cells=[_opening_polygon(o)] if opening else _cells(o);cut=0;skipped=0;removed=0;holes=[]
    if opening:
        i,j=(int(np.argmin(np.abs(a))) for a in axes[:2]);p=cells[0];xmin,ymin,xmax,ymax=p.bounds
        if not (axes[0][0]<=xmin<=xmax<=axes[0][-1] and axes[1][0]<=ymin<=ymax<=axes[1][-1]):raise ValueError('Apertura oltre il modello: riduci le dimensioni o cambia posizione')
        if not np.isfinite(top[i,j]) or abs(top[i,j])>2*h:raise ValueError('Il centro non coincide con la prima parete: seleziona di nuovo la superficie')
        mask=contains_xy(p,xx,yy)
        if mask.sum()<4 or not np.all(eligible[mask]) or ndi.label(mask)[1]!=1:raise ValueError('Apertura non interamente compatibile: riduci le dimensioni, verifica margine, profondità e vano retrostante')

    for poly in cells:
        # Conservative keepout and web are projected, not certified geodesic widths.
        mask=contains_xy(poly,xx,yy)
        if mask.sum()<4 or not np.all(eligible[mask]):skipped+=1;continue
        if ndi.label(mask)[1]!=1:skipped+=1;continue
        i,j=np.where(mask);cutmask=(axes[2][None,:]>=bottom[i,j,None])&(axes[2][None,:]<top[i,j,None]);n=int(np.sum(occ[i,j,:]&cutmask))
        if n==0:skipped+=1;continue
        occ[i,j,:]&=~cutmask;cut+=1;removed+=n;holes.append([float(poly.centroid.x),float(poly.centroid.y)])
    if not cut:raise ValueError('Nessuna apertura compatibile: selezionare un guscio, regione o profondità diversa')
    if ndi.label(occ)[1]!=1:raise ValueError('La griglia separa il materiale')
    # Each removed wall column now connects exterior to the first gap, with the opposite wall untouched.
    vv,ff,_,_=marching_cubes(occ.astype(np.float32),level=.5,spacing=(h,h,h),allow_degenerate=False)
    vv=(vv+np.array([x[0] for x in axes]))@frame.T+center
    if len(ff)>MAX_EDIT_FACES:raise ValueError('Derivato oltre limite triangoli: aumentare voxel')
    vv=(vv/mm_per_unit).astype('<f4');m=trimesh.Trimesh(vertices=vv,faces=ff,process=False)
    if m.volume<0:m.invert()
    if not m.is_volume or m.body_count!=1:raise ValueError('Ricostruzione non valida')
    after,_,_=_topology([({'POSITION':vv},m.faces,-1)]);_healthy(after,True)
    result=_encode(doc,raw,mi,[({'POSITION':vv,'NORMAL':np.asarray(m.vertex_normals,dtype='<f4')},m.faces,-1)])
    # Drop unused source materials/textures from active mesh only; source remains archived.
    report=dict(source_sha256=sha256(data).hexdigest(),options=o.model_dump(),mm_per_unit=mm_per_unit,holes=cut,skipped=skipped,centers_mm=holes,grid=list(occ.shape),source_volume_mm3=source_volume,voxelization_error_fraction=voxel_error,voxel_before_mm3=count*h**3,removed_voxel_mm3=removed*h**3,removed_fraction=removed/count,output_volume_mm3=float(m.volume*mm_per_unit**3),reconstruction_delta_mm3=float(m.volume*mm_per_unit**3-(count-removed)*h**3),topology=after,texture_preserved=False,note='Griglia proiettata su prima parete del guscio; ricostruzione voxel approssimata, materiale neutro, originale texturizzato conservato. Non è una mappa conforme geodetica né una verifica strutturale o di tenuta.')
    if opening:
        report.update(projected_area_mm2=float(cells[0].area),sampled_area_mm2=int(mask.sum())*h*h,shape=o.shape,note='Singola apertura proiettata sulla prima parete, verificata a risoluzione voxel; parete opposta non tagliata dal campo di rimozione. Ricostruzione approssimata, texture attiva non conservata. Nessuna verifica meccanica o di tenuta.')
    d,r=unpack(result);d['meshes'][mi]['extras']={('forma_surface_opening' if opening else 'forma_mesh_grid'):report};return pack(d,r),report
