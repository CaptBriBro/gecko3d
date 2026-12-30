"""Removable screw cover for an EXISTING opening on a topmost planar +Z rim.
Does not cut a new access opening or certify pressure sealing.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
import trimesh
from pydantic import Field,model_validator
from shapely.geometry import Polygon,Point,box
from shapely.ops import unary_union
from ..cad.organic_mounting import Strict
from .organic_insert_anchor import InsertAnchors
from .organic_port_fastening import blind_bottom
from .organic_enclosure import _mesh,_overlay
from .mesh_editing import load,_topology,_healthy
from .mesh_rigging import scene_world
from .mesh_cavity import _winding
from .mesh_segmentation import unpack,pack

class AccessRecipe(Strict):
    center_xy_mm:tuple[float,float]=(0,0)
    rim_z_mm:float
    size_mm:tuple[float,float]=(90,60)
    plate_mm:float=Field(default=3,ge=1,le=15)
    overlap_mm:float=Field(default=2,ge=1,le=20)
    anchors:InsertAnchors
    @model_validator(mode='after')
    def dimensions(self):
        if min(self.size_mm)<10 or max(self.size_mm)>300 or max(map(abs,(*self.center_xy_mm,self.rim_z_mm)))>10000:raise ValueError('Quote sportello non valide')
        return self

def _req(r):return AccessRecipe.model_validate(r.model_dump() if isinstance(r,AccessRecipe) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def prepare_access(data,scale,request):
    r=_req(request)
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala in mm non valida')
    doc,_,_,parts=load(data);top,_,_=_topology(parts);_healthy(top,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*scale;z=float(np.float32(r.rim_z_mm/scale))*scale;x,y=r.center_xy_mm;w,d=r.size_mm;f=r.anchors;tol=max(1e-5,np.ptp(tri.reshape(-1,3),axis=0).max()*2e-6)
    if abs(tri[:,:,2].max()-z)>tol:raise ValueError('Bordo deve essere il piano superiore del corpo')
    patch=tri[np.all(np.abs(tri[:,:,2]-z)<=tol,axis=1)]
    if not len(patch) or np.any(np.cross(patch[:,1]-patch[:,0],patch[:,2]-patch[:,0])[:,2]<=0):raise ValueError('Bordo +Z planare non verificabile')
    region=unary_union([Polygon(t[:,:2]) for t in patch]);polys=[region] if region.geom_type=='Polygon' else list(region.geoms)
    holes=[Polygon(h) for p in polys if p.geom_type=='Polygon' for h in p.interiors]
    chosen=[h for h in holes if h.contains(Point(x,y))]
    if len(chosen)!=1:raise ValueError('Centro deve selezionare una sola apertura esistente')
    opening=chosen[0];foot=box(x-w/2,y-d/2,x+w/2,y+d/2)
    if not foot.buffer(tol).covers(opening.buffer(r.overlap_mm,join_style=2)):raise ValueError('Sportello non copre apertura con sovrapposizione richiesta')
    if not region.union(opening).buffer(tol).covers(foot):raise ValueError('Sportello sporge dal bordo o copre altre aperture')
    if abs(_winding(tri,(x,y,z-.05)))>1e-4:raise ValueError('Apertura non libera al centro')
    centers=[];head=f.head_diameter_mm/2;g=f.land_mm;rad=f.clearance_mm/2
    for u,v in f.xy_mm:
        p=np.array([x+u,y+v]);q=Point(*p)
        if abs(u)+head+g>=w/2 or abs(v)+head+g>=d/2 or not region.contains(q.buffer(head+g,quad_segs=64)):raise ValueError('Fissaggio sportello fuori dal bordo utile')
        if any(np.linalg.norm(p-c)<=2*(head+g) for c in centers):raise ValueError('Teste viti troppo vicine')
        centers.append(p)
    derived,rows,removed=blind_bottom(data,scale,z,[tuple(p) for p in centers],f,normal_sign=1)
    # The entire shell is below the uppermost plane. Straight upward removal
    # of the plate therefore cannot collide with it (screws removed first).
    start=z+.05;s=cq.Solid.makeBox(w,d,r.plate_mm,cq.Vector(x-w/2,y-d/2,start));expected=np.pi*rad**2*r.plate_mm
    for p,row in zip(centers,rows):
        drill=cq.Solid.makeCylinder(rad,r.plate_mm+.2,cq.Vector(*p,start-.1))
        if abs(s.intersect(drill).Volume()-expected)>max(.001,expected*1e-6):raise ValueError('Passante sportello non valido')
        s=s.cut(drill).clean()
        if s.intersect(drill).Volume()>1e-7:raise ValueError('Passante ostruito')
        row.update(head_diameter_mm=f.head_diameter_mm,head_height_mm=f.head_height_mm)
    if not s.isValid() or len(s.Solids())!=1:raise ValueError('Sportello CAD non valido')
    b=s.BoundingBox();bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax];token=snapshot(data,scale,r)
    q=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),recipe=r.model_dump(mode='json'),mm_per_unit=scale,bounds_mm=bounds,opening_area_mm2=opening.area,opening_bounds_mm=list(opening.bounds),plate_volume_mm3=s.Volume(),removed_shell_mm3=removed,anchor_rows=rows,fastening_geometry_verified=True,vertical_removal_verified=True,plate_gap_mm=.05,note='Sportello su apertura preesistente, bordo superiore +Z. Rimozione verticale con viti rimosse; nessuna nuova apertura, filettatura, serraggio o tenuta fisica verificati. Non usare come barriera idraulica.')
    d,raw=unpack(derived);d.setdefault('extras',{})['forma_access']={'snapshot':token,'source_sha256':q['source_sha256'],'recipe':q['recipe']};derived=pack(d,raw)
    return derived,s,q

def study_access(data,scale,r):return prepare_access(data,scale,r)[2]
def _preview(data,scale,s,q):return _overlay(data,scale,dict(rotation=np.eye(3).tolist(),translation_mm=[0,0,0],entries=[dict(id='service-cover',kind='cad',bounds=q['bounds_mm'])]),{'service-cover':s})
def preview_access(data,scale,r):
    d,s,q=prepare_access(data,scale,r);return _preview(d,scale,s,q)
def export_access(data,scale,r,token,confirmed=False):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    d,s,q=prepare_access(data,scale,r);out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        for ext in ('step','stl'):
            p=Path(tmp)/('service-cover.'+ext);cq.exporters.export(s,str(p),tolerance=.025,angularTolerance=.12)
            if ext=='step':back=cq.importers.importStep(str(p)).val();ok=back.isValid() and len(back.Solids())==1;v=back.Volume();tol=1e-5
            else:back=trimesh.load(p,force='mesh');ok=back.is_volume and back.body_count==1;v=float(back.volume);tol=.01
            if not ok or abs(v-s.Volume())>max(.1,s.Volume()*tol):raise ValueError('Reimportazione sportello non valida')
            z.write(p,p.name)
        mesh=_mesh(d,scale);raw=mesh.export(file_type='stl');back=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
        if not back.is_volume or abs(back.volume-mesh.volume)>max(.1,mesh.volume*1e-4):raise ValueError('STL guscio non valido')
        z.writestr('access-shell.glb',d);z.writestr('access-shell.stl',raw);z.writestr('REFERENCE-only.glb',_preview(d,scale,s,q));z.writestr('recipe.json',r.model_dump_json(indent=2));z.writestr('report.json',json.dumps(q,indent=2,allow_nan=False));z.writestr('README.txt','Sportello e corpo separati in mm locali. Rimuovere la ferramenta prima del sollevamento. REFERENCE-only.glb non stampabile. Non certifica tenuta, serraggio o carico.')
    return out.getvalue()
