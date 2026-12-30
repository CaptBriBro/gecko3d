"""Geometric recipes. Involute flanks sampled as polygons; no load/kinematics solver."""
import math
from .model import create
from .shaft import ShaftKernel
from .parametric import TimelineKernel
from ..domain.parametric import BodyTimeline

class MechanismKernel:
    @staticmethod
    def body(name,profile,height,features=(),position=(0,0,0)):
        o=create('parametric',{},position,name)
        o['timeline']=BodyTimeline.model_validate(dict(profile=profile,height=height,features=list(features))).model_dump(mode='json')
        TimelineKernel.build(o['timeline']);return o
    @staticmethod
    def hole(d,x=0,y=0):return dict(kind='hole',diameter=d,x=x,y=y)
    @staticmethod
    def circle(r):return dict(kind='circle',radius=r)
    @staticmethod
    def poly(points):return dict(kind='polygon',points=points)
    @staticmethod
    def rect(w,l):return dict(kind='rectangle',width=w,length=l)
    @staticmethod
    def polar(r,a):return (r*math.cos(a),r*math.sin(a))
    @classmethod
    def involute(cls,z,m,angle,backlash):
        rp=m*z/2;rb=rp*math.cos(math.radians(angle));ra=rp+m;rf=rp-1.25*m
        half=math.pi/(2*z)-backlash/(2*rp)
        if half<=0:raise ValueError('Gioco superiore allo spessore del dente')
        def inv(r):t=math.sqrt(max(0,(r/rb)**2-1));return t-math.atan(t)
        def flank(r):return half+inv(rp)-inv(r)
        radii=[max(rb,rf)+(ra-max(rb,rf))*k/4 for k in range(5)]
        if flank(ra)<=0:raise ValueError('Dente appuntito: riduci gioco o angolo')
        points=[]
        for i in range(z):
            a=i*2*math.pi/z;root_angle=flank(radii[0]);pitch=math.pi/z
            points.append(cls.polar(rf,a-pitch))
            if rf<radii[0]-1e-8:points.append(cls.polar(rf,a-root_angle))
            points.extend(cls.polar(r,a-flank(r)) for r in radii)
            points.extend(cls.polar(r,a+flank(r)) for r in reversed(radii))
            if rf<radii[0]-1e-8:points.append(cls.polar(rf,a+root_angle))
        return points,rf
    @classmethod
    def gear(cls,s):
        if s.style=='rack':
            p=math.pi*s.module;m=s.module;half=p/4-s.backlash/2;delta=m*math.tan(math.radians(s.pressure_angle));root=half+1.25*delta;tip=half-delta
            if tip<=0 or root>=p/2:raise ValueError('Parametri cremagliera non compatibili')
            x0=-s.teeth*p/2;pts=[(x0,-3*m),(x0+s.teeth*p,-3*m),(x0+s.teeth*p,-1.25*m)]
            for k in reversed(range(s.teeth)):
                x=x0+(k+.5)*p;pts.extend([(x+root,-1.25*m),(x+tip,m),(x-tip,m),(x-root,-1.25*m)])
            pts.append((x0,-1.25*m));return [cls.body('Cremagliera',cls.poly(pts),s.thickness)]
        def gear(z,pos):
            pts,root=cls.involute(z,s.module,s.pressure_angle,s.backlash)
            if ShaftKernel.radius(s.bore_shape,s.bore,s.bore_clearance,s.bore_key_width,s.bore_key_depth)>=root-.8:raise ValueError('Foro albero troppo grande per la radice del dente')
            return cls.body(f'Ruota dentata Z{z}',cls.poly(pts),s.thickness,[ShaftKernel.feature(s)],pos)
        a=gear(s.teeth,(0,0,0))
        if s.style=='spur':return [a]
        b=gear(s.driven_teeth,(s.module*(s.teeth+s.driven_teeth)/2,0,0));b['rotation'][2]=math.pi-math.pi/s.driven_teeth
        return [a,b]
    @classmethod
    def mount(cls,s):
        if s.center_opening/2>=min(s.width,s.length)/2-.8:raise ValueError('Apertura centrale troppo grande')
        if s.hole_spacing_x/2+s.hole_diameter/2+.8>=s.width/2 or s.hole_spacing_y/2+s.hole_diameter/2+.8>=s.length/2:raise ValueError('Fori troppo vicini al bordo')
        if math.hypot(s.hole_spacing_x/2,s.hole_spacing_y/2)<(s.center_opening+s.hole_diameter)/2+.8:raise ValueError('Fori sovrapposti all’apertura')
        return [cls.body('Flangia '+s.motor_type,cls.rect(s.width,s.length),s.thickness,[cls.hole(s.center_opening),*[cls.hole(s.hole_diameter,x*s.hole_spacing_x/2,y*s.hole_spacing_y/2) for x in (-1,1) for y in (-1,1)]])]
    @classmethod
    def iris(cls,s):
        from .iris import IrisKernel
        return IrisKernel(cls).generate(s)
