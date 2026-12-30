"""Deterministic polygonal curved-leaf design, conservative planar envelopes.

This is not a contact solver. Swept constraints use a finite grid with a
motion-bound reserve; assembled solid checks remain separate.
"""
import math
from functools import lru_cache
from shapely.geometry import Point, LineString, Polygon
from shapely.affinity import rotate, translate
from shapely.ops import unary_union


def _pose(profile, pr, theta):
    return translate(rotate(profile,theta,origin=(0,0),use_radians=True),xoff=pr)


def _area(profile, pr, theta, n, opening):
    world=_pose(profile,pr,theta)
    return opening.difference(unary_union([rotate(world,360*j/n,origin=(0,0)) for j in range(n)])).area


@lru_cache(maxsize=32)
def curved_profile(n,a,dr,pr,d,q,swing):
    """Return immutable local leaf vertices. Reject infeasible geometry.

    Search closed sectors, connect to the two-hole root, trim against swept
    outer/neighbor pin envelopes. Keep a single hole-free profile and full
    material around both local bores. Rank by residual and sampled monotonicity.
    """
    samples=96
    # Bound distance to the closest angular sample using the maximum radius
    # in the moving frame. Reserve extra stock for polygon simplification.
    delta=swing/(2*samples)
    reserve=2*(dr+pr)*math.sin(delta/2)+.12
    outer=Point(0,0).buffer(dr-reserve,quad_segs=96)
    opening=Point(0,0).buffer(a,quad_segs=96)
    open_guard=Point(0,0).buffer(a+.16,quad_segs=96)
    base=LineString([(0,0),(0,d)]).buffer(q+.65,quad_segs=12)
    required=base.buffer(-.08)
    feasible=translate(outer.difference(open_guard),xoff=-pr)
    for k in range(samples+1):
        feasible=feasible.intersection(rotate(translate(outer,xoff=-pr),-swing*k/samples,origin=(0,0),use_radians=True))
    obstacles=[]
    for j in range(1,n):
        alpha=j*2*math.pi/n;dx=pr*(math.cos(alpha)-1);dy=pr*math.sin(alpha)
        piv=[];fol=[]
        for k in range(samples+1):
            theta=swing*k/samples
            xx=dx*math.cos(theta)+dy*math.sin(theta);yy=-dx*math.sin(theta)+dy*math.cos(theta)
            piv.append((xx,yy));fol.append((xx-d*math.sin(alpha),yy+d*math.cos(alpha)))
        obstacles += [LineString(piv).buffer(q+.7+reserve,quad_segs=12),LineString(fol).buffer(q+.55+reserve,quad_segs=12)]
    feasible=feasible.difference(unary_union(obstacles))
    if not feasible.covers(required):raise ValueError('Lamella curva: spazio insufficiente attorno ai due fori; modifica diametri o corsa')
    best=None
    # Closed sectors overlapping their neighbors. Search is deterministic.
    for offset in range(0,91,5):
        rad=math.radians(offset);half=math.pi/n*1.5
        sector=Polygon([(0,0)]+[(a*math.cos(rad-half+2*half*k/48),a*math.sin(rad-half+2*half*k/48)) for k in range(49)]).buffer(.4)
        target=rotate(translate(sector,xoff=-pr),-swing,origin=(0,0),use_radians=True)
        trial=unary_union([base,target]).convex_hull.intersection(feasible)
        if trial.geom_type!='Polygon':
            polys=[v for v in getattr(trial,'geoms',[]) if v.geom_type=='Polygon']
            if not polys:continue
            trial=max(polys,key=lambda v:v.intersection(base).area)
        trial=trial.buffer(-.35).buffer(.35).simplify(.035,preserve_topology=True)
        if trial.geom_type!='Polygon' or trial.interiors or not trial.is_valid or not trial.covers(required):continue
        # No silently discarded inner rings; verify the simplified contour.
        if trial.difference(feasible.buffer(.04)).area>1e-6:continue
        values=[_area(trial,pr,swing*k/20,n,opening) for k in range(21)]
        if values[0]<opening.area-.01 or any(b>a0+.05 for a0,b in zip(values,values[1:])):continue
        key=(round(values[-1],4),sum(values),trial.area,offset)
        if best is None or key<best[0]:best=(key,trial)
    if best is None:raise ValueError('Nessuna lamella curva compatibile con queste quote; usare profilo classico o cambiare parametri')
    return tuple((float(x),float(y)) for x,y in list(best[1].exterior.coords)[:-1])
