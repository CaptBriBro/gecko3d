"""Bounded calibration, explicit drain passages and mesh-only 3MF Core export.
No claim of process qualification or structural/mechanical simulation.
"""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
from xml.etree import ElementTree as ET
import numpy as np
from scipy import ndimage as ndi
from skimage.measure import marching_cubes
import trimesh


def calibrate_threshold(mask_at,h,volume,target,tolerance):
    def measure(th):
        mask,_=mask_at(th)
        if not mask.any():return 0.
        v,f,_,_=marching_cubes(mask.astype(np.float32),.5,spacing=(h,)*3,allow_degenerate=False)
        if len(f)>500000:raise ValueError('Budget calibrazione superato')
        return abs(float(trimesh.Trimesh(vertices=v,faces=f,process=False).volume))/volume
    lo,hi=.15,.9;vlo,vhi=measure(lo),measure(hi);samples=[(lo,vlo),(hi,vhi)]
    if target>vlo+tolerance or target<vhi-tolerance:raise ValueError(f'Target fuori intervallo stimato: {vhi:.4f}–{vlo:.4f}')
    for _ in range(12):
        mid=(lo+hi)/2;v=measure(mid);samples.append((mid,v))
        if abs(v-target)<=min(tolerance/3,.002):break
        if v>target:lo=mid
        else:hi=mid
    th,v=min(samples,key=lambda item:abs(item[1]-target))
    if abs(v-target)>tolerance:raise ValueError('Target non raggiungibile alla risoluzione scelta')
    return th,dict(requested_fraction=target,tolerance_fraction=tolerance,solved_threshold=th,estimated_fraction=v,threshold_trials=len(samples),estimated_range=[vhi,vlo])


def _drain_geometry(o,tri,occ,axes,removed,drains):
    h=o.voxel_mm;origin=np.array([a[0] for a in axes]);dims=np.array(occ.shape)
    air,_=ndi.label(~occ);outside=air==air[0,0,0];void=(~occ)&(~outside)
    old_distance=ndi.distance_transform_edt(~void,sampling=h) if void.any() else None
    low,high=tri.min((0,1)),tri.max((0,1));cut=np.zeros_like(occ);reports=[];work=0;outside_neighbor=ndi.binary_dilation(outside)
    for d in drains:
        a,b=np.array(d.start_mm),np.array(d.end_mm);v=b-a;length=float(np.linalg.norm(v));rad=d.diameter_mm/2
        if not np.any((a<low-rad-h)|(a>high+rad+h)):raise ValueError('Inizio drenaggio deve essere fuori inviluppo')
        i=np.rint((b-origin)/h).astype(int)
        if np.any(i<0) or np.any(i>=dims) or not removed[tuple(i)]:raise ValueError('Fine drenaggio deve essere in un nuovo vuoto TPMS')
        lo=np.maximum(0,np.floor((np.minimum(a,b)-rad-origin)/h).astype(int));hi=np.minimum(dims-1,np.ceil((np.maximum(a,b)+rad-origin)/h).astype(int));sl=tuple(slice(x,y+1) for x,y in zip(lo,hi));work+=int(np.prod(hi-lo+1))
        if work>30_000_000:raise ValueError('Budget drenaggio superato')
        grid=np.ogrid[sl];xyz=[origin[j]+g*h-a[j] for j,g in enumerate(grid)];tt=np.clip(sum(x*v[j] for j,x in enumerate(xyz))/(length*length),0,1)
        tube=np.zeros_like(occ);tube[sl]=sum((x-tt*v[j])**2 for j,x in enumerate(xyz))<=rad*rad
        new=tube&occ&~removed
        if not new.any():raise ValueError('Drenaggio non attraversa materiale')
        if old_distance is not None and float(old_distance[tube&occ].min())<o.skin_mm+3*h:raise ValueError('Drenaggio troppo vicino a cavità preesistente')
        coords=origin+np.argwhere(tube&occ)*h
        for box in o.keepouts:
            if np.any(np.all(np.abs(coords-np.array(box.center_mm))<=np.array(box.size_mm)/2+3*h,axis=1)):raise ValueError('Drenaggio interseca zona piena protetta')
        # One continuous entry into original material; no traversal of pre-existing open slots.
        n=max(2,int(np.ceil(length/(h/2))));idx=np.rint((a+np.linspace(0,1,n)[:,None]*v-origin)/h).astype(int);valid=np.all((idx>=0)&(idx<dims),axis=1);inside=np.zeros(n,bool);inside[valid]=occ[tuple(idx[valid].T)]
        if not inside[-1] or np.count_nonzero(np.diff(inside))!=1:raise ValueError('Drenaggio attraversa più superfici sorgente')
        patch=new&outside_neighbor
        if ndi.label(patch,structure=np.ones((3,3,3)))[1]!=1 or patch.sum()<4:raise ValueError('Bocca drenaggio non risolta o multipla')
        if np.any(cut&ndi.binary_dilation(patch)):raise ValueError('Bocche drenaggio sovrapposte')
        cut|=tube&occ;reports.append(dict(start_mm=d.start_mm,end_mm=d.end_mm,diameter_mm=d.diameter_mm,opening_voxels=int(patch.sum())))
    return cut,reports,void

