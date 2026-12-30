"""Bridge verified ECAD envelopes and selected CAD objects to a local organic cavity.
All placement coordinates are in the active organic mesh's local millimetres.
The enclosure is a conservative common rectangular envelope, not a bespoke fit.
"""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from typing import Literal
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from ..domain.models import Project
from ..domain.hybrid import HybridRecipe
from ..domain.hybrid_spatial import HybridSpatialSettings
from .hybrid_spatial import plan_spatial
from .mesh_cavity import CavitySpec, CavityOptions, cavity_glb
from .mesh_editing import load, cut_glb, CutPlane
from .mesh_segmentation import unpack, pack
from .mesh_rigging import scene_world

class EnclosurePlacement(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    center_mm:tuple[float,float,float]=(0,0,0)
    angle_deg:float=Field(default=0,ge=-180,le=180)
    clearance_mm:float=Field(default=1,ge=.5,le=15)
    wall_mm:float=Field(default=2,gt=0,le=30)
    cad_ids:list[str]=Field(default_factory=list,max_length=16)
    # Plane above every occupied envelope, strictly inside the cavity.
    split:bool=True
    @model_validator(mode='after')
    def limits(self):
        if max(map(abs,self.center_mm))>10000 or len(set(self.cad_ids))!=len(self.cad_ids):raise ValueError('Posizione o ID CAD non validi')
        return self

class OrganicEnclosureRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    project:Project
    recipe:HybridRecipe
    settings:HybridSpatialSettings=Field(default_factory=HybridSpatialSettings)
    placement:EnclosurePlacement=Field(default_factory=EnclosurePlacement)


def _request(req):return OrganicEnclosureRequest.model_validate(req.model_dump() if isinstance(req,OrganicEnclosureRequest) else req)

def snapshot(data,scale,req):
    raw=json.dumps([sha256(data).hexdigest(),float(scale),req.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False)
    return sha256(raw.encode()).hexdigest()

def _bounds(shape):
    b=shape.BoundingBox();return np.array([b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax])

def _intersect(a,b):
    return bool(np.all(np.minimum(a[3:],b[3:])-np.maximum(a[:3],b[:3])>1e-6))

def _mesh(data,scale):
    import trimesh
    parts=load(data)[3];tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*scale
    m=trimesh.Trimesh(vertices=tri.reshape(-1,3),faces=np.arange(tri.size//3).reshape(-1,3),process=True)
    if not m.is_watertight or not m.is_winding_consistent or m.volume<=0:raise ValueError('Mesh non chiusa e orientata')
    return m

def _plan(data,scale,req):
    """Never trust client reports. Recompute the physical and spatial study."""
    from ..cad.geometry import solid
    from ..cad.model import validate
    from ..domain.spatial_dependencies import require_exportable_scene
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala in mm non valida')
    p,r,s,o=req.project,req.recipe,req.settings,req.placement
    if s.allow_unmodeled or s.supports or s.openings:raise ValueError('Usare studio completo senza corpi non modellati né appoggi/aperture del case rettangolare')
    q=plan_spatial(p,r,s);g=q['physical']['geometry']
    if q['status']!='complete' or g['unmodeled_instances'] or not g['valid']:raise ValueError('Studio ECAD non completo: '+str(q['diagnostics'])[:500])
    entries=[];shapes={}
    for kind,key,ident in [('board','boards','id'),('body','bodies','instance_id')]:
        for b in g[key]:entries.append(dict(id=kind+':'+b[ident],kind=kind,bounds=b['bounds']))
    for e in q['routes']:
        if e['status']!='routed':raise ValueError('Cablaggio incompleto')
        entries.append(dict(id='wire:'+str(e['index']),kind='wire',bounds=e['bounds'],centerline=e['centerline'],diameter=e['path']['diameter'],length_mm=e['length_mm']))
    if not entries:raise ValueError('Assemblaggio vuoto')
    if o.cad_ids:
        validate(p.cad_objects);require_exportable_scene(p.cad_objects,p)
        byid={a['id']:a for a in p.cad_objects};cache={}
        for id in o.cad_ids:
            a=byid.get(id)
            if not a or not a.get('visible') or a.get('type')=='line' or a.get('manufacturing_reference') or a.get('reference_kind')=='electronics':raise ValueError('Riferimento CAD non selezionabile: '+id)
            sh=solid(a,byid,cache);b=_bounds(sh)
            if not sh.isValid() or not sh.Solids() or sh.Volume()<=0:raise ValueError('Solido CAD non valido: '+id)
            if any(_intersect(b,np.array(x['bounds'])) for x in entries):raise ValueError('Possibile interferenza AABB del CAD: '+id)
            entries.append(dict(id='cad:'+id,kind='cad',bounds=b.tolist()));shapes['cad:'+id]=sh
    boxes=np.array([x['bounds'] for x in entries],float)
    if not np.isfinite(boxes).all() or np.any(boxes[:,3:]<=boxes[:,:3]):raise ValueError('Ingombri non validi')
    lo,hi=boxes[:,:3].min(0),boxes[:,3:].max(0);center=(lo+hi)/2;size=hi-lo
    a=np.deg2rad(o.angle_deg);rot=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
    target=np.array(o.center_mm);translation=target-rot@center
    cavity=CavitySpec(id='ecad-assembly',name='Assemblaggio ECAD/CAD',center_mm=tuple(target),size_mm=tuple(size),clearance_mm=o.clearance_mm,angle_deg=o.angle_deg)
    derived,cr=cavity_glb(data,scale,CavityOptions(wall_mm=o.wall_mm,partition_mm=o.wall_mm,cavities=[cavity]))
    report=dict(snapshot=snapshot(data,scale,req),source_sha256=sha256(data).hexdigest(),project_id=p.id,project_revision=p.revision,spatial_snapshot=q['snapshot'],mm_per_unit=scale,placement=o.model_dump(mode='json'),project_bounds_mm=[lo.tolist(),hi.tolist()],assembly_size_mm=size.tolist(),rotation=rot.tolist(),translation_mm=translation.tolist(),entries=entries,cavity=cr,split=None,attachment_verified=False,note='Vano comune da inviluppi conservativi ECAD e CAD; non verifica montaggio fisico, connettori, appoggi, fissaggi, tenuta o resistenza. La ricetta e lo snapshot vanno ricalcolati dopo modifiche.')
    halves=None
    if o.split:
        # Do not silently open pre-existing sealed chambers. A split is restricted
        # to an original single connected skin (through features still require review).
        source=_mesh(data,scale)
        if len(source.split(only_watertight=False))!=1:raise ValueError('Separazione: sorgente con più superfici connesse o cavità esistenti; disattivare split')
        z=float(target[2]+size[2]/2+o.clearance_mm*.5)
        upper,lower,split_report=cut_glb(derived,CutPlane(offset=z/scale))
        if not all(_mesh(x,scale).is_volume for x in (upper,lower)):raise ValueError('Sezioni non valide')
        report['split']=dict(axis='z',offset_mm=z,above_assembly_mm=o.clearance_mm*.5,**split_report)
        halves=(upper,lower)
    # Persist stable recipe references on the complete cavity, not as a claim of attachment.
    d,b=unpack(derived)
    if not isinstance(d.get('extras',{}),dict):raise ValueError('Extras GLB non supportati')
    d.setdefault('extras',{})['forma_enclosure']={'snapshot':report['snapshot'],'project_id':p.id,'project_revision':p.revision,'source_sha256':report['source_sha256'],'placement':o.model_dump(mode='json'),'spatial_snapshot':q['snapshot']}
    derived=pack(d,b)
    return derived,halves,report,shapes

def study_enclosure(data,scale,request):
    return _plan(data,scale,_request(request))[2]

def _overlay(data,scale,report,shapes):
    """Reference-only GLB, never printable. Use the same mesh-local pose as cavity."""
    import trimesh
    doc,original=unpack(data);raw=bytearray(original)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);m=world[node]
    r=np.array(report['rotation']);t=np.array(report['translation_mm'])
    colors={'board':[.16,.5,.28,1.],'body':[.15,.22,.28,1.],'wire':[.88,.5,.1,1.],'cad':[.4,.55,.72,1.]}
    total=0
    def vec3(x):
        a=np.asarray(x,dtype='<f4');raw.extend(b'\0'*(-len(raw)%4));off=len(raw);raw.extend(a.tobytes());v=len(doc['bufferViews']);doc['bufferViews'].append(dict(buffer=0,byteOffset=off,byteLength=a.nbytes,target=34962));i=len(doc['accessors']);doc['accessors'].append(dict(bufferView=v,componentType=5126,count=len(a),type='VEC3',min=a.min(0).tolist(),max=a.max(0).tolist()));return i
    for e in report['entries']:
        b=np.array(e['bounds']);kind=e['kind']
        if kind=='cad':
            v,f=shapes[e['id']].tessellate(.1,.2);tri=np.array([p.toTuple() for p in v])[np.asarray(f)]
        elif kind=='wire':
            meshes=[trimesh.creation.cylinder(radius=e['diameter']/2,segment=[a,b],sections=8) for a,b in zip(e['centerline'],e['centerline'][1:])];tri=np.concatenate([x.triangles for x in meshes])
        else:
            mesh=trimesh.creation.box(extents=b[3:]-b[:3]);tri=mesh.triangles+(b[:3]+b[3:])/2
        tri=((tri@r.T+t)/scale)@m[:3,:3].T+m[:3,3];norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);length=np.linalg.norm(norm,axis=1);keep=length>1e-20;tri=tri[keep];norm=norm[keep]/length[keep,None];total+=len(tri)
        if not len(tri) or total>100000:raise ValueError('Overlay oltre limite')
        pos=vec3(tri.reshape(-1,3));normal=vec3(np.repeat(norm,3,axis=0));mat=len(doc.setdefault('materials',[]));doc['materials'].append({'name':e['id'],'pbrMetallicRoughness':{'baseColorFactor':colors[kind],'metallicFactor':0,'roughnessFactor':.7}})
        mi=len(doc['meshes']);doc['meshes'].append({'name':e['id'],'primitives':[{'attributes':{'POSITION':pos,'NORMAL':normal},'material':mat}]});ni=len(doc['nodes']);doc['nodes'].append({'name':e['id'],'mesh':mi,'extras':{'forma_reference_only':True}});doc['scenes'][0]['nodes'].append(ni)
    if not isinstance(doc.get('extras',{}),dict):raise ValueError('Extras GLB non supportati')
    doc.setdefault('extras',{})['forma_reference_only']=True
    return pack(doc,raw)

def preview_enclosure(data,scale,request):
    d,halves,r,shapes=_plan(data,scale,_request(request))
    if not halves:raise ValueError('Anteprima con riferimenti richiede separazione')
    return _overlay(halves[1],scale,r,shapes)

def _approved(data,scale,request,token,confirmed):
    req=_request(request)
    if confirmed is not True or token!=snapshot(data,scale,req):raise ValueError('Approvazione mancante o studio obsoleto')
    return req,_plan(data,scale,req)

def apply_enclosure(data,scale,request,token,confirmed=False):
    _,(d,_,r,_)=_approved(data,scale,request,token,confirmed)
    return d,r

def export_enclosure(data,scale,request,token,confirmed=False):
    req,(d,halves,r,shapes)=_approved(data,scale,request,token,confirmed)
    import trimesh
    import cadquery as cq
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        z.writestr('enclosure.glb',d);z.writestr('recipe.json',req.model_dump_json(indent=2));z.writestr('report.json',json.dumps(r,indent=2,ensure_ascii=False,allow_nan=False))
        if halves:
            for name,part in zip(('lid','body'),halves):
                mesh=_mesh(part,scale);stl=mesh.export(file_type='stl');reloaded=trimesh.load(BytesIO(stl),file_type='stl',force='mesh')
                if not reloaded.is_volume or abs(reloaded.volume-mesh.volume)>max(.1,mesh.volume*1e-4):raise ValueError('STL non valido dopo reimportazione: '+name)
                z.writestr(name+'.glb',part);z.writestr(name+'.stl',stl)
            z.writestr('REFERENCE-only.glb',_overlay(halves[1],scale,r,shapes))
        # Keep independent CAD references as exact B-rep, never fuse into printable shell.
        with TemporaryDirectory() as tmp:
            for i,(ident,shape) in enumerate(shapes.items()):
                placed=shape.rotate((0,0,0),(0,0,1),req.placement.angle_deg).translate(tuple(r['translation_mm']))
                path=Path(tmp)/f'cad-{i+1:02d}.step';cq.exporters.export(placed,str(path))
                back=cq.importers.importStep(str(path)).val()
                if not back.isValid() or not back.Solids() or abs(back.Volume()-placed.Volume())>max(.01,placed.Volume()*1e-5):raise ValueError('STEP riferimento non valido: '+ident)
                z.write(path,'CAD-references/'+path.name)
        z.writestr('README.txt','GLB con texture; STL in coordinate locali mesh, millimetri. REFERENCE-only.glb contiene ingombri di elettronica/cablaggi e CAD, NON stampare. Vano senza fissaggi o guarnizioni; verificare accessibilità, carichi, isolamento e montaggio. I file CAD-references sono solidi separati in mm locali, nell’ordine dei riferimenti CAD del report. Non sono uniti al guscio. Il progetto e la ricetta sono snapshot, non sincronizzati automaticamente.\n')
    return out.getvalue()
