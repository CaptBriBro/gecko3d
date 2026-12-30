"""Multi-part iris prototype with swept drive slots and separate printable hardware.

The prescribed pin paths are geometric, not a certified motion/strength solution.
The blade stack uses separate axial levels to avoid direct blade/blade contact.
"""
import math
from shapely.geometry import Point, MultiPoint, LineString, Polygon
from shapely.affinity import rotate, translate
from shapely.ops import unary_union
from .parametric import TimelineKernel

class IrisKernel:
    def __init__(self,body_factory):self.f=body_factory
    @staticmethod
    def xy(geom):return [(float(x),float(y)) for x,y in list(geom.exterior.coords)[:-1]]
    @staticmethod
    def projected_open_area(parts, aperture):
        """Approximate axial line-of-sight area, not minimum inscribed diameter.
        Use assembly poses even for exploded/print layouts. Ignore holes in blades
        (conservative for transmitted area), do not model optics or leakage."""
        profiles=[]
        for o in parts:
            if o.get('mechanical_role')!='blade':continue
            pose=o['assembly_pose'];p=Polygon(o['timeline']['profile']['points'])
            profiles.append(translate(rotate(p,pose['rotation'][2],origin=(0,0),use_radians=True),*pose['position'][:2]))
        opening=Point(0,0).buffer(aperture/2,quad_segs=96)
        return opening.difference(unary_union(profiles)).area

    @staticmethod
    def aperture_curve(parts,s,steps=21):
        """Projection of the unchanged blade profile along the prescribed motion.

        Only generated parts, not arbitrary edited or world-transformed bodies.
        This does not perform interference checks at these samples.
        """
        if not isinstance(steps,int) or isinstance(steps,bool) or not 2<=steps<=101:
            raise ValueError('Campioni curva: intero da 2 a 101')
        blades=[o for o in parts if o.get('mechanical_role')=='blade']
        if len(blades)!=s.blades:raise ValueError('Gruppo lamelle incompleto')
        from .iris_profile import _area
        profile=Polygon(blades[0]['timeline']['profile']['points'])
        pr=blades[0]['assembly_pose']['position'][0]
        opening=Point(0,0).buffer(s.aperture/2,quad_segs=96)
        return [dict(actuation=k/(steps-1),area_mm2=_area(profile,pr,math.radians(s.blade_swing)*k/(steps-1),s.blades,opening)) for k in range(steps)]

    def generate(self,s):
        f=self.f;r=s.outer_diameter/2;a=s.aperture/2;c=s.clearance;p=s.pivot_diameter;t=s.plate_thickness;b=s.blade_thickness;n=s.blades
        q=p/2+c;dr=r-max(2.4,2*c+1.6);pr=(a+dr)/2;gap=dr-a
        if gap<2*q+3:raise ValueError('Corona utile insufficiente per i perni e le asole')
        d=max(2*q+1,gap*.31)
        pitch=2*math.pi/n;travel=math.radians(s.driver_travel);swing=math.radians(s.blade_swing)
        radial_limit=dr-0.8;min_radius=a+0.8
        # Driver-slot locus: follower pin on rotating blade, expressed in rotating ring frame.
        path=[]
        for k in range(13):
            u=k/12;theta=swing*u;phi=travel*u
            x=pr-d*math.sin(theta);y=d*math.cos(theta)
            path.append((x*math.cos(phi)+y*math.sin(phi),-x*math.sin(phi)+y*math.cos(phi)))
        slot=LineString(path).buffer(q,quad_segs=4).simplify(0.05,preserve_topology=True)
        inner=Point(0,0).buffer(min_radius,quad_segs=64);outer=Point(0,0).buffer(radial_limit,quad_segs=64)
        slots=[rotate(slot,360*i/n,origin=(0,0)) for i in range(n)]
        if any(not outer.covers(v) or v.intersects(inner) for v in slots):raise ValueError('Asole fuori dalla corona: aumenta diametro esterno o riduci apertura/corsa/perno')
        if any(v.distance(w)<.6 for i,v in enumerate(slots) for w in slots[i+1:]):raise ValueError('Asole troppo ravvicinate: riduci numero lamelle o corsa')
        # Tangential tapered blade; pivot and follower holes have independent margins.
        reach=min(pr*.91,math.sqrt(max(0,(dr-q)**2-(pr-q)**2)))
        reach=max(reach,d+q+1.0)
        tongue=(-gap*.17,reach)
        blade=MultiPoint([(0,0),(0,d),tongue,(-gap*.24,d*.85)]).convex_hull.buffer(q+.65,quad_segs=5)
        if s.blade_profile=='curved':
            from .iris_profile import curved_profile
            blade=Polygon(curved_profile(n,a,dr,pr,d,q,swing))
        if not blade.is_valid:raise ValueError('Profilo lamella non valido')
        blade_open=translate(blade,xoff=pr)
        if not Point(0,0).buffer(dr,quad_segs=80).covers(blade_open):raise ValueError('Lamella fuori dalla corona: aumenta diametro esterno')
        # Parts remain independent solids, with a common recipe and optional assembly pose.
        parts=[];head=max(.8,b*.7);axial_gap=head+c;driver_z=t+axial_gap+n*(b+axial_gap);guide_h=driver_z+c
        def add(name,profile,h,features=(),pose=(0,0,0),angle=0,color='#83b2d8',role=''):
            o=f.body(name,profile,h,features,pose);o['rotation'][2]=angle;o['color']=color;o['mechanical_role']=role
            o['assembly_pose']={'position':list(pose),'rotation':[0,0,angle]};parts.append(o);return o
        add('Iride · base',f.circle(r),t,[f.hole(2*a),*[f.hole(2*q,*f.polar(pr,i*pitch)) for i in range(n)]],color='#789ab1',role='base')
        add('Iride · corona guida',f.circle(r),guide_h,[f.hole(2*(dr+c))],(0,0,t),color='#6e9a9d',role='guide')
        driver_features=[f.hole(2*a),*[dict(kind='polygon_cut',points=self.xy(v),label='Asola guida '+str(i+1)) for i,v in enumerate(slots)]]
        if s.drive_post_diameter:
            # Integrated external actuation post: choose a site on the annulus,
            # outside all swept slots, inside the keeper opening at every angle.
            radius=s.drive_post_diameter/2
            lower=a+radius+1; upper=dr-1-c-radius
            if lower>upper or s.drive_post_height<=t+c:
                raise ValueError('Presa disco: spazio o altezza insufficienti')
            allowed=Point(0,0).buffer(dr-1-c,quad_segs=96).difference(Point(0,0).buffer(a+.8,quad_segs=96)).difference(unary_union([v.buffer(.8) for v in slots]))
            candidates=[]
            for k in range(13):
                rad=lower+(upper-lower)*k/12
                for j in range(72):
                    px,py=f.polar(rad,j*pitch/72)
                    post=Point(px,py).buffer(radius,quad_segs=32)
                    if allowed.covers(post):candidates.append((allowed.boundary.distance(post),px,py))
            if not candidates:raise ValueError('Presa disco: nessuna posizione libera tra asole e anello')
            _,px,py=max(candidates)
            driver_features.append(dict(kind='cylinder_add',x=px,y=py,z=t-.01,diameter=s.drive_post_diameter,height=s.drive_post_height+.01,label='Presa esterna attuatore'))
        add('Iride · disco attuatore',f.circle(dr),t,driver_features,(0,0,driver_z),angle=travel*s.actuation,color='#b69a64',role='driver')
        add('Iride · anello ritegno',f.circle(r),t,[f.hole(2*(dr-1.0))],(0,0,driver_z+t+c),color='#9aafbe',role='keeper')
        for i in range(n):
            ang=i*pitch;x,y=f.polar(pr,ang);z=t+axial_gap+i*(b+axial_gap)
            add(f'Iride · lamella {i+1}',f.poly(self.xy(blade)),b,[f.hole(2*q),f.hole(2*q,0,d)],(x,y,z),ang+swing*s.actuation,'#8596ad','blade')
            # Plain shafts, printable separately; small flange is beneath the base/blade.
            add(f'Iride · distanziale {i+1}',f.circle(q+.7),z-t,[f.hole(2*q)],(x,y,t),color='#98b8b2',role='spacer')
            shaft_z=z+b+c
            add(f'Iride · perno fisso {i+1}',f.circle(q+.55),head,[dict(kind='boss',diameter=p,height=shaft_z)],(x,y,-head),color='#d4a970',role='pivot')
            fx=x-d*math.sin(ang+swing*s.actuation);fy=y+d*math.cos(ang+swing*s.actuation)
            add(f'Iride · perno attuatore {i+1}',f.circle(q+.55),head,[dict(kind='boss',diameter=p,height=driver_z+t-z)],(fx,fy,z-head),color='#c68d62',role='follower')
        if s.servo_linkage:
            from .iris_drive import IrisDriveKernel
            IrisDriveKernel.generate(s,parts,f,add)
        if s.layout=='exploded':
            order={'base':0,'guide':1,'spacer':2,'blade':3,'pivot':4,'follower':5,'driver':6,'keeper':7,'servo_arm':8,'servo_link':9,'servo_reference':0,'servo_shaft':8,'servo_mount':0}
            for o in parts:o['position'][2]+=order[o['mechanical_role']]*(t+6)
        elif s.layout=='print':
            # Place independent parts on XY with bounds-aware rows; slicer still decides orientation.
            row_x=row_y=row_h=0.;limit=max(220,s.outer_diameter+12);spacing=5
            for o in parts:
                sh=TimelineKernel.build(o['timeline']);bb=sh.BoundingBox();w=bb.xlen;l=bb.ylen
                if row_x and row_x+w>limit:row_x=0;row_y+=row_h+spacing;row_h=0
                o['position']=[row_x-bb.xmin,row_y-bb.ymin,-bb.zmin];o['rotation']=[0,0,0];row_x+=w+spacing;row_h=max(row_h,l)
        return parts
