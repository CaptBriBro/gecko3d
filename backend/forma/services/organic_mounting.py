"""Insert a removable CAD cartridge into a new organic pocket, with optional retained mounting posts.
Uses the original solid skin, the dev.6 cavity engine and dev.8 overlay/export.
Coordinates: mesh-local millimetres, cartridge XY centred and bottom Z=0.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
from pydantic import Field, model_validator
from ..cad.organic_mounting import Strict, CartridgeRecipe, build_cartridge
from .organic_enclosure import OrganicEnclosureRequest, _plan, _mesh, _overlay
from .mesh_cavity import CavitySpec, CavityOptions, CavityPost, cavity_glb, _winding
from .mesh_editing import CutPlane, cut_glb, load
from .mesh_segmentation import unpack, pack

class MountingAnchor(Strict):
    xy_mm:tuple[float,float]
    diameter_mm:float=Field(default=7,ge=4,le=30)
    pilot_mm:float=Field(default=2.6,ge=.8,le=15)
    pilot_depth_mm:float=Field(default=3,ge=1,le=45)
    clearance_mm:float=Field(default=3.4,ge=1,le=20)
    head_diameter_mm:float=Field(default=6,ge=2,le=30)
    head_height_mm:float=Field(default=3,ge=.5,le=20)
    @model_validator(mode='after')
    def dimensions(self):
        if self.pilot_mm>=self.clearance_mm or self.diameter_mm-self.clearance_mm<1.6 or self.head_diameter_mm<=self.clearance_mm:raise ValueError('Quote ancoraggio incompatibili')
        return self

class MountingRequest(Strict):
    cartridge:CartridgeRecipe=Field(default_factory=CartridgeRecipe)
    center_mm:tuple[float,float,float]=(0,0,0)
    angle_deg:float=Field(default=0,ge=-180,le=180)
    installation_clearance_mm:float=Field(default=1,ge=.5,le=15)
    organic_wall_mm:float=Field(default=2,gt=0,le=30)
    anchor_height_mm:float=Field(default=0,ge=0,le=50)
    anchors:list[MountingAnchor]=Field(default_factory=list,max_length=12)
    electronics:OrganicEnclosureRequest|None=None
    electronics_center_mm:tuple[float,float,float]|None=None
    @model_validator(mode='after')
    def dimensions(self):
        if max(map(abs,self.center_mm))>10000:raise ValueError('Centro fuori limite')
        if bool(self.anchors)!=(self.anchor_height_mm>0):raise ValueError('Altezza e ancoraggi devono essere dichiarati insieme')
        if any(a.pilot_depth_mm>=self.anchor_height_mm-.8 for a in self.anchors):raise ValueError('Fondo pilota ancoraggio insufficiente')
        if (self.electronics is None)!=(self.electronics_center_mm is None):raise ValueError('Dichiarare insieme elettronica e centro nel frame cartuccia')
        if self.electronics_center_mm and max(map(abs,self.electronics_center_mm))>1000:raise ValueError('Centro elettronica fuori limite')
        return self

def _validated(req):return MountingRequest.model_validate(req.model_dump() if isinstance(req,MountingRequest) else req)

def mounting_snapshot(data,scale,req):
    return sha256(json.dumps([sha256(data).hexdigest(),float(scale),req.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _anchor_cartridge(req,kit):
    """Through holes in the cartridge floor, aligned with retained organic posts.
    Hardware is not generated. Reserve the declared screw head volume.
    """
    c=req.cartridge;heads=[];cuts=[];checks=[];f=c.floor_mm
    for a in req.anchors:
        x,y=a.xy_mm;radius=max(a.diameter_mm,a.head_diameter_mm)/2+.4
        if abs(x)+radius>=c.width_mm/2-c.wall_mm or abs(y)+radius>=c.depth_mm/2-c.wall_mm:raise ValueError('Ancoraggio troppo vicino a parete cartuccia')
        for b in checks:
            if np.linalg.norm(np.asarray(a.xy_mm)-b[0])<radius+b[1]+.5:raise ValueError('Ancoraggi sovrapposti')
        checks.append((np.asarray(a.xy_mm),radius))
        foot=cq.Solid.makeCylinder(radius,f,cq.Vector(x,y,0))
        if abs(foot.intersect(kit.body).Volume()-foot.Volume())>1e-5:raise ValueError('Appoggio ancoraggio non interamente su fondo')
        head=cq.Solid.makeCylinder(a.head_diameter_mm/2+.4,a.head_height_mm,cq.Vector(x,y,f))
        if any(s is not None and head.intersect(s).Volume()>1e-6 for s in (kit.body,kit.lid,kit.panel)):raise ValueError('Testa vite ancoraggio interferisce con cartuccia')
        heads.append(head);cuts.append(cq.Solid.makeCylinder(a.clearance_mm/2,f+.1,cq.Vector(x,y,-.05)))
    if cuts:
        kit.body=kit.body.cut(*cuts).clean()
        if not kit.body.isValid() or len(kit.body.Solids())!=1:raise ValueError('Fondo cartuccia non valido')
        for cut in cuts:
            if kit.body.intersect(cut).Volume()>1e-7:raise ValueError('Passaggio ancoraggio ostruito')
        kit.report['volumes_mm3']['body']=kit.body.Volume()
        kit.report['anchor_floor_holes']=len(cuts)
    return heads

def _electronic_fit(data,scale,req,kit,heads):
    if req.electronics is None:return None,[],{}
    # Recompute the complete dev.8 study from the provided project and recipe.
    # Its original placement is not used for the final cartridge pose.
    raw=req.electronics.model_dump();raw['placement'].update(center_mm=req.center_mm,angle_deg=req.angle_deg,split=False)
    _,_,q,shapes=_plan(data,scale,OrganicEnclosureRequest.model_validate(raw))
    lo,hi=np.asarray(q['project_bounds_mm']);t=np.asarray(req.electronics_center_mm)-(lo+hi)/2
    c=req.cartridge;entries=[];placed={}
    for e in q['entries']:
        b=np.asarray(e['bounds']);a=b[:3]+t;z=b[3:]+t
        # All occupied envelopes must fit within interior height and straight-wall limits.
        if np.any(a<np.array([-c.width_mm/2+c.wall_mm,-c.depth_mm/2+c.wall_mm,c.floor_mm])-1e-7) or np.any(z>np.array([c.width_mm/2-c.wall_mm,c.depth_mm/2-c.wall_mm,c.height_mm])+1e-7):raise ValueError('Ingombro ECAD fuori dal vano della cartuccia: '+e['id'])
        probe=cq.Solid.makeBox(*(z-a),cq.Vector(*a))
        if any(s is not None and probe.intersect(s).Volume()>1e-6 for s in (kit.body,kit.lid,kit.panel,*heads)):raise ValueError('Interferenza nominale con cartuccia: '+e['id'])
        n={**e,'bounds':np.r_[a,z].tolist()}
        if e['kind']=='wire':n['centerline']=(np.asarray(e['centerline'])+t).tolist()
        if e['kind']=='cad':placed[e['id']]=shapes[e['id']].translate(tuple(t))
        entries.append(n)
    return dict(spatial_snapshot=q['spatial_snapshot'],project_id=q['project_id'],project_revision=q['project_revision'],assembly_size_mm=q['assembly_size_mm'],translation_in_cartridge_mm=t.tolist(),entries=list(entries),nominal_envelopes_clear=True),entries,placed

def _prepare(data,scale,req):
    req=_validated(req);c=req.cartridge;gap=req.installation_clearance_mm
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala in mm non valida')
    if len(_mesh(data,scale).split(only_watertight=False))!=1:raise ValueError('Usare sorgente piena con una superficie connessa, prima delle cavità sigillate')
    kit=build_cartridge(c);heads=_anchor_cartridge(req,kit);size=np.array(kit.report['outer_size_mm']);center=np.asarray(req.center_mm)
    # Construct one pocket around the entire assembled cartridge; choose the split
    # within the upper clearance so the opening has the full rectangular cross-section.
    cavity=CavitySpec(id='mounting-cartridge',name='Sede cartuccia removibile',center_mm=req.center_mm,size_mm=tuple(size),clearance_mm=gap,angle_deg=req.angle_deg,support_height_mm=req.anchor_height_mm,posts=[CavityPost(xy_mm=a.xy_mm,diameter_mm=a.diameter_mm,pilot_mm=a.pilot_mm,pilot_depth_mm=a.pilot_depth_mm) for a in req.anchors])
    derived,cr=cavity_glb(data,scale,CavityOptions(wall_mm=req.organic_wall_mm,partition_mm=req.organic_wall_mm,cavities=[cavity]))
    z=float(center[2]+size[2]/2+gap/2)
    lid,body,split=cut_glb(derived,CutPlane(offset=z/scale))
    for part in (lid,body):
        if not _mesh(part,scale).is_volume:raise ValueError('Separazione non valida')
    ecad,entries,shapes=_electronic_fit(data,scale,req,kit,heads)
    a=np.deg2rad(req.angle_deg);rot=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
    t=center-np.array([0,0,size[2]/2]);token=mounting_snapshot(data,scale,req)
    if req.anchors:
        tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(body)[3]]).astype(float)*scale
        for anchor in req.anchors:
            x,y=anchor.xy_mm;d=anchor.pilot_depth_mm;radius=(anchor.diameter_mm+anchor.pilot_mm)/4
            probes=[((x,y,-d/2),0),((x+radius,y,-d/2),1),((x,y,-(d+req.anchor_height_mm)/2),1),((x,y,.2),0),((x+radius,y,-.15),1),((x+radius,y,.15),0)]
            for point,expected in probes:
                if abs(_winding(tri,rot@point+t)-expected)>1e-4:raise ValueError('Sonda geometrica appoggio organico non valida')
    pocket=size+2*gap
    if req.anchors:pocket[2]=size[2]+gap+req.anchor_height_mm
    report=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),mm_per_unit=scale,recipe=req.model_dump(mode='json'),cartridge=kit.report,pocket_mm=pocket.tolist(),rotation=rot.tolist(),translation_mm=t.tolist(),split_mm=z,split=split,cavity=cr,electronics=ecad,organic_attachment_verified=False,anchor_geometry_verified=bool(req.anchors),anchor_count=len(req.anchors),note='Sede nuova per cartuccia removibile; appoggi integrali opzionali con piloti ciechi e fori passanti allineati nel fondo. Viti reali, ritenzione, accesso utensili e resistenza non verificati. Le due metà organiche non sono fissate fra loro. Sorgente texturizzata conservata.')
    d,b=unpack(derived)
    if not isinstance(d.get('extras',{}),dict):raise ValueError('Extras non supportati')
    d.setdefault('extras',{})['forma_mounting']={'snapshot':token,'source_sha256':report['source_sha256'],'recipe':req.model_dump(mode='json')};derived=pack(d,b)
    for name,obj in [('cartridge-body',kit.body),('cartridge-lid',kit.lid),('cartridge-panel',kit.panel)]:
        if obj is None:continue
        bb=obj.BoundingBox();entries.append(dict(id=name,kind='cad',bounds=[bb.xmin,bb.ymin,bb.zmin,bb.xmax,bb.ymax,bb.zmax]));shapes[name]=obj
    return derived,body,lid,kit,report,entries,shapes

def study_mounting(data,scale,req):return _prepare(data,scale,req)[4]

def preview_mounting(data,scale,req):
    _,body,_,_,report,entries,shapes=_prepare(data,scale,req)
    # Leave cartridge lid off in preview; keep every reference out of print exports.
    entries=[e for e in entries if e['id'] not in ('cartridge-lid','cartridge-panel')]
    return _overlay(body,scale,{**report,'entries':entries},shapes)

def _approved(data,scale,req,token,confirmed):
    req=_validated(req)
    if confirmed is not True or token!=mounting_snapshot(data,scale,req):raise ValueError('Approvazione mancante o studio obsoleto')
    return req,_prepare(data,scale,req)

def apply_mounting(data,scale,req,token,confirmed=False):
    _,(d,_,_,_,report,_,_)=_approved(data,scale,req,token,confirmed);return d,report

def export_mounting(data,scale,req,token,confirmed=False):
    import trimesh
    req,(d,body,lid,kit,report,entries,shapes)=_approved(data,scale,req,token,confirmed)
    out=BytesIO();checks={}
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        z.writestr('organic-pocket.glb',d)
        for name,part in [('organic-body',body),('organic-lid',lid)]:
            m=_mesh(part,scale);raw=m.export(file_type='stl');back=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
            if not back.is_volume or abs(back.volume-m.volume)>max(.1,m.volume*1e-4):raise ValueError('Reimportazione STL non valida: '+name)
            z.writestr(name+'.stl',raw);z.writestr(name+'.glb',part);checks[name+'.stl']=float(back.volume)
        for name,obj in [('cartridge-body',kit.body),('cartridge-lid',kit.lid),('cartridge-panel',kit.panel)]:
            if obj is None:continue
            obj=obj.rotate((0,0,0),(0,0,1),req.angle_deg).translate(tuple(report['translation_mm']))
            for ext in ('step','stl'):
                path=Path(tmp)/f'{name}.{ext}';cq.exporters.export(obj,str(path),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    back=cq.importers.importStep(str(path)).val();vol=back.Volume();ok=back.isValid() and len(back.Solids())==1;tol=1e-5
                else:
                    back=trimesh.load(path,force='mesh');vol=float(back.volume);ok=back.is_volume and back.body_count==1;tol=.01
                if not ok or abs(vol-obj.Volume())>max(.1,obj.Volume()*tol):raise ValueError('Reimportazione non valida: '+path.name)
                checks[path.name]=vol;z.write(path,path.name)
        z.writestr('REFERENCE-only.glb',_overlay(body,scale,{**report,'entries':[e for e in entries if e['id'] not in ('cartridge-lid','cartridge-panel')]},shapes))
        z.writestr('recipe.json',req.model_dump_json(indent=2));z.writestr('report.json',json.dumps({**report,'reimport_volumes_mm3':checks},indent=2,allow_nan=False))
        z.writestr('README.txt','STL e STEP nelle coordinate locali della mesh in mm, parti separate. REFERENCE-only.glb non stampabile. Il coperchio organico non è trattenuto. Appoggi e fori opzionali per cartuccia sono geometria nominale; viti e ritenzione non verificate. Il pannello non ha ritenzione. Nessuna certificazione di tenuta, resistenza, montabilità o stampa.')
    return out.getvalue()
