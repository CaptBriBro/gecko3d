"""Paired blind closure sockets on a mounting split; no texture reconstruction.
Alignment pins and nominal magnet envelopes are separate, not certified hardware.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
from typing import Literal
import numpy as np
import cadquery as cq
from pydantic import Field,model_validator
from ..cad.organic_mounting import Strict
from .organic_mounting import MountingRequest,_prepare
from .organic_enclosure import _mesh,_overlay
from .mesh_cavity import CavitySpec,CavityOptions,cavity_glb,_winding
from .mesh_editing import load,CutPlane,cut_glb
from .mesh_segmentation import unpack,pack

class ClosureSeat(Strict):
    xy_mm:tuple[float,float]
    kind:Literal['pin','magnet']='pin'
    diameter_mm:float=Field(default=6,ge=2,le=30)
    lower_depth_mm:float=Field(default=5,ge=1,le=30)
    upper_depth_mm:float=Field(default=5,ge=1,le=30)
    radial_clearance_mm:float=Field(default=.25,ge=.1,le=2)
    axial_clearance_mm:float=Field(default=.3,ge=.1,le=2)
    @model_validator(mode='after')
    def dimensions(self):
        if max(map(abs,self.xy_mm))>500 or self.axial_clearance_mm>=min(self.lower_depth_mm,self.upper_depth_mm)/2:raise ValueError('Quote sede incompatibili')
        return self

class ClosureRequest(Strict):
    mounting:MountingRequest
    seats:list[ClosureSeat]=Field(min_length=2,max_length=12)
    land_mm:float=Field(default=2,ge=1,le=20)


def _req(r):return ClosureRequest.model_validate(r.model_dump() if isinstance(r,ClosureRequest) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _tri(data,scale):return np.concatenate([a['POSITION'][f] for a,f,_ in load(data)[3]]).astype(float)*scale

def prepare_closure(data,scale,request):
    r=_req(request);base,_,_,kit,report,entries,shapes=_prepare(data,scale,r.mounting)
    rot=np.asarray(report['rotation']);t=np.asarray(report['translation_mm']);z=report['split_mm'];cavities=[];hardware={};rows=[]
    for i,s in enumerate(r.seats):
        x,y=s.xy_mm;center=rot@np.array([x,y,0.])+t;center[2]=z+(s.upper_depth_mm-s.lower_depth_mm)/2
        dia=s.diameter_mm+2*s.radial_clearance_mm
        cavities.append(CavitySpec(id=f'closure-{i+1}',name='Sede '+s.kind,kind='cylinder',center_mm=tuple(center),size_mm=(dia,dia,s.lower_depth_mm+s.upper_depth_mm),clearance_mm=0))
        rows.append(dict(id=f'closure-{i+1}',kind=s.kind,center_xy_mm=center[:2].tolist(),socket_diameter_mm=dia,lower_depth_mm=s.lower_depth_mm,upper_depth_mm=s.upper_depth_mm))
        if s.kind=='pin':
            hardware[f'pin-{i+1}']=cq.Solid.makeCylinder(s.diameter_mm/2,s.lower_depth_mm+s.upper_depth_mm-2*s.axial_clearance_mm,cq.Vector(*center[:2],z-s.lower_depth_mm+s.axial_clearance_mm))
        else:
            # Nominal disks recessed at the mating face. Not printable magnets.
            for side,start,h in [('lower',z-s.lower_depth_mm,s.lower_depth_mm-s.axial_clearance_mm),('upper',z+s.axial_clearance_mm,s.upper_depth_mm-s.axial_clearance_mm)]:
                hardware[f'magnet-{i+1}-{side}']=cq.Solid.makeCylinder(s.diameter_mm/2,h,cq.Vector(*center[:2],start))
    # Conservative AABB separation includes the original skin and cartridge pocket.
    derived,cr=cavity_glb(base,scale,CavityOptions(wall_mm=r.land_mm,partition_mm=r.land_mm,cavities=cavities))
    lid,body,split=cut_glb(derived,CutPlane(offset=z/scale));tb,tl=_tri(body,scale),_tri(lid,scale)
    for side in (body,lid):
        m=_mesh(side,scale)
        if not m.is_volume or m.body_count!=1:raise ValueError('Metà organica non connessa')
    # Point winding checks verify the mouths, blind bottoms and radial land
    # independently on each exported half, not only on the unsplit cavity.
    for s,row in zip(r.seats,rows):
        x,y=row['center_xy_mm'];rad=row['socket_diameter_mm']/2
        for tri,sign,depth in [(tb,-1,s.lower_depth_mm),(tl,1,s.upper_depth_mm)]:
            for p,w in [((x,y,z+sign*min(.2,depth/4)),0),((x,y,z+sign*depth*.8),0),((x,y,z+sign*(depth+r.land_mm*.4)),1)]+[((x+radial[0]*(rad+r.land_mm*.4),y+radial[1]*(rad+r.land_mm*.4),z+sign*depth/2),1) for radial in [(1,0),(-1,0),(0,1),(0,-1)]]:
                if abs(_winding(tri,p)-w)>1e-4:raise ValueError('Sonda sede cieca non valida')
    token=snapshot(data,scale,r);result=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),recipe=r.model_dump(mode='json'),mm_per_unit=scale,split_mm=z,seats=rows,socket_geometry_verified=True,retention_verified=False,texture_preserved=True,mounting=report,cavity=cr,split=split,note='Sedi cieche contrapposte su piano di apertura; perni di centraggio liberi o ingombri di magneti recessi. Nessuna verifica di forza, adesivo, polarità, interferenza magnetica con elettronica o ritenzione assiale. Originale texturizzato immutato.')
    d,b=unpack(derived);d.setdefault('extras',{})['forma_closure']={'snapshot':token,'recipe':r.model_dump(mode='json')};derived=pack(d,b)
    return derived,body,lid,kit,result,hardware,entries,shapes

def study_closure(data,scale,r):return prepare_closure(data,scale,r)[4]
def _approved(data,scale,r,token,confirmed):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    return prepare_closure(data,scale,r)
def apply_closure(data,scale,r,token,confirmed=False):
    d,_,_,_,report,*_=_approved(data,scale,r,token,confirmed);return d,report

def _preview(body,scale,report,hardware,entries,shapes):
    # Transform hardware from mesh-local mm back into cartridge frame for overlay.
    a=report['mounting'];rot=np.asarray(a['rotation']);t=np.asarray(a['translation_mm']);angle=a['recipe']['angle_deg'];es=[e for e in entries if e['id'] not in ('cartridge-lid','cartridge-panel')];ss=dict(shapes)
    for name,obj in hardware.items():
        if name.endswith('-upper'):continue
        sh=obj.translate(tuple(-t)).rotate((0,0,0),(0,0,1),-angle);b=sh.BoundingBox();es.append(dict(id=name,kind='cad',bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]));ss[name]=sh
    return _overlay(body,scale,{**a,'entries':es},ss)
def preview_closure(data,scale,r):
    _,body,_,_,report,hardware,entries,shapes=prepare_closure(data,scale,r);return _preview(body,scale,report,hardware,entries,shapes)

def export_closure(data,scale,r,token,confirmed=False):
    import trimesh
    d,body,lid,kit,report,hardware,entries,shapes=_approved(data,scale,r,token,confirmed);out=BytesIO();checks={}
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        z.writestr('closed-sockets.glb',d)
        for name,part in [('organic-body',body),('organic-lid',lid)]:
            m=_mesh(part,scale);raw=m.export(file_type='stl');back=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
            if not back.is_volume or back.body_count!=1 or abs(back.volume-m.volume)>max(.1,m.volume*1e-4):raise ValueError('STL non valido: '+name)
            z.writestr(name+'.stl',raw);z.writestr(name+'.glb',part);checks[name+'.stl']=float(back.volume)
        for name,shape in hardware.items():
            for ext in (('step',) if name.startswith('magnet') else ('step','stl')):
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(shape,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    back=cq.importers.importStep(str(p)).val();ok=back.isValid() and len(back.Solids())==1;v=back.Volume();tol=1e-5
                else:
                    back=trimesh.load(p,force='mesh');ok=back.is_volume and back.body_count==1;v=float(back.volume);tol=.01
                if not ok or abs(v-shape.Volume())>max(.1,shape.Volume()*tol):raise ValueError('Reimportazione non valida: '+name)
                z.write(p,'hardware-reference/'+p.name);checks[p.name]=v
        z.writestr('REFERENCE-only.glb',_preview(body,scale,report,hardware,entries,shapes));z.writestr('report.json',json.dumps({**report,'reimport_volumes_mm3':checks},indent=2,allow_nan=False));z.writestr('recipe.json',json.dumps(report['recipe'],indent=2));z.writestr('README.txt','Due metà organiche in mm locali. Hardware-reference: ingombri nominali di perni e magneti, non magneti stampabili. Cartuccia invariata: esportare separatamente con dev.8.1. REFERENCE-only non stampabile. Ritenzione, polarità, forza, tenuta e resistenza non certificate.')
    return out.getvalue()
