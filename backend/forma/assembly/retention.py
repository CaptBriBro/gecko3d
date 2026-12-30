"""Conservative, printable side stops: retain PCB in XY without covering its top.
Coordinates are in world millimetres. Stops are integrated in the enclosure floor
or an existing wall-attached ledge. No assumption of PCB mounting holes.
"""
from .spatial import intersects, segment_hits
from ..services.collisions import CollisionService
from .ports import PortPlacement

class BoardRetention:
    @staticmethod
    def plan(project,layout,inner,stack_rails):
        s=project.enclosure; cs={c.id:c for c in project.components}
        units=[]; obstacles=[]; wires=[]; ports=[]
        carriers=[(c.id,c.bounds) for c in layout.carriers] if layout.grouped else ([('common',layout.board)] if layout.board else [])
        for key,b in carriers:
            box=(b.xmin,b.ymin,b.bottom_z,b.xmax,b.ymax,b.bottom_z+b.thickness)
            units.append((key,box));obstacles.append(box)
        for i in project.instances:
            c=cs[i.component_id];z=layout.mounting_by_instance.get(i.id,layout.mounting_z)
            box=CollisionService.envelope(i,c,z);obstacles.append(box)
            if not ((layout.grouped and i.carrier) or (not layout.grouped and layout.board)):
                units.append((i.id,(*box[:5],z+c.pcb_thickness)))
            for port in c.ports:
                if layout.grouped and port.name in i.internal_ports:continue
                ports.append(PortPlacement.place(i,c,port,z).access_bounds(inner,s.clearance))
        for c in layout.connections:
            if c.status=='planned' and c.kind!='copper':
                wires.extend((a,b,project.layout.wire_diameter/2) for a,b in zip(c.points,c.points[1:]))
        stops=[];warnings=[];gap=s.retention_clearance;wall=s.retention_width
        for key,b in units:
            x0,y0,z,x1,y1,top=b
            if z<=s.floor+.05:
                warnings.append(f'{key}: quota troppo bassa per una guida integrata.');continue
            stack=[r for name,r in stack_rails if name.startswith(key+'-')]
            # Four directions, short sections near each side midpoint, shift when a port obstructs.
            accepted=0
            for axis,sign in ((0,-1),(0,1),(1,-1),(1,1)):
                k=1-axis; lo,hi=b[k],b[k+3];edge=b[axis if sign<0 else axis+3]
                length=min(4,(hi-lo)/2);th=min(.6,z-s.floor+.01)
                for fraction in (.5,.25,.75):
                    c=lo+(hi-lo)*fraction; low=c-length/2;high=c+length/2
                    if sign<0: outside=(edge-gap-wall,edge-gap);base=(outside[0],edge+min(.8,(b[axis+3]-b[axis])/3))
                    else: outside=(edge+gap,edge+gap+wall);base=(edge-min(.8,(b[axis+3]-b[axis])/3),outside[1])
                    def rect(pair,bottom,upper):
                        a=[0.,0.,bottom,0.,0.,upper];a[axis],a[axis+3]=pair;a[k],a[k+3]=low,high;return tuple(a)
                    foot=rect(base,z-th,z-.01);post=rect(outside,z-th,top)
                    # At floor level make a continuous vertical foot. Elevated units must touch an existing ledge.
                    if stack:
                        if not any(intersects(foot,r) or intersects(post,r) for r in stack):continue
                    elif z>s.floor+max(s.support,project.layout.wire_diameter+2)+5:continue
                    else:foot=rect(base,s.floor-.01,z-.01);post=rect(outside,z-th,top)
                    # Do not protrude outside enclosure, overlap electronics, wires, ports or other stops.
                    if any(r[0]<inner[0]-s.wall or r[1]<inner[1]-s.wall or r[3]>inner[2]+s.wall or r[4]>inner[3]+s.wall for r in (foot,post)):continue
                    if any(intersects(r,o) for r in (foot,post) for o in obstacles+ports+[r for _,r in stops]):continue
                    if any(segment_hits(a,d,r,rad) for r in (foot,post) for a,d,rad in wires):continue
                    stops.extend([(f'{key}-{axis}-{sign}-foot',foot),(f'{key}-{axis}-{sign}-stop',post)]);accepted+=1;break
            if accepted<4:warnings.append(f'{key}: {accepted}/4 battute laterali compatibili; fissaggio completo da verificare.')
        return stops,warnings
