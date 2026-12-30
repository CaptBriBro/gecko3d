"""One logical netlist, distinct local carriers and explicit off-board terminals."""
from collections import defaultdict
from math import ceil,dist
from ..domain.layout import LayoutReport,CarrierLayout,LayoutIssue,PhysicalConnection
from ..domain.models import Project
from ..services.collisions import CollisionService
from ..assembly.spatial import SpatialCableRouter,intersects,segment_box

class PackageLayoutService:
    def __init__(self,layout):self.layout=layout
    @staticmethod
    def key(i):return ('carrier',i.carrier) if i.carrier else ('module',i.id)
    def partition(self,p):
        groups=defaultdict(list)
        for i in p.instances:groups[self.key(i)].append(i)
        ins={i.id:i for i in p.instances};terminals={};issues=[]
        for n in p.nets:
            by=defaultdict(list)
            for e in n.endpoints:by[self.key(ins[e.instance_id])].append(e)
            if len(by)<2:continue
            for key,ends in by.items():
                available=[e for e in ends if key[0]=='module' or e.pin in ins[e.instance_id].cable_pins]
                if available:terminals[n.id,key]=available[0]
                else:issues.append(LayoutIssue(severity='error',code='MISSING_TERMINAL',message=f'{n.name}: definire un pin connettore/cavo sul carrier {key[1]}.'))
        return groups,terminals,issues
    def subproject(self,p,key,members):
        ids={i.id for i in members};nets=[]
        for n in p.nets:
            es=[e for e in n.endpoints if e.instance_id in ids]
            if len(es)>=2:nets.append(n.model_copy(update={'endpoints':es}))
        return p.model_copy(update={'package_mode':False,'method':members[0].carrier_method if key[0]=='carrier' else 'jumper','instances':[i.model_copy(update={'elevation':0}) for i in members],'nets':nets,'components':[c for c in p.components if c.id in {i.component_id for i in members}]})
    def plan(self,p):
        if p.package_poses:raise ValueError('Pose 3D attive: layout planare sospeso.')
        groups,terminals,issues=self.partition(p);s=p.layout;cs={c.id:c for c in p.components};ins={i.id:i for i in p.instances}
        if sum(len(cs[i.component_id].pins) for i in p.instances)>self.layout.MAX_PADS:raise ValueError('Massimo 400 pin per package.')
        if sum(len(n.endpoints)-1 for n in p.nets)>self.layout.MAX_CONNECTIONS:raise ValueError('Massimo 180 collegamenti per package.')
        if len(groups)>32:raise ValueError('Massimo 32 unità di assemblaggio.')
        carriers=[];pads=[];connections=[];mounts={};ext=[];top=p.enclosure.floor;unit_bounds={};unit_z={};obstacles=[];stacked=any(i.elevation>0 for i in p.instances)
        net_for={(e.instance_id,e.pin):n.id for n in p.nets for e in n.endpoints}
        for key,members in groups.items():
            sub=self.subproject(p,key,members);r=self.layout.plan(sub);label=key[1]
            issues.extend(i.model_copy(update={'message':f'{label}: {i.message}'}) for i in r.issues if i.code!='NO_NETS')
            offset=members[0].elevation
            if any(abs(i.elevation-offset)>1e-6 for i in members):issues.append(LayoutIssue(severity='error',code='CARRIER_Z',message=f'{label}: quote Z incoerenti.'))
            for i in members:
                mounts[i.id]=r.mounting_z+offset
                obstacles.append((i.id,CollisionService.envelope(i,cs[i.component_id],mounts[i.id])))
            bottom=(r.board.bottom_z if r.board else r.mounting_z)+offset
            if r.board:
                b=r.board;obstacles.append(('board:'+label,(b.xmin,b.ymin,b.bottom_z+offset,b.xmax,b.ymax,b.bottom_z+b.thickness+offset)))
            # Include under-board soldered wires in unit envelope and obstacles.
            for c in r.connections:
                if c.kind=='soldered_wire' and c.points:
                    pts=[(x,y,z+offset) for x,y,z in c.points];bottom=min(bottom,min(v[2] for v in pts)-s.wire_diameter/2)
                    obstacles.extend(('wire:'+label,segment_box(a,b,s.wire_diameter/2)) for a,b in zip(pts,pts[1:]))
            unit_z[key]=(bottom,r.max_z+offset)
            top=max(top,r.max_z+offset)
            if r.bounds:ext.append(r.bounds);unit_bounds[key]=r.bounds
            if r.board:carriers.append(CarrierLayout(id=label,method=sub.method,instance_ids=[i.id for i in members],bounds=r.board.model_copy(update={'bottom_z':r.board.bottom_z+offset}),mounting_z=r.mounting_z+offset,fabrication_exportable=r.fabrication_exportable))
            pads.extend(q.model_copy(update={'net_id':net_for.get((q.endpoint.instance_id,q.endpoint.pin))}) for q in r.pads)
            connections.extend(c.model_copy(update={'carrier':label if r.board else None,'points':[(x,y,z+offset) for x,y,z in c.points]}) for c in r.connections)
        for idx,(key,a) in enumerate(unit_bounds.items()):
            for other,b in list(unit_bounds.items())[idx+1:]:
                if intersects((a[0],a[1],unit_z[key][0],a[2],a[3],unit_z[key][1]),(b[0],b[1],unit_z[other][0],b[2],b[3],unit_z[other][1])):issues.append(LayoutIssue(severity='error',code='CARRIER_OVERLAP',message=f'Unità fisiche sovrapposte: {key[1]} / {other[1]}'))
        router=SpatialCableRouter(obstacles,(min(a[0] for a in ext),min(a[1] for a in ext),max(a[2] for a in ext),max(a[3] for a in ext)),s.wire_diameter/2) if stacked and ext else None
        by={(q.endpoint.instance_id,q.endpoint.pin):q for q in pads};lane=top+s.wire_diameter+1;cross=0
        for n in p.nets:
            keys=list(dict.fromkeys(self.key(ins[e.instance_id]) for e in n.endpoints))
            if len(keys)<2:continue
            # A missing terminal remains explicitly unrouted; use its first pin for the diagnostic only.
            ends=[terminals.get((n.id,key)) or next(e for e in n.endpoints if self.key(ins[e.instance_id])==key) for key in keys]
            for a,b in self.layout.edges([by[(e.instance_id,e.pin)] for e in ends]):
                ia,ib=ins[a.endpoint.instance_id],ins[b.endpoint.instance_id];ka,kb=self.key(ia),self.key(ib)
                valid=(n.id,ka) in terminals and (n.id,kb) in terminals
                points=[]
                if valid and router:
                    za=mounts[ia.id]+cs[ia.component_id].height;zb=mounts[ib.id]+cs[ib.component_id].height
                    points=router.route((a.x,a.y,za),(b.x,b.y,zb),ia.id,ib.id,n.id)
                    valid=bool(points)
                    if valid:
                        cross+=1;top=max(top,max(v[2] for v in points)+s.wire_diameter/2)
                        ext.append((min(v[0] for v in points),min(v[1] for v in points),max(v[0] for v in points),max(v[1] for v in points)))
                    else:issues.append(LayoutIssue(severity='error',code='CABLE_3D_UNROUTED',message=f'{n.name}: nessun percorso XYZ libero trovato.'))
                elif valid:
                    za=mounts[ia.id]+cs[ia.component_id].height;zb=mounts[ib.id]+cs[ib.component_id].height
                    points=[(a.x,a.y,za),(a.x,a.y,lane),(b.x,b.y,lane),(b.x,b.y,zb)]
                    # Reject vertical escape through another component, not through the source itself.
                    from shapely.geometry import Point,box
                    for i in p.instances:
                        if i.id in (ia.id,ib.id):continue
                        e=CollisionService.envelope(i,cs[i.component_id],mounts[i.id]);rect=box(e[0],e[1],e[3],e[4])
                        if any(rect.distance(Point(x,y))<s.wire_diameter/2 and z<e[5] and lane>e[2] for x,y,z in (points[0],points[-1])):
                            valid=False;issues.append(LayoutIssue(severity='error',code='CABLE_ESCAPE',message=f'{n.name}: uscita cavo ostruita da {i.label}.'));break
                    if valid:cross+=1;top=max(top,lane+s.wire_diameter/2);lane+=s.wire_diameter+.3
                if not valid:points=[]
                length=sum(dist(u,v) for u,v in zip(points,points[1:]))
                connections.append(PhysicalConnection(net_id=n.id,net=n.name,color=n.color,start=a.endpoint,end=b.endpoint,start_label=a.label,end_label=b.label,status='planned' if valid else 'unrouted',kind='jumper',points=points,length_mm=round(length,3),cut_length_mm=ceil(length*(1+s.wire_slack)) if valid else None))
        for w in self.layout.circuits.analyze(p)['warnings']:
            if w['severity']=='error':issues.append(LayoutIssue(severity='error',code='ERC',message=w['message']))
        if not groups:issues.append(LayoutIssue(severity='error',code='EMPTY',message='Nessun componente.'))
        if cross:issues.append(LayoutIssue(severity='warning',code='CABLE_REVIEW',message='Cablaggi inter-unità: percorsi XYZ e quote conservative, verificare terminazioni, connettori reali, raggi di curvatura e accesso durante il montaggio.'))
        bounds=(min(a[0] for a in ext),min(a[1] for a in ext),max(a[2] for a in ext),max(a[3] for a in ext)) if ext else None
        report=LayoutReport(method=p.method,settings=s,grouped=True,carriers=carriers,mounting_by_instance=mounts,pads=pads,connections=connections,issues=issues,mounting_z=p.enclosure.floor+p.enclosure.support,bounds=bounds,max_z=top,complete=bool(p.nets) and not any(i.severity=='error' for i in issues),note='Package multi-unità: piste solo entro il proprio carrier, collegamenti inter-unità via terminali dichiarati. Nessun export globale PCB.')
        if stacked:
            from ..assembly.stack_supports import StackSupports
            _,errors=StackSupports.plan(p,report)
            report.issues.extend(LayoutIssue(severity='error',code='STACK_SUPPORT',message=e) for e in errors)
            if errors:report.complete=False
        return report
    def fabrication(self,p,carrier):
        groups,_,_=self.partition(p);key=('carrier',carrier)
        if key not in groups:raise ValueError('Carrier inesistente')
        report=self.plan(p)
        if any(i.severity=='error' for i in report.issues):raise ValueError('Risolvere gli errori del package prima di esportare.')
        sub=self.subproject(p,key,groups[key])
        if sub.method!='pcb':raise ValueError('Il carrier non è un PCB')
        return self.layout.fabrication(sub)
