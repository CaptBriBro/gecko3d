"""Tangent swept tubes and bounded voxel through-channels, in local mm.
Separate from the legacy branched network contract. No hydraulic certification.
"""
from hashlib import sha256
from math import acos, ceil, cos, pi, sin, tan
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
from pydantic import Field, model_validator
from .fluidic import Strict, _solid
from ..cad.cable import CableCurve

class BendRecipe(Strict):
    points_mm:list[tuple[float,float,float]]=Field(min_length=2,max_length=24)
    inner_diameter_mm:float=Field(default=4,ge=.5,le=80)
    wall_mm:float=Field(default=2,ge=.5,le=30)
    bend_radius_mm:float=Field(default=10,gt=0,le=500)
    separation_mm:float=Field(default=2,ge=.5,le=100)
    @model_validator(mode='after')
    def dimensions(self):
        if self.bend_radius_mm<=self.inner_diameter_mm/2+self.wall_mm:raise ValueError('Raggio di curvatura deve superare il raggio esterno')
        if np.max(np.abs(self.points_mm))>2000:raise ValueError('Coordinate oltre limite')
        return self

class ProtectedBox(Strict):
    min_mm:tuple[float,float,float]
    max_mm:tuple[float,float,float]
    @model_validator(mode='after')
    def dimensions(self):
        if any(b<=a for a,b in zip(self.min_mm,self.max_mm)) or max(map(abs,self.min_mm+self.max_mm))>2000:
            raise ValueError('Volume protetto non valido')
        return self

class OpenChannelRecipe(BendRecipe):
    voxel_mm:float=Field(default=.5,ge=.1,le=5)
    protected_boxes:list[ProtectedBox]=Field(default_factory=list,max_length=32)
    @model_validator(mode='after')
    def resolution(self):
        if self.inner_diameter_mm<6*self.voxel_mm-1e-9 or min(self.wall_mm,self.separation_mm)<3*self.voxel_mm-1e-9:
            raise ValueError('Diametro o margini troppo piccoli rispetto alla risoluzione voxel')
        return self


def _path(r, step=None):
    p=np.asarray(r.points_mm);delta=np.diff(p,axis=0);length=np.linalg.norm(delta,axis=1)
    if np.min(length)<1e-5:raise ValueError('Punti consecutivi coincidenti')
    u=delta/length[:,None];R=r.bend_radius_mm;ro=r.inner_diameter_mm/2+r.wall_mm
    trim=np.zeros(len(p));angles=np.zeros(len(p))
    for i in range(1,len(p)-1):
        t=acos(float(np.clip(u[i-1]@u[i],-1,1)))
        if pi-t<1e-6:raise ValueError('Inversione di 180 gradi non raccordabile')
        if t>1e-7:angles[i]=t;trim[i]=R*tan(t/2)
    residual=length-trim[:-1]-trim[1:]
    if step is not None and R*angles.sum()/step>100000:raise ValueError('Budget campioni curva superato')
    if np.any(residual<1e-5):raise ValueError('Segmenti insufficienti per il raggio richiesto')
    if min(residual[0],residual[-1])<ro:raise ValueError('Terminali rettilinei troppo corti')
    # Conservative check on non-neighbouring original segments; fillets can deviate
    # from the original segments by at most R*tan(turn/2), included in the bound.
    for i in range(len(delta)):
        for j in range(i+2,len(delta)):
            # Both adjacent corner trim distances bound the whole fillet displacement.
            if CableCurve.segment_distance(p[i],p[i+1],p[j],p[j+1])<=2*ro+r.separation_mm+max(trim[i:i+2])+max(trim[j:j+2]):
                raise ValueError('Segmenti non adiacenti troppo vicini (controllo conservativo)')
    edges=[];points=[p[0]];cursor=p[0];sag=0.
    def straight(end):
        nonlocal cursor
        if np.linalg.norm(end-cursor)>1e-8:
            edges.append(cq.Edge.makeLine(cq.Vector(*cursor),cq.Vector(*end)));points.append(end);cursor=end
    for i in range(1,len(p)-1):
        t=angles[i]
        if t==0:straight(p[i]);continue
        start=p[i]-u[i-1]*trim[i];normal=(u[i]-u[i-1]*cos(t))/sin(t);center=start+R*normal
        def at(a):return center+R*(-normal*cos(a)+u[i-1]*sin(a))
        straight(start);end=at(t)
        edges.append(cq.Edge.makeThreePointArc(cq.Vector(*start),cq.Vector(*at(t/2)),cq.Vector(*end)))
        count=max(1,ceil(t/(pi/12)))
        if step is not None:count=max(count,ceil(t*R/step))
        sag=max(sag,R*(1-cos(t/(2*count))))
        points.extend(at(t*k/count) for k in range(1,count+1));cursor=end
    straight(p[-1]);wire=cq.Wire.assembleEdges(edges)
    analytic=float(residual.sum()+R*angles.sum())
    if not wire.isValid() or abs(wire.Length()-analytic)>max(1e-6,analytic*1e-8):raise ValueError('Percorso CAD non valido')
    return wire,np.asarray(points),analytic,int(np.count_nonzero(angles)),sag