def drained_lattice(data,scale,o,doc,raw,mi,parts,tri,occ,axes,removed,eligible,before,source_volume,error,omitted,t):
    from .mesh_editing import _topology,_healthy,_encode,MAX_EDIT_FACES
    from .mesh_segmentation import unpack,pack,MAX_VERTICES
    h=o.voxel_mm;origin=np.array([a[0] for a in axes])
    auto=None
    drains=o.drains
    if o.auto_drain is not None:
        from .manufacturing_analysis import plan_drains
        drains,auto=plan_drains(o,tri,occ,axes,removed)
    cut,reports,void=_drain_geometry(o,tri,occ,axes,removed,drains)
    remain=occ&~(removed|cut)
    if ndi.label(remain)[1]!=1:raise ValueError('Drenaggi disconnettono il materiale')
    labels,_=ndi.label(~remain);ext=labels==labels[0,0,0]
    ext26_labels,_=ndi.label(~remain,structure=np.ones((3,3,3)));ext26=ext26_labels==ext26_labels[0,0,0]
    if np.any(ext26&void) or not np.all(ext[cut]):raise ValueError('Drenaggio non connesso o cavità sorgente aperta')
    sealed=removed&~ext;closed=ndi.label(sealed)[1];connected_fraction=float(np.count_nonzero(removed&ext)/removed.sum())
    if o.require_all_drained and sealed.any():raise ValueError('Restano vuoti TPMS non collegati: aggiungere drenaggi')
    # Remesh entire material. No promise of texture, exact dimensions, or minimum channel throat.
    vv,ff,_,_=marching_cubes(remain.astype(np.float32),.5,spacing=(h,)*3,allow_degenerate=False)
    if len(ff)>MAX_EDIT_FACES or len(vv)>MAX_VERTICES:raise ValueError('Drenaggio oltre limite mesh')
    vv=((vv+origin)/scale).astype('<f4');m=trimesh.Trimesh(vertices=vv,faces=ff,process=False)
    if m.volume<0:m.invert()
    if not m.is_volume:raise ValueError('Mesh drenata non valida')
    inner=({'POSITION':vv,'NORMAL':np.asarray(m.vertex_normals,dtype='<f4')},m.faces,-1);after,_,_=_topology([inner]);_healthy(after,True)
    mat=float(m.volume*scale**3);removed_volume=source_volume-mat
    if not 0<mat<source_volume:raise ValueError('Bilancio volume drenato incompatibile')
    report=dict(source_sha256=sha256(data).hexdigest(),options=o.model_dump(),mm_per_unit=scale,grid=list(occ.shape),source_volume_mm3=source_volume,material_volume_mm3=mat,removed_mm3=removed_volume,removed_fraction=removed_volume/source_volume,eligible_voxels=int(eligible.sum()),removed_voxels=int((removed|cut).sum()),voxelization_error_fraction=error,closed_void_components=closed,omitted_small_components=omitted,retained_material_voxel_connected=True,conditional_clearance_lower_mm=None,texture_preserved=False,bands=[],topology=after,drainage=dict(ports=reports,connected_void_fraction=connected_fraction,trapped_void_voxels=int(sealed.sum()),original_closed_void_voxels=int(void.sum()),all_new_voids_exterior=not bool(sealed.any()),extra_cut_voxels=int((cut&~removed).sum()),removed_voxel_mm3=float((removed|cut).sum()*h**3),reconstruction_delta_mm3=mat-float(remain.sum()*h**3)),note='Ricostruzione voxel neutra: texture non trasferita, pelle modificata alle bocche e approssimata altrove. Connettività a 6 vicini, non prova di drenaggio fisico, passaggio minimo, pulizia, spessore o resistenza.')
    if auto is not None:report['automatic_drainage']=auto
    if o.reinforcements:
        from .manufacturing_optimization import reinforcement_report
        report['reinforcement_regions']=reinforcement_report(o,axes,eligible,removed,cut)
    if o.drain_probe_diameter_mm is not None:
        from .manufacturing_optimization import clearance_probe
        report['drainage']['clearance_probe']=clearance_probe(remain,removed,h,o.drain_probe_diameter_mm)
    d,b=unpack(_encode(doc,raw,mi,[inner]));report['manufacturing']=manufacturing_report(mesh_from_glb(pack(d,b),scale));d['meshes'][mi]['extras']={'forma_lattice':report};return pack(d,b),report


