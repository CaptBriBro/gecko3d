"""Deterministic projected aperture patterns shared by planar CAD and voxel meshes.
Inputs are millimetres. Keepouts and web spacing are measured in the projection plane.
"""
import math
import numpy as np
from shapely.geometry import Polygon, Point, box
from shapely.affinity import rotate, translate
MAX_CELLS=1200
MAX_HOLES=180

def generate_cells(o):
    """Complete cells only; two pitch zones separated by a full protected web."""
    from scipy.spatial import Voronoi
    w,h=o.width_mm,o.height_mm; b=o.border_mm; web=o.web_mm
    zones=[(-w/2+b,w/2-b,o.pitch_mm)] if o.pitch_right_mm is None else [(-w/2+b,-web/2,o.pitch_mm),(web/2,w/2-b,o.pitch_right_mm)]
    keep=[(Point(*k.center_mm),k.radius_mm+o.voxel_mm*2) for k in o.keepouts]
    out=[];budget=0
    for left,right,p in zones:
        if right<=left:continue
        region=box(left,-h/2+b,right,h/2-b);cx=(left+right)/2
        reach=math.ceil(math.hypot(right-left,h)/p)+3
        budget+=(2*reach+1)**2*(2 if o.pattern=='triangle' else 1)
        if budget>MAX_CELLS:raise ValueError('Troppe celle candidate: aumentare il passo')
        dy=p*math.sqrt(3)/2 if o.pattern in ('hex','triangle','voronoi') else p
        raw=[];seeds=[];rng=np.random.default_rng(o.seed)
        for j in range(-reach,reach+1):
            for i in range(-reach,reach+1):
                x=i*p+(p/2 if o.pattern in ('hex','triangle','voronoi') and j%2 else 0);y=j*dy
                r=(p-web)/2
                if o.pattern=='round':raw.append(Point(x,y).buffer(r,quad_segs=16))
                elif o.pattern in ('square','diamond'):raw.append(rotate(box(x-r,y-r,x+r,y+r),45 if o.pattern=='diamond' else 0,origin=(x,y)))
                elif o.pattern=='hex':raw.append(Polygon([(x+2*r/math.sqrt(3)*math.cos(math.radians(30+k*60)),y+2*r/math.sqrt(3)*math.sin(math.radians(30+k*60))) for k in range(6)]))
                elif o.pattern=='triangle':
                    # Tiling: adjacent rows offset by p/2, each parallelogram has two triangles.
                    for pts in [[(x,y),(x+p,y),(x+p/2,y+dy)],[(x+p,y),(x+1.5*p,y+dy),(x+p/2,y+dy)]]:raw.append(Polygon(pts).buffer(-web/2,join_style=2))
                else:seeds.append((x+rng.uniform(-.17,.17)*p,y+rng.uniform(-.17,.17)*p))
        if seeds:
            v=Voronoi(seeds)
            raw=[Polygon(v.vertices[r]).buffer(-web/2,join_style=2) for r in v.regions if len(r)>=3 and -1 not in r]
        # Diamond rotates the entire lattice, not just individual apertures.
        for poly in raw:
            if poly.is_empty or not poly.is_valid:continue
            if o.pattern=='diamond':
                c=poly.centroid;poly=translate(poly,-c.x,-c.y);a=math.pi/4
                poly=translate(poly,c.x*math.cos(a)-c.y*math.sin(a),c.x*math.sin(a)+c.y*math.cos(a))
            poly=translate(rotate(poly,o.angle_deg,origin=(0,0)),cx,0)
            if not region.covers(poly) or any(poly.distance(k)<radius-1e-9 for k,radius in keep):continue
            out.append(poly)
            if len(out)>MAX_HOLES:raise ValueError('Troppe aperture')
    return out

