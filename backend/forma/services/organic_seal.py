"""Rectangular closed gasket gland on the existing organic mounting split.
A CAD-defined void with exact source-skin preservation; optional sealed hydraulic
network in material, below the split. Nominal squeeze only, not a seal rating.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
import trimesh
from pydantic import Field,model_validator
from ..cad.organic_mounting import Strict
from .organic_mounting import MountingRequest,_prepare
from .organic_enclosure import _mesh,_overlay
from .mesh_cavity import _winding,CavitySpec,CavityOptions,cavity_glb
from .organic_closure import ClosureSeat
from .mesh_editing import load,_topology,_healthy,_encode,CutPlane,cut_glb
from .mesh_segmentation import unpack,pack
from .fluidic import FluidRecipe,channel_glb

class GasketSpec(Strict):
    # Centreline rectangle in cartridge frame, centred about its XY origin.
    centerline_mm:tuple[float,float]=(108,72)
    groove_width_mm:float=Field(default=4,ge=1,le=20)
    lower_depth_mm:float=Field(default=1.8,ge=.5,le=10)
    upper_depth_mm:float=Field(default=.2,ge=.1,le=10)
    free_width_mm:float=Field(default=2.5,ge=.5,le=20)
    free_height_mm:float=Field(default=2.5,ge=.5,le=20)
    land_mm:float=Field(default=2,ge=1,le=20)
    @model_validator(mode='after')
    def dimensions(self):
        x,y=self.centerline_mm;w=self.groove_width_mm;h=self.lower_depth_mm+self.upper_depth_mm
        if min(x,y)<=w+2*self.land_mm or max(x,y)>500:raise ValueError('Dimensioni anello incompatibili')
        squeeze=1-h/self.free_height_mm;fill=self.free_width_mm*self.free_height_mm/(w*h)
        if not .05-1e-9<=squeeze<=.35+1e-9:raise ValueError('Compressione nominale fuori intervallo geometrico 5–35%')
        if fill>.90+1e-9 or self.free_width_mm>=w:raise ValueError('Volume nominale guarnizione eccessivo nella gola')
        return self

class SealRequest(Strict):
    mounting:MountingRequest
    gasket:GasketSpec=Field(default_factory=GasketSpec)
    hydraulic:FluidRecipe|None=None
    closure_seats:list[ClosureSeat]=Field(default_factory=list,max_length=12)
    @model_validator(mode="after")
    def closure_count(self):
        if len(self.closure_seats)==1:raise ValueError("Richieste almeno due sedi di chiusura")
        return self


def _req(r):return SealRequest.model_validate(r.model_dump() if isinstance(r,SealRequest) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def _ring(x,y,w,h,z):
    outer=cq.Workplane('XY').rect(x+w,y+w).extrude(h).val();inner=cq.Workplane('XY').rect(x-w,y-w).extrude(h+2).val().translate((0,0,-1));s=outer.cut(inner).clean().translate((0,0,z))
    if not s.isValid() or len(s.Solids())!=1:raise ValueError('Anello CAD non valido')
    return s

def _tri(data,scale):return np.concatenate([a['POSITION'][f] for a,f,_ in load(data)[3]]).astype(float)*scale

def prepare_seal(data,scale,request):
    r=_req(request);g=r.gasket;base,_,_,kit,m,entries,shapes=_prepare(data,scale,r.mounting)
    rot=np.asarray(m['rotation']);t=np.asarray(m['translation_mm']);z=m['split_mm'];x,y=g.centerline_mm;w=g.groove_width_mm;h=g.lower_depth_mm+g.upper_depth_mm
    # The entire rectangular pocket must be inside the gland with a continuous land.
    if np.any(np.asarray(m['pocket_mm'][:2])+2*g.land_mm>=np.asarray([x-w,y-w])):raise ValueError('Gola troppo vicina al vano cartuccia')
    # Optional independent sealed network. It must remain wholly in the lower half.
    hydraulic=None
    if r.hydraulic:
        f=r.hydraulic
        if max(n.point_mm[2] for n in f.nodes)+f.inner_diameter_mm/2+max(f.wall_mm,f.separation_mm)>=z:raise ValueError('Canale idraulico troppo vicino al piano di apertura')
        base,hydraulic=channel_glb(base,scale,f)
    # Test four strip envelopes in the cartridge-local frame. Each expanded
    # box must avoid every triangle, including any previous cavity or channel.
    tri=(_tri(base,scale)-t)@rot;lo,hi=tri.min(1),tri.max(1);zz=z-t[2];tol=max(1e-5,float(np.max(np.abs(tri)))*2e-6);margin=g.land_mm+tol
    strips=[(-x/2-w/2,-y/2-w/2,x/2+w/2,-y/2+w/2),(-x/2-w/2,y/2-w/2,x/2+w/2,y/2+w/2),(-x/2-w/2,-y/2+w/2,-x/2+w/2,y/2-w/2),(x/2-w/2,-y/2+w/2,x/2+w/2,y/2-w/2)]
    for a,b,c,d in strips:
        low=np.array([a,b,zz-g.lower_depth_mm]);high=np.array([c,d,zz+g.upper_depth_mm]);p=(low+high)/2
        if np.any(np.all((hi>=low-margin)&(lo<=high+margin),axis=1)) or abs(_winding(tri,p)-1)>1e-4:raise ValueError('Margine continuo della gola non verificabile')
    def placed(s):return s.rotate((0,0,0),(0,0,1),r.mounting.angle_deg).translate(tuple(t))
    groove=placed(_ring(x,y,w,h,zz-g.lower_depth_mm));v,f=groove.tessellate(.025,.12);mesh=trimesh.Trimesh(vertices=np.array([p.toTuple() for p in v])/scale,faces=f,process=True)
    if not mesh.is_volume or mesh.body_count!=1:raise ValueError('Gola non chiusa')
    doc,raw,mi,parts=load(base);before,_,_=_topology(parts);new=[({'POSITION':np.asarray(mesh.vertices,dtype='<f4'),'NORMAL':-np.asarray(mesh.vertex_normals,dtype='<f4')},mesh.faces[:,::-1],-1)]
    after,_,_=_topology(parts+new);_healthy(after,True);removed=(before['signed_volume_local3']-after['signed_volume_local3'])*scale**3
    if abs(removed-groove.Volume())>max(.1,groove.Volume()*1e-5):raise ValueError('Bilancio volume gola non valido')
    d,b=unpack(_encode(doc,raw,mi,new));d['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+d['meshes'][mi]['primitives'];token=snapshot(data,scale,r);d.setdefault('extras',{})['forma_seal']={'snapshot':token,'recipe':r.model_dump(mode='json')};derived=pack(d,b)
    closure_rows=[]
    if r.closure_seats:
        cavities=[]
        for i,s in enumerate(r.closure_seats):
            u,v=s.xy_mm;dia=s.diameter_mm+2*s.radial_clearance_mm;rad=dia/2
            if abs(u)<=x/2+w/2+rad+g.land_mm and abs(v)<=y/2+w/2+rad+g.land_mm:raise ValueError('Sede chiusura deve essere esterna alla gola con margine')
            center=rot@np.array([u,v,0.])+t;center[2]=z+(s.upper_depth_mm-s.lower_depth_mm)/2
            cavities.append(CavitySpec(id=f'seal-closure-{i+1}',name='Sede '+s.kind,kind='cylinder',center_mm=tuple(center),size_mm=(dia,dia,s.lower_depth_mm+s.upper_depth_mm),clearance_mm=0))
            closure_rows.append(dict(id=f'seal-closure-{i+1}',kind=s.kind,center_xy_mm=center[:2].tolist(),socket_diameter_mm=dia,lower_depth_mm=s.lower_depth_mm,upper_depth_mm=s.upper_depth_mm))
        derived,_=cavity_glb(derived,scale,CavityOptions(wall_mm=g.land_mm,partition_mm=g.land_mm,cavities=cavities))
    lid,body,split=cut_glb(derived,CutPlane(offset=z/scale));tb,tl=_tri(body,scale),_tri(lid,scale)
    for row in closure_rows:
        xx,yy=row['center_xy_mm'];rad=row['socket_diameter_mm']/2
        for tri,sign,depth in [(tb,-1,row['lower_depth_mm']),(tl,1,row['upper_depth_mm'])]:
            for point,expected in [((xx,yy,z+sign*depth/2),0),((xx,yy,z+sign*(depth+g.land_mm*.4)),1),((xx+rad+g.land_mm*.4,yy,z+sign*depth/2),1)]:
                if abs(_winding(tri,point)-expected)>1e-4:raise ValueError('Sonda sede di chiusura non valida')
    for part in (body,lid):
        mm=_mesh(part,scale)
        # A sealed hydraulic void creates an additional surface, not another material part.
        if not mm.is_volume:raise ValueError('Metà organica non valida')
    # Probe the four strips, on both halves, at groove and solid bottom/land.
    for a,b,c,d in strips:
        u,v=(a+c)/2,(b+d)/2
        for tri,sign,depth in [(tb,-1,g.lower_depth_mm),(tl,1,g.upper_depth_mm)]:
            for point,expected in [((u,v,zz+sign*depth/2),0),((u,v,zz+sign*(depth+g.land_mm*.4)),1)]:
                if abs(_winding(tri,rot@point+t)-expected)>1e-4:raise ValueError('Sonda gola non valida')
    free=_ring(x,y,g.free_width_mm,g.free_height_mm,zz-g.lower_depth_mm)
    compressed_width=g.free_width_mm*g.free_height_mm/h;installed=_ring(x,y,compressed_width,h,zz-g.lower_depth_mm)
    if abs(free.Volume()-installed.Volume())>1e-5:raise ValueError('Bilancio proxy guarnizione non valido')
    report=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),recipe=r.model_dump(mode='json'),mm_per_unit=scale,split_mm=z,mounting=m,split=split,hydraulic=hydraulic,gland_volume_mm3=groove.Volume(),removed_mm3=removed,free_volume_mm3=free.Volume(),nominal_squeeze_pct=100*(1-h/g.free_height_mm),nominal_fill_pct=100*free.Volume()/groove.Volume(),installed_proxy_width_mm=compressed_width,groove_verified=True,closure_seats=closure_rows,closure_geometry_verified=bool(closure_rows),texture_preserved=True,seal_verified=False,note='Gola rettangolare continua, compressione nominale e proxy incomprimibile. Nessuna certificazione di tenuta, pressione, materiale, carico o serraggio. Canale opzionale sigillato e separato dal vano, non collegato a porte esterne.')
    return derived,body,lid,kit,report,free,installed,entries,shapes

def study_seal(data,scale,r):return prepare_seal(data,scale,r)[4]
def closure_hardware(report):
    """Reference envelopes in mesh-local mm, never qualified magnets or fasteners."""
    z=report['split_mm'];out={}
    for row,s in zip(report.get('closure_seats',[]),report['recipe'].get('closure_seats',[])):
        x,y=row['center_xy_mm'];rad=s['diameter_mm']/2;ld=s['lower_depth_mm'];ud=s['upper_depth_mm'];ax=s['axial_clearance_mm'];name=row['id']
        if s['kind']=='pin':out[name+'-pin']=cq.Solid.makeCylinder(rad,ld+ud-2*ax,cq.Vector(x,y,z-ld+ax))
        else:
            out[name+'-magnet-lower']=cq.Solid.makeCylinder(rad,ld-ax,cq.Vector(x,y,z-ld))
            out[name+'-magnet-upper']=cq.Solid.makeCylinder(rad,ud-ax,cq.Vector(x,y,z+ax))
    return out

def _preview(body,scale,report,installed,entries,shapes):
    a=report['mounting'];es=[e for e in entries if e['id'] not in ('cartridge-lid','cartridge-panel')];ss=dict(shapes);b=installed.BoundingBox();es.append(dict(id='gasket-proxy',kind='cad',bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]));ss['gasket-proxy']=installed
    t=np.asarray(a['translation_mm']);angle=report['recipe']['mounting']['angle_deg']
    for name,obj in closure_hardware(report).items():
        if name.endswith('-upper'):continue
        sh=obj.translate(tuple(-t)).rotate((0,0,0),(0,0,1),-angle);b=sh.BoundingBox();es.append(dict(id=name,kind='cad',bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]));ss[name]=sh
    return _overlay(body,scale,{**a,'entries':es},ss)
def preview_seal(data,scale,r):
    _,body,_,_,report,_,installed,entries,shapes=prepare_seal(data,scale,r);return _preview(body,scale,report,installed,entries,shapes)
def export_seal(data,scale,r,token,confirmed=False):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    d,body,lid,kit,report,free,installed,entries,shapes=prepare_seal(data,scale,r);out=BytesIO();checks={}
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        z.writestr('sealed-gland.glb',d)
        for name,part in [('organic-body',body),('organic-lid',lid)]:
            m=_mesh(part,scale);raw=m.export(file_type='stl');back=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
            if not back.is_volume or abs(back.volume-m.volume)>max(.1,m.volume*1e-4):raise ValueError('STL non valido')
            z.writestr(name+'.stl',raw);z.writestr(name+'.glb',part);checks[name+'.stl']=float(back.volume)
        for name,shape in [('gasket-free',free),('gasket-installed-proxy',installed),('cartridge-body',kit.body),('cartridge-lid',kit.lid),('cartridge-panel',kit.panel)]:
            if shape is None:continue
            a=report['mounting'];shape=shape.rotate((0,0,0),(0,0,1),r.mounting.angle_deg).translate(tuple(a['translation_mm']))
            for ext in ('step','stl'):
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(shape,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':back=cq.importers.importStep(str(p)).val();ok=back.isValid() and len(back.Solids())==1;v=back.Volume();tol=1e-5
                else:back=trimesh.load(p,force='mesh');ok=back.is_volume and back.body_count==1;v=float(back.volume);tol=.01
                if not ok or abs(v-shape.Volume())>max(.1,shape.Volume()*tol):raise ValueError('Reimportazione non valida: '+name)
                z.write(p,('REFERENCE-gasket/' if name.startswith('gasket') else 'cartridge/')+p.name);checks[p.name]=v
        for name,shape in closure_hardware(report).items():
            p=Path(tmp)/(name+'.step');cq.exporters.export(shape,str(p));back=cq.importers.importStep(str(p)).val()
            if not back.isValid() or len(back.Solids())!=1 or abs(back.Volume()-shape.Volume())>max(.01,shape.Volume()*1e-5):raise ValueError('Reimportazione riferimento chiusura non valida')
            z.write(p,'REFERENCE-closure/'+p.name);checks[p.name]=back.Volume()
        z.writestr('REFERENCE-only.glb',_preview(body,scale,report,installed,entries,shapes));z.writestr('report.json',json.dumps({**report,'reimport_volumes_mm3':checks},indent=2,allow_nan=False));z.writestr('recipe.json',json.dumps(report['recipe'],indent=2));z.writestr('README.txt','Gola e cartuccia in mm locali. Guarnizioni CAD sono riferimenti nominali, non guarnizioni funzionali stampabili. Nessuna verifica di tenuta, pressione o serraggio. Canale idraulico opzionale sigillato; nessun collegamento esterno. Non stampare REFERENCE-only.')
    return out.getvalue()