def mesh_from_glb(data,scale):
    from .mesh_editing import load
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala non valida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(data)[3]]).astype(float)*scale
    m=trimesh.Trimesh(vertices=tri.reshape(-1,3),faces=np.arange(tri.size//3).reshape(-1,3),process=True)
    if not m.is_volume:raise ValueError('Mesh non chiusa e orientata')
    return m

def manufacturing_report(mesh,overhang_deg=45):
    """Surface-area screening for +Z and five alternative build directions, not slicing."""
    if not mesh.is_volume:raise ValueError('Mesh non chiusa e orientata')
    axes=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)];out=[]
    for axis in axes:
        v=np.asarray(axis);projection=mesh.vertices@v;zmin=float(projection.min());on_bed=np.all(mesh.triangles@v<=zmin+1e-5,axis=1)
        down=mesh.face_normals@v < -np.sin(np.deg2rad(overhang_deg))-1e-9
        area=float(mesh.area_faces[down&~on_bed].sum());out.append(dict(build_axis=list(axis),height_mm=float(np.ptp(projection)),downward_area_mm2=area,downward_area_fraction=area/mesh.area))
    return dict(bounds_mm=mesh.bounds.tolist(),volume_mm3=float(mesh.volume),surface_area_mm2=float(mesh.area),overhang_angle_deg=overhang_deg,orientations=out,lowest_downward_area_axis=min(out,key=lambda a:a['downward_area_mm2'])['build_axis'],note='Screening angolare su triangoli, include superfici interne; non calcola supporti effettivi, ponti, spessori locali o tempi slicer.')


def export_3mf(mesh):
    if not mesh.is_volume or not np.isfinite(mesh.vertices).all():raise ValueError('Mesh 3MF non valida')
    ns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02';ET.register_namespace('',ns);q=lambda name:f'{{{ns}}}{name}'
    model=ET.Element(q('model'),unit='millimeter');resources=ET.SubElement(model,q('resources'));obj=ET.SubElement(resources,q('object'),id='1',type='model');m=ET.SubElement(obj,q('mesh'));vs=ET.SubElement(m,q('vertices'));fs=ET.SubElement(m,q('triangles'))
    for v in mesh.vertices:ET.SubElement(vs,q('vertex'),dict(zip('xyz',(format(float(x),'.12g') for x in v))))
    for f in mesh.faces:ET.SubElement(fs,q('triangle'),dict(zip(('v1','v2','v3'),map(str,f))))
    ET.SubElement(ET.SubElement(model,q('build')),q('item'),objectid='1');buf=BytesIO()
    with ZipFile(buf,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',ET.tostring(model,encoding='utf-8',xml_declaration=True))
    result=buf.getvalue();back=trimesh.load(BytesIO(result),file_type='3mf',force='mesh',process=False)
    if not back.is_volume or not np.allclose(back.bounds,mesh.bounds,atol=1e-6,rtol=0) or abs(back.volume-mesh.volume)>max(.01,mesh.volume*1e-6):raise ValueError('Reimportazione 3MF non valida')
    return result
