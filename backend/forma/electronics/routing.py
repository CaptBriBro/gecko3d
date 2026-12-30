"""Bounded orthogonal single-layer router. No vias or production claims.
Uses geometric clearance checks against other pads/traces, with exact endpoints.
"""
from heapq import heappop, heappush
from math import ceil, floor, hypot
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
from shapely.prepared import prep

class CopperRouter:
    def __init__(self, board, settings, pads):
        self.board=board; self.settings=settings; self.pads=pads; self.traces=[]
        self.step=.5
        self.max_nodes=6000
        self.remaining_nodes=40000

    @staticmethod
    def clean(points):
        result=[]
        for p in points:
            if result and p==result[-1]: continue
            if len(result)>1:
                a,b=result[-2:];cross=(b[0]-a[0])*(p[1]-b[1])-(b[1]-a[1])*(p[0]-b[0])
                dot=(b[0]-a[0])*(p[0]-b[0])+(b[1]-a[1])*(p[1]-b[1])
                if abs(cross)<1e-8 and dot>=0: result.pop()
            result.append(p)
        return result

    def route(self, start, end, net_id):
        s=self.settings; margin=s.track_width/2+s.clearance
        b=self.board
        region=box(b.xmin+margin,b.ymin+margin,b.xmax-margin,b.ymax-margin)
        obstacles=[Point(p.x,p.y).buffer((s.pad_diameter/2+margin)*1.002,quad_segs=32) for p in self.pads if p.net_id!=net_id]
        obstacles += [LineString(points).buffer((s.track_width+s.clearance)*1.002,quad_segs=32) for n,points in self.traces if n!=net_id]
        blocked=prep(unary_union(obstacles)) if obstacles else None
        def allowed(a,b):
            if a==b:return region.covers(Point(*a)) and not (blocked and blocked.intersects(Point(*a)))
            l=LineString([a,b]);return region.covers(l) and not (blocked and blocked.intersects(l))
        a=(start.x,start.y);z=(end.x,end.y)
        if a==z:return None
        for candidate in [[a,z],[a,(a[0],z[1]),z],[a,(z[0],a[1]),z]]:
            if len(candidate)==2 and a[0]!=z[0] and a[1]!=z[1]:continue
            if all(allowed(x,y) for x,y in zip(candidate,candidate[1:])):
                return self._record(net_id,self.clean(candidate))
        step=self.step
        xmin=ceil((b.xmin+margin)/step);xmax=floor((b.xmax-margin)/step)
        ymin=ceil((b.ymin+margin)/step);ymax=floor((b.ymax-margin)/step)
        if (xmax-xmin+1)*(ymax-ymin+1)>160000:return None
        def xy(n):return (n[0]*step,n[1]*step)
        def nearby(p):
            ix,iy=round(p[0]/step),round(p[1]/step)
            result={}
            for i in range(ix-2,ix+3):
                for j in range(iy-2,iy+3):
                    if not(xmin<=i<=xmax and ymin<=j<=ymax):continue
                    q=xy((i,j))
                    for path in [[p,(q[0],p[1]),q],[p,(p[0],q[1]),q]]:
                        if all(allowed(a,b) for a,b in zip(path,path[1:])):
                            result[(i,j)]=self.clean(path);break
            return result
        starts=nearby(a);ends=nearby(z)
        if not starts or not ends:return None
        queue=[];cost={};parent={}
        def h(n):p=xy(n);return abs(p[0]-z[0])+abs(p[1]-z[1])
        for node,path in starts.items():
            g=sum(hypot(v[0]-u[0],v[1]-u[1]) for u,v in zip(path,path[1:]));cost[node]=g;parent[node]=None;heappush(queue,(g+h(node),g,node))
        count=0
        while queue and count<self.max_nodes and self.remaining_nodes>0:
            _,g,n=heappop(queue)
            if g!=cost[n]:continue
            count+=1;self.remaining_nodes-=1
            if n in ends:
                chain=[n]
                while parent[chain[-1]] is not None:chain.append(parent[chain[-1]])
                chain.reverse();result=starts[chain[0]]+[xy(v) for v in chain[1:]]+list(reversed(ends[n]))[1:]
                return self._record(net_id,self.clean(result))
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                q=(n[0]+dx,n[1]+dy)
                if not(xmin<=q[0]<=xmax and ymin<=q[1]<=ymax) or g+step>=cost.get(q,float('inf')):continue
                if not allowed(xy(n),xy(q)):continue
                cost[q]=g+step;parent[q]=n;heappush(queue,(g+step+h(q),g+step,q))
        return None

    def _record(self, net_id, path):
        if len(path)<2:return None
        self.traces.append((net_id,path));return path
