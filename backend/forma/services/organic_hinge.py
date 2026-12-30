"""Anchored external hinge on a deliberately machined +X planar flank.
Exact cap retriangulation, polygonal blind pilots, separate B-rep adapters.
No global mesh intersection or physical fastener certification.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
from pydantic import Field,model_validator
from shapely.geometry import Polygon,box
from shapely.ops import unary_union
from ..cad.organic_mounting import Strict
from ..cad.physical_joints import HingeSpec,hinge,checked
from .organic_mounting import MountingRequest,_prepare
from .organic_seal import GasketSpec,SealRequest,prepare_seal
from .organic_ports import PortSpec,PortRequest,prepare_ports,PortFastening
from .organic_enclosure import _mesh,_overlay
from .mesh_cavity import _winding
from .mesh_editing import load,_topology,_healthy,_loops,_cap,_encode,CutPlane,cut_glb
from .mesh_segmentation import unpack,pack

class ClosureBridgeSpec(Strict):
    y_mm:float=Field(ge=-500,le=500)
    half_spacing_mm:float=Field(default=10,ge=4,le=50)
    width_mm:float=Field(default=8,ge=4,le=30)
    thickness_mm:float=Field(default=3,ge=1,le=15)
    clearance_mm:float=Field(default=3.4,ge=1,le=15)
    pilot_mm:float=Field(default=2.6,ge=.8,le=12)
    pilot_depth_mm:float=Field(default=5,ge=1,le=30)
    @model_validator(mode='after')
    def dimensions_valid(self):
        if self.pilot_mm>=self.clearance_mm or self.width_mm<self.clearance_mm+2 or self.half_spacing_mm<=self.width_mm/2:raise ValueError('Quote ponte incompatibili')
        return self

class AnchoredHingeRequest(Strict):
    mounting:MountingRequest
    face_x_mm:float=Field(ge=-500,le=500)
    hinge_y_mm:float=Field(default=0,ge=-500,le=500)
    dimensions:HingeSpec=Field(default_factory=HingeSpec)
    pilot_mm:float=Field(default=2.4,ge=.8,le=12)
    pilot_depth_mm:float=Field(default=5,ge=1,le=30)
    pad_width_mm:float=Field(default=7,ge=4,le=30)
    land_mm:float=Field(default=2,ge=1,le=15)
    barrel_gap_mm:float=Field(default=1,ge=.5,le=10)
    opening_deg:float=Field(default=90,ge=0,le=90)
    bridge:ClosureBridgeSpec|None=None
    gasket:GasketSpec|None=None
    ports:PortSpec|None=None
    port_fastening:PortFastening|None=None
    @model_validator(mode='after')
    def dimensions_valid(self):
        if self.ports is not None and self.gasket is None:raise ValueError('Le porte combinate richiedono la guarnizione perimetrale')
        if self.port_fastening is not None and self.ports is None:raise ValueError('Fissaggi raccordi senza porte')
        if self.ports is not None:PortRequest(seal=SealRequest(mounting=self.mounting,gasket=self.gasket),ports=self.ports,fastening=self.port_fastening)
        s=self.dimensions
        if self.pilot_mm>=s.mounting_diameter or self.pad_width_mm<s.mounting_diameter+2 or self.pad_width_mm>min(s.leaf_length,s.central_length)-.2:raise ValueError('Quote adattatore o pilota incompatibili')
        return self

def _req(r):return AnchoredHingeRequest.model_validate(r.model_dump() if isinstance(r,AnchoredHingeRequest) else r)
def snapshot(data,scale,r):return sha256(json.dumps([sha256(data).hexdigest(),float(scale),r.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def _blind_on_x(data,scale,x,y,z,diameter,depth,land,pad):
    """Rebuild only existing +X planar patch; retain all other triangles/UV."""
    doc,raw,mi,parts=load(data);before,points,_=_topology(parts);_healthy(before,True)
    xp=float(np.float32(x/scale));tol=max(1e-8,np.ptp(points,axis=0).max()*2e-6)
    kept=[];patch=[]
    for a,f,m in parts:
        tri=a['POSITION'][f];on=np.all(np.abs(tri[:,:,0]-xp)<=tol,axis=1)
        if on.any():
            selected=tri[on].astype(float);norm=np.cross(selected[:,1]-selected[:,0],selected[:,2]-selected[:,0]);
            if np.any(norm[:,0]<=0) or np.any(selected[:,:,0]!=xp):raise ValueError('Superficie piana +X non esatta')
            patch.extend(Polygon(t[:,1:]*scale) for t in selected)
        if (~on).any():kept.append((a,f[~on],m))
    if not patch or not kept:raise ValueError('Piano di appoggio assente')
    region=unary_union(patch)
    # Full square footprint + land must fit the actual planar material region.
    half=pad/2+land
    if not region.contains(box(y-half,z-half,y+half,z+half)):raise ValueError('Piastra fuori dalla superficie piana utile')
    rad=diameter/2;lo=np.array([xp*scale-depth-land,y-rad-land,z-rad-land]);hi=np.array([xp*scale+land,y+rad+land,z+rad+land])
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in kept]).astype(float)*scale
    if np.any(np.all((tri.max(1)>=lo)&(tri.min(1)<=hi),axis=1)):raise ValueError('Margine pilota da cavità o superficie non verificabile')
    if abs(_winding(np.concatenate([a['POSITION'][f] for a,f,_ in parts])*scale,(xp*scale-depth/2,y,z))-1)>1e-4:raise ValueError('Pilota non nel materiale')
    topo,pts,edges=_topology(kept);_healthy(topo);loops=_loops(pts,edges)
    # clockwise in YZ, so this is a hole in the +X cap.
    angle=-np.arange(64)*2*np.pi/64
    top=np.column_stack([np.full(64,xp), (y+rad*np.cos(angle))/scale,(z+rad*np.sin(angle))/scale]).astype('<f4');bottom=top.copy();bottom[:,0]=np.float32(xp-depth/scale)
    cap=_cap(loops+[top.astype(float)],np.array([1.,0,0]),tol)
    ts=[]
    for i in range(len(top)):
        j=(i+1)%len(top);ts.extend([[top[j],top[i],bottom[i]],[top[j],bottom[i],bottom[j]]])
    center=np.array([bottom[0,0],y/scale,z/scale],dtype='<f4')
    for i in range(len(bottom)):ts.append([center,bottom[(i+1)%len(bottom)],bottom[i]])
    t=np.asarray(ts,dtype='<f4');n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);n/=np.linalg.norm(n,axis=1)[:,None]
    bore=({'POSITION':t.reshape(-1,3),'NORMAL':np.repeat(n,3,axis=0)},np.arange(t.size//3).reshape(-1,3),-1)
    final=kept+[cap,bore];after,_,_=_topology(final);_healthy(after,True)
    removed=(before['signed_volume_local3']-after['signed_volume_local3'])*scale**3;expected=64/2*rad**2*np.sin(2*np.pi/64)*depth
    if abs(removed-expected)>max(.02,expected*.001):raise ValueError('Bilancio volume pilota incompatibile')
    return _encode(doc,raw,mi,final),float(removed)

def _overlap(a,b):
    # Broad-phase rejection before expensive CAD boolean intersections.
    aa,bb=a.BoundingBox(),b.BoundingBox()
    if any(min(getattr(aa,k+'max'),getattr(bb,k+'max'))<=max(getattr(aa,k+'min'),getattr(bb,k+'min')) for k in ('x','y','z')):return False
    return a.intersect(b).Volume()>1e-5

def _prepare_hinge(data,scale,request):
    r=_req(request)
    if not np.isfinite(scale) or not 1e-6<=scale<=1e6:raise ValueError('Scala non valida')
    # Start on unmodified single-skin source; trim +X flank before constructing cartridge.
    src=_mesh(data,scale)
    if src.body_count!=1:raise ValueError('Usare sorgente piena prima delle cavità')
    x=float(np.float32(r.face_x_mm/scale))*scale
    _,flat,_=cut_glb(data,CutPlane(normal=(1,0,0),offset=x/scale));m=_mesh(flat,scale)
    if not m.is_volume or m.body_count!=1 or m.volume<src.volume*.65:raise ValueError('Taglio fianco eccessivo o disconnesso')
    seal_report=None;ports_report=None;extra={};gasket_refs={}
    if r.gasket is None:
        _,body,lid,kit,report,entries,shapes=_prepare(flat,scale,r.mounting)
    else:
        seal=SealRequest(mounting=r.mounting,gasket=r.gasket)
        if r.ports is None:
            _,body,lid,kit,seal_report,free,installed,entries,shapes=prepare_seal(flat,scale,seal)
        else:
            body,lid,kit,ports_report,free,installed,entries,shapes,fittings=prepare_ports(flat,scale,PortRequest(seal=seal,ports=r.ports,fastening=r.port_fastening))
            seal_report=ports_report['seal'];extra={(n if not n.startswith('gasket') else 'gasket-port-'+n.removeprefix('gasket-')):sh for n,sh in fittings.items()}
        report=seal_report['mounting'];t=report['translation_mm']
        def place(s):return s.rotate((0,0,0),(0,0,1),r.mounting.angle_deg).translate(tuple(t))
        gasket_refs={'gasket-perimeter-free':place(free),'gasket-perimeter-proxy':place(installed)}
        if any(sh.BoundingBox().zmax>=report['split_mm']-1e-6 for sh in extra.values()):raise ValueError('Raccordi troppo vicini al piano di apertura')
    z=report['split_mm'];s=r.dimensions;b=s.pin_diameter/2+s.radial_clearance+s.wall;stand=b+r.barrel_gap_mm
    origin=(x+stand,r.hinge_y_mm,z);frame=cq.Plane(origin=origin,xDir=(0,0,1),normal=(0,1,0)).location
    local=hinge(s);positions={'fixed':-(b+s.radial_clearance+s.leaf_length/2),'moving':b+s.leaf_length/2};holes=[]
    for name,q in positions.items():
        h=r.pad_width_mm/2
        adapter=cq.Solid.makeBox(2*h,stand-s.leaf_thickness/2,2*h,cq.Vector(q-h,-stand,-h));drill=cq.Solid.makeCylinder(s.mounting_diameter/2,stand+.2,cq.Vector(q,-stand-.1,0),cq.Vector(0,1,0));adapter=checked(adapter.cut(drill).clean());local['adapter-'+name]=adapter
        if name=='fixed':body,removed=_blind_on_x(body,scale,x,r.hinge_y_mm,z+q,r.pilot_mm,r.pilot_depth_mm,r.land_mm,r.pad_width_mm)
        else:lid,removed=_blind_on_x(lid,scale,x,r.hinge_y_mm,z+q,r.pilot_mm,r.pilot_depth_mm,r.land_mm,r.pad_width_mm)
        holes.append(dict(side=name,center_mm=[x,r.hinge_y_mm,z+q],pilot_mm=r.pilot_mm,depth_mm=r.pilot_depth_mm,removed_mm3=removed))
    # CAD checks include adapters. Sample only positive opening; shell halves lie
    # in x<=face and on opposite sides of the split; lid stays above split for 0..90°.
    samples=[]
    for angle in np.linspace(0,r.opening_deg,max(1,int(np.ceil(r.opening_deg/15)))+1):
        posed={n:(v.rotate((0,0,0),(0,0,1),float(angle)) if n in ('moving','adapter-moving') else v) for n,v in local.items()}
        names=list(posed)
        for i,a in enumerate(names):
            for bname in names[i+1:]:
                if _overlap(posed[a],posed[bname]):raise ValueError('Interferenza CAD cerniera/adattatori nella posa '+str(angle))
        # Check separation using conservative half-space bounds at each pose.
        # In hinge coordinates the shell lies y<=-stand, split x=0.
        for n,sh in posed.items():
            bnd=sh.BoundingBox()
            if bnd.ymin < -stand-1e-6 and bnd.xmin < -1e-6:
                raise ValueError('Possibile interferenza hardware con corpo organico')
            back=sh.rotate((0,0,0),(0,0,1),-float(angle)).BoundingBox()
            if back.ymin < -stand-1e-6 and back.xmax > 1e-6:
                raise ValueError('Possibile interferenza hardware con coperchio organico')
        for n,sh in posed.items():
            placed=sh.moved(frame)
            if any(_overlap(placed,v) for v in extra.values()):raise ValueError('Interferenza cerniera/raccordi nella posa '+str(angle))
        samples.append(float(angle))
    world={n:shape.moved(frame) for n,shape in local.items()}
    bridge_report=None
    if r.bridge is not None:
        g=r.bridge;h=g.width_mm/2
        if abs(g.y_mm-r.hinge_y_mm)<s.central_length/2+s.knuckle_length+s.axial_clearance+s.wall+h+r.land_mm:
            raise ValueError('Ponte troppo vicino alla cerniera')
        plate=cq.Solid.makeBox(g.thickness_mm,g.width_mm,2*g.half_spacing_mm+g.width_mm,cq.Vector(x,g.y_mm-h,z-g.half_spacing_mm-h))
        pilot_rows=[]
        for name,sign in [('lower',-1),('upper',1)]:
            zz=z+sign*g.half_spacing_mm
            drill=cq.Solid.makeCylinder(g.clearance_mm/2,g.thickness_mm+.2,cq.Vector(x-.1,g.y_mm,zz),cq.Vector(1,0,0));plate=plate.cut(drill)
            if sign<0:body,removed=_blind_on_x(body,scale,x,g.y_mm,zz,g.pilot_mm,g.pilot_depth_mm,r.land_mm,g.width_mm)
            else:lid,removed=_blind_on_x(lid,scale,x,g.y_mm,zz,g.pilot_mm,g.pilot_depth_mm,r.land_mm,g.width_mm)
            pilot_rows.append(dict(side=name,center_mm=[x,g.y_mm,zz],pilot_mm=g.pilot_mm,depth_mm=g.pilot_depth_mm,removed_mm3=removed))
        plate=checked(plate.clean())
        if any(_overlap(plate,s) for s in world.values()):raise ValueError('Ponte interferisce con cerniera')
        # Probe both nominal through-holes, not thread/fastener retention.
        for hrow in pilot_rows:
            _,yy,zz=hrow['center_mm'];probe=cq.Solid.makeCylinder(g.clearance_mm*.4,g.thickness_mm+.2,cq.Vector(x-.1,yy,zz),cq.Vector(1,0,0))
            if plate.intersect(probe).Volume()>1e-7:raise ValueError('Foro ponte ostruito')
        world['closure-bridge']=plate
        bridge_report=dict(pilot_holes=pilot_rows,plate_volume_mm3=plate.Volume(),through_holes_verified=True,remove_before_opening=True,retention_verified=False,note='Ponte removibile con due viti nominali, da smontare prima della rotazione; nessuna verifica di ritenzione reale.')
    # Fixed port hardware and nominal installed gasket are checked in the
    # closed pose against hinge/bridge; the free gasket is not an assembled solid.
    if any(_overlap(v,sh) for v in world.values() for sh in extra.values()):raise ValueError('Interferenza ferramenta e raccordi')
    if gasket_refs:
        proxy=gasket_refs['gasket-perimeter-proxy']
        if any(_overlap(proxy,sh) for sh in [*world.values(),*extra.values()]):raise ValueError('Interferenza ferramenta e guarnizione perimetrale')
    # The blind-hole operation tests against every non-cap triangle of the
    # prepared halves, so the existing groove and channel are protected.
    if seal_report is not None:
        # Re-probe the four groove strips after drilling, on both shell halves.
        from .organic_seal import _tri
        rot=np.asarray(report['rotation']);t=np.asarray(report['translation_mm']);zz=z-t[2]
        gx,gy=r.gasket.centerline_mm;tb,tl=_tri(body,scale),_tri(lid,scale)
        for u,v in [(gx/2,0),(-gx/2,0),(0,gy/2),(0,-gy/2)]:
            for tri,sign,depth in [(tb,-1,r.gasket.lower_depth_mm),(tl,1,r.gasket.upper_depth_mm)]:
                for dz,expected in [(depth/2,0),(depth+r.gasket.land_mm*.4,1)]:
                    if abs(_winding(tri,rot@np.array([u,v,zz+sign*dz])+t)-expected)>1e-4:raise ValueError('Gola non integra dopo i piloti')
        if ports_report is not None:
            from .fluidic_advanced import BendRecipe,_path
            p=r.ports;cx,cy=p.center_xy_mm;a,b=cx-p.spacing_mm/2,cx+p.spacing_mm/2
            route=BendRecipe(points_mm=[(a,cy,p.bottom_z_mm-p.tail_mm),(a,cy,p.crown_z_mm),(b,cy,p.crown_z_mm),(b,cy,p.bottom_z_mm-p.tail_mm)],inner_diameter_mm=p.diameter_mm,wall_mm=p.land_mm,bend_radius_mm=p.bend_radius_mm,separation_mm=p.land_mm)
            _,curve,_,_,_=_path(route,.5)
            if any(abs(_winding(tb,pt))>1e-4 for pt in curve if pt[2]>p.bottom_z_mm+1e-3):raise ValueError('Lume ostruito dopo i piloti')
    world.update(extra);world.update(gasket_refs)
    for p in (body,lid):
        mesh=_mesh(p,scale)
        if not mesh.is_volume or mesh.body_count!=1:raise ValueError('Metà non valida dopo foratura')
    token=snapshot(data,scale,r);result=dict(snapshot=token,source_sha256=sha256(data).hexdigest(),recipe=r.model_dump(mode='json'),mm_per_unit=scale,face_x_mm=x,split_mm=z,hinge_axis_mm=list(origin),axis_direction=[0,1,0],pilot_holes=holes,bridge=bridge_report,sampled_angles_deg=samples,cad_clear_at_samples=True,hardware_shell_halfspace_clear_at_samples=True,nominal_shell_half_separation=True,trim_removed_mm3=float(src.volume-m.volume),mounting=report,texture_preserved_on_unmachined_faces=True,physical_attachment_verified=False,note='Fianco piano +X lavorato; UV sulle facce non lavorate conservate, piano e piloti neutri. Due adattatori separati e fori pilota ciechi allineati; eventuale ponte rimosso durante le pose campionate; viti reali, ritenzione perno, collisioni continue complete, carichi e tenuta non certificati.')
    if seal_report is not None:
        result.update(seal=seal_report,ports=ports_report,closed_gasket_hardware_clear=True,groove_probes_after_drilling=True,port_hardware_clear_at_samples=bool(extra),port_centerline_after_drilling=bool(extra),gasket_motion_verified=False)
        result['note']+=' Gola e raccordi opzionali verificati geometricamente prima dei piloti. Proxy guarnizione in posizione chiusa, non incluso nella cinematica; deformazione, attrito, compressione reale e tenuta non verificati.'
    return body,lid,world,result,entries,shapes

def prepare_hinge(data,scale,r):return _prepare_hinge(data,scale,r)[:4]

def _reference(body,scale,world,report,entries,shapes):
    m=report['mounting'];t=np.asarray(m['translation_mm']);angle=m['recipe']['angle_deg'];es=[e for e in entries if e['id'] not in ('cartridge-lid','cartridge-panel')];ss=dict(shapes)
    for name,obj in world.items():
        if name=='gasket-perimeter-free':continue
        sh=obj.translate(tuple(-t)).rotate((0,0,0),(0,0,1),-angle);b=sh.BoundingBox();key='hinge-'+name;es.append(dict(id=key,kind='cad',bounds=[b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]));ss[key]=sh
    return _overlay(body,scale,{**m,'entries':es},ss)

def preview_hinge_attachment(data,scale,r):
    body,_,world,report,entries,shapes=_prepare_hinge(data,scale,r)
    return _reference(body,scale,world,report,entries,shapes)

def study_hinge_attachment(data,scale,r):return prepare_hinge(data,scale,r)[3]
def export_hinge_attachment(data,scale,r,token,confirmed=False):
    r=_req(r)
    if confirmed is not True or token!=snapshot(data,scale,r):raise ValueError('Approvazione mancante o studio obsoleto')
    body,lid,world,report,entries,shapes=_prepare_hinge(data,scale,r);out=BytesIO();import trimesh
    with ZipFile(out,'w',ZIP_DEFLATED) as z,TemporaryDirectory() as tmp:
        for name,part in [('organic-body',body),('organic-lid',lid)]:
            m=_mesh(part,scale);raw=m.export(file_type='stl');re=trimesh.load(BytesIO(raw),file_type='stl',force='mesh')
            if not re.is_volume or re.body_count!=1 or abs(re.volume-m.volume)>max(.1,m.volume*1e-4):raise ValueError('STL non valido')
            z.writestr(name+'.stl',raw);z.writestr(name+'.glb',part)
        pieces={**{('REFERENCE-gasket/' if n.startswith('gasket-') else 'ports/' if n.startswith('port-') else 'hinge/')+n:s for n,s in world.items()},**{'cartridge/'+n:s.rotate((0,0,0),(0,0,1),r.mounting.angle_deg).translate(tuple(report['mounting']['translation_mm'])) for n,s in shapes.items() if n.startswith('cartridge-')}}
        for n,s in pieces.items():
            for ext in ('step','stl'):
                p=Path(tmp)/f'{n.split("/")[-1]}.{ext}';cq.exporters.export(s,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    re=cq.importers.importStep(str(p)).val();ok=re.isValid() and len(re.Solids())==1;v=re.Volume();tol=1e-5
                else:
                    re=trimesh.load(p,force='mesh');ok=re.is_volume and re.body_count==1;v=float(re.volume);tol=.01
                if not ok or abs(v-s.Volume())>max(.1,s.Volume()*tol):raise ValueError('Reimportazione non valida: '+p.name)
                z.write(p,n+'.'+ext)
        z.writestr('REFERENCE-only.glb',_reference(body,scale,world,report,entries,shapes))
        z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False));z.writestr('recipe.json',r.model_dump_json(indent=2));z.writestr('README.txt','Parti separate in coordinate locali mm. Cerniera con adattatori e piloti nominali, viti non incluse. Rimuovere ponte di chiusura e viti prima di aprire. Cartuccia CAD inclusa; REFERENCE-only.glb non stampabile. Nessuna certificazione di ritenzione, carico, tenuta o stampa. Verificare montaggio e ritenzione del perno. Guarnizioni in REFERENCE-gasket sono proxy nominali, non guarnizioni qualificate; nessuna verifica cinematica dell’elastomero o di tenuta. Raccordi opzionali separati, non usare in pressione senza collaudi.')
    return out.getvalue()
