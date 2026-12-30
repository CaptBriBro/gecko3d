"""Exact additional wall accesses on the simple ECAD case, non-destructive."""
from copy import deepcopy
from math import pi
from typing import Literal
from uuid import uuid5,NAMESPACE_URL
import cadquery as cq
from pydantic import BaseModel, ConfigDict, Field, model_validator
from ..domain.models import Project
from ..domain.parametric import BodyTimeline
from ..cad.parametric import TimelineKernel
from ..cad.rounded_box import RoundedBox
from ..assembly.ports import PortPlacement
from .electronics import CircuitService
from .enclosure import EnclosureService

class Access(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    side:Literal['front','back','left','right']
    shape:Literal['rectangle','circle']='rectangle'
    offset_mm:float=Field(default=0,ge=-500,le=500)
    bottom_mm:float=Field(ge=0,le=500)
    width_mm:float=Field(ge=1,le=100)
    height_mm:float=Field(ge=1,le=100)
    margin_mm:float=Field(default=1,ge=.5,le=20)
    @model_validator(mode='after')
    def circle(self):
        if self.shape=='circle' and self.width_mm!=self.height_mm:raise ValueError('Per un foro circolare altezza e diametro devono coincidere')
        return self

class GuidedCaseRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    project:Project
    accesses:list[Access]=Field(default_factory=list,max_length=8)


def generate_accesses(c:GuidedCaseRequest,service:EnclosureService):
    p=c.project;s=p.enclosure
    if not 1<=len(p.instances)<=32 or s.lid_style not in ('flat','lip') or s.seal_width or s.lid_countersink_diameter or s.retention or p.package_mode or p.package_poses or p.spatial_cables or p.spatial_dependencies or p.cad_assembly_instances or any(i.carrier or i.elevation or i.internal_ports or i.cable_pins for i in p.instances) or any(o.get('generated_group') or o.get('reference_kind')=='electronics' or o.get('spatial_managed_case') for o in p.cad_objects):
        raise ValueError('Usa il progettista completo per questo tipo di assemblaggio')
    plan=service.layout.plan(p)
    issues=[x.message for x in plan.issues if x.severity=='error']+[x['message'] for x in CircuitService().analyze(p)['warnings'] if x['severity']=='error']
    if issues:raise ValueError('Correggi prima il circuito: '+'; '.join(issues))
    r=deepcopy(service.generate(p));body=next(o for o in r['objects'] if o['generated_role']=='body');t=body['timeline'];base=TimelineKernel.build(t);bb=base.BoundingBox();cx,cy,_=body['position'];w,l,h=bb.xlen,bb.ylen,bb.zmax
    ro,ri=RoundedBox.radii(w,l,s.wall,s.corner_radius,s.inner_corner_radius)
    # The complete internal slab includes corner rounding of the cavity too.
    tangent_margin=max(ro,ri+s.wall)
    bounds=(cx+bb.xmin+s.wall,cy+bb.ymin+s.wall,cx+bb.xmax-s.wall,cy+bb.ymax-s.wall)
    cs={x.id:x for x in p.components};ports=[]
    for i in p.instances:
        comp=cs[i.component_id]
        for port in comp.ports:
            a=PortPlacement.place(i,comp,port,plan.mounting_by_instance.get(i.id,plan.mounting_z));center,dims,gap=a.opening(bounds,s.wall,s.clearance)
            side='front' if a.dy<0 else 'back' if a.dy>0 else 'left' if a.dx<0 else 'right'
            ports.append(dict(component=i.label,name=port.name,side=side,offset_mm=round(a.x-cx if a.dy else a.y-cy,5),bottom_mm=round(center[2]-dims[2]/2,5),width_mm=round(a.width+2*s.clearance,5),height_mm=round(dims[2],5),gap_mm=round(gap,5),confirmed=port.confirmed))
    reports=[];rings=[];top=h-(s.lip_height if s.lid_style=='lip' else 0)
    for idx,a in enumerate(c.accesses):
        along_x=a.side in ('front','back');limit=w/2 if along_x else l/2
        if abs(a.offset_mm)+a.width_mm/2+a.margin_mm>limit-tangent_margin+1e-6 or a.bottom_mm-a.margin_mm<s.floor-1e-6 or a.bottom_mm+a.height_mm+a.margin_mm>top+1e-6:
            raise ValueError(f'Apertura {idx+1}: lascia più spazio da angoli, fondo e coperchio oppure riduci le dimensioni')
        low=bb.ymin if along_x and a.side=='front' else bb.xmin if a.side=='left' else (bb.ymax if along_x else bb.xmax)-s.wall
        # All cutters point along positive X or Y; only cross the selected wall slab.
        z=a.bottom_mm+a.height_mm/2;eps=.02
        def tool(width,height,start,length,shape):
            if shape=='circle':
                return cq.Solid.makeCylinder(width/2,length,cq.Vector(a.offset_mm,start,z) if along_x else cq.Vector(start,a.offset_mm,z),cq.Vector(0,1,0) if along_x else cq.Vector(1,0,0))
            return cq.Workplane('XY',origin=(a.offset_mm,start+length/2,z-height/2)).rect(width,length).extrude(height).val() if along_x else cq.Workplane('XY',origin=(start+length/2,a.offset_mm,z-height/2)).rect(length,width).extrude(height).val()
        full=tool(a.width_mm,a.height_mm,low-eps,s.wall+2*eps,a.shape)
        ring=tool(a.width_mm+2*a.margin_mm,a.height_mm+2*a.margin_mm,low,s.wall,a.shape).cut(tool(a.width_mm,a.height_mm,low-eps,s.wall+2*eps,a.shape))
        area=pi*a.width_mm**2/4 if a.shape=='circle' else a.width_mm*a.height_mm
        expected=area*s.wall
        inner=low+s.wall if a.side in ('front','left') else low-.2
        probe=tool(a.width_mm,a.height_mm,inner,.2,a.shape)
        if abs(base.intersect(ring).Volume()-ring.Volume())>max(1e-5,ring.Volume()*1e-6) or abs(base.intersect(full).Volume()-expected)>max(1e-5,expected*1e-6) or base.intersect(probe).Volume()>1e-5:
            raise ValueError(f'Apertura {idx+1}: parete già forata, bordo insufficiente o supporto interno. Scegli un’altra posizione.')
        feature=dict(id='auto-'+str(uuid5(NAMESPACE_URL,f'{p.id}/guided-access/{idx}')),enabled=True,label=f'Accesso guidato {idx+1}')
        if a.shape=='circle':feature.update(kind='cylinder_cut',axis='y' if along_x else 'x',x=a.offset_mm if along_x else low-eps,y=low-eps if along_x else a.offset_mm,z=z,diameter=a.width_mm,height=s.wall+2*eps)
        else:feature.update(kind='box_cut',x=a.offset_mm if along_x else low+s.wall/2,y=low+s.wall/2 if along_x else a.offset_mm,z=a.bottom_mm,width=a.width_mm if along_x else s.wall+2*eps,length=s.wall+2*eps if along_x else a.width_mm,height=a.height_mm)
        t['features'].append(feature);t=BodyTimeline.model_validate(t).model_dump(mode='json');body['timeline']=t;result=TimelineKernel.build(t);removed=base.Volume()-result.Volume()
        if abs(removed-expected)>max(1e-5,expected*1e-6) or result.intersect(full).Volume()>1e-5:raise ValueError('Taglio CAD non conforme alla parete selezionata')
        rings.append(ring)
        if any(abs(result.intersect(r).Volume()-r.Volume())>max(1e-5,r.Volume()*1e-6) for r in rings):raise ValueError('Aperture troppo vicine: il bordo protetto di un accesso precedente è stato intaccato')
        reports.append({**a.model_dump(),'removed_mm3':removed,'nominal_area_mm2':area});base=result
    r['ports']=ports;r['accesses']=reports
    r['warnings'] += ['Gli accessi aggiuntivi attraversano una sola parete CAD; non è verificato il passaggio completo di spine, cavi o utensili all’interno del contenitore.'] if reports else []
    return r
