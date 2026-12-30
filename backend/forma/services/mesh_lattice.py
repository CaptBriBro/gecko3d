"""Local TPMS material removal with unchanged source GLB surfaces.
Voxel topology and conservative sampled clearance; not structural certification.
"""
from hashlib import sha256
from typing import Literal
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .mesh_grid import _raster
from .mesh_shell import MAX_SAMPLES
from .mesh_editing import load,_topology,_healthy,_encode,MAX_EDIT_FACES
from .mesh_segmentation import unpack,pack,MAX_VERTICES
from .mesh_rigging import scene_world
from .mesh_cavity import _winding

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class SolidZone(Strict):
    center_mm:tuple[float,float,float]
    size_mm:tuple[float,float,float]
    @model_validator(mode='after')
    def dimensions(self):
        if min(self.size_mm)<=0 or max(self.size_mm)>1000 or max(map(abs,self.center_mm))>10000:raise ValueError('Zona piena non valida')
        return self

class ReinforcementZone(SolidZone):
    transition_mm:float=Field(default=4,gt=0,le=100)
    threshold_boost:float=Field(default=.3,gt=0,le=.85)

class Drain(Strict):
    start_mm:tuple[float,float,float]
    end_mm:tuple[float,float,float]
    diameter_mm:float=Field(default=4,gt=0,le=30)
    @model_validator(mode='after')
    def dimensions(self):
        if max(map(abs,self.start_mm+self.end_mm))>10000 or np.linalg.norm(np.subtract(self.end_mm,self.start_mm))<1e-5:raise ValueError('Percorso drenaggio non valido')
        return self

class AutoDrain(Strict):
    diameter_mm:float=Field(default=6,gt=0,le=30)
    max_ports:int=Field(default=12,ge=1,le=16)
    directions:list[Literal['+x','-x','+y','-y','+z','-z']]=Field(default_factory=lambda:['-z','+z','-x','+x','-y','+y'],min_length=1,max_length=6)
    @model_validator(mode='after')
    def unique(self):
        if len(set(self.directions))!=len(self.directions):raise ValueError('Direzioni drenaggio duplicate')
        return self

class LatticeOptions(Strict):
    pattern:Literal['gyroid','schwarz_p']='gyroid'
    period_mm:float=Field(default=12,gt=0,le=100)
    voxel_mm:float=Field(default=.75,ge=.1,le=5)
    skin_mm:float=Field(default=2.5,gt=0,le=100)
    threshold_low:float=Field(default=.35,ge=.15,le=.9)
    threshold_high:float=Field(default=.35,ge=.15,le=.9)
    gradient_axis:Literal['x','y','z']='z'
    keepouts:list[SolidZone]=Field(default_factory=list,max_length=32)
    target_removed_fraction:float|None=Field(default=None,gt=0,lt=.9)
    target_tolerance:float=Field(default=.01,ge=.001,le=.05)
    final_target_removed_fraction:float|None=Field(default=None,gt=0,lt=.9)
    reinforcements:list[ReinforcementZone]=Field(default_factory=list,max_length=16)
    drains:list[Drain]=Field(default_factory=list,max_length=16)
    drain_probe_diameter_mm:float|None=Field(default=None,gt=0,le=30)
    require_all_drained:bool=True
    auto_drain:AutoDrain|None=None
    @model_validator(mode='after')
    def resolution(self):
        if self.period_mm<16*self.voxel_mm-1e-8 or self.skin_mm<3*self.voxel_mm-1e-8:raise ValueError('Periodo minimo 16 voxel, pelle minima 3 voxel')
        if self.target_removed_fraction is not None and abs(self.threshold_low-self.threshold_high)>1e-9:raise ValueError('Target uniforme: soglie iniziale e finale devono coincidere')
        if self.target_removed_fraction is not None and (self.drains or self.auto_drain is not None):raise ValueError('Target e drenaggio: eseguire in studi separati; target riferito al reticolo sigillato')
        if self.final_target_removed_fraction is not None:
            if self.target_removed_fraction is not None or not (self.drains or self.auto_drain is not None) or abs(self.threshold_low-self.threshold_high)>1e-9:
                raise ValueError('Target finale richiede drenaggio e soglia base uniforme, senza target sigillato')
            if not self.require_all_drained:raise ValueError('Target finale richiede tutti i nuovi vuoti drenati')
        if self.drain_probe_diameter_mm is not None and (not (self.drains or self.auto_drain is not None) or self.drain_probe_diameter_mm<2*self.voxel_mm-1e-8):raise ValueError('Sonda richiede drenaggio e diametro minimo 2 voxel')
        if any(d.diameter_mm<6*self.voxel_mm-1e-8 for d in self.drains):raise ValueError('Drenaggio: diametro minimo 6 voxel')
        if self.auto_drain is not None and (self.drains or self.auto_drain.diameter_mm<6*self.voxel_mm-1e-8):raise ValueError('Drenaggio automatico: alternativo a quello manuale, diametro minimo 6 voxel')
        return self

