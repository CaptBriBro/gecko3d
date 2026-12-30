"""Rounded radial chamber cuts using exact mixed-profile revolutions.
All coordinates are local to the core; no mesh approximation is used.
"""
from math import cos, sin, radians
from .access import AccessKernel as A
from .joints import JointKernel as J

EPS=.02

def groove(r,depth,z,h,f,start,sweep):
    a=r-depth; b=r+1
    def seg(i,p,q):return dict(kind='segment',id=str(i),start=p,end=q)
    def arc(i,c,ang):return dict(kind='arc',id=str(i),center=c,radius=f,start_angle=ang,sweep=-90)
    # clockwise contour with tangent quarter circles at the inner shoulders
    if f:
        es=[seg(0,(b,z),(a+f,z)),arc(1,(a+f,z+f),-90),seg(2,(a,z+f),(a,z+h-f)),arc(3,(a+f,z+h-f),180),seg(4,(a+f,z+h),(b,z+h)),seg(5,(b,z+h),(b,z))]
    else:
        es=[seg(i,p,q) for i,(p,q) in enumerate(zip([(b,z),(a,z),(a,z+h),(b,z+h)],[(a,z),(a,z+h),(b,z+h),(b,z)]))]
    t=radians(start)
    return dict(kind='revolve_cut',label='Camera organica',section=dict(plane=dict(origin=(0,0,0),x_dir=(cos(t),sin(t),0),normal=(sin(t),-cos(t),0)),profile=dict(kind='mixed',entities=es)),axis_start=(0,0,0),axis_end=(0,0,1),angle=sweep)

def features(s,r,available):
    n=s.levels; t=s.shelf_thickness
    from ..domain.tower_nest import TowerChamber
    chambers=s.organic_chambers
    if chambers and len(chambers)!=n-1:raise ValueError('Camere organiche: servono levels-1 ricette')
    if not chambers:chambers=[TowerChamber(height=(available-n*t)/(n-1),rounding=s.chamber_rounding) for _ in range(n-1)]
    height=n*t+sum(c.height for c in chambers)
    if height>available+1e-7:raise ValueError('Camere organiche: altezza disponibile superata')
    fs=[];shelves=[0.];z=t
    for i,c in enumerate(chambers):
        d=c.depth or r-s.shaft_diameter/2
        if d>r-s.shaft_diameter/2+1e-7 or c.rounding>=min(d,c.height/2):raise ValueError('Camera organica: profondità o raccordo incompatibile')
        f=groove(r,d,z,c.height,c.rounding,c.start_angle,c.sweep)
        f['label']=f'Camera organica {i+1}';fs.append(f)
        z+=c.height;shelves.append(z);z+=t
    for i,z in enumerate(shelves):
        a=radians(i*s.passage_twist);x=s.passage_offset*cos(a);y=s.passage_offset*sin(a)
        A.cyl(fs,'cut',x,y,z-EPS,s.passage_diameter,t+2*EPS,f'Passaggio {i+1}')
    return fs,height,shelves

def verify_passages(s,shape,z,shelves):
    # A full bore at each interface plus 0.1 mm into each adjacent chamber.
    for i,zz in enumerate(shelves):
        a=radians(i*s.passage_twist);x=s.passage_offset*cos(a);y=s.passage_offset*sin(a)
        lo=0.1 if i else 0;hi=.1 if i<len(shelves)-1 else 0
        A.free(shape,J.cylinder(x,y,z+zz-lo,s.passage_diameter,s.shelf_thickness+lo+hi),'passaggio tra camere organiche')

def side_features(s,inner,r):
    from math import hypot
    fs=[]
    for i,p in enumerate(s.side_ports):
        a=radians(p.angle);u=(cos(a),sin(a),0)
        if p.z-p.diameter/2<s.seat_depth+1 or p.z+p.diameter/2>s.tube_height-s.seat_depth-1:
            raise ValueError('Attacco laterale: interferenza con battute tubo')
        for q in s.side_ports[:i]:
            b=radians(q.angle)
            if hypot(inner*(cos(a)-cos(b)),inner*(sin(a)-sin(b)),p.z-q.z)<(p.diameter+q.diameter)/2+1.6:
                raise ValueError('Attacchi laterali sovrapposti')
        fs.append(dict(kind='oriented_extrude_cut',label=f'Foro laterale {i+1}',section=dict(plane=dict(origin=((inner-p.diameter/2-2)*u[0],(inner-p.diameter/2-2)*u[1],p.z),normal=u,x_dir=(-u[1],u[0],0)),profile=dict(kind='circle',radius=p.diameter/2)),height=r-inner+4+p.diameter/2))
    return fs

def verify_side_ports(s,shape,z,inner):
    import cadquery as cq
    for p in s.side_ports:
        a=radians(p.angle);u=(cos(a),sin(a),0)
        # A radial full-diameter probe must reach the internal chamber, not a shelf.
        start=inner-s.clearance-p.diameter/2-2
        tool=cq.Solid.makeCylinder(p.diameter/2,s.clearance+p.diameter/2+4,cq.Vector(start*u[0],start*u[1],z+p.z),cq.Vector(*u))
        A.free(shape,tool,'attacco laterale ostruito dal nucleo')
