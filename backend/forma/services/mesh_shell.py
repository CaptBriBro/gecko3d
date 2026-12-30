"""Bounded local cavity construction: exact exterior GLB, approximate voxel interior.
No claim of certified wall thickness, self-intersection freedom or pressure tightness.
"""
from hashlib import sha256
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from pydantic import BaseModel, ConfigDict, Field
from .mesh_editing import load, _topology, _healthy, _encode, MAX_EDIT_FACES
from .mesh_segmentation import unpack, pack
from .mesh_rigging import scene_world

MAX_GRID=6_000_000
MAX_SAMPLES=1_500_000

class Reinforcement(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    center_mm:tuple[float,float,float] # local mesh frame, scaled to mm
    radius_mm:float=Field(gt=0,le=500)
    extra_mm:float=Field(gt=0,le=100)

class ShellOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    wall_mm:float=Field(default=3,gt=0,le=100)
    pitch_mm:float=Field(default=.6,gt=0,le=10)
    reinforcements:list[Reinforcement]=Field(default_factory=list,max_length=16)


def shell_glb(data:bytes, mm_per_unit:float, options:ShellOptions|None=None):
    """Produce sealed shell; cut separately for assembly. No external service."""
    import trimesh
    from skimage.measure import marching_cubes
    opt=ShellOptions.model_validate((options or ShellOptions()).model_dump())
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala mm non valida')
    h=opt.pitch_mm
    if h>opt.wall_mm/3:raise ValueError('Passo voxel massimo: un terzo della parete richiesta')
    doc,raw,mi,parts=load(data)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n)
    a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Applicare prima scale e riflessioni dei nodi; ammessi solo rotazione e traslazione')
    before,_,_=_topology(parts);_healthy(before,True)
    if before['signed_volume_local3']<=0:raise ValueError('Volume esterno non positivo')
    # Weld geometry only for computation; original primitives are never rewritten.
    triangles=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in parts]).astype(float)*mm_per_unit
    v,inv=np.unique(triangles,axis=0,return_inverse=True);f=inv.reshape(-1,3)
    mesh=trimesh.Trimesh(vertices=v,faces=f,process=False)
    if not mesh.is_volume or mesh.body_count!=1:raise ValueError('Richiesto un solo corpo esterno chiuso e orientato, non un guscio già cavo')
    if np.max(np.abs(v))/h>1e8:raise ValueError('Coordinate troppo lontane dall’origine rispetto al passo')
    origin=np.floor(v.min(0)/h)*h-3*h
    dims_float=np.ceil((v.max(0)-origin)/h)+4
    if not np.isfinite(dims_float).all() or np.any(dims_float>MAX_GRID) or np.prod(dims_float)>MAX_GRID:raise ValueError('Griglia oltre limite: aumentare il passo o ridurre il modello')
    dims=tuple(dims_float.astype(int))
    # Every subdivided edge <= h: every source surface point is within h of a sample.
    edge=np.linalg.norm(np.diff(v[f[:,[0,1,2,0]]],axis=1),axis=2).max(1)
    steps=np.maximum(0,np.ceil(np.log2(np.maximum(edge/h,1)))).astype(int)
    if np.max(steps)>12 or np.sum(4.**steps)>MAX_SAMPLES:raise ValueError('Campionamento superficie oltre limite: aumentare il passo')
    samples,_=trimesh.remesh.subdivide_to_size(v,f,max_edge=h,max_iter=int(np.max(steps))+1)
    samples=np.unique(samples,axis=0)
    idx=np.rint((samples-origin)/h).astype(int);surface=np.zeros(dims,bool);surface[tuple(idx.T)]=True
    # Close small digital gaps with one face-connected dilation. This is a conservative
    # digital barrier, not a reconstruction of the external surface.
    surface=ndi.binary_dilation(surface,iterations=1)
    filled=ndi.binary_fill_holes(surface)
    if not np.any(filled & ~surface):raise ValueError('Interno non identificabile alla risoluzione scelta')
    dist=ndi.distance_transform_edt(filled & ~surface,sampling=h)
    # Extra margin accounts for sampling and marching cubes interpolation.
    threshold=opt.wall_mm+3.5*h
    field=dist-threshold
    if opt.reinforcements:
        extra=np.zeros(dims,np.float32);axes=np.ogrid[tuple(slice(0,n) for n in dims)]
        for r in opt.reinforcements:
            rr=sum((origin[i]+axes[i]*h-r.center_mm[i])**2 for i in range(3))
            extra=np.maximum(extra,r.extra_mm*np.maximum(0,1-np.sqrt(rr)/r.radius_mm))
        field-=extra
    inside=field>0
    if not inside.any():raise ValueError('Nessuna cavità: ridurre spessore o passo')
    _,count=ndi.label(inside)
    if count!=1:raise ValueError('Cavità disconnesse: modificare spessore o rinforzi (prima versione: una sola cavità)')
    iv,iff,_,_=marching_cubes(field.astype(np.float32),level=0,spacing=(h,h,h),allow_degenerate=False,method='lewiner')
    iv=iv.astype(float)+origin
    if len(iff)+before['faces']>MAX_EDIT_FACES:raise ValueError('Troppe facce interne: aumentare il passo')
    # Validate actual float32 local representation, including inward orientation.
    local=(iv/mm_per_unit).astype('<f4');iv=local.astype(float)*mm_per_unit
    cavity=trimesh.Trimesh(vertices=iv,faces=iff,process=False)
    if cavity.volume<0:cavity.invert()
    if not cavity.is_volume or cavity.body_count!=1:raise ValueError('Superficie interna non valida')
    # Lower bound from distances to surface samples, minus coverage and max inner edge.
    # It is conditional on valid source geometry and sampling, not a global thickness certificate.
    tree=cKDTree(samples);nearest=tree.query(iv,k=1)[0]
    inner_edge=float(np.linalg.norm(np.diff(iv[cavity.faces[:,[0,1,2,0]]],axis=1),axis=2).max())
    lower=float(nearest.min()-h-inner_edge)
    if lower<opt.wall_mm-1e-5:raise ValueError('Distanza minima stimata insufficiente: ridurre passo voxel')
    # Digital filling can accidentally enclose external pockets at coarse pitch.
    # Check winding at real cavity vertices against the original oriented surface.
    # Combined with connected inner boundary and positive clearance this guards
    # against choosing an exterior pocket, conditional on a valid source surface.
    winding=[]
    for p in iv[np.linspace(0,len(iv)-1,min(9,len(iv)),dtype=int)]:
        t=triangles.reshape(-1,3,3)-p;aa,bb,cc=t[:,0],t[:,1],t[:,2]
        la,lb,lc=np.linalg.norm(t,axis=2).T
        num=np.einsum('ij,ij->i',aa,np.cross(bb,cc))
        den=la*lb*lc+np.einsum('ij,ij->i',aa,bb)*lc+np.einsum('ij,ij->i',bb,cc)*la+np.einsum('ij,ij->i',cc,aa)*lb
        w=float(np.sum(2*np.arctan2(num,den))/(4*np.pi));winding.append(w)
    if not np.allclose(winding,1,rtol=0,atol=1e-4):raise ValueError('Cavità non interna secondo il test di orientamento: ridurre passo o riparare il modello')
    # Inward faces for the cavity boundary. Encode just new primitive and retain original refs.
    inner_faces=np.asarray(cavity.faces[:,::-1],dtype=np.int64)
    normals=-np.asarray(cavity.vertex_normals,dtype='<f4')
    inner=({'POSITION':local,'NORMAL':normals},inner_faces,-1)
    after,_,_=_topology(parts+[inner]);_healthy(after,True)
    if not 0<after['signed_volume_local3']<before['signed_volume_local3']:raise ValueError('Bilancio volume incompatibile')
    encoded,buf=unpack(_encode(doc,raw,mi,[inner]));encoded['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+encoded['meshes'][mi]['primitives']
    report=dict(source_sha256=sha256(data).hexdigest(),options=opt.model_dump(),mm_per_unit=mm_per_unit,grid=[int(n) for n in dims],samples=len(samples),outer_faces=before['faces'],inner_faces=len(iff),outer_volume_mm3=before['signed_volume_local3']*mm_per_unit**3,material_volume_mm3=after['signed_volume_local3']*mm_per_unit**3,cavity_volume_mm3=float(cavity.volume),sampled_vertex_min_mm=float(nearest.min()),conditional_clearance_lower_mm=lower,topology=after,closed_cavity=True,winding_samples=winding,note='Cavità voxel approssimata, superficie esterna GLB invariata. Margine conservativo dipendente dal passo; non garantisce spessore esatto, assenza di autointersezioni, tenuta o stampabilità. Tagliare il guscio per accedere alla cavità.')
    extras=encoded['meshes'][mi].get('extras',{})
    if not isinstance(extras,dict):raise ValueError('Extras della mesh non supportati')
    encoded['meshes'][mi]['extras']={**extras,'forma_shell':report}
    return pack(encoded,buf),report