def lattice_glb(data,mm_per_unit,options):
    import trimesh
    from skimage.measure import marching_cubes
    o=LatticeOptions.model_validate(options.model_dump());h=o.voxel_mm
    if o.final_target_removed_fraction is not None:
        from .manufacturing_optimization import calibrate_drained
        return calibrate_drained(data,mm_per_unit,o)
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala non valida')
    doc,raw,mi,parts=load(data);before,_,_=_topology(parts);_healthy(before,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*mm_per_unit
    source_volume=before['signed_volume_local3']*mm_per_unit**3
    if source_volume<=0:raise ValueError('Volume sorgente non positivo')
    occ,axes,_,_,_=_raster(tri,h);count=int(occ.sum())
    error=abs(count*h**3-source_volume)/source_volume
    if not count or error>.1 or ndi.label(occ)[1]!=1:raise ValueError('Raster incompatibile o materiale disconnesso')
    # Distance to all original voids, not merely the external surface.
    eligible=occ&(ndi.distance_transform_edt(occ,sampling=h)>o.skin_mm+5*h)
    g=np.ix_(*axes);lo=tri.min((0,1));hi=tri.max((0,1));axis='xyz'.index(o.gradient_axis)
    for box in o.keepouts:
        # Include voxel and tessellation margin outside protected box.
        inside=np.ones(occ.shape,bool)
        for i in range(3):inside&=np.abs(g[i]-box.center_mm[i])<=box.size_mm[i]/2+3*h
        eligible&=~inside
    if not eligible.any():raise ValueError('Nessuna regione interna alleggeribile')
    p=[v*(2*np.pi/o.period_mm) for v in g]
    x,y,z=p
    if o.pattern=='gyroid':field=(np.sin(x)*np.cos(y)+np.sin(y)*np.cos(z)+np.sin(z)*np.cos(x))/1.5
    else:field=(np.cos(x)+np.cos(y)+np.cos(z))/3
    t=np.clip((g[axis]-lo[axis])/(hi[axis]-lo[axis]),0,1)
    threshold=o.threshold_low+(o.threshold_high-o.threshold_low)*t
    # Maximum of overlapping boosts, not sum; smoothstep falloff from each box.
    boost=np.zeros(occ.shape,dtype=np.float32) if o.reinforcements else 0.
    for box in o.reinforcements:
        dist=np.sqrt(sum(np.maximum(np.abs(g[i]-box.center_mm[i])-box.size_mm[i]/2,0.)**2 for i in range(3)))
        weight=np.clip(1-dist/box.transition_mm,0,1);weight=weight*weight*(3-2*weight)
        boost=np.maximum(boost,box.threshold_boost*weight)
    def mask_at(th):
        mask=eligible&(np.abs(field)>np.minimum(1.,th+boost));lab,_=ndi.label(mask);sizes=np.bincount(lab.ravel());small=sizes<8;small[0]=False
        return mask&~small[lab],int(np.count_nonzero(small))
    target=None
    if o.target_removed_fraction is not None:
        # Bounded deterministic search using actual marching-cubes volume, not just voxel count.
        from .lattice_manufacturing import calibrate_threshold
        threshold,target=calibrate_threshold(mask_at,h,source_volume,o.target_removed_fraction,o.target_tolerance)
    removed,omitted=mask_at(threshold)
    if not removed.any():raise ValueError('Nessuna cavità risolta')
    if ndi.label(occ&~removed)[1]!=1:raise ValueError('Reticolo disconnette il materiale alla risoluzione scelta')
    if o.drains or o.auto_drain is not None:
        from .lattice_manufacturing import drained_lattice
        return drained_lattice(data,mm_per_unit,o,doc,raw,mi,parts,tri,occ,axes,removed,eligible,before,source_volume,error,omitted,t)
    # Reject diagonal contact with any existing air, and bound number of new pockets.
    if np.any(removed&ndi.binary_dilation(~occ,structure=np.ones((3,3,3)))):raise ValueError('Vuoto comunicante con una superficie esistente')
    labels,n=ndi.label(removed)
    if n>128:raise ValueError('Troppe cavità: modificare periodo o densità')
    vv,ff,_,_=marching_cubes(removed.astype(np.float32),level=.5,spacing=(h,h,h),allow_degenerate=False)
    vv=((vv+np.array([a[0] for a in axes]))/mm_per_unit).astype('<f4');mm=vv.astype(float)*mm_per_unit
    if len(ff)+before['faces']>MAX_EDIT_FACES or len(vv)+sum(len(a['POSITION']) for a,_,_ in parts)>MAX_VERTICES:raise ValueError('Reticolo oltre limite triangoli/vertici')
    cavity=trimesh.Trimesh(vertices=mm,faces=ff,process=False)
    if cavity.volume<0:cavity.invert()
    if not cavity.is_volume:raise ValueError('Superfici dei vuoti non valide')
    # Conservative clearance of actual reconstructed void surfaces from all original triangles.
    vertices,idx=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True);faces=idx.reshape(-1,3)
    edges=np.linalg.norm(np.diff(vertices[faces[:,[0,1,2,0]]],axis=1),axis=2).max(1)
    steps=np.maximum(0,np.ceil(np.log2(np.maximum(edges/h,1)))).astype(int)
    if np.max(steps)>12 or np.sum(4.**steps)>MAX_SAMPLES:raise ValueError('Budget campionamento sorgente superato')
    samples,_=trimesh.remesh.subdivide_to_size(vertices,faces,max_edge=h,max_iter=int(np.max(steps))+1)
    nearest=cKDTree(samples).query(mm,k=1)[0]
    edge=float(np.linalg.norm(np.diff(mm[cavity.faces[:,[0,1,2,0]]],axis=1),axis=2).max())
    lower=float(nearest.min()-h-edge)
    if lower<o.skin_mm-1e-5:raise ValueError('Margine pelle insufficiente dopo ricostruzione')
    # Each new voxel component starts in material. Additional surface separation above
    # prevents a reconstructed component crossing an original boundary (conditional on source validity).
    winding=[]
    for k,sl in enumerate(ndi.find_objects(labels),1):
        i,j,l=np.argwhere(labels[sl]==k)[0]+np.array([s.start for s in sl]);w=_winding(tri,(axes[0][i],axes[1][j],axes[2][l]));winding.append(float(w))
    if not np.allclose(winding,1,atol=1e-4,rtol=0):raise ValueError('Vuoto non interno al materiale')
    inner=({'POSITION':vv,'NORMAL':-np.asarray(cavity.vertex_normals,dtype='<f4')},np.asarray(cavity.faces[:,::-1]),-1)
    after,_,_=_topology(parts+[inner]);_healthy(after,True)
    material=after['signed_volume_local3']*mm_per_unit**3;volume=float(cavity.volume)
    if not 0<material<source_volume or abs(source_volume-material-volume)>max(.01,source_volume*1e-5):raise ValueError('Bilancio volume incompatibile')
    d,b=unpack(_encode(doc,raw,mi,[inner]));d['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+d['meshes'][mi]['primitives']
    extras=d['meshes'][mi].get('extras',{})
    if not isinstance(extras,dict):raise ValueError('Extras mesh incompatibili')
    # report voxel fractions in three equally spaced spatial zones, not material density in g/cm³.
    bands=[]
    for j in range(3):
        zone=(t>=j/3)&(t<((j+1)/3) if j<2 else t<=1)
        e=int(np.count_nonzero(eligible&zone));r=int(np.count_nonzero(removed&zone))
        bands.append({'eligible_voxels':e,'removed_voxels':r,'retained_fraction':1-r/e if e else None})
    report=dict(source_sha256=sha256(data).hexdigest(),options=o.model_dump(),mm_per_unit=mm_per_unit,grid=list(occ.shape),source_volume_mm3=source_volume,material_volume_mm3=material,removed_mm3=volume,removed_fraction=volume/source_volume,eligible_voxels=int(eligible.sum()),removed_voxels=int(removed.sum()),voxelization_error_fraction=error,closed_void_components=n,omitted_small_components=omitted,retained_material_voxel_connected=True,conditional_clearance_lower_mm=lower,texture_preserved=True,bands=bands,topology=after,note='TPMS a foglio, soglia normalizzata non spessore esatto. Vuoti nuovi sigillati, senza drenaggio. Superfici sorgente e UV invariate; topologia voxel e margine campionato condizionati alla validità della sorgente. Nessuna verifica strutturale, tenuta o stampabilità; non usare con resina/polvere intrappolabile senza drenaggio verificato.')
    if o.reinforcements:
        from .manufacturing_optimization import reinforcement_report
        report['reinforcement_regions']=reinforcement_report(o,axes,eligible,removed)
    from .lattice_manufacturing import manufacturing_report, mesh_from_glb
    # Screening on reconstructed, complete result is attached below.
    if target is not None:
        target['achieved_fraction']=report['removed_fraction'];target['error_fraction']=abs(report['removed_fraction']-o.target_removed_fraction)
        if target['error_fraction']>o.target_tolerance:raise ValueError('Target non raggiunto dopo ricostruzione finale')
        report['target']=target
    d['meshes'][mi]['extras']={**extras,'forma_lattice':report}
    result=pack(d,b);report['manufacturing']=manufacturing_report(mesh_from_glb(result,mm_per_unit));d['meshes'][mi]['extras']={**extras,'forma_lattice':report}
    return pack(d,b),report

def export_lattice(data,scale,options):
    """Export only the complete part; STL coordinates are local millimetres."""
    import json
    import trimesh
    from io import BytesIO
    from zipfile import ZipFile,ZIP_DEFLATED
    result,report=lattice_glb(data,scale,options)
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(result)[3]]).astype(float)*scale
    mesh=trimesh.Trimesh(vertices=tri.reshape(-1,3),faces=np.arange(tri.size//3).reshape(-1,3),process=True)
    if not mesh.is_volume:raise ValueError('STL non valido')
    stl=mesh.export(file_type='stl');re=trimesh.load(BytesIO(stl),file_type='stl',force='mesh')
    if not re.is_volume or abs(re.volume-report['material_volume_mm3'])>max(.01,report['material_volume_mm3']*1e-5):raise ValueError('STL non valido dopo reimportazione')
    from .lattice_manufacturing import export_3mf
    model=export_3mf(mesh)
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        z.writestr('lattice.glb',result);z.writestr('lattice.stl',stl);z.writestr('lattice.3mf',model);z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False));z.writestr('README.txt','STL in millimetri locali, senza trasformazioni scena. 3MF Core mesh in mm, senza materiali/texture o impostazioni slicer. Consultare report per texture e cavità. Connettività voxel non certifica drenaggio fisico. Nessuna certificazione di stampa o resistenza.')
    return out.getvalue()
