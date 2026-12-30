"""Local numerical solver. Rank is a local linearized DOF estimate, not a global proof."""
import numpy as np
from scipy.optimize import least_squares
from shapely.geometry import Polygon
from ..domain.sketch import SketchConstraint

TOL=1e-6

def solve_polygon(points, constraints):
    seed=np.asarray(points,dtype=float)
    if seed.ndim!=2 or seed.shape[1]!=2 or not 3<=len(seed)<=32 or not np.isfinite(seed).all() or np.max(np.abs(seed))>10000:
        raise ValueError('Sketch vincolato: 3–32 vertici finiti entro ±10000 mm')
    if len(constraints)>96: raise ValueError('Troppi vincoli')
    cs=[SketchConstraint.model_validate(c) for c in constraints]
    n=len(seed)
    if any(c.a>=n or (c.b is not None and c.b>=n) for c in cs): raise ValueError('Indice fuori profilo')
    def residual(x):
        p=x.reshape((-1,2)); e=np.roll(p,-1,axis=0)-p
        lens=np.linalg.norm(e,axis=1); out=[]
        for c in cs:
            a,b=c.a,c.b; k=c.kind
            if k=='fix': out.extend(p[a]-c.point)
            elif k=='horizontal': out.append(e[a,1])
            elif k=='vertical': out.append(e[a,0])
            elif k=='length': out.append(lens[a]-c.value)
            elif k=='distance': out.append(np.linalg.norm(p[b]-p[a])-c.value)
            elif k=='equal': out.append(lens[a]-lens[b])
            else:
                u=e[a]/max(lens[a],1e-12); v=e[b]/max(lens[b],1e-12)
                dot=float(u@v); cross=float(u[0]*v[1]-u[1]*v[0])
                if k=='parallel': out.append(cross)
                elif k=='perpendicular': out.append(dot)
                else:
                    theta=np.deg2rad(c.value)
                    out.extend((dot-np.cos(theta),cross-np.sin(theta)))
        return np.asarray(out)
    if cs:
        result=least_squares(residual,seed.ravel(),bounds=(-10000,10000),max_nfev=300,ftol=1e-11,xtol=1e-11,gtol=1e-11)
        solved=result.x.reshape((-1,2)); err=float(np.max(np.abs(residual(result.x))))
        if not result.success or err>TOL: raise ValueError(f'Vincoli non risolti: residuo {err:.6g}; incompatibilità o mancata convergenza')
        rank=int(np.linalg.matrix_rank(result.jac,tol=1e-7))
    else: solved=seed; err=0.; rank=0
    polygon=Polygon(solved)
    if not polygon.is_valid or polygon.area<1e-8 or min(np.linalg.norm(np.roll(solved,-1,axis=0)-solved,axis=1))<TOL:
        raise ValueError('Profilo risolto degenere o auto-intersecante')
    return dict(points=solved.tolist(),degrees_of_freedom=2*n-rank,rank=rank,max_residual=err,fully_constrained=rank==2*n)

def resolved_points(profile):
    return solve_polygon(profile.points,profile.constraints)['points'] if profile.constraints else profile.points