def build_bent_tube(recipe):
    r=BendRecipe.model_validate(recipe.model_dump());path,_,length,bends,_=_path(r)
    p=np.asarray(r.points_mm);v=p[1]-p[0];v/=np.linalg.norm(v);ri=r.inner_diameter_mm/2;ro=ri+r.wall_mm
    def sweep(radius):
        w=cq.Wire.makeCircle(radius,cq.Vector(*p[0]),cq.Vector(*v))
        return _solid(cq.Solid.sweep(w,[],path,True,False))
    outer=sweep(ro);lumen=sweep(ri);tube=_solid(outer.cut(lumen))
    for s,expected in [(outer,pi*ro**2*length),(lumen,pi*ri**2*length),(tube,pi*(ro**2-ri**2)*length)]:
        if abs(s.Volume()-expected)>max(.001,expected*1e-6):raise ValueError('Volume sweep incompatibile: possibile autointersezione')
    ports=[]
    for i,j in [(0,1),(-1,-2)]:
        v=p[i]-p[j];v/=np.linalg.norm(v);d=min(.5,ri/2);probe=cq.Solid.makeCylinder(.8*ri,2*d,cq.Vector(*(p[i]-d*v)),cq.Vector(*v));expected=pi*(.8*ri)**2*d
        if tube.intersect(probe).Volume()>1e-7 or abs(lumen.intersect(probe).Volume()-expected)>max(1e-6,expected*1e-5):raise ValueError('Bocca non libera')
        ports.append({'point_mm':p[i].tolist(),'outward':v.tolist(),'area_mm2':pi*ri**2})
    return tube,lumen,dict(recipe=r.model_dump(),centerline_mm=length,bends=bends,bend_radius_mm=r.bend_radius_mm,ports=ports,open_ports=True,port_probe_verified=True,lumen_volume_mm3=lumen.Volume(),material_volume_mm3=tube.Volume(),note='Sweep CAD circolare tangente, diametro uniforme, senza ramificazioni. Nessuna certificazione di tenuta, portata o pressione.')


def _export_pair(tube,lumen,report):
    out=BytesIO()
    import trimesh
    with TemporaryDirectory() as tmp,ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,obj in [('part',tube),('lumen',lumen)]:
            for ext in ['step','stl']:
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(obj,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    re=cq.importers.importStep(str(p)).val()
                    if not re.isValid() or len(re.Solids())!=1 or abs(re.Volume()-obj.Volume())>max(.01,obj.Volume()*1e-5):raise ValueError('Reimportazione STEP non valida')
                else:
                    re=trimesh.load(p,force='mesh')
                    if not re.is_volume or re.body_count!=1:raise ValueError('Reimportazione STL non valida')
                z.write(p,p.name)
        z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False));z.writestr('README.txt','part = tubo, lumen = volume di fluido, non pezzo da stampare. Verificare fisicamente tenuta e pressione.')
    return out.getvalue()


