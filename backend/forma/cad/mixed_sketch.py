"""Local numerical solve, followed by exact circular/linear OCCT wire validation."""
import math
import cadquery as cq
import numpy as np
from scipy.optimize import least_squares
from ..domain.mixed_sketch import (MixedProfile, Segment, Arc, SketchCircle,
    Coincident, Tangent, Fixed, RadiusConstraint, LengthConstraint, MixedSolveResult)

TOL=1e-8

def _wire(entities, plane):
    def vec(p): return plane.toWorldCoords((float(p[0]),float(p[1])))
    edges=[]
    for e in entities:
        if isinstance(e,Segment):
            if math.dist(e.start,e.end)<1e-5: raise ValueError('Segmento degenere')
            edges.append(cq.Edge.makeLine(vec(e.start),vec(e.end)))
        elif isinstance(e,Arc):
            def pt(t):
                a=math.radians(e.start_angle+t*e.sweep)
                return (e.center[0]+e.radius*math.cos(a),e.center[1]+e.radius*math.sin(a))
            edges.append(cq.Edge.makeThreePointArc(vec(pt(0)),vec(pt(.5)),vec(pt(1))))
        else:
            edges.append(cq.Edge.makeCircle(e.radius,vec(e.center),plane.zDir))
    wire=cq.Wire.assembleEdges(edges)
    if not wire.IsClosed() or not wire.isValid(): raise ValueError('Contorno aperto o non valido')
    face=cq.Face.makeFromWires(wire)
    if not face.isValid() or face.Area()<1e-8: raise ValueError('Contorno degenere o auto-intersecante')
    return wire

def solve_mixed(profile):
    profile=MixedProfile.model_validate(profile)
    loops=[profile.entities,*profile.holes]
    es=[e for loop in loops for e in loop]; seed=[]; lo=[]; hi=[]; slots={}
    for e in es:
        i=len(seed)
        if isinstance(e,Segment):
            v=[*e.start,*e.end]; lower=[-10000]*4; upper=[10000]*4
        elif isinstance(e,Arc):
            v=[*e.center,e.radius,math.radians(e.start_angle),math.radians(e.sweep)]
            lower=[-10000,-10000,.001,-20*math.pi,math.radians(.01 if e.sweep>0 else -359.99)]
            upper=[10000,10000,10000,20*math.pi,math.radians(359.99 if e.sweep>0 else -.01)]
        else:
            v=[*e.center,e.radius]; lower=[-10000,-10000,.001]; upper=[10000,10000,10000]
        seed.extend(v);lo.extend(lower);hi.extend(upper);slots[e.id]=(e,slice(i,i+len(v)))
    def data(x,key):
        e,s=slots[key];return e,x[s]
    def point(x,key,p):
        e,v=data(x,key)
        if isinstance(e,Segment): return v[:2] if p=='start' else v[2:]
        if p=='center': return v[:2]
        a=v[3]+(v[4] if p=='end' else 0)
        return v[:2]+v[2]*np.array([np.cos(a),np.sin(a)])
    def direction(x,key,p):
        e,v=data(x,key)
        if isinstance(e,Segment):
            d=v[2:]-v[:2];return d/max(np.linalg.norm(d),1e-12)
        a=v[3]+(v[4] if p=='end' else 0)
        return np.sign(v[4])*np.array([-np.sin(a),np.cos(a)])
    def residual(x):
        out=[]
        for loop in loops:
            if not isinstance(loop[0],SketchCircle):
                for i,e in enumerate(loop):
                    out.extend(point(x,e.id,'end')-point(x,loop[(i+1)%len(loop)].id,'start'))
        for c in profile.constraints:
            if isinstance(c,Coincident): out.extend(point(x,c.a.entity,c.a.point)-point(x,c.b.entity,c.b.point))
            elif isinstance(c,Fixed): out.extend(point(x,c.a.entity,c.a.point)-c.point)
            elif isinstance(c,Tangent): out.extend(direction(x,c.a,'end')-direction(x,c.b,'start'))
            else:
                _,v=data(x,c.a)
                if isinstance(c,RadiusConstraint): out.append(v[2]-c.value)
                elif isinstance(c,LengthConstraint): out.append(np.linalg.norm(v[2:]-v[:2])-c.value)
                else: out.append(v[3]-v[1] if c.kind=='horizontal' else v[2]-v[0])
        return np.asarray(out,dtype=float)
    x=np.asarray(seed,dtype=float);rank=0;err=0.
    if len(residual(x)):
        fit=least_squares(residual,x,bounds=(lo,hi),max_nfev=300,ftol=1e-12,xtol=1e-12,gtol=1e-12)
        x=fit.x;err=float(np.max(np.abs(residual(x))))
        if not fit.success or err>TOL: raise ValueError(f'Vincoli misti non risolti: residuo {err:.6g}; incompatibilità o mancata convergenza')
        rank=int(np.linalg.matrix_rank(fit.jac,tol=1e-7))
    solved=[]
    for e in es:
        _,v=data(x,e.id)
        if isinstance(e,Segment): d=dict(start=v[:2].tolist(),end=v[2:].tolist())
        elif isinstance(e,Arc): d=dict(center=v[:2].tolist(),radius=v[2],start_angle=math.degrees(v[3]),sweep=math.degrees(v[4]))
        else: d=dict(center=v[:2].tolist(),radius=v[2])
        solved.append(type(e).model_validate(dict(id=e.id,kind=e.kind,**d)))
    by_id={e.id:e for e in solved}
    resolved=[[by_id[e.id] for e in loop] for loop in loops]
    _region(resolved,cq.Plane.XY())
    return MixedSolveResult(entities=resolved[0],holes=resolved[1:],degrees_of_freedom=len(x)-rank,rank=rank,max_residual=err,fully_constrained=rank==len(x))


def _region(loops, plane):
    """Strictly contained, mutually disjoint holes; exact OCCT face operations."""
    wires=[_wire(loop,plane) for loop in loops]
    faces=[cq.Face.makeFromWires(w) for w in wires]
    outer=faces[0]
    for i,inner in enumerate(faces[1:],1):
        area=inner.Area()
        common=outer.intersect(inner).Area()
        if wires[0].distance(wires[i])<=1e-5 or common<=0 or abs(common-area)>max(1e-10,area*1e-8):
            raise ValueError('Foro non strettamente interno al contorno esterno')
        for j in range(1,i):
            if wires[j].distance(wires[i])<=1e-5 or faces[j].intersect(inner).Area()>0:
                raise ValueError('Fori sovrapposti, tangenti o annidati')
    face=cq.Face.makeFromWires(wires[0],wires[1:])
    expected=outer.Area()-sum(f.Area() for f in faces[1:])
    if not face.isValid() or expected<=1e-8 or abs(face.Area()-expected)>max(1e-8,expected*1e-8):
        raise ValueError('Regione mista non valida')
    return wires[0],wires[1:]


def mixed_wires(profile,plane):
    result=solve_mixed(profile)
    return _region([result.entities,*result.holes],plane)


def mixed_wire(profile,plane):
    if profile.holes:
        raise ValueError('Questa lavorazione non supporta contorni interni')
    return mixed_wires(profile,plane)[0]
