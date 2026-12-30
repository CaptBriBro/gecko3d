"""Two bottom ports on a machined planar face, with independent flanged fittings.
Preserves the remaining textured skin. No pressure, clamping or seal certification.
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
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from ..cad.organic_mounting import Strict
from .organic_seal import SealRequest,prepare_seal,_preview,_tri,closure_hardware
from .organic_enclosure import _mesh
from .fluidic_advanced import BendRecipe,build_bent_tube,_path
from .mesh_cavity import _winding
from .mesh_editing import load,_topology,_healthy,_encode,CutPlane,cut_glb,MAX_EDIT_FACES
from .mesh_segmentation import unpack,pack,MAX_VERTICES
from .organic_port_fastening import PortFastening,validate_flange,drilled_fitting,blind_bottom

class PortSpec(Strict):
    spacing_mm:float=Field(default=36,ge=10,le=200)
    center_xy_mm:tuple[float,float]=(0,0)
    bottom_z_mm:float=Field(default=-130,ge=-1000,le=1000)
    crown_z_mm:float=Field(default=-100,ge=-1000,le=1000)
    tail_mm:float=Field(default=8,ge=2,le=50)
    diameter_mm:float=Field(default=4,ge=2,le=30)
    bend_radius_mm:float=Field(default=6,ge=2,le=50)
    land_mm:float=Field(default=2,ge=.5,le=20)
    spigot_length_mm:float=Field(default=4,ge=1,le=25)
    radial_clearance_mm:float=Field(default=.25,ge=.1,le=2)
    bore_mm:float=Field(default=2,ge=.5,le=25)
    flange_diameter_mm:float=Field(default=16,ge=6,le=60)
    flange_thickness_mm:float=Field(default=4,ge=2,le=20)
    nozzle_length_mm:float=Field(default=8,ge=2,le=40)
    nozzle_diameter_mm:float=Field(default=6,ge=2,le=40)
    gland_width_mm:float=Field(default=2,ge=.8,le=8)
    gland_depth_mm:float=Field(default=1.2,ge=.5,le=5)
    gasket_height_mm:float=Field(default=1.5,ge=.6,le=8)
    gasket_width_mm:float=Field(default=1.4,ge=.5,le=8)
    @model_validator(mode='after')
    def dimensions(self):
        r=self.diameter_mm/2;sp=r-self.radial_clearance_mm;g=self.gland_width_mm
        if max(map(abs,self.center_xy_mm))>1000 or sp-self.bore_mm/2<.5 or self.nozzle_diameter_mm/2-self.bore_mm/2<.8:raise ValueError('Parete raccordo insufficiente')
        if self.flange_diameter_mm/2 < r+2+g or self.nozzle_diameter_mm>=self.flange_diameter_mm or self.spacing_mm<=self.flange_diameter_mm+2*self.land_mm:raise ValueError('Ingombro flange o gola incompatibile')
        if self.gasket_width_mm>=g or self.flange_thickness_mm-self.gland_depth_mm<1 or not .05-1e-8<=1-self.gland_depth_mm/self.gasket_height_mm<=.35+1e-8 or self.gasket_width_mm*self.gasket_height_mm/(g*self.gland_depth_mm)>.9+1e-8:raise ValueError('Compressione o riempimento gola incompatibile')
        if self.bend_radius_mm<=r+self.land_mm or self.crown_z_mm-self.bottom_z_mm<=self.bend_radius_mm+self.spigot_length_mm+self.land_mm or self.tail_mm<r+self.land_mm:raise ValueError('Terminali o raggio incompatibili')
        return self

class PortRequest(Strict):
    seal:SealRequest
    ports:PortSpec=Field(default_factory=PortSpec)
    fastening:PortFastening|None=None
    @model_validator(mode='after')
    def no_old_channel(self):
        if self.seal.hydraulic is not None:raise ValueError('Rimuovere il vecchio canale sigillato dalla ricetta: il condotto U lo sostituisce')
        if self.fastening is not None:validate_flange(self.ports,self.fastening)
        return self

def _req(r):return PortRequest.model_validate(r.model_dump() if isinstance(r,PortRequest) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _annulus(outer,inner,h,z):
    return cq.Workplane('XY').circle(outer).circle(inner).extrude(h).val().translate((0,0,z))

def fitting(p):
    """Top flange plane z=0; spigot +Z, nozzle -Z. Gasket proxy separate."""
    r=p.diameter_mm/2;sp=r-p.radial_clearance_mm;f=p.flange_diameter_mm/2;g0=r+1;g1=g0+p.gland_width_mm
    def cyl(rad,h,z):return cq.Solid.makeCylinder(rad,h,cq.Vector(0,0,z))
    sh=cyl(f,p.flange_thickness_mm,-p.flange_thickness_mm).fuse(cyl(sp,p.spigot_length_mm,0),cyl(p.nozzle_diameter_mm/2,p.nozzle_length_mm,-p.flange_thickness_mm-p.nozzle_length_mm)).clean()
    sh=sh.cut(cyl(p.bore_mm/2,p.spigot_length_mm+p.flange_thickness_mm+p.nozzle_length_mm+2,-p.flange_thickness_mm-p.nozzle_length_mm-1)).cut(_annulus(g1,g0,p.gland_depth_mm,-p.gland_depth_mm)).clean()
    mid=(g0+g1)/2;w=p.gasket_width_mm*p.gasket_height_mm/p.gland_depth_mm
    gasket=_annulus(mid+w/2,mid-w/2,p.gland_depth_mm,-p.gland_depth_mm)
    if not sh.isValid() or len(sh.Solids())!=1 or not gasket.isValid() or sh.intersect(gasket).Volume()>1e-6:raise ValueError('Raccordo o proxy non valido')
    probe=cyl(p.bore_mm*.4,p.spigot_length_mm+p.flange_thickness_mm+p.nozzle_length_mm+2,-p.flange_thickness_mm-p.nozzle_length_mm-1)
    if sh.intersect(probe).Volume()>1e-7:raise ValueError('Lume raccordo ostruito')
    return sh,gasket

def prepare_ports(data,scale,request):
    r=_req(request);p=r.ports
    d,body,lid,kit,s,free,installed,entries,shapes=prepare_seal(data,scale,r.seal)
    z=float(p.bottom_z_mm);cx,cy=p.center_xy_mm;xs=[cx-p.spacing_mm/2,cx+p.spacing_mm/2];rad=p.diameter_mm/2
    floor=s['mounting']['cavity']['cavities'][0]['bounds_mm'][0][2]
    if z+p.land_mm>=floor or z+p.land_mm>=s['split_mm']-r.seal.gasket.lower_depth_mm:raise ValueError('Piano fondo invade il vano o la gola')
    # Conservative source-volume check along a sampled exact tangent path, before cutting.
    route=BendRecipe(points_mm=[(xs[0],cy,z-p.tail_mm),(xs[0],cy,p.crown_z_mm),(xs[1],cy,p.crown_z_mm),(xs[1],cy,z-p.tail_mm)],inner_diameter_mm=p.diameter_mm,wall_mm=p.land_mm,bend_radius_mm=p.bend_radius_mm,separation_mm=p.land_mm)
    _,curve,_,_,sag=_path(route,.5);_,lumen,lr=build_bent_tube(route)
    tri=_tri(d,scale);low,high=tri.min(1),tri.max(1);margin=rad+p.land_mm+sag+max(1e-5,float(np.max(np.abs(tri)))*2e-6)
    for a,b in zip(curve,curve[1:]):
        lo=np.minimum(a,b)-margin;hi=np.maximum(a,b)+margin
        if np.any(np.all((high>=lo)&(low<=hi),axis=1)) or abs(_winding(tri,(a+b)/2)-1)>1e-4:raise ValueError('Margine condotto da superficie, gola o vano non verificabile')
    v,f=lumen.tessellate(.015,.10);m=trimesh.Trimesh(vertices=np.array([v0.toTuple() for v0 in v])/scale,faces=f,process=True)
    if not m.is_volume or m.body_count!=1 or abs(m.volume*scale**3-lumen.Volume())>max(.1,lumen.Volume()*.01):raise ValueError('Triangolazione lume non valida')
    doc,raw,mi,parts=load(body);before,_,_=_topology(parts);new=[({'POSITION':np.asarray(m.vertices,dtype='<f4'),'NORMAL':-np.asarray(m.vertex_normals,dtype='<f4')},m.faces[:,::-1],-1)]
    if sum(len(f) for _,f,_ in parts+new)>MAX_EDIT_FACES or sum(len(a['POSITION']) for a,_,_ in parts+new)>MAX_VERTICES:raise ValueError('Derivato oltre limite di lavorazione')
    after,_,_=_topology(parts+new);_healthy(after,True)
    if abs((before['signed_volume_local3']-after['signed_volume_local3'])*scale**3-m.volume*scale**3)>max(.1,m.volume*scale**3*1e-5):raise ValueError('Bilancio volume condotto non valido')
    dd,bb=unpack(_encode(doc,raw,mi,new));dd['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+dd['meshes'][mi]['primitives'];sealed=pack(dd,bb)
    trimmed,_,cut=cut_glb(sealed,CutPlane(offset=z/scale))
    mesh=_mesh(trimmed,scale);old=_mesh(body,scale)
    if cut['positive']['contours']!=3 or not mesh.is_volume or mesh.body_count!=1 or mesh.volume<old.volume*.65:raise ValueError('Taglio fondo non valido: richiesti due fori e un contorno, asportazione limitata')
    # Check actual machined face, aperture polygon and full annular flange footprint.
    tt=_tri(trimmed,scale);tol=max(1e-5,np.ptp(tt.reshape(-1,3),axis=0).max()*2e-6)
    caps=tt[np.all(np.abs(tt[:,:,2]-z)<tol,axis=1)];region=unary_union([Polygon(t[:,:2]) for t in caps]);sh,gasket=fitting(p);fittings={};port_rows=[]
    fasteners=None
    if r.fastening is not None:
        sh=drilled_fitting(sh,gasket,p,r.fastening)
    for i,x in enumerate(xs):
        center=Point(x,cy);outer=center.buffer(p.flange_diameter_mm/2+p.land_mm,quad_segs=64);inner=center.buffer(rad+.03,quad_segs=64)
        if not region.buffer(tol).covers(outer.difference(inner)) or region.intersects(center.buffer(rad-p.radial_clearance_mm,quad_segs=64)):raise ValueError('Superficie anulare o luce innesto non verificabile')
        # The spigot fits the inscribed polygon of the vertical circular tessellation.
        for zz in [z+.1,z+p.spigot_length_mm,z+p.spigot_length_mm+p.land_mm]:
            for angle in np.linspace(0,2*np.pi,16,endpoint=False):
                rho=rad-p.radial_clearance_mm
                if abs(_winding(tt,(x+rho*np.cos(angle),cy+rho*np.sin(angle),zz)))>1e-4:raise ValueError('Innesto non libero')
        fittings[f'port-{i+1}']=sh.translate((x,cy,z));fittings[f'gasket-{i+1}']=gasket.translate((x,cy,z));port_rows.append({'center_mm':[x,cy,z],'nominal_diameter_mm':p.diameter_mm,'bore_mm':p.bore_mm})
    for pt in curve:
        if pt[2]>z+tol and abs(_winding(tt,pt))>1e-4:raise ValueError('Asse condotto ostruito')
    if r.fastening is not None:
        f=r.fastening;centers=[(x,cy+dy) for x in xs for dy in (-f.pitch_radius_mm,f.pitch_radius_mm)]
        trimmed,rows,removed=blind_bottom(trimmed,scale,z,centers,f)
        mesh=_mesh(trimmed,scale)
        if not mesh.is_volume or mesh.body_count!=1:raise ValueError('Corpo forato non valido')
        fasteners=dict(geometry_verified=True,holes=rows,removed_mm3=removed,fastener_count=len(rows),nominal_engagement_mm=f.pilot_depth_mm,hardware_selection_verified=False)
    token=snapshot(data,scale,r);dd,bb=unpack(trimmed);dd.setdefault('extras',{})['forma_ports']={'snapshot':token,'recipe':r.model_dump(mode='json')};trimmed=pack(dd,bb)
    report=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),recipe=r.model_dump(mode='json'),mm_per_unit=scale,ports=port_rows,open_ports=True,flange_footprint_verified=True,centerline_probes_verified=True,seal_verified=False,retention_verified=False,fastening=fasteners,texture_preserved_on_unmodified_skin=True,seal=s,channel_cad_before_trim=lr,retained_centerline_mm=lr['centerline_mm']-2*p.tail_mm,retained_lumen_cad_mm3=lumen.Volume()-2*p.tail_mm*np.pi*rad**2,trimmed_material_mm3=float(mesh.volume),body_removed_mm3=float(old.volume-mesh.volume),nominal_gasket_squeeze_pct=100*(1-p.gland_depth_mm/p.gasket_height_mm),nominal_gasket_fill_pct=100*p.gasket_width_mm*p.gasket_height_mm/(p.gland_width_mm*p.gland_depth_mm),note='Due porte sul fondo planare e raccordi indipendenti. Guarnizioni proxy, nessun serraggio, filettatura, ritenzione, portata o tenuta certificati. Taglio del fondo permanente sul derivato; originale intatto. Non combinato con cerniera.')
    if fasteners is not None:report['note']='Flange forate e piloti ciechi allineati; predisposizione geometrica al serraggio, ferramenta e filettature non selezionate. Guarnizioni proxy, nessuna verifica di forza, pressione o tenuta. Originale intatto. Non combinato con cerniera.'
    return trimmed,lid,kit,report,free,installed,entries,shapes,fittings

def study_ports(data,scale,r):return prepare_ports(data,scale,r)[3]
def preview_ports(data,scale,r):
    b,_,_,q,_,installed,entries,shapes,fittings=prepare_ports(data,scale,r)
    return _preview_ports(b,scale,q,installed,entries,shapes,fittings)

def _preview_ports(b,scale,q,installed,entries,shapes,fittings):
    # Overlay expects cartridge-local references; inverse transform world fittings.
    m=q['seal']['mounting'];t=np.asarray(m['translation_mm']);angle=q['recipe']['seal']['mounting']['angle_deg'];es=list(entries);ss=dict(shapes)
    for name,obj in fittings.items():
        local=obj.translate(tuple(-t)).rotate((0,0,0),(0,0,1),-angle);bb=local.BoundingBox();es.append(dict(id=name,kind='cad',bounds=[bb.xmin,bb.ymin,bb.zmin,bb.xmax,bb.ymax,bb.zmax]));ss[name]=local
    return _preview(b,scale,q['seal'],installed,es,ss)

def export_ports(data,scale,r,token,confirmed=False):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    b,l,kit,q,free,installed,entries,shapes,fittings=prepare_ports(data,scale,r);out=BytesIO();checks={}
    t=q['seal']['mounting']['translation_mm'];angle=r.seal.mounting.angle_deg
    def place(s):return s.rotate((0,0,0),(0,0,1),angle).translate(tuple(t))
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        for name,part in [('organic-body',b),('organic-lid',l)]:
            mesh=_mesh(part,scale);stl=mesh.export(file_type='stl');back=trimesh.load(BytesIO(stl),file_type='stl',force='mesh')
            if not back.is_volume or abs(back.volume-mesh.volume)>max(.1,mesh.volume*1e-4):raise ValueError('STL non valido')
            z.writestr(name+'.stl',stl);z.writestr(name+'.glb',part);checks[name+'.stl']=float(back.volume)
        items={**fittings,**{n:place(s) for n,s in [('cartridge-body',kit.body),('cartridge-lid',kit.lid),('cartridge-panel',kit.panel),('gasket-perimeter-free',free),('gasket-perimeter-proxy',installed)] if s is not None}}
        for n,s in items.items():
            for ext in ('step','stl'):
                path=Path(tmp)/(n+'.'+ext);cq.exporters.export(s,str(path),tolerance=.025,angularTolerance=.12)
                if ext=='step':back=cq.importers.importStep(str(path)).val();ok=back.isValid() and len(back.Solids())==1;vol=back.Volume();tol=1e-5
                else:back=trimesh.load(path,force='mesh');ok=back.is_volume and back.body_count==1;vol=float(back.volume);tol=.01
                if not ok or abs(vol-s.Volume())>max(.1,s.Volume()*tol):raise ValueError('Reimportazione non valida: '+n)
                z.write(path,('REFERENCE-gasket/' if n.startswith('gasket') else 'parts/')+path.name);checks[path.name]=vol
        for name,shape in closure_hardware(q['seal']).items():
            path=Path(tmp)/(name+'.step');cq.exporters.export(shape,str(path));back=cq.importers.importStep(str(path)).val()
            if not back.isValid() or len(back.Solids())!=1 or abs(back.Volume()-shape.Volume())>max(.01,shape.Volume()*1e-5):raise ValueError('Reimportazione riferimento chiusura non valida')
            z.write(path,'REFERENCE-closure/'+path.name);checks[path.name]=back.Volume()
        z.writestr('REFERENCE-only.glb',_preview_ports(b,scale,q,installed,entries,shapes,fittings));z.writestr('recipe.json',r.model_dump_json(indent=2));z.writestr('report.json',json.dumps({**q,'reimport_volumes_mm3':checks},indent=2,allow_nan=False));z.writestr('README.txt',('Due porte nominali, flange avvitabili con fori pilota (viti non incluse). ' if r.fastening else 'Due porte nominali, raccordi non trattenuti. ')+'Guarnizioni proxy NON stampabili come tenute. Nessun uso in pressione o vicino a elettronica alimentata senza collaudi indipendenti. REFERENCE-only non stampare. Coordinate locali mm.')
    return out.getvalue()
