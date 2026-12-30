"""Canonical realization service. The same plan drives 2D, 3D and enclosure sizing."""
from math import ceil, floor, hypot, dist
from collections import defaultdict
from ..domain.models import Project, Endpoint
from ..domain.layout import BoardBounds, LayoutIssue, LayoutReport, Pad, PhysicalConnection, CopperSegment
from ..electronics.multilayer import MultilayerRouter, route_parts, pad_shape, LAYERS
from ..electronics.drc import BoardRules
from .electronics import CircuitService

class LayoutService:
    MAX_PADS=400
    MAX_CONNECTIONS=180
    def __init__(self,circuits: CircuitService):self.circuits=circuits
    @staticmethod
    def key(e):return (e.instance_id,e.pin)
    @staticmethod
    def edges(pads):
        # Deterministic minimum spanning tree (Prim), one wire per edge.
        if not pads:return
        connected=[pads[0]];remaining=list(pads[1:])
        while remaining:
            _,i,j=min((hypot(a.x-b.x,a.y-b.y),i,j) for i,a in enumerate(connected) for j,b in enumerate(remaining))
            b=remaining.pop(j);yield connected[i],b;connected.append(b)
    def plan(self,project: Project)->LayoutReport:
        if project.package_poses:raise ValueError("Pose 3D attive: usare anteprima spaziale; layout planare e case automatico sospesi.")
        if project.package_mode:
            from .package_layout import PackageLayoutService
            return PackageLayoutService(self).plan(project)
        s=project.layout;method=project.method;cs={c.id:c for c in project.components};ins={i.id:i for i in project.instances}
        issue=[]
        def add(code,message,severity='warning'):issue.append(LayoutIssue(code=code,message=message,severity=severity))
        floor_z=project.enclosure.floor; base=floor_z+project.enclosure.support
        # Insulated wires under perfboard need real clearance beneath the carrier.
        board_bottom=max(base,floor_z+s.wire_diameter+.5) if method=='perfboard' else base
        mounting=base if method=='jumper' else board_bottom+s.board_thickness
        max_z=mounting;extents=[];pads=[];by_key={};net_for={self.key(e):n.id for n in project.nets for e in n.endpoints}
        if sum(len(cs[i.component_id].pins) for i in project.instances)>self.MAX_PADS:raise ValueError('Massimo 400 pin per il layout fisico.')
        if sum(len(n.endpoints)-1 for n in project.nets)>self.MAX_CONNECTIONS:raise ValueError('Massimo 180 collegamenti per il layout fisico.')
        for i in project.instances:
            c=cs[i.component_id];w,l=(c.width,c.length) if i.rotation in (0,180) else (c.length,c.width)
            extents.append((i.label,i.x-w/2,i.y-l/2,i.x+w/2,i.y+l/2));max_z=max(max_z,mounting+c.height,*(mounting+p.bottom+p.height for p in c.ports))
            if c.height<c.pcb_thickness:add('HEIGHT',f'{i.label}: altezza minore dello spessore PCB.','error')
            if not c.verified:add('UNVERIFIED',f'{i.label}: specifiche da confermare.')
            for p in c.pins:
                x,y=self.circuits.pin_position(i,p);e=Endpoint(instance_id=i.id,pin=p.number);key=self.key(e);hole=None
                if abs(p.x)>c.width/2+.5 or abs(p.y)>c.length/2+.5:add('PIN_OUTSIDE',f'{i.label}/{p.name}: pin fuori ingombro; controllare footprint.')
                if method=='perfboard':
                    hx,hy=round(x/s.perf_pitch),round(y/s.perf_pitch)
                    if hypot(x-hx*s.perf_pitch,y-hy*s.perf_pitch)<=s.perf_tolerance:hole=(hx,hy)
                    else:add('OFF_GRID',f'{i.label}/{p.name}: non allineato alla millefori.','error')
                meta={"width":s.pad_diameter,"length":s.pad_diameter}
                if method=='pcb':
                    matches=[q for q in c.footprint.pads if q.number==p.number and q.kind!='np_thru_hole'] if c.footprint else []
                    if len(matches)==1:
                        q=matches[0];layers=list(LAYERS) if '*.Cu' in q.layers else [l for l in LAYERS if l in q.layers]
                        layers=[l for l in layers if l in LAYERS[:s.pcb_layers]]
                        drill=q.drill[0] if len(q.drill)==1 else None
                        ok=(not c.footprint.provisional and q.shape in ('circle','rect') and (q.shape!='circle' or abs(q.width-q.length)<1e-6) and q.kind in ('smd','thru_hole') and bool(layers) and (q.kind!='thru_hole' or (drill is not None and (s.pcb_layers==1 or len(layers)==2))) and (q.kind!='smd' or not q.drill) and abs(q.x-p.x)<1e-6 and abs(q.y-p.y)<1e-6)
                        meta=dict(width=q.width,length=q.length,rotation=q.rotation+i.rotation,shape=q.shape,layers=layers,drill=drill,verified_footprint=ok)
                        if not ok:
                            if c.footprint.provisional:add('PROVISIONAL_PAD',f'{i.label}/{p.name}: footprint da datasheet provvisorio; importare un footprint verificato per esportare.')
                            else:add('PADSTACK',f'{i.label}/{p.name}: padstack non supportato o coordinate non confermate.','error')
                    else:add('ESTIMATED_PAD',f'{i.label}/{p.name}: pad stimato, esportazione produzione bloccata.')
                pad=Pad(**meta,endpoint=e,label=f'{i.label} / {p.name}',x=x,y=y,net_id=net_for.get(key),hole=hole);pads.append(pad);by_key[key]=pad
            if method=='pcb' and c.footprint:
                if any(q.kind=='np_thru_hole' or not q.number or q.number not in {p.number for p in c.pins} for q in c.footprint.pads):add('UNMAPPED_PAD',f'{i.label}: fori meccanici o pad non mappati non supportati.','error')
                if any('Offset foratura' in w or 'Pad custom' in w for w in c.footprint.warnings):add('UNSUPPORTED_FOOTPRINT',f'{i.label}: footprint con geometrie non supportate.','error')
        for j,a in enumerate(extents):
            for b in extents[j+1:]:
                if min(a[3],b[3])>max(a[1],b[1])+1e-8 and min(a[4],b[4])>max(a[2],b[2])+1e-8:add('OVERLAP',f'Ingombri sovrapposti: {a[0]} / {b[0]}','error')
        board=None;bounds=None
        if extents:
            x0=min([e[1] for e in extents]+[p.x for p in pads]);y0=min([e[2] for e in extents]+[p.y for p in pads]);x1=max([e[3] for e in extents]+[p.x for p in pads]);y1=max([e[4] for e in extents]+[p.y for p in pads]);bounds=(x0,y0,x1,y1)
            if method!='jumper':
                m=max(s.board_margin,max([max(p.width,p.length) for p in pads]+[s.pad_diameter])/2+s.clearance+s.track_width/2);x0-=m;y0-=m;x1+=m;y1+=m
                if method=='perfboard':pitch=s.perf_pitch;x0=floor(x0/pitch)*pitch;y0=floor(y0/pitch)*pitch;x1=ceil(x1/pitch)*pitch;y1=ceil(y1/pitch)*pitch
                board=BoardBounds(xmin=x0,ymin=y0,xmax=x1,ymax=y1,thickness=s.board_thickness,bottom_z=board_bottom);bounds=(x0,y0,x1,y1)
        blocked=set()
        for j,a in enumerate(pads):
            for b in pads[j+1:]:
                same_net=a.net_id is not None and a.net_id==b.net_id
                if method=='perfboard' and a.hole is not None and a.hole==b.hole:
                    add('HOLE_OCCUPIED',f'Foro condiviso: {a.label} / {b.label}.','error');blocked.update([self.key(a.endpoint),self.key(b.endpoint)])
                if method=='pcb' and not same_net and set(a.layers)&set(b.layers) and pad_shape(a).distance(pad_shape(b))<s.clearance-1e-8:
                    add('PAD_CLEARANCE',f'Pad troppo vicini: {a.label} / {b.label}.','error');blocked.update([self.key(a.endpoint),self.key(b.endpoint)])
        router=MultilayerRouter(board,s,pads) if method=='pcb' and board else None
        connections=[];wire_top=max_z+s.wire_diameter+1
        for n in project.nets:
            for a,b in self.edges([by_key[self.key(e)] for e in n.endpoints]):
                i,j=ins[a.endpoint.instance_id],ins[b.endpoint.instance_id];ca,cb=cs[i.component_id],cs[j.component_id]
                kind={'pcb':'copper','perfboard':'soldered_wire','jumper':'jumper'}[method];points=[];copper=[];vias=[]
                if self.key(a.endpoint) not in blocked and self.key(b.endpoint) not in blocked:
                    if method=='pcb' and router:
                        path=router.route(a,b,n.id)
                        if path:
                            tracks,vias=route_parts(path);copper=[CopperSegment(layer=l,points=pts) for l,pts in tracks]
                            points=[(x,y,mounting+.02 if l=='F.Cu' else board_bottom-.02) for x,y,l in path]
                    elif method=='perfboard' and a.hole is not None and b.hole is not None:
                        az=(a.hole[0]*s.perf_pitch,a.hole[1]*s.perf_pitch);bz=(b.hole[0]*s.perf_pitch,b.hole[1]*s.perf_pitch);z=board_bottom-s.wire_diameter/2-.15
                        points=[(*az,board_bottom),(*az,z),(*bz,z),(*bz,board_bottom)]
                    elif method=='jumper':
                        p=(a.x,a.y,mounting+ca.pcb_thickness);q=(b.x,b.y,mounting+cb.pcb_thickness)
                        points=[p,(a.x,a.y,wire_top),(b.x,b.y,wire_top),q];max_z=max(max_z,wire_top+s.wire_diameter/2)
                points=[p for k,p in enumerate(points) if k==0 or p!=points[k-1]]
                if len(points)<2:points=[];add('UNROUTED',f'{n.name}: {a.label} → {b.label} non pianificato.','error')
                length=sum(dist(u,v) for u,v in zip(points,points[1:]));cut=ceil(length*(1+s.wire_slack)) if points and method!='pcb' else None
                connections.append(PhysicalConnection(net_id=n.id,net=n.name,color=n.color,start=a.endpoint,end=b.endpoint,start_label=a.label,end_label=b.label,status='planned' if points else 'unrouted',kind=kind,points=points,copper=copper,vias=vias,length_mm=round(length,3),cut_length_mm=cut))
        if method=='pcb' and board:
            for code,msg,severity in BoardRules().check(board,s,pads,connections):add(code,msg,severity)
        if method!='pcb':
            from shapely.geometry import LineString
            paths=[]
            for c in connections:
                if c.status!='planned':continue
                # The horizontal segment is the cable's nominal centerline. Crossings
                # need a vertical offset or manual rerouting, not electrical merging.
                a,b=c.points[1],c.points[-2]
                if a[:2]!=b[:2]:paths.append((c,LineString([a[:2],b[:2]]),a[2]))
            crossings=0
            for idx,(a,la,za) in enumerate(paths):
                for b,lb,zb in paths[idx+1:]:
                    if a.net_id!=b.net_id and abs(za-zb)<s.wire_diameter and la.distance(lb)<s.wire_diameter:
                        crossings+=1
            if crossings:add('WIRE_CROSSINGS',f'{crossings} incroci o vicinanze tra fili di reti diverse: separare manualmente i percorsi in altezza.')
        for w in self.circuits.analyze(project)['warnings']:
            if w['severity']=='error':add('ERC',w['message'],'error')
        if not project.instances:add('EMPTY','Nessun componente nel progetto.','error')
        if not project.nets:add('NO_NETS','Nessuna rete elettrica definita.')
        note={'pcb':'Routing preliminare su uno o due strati, vias passanti e DRC geometrico di base. Non certificato per fabbricazione.','perfboard':'Ponticelli isolati sul lato inferiore; fori e saldature da verificare.','jumper':'Percorsi sopra gli ingombri, senza solver collisioni o raggi di curvatura; lunghezze indicative.'}[method]
        return LayoutReport(method=method,settings=s,board=board,pads=pads,connections=connections,issues=issue,mounting_z=mounting,bounds=bounds,max_z=max_z,fabrication_exportable=bool(method=='pcb' and board and project.nets and pads and all(p.verified_footprint for p in pads) and all(cs[i.component_id].verified for i in project.instances) and not any(i.severity=='error' for i in issue)),complete=bool(project.nets) and not any(i.severity=='error' for i in issue),note=note)

    def fabrication(self,project: Project)->bytes:
        from ..electronics.gerber import FabricationWriter
        if project.package_mode:raise ValueError('Esportazione globale non valida per package misti: selezionare un carrier.')
        if project.method!='pcb':raise ValueError('Selezionare la modalità PCB.')
        return FabricationWriter().export(self.plan(project))