def export_bent_tube(recipe):
    return _export_pair(*build_bent_tube(recipe))


class ReducerRecipe(Strict):
    first_diameter_mm:float=Field(default=8,ge=.5,le=80)
    second_diameter_mm:float=Field(default=4,ge=.5,le=80)
    wall_mm:float=Field(default=2,ge=.5,le=30)
    transition_mm:float=Field(default=12,gt=0,le=500)
    first_collar_mm:float=Field(default=6,ge=1,le=200)
    second_collar_mm:float=Field(default=6,ge=1,le=200)
    @model_validator(mode='after')
    def taper(self):
        if abs(self.first_diameter_mm-self.second_diameter_mm)/2>=self.transition_mm:
            raise ValueError('Conicità troppo elevata: aumentare la lunghezza di transizione')
        return self


def build_reducer(recipe):
    """Coaxial revolved reducer with straight end collars; wall is radial."""
    r=ReducerRecipe.model_validate(recipe.model_dump());a,b=r.first_diameter_mm/2,r.second_diameter_mm/2
    c=r.first_collar_mm;d=c+r.transition_mm;L=d+r.second_collar_mm;w=r.wall_mm
    inner=[(a,0),(a,c),(b,d),(b,L)];outer=[(x+w,z) for x,z in inner]
    def revolve(poly):return _solid(cq.Workplane('XZ').polyline(poly).close().revolve(360,(0,0),(0,1)).val())
    # Equal diameters: remove redundant collinear intermediate profile points.
    if abs(a-b)<1e-10:inner=[(a,0),(a,L)];outer=[(a+w,0),(a+w,L)]
    tube=revolve(outer+inner[::-1]);lumen=revolve([(0,0)]+inner+[(0,L)])
    expected=pi*(a*a*c+(a*a+a*b+b*b)*r.transition_mm/3+b*b*r.second_collar_mm)
    if abs(lumen.Volume()-expected)>max(.001,expected*1e-6):raise ValueError('Bilancio riduttore incompatibile')
    ports=[]
    for z,rad,sign in [(0,a,-1),(L,b,1)]:
        probe=cq.Solid.makeCylinder(rad*.8,1,cq.Vector(0,0,z-.5));v=pi*(rad*.8)**2*.5
        if tube.intersect(probe).Volume()>1e-7 or abs(lumen.intersect(probe).Volume()-v)>max(1e-6,v*1e-5):raise ValueError('Bocca non libera')
        ports.append(dict(point_mm=[0,0,z],outward=[0,0,sign],area_mm2=pi*rad*rad))
    return tube,lumen,dict(recipe=r.model_dump(),centerline_mm=L,ports=ports,open_ports=True,port_probe_verified=True,lumen_volume_mm3=lumen.Volume(),material_volume_mm3=tube.Volume(),radial_wall_mm=w,nominal_conical_normal_wall_mm=float(w*r.transition_mm/np.hypot(r.transition_mm,a-b)),note='Riduttore coassiale con collari cilindrici; spessore radiale, nessuna filettatura, guarnizione o verifica di pressione.')


def export_reducer(recipe):
    return _export_pair(*build_reducer(recipe))


