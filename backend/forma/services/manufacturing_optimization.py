"""Bounded full-geometry calibration and neutral slicer handoff, no G-code."""
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from hashlib import sha256
import json
from typing import Literal
import numpy as np
import trimesh
from pydantic import Field,model_validator
from .mesh_lattice import Strict
from .lattice_manufacturing import mesh_from_glb,export_3mf,manufacturing_report


def calibrate_drained(data,scale,o):
    """Search actual reconstructed volumes. Invalid drainage candidates are rejected.
    No monotonicity assumption for automatic drainage; bounded heuristic only.
    """
    from .mesh_lattice import lattice_glb
    from .mesh_segmentation import unpack,pack
    target=o.final_target_removed_fraction;tol=o.target_tolerance
    attempts=[];best=None;tested=set();valid=[]
    def trial(th):
        nonlocal best
        th=round(float(th),6)
        if th in tested:return False
        tested.add(th)
        opts=o.model_copy(update={'final_target_removed_fraction':None,'threshold_low':th,'threshold_high':th})
        try:
            d,r=lattice_glb(data,scale,opts);v=r['removed_fraction'];err=abs(v-target)
            if not r['drainage']['all_new_voids_exterior']:raise ValueError('Vuoti residui')
            attempts.append(dict(threshold=th,achieved_fraction=v,ports=len(r['drainage']['ports']),valid=True));valid.append((th,v))
            if best is None or err<best[0]:best=(err,th,d,r)
            return err<=tol
        except ValueError as exc:
            attempts.append(dict(threshold=th,valid=False,reason=str(exc)[:240]));return False
    # The user-provided base is a useful starting hint, followed by coarse sampling.
    for th in [o.threshold_low,.15,.55,.75,.9,.35]:
        if trial(th):break
    while (best is None or best[0]>tol) and len(attempts)<12:
        xs=sorted(tested|{.15,.9});brackets=[]
        for (a,va),(b,vb) in zip(sorted(valid),sorted(valid)[1:]):
            if (va-target)*(vb-target)<0:brackets.append((a,b))
        gaps=[(a,b) for a,b in zip(xs,xs[1:]) if b-a>1e-5]
        if not gaps:break
        preferred=[(a,b) for a,b in gaps if any(a>=l and b<=h for l,h in brackets)]
        pool=preferred or gaps
        # When no bracket exists, prefer a broad unsampled interval near the best candidate.
        a,b=max(pool,key=lambda p:(p[1]-p[0],-abs(sum(p)/2-(best[1] if best else .35))))
        if trial((a+b)/2):break
    if best is None or best[0]>tol:
        closest='nessuna geometria valida' if best is None else f'più vicino {100*best[3]["removed_fraction"]:.3f}%'
        raise ValueError(f'Target finale non raggiunto in {len(attempts)} tentativi: {closest}; ricerca limitata, modificare target o ricetta')
    err,th,d,r=best
    r['options']=o.model_dump();r['final_target']={'requested_fraction':target,'tolerance_fraction':tol,'achieved_fraction':r['removed_fraction'],'error_fraction':err,'solved_threshold':th,'trials':attempts,'note':'Volume finale ricostruito incluso drenaggio e scostamento raster; ricerca limitata, non ottimo globale.'}
    doc,raw=unpack(d);mi=next(n['mesh'] for n in doc['nodes'] if 'mesh' in n);doc['meshes'][mi]['extras']['forma_lattice']=r
    return pack(doc,raw),r

def reinforcement_report(o,axes,eligible,removed,cut=None):
    g=np.ix_(*axes);rows=[]
    for box in o.reinforcements:
        core=np.ones(eligible.shape,bool)
        for i in range(3):core&=np.abs(g[i]-box.center_mm[i])<=box.size_mm[i]/2
        e=int(np.count_nonzero(eligible&core));r=int(np.count_nonzero(removed&core));extra=int(np.count_nonzero(cut&~removed&core)) if cut is not None else 0
        rows.append(dict(zone=box.model_dump(),eligible_core_voxels=e,tpms_removed_core_voxels=r,extra_drain_core_voxels=extra,retained_eligible_fraction=1-r/e if e else None))
    return rows

