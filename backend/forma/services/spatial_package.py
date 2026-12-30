"""Static mixed CAD/ECAD spatial study; local routing is never reinterpreted as world PCB data."""
from itertools import combinations
import cadquery as cq
from ..domain.models import Project
from ..domain.spatial_package import PackagePose, unit_key
from ..domain.layout import LayoutReport, LayoutIssue
from ..cad.geometry import solid
from ..cad.model import validate
from ..assembly.step import StepGeometry
from ..assembly.ports import PortPlacement
from .package_layout import PackageLayoutService

class SpatialPackageService:
    @staticmethod
    def set_pose(project, unit, pose):
        members=[i for i in project.instances if unit_key(i)==unit]
        if not project.package_mode or not members:raise ValueError('Unità package sconosciuta o package non attivo.')
        if any(i.placement_locked for i in members):raise ValueError('Posizione unità bloccata.')
        poses=dict(project.package_poses)
        if pose is None:poses.pop(unit,None)
        else:poses[unit]=PackagePose.model_validate(pose)
        return Project.model_validate({**project.model_dump(),'package_poses':poses})

    @staticmethod
    def moved(shape, pose, elevation=0):
        # Original subproject coordinates are in the planar world frame.
        shape=shape.translate((0,0,elevation))
        for angle,axis in zip(pose.rotation,((1,0,0),(0,1,0),(0,0,1))):
            if angle:shape=shape.rotate(pose.pivot,tuple(a+b for a,b in zip(pose.pivot,axis)),angle)
        return shape.translate(pose.translation)

    @staticmethod
    def box(w,l,h,x,y,z):
        return cq.Workplane('XY').box(w,l,h).val().translate((x,y,z))

    def __init__(self,assembly):self.assembly=assembly

    def preview(self,p,*,include_geometry=False):
        if not p.package_mode:raise ValueError('Attiva modalità package.')
        if len(p.instances)>32:raise ValueError('Studio spaziale: massimo 32 istanze.')
        layout=self.assembly.layout;pkg=PackageLayoutService(layout)
        groups,_,terminal_issues=pkg.partition(p);cs={c.id:c for c in p.components};meshes=[];errors=[];warnings=[];wires=[];bodies=[];ports=[];units=[];collisions=[];steps=[]
        if sum(len(cs[i.component_id].pins) for i in p.instances)>layout.MAX_PADS or sum(len(n.endpoints)-1 for n in p.nets)>layout.MAX_CONNECTIONS:raise ValueError("Limite pin/connessioni del package superato.")
        warnings.extend(i.message for i in terminal_issues)
        # Local previews have no spatial poses and no CAD scene. Cross-unit wires are intentionally absent.
        base=p.model_copy(update={'package_poses':{},'spatial_cables':[],'spatial_dependencies':None,'cad_objects':[],'cad_templates':[],'cad_assembly_templates':[],'cad_assembly_instances':[]})
        for key,members in groups.items():
            unit=unit_key(members[0]);pose=p.package_poses.get(unit,PackagePose());elevation=members[0].elevation
            sub=pkg.subproject(base,key,members);local=self.assembly.preview(sub);r=layout.plan(sub)
            def point(v):return pose.point((v[0],v[1],v[2]+elevation))
            warnings.extend(f'{unit}: {w}' for w in local['warnings']);errors.extend(local['errors']);steps.extend(local['step_instances'])
            for m in local['meshes']:
                m=dict(m)
                for field in ('vertices','line'):
                    if field in m:m[field]=[list(point(v)) for v in m[field]]
                meshes.append(m)
            for w in local['wires']:wires.append({**w,'points':[list(point(v)) for v in w['points']]})
            before=len(bodies)
            for i in members:
                c=cs[i.component_id];h=c.height;z=r.mounting_z
                shape=self.box(c.width,c.length,h,0,0,h/2).rotate((0,0,0),(0,0,1),i.rotation).translate((i.x,i.y,z))
                bodies.append((i.id,unit,self.moved(shape,pose,elevation),True))
                for port in c.ports:
                    a=PortPlacement.place(i,c,port,z)
                    ports.append(dict(instance_id=i.id,name=port.name,center=point((a.x,a.y,a.z)),normal=pose.direction((a.dx,a.dy,0)),width=port.width,height=port.height,confirmed=port.confirmed,up=pose.direction((0,0,1))))
            if r.board:
                b=r.board;shape=self.box(b.xmax-b.xmin,b.ymax-b.ymin,b.thickness,(b.xmin+b.xmax)/2,(b.ymin+b.ymax)/2,b.bottom_z+b.thickness/2)
                bodies.append(('board:'+unit,unit,self.moved(shape,pose,elevation),True))
            bounds=self.bounds([b[2] for b in bodies[before:]])
            units.append(dict(id=unit,pose=pose.model_dump(mode='json'),bounds=bounds,instance_ids=[i.id for i in members]))
        electronics_bounds=self.bounds([b[2] for b in bodies])
        # Include actual visible mechanical solids in the same static study, never modify/export electronic references.
        validate(p.cad_objects);byid={o['id']:o for o in p.cad_objects};cache={}
        for o in p.cad_objects:
            if not o['visible'] or o['type']=='line' or o.get('reference_kind')=='electronics':continue
            try:
                shape=solid(o,byid,cache)
                if not shape.isValid() or not shape.Solids():raise ValueError('Solido non valido')
                meshes.append(StepGeometry.mesh(shape,o['id'],o['color']));bodies.append(('cad:'+o['id'],None,shape,False))
            except Exception as e:errors.append(f"{o['name']}: {e}")
        complete=not errors;tested=0;budget=160
        for (a,ua,sa,ea),(b,ub,sb,eb) in combinations(bodies,2):
            if not (ea or eb):continue # CAD-CAD uses the existing interference service.
            ba,bb=sa.BoundingBox(),sb.BoundingBox()
            if any(min(getattr(ba,k+'max'),getattr(bb,k+'max'))-max(getattr(ba,k+'min'),getattr(bb,k+'min'))<=1e-7 for k in 'xyz'):continue
            cost=len(sa.Solids())*len(sb.Solids());volume=None
            if cost>budget:complete=False;message='Limite verifica geometrica.'
            else:
                budget-=cost;tested+=1
                try:
                    volume=sum(x.intersect(y).Volume() for x in sa.Solids() for y in sb.Solids())
                    if volume<=1e-6:continue
                    message='Sovrapposizione di ingombri conservativi (non prova di collisione del componente reale).'
                except Exception:complete=False;message='Verifica booleana non riuscita.'
            collisions.append(dict(first=a,second=b,status='possible',method='envelope',volume_mm3=volume,message=f'{a} ↔ {b}: {message}'))
        ins={i.id:i for i in p.instances};cross=[n.id for n in p.nets if len({unit_key(ins[e.instance_id]) for e in n.endpoints})>1]
        bounds=self.bounds([b[2] for b in bodies]);issues=[LayoutIssue(severity='error',code='SPATIAL_STUDY',message='Studio 3D: case automatico, routing inter-unità ed esportazione PCB sospesi.')]
        if cross:issues.append(LayoutIssue(severity='error',code='SPATIAL_CABLE',message=f'{len(cross)} reti inter-unità non instradate.'))
        if electronics_bounds and electronics_bounds[2]<p.enclosure.floor-1e-6:warnings.append('L’elettronica scende sotto la quota pavimento prevista; verificare la posizione.')
        if collisions:warnings.append('Sono presenti sovrapposizioni possibili: verificare gli ingombri reali.')
        warnings.extend(i.message for i in issues)
        warnings.append('Porte: centri e normali trasformati; non è verificato il mating o il corridoio di inserimento. Ingombri escludono keepout e fili esterni; non sono un certificato di montabilità.')
        report=LayoutReport(method=p.method,settings=p.layout,grouped=True,mounting_z=p.enclosure.floor+p.enclosure.support,bounds=(bounds[0],bounds[1],bounds[3],bounds[4]) if bounds else None,max_z=bounds[5] if bounds else 0,issues=issues,note='Studio statico 3D; nessun piano fabbricabile.',complete=False)
        circuit=self.assembly.circuits.analyze(p);circuit["wires"]=[];circuit["note"]="ERC concettuale; lunghezze 3D non calcolate."
        result=dict(meshes=meshes,errors=errors,warnings=list(dict.fromkeys(warnings)),circuit=circuit,wires=wires,method=p.method,layout=report.model_dump(mode='json'),collisions=collisions,step_instances=steps,spatial=dict(bounds=bounds,electronics_bounds=electronics_bounds,units=units,ports=ports,unrouted_nets=cross,complete=complete,tested_pairs=tested))

        if p.spatial_cables:
            from .spatial_mounting import SpatialMounting
            from ..domain.package_optimizer import SpatialCaseSettings
            cable_report=[];mount=SpatialMounting(self)
            from ..cad.cable import CableCurve
            curves={}
            for i,path in enumerate(p.spatial_cables):
                try:
                    curves[path.name]=CableCurve.from_path(path)
                    detail=mount.access({**result,'_bodies':bodies},SpatialCaseSettings(cable_paths=[path]),'')['cables'][0]
                    detail['complete']=complete
                    if not complete:detail['clear']=False
                except Exception as e:
                    detail=dict(name=path.name,clear=False,complete=False,obstacles=[],length_mm=None,error=str(e))
                cable_report.append(detail)
            for i,path in enumerate(p.spatial_cables):
                detail=cable_report[i];curve=curves.get(path.name)
                if curve:
                    for other in p.spatial_cables:
                        if other.name==path.name:continue
                        oc=curves.get(other.name)
                        if oc is None:detail['complete']=False;detail['clear']=False
                        elif curve.overlaps(oc,curve.radius(path)+oc.radius(other)):
                            detail['obstacles']=sorted(set(detail['obstacles']+['cable:'+other.name]));detail['clear']=False
                meshes.append(dict(id=f'spatial-cable:{i}',color='#68c6a5' if detail['clear'] else '#e47a73',line=[list(v) for v in (curve.points if curve else path.points)],radius=path.diameter/2))
                if not detail['clear']:result['warnings'].append(f'Cavo {path.name}: ostacolo o verifica incompleta; ricalcolare.')
            result['spatial']['cables']=cable_report
        if p.spatial_dependencies:
            from ..domain.spatial_dependencies import is_stale
            state=p.spatial_dependencies
            stale=is_stale(p)
            result['spatial']['dependencies']=dict(stale=stale,mates=len(state.plan.mates),cables=len(state.plan.cables),managed_case=state.plan.case is not None)
            if stale:result['warnings'].append('Dipendenze spaziali OBSOLETE: rigenera il piano prima di usare le geometrie derivate.')
        if include_geometry:result["_bodies"]=bodies
        return result

    @staticmethod
    def bounds(shapes):
        if not shapes:return None
        b=[s.BoundingBox() for s in shapes]
        return [min(getattr(v,k+'min') for v in b) for k in 'xyz']+[max(getattr(v,k+'max') for v in b) for k in 'xyz']