def open_channel_glb(data,mm_per_unit,recipe):
    """Approximate voxel subtraction; protect all previously enclosed voids.
    Exactly two discrete outlet patches, no branched paths. Source not mutated.
    """
    from scipy import ndimage as ndi
    from skimage.measure import marching_cubes
    import trimesh
    from .mesh_grid import _raster
    from .mesh_editing import load,_topology,_healthy,_encode,MAX_EDIT_FACES
    from .mesh_segmentation import unpack,pack,MAX_VERTICES
    from .mesh_rigging import scene_world
    r=OpenChannelRecipe.model_validate(recipe.model_dump());h=r.voxel_mm;ri=r.inner_diameter_mm/2
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala non valida')
    _,curve,length,bends,sag=_path(r,h)
    doc,raw,mi,parts=load(data);before,_,_=_topology(parts);_healthy(before,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*mm_per_unit
    bounds_lo=tri.min(axis=(0,1));bounds_hi=tri.max(axis=(0,1))
    if any(not np.any((p<bounds_lo-h)|(p>bounds_hi+h)) for p in (curve[0],curve[-1])):
        raise ValueError('Terminali devono essere esterni anche all’inviluppo del modello')
    occ,axes,_,_,_=_raster(tri,h);origin=np.array([a[0] for a in axes]);dims=np.array(occ.shape)
    count=int(occ.sum());source_volume=before['signed_volume_local3']*mm_per_unit**3
    if source_volume<=0 or abs(count*h**3-source_volume)>source_volume*.10:raise ValueError('Volume raster incompatibile')
    if ndi.label(occ)[1]!=1:raise ValueError('Materiale disconnesso')
    air,_=ndi.label(~occ);outside=air==air[0,0,0];void=(~occ)&(~outside)
    # Nearest-neighbour centerline samples with at most h/2 spacing; outside
    # endpoints are checked against padded grid or out-of-grid exterior.
    sample=[]
    for a,b in zip(curve,curve[1:]):
        n=max(1,ceil(np.linalg.norm(b-a)/(h/2)))
        if len(sample)+n>100000:raise ValueError('Budget campioni superato')
        sample.extend(a+(b-a)*t/n for t in range(n))
    sample.append(curve[-1]);sample=np.array(sample)
    idx=np.rint((sample-origin)/h).astype(int);valid=np.all((idx>=0)&(idx<dims),axis=1);inside=np.zeros(len(sample),bool);inside[valid]=occ[tuple(idx[valid].T)]
    air_internal=np.zeros(len(sample),bool);air_internal[valid]=void[tuple(idx[valid].T)]
    transitions=np.flatnonzero(np.diff(inside))
    if inside[0] or inside[-1] or len(transitions)!=2 or air_internal.any():raise ValueError('Asse deve attraversare un solo intervallo di materiale fra due estremità esterne')
    if np.linalg.norm(sample[transitions[0]]-sample[0])<ri+h or np.linalg.norm(sample[transitions[-1]]-sample[-1])<ri+h:raise ValueError('Estremità del percorso troppo vicine alla superficie')
    cut=np.zeros_like(occ);work=0;radius=ri+sag
    for a,b in zip(curve,curve[1:]):
        lo=np.maximum(0,np.floor((np.minimum(a,b)-radius-origin)/h).astype(int));hi=np.minimum(dims-1,np.ceil((np.maximum(a,b)+radius-origin)/h).astype(int))
        if np.any(hi<lo):continue
        work+=int(np.prod(hi-lo+1))
        if work>30_000_000:raise ValueError('Budget sottrazione superato')
        sl=tuple(slice(x,y+1) for x,y in zip(lo,hi));grid=np.ogrid[sl];v=b-a;vv=float(v@v)
        if vv<1e-14:continue
        xyz=[origin[i]+g*h-a[i] for i,g in enumerate(grid)];t=np.clip(sum(x*v[i] for i,x in enumerate(xyz))/vv,0,1)
        cut[sl]|=sum((x-t*v[i])**2 for i,x in enumerate(xyz))<=radius**2
    removed=cut&occ
    if not removed.any() or ndi.label(removed)[1]!=1:raise ValueError('Condotto discretizzato non connesso')
    # Preserve pre-existing closed voids, including their nearest material envelope.
    margin=max(r.wall_mm,r.separation_mm)
    # Explicit boxes protect electronics/service spaces even if open to exterior.
    cut_xyz=origin+np.argwhere(removed)*h
    for box in r.protected_boxes:
        lo=np.asarray(box.min_mm);hi=np.asarray(box.max_mm)
        distances=np.linalg.norm(np.maximum(np.maximum(lo-cut_xyz,cut_xyz-hi),0),axis=1)
        if np.min(distances)<margin+np.sqrt(3)*h:raise ValueError('Separazione da volume protetto insufficiente')
    if void.any():
        distances=ndi.distance_transform_edt(~void,sampling=h)
        if float(distances[removed].min())<margin+np.sqrt(3)*h:raise ValueError('Separazione dalle cavità preesistenti insufficiente')
    # Two distinct patches on the original exterior; no other open outlet allowed.
    exposed=removed&ndi.binary_dilation(outside);labels,nports=ndi.label(exposed,structure=np.ones((3,3,3)))
    if nports!=2:raise ValueError('Attese esattamente due bocche esterne distinte')
    patch_centers=[]
    for k in range(1,3):
        vox=np.argwhere(labels==k)
        if len(vox)<4:raise ValueError('Bocca sottorisolta')
        patch_centers.append(origin+vox.mean(0)*h)
    # Check that both openings belong to opposite terminal crossings.
    crossings=[sample[transitions[0]],sample[transitions[1]+1]]
    if any(min(np.linalg.norm(c-q) for c in patch_centers)>ri+2*h for q in crossings) or len({int(np.argmin([np.linalg.norm(c-q) for c in patch_centers])) for q in crossings})!=2:
        raise ValueError('Bocche non corrispondenti agli attraversamenti terminali')
    # Near the exterior, permit a local collar around each verified opening only.
    # Conservative voxel screening, not an exact continuous wall measurement.
    exterior_distance=ndi.distance_transform_edt(~outside,sampling=h)[removed]
    close=cut_xyz[exterior_distance<margin+np.sqrt(3)*h]
    if len(close) and np.any(np.minimum(*(np.linalg.norm(close-c,axis=1) for c in patch_centers))>ri+margin+3*h):
        raise ValueError('Parete esterna troppo sottile lontano dalle bocche')
    remaining=occ&~removed
    if ndi.label(remaining)[1]!=1:raise ValueError('Condotto separa il materiale')
    after_air,_=ndi.label(~remaining);ext=after_air==after_air[0,0,0]
    if not np.all(ext[removed]) or np.any(ext&void):raise ValueError('Continuità del condotto o isolamento dei vani non verificati')
    vv,ff,_,_=marching_cubes(remaining.astype(np.float32),level=.5,spacing=(h,h,h),allow_degenerate=False)
    vv=((vv+origin)/mm_per_unit).astype('<f4')
    if len(ff)>MAX_EDIT_FACES or len(vv)>MAX_VERTICES:raise ValueError('Derivato oltre limite triangoli/vertici')
    m=trimesh.Trimesh(vertices=vv,faces=ff,process=False)
    if m.volume<0:m.invert()
    if not m.is_volume:raise ValueError('Ricostruzione non valida')
    after,_,_=_topology([({'POSITION':vv},m.faces,-1)]);_healthy(after,True)
    out=_encode(doc,raw,mi,[({'POSITION':vv,'NORMAL':np.asarray(m.vertex_normals,dtype='<f4')},m.faces,-1)])
    report=dict(recipe=r.model_dump(),source_sha256=sha256(data).hexdigest(),mm_per_unit=mm_per_unit,centerline_mm=length,bends=bends,ports=[{'point_mm':x.tolist()} for x in patch_centers],open_ports=True,voxel_connectivity_verified=True,enclosed_void_voxels_preserved=int(void.sum()),protected_boxes_checked=len(r.protected_boxes),grid=list(occ.shape),source_volume_mm3=source_volume,removed_voxel_mm3=float(removed.sum()*h**3),material_volume_mm3=float(m.volume*mm_per_unit**3),topology=after,texture_preserved=False,note='Due bocche e isolamento dei vuoti chiusi verificati sulla griglia, non sulla geometria continua. Derivato neutro, originale texturizzato conservato. Raggio e diametro nominali, nessuna certificazione di spessore, tenuta, pressione o portata.')
    d,b=unpack(out);d['meshes'][mi]['extras']={'forma_open_channel':report};return pack(d,b),report