def clearance_probe(remain,new_void,h,diameter):
    """Discrete spherical-center accessibility; not a continuous throat measurement.
    Count only new void voxels with EDT >= radius, report narrow voxels separately.
    """
    from scipy import ndimage as ndi
    # Pad the grid because a large probe may not fit in the original air padding.
    radius=diameter/2;pad=int(np.ceil(radius/h))+2
    if np.prod(np.array(remain.shape)+2*pad)>6_000_000:raise ValueError('Budget sonda drenaggio superato')
    air=~np.pad(remain,pad,constant_values=False)
    centers=air&(ndi.distance_transform_edt(air,sampling=h)>=radius+1e-9)
    labels,_=ndi.label(centers);external=labels[0,0,0]
    if not external:raise ValueError('Sonda: esterno non risolto')
    sl=tuple(slice(pad,-pad) for _ in range(3));eligible=centers[sl]&new_void;accessible=(labels[sl]==external)&eligible
    total=int(new_void.sum());n=int(eligible.sum());r=int(accessible.sum())
    return dict(diameter_mm=diameter,new_void_voxels=total,eligible_center_voxels=n,accessible_center_voxels=r,unreachable_center_voxels=n-r,below_clearance_voxels=total-n,accessible_center_fraction=r/n if n else None,note='Sonda discreta EDT: accessibilità dei centri a 6 vicini, non misura esatta della strozzatura o prova di drenaggio fisico.')

class PrintJobOptions(Strict):
    build_axis:Literal['+x','-x','+y','-y','+z','-z']='+z'
    bed_mm:tuple[float,float,float]=(220,220,250)
    edge_margin_mm:float=Field(default=5,ge=0,le=100)
    nozzle_mm:float=Field(default=.4,gt=0,le=3)
    layer_mm:float=Field(default=.2,gt=0,le=2)
    material:Literal['PLA','PETG','ABS','ASA','TPU','other']='PLA'
    @model_validator(mode='after')
    def dimensions(self):
        if min(self.bed_mm)<=0 or max(self.bed_mm)>2000 or 2*self.edge_margin_mm>=min(self.bed_mm[:2]) or self.layer_mm>self.nozzle_mm:raise ValueError('Dimensioni piatto o quote processo non valide')
        return self

def prepare_print_job(data,scale,options):
    o=PrintJobOptions.model_validate(options.model_dump());m=mesh_from_glb(data,scale)
    v=np.zeros(3);v['xyz'.index(o.build_axis[1])]=1 if o.build_axis[0]=='+' else -1
    transform=trimesh.geometry.align_vectors(v,[0,0,1]);m.apply_transform(transform)
    size=m.extents;bed=np.asarray(o.bed_mm);margin=o.edge_margin_mm
    if np.any(size>bed-np.array([2*margin,2*margin,0])+1e-7):raise ValueError('Pezzo oltre volume utile di stampa')
    shift=np.array([bed[0]/2,bed[1]/2,0])-np.array([m.bounds.mean(0)[0],m.bounds.mean(0)[1],m.bounds[0,2]])
    m.apply_translation(shift);transform[:3,3]+=shift
    if not m.is_volume:raise ValueError('Mesh orientata non valida')
    report=dict(source_sha256=sha256(data).hexdigest(),mm_per_unit=scale,options=o.model_dump(),transform_local_mm_to_bed=transform.tolist(),bounds_mm=m.bounds.tolist(),size_mm=size.tolist(),volume_mm3=float(m.volume),fits_bed=True,orientation=manufacturing_report(m),slicer_executed=False,note='3MF Core e STL posizionati in coordinate piatto (origine angolo inferiore). Parametri processo indicativi in JSON, non importati automaticamente dallo slicer. Nessun G-code, supporto o certificazione di stampa.')
    return m,report

def export_print_job(data,scale,options):
    m,r=prepare_print_job(data,scale,options);stl=m.export(file_type='stl');back=trimesh.load(BytesIO(stl),file_type='stl',force='mesh')
    if not back.is_volume or not np.allclose(back.bounds,m.bounds,atol=.0002,rtol=0) or abs(back.volume-m.volume)>max(.01,m.volume*1e-5):raise ValueError('Reimportazione STL non valida')
    buf=BytesIO()
    with ZipFile(buf,'w',ZIP_DEFLATED) as z:
        z.writestr('print.3mf',export_3mf(m));z.writestr('print.stl',stl);z.writestr('report.json',json.dumps(r,indent=2,allow_nan=False));z.writestr('process-hints.json',options.model_dump_json(indent=2));z.writestr('README.txt','Importare print.3mf o print.stl nello slicer; scegliere il profilo reale di stampante/materiale, verificare scala e posizione, supporti, pareti e anteprima strati. Alcuni slicer ricentrano automaticamente. I suggerimenti JSON non sono un profilo nativo. Nessun G-code generato.')
    return buf.getvalue()
