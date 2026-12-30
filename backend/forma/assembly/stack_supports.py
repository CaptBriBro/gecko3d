"""Wall-attached ledges for elevated units, never floor columns through lower boards."""
from .spatial import intersects, segment_hits
from ..services.collisions import CollisionService

class StackSupports:
    @staticmethod
    def plan(project,layout):
        if not layout.grouped or not layout.bounds:return [],[]
        s=project.enclosure;cs={c.id:c for c in project.components};x0,y0,x1,y1=layout.bounds
        extra=project.layout.wire_diameter/2 if any(c.kind=='jumper' and c.status=='planned' for c in layout.connections) else 0
        m=s.clearance+extra+(s.screw_diameter+4 if s.lid_style=='screws' else 0);x0-=m;y0-=m;x1+=m;y1+=m
        units=[];obstacles=[]
        for c in layout.carriers:
            b=c.bounds;box=(b.xmin,b.ymin,b.bottom_z,b.xmax,b.ymax,b.bottom_z+b.thickness);obstacles.append(box)
            if any(i.id in c.instance_ids and i.elevation>0 for i in project.instances):units.append((c.id,box))
        for i in project.instances:
            box=CollisionService.envelope(i,cs[i.component_id],layout.mounting_by_instance.get(i.id,layout.mounting_z));obstacles.append(box)
            if not i.carrier and i.elevation>0:units.append((i.id,box))
        # Do not let a ledge penetrate a component, another board, or a planned insulated wire.
        wires=[(a,b,project.layout.wire_diameter/2) for c in layout.connections if c.kind!='copper' and c.status=='planned' for a,b in zip(c.points,c.points[1:])]
        rails=[];errors=[]
        for name,b in units:
            a,d,z,c,e,_=b;t=min(1.6,max(.8,z-s.floor));rw=min(1.3,(c-a)/3,(e-d)/3)
            options=[[(x0-.06,d,z-t,a+rw,e,z),(c-rw,d,z-t,x1+.06,e,z)],[(a,y0-.06,z-t,c,d+rw,z),(a,e-rw,z-t,c,y1+.06,z)]]
            # Inset rails along the footprint, with no board material penetrated at Z contact.
            for opts in sorted(options,key=lambda o:sum((r[3]-r[0])*(r[4]-r[1]) for r in o)):
                if any(intersects(r,o) for r in opts for o in obstacles+[r for _,r in rails]):continue
                if any(segment_hits(u,v,r,rad) for r in opts for u,v,rad in wires):continue
                rails.extend((f'{name}-{j}',r) for j,r in enumerate(opts));break
            else:errors.append(f'{name}: nessuna coppia di guide laterali libera; modifica quota o posizione.')
        return rails,errors
