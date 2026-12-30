"""Planar crank-link iris actuator. Fixed link lengths, analytic circle intersection.
A prescribed iris pose determines the servo angle; no torque or contact dynamics.
"""
import math
from shapely.geometry import LineString
from .geometry import solid

class IrisDriveKernel:
    @staticmethod
    def solve(s, post, u):
        px,py=post['x'],post['y']; mid=math.atan2(py,px)+math.radians(s.driver_travel)/2
        radius=s.outer_diameter/2+s.servo_offset
        mx,my=radius*math.cos(mid),radius*math.sin(mid)
        theta=math.radians(s.driver_travel)*u
        x,y=px*math.cos(theta)-py*math.sin(theta),px*math.sin(theta)+py*math.cos(theta)
        dx,dy=x-mx,y-my;dist=math.hypot(dx,dy);r=s.servo_crank
        # Midstroke crank perpendicular to the motor-to-post line by default.
        mid_distance=radius-math.hypot(px,py)
        length=s.servo_link_length or math.hypot(mid_distance,r)
        if dist<=1e-8 or not abs(length-r)<dist<length+r:
            raise ValueError('Biella iride: geometria irraggiungibile o punto morto')
        cos=(r*r+dist*dist-length*length)/(2*r*dist)
        if abs(cos)>.98:raise ValueError('Biella iride troppo vicina al punto morto')
        a=math.atan2(dy,dx)+math.acos(cos)
        cx,cy=mx+r*math.cos(a),my+r*math.sin(a)
        # Angle relative to outward radial direction, normalized to [-180,180].
        relative=math.degrees(math.atan2(math.sin(a-mid),math.cos(a-mid)))
        return dict(motor=(mx,my),post=(x,y),crank=(cx,cy),angle=a,angle_deg=relative,length=length,radial=mid)

    @classmethod
    def generate(cls,s,parts,f,add):
        driver=next(o for o in parts if o['mechanical_role']=='driver')
        post=next(v for v in driver['timeline']['features'] if v.get('label')=='Presa esterna attuatore')
        poses=[cls.solve(s,post,i/20) for i in range(21)]
        angles=[v['angle_deg'] for v in poses]
        if max(angles)-min(angles)>s.servo_angle_limit or any(abs(b-a)>30 for a,b in zip(angles,angles[1:])):
            raise ValueError('Biella iride: corsa angolare servo eccessiva o discontinua')
        sol=cls.solve(s,post,s.actuation);mx,my=sol['motor'];cx,cy=sol['crank'];px,py=sol['post'];a=sol['angle'];length=sol['length'];c=s.clearance
        keeper=next(o for o in parts if o['mechanical_role']=='keeper');top=keeper['position'][2]+s.plate_thickness
        crank_z=top+c;crank_h=3.;rod_z=crank_z+crank_h+c;rod_h=2.5
        if driver['position'][2]+s.plate_thickness+s.drive_post_height<rod_z+rod_h+.5:
            raise ValueError('Presa disco troppo corta: aumentare altezza del perno per la biella')
        pin=s.drive_post_diameter;shaft=s.servo_shaft_diameter
        def capsule(L,R):return f.poly([(float(x),float(y)) for x,y in list(LineString([(0,0),(L,0)]).buffer(R,quad_segs=12).exterior.coords)[:-1]])
        bore=dict(kind='shaft_bore',shape=s.servo_shaft_shape,diameter=shaft,flat_depth=s.servo_flat_depth,clearance=c)
        arm=add('Iride · manovella servo',capsule(s.servo_crank,max(shaft,pin)/2+1.6),crank_h,[bore,dict(kind='cylinder_add',x=s.servo_crank,y=0,z=crank_h-.01,diameter=pin,height=c+rod_h+.8)],(mx,my,crank_z),a,'#5cae9a','servo_arm')
        rod=add('Iride · biella',capsule(length,pin/2+1.6),rod_h,[f.hole(pin+2*c),f.hole(pin+2*c,length,0)],(cx,cy,rod_z),math.atan2(py-cy,px-cx),'#cfaa70','servo_link')
        motor_top=crank_z-c;motor_bottom=motor_top-s.servo_depth
        # Generic envelope centered on output shaft; not a specific servo datasheet.
        motor=add('Servo nominale (riferimento)',f.rect(s.servo_width,s.servo_length),s.servo_depth,(),(mx,my,motor_bottom),sol['radial'],'#7c93ad','servo_reference');motor['manufacturing_reference']=True
        shaft_features=[]
        if s.servo_shaft_shape=='d':
            flat=s.servo_flat_depth;shaft_features=[dict(kind='box_cut',x=0,y=-shaft/2+flat/2-.05,z=-.01,width=shaft+1,length=flat+.1,height=crank_h+c+.02)]
        shaft_obj=add('Albero servo (riferimento)',f.circle(shaft/2),crank_h+c,shaft_features,(mx,my,motor_top),a,'#c7cdd2','servo_shaft');shaft_obj['manufacturing_reference']=True
        # Four accessible fixture holes in an independent mounting plate. Servo
        # retention to this plate requires real mounting ears or a clamp.
        w=s.servo_width+12;l=s.servo_length+12
        support_features=[f.hole(3.2,x,y) for x in (-w/2+3,w/2-3) for y in (-l/2+3,l/2-3)]
        support_features += [dict(kind='box_add',x=0,y=sign*(s.servo_length/2+c+1.5),z=3.99,width=s.servo_width+2*c,length=3,height=min(10,s.servo_depth)+.01,label='Guida laterale corpo servo') for sign in (-1,1)]
        support=add('Iride · piastra supporto servo',f.rect(w,l),4,support_features,(mx,my,motor_bottom-4),sol['radial'],'#789ab1','servo_mount')
        # Check each new piece against all preceding pieces in this prescribed pose.
        shapes=[solid(o,{}, {}) for o in parts]
        for i in range(len(parts)-5,len(parts)):
            A=shapes[i];ba=A.BoundingBox()
            for j in range(i):
                B=shapes[j];bb=B.BoundingBox()
                if any(min(getattr(ba,k+'max'),getattr(bb,k+'max'))-max(getattr(ba,k+'min'),getattr(bb,k+'min'))<=1e-7 for k in 'xyz'):continue
                if A.intersect(B).Volume()>1e-5:raise ValueError('Interferenza azionamento: '+parts[i]['name']+' / '+parts[j]['name'])
        return sol
