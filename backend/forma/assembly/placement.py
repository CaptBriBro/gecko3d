"""Bounded orthogonal, single-plane placement; no LLM, no inferred topology."""
from collections import defaultdict
from math import ceil, hypot
from ..services.package_layout import PackageLayoutService
from ..services.collisions import CollisionService
from .ports import PortPlacement

class PlacementEngine:
    def __init__(self,layout):self.layout=layout
    @staticmethod
    def bounds(items,components,margin=0):
        rectangles=[CollisionService.envelope(i,components[i.component_id],0) for i in items]
        return (min(r[0] for r in rectangles)-margin,min(r[1] for r in rectangles)-margin,max(r[3] for r in rectangles)+margin,max(r[4] for r in rectangles)+margin)
    @staticmethod
    def overlaps(a,b,gap):
        return a[0]<b[2]+gap-1e-8 and a[2]+gap>b[0]+1e-8 and a[1]<b[3]+gap-1e-8 and a[3]+gap>b[1]+1e-8
    @staticmethod
    def move(i,x,y,rotation=None):
        return i.model_copy(update={'x':round(x,6),'y':round(y,6),'rotation':i.rotation if rotation is None else rotation})
    def pack(self,units,components,gap,columns,rotate=False,grid=None):
        """Place rigid units, keeping locked units fixed; try rows/columns deterministically."""
        boxes=[];result=[];todo=[]
        for items,margin,unit_grid in units:
            b=self.bounds(items,components,margin)
            if any(i.placement_locked for i in items):boxes.append(b);result.extend(items)
            else:todo.append((items,margin,unit_grid,b))
        max_w=max((b[2]-b[0] for _,_,_,b in todo),default=1);max_l=max((b[3]-b[1] for _,_,_,b in todo),default=1)
        origin_x=min([0]+[b[0] for b in boxes]);origin_y=min([0]+[b[1] for b in boxes]);
        def snap(v,p):return ceil((v-1e-9)/p)*p if p else v
        for index,(items,margin,unit_grid,b) in enumerate(todo):
            width,length=b[2]-b[0],b[3]-b[1]
            # Preserve the unit's internal relative coordinates and terminal mapping.
            pitch=unit_grid or grid
            x=origin_x+(index%columns)*(max_w+gap);y=origin_y+(index//columns)*(max_l+gap)
            dx=snap(x-b[0],pitch);dy=snap(y-b[1],pitch)
            for _ in range(len(boxes)+2):
                candidate=(b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy)
                hits=[r for r in boxes if self.overlaps(candidate,r,gap)]
                if not hits:break
                dx=snap(max(r[2] for r in hits)+gap-b[0],pitch)
            boxes.append((b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy));result.extend(self.move(i,i.x+dx,i.y+dy) for i in items)
        return result
    def arrange(self,p,settings,style):
        cs={c.id:c for c in p.components};groups=defaultdict(list)
        for i in p.instances:
            key=PackageLayoutService.key(i) if p.package_mode else (('carrier','common') if p.method!='jumper' else ('module',i.id))
            groups[key].append(i)
        # Sort by connected degree or size; input order is a stable tie breaker.
        degree=defaultdict(int)
        for n in p.nets:
            for e in n.endpoints:degree[e.instance_id]+=len(n.endpoints)-1
        pairs=list(groups.items())
        if style=='wiring':pairs.sort(key=lambda kv:-sum(degree[i.id] for i in kv[1]))
        elif style=='compact':pairs.sort(key=lambda kv:-sum(cs[i.component_id].width*cs[i.component_id].length for i in kv[1]))
        elif style=='ports':pairs.sort(key=lambda kv:-sum(len(cs[i.component_id].ports) for i in kv[1]))
        units=[]
        for key,members in pairs:
            carrier=key[0]=='carrier';method=members[0].carrier_method if p.package_mode and carrier else p.method
            pitch=p.layout.perf_pitch if carrier and method=='perfboard' else None
            arranged=[]
            for i in members:
                c=cs[i.component_id];rot=i.rotation
                if settings.allow_rotate and not i.placement_locked and not c.ports and style=='compact' and c.length>c.width:rot=90
                # Millefori placement uses multiples of pitch; incompatible local pin coordinates remain diagnostics.
                x,y=i.x,i.y
                if pitch and not i.placement_locked:x,y=round(x/pitch)*pitch,round(y/pitch)*pitch
                arranged.append(self.move(i,x,y,rot))
            if carrier:
                cols=max(1,ceil(len(arranged)**.5)) if style=='compact' else (1 if style=='ports' else len(arranged))
                arranged=self.pack([([i],0,pitch) for i in arranged],cs,settings.gap,cols)
            # Reserve board margin plus worst supported pad radius and routing clearance.
            margin=max(p.layout.board_margin,max([p.layout.pad_diameter]+[max(q.width,q.length) for i in arranged for q in (cs[i.component_id].footprint.pads if cs[i.component_id].footprint else [])])/2+p.layout.clearance+p.layout.track_width/2) if carrier else 0
            if pitch:margin+=pitch
            units.append((arranged,margin,pitch))
        # Non-package common carrier already packed locally, avoid extra translation of locked components.
        if not p.package_mode and p.method!='jumper':out=units[0][0] if units else []
        else:out=self.pack(units,cs,settings.gap,max(1,ceil(len(units)**.5)) if style=='compact' else (1 if style=='ports' else len(units)))
        mapped={i.id:i for i in out}
        return p.model_copy(update={'instances':[mapped[i.id] for i in p.instances]})
    def stack(self,p,settings,style):
        """Stack rigid carrier groups, preserving their internal XY and electrical topology."""
        if not p.package_mode:return p
        groups=defaultdict(list)
        for i in p.instances:groups[PackageLayoutService.key(i)].append(i)
        if len(groups)<2:return p
        # Any locked member fixes its whole physical unit; do not move that unit in XYZ.
        pkg=PackageLayoutService(self.layout);units=[];fixed=[];cs={c.id:c for c in p.components}
        for key,members in groups.items():
            r=self.layout.plan(pkg.subproject(p,key,members));b=r.bounds
            if not b:continue
            bottom=r.board.bottom_z if r.board else r.mounting_z
            for c in r.connections:
                if c.kind=='soldered_wire' and c.points:bottom=min(bottom,min(v[2] for v in c.points)-p.layout.wire_diameter/2)
            item=(key,members,b,bottom,r.max_z)
            (fixed if any(i.placement_locked for i in members) else units).append(item)
        units.sort(key=lambda t:(-(t[2][2]-t[2][0])*(t[2][3]-t[2][1]),t[0]))
        # Largest footprint below. An alternate stagger exposes terminals and reduces cable obstructions.
        if not units:return p
        anchor=(fixed or units)[0][2];cx=(anchor[0]+anchor[2])/2;cy=(anchor[1]+anchor[3])/2
        ceiling=max((t[4]+t[1][0].elevation for t in fixed),default=0);out={i.id:i for _,members,*_ in fixed for i in members}
        for idx,(key,members,b,bottom,top) in enumerate(units):
            dx=cx-(b[0]+b[2])/2;dy=cy-(b[1]+b[3])/2
            if style=='stagger' and idx%2:dx+=(b[2]-b[0])*.25
            if key[0]=='carrier' and members[0].carrier_method=='perfboard':
                g=p.layout.perf_pitch;dx=round(dx/g)*g;dy=round(dy/g)*g
            elevation=max(0,ceiling+settings.vertical_gap-bottom) if ceiling else 0
            if elevation>500:return p
            for i in members:out[i.id]=self.move(i,i.x+dx,i.y+dy).model_copy(update={'elevation':round(elevation,6)})
            ceiling=top+elevation
        return p.model_copy(update={'instances':[out[i.id] for i in p.instances]})
    def port_metrics(self,p,plan):
        if not plan.bounds:return 0,0,[]
        cs={c.id:c for c in p.components};z=lambda i:plan.mounting_by_instance.get(i.id,plan.mounting_z);gap=0;blocked=0;warnings=[]
        x0,y0,x1,y1=plan.bounds;m=p.enclosure.clearance;bounds=(x0-m,y0-m,x1+m,y1+m)
        for i in p.instances:
            for port in cs[i.component_id].ports:
                if port.name in i.internal_ports:continue
                placed=PortPlacement.place(i,cs[i.component_id],port,z(i));_,_,g=placed.opening(bounds,p.enclosure.wall,m);gap+=max(0,g)
                corridor=placed.access_bounds(bounds,m)
                if any(j.id!=i.id and CollisionService.overlaps(corridor,CollisionService.envelope(j,cs[j.component_id],z(j))) for j in p.instances):blocked+=1;warnings.append(f'{i.label}/{port.name}: corridoio di accesso ostruito.')
                if g>3:warnings.append(f'{i.label}/{port.name}: arretramento {g:.1f} mm, verificare innesto del cavo.')
        return round(gap,3),blocked,warnings
