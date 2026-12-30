"""Conservative 3D envelope and orthogonal cable planning for stacked packages."""
from math import dist


def intersects(a,b,clearance=0):
    return all(min(a[k+3]+clearance,b[k+3])-max(a[k]-clearance,b[k])>1e-7 for k in range(3))


def segment_hits(a,b,box,radius=0):
    """Segment vs expanded AABB (conservative for cylindrical cables)."""
    lo,hi=0.,1.
    for k in range(3):
        low,high=box[k]-radius,box[k+3]+radius;d=b[k]-a[k]
        if abs(d)<1e-10:
            if a[k]<low or a[k]>high:return False
        else:
            u,v=sorted(((low-a[k])/d,(high-a[k])/d));lo=max(lo,u);hi=min(hi,v)
            if lo>hi:return False
    return True


def segment_box(a,b,r=0):
    return tuple(min(x,y)-r for x,y in zip(a,b))+tuple(max(x,y)+r for x,y in zip(a,b))


class SpatialCableRouter:
    def __init__(self, obstacles,bounds,radius):
        self.obstacles=obstacles;self.bounds=bounds;self.r=radius;self.wires=[]
    def route(self,a,b,source,target,net):
        r=self.r;clear=r+.35
        # Terminal height is a declared/estimated top exit; only its own body is exempt at the endpoint.
        aa=(a[0],a[1],a[2]+clear);bb=(b[0],b[1],b[2]+clear)
        x0,y0,x1,y1=self.bounds
        options=[]
        for lane in range(1,5):
            off=clear+lane*(2*r+.5)
            for axis,v in [(0,x0-off),(0,x1+off),(1,y0-off),(1,y1+off)]:
                k=1-axis
                for h in (0,clear,2*clear):
                    for h2 in (0,clear,2*clear):
                        p=list(aa);p[2]+=h;q=list(bb);q[2]+=h2
                        u=p.copy();u[axis]=v;w=q.copy();w[axis]=v
                        for order in (0,1):
                            t=u.copy();t[k]=w[k] if order==0 else t[k];t[2]=u[2] if order==0 else w[2]
                            path=[a,aa,tuple(p),tuple(u),tuple(t),tuple(w),tuple(q),bb,b]
                            path=[v for i,v in enumerate(path) if not i or v!=path[i-1]]
                            options.append(path)
        for path in sorted(options,key=lambda p:sum(dist(u,v) for u,v in zip(p,p[1:]))):
            ok=True
            for idx,(u,v) in enumerate(zip(path,path[1:])):
                for name,box in self.obstacles:
                    if (idx==0 and name==source) or (idx==len(path)-2 and name==target):continue
                    if segment_hits(u,v,box,r):ok=False;break
                if not ok:break
                for wire_net,box in self.wires:
                    if wire_net!=net and segment_hits(u,v,box,r):ok=False;break
                if not ok:break
            if ok:
                self.wires.extend((net,segment_box(u,v,r)) for u,v in zip(path,path[1:]));return path
        return []
