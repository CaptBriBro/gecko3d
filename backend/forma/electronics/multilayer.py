"""Bounded two-layer routing; all coordinates in mm, Z-up. No global mutable state."""
from heapq import heappop, heappush
from math import ceil, floor, hypot
from shapely.geometry import Point, LineString, box
from shapely.affinity import rotate, translate
from shapely.ops import unary_union
from shapely.prepared import prep

LAYERS=('F.Cu','B.Cu')

def pad_shape(p):
    w,l=p.width,p.length
    if p.shape=='circle' and abs(w-l)<1e-6:
        return Point(p.x,p.y).buffer(w/2,quad_segs=32)
    # Conservative rectangular envelope for unsupported shapes.
    return translate(rotate(box(-w/2,-l/2,w/2,l/2),p.rotation,origin=(0,0)),p.x,p.y)

def route_parts(points):
    """Split grid path into layer segments and physical vias."""
    tracks=[];vias=[]
    for a,b in zip(points,points[1:]):
        if a[2]!=b[2]:
            if a[:2]!=b[:2]:raise ValueError('Invalid layer transition')
            vias.append(a[:2]);continue
        if a[:2]==b[:2]:continue
        if tracks and tracks[-1][0]==a[2] and tracks[-1][1][-1]==a[:2]:tracks[-1][1].append(b[:2])
        else:tracks.append((a[2],[a[:2],b[:2]]))
    return tracks,vias

class MultilayerRouter:
    def __init__(self,board,settings,pads):
        self.board=board;self.s=settings;self.pads=pads;self.tracks=[];self.vias=[]
        self.shapes=[(p,pad_shape(p)) for p in pads];self.step=.5;self.remaining=70000
        self.layers=LAYERS[:settings.pcb_layers]
    def route(self,start,end,net):
        s=self.s;b=self.board;tw=s.track_width/2;vr=s.via_diameter/2;eps=.002
        outline=box(b.xmin,b.ymin,b.xmax,b.ymax)
        region=outline.buffer(-(tw+s.clearance));via_region=outline.buffer(-(vr+s.clearance))
        if region.is_empty:return None
        blocked={};via_block=[]
        for layer in self.layers:
            foreign=[g for p,g in self.shapes if layer in p.layers and p.net_id!=net]
            foreign += [LineString(pts).buffer(s.track_width/2,quad_segs=32) for n,l,pts in self.tracks if n!=net and l==layer]
            foreign += [Point(*xy).buffer(vr,quad_segs=32) for n,xy in self.vias if n!=net]
            blocked[layer]=prep(unary_union([g.buffer(tw+s.clearance+eps,quad_segs=32) for g in foreign])) if foreign else None
            via_block.extend(g.buffer(vr+s.clearance+eps,quad_segs=32) for g in foreign)
        # Do not drill through any pad or existing via, even on the same net.
        via_block.extend(g.buffer(vr+s.clearance+eps,quad_segs=32) for _,g in self.shapes)
        via_block.extend(Point(*xy).buffer(s.via_diameter+s.clearance+eps,quad_segs=32) for _,xy in self.vias)
        vb=prep(unary_union(via_block)) if via_block else None
        def allowed(a,z,layer):
            g=Point(*a) if a==z else LineString([a,z]);return region.covers(g) and not(blocked[layer] and blocked[layer].intersects(g))
        def via_ok(p):
            g=Point(*p);return via_region.covers(g) and not(vb and vb.intersects(g))
        a=(start.x,start.y);z=(end.x,end.y)
        if a==z:return None
        starts_layers=[l for l in self.layers if l in start.layers];ends_layers=[l for l in self.layers if l in end.layers]
        if not starts_layers or not ends_layers:return None
        for l in starts_layers:
            if l not in ends_layers:continue
            for path in ([a,(a[0],z[1]),z],[a,(z[0],a[1]),z]):
                if all(allowed(x,y,l) for x,y in zip(path,path[1:])):return self.record(net,[(*p,l) for p in path])
        step=self.step;x0,y0,x1,y1=region.bounds
        lo=(ceil(x0/step),ceil(y0/step));hi=(floor(x1/step),floor(y1/step))
        if (hi[0]-lo[0]+1)*(hi[1]-lo[1]+1)*len(self.layers)>240000:return None
        def inside(i,j):return lo[0]<=i<=hi[0] and lo[1]<=j<=hi[1]
        def xy(n):return (n[0]*step,n[1]*step)
        def nearby(p,layers):
            result={};ix,iy=round(p[0]/step),round(p[1]/step)
            for i in range(ix-2,ix+3):
                for j in range(iy-2,iy+3):
                    if not inside(i,j):continue
                    q=xy((i,j))
                    for l in layers:
                        for path in ([p,(q[0],p[1]),q],[p,(p[0],q[1]),q]):
                            if all(allowed(u,v,l) for u,v in zip(path,path[1:])):result[i,j,l]=[(*u,l) for u in path];break
            return result
        starts=nearby(a,starts_layers);ends=nearby(z,ends_layers)
        queue=[];cost={};parent={}
        def h(n):return abs(n[0]*step-z[0])+abs(n[1]*step-z[1])
        for n,path in starts.items():
            g=sum(hypot(v[0]-u[0],v[1]-u[1]) for u,v in zip(path,path[1:]));cost[n]=g;parent[n]=None;heappush(queue,(g+h(n),g,n))
        count=0
        while queue and count<18000 and self.remaining:
            _,g,n=heappop(queue)
            if g!=cost[n]:continue
            count+=1;self.remaining-=1
            if n in ends:
                chain=[n]
                while parent[chain[-1]] is not None:chain.append(parent[chain[-1]])
                chain.reverse();return self.record(net,starts[chain[0]]+[(*xy(v),v[2]) for v in chain[1:]]+list(reversed(ends[n]))[1:])
            neighbors=[]
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(n[0]+dx,n[1]+dy,n[2])
                if inside(*q[:2]) and allowed(xy(n),xy(q),n[2]):neighbors.append((q,step))
            if len(self.layers)==2 and via_ok(xy(n)):neighbors.append(((n[0],n[1],self.layers[1-self.layers.index(n[2])]),3.0))
            for q,c in neighbors:
                if g+c>=cost.get(q,float('inf')):continue
                cost[q]=g+c;parent[q]=n;heappush(queue,(g+c+h(q),g+c,q))
        return None
    def record(self,net,points):
        clean=[]
        for p in points:
            if clean and p==clean[-1]:continue
            if len(clean)>1 and clean[-2][2]==clean[-1][2]==p[2]:
                a,b=clean[-2:];cross=(b[0]-a[0])*(p[1]-b[1])-(b[1]-a[1])*(p[0]-b[0]);dot=(b[0]-a[0])*(p[0]-b[0])+(b[1]-a[1])*(p[1]-b[1])
                if abs(cross)<1e-8 and dot>=0:clean.pop()
            clean.append(p)
        tracks,vias=route_parts(clean)
        # Reject self-overlapping drill positions; bounded search may need manual reroute.
        if any(hypot(a[0]-b[0],a[1]-b[1])<self.s.via_diameter+self.s.clearance for i,a in enumerate(vias) for b in vias[i+1:]):return None
        self.tracks.extend((net,l,p) for l,p in tracks);self.vias.extend((net,p) for p in vias)
        return clean
