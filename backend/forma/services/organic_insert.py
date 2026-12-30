"""Removable CAD support tray in an already opened organic cavity.
Conservative insertion envelope and sampled planar floor; no mesh fusion.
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
from shapely.geometry import MultiPoint,box
from shapely.ops import unary_union
from pydantic import Field,model_validator
from ..cad.organic_mounting import Strict
from .mesh_cavity import _winding
from .mesh_editing import load,_topology,_healthy
from .mesh_rigging import scene_world
from .organic_enclosure import _overlay,_mesh
from .organic_insert_anchor import InsertAnchors,anchor_insert

class InsertRecipe(Strict):
    center_xy_mm:tuple[float,float]=(0,0)
    floor_z_mm:float
    size_mm:tuple[float,float]=(30,20)
    plate_mm:float=Field(default=2,ge=1,le=10)
    rail_height_mm:float=Field(default=5,ge=1,le=30)
    rail_width_mm:float=Field(default=3,ge=1,le=15)
    clearance_mm:float=Field(default=1,ge=.5,le=10)
    anchors:InsertAnchors|None=None
    @model_validator(mode='after')
    def dimensions(self):
        x,y=self.size_mm
        if min(x,y)<10 or max(x,y)>300 or 2*self.rail_width_mm+2>=y or max(map(abs,(*self.center_xy_mm,self.floor_z_mm)))>10000:raise ValueError('Dimensioni inserto non valide')
        return self

def _req(r):return InsertRecipe.model_validate(r.model_dump() if isinstance(r,InsertRecipe) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _prepare_insert(data,scale,request):
    r=_req(request)
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala in mm non valida')
    doc,_,_,parts=load(data);top,_,_=_topology(parts);_healthy(top,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*scale;lo,hi=tri.min(1),tri.max(1);x,y=r.center_xy_mm;w,d=r.size_mm;z=r.floor_z_mm;g=r.clearance_mm;eps=.05
    if z+r.plate_mm+r.rail_height_mm>=hi[:,2].max():raise ValueError('Inserto oltre altezza sorgente')
    # Above floor, require a completely clear conservative vertical insertion prism.
    boxlo=np.array([x-w/2-g,y-d/2-g,z+eps]);boxhi=np.array([x+w/2+g,y+d/2+g,hi[:,2].max()+g])
    rect=box(*boxlo[:2],*boxhi[:2])
    candidates=tri[np.all((hi>=boxlo)&(lo<=boxhi),axis=1)]
    for face in candidates:
        pts=[]
        for a,b in zip(face,np.roll(face,-1,axis=0)):
            if a[2]>=boxlo[2]:pts.append(a[:2])
            if (a[2]>=boxlo[2])!=(b[2]>=boxlo[2]):pts.append((a+(b-a)*((boxlo[2]-a[2])/(b[2]-a[2])))[:2])
        if pts and MultiPoint(pts).convex_hull.intersects(rect):raise ValueError('Percorso verticale o margine inserto non libero')
    # The only surface allowed through the contact footprint is planar at the floor.
    footprint=(hi[:,0]>=x-w/2)&(lo[:,0]<=x+w/2)&(hi[:,1]>=y-d/2)&(lo[:,1]<=y+d/2)&(hi[:,2]>=z-eps)&(lo[:,2]<=z+eps)
    contact=box(x-w/2,y-d/2,x+w/2,y+d/2);floor=[]
    for face in tri[footprint]:
        projected=MultiPoint(face[:,:2]).convex_hull
        if not projected.intersects(contact):continue
        if np.max(np.abs(face[:,2]-z))>eps:raise ValueError('Fondo planare non verificabile')
        if projected.area>0:floor.append(projected)
    if not floor or not unary_union(floor).buffer(1e-6).covers(contact):raise ValueError('Fondo planare non copre il supporto')
    for dx in [-w*.45,0,w*.45]:
        for dy in [-d*.45,0,d*.45]:
            if abs(_winding(tri,(x+dx,y+dy,z-eps))-1)>1e-4 or abs(_winding(tri,(x+dx,y+dy,z+eps)))>1e-4:raise ValueError('Contatto nominale fondo non verificabile')
    # Lift clearance of 0.05 mm avoids overlap due to float error; not a clamped fixture.
    start=z+eps;s=cq.Solid.makeBox(w,d,r.plate_mm,cq.Vector(x-w/2,y-d/2,start));rw=r.rail_width_mm
    for yy in (y-d/2,y+d/2-rw):s=s.fuse(cq.Solid.makeBox(w,rw,r.rail_height_mm+.1,cq.Vector(x-w/2,yy,start+r.plate_mm-.1)))
    s=s.clean()
    if not s.isValid() or len(s.Solids())!=1:raise ValueError('Inserto CAD non valido')
    derived=data;rows=[];removed=0.
    if r.anchors:derived,s,rows,removed=anchor_insert(data,scale,r,s)
    b=s.BoundingBox();bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax];report=dict(snapshot=snapshot(data,scale,r),recipe=r.model_dump(mode='json'),source_sha256=sha256(data).hexdigest(),mm_per_unit=scale,bounds_mm=bounds,volume_mm3=s.Volume(),floor_gap_mm=eps,vertical_insertion_verified=True,anchored=False,fastening_geometry_verified=bool(rows),anchor_rows=rows,removed_shell_mm3=removed,note=('Inserto removibile con fori passanti e piloti ciechi allineati; predisposizione geometrica al fissaggio, non fissaggio fisico verificato.' if rows else 'Inserto a due guide separato e removibile. Nessuna fusione o fissaggio.')+' Fondo planare, percorso verticale conservativo e gioco nominale 0,05 mm. Sorgente immutata; nessuna verifica di carico.')
    return s,report,derived

def prepare_insert(data,scale,request):
    s,q,_=_prepare_insert(data,scale,request);return s,q

def study_insert(data,scale,r):return prepare_insert(data,scale,r)[1]
def preview_insert(data,scale,r):
    s,q,derived=_prepare_insert(data,scale,r);return _overlay(derived,scale,dict(rotation=np.eye(3).tolist(),translation_mm=[0,0,0],entries=[dict(id='support-insert',kind='cad',bounds=q['bounds_mm'])]),{'support-insert':s})
def export_insert(data,scale,r,token,confirmed=False):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    s,q,derived=_prepare_insert(data,scale,r);out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        for ext in ('step','stl'):
            p=Path(tmp)/('support-insert.'+ext);cq.exporters.export(s,str(p),tolerance=.025,angularTolerance=.12)
            if ext=='step':back=cq.importers.importStep(str(p)).val();ok=back.isValid() and len(back.Solids())==1;v=back.Volume();tol=1e-5
            else:back=trimesh.load(p,force='mesh');ok=back.is_volume and back.body_count==1;v=float(back.volume);tol=.01
            if not ok or abs(v-s.Volume())>max(.1,s.Volume()*tol):raise ValueError('Reimportazione non valida')
            z.write(p,p.name)
        if r.anchors:
            mesh=_mesh(derived,scale);raw=mesh.export(file_type='stl');back=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
            if not back.is_volume or abs(back.volume-mesh.volume)>max(.1,mesh.volume*1e-4):raise ValueError('STL guscio non valido')
            z.writestr('anchored-shell.glb',derived);z.writestr('anchored-shell.stl',raw)
        z.writestr('REFERENCE-only.glb',_overlay(derived,scale,dict(rotation=np.eye(3).tolist(),translation_mm=[0,0,0],entries=[dict(id='support-insert',kind='cad',bounds=q['bounds_mm'])]),{'support-insert':s}));z.writestr('report.json',json.dumps(q,indent=2,allow_nan=False));z.writestr('recipe.json',r.model_dump_json(indent=2));z.writestr('README.txt','Inserto separato in mm locali. Se presenti, piloti e fori passanti sono predisposizioni geometriche, non un fissaggio collaudato. REFERENCE-only.glb solo visualizzazione. Verificare appoggio, fissaggio, carico e montaggio reali.')
    return out.getvalue()
