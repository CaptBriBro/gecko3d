"""Bounded cubic Bezier wall approximation. Distances use the shared sampled centreline.
All strips interpolate the SAME offset vertices so entrance witnesses and cuts agree.
"""
from bisect import bisect_right
from functools import lru_cache
from math import hypot, isfinite
from shapely.geometry import LineString, Polygon

TOL=.04
MAX_SEGMENTS=128

def _lerp(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def _point(p,t):
    a,b,c=(_lerp(p[i],p[i+1],t) for i in range(3))
    return _lerp(_lerp(a,b,t),_lerp(b,c,t),t)
def _normal(p,t):
    u=1-t
    d=tuple(3*(u*u*(p[1][k]-p[0][k])+2*u*t*(p[2][k]-p[1][k])+t*t*(p[3][k]-p[2][k])) for k in range(2))
    speed=hypot(*d)
    if speed<1e-5:raise ValueError('Spline con tangente nulla')
    return (-d[1]/speed,d[0]/speed)
def _dist_line(p,a,b):
    d=hypot(b[0]-a[0],b[1]-a[1])
    if d<1e-8:return hypot(p[0]-a[0],p[1]-a[1])
    return abs((b[0]-a[0])*(a[1]-p[1])-(a[0]-p[0])*(b[1]-a[1]))/d

@lru_cache(maxsize=128)
def samples(p,half):
    if not all(isfinite(x) and abs(x)<=1000 for q in p for x in q):raise ValueError('Punti spline non validi')
    # Reject cusps and excessive curvature on a denser grid than the wall tessellation.
    for i in range(257):
        t=i/256;u=1-t
        d=tuple(3*(u*u*(p[1][k]-p[0][k])+2*u*t*(p[2][k]-p[1][k])+t*t*(p[3][k]-p[2][k])) for k in range(2))
        dd=tuple(6*(u*(p[2][k]-2*p[1][k]+p[0][k])+t*(p[3][k]-2*p[2][k]+p[1][k])) for k in range(2))
        speed=hypot(*d);cross=abs(d[0]*dd[1]-d[1]*dd[0])
        if speed<1e-5 or (cross and speed**3/cross<=half+.1):raise ValueError('Spline con cuspide o raggio insufficiente per lo spessore')
    ts=[0.]
    def split(q,a,b,depth=0):
        chord=hypot(q[3][0]-q[0][0],q[3][1]-q[0][1]); poly=sum(hypot(q[i+1][0]-q[i][0],q[i+1][1]-q[i][1]) for i in range(3))
        if max(_dist_line(q[1],q[0],q[3]),_dist_line(q[2],q[0],q[3]),poly-chord)<=TOL and chord<=4:
            ts.append(b)
            if len(ts)>MAX_SEGMENTS+1:raise ValueError('Spline troppo complessa (128 segmenti)')
            return
        if depth>=14:raise ValueError('Spline degenere')
        x,y,z=(_lerp(q[i],q[i+1],.5) for i in range(3));l,r=_lerp(x,y,.5),_lerp(y,z,.5);m=_lerp(l,r,.5);mid=(a+b)/2
        split((q[0],x,l,m),a,mid,depth+1);split((m,r,z,q[3]),mid,b,depth+1)
    split(p,0.,1.)
    pts=[_point(p,t) for t in ts];normals=[_normal(p,t) for t in ts]; ds=[0.]
    if not LineString(pts).is_simple:raise ValueError('Spline auto-intersecante')
    for a,b in zip(pts,pts[1:]):
        d=hypot(b[0]-a[0],b[1]-a[1])
        if d<1e-7:raise ValueError('Spline degenere')
        ds.append(ds[-1]+d)
    return tuple(ds),tuple(pts),tuple(normals)

def length(w):return samples(w.points,w.thickness/2+.02)[0][-1]

def strip(w,a,b,half):
    ds,pts,normals=samples(w.points,w.thickness/2+.02)
    if not 0<=a<b<=ds[-1]+1e-8:raise ValueError('Intervallo spline non valido')
    b=min(b,ds[-1]); cuts=[a,*[s for s in ds if a+1e-9<s<b-1e-9],b]
    def edge(d,sign):
        i=min(len(ds)-2,bisect_right(ds,d)-1);t=(d-ds[i])/(ds[i+1]-ds[i]);
        ends=[tuple(pts[j][k]+sign*half*normals[j][k] for k in range(2)) for j in (i,i+1)]
        return _lerp(*ends,t)
    poly=[edge(d,-1) for d in cuts]+[edge(d,1) for d in reversed(cuts)]
    if not Polygon(poly).is_valid or Polygon(poly).area<1e-8:raise ValueError('Contorno spline non valido o auto-intersecante')
    return dict(kind='polygon',points=poly)
