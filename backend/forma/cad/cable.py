"""Circular tangent fillets and conservative capsule envelopes for cable studies.

The polyline approximates the analytic arcs; a sagitta bound expands the
capsules so that the entire ideal curved tube is contained in the envelope.
"""
from dataclasses import dataclass
from math import acos, ceil, cos, sin, tan, pi
import numpy as np
import cadquery as cq


@dataclass(frozen=True)
class CableCurve:
    points: tuple
    length: float
    sagitta: float
    bends: int

    @classmethod
    def from_path(cls, path):
        vertices=[np.asarray(p,dtype=float) for p in path.points]
        segments=[b-a for a,b in zip(vertices,vertices[1:])]
        lengths=[float(np.linalg.norm(v)) for v in segments]
        if min(lengths)<1e-6:
            raise ValueError('Percorso cavo: punti consecutivi coincidenti.')
        radius=path.min_bend_radius
        if radius==0:
            return cls(tuple(map(tuple,vertices)),sum(lengths),0.,0)
        if radius<=path.diameter/2:
            raise ValueError('Raggio minimo maggiore del raggio fisico del cavo richiesto.')
        dirs=[v/l for v,l in zip(segments,lengths)]
        trims=[0.]*len(vertices);angles=[0.]*len(vertices)
        for i in range(1,len(vertices)-1):
            theta=acos(float(np.clip(np.dot(dirs[i-1],dirs[i]),-1,1)))
            if theta<1e-7:continue
            if pi-theta<1e-7:raise ValueError('Raggio minimo: inversione di 180 gradi non raccordabile.')
            angles[i]=theta;trims[i]=radius*tan(theta/2)
        if any(trims[i]+trims[i+1]>l+1e-8 for i,l in enumerate(lengths)):
            raise ValueError('Raggio minimo: segmenti troppo corti per raccordi tangenti.')
        points=[vertices[0]];sag=0.;bends=0
        for i in range(1,len(vertices)-1):
            theta=angles[i]
            if not theta:
                points.append(vertices[i]);continue
            u,v=dirs[i-1],dirs[i];normal=(v-u*cos(theta))/sin(theta)
            start=vertices[i]-u*trims[i];center=start+radius*normal
            count=max(1,ceil(theta/(pi/12)));sag=max(sag,radius*(1-cos(theta/(2*count))))
            for k in range(count+1):
                t=theta*k/count
                points.append(center+radius*(-normal*cos(t)+u*sin(t)))
            bends+=1
        points.append(vertices[-1]);clean=[]
        for p in points:
            if not clean or np.linalg.norm(p-clean[-1])>1e-8:clean.append(p)
        length=sum(lengths)-2*sum(trims)+radius*sum(angles)
        return cls(tuple(tuple(float(x) for x in p) for p in clean),length,sag,bends)

    def radius(self,path):
        return path.diameter/2+path.clearance+self.sagitta

    def bounds(self,path):
        r=self.radius(path)
        return [min(p[i] for p in self.points)-r for i in range(3)]+[max(p[i] for p in self.points)+r for i in range(3)]

    def capsules(self,radius):
        for a,b in zip(self.points,self.points[1:]):
            v=np.asarray(b)-a;l=float(np.linalg.norm(v))
            yield cq.Solid.makeCylinder(radius,l,cq.Vector(*a),cq.Vector(*(v/l)))
        for p in self.points:
            yield cq.Solid.makeSphere(radius,cq.Vector(*p),angleDegrees1=-90,angleDegrees2=90)

    @staticmethod
    def segment_distance(a,b,c,d):
        a,b,c,d=map(lambda p:np.asarray(p,dtype=float),(a,b,c,d))
        u=b-a;v=d-c;w=a-c;uu=float(u@u);vv=float(v@v);uv=float(u@v)
        def point_segment(p,x,y):
            t=y-x;f=float(np.clip((p-x)@t/(t@t),0,1));return float(np.linalg.norm(p-x-f*t))
        best=min(point_segment(a,c,d),point_segment(b,c,d),point_segment(c,a,b),point_segment(d,a,b))
        determinant=uu*vv-uv*uv
        if determinant>1e-12*uu*vv:
            s=(uv*(v@w)-vv*(u@w))/determinant;t=(uu*(v@w)-uv*(u@w))/determinant
            if 0<=s<=1 and 0<=t<=1:best=min(best,float(np.linalg.norm(w+s*u-t*v)))
        return best

    def overlaps(self,other,radius):
        for a,b in zip(self.points,self.points[1:]):
            for c,d in zip(other.points,other.points[1:]):
                if any(max(min(a[i],b[i]),min(c[i],d[i]))-min(max(a[i],b[i]),max(c[i],d[i]))>radius for i in range(3)):continue
                if self.segment_distance(a,b,c,d)<radius-1e-7:return True
        return False
