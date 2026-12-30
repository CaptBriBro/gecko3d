"""Paired printable features. Local XY cross sections, insertion along local Z."""
from copy import deepcopy
from uuid import uuid4
from math import sin,cos,radians
import cadquery as cq
from shapely.geometry import Polygon
from .parametric import TimelineKernel

class JointKernel:
    tol=1e-5
    @staticmethod
    def cylinder(x,y,z,d,h):
        return cq.Workplane('XY',origin=(x,y,z)).circle(d/2).extrude(h).val()
    @staticmethod
    def prism(points,z,h):
        return cq.Workplane('XY',origin=(0,0,z)).polyline(points).close().extrude(h).val()
    @staticmethod
    def section(s):
        w,l=s.width/2,s.length/2
        t=s.taper if s.kind=='trapezoid' else 1
        a=radians(s.angle);c,q=cos(a),sin(a)
        male=Polygon([(s.x+c*x-q*y,s.y+q*x+c*y) for x,y in [(-w,-l),(w,-l),(w*t,l),(-w*t,l)]])
        female=male.buffer(s.clearance,join_style=2)
        return [list(v) for v in male.exterior.coords[:-1]],[list(v) for v in female.exterior.coords[:-1]]
    @classmethod
    def require_material(cls,shape,tool,label):
        if tool.Volume()-shape.intersect(tool).Volume()>max(cls.tol,tool.Volume()*1e-5):
            raise ValueError(label+': materiale insufficiente o sede già occupata.')
    @staticmethod
    def prepare(body):
        """Convert common primitives without moving their existing world geometry."""
        o=deepcopy(body)
        if o.get('reference_kind') or o.get('generated_group') or o.get('assembly_instance_id') or o.get('template_id'):
            raise ValueError('Usa un corpo autonomo; scollega le istanze dalle classi o usa le chiusure dedicate al case.')
        if o.get('cuts') or any(abs(v)>1e-8 for v in o['rotation']) or any(abs(v-1)>1e-8 for v in o['scale']):
            raise ValueError('Usa corpi senza rotazione, scala o tagli esterni.')
        t=o['type'];p=o['params']
        if t=='parametric':return o
        if t=='box':profile=dict(kind='rectangle',width=p['width'],length=p['depth'])
        elif t=='cylinder':profile=dict(kind='circle',radius=p['radius'])
        elif t=='extrusion':profile=dict(kind='polygon',points=p['points'])
        else:raise ValueError('Tipo di solido non supportato: usa un corpo parametrico, parallelepipedo, cilindro o estrusione.')
        if t in ('box','cylinder'):o['position'][2]-=p['height']/2
        o.update(type='parametric',params={},timeline=dict(profile=profile,height=p['height'],features=[]))
        return o
    @classmethod
    def build(cls,lower,upper,s,tag=None):
        a,b=deepcopy(lower),deepcopy(upper)
        if a['id']==b['id']:raise ValueError('Seleziona due pezzi diversi.')
        for o in (a,b):
            if o['type']!='parametric' or not o.get('timeline') or o['cuts'] or any(abs(v)>1e-8 for v in o['rotation']) or any(abs(v-1)>1e-8 for v in o['scale']):raise ValueError('Usa due corpi parametrici senza rotazione, scala o tagli esterni.')
            if o.get('generated_group')=='enclosure':raise ValueError('Per il case automatico usa le impostazioni di chiusura dedicate.')
            if o.get('assembly_instance_id') or o.get('template_id'):raise ValueError('Scollega il corpo dalla classe prima di applicare una giunzione diretta.')
        sa,sb=map(lambda o:TimelineKernel.build(o['timeline']),(a,b));z=a['timeline']['height'];x,y,d,depth,g=s.x,s.y,s.diameter,s.depth,s.clearance
        tag=tag or 'joint-'+str(uuid4());cyl=cls.cylinder
        def feature(o,suffix,kind,z,d,h,label):
            o['timeline']['features'].append(dict(id=tag+suffix,kind=kind,x=x,y=y,z=z,diameter=d,height=h,label=label,enabled=True))
        if s.kind in ('peg','tongue','trapezoid'):
            if depth+g+.5>sb.BoundingBox().zmax:raise ValueError('La sede cieca richiede almeno 0,5 mm di fondo.')
            if s.kind=='peg':
                cls.require_material(sa,cyl(x,y,z-.3,d,.3),'Base perno')
                cls.require_material(sb,cyl(x,y,0,d+2*g+1,depth+g+.5),'Sede e fondo')
                feature(a,'-male','cylinder_add',z-.01,d,depth+.01,'Giunzione · perno')
                feature(b,'-female','cylinder_cut',-.01,d+2*g,depth+g+.01,'Giunzione · sede')
            else:
                male,female=cls.section(s)
                cls.require_material(sa,cls.prism(male,z-.3,.3),'Base incastro')
                # Include a 0.5 mm material margin around the cavity as well as below it.
                wall=[list(v) for v in Polygon(female).buffer(.5,join_style=2).exterior.coords[:-1]]
                cls.require_material(sb,cls.prism(wall,0,depth+g+.5),'Sede, pareti e fondo')
                label='rettangolare' if s.kind=='tongue' else 'trapezoidale'
                for o,suffix,kind,pts,base,h in [(a,'-male','prism_add',male,z-.01,depth+.01),(b,'-female','prism_cut',female,-.01,depth+g+.01)]:
                    o['timeline']['features'].append(dict(id=tag+suffix,kind=kind,points=pts,z=base,height=h,label='Giunzione · '+label,enabled=True))
        else:
            pilot=d*.82;h=sb.BoundingBox().zmax
            if z-depth<.5:raise ValueError('Il foro pilota deve lasciare almeno 0,5 mm di fondo.')
            cls.require_material(sa,cyl(x,y,z-depth-.5,d+1,depth+.5),'Parete foro pilota')
            cls.require_material(sb,cyl(x,y,0,d+2*g,h),'Foro passante')
            feature(a,'-pilot','cylinder_cut',z-depth,pilot,depth+.01,'Giunzione · foro pilota')
            feature(b,'-hole','cylinder_cut',-.01,d+2*g,h+.02,'Giunzione · foro passante')
        aa,bb=map(lambda o:TimelineKernel.build(o['timeline']),(a,b))
        if aa.intersect(bb.translate((0,0,z))).Volume()>cls.tol:raise ValueError('Interferenza tra i pezzi nella posa di assemblaggio.')
        return a,b,z
