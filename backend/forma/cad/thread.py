"""Prototype single-start right-hand triangular thread; not an ISO thread."""
import cadquery as cq
import math

class ThreadKernel:
    @staticmethod
    def ridge(radius,pitch,depth,start,height,clearance=0,profile_kind='triangle'):
        half=pitch*.23+clearance
        wire=cq.Wire.makeHelix(pitch,height,radius).translate((0,0,start))
        crest=pitch*.105+clearance if profile_kind=='trapezoid' else 0
        points=[(radius-.35,start-half),(radius+depth,start-crest)]
        if crest:points.append((radius+depth,start+crest))
        points.append((radius-.35,start+half))
        profile=cq.Workplane('XZ').polyline(points).close()
        return profile.sweep(wire,isFrenet=True).val()

    @classmethod
    def apply(cls,shape,f):
        bb=shape.BoundingBox();r=f.diameter/2;p=f.pitch;h=bb.zlen
        if f.kind=='thread_add':
            if abs(shape.Volume()-math.pi*r*r*h)>1e-5 or abs(bb.xlen-2*r)>1e-5 or abs(bb.ylen-2*r)>1e-5 or abs(bb.xmin+r)>1e-5 or abs(bb.ymin+r)>1e-5:
                raise ValueError('Filetto esterno richiede un cilindro pieno centrato sullo Z locale con diametro coincidente')
        if h/p>18:raise ValueError('Massimo 18 spire per lavorazione')
        if f.kind=='thread_add':
            if h<=2*p:raise ValueError('Albero troppo corto')
            ridge=cls.ridge(r,p,f.thread_depth,bb.zmin+p,h-2*p,profile_kind=f.thread_profile)
            return shape.fuse(ridge).clean()
        R=r+f.clearance
        core=cq.Solid.makeCylinder(R,h+.04,cq.Vector(0,0,bb.zmin-.02))
        ridge=cls.ridge(R,p,f.thread_depth+f.clearance,bb.zmin-p,h+2*p,f.clearance,f.thread_profile)
        result=shape.cut(ridge).cut(core).clean()
        if shape.Volume()-result.Volume()<1e-6:raise ValueError('Filetto senza effetto')
        return result

    @staticmethod
    def pose_witnesses(screw,nut,diameter,pitch,depth,travel,thickness):
        """Sparse interior probes near the thread crest. Positive witness is conclusive;
        a negative result is NOT a clearance certificate."""
        hits=[]
        start=2*pitch+travel
        for fraction in (.2,.5,.8):
            z=start+thickness*fraction
            angle=2*math.pi*(z-pitch-travel)/pitch
            radius=diameter/2+.7*depth
            point=cq.Vector(radius*math.cos(angle),radius*math.sin(angle),z)
            if screw.isInside(point,1e-6) and nut.isInside(point,1e-6):hits.append(point.toTuple())
        return hits
