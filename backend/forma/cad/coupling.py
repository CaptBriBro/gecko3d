"""Paired machining in planar local frames; no mesh/topology index dependence."""
import cadquery as cq
from shapely.geometry import Polygon
from .faces import FaceKernel, EPS
from .joints import JointKernel
from .parametric import TimelineKernel

class CouplingKernel:
    @staticmethod
    def box(w,l,z,h):return cq.Workplane('XY',origin=(0,0,z)).rect(w,l).extrude(h).val()
    @staticmethod
    def cylinder(d,z,h):return JointKernel.cylinder(0,0,z,d,h)

    @staticmethod
    def cross(poly,x,h):
        # Cross-section in V,Z, extrusion along U.
        plane=cq.Plane(origin=(x,0,0),xDir=(0,1,0),normal=(1,0,0))
        return cq.Workplane(plane).polyline(list(poly.exterior.coords)[:-1]).close().extrude(h).val()

    @staticmethod
    def hinge_spec(f):
        r=f.diameter/2+f.clearance+f.collar
        span=f.width;section=(span-2*f.clearance)/3
        if section<2 or r<1.5:raise ValueError('Nocche troppo piccole')
        return r,f.length+r+f.clearance,section

    @staticmethod
    def x_cyl(x,y,z,r,h):
        return cq.Solid.makeCylinder(r,h,cq.Vector(x,y,z),cq.Vector(1,0,0))

    @classmethod
    def apply(cls,shape,f,reference_shape=None):
        plane=FaceKernel.resolve(reference_shape if reference_shape is not None else shape,f.reference)
        local=shape.moved(plane.location.inverse)
        g,d,b=f.clearance,f.depth,f.backing
        box,cyl=cls.box,cls.cylinder
        require=JointKernel.require_material
        if f.style in ('peg','tongue','trapezoid'):
            if f.style=='peg':
                male=lambda z,h:cyl(f.diameter,z,h)
                female=lambda z,h:cyl(f.diameter+2*g,z,h)
                margin=lambda z,h:cyl(f.diameter+2*g+2*b,z,h)
            else:
                t=f.taper if f.style=='trapezoid' else 1
                w,l=f.width/2,f.length/2
                # The opposing face has its V direction reversed by the mate.
                pts=[(-w,-l),(w,-l),(w*t,l),(-w*t,l)]
                p=Polygon(pts);q=Polygon([(x,-y) for x,y in pts])
                def prism(poly,z,h):return JointKernel.prism(list(poly.exterior.coords)[:-1],z,h)
                male=lambda z,h:prism(p,z,h)
                female=lambda z,h:prism(q.buffer(g,join_style=2),z,h)
                margin=lambda z,h:prism(q.buffer(g+b,join_style=2),z,h)
            if f.role=='a':
                require(local,male(-b,b),'Base maschio')
                result=local.fuse(male(-EPS,d+EPS)).clean()
            else:
                require(local,margin(-d-g-b,d+g+b),'Materiale sede e fondo')
                result=local.cut(female(-d-g,d+g+EPS)).clean()
        elif f.style=='dovetail':
            # Flared rail in cross-section; channel is open at BOTH U ends.
            l=f.length/2
            if f.taper>=.95:raise ValueError('Coda di rondine: rapporto lato stretto/largo < 0.95')
            p=Polygon([(-l*f.taper,-EPS),(l*f.taper,-EPS),(l,d),(-l,d)])
            if f.role=='a':
                require(local,box(f.width,f.length*f.taper,-b,b),'Base guida')
                result=local.fuse(cls.cross(p,-f.width/2,f.width)).clean()
            else:
                bb=local.BoundingBox();x,h=bb.xmin,bb.xlen
                if h<f.width:raise ValueError('Canale più corto della guida')
                # Conservative rectangular material envelope around the entire channel.
                require(local,cq.Solid.makeBox(h,f.length+2*(g+b),d+g+b,cq.Vector(x,-l-g-b,-d-g-b)),'Pareti e fondo del canale scorrevole')
                q=Polygon([(y,-z) for y,z in p.exterior.coords[:-1]]).buffer(g,join_style=2)
                result=local.cut(cls.cross(q,x-EPS,h+2*EPS)).clean()
        elif f.style=='snap':
            # Single cantilever along normal, hook on +V (rotated by f.angle around normal).
            l=f.length/2;c=f.collar;rot=float(getattr(f,'angle',0) or 0)
            if d<3 or c>=d*.55:raise ValueError('Gancio: aumentare lunghezza flessibile o ridurre sporgenza')
            local_s=local.rotate((0,0,0),(0,0,1),-rot) if abs(rot)>1e-6 else local
            beam=Polygon([(-l,-EPS),(l,-EPS),(l,d),(-l,d)])
            hook=Polygon([(l-.02,d*.55),(l+c,d*.55),(l+c,d*.7),(l,d)])
            if f.role=='a':
                require(local_s,box(f.width,f.length,-b,b),'Base linguetta')
                result=local_s.fuse(cls.cross(beam.union(hook),-f.width/2,f.width)).clean()
            else:
                # B local V is reversed, Z is negative. The hook has a retaining shoulder.
                cavity=Polygon([(-l-g,EPS),(l+c+g,EPS),(l+c+g,-d-g),(-l-c-g,-d-g),(-l-c-g,-d*.55+g),(-l-g,-d*.55+g)])
                require(local_s,box(f.width+2*(g+b),f.length+2*(c+g+b),-d-g-b,d+g+b),'Materiale sede snap-fit')
                result=local_s.cut(cls.cross(cavity,-f.width/2-g,f.width+2*g)).clean()
            if abs(rot)>1e-6:result=result.rotate((0,0,0),(0,0,1),rot)
        elif f.style=='gasket':
            w,l,c=f.width,f.length,f.collar
            outer=box(w+2*c,l+2*c,-d,d).cut(box(w,l,-d-EPS,d+2*EPS))
            if f.role=='a':
                require(local,box(w+2*(c+b),l+2*(c+b),-d-b,d+b),'Fondo e bordo guarnizione')
                result=local.cut(outer).clean()
            else:
                require(local,outer,'Superficie di appoggio guarnizione')
                result=local
        elif f.style=='hinge':
            r,y,section=cls.hinge_spec(f);sign=1 if f.role=='a' else -1
            bb=local.BoundingBox();edge=bb.ymax if sign==1 else -bb.ymin
            if abs(edge-f.length)>.02:raise ValueError('Distanza bordo cerniera non coincide con la quota V: seleziona centro faccia e imposta Lunghezza')
            result=local
            for i in ((0,2) if sign==1 else (1,)):
                x=-f.width/2+i*(section+g)
                # Web stays on the owning side of the seam. Bore through the knuckle.
                h=min(r*.65,b+1);lo=min(sign*(edge-b),sign*y)
                require(local,cq.Solid.makeBox(section,b,h,cq.Vector(x,edge-b if sign==1 else -edge,-h)),'Ancoraggio cerniera')
                web=cq.Solid.makeBox(section,y-edge+b,h,cq.Vector(x,lo,-h))
                result=result.fuse(web).fuse(cls.x_cyl(x,sign*y,0,r,section)).cut(cls.x_cyl(x-EPS,sign*y,0,f.diameter/2+g,section+2*EPS)).clean()
        elif f.style=='magnet':
            dia=f.diameter+2*g
            require(local,cyl(dia+2*b,-d-g-b,d+g+b),'Sede magnete e fondo')
            result=local.cut(cyl(dia,-d-g,d+g+EPS)).clean()
        elif f.style=='screw':
            if f.role=='a':
                require(local,cyl(f.diameter+2*b,-d-b,d+b),'Foro pilota e fondo')
                result=local.cut(cyl(f.diameter*.82,-d,d+EPS)).clean()
            else:
                h=f.wall_b;dia=f.diameter+2*g
                require(local,cyl(dia+2*b,-h,h),'Parete foro passante')
                result=local.cut(cyl(dia,-h-EPS,h+2*EPS)).clean()
                if result.intersect(cyl(dia,-h-.15,.1)).Volume()>1e-5:raise ValueError('Foro vite non passante allo spessore dichiarato')
        elif f.style=='portal':
            w,l,c=f.width,f.length,f.collar
            ow,ol=w+2*c,l+2*c
            h=f.wall_a if f.role=='a' else f.wall_b
            require(local,box(ow+2*(b+g),ol+2*(b+g),-h,h),'Parete e bordo portale')
            if f.role=='a':
                result=local.fuse(box(ow,ol,-EPS,d+EPS)).cut(box(w,l,-h-EPS,h+d+2*EPS)).clean()
            else:
                if d+g+b>h:raise ValueError('Parete femmina troppo sottile per la battuta del portale')
                result=local.cut(box(ow+2*g,ol+2*g,-d-g,d+g+EPS)).cut(box(w,l,-h-EPS,h+2*EPS)).clean()
            if result.intersect(box(w,l,-h-.15,.1)).Volume()>1e-5:raise ValueError('Passaggio ostruito oltre la parete dichiarata')
        else:raise ValueError('Giunzione non supportata')
        result=result.moved(plane.location);TimelineKernel.check(result);return result
