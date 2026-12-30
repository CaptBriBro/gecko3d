"""Exact rounded rectangular contours shared by reusable enclosure recipes (mm)."""
from math import hypot, isfinite
from .mechanisms import MechanismKernel as M

class RoundedBox:
    @staticmethod
    def radii(w,l,t,outer,inner):
        if not isfinite(outer) or not isfinite(inner) or outer<0 or inner< -1 or (inner<0 and inner!=-1):
            raise ValueError('Raggi angoli non validi')
        ri=max(0,outer-t) if inner==-1 else inner
        if min(w,l)<=2*t or outer>=min(w,l)/2 or ri>=min(w-2*t,l-2*t)/2:
            raise ValueError('Raggio angoli troppo grande per la scatola')
        if ri+1e-8<max(0,outer-t):raise ValueError('Raggio interno insufficiente: spessore parete agli angoli')
        return outer,ri

    @staticmethod
    def profile(w,l,r,cx=0,cy=0):
        if not 0<=r<min(w,l)/2:raise ValueError('Raggio profilo incompatibile')
        if not r:return dict(kind='rectangle',x=cx,y=cy,width=w,length=l) if (cx or cy) else M.rect(w,l)
        x,y=w/2,l/2
        e=[]
        for i,(a,b,c,angle) in enumerate([
          ((-x+r+cx,-y+cy),(x-r+cx,-y+cy),(x-r+cx,-y+r+cy),-90),
          ((x+cx,-y+r+cy),(x+cx,y-r+cy),(x-r+cx,y-r+cy),0),
          ((x-r+cx,y+cy),(-x+r+cx,y+cy),(-x+r+cx,y-r+cy),90),
          ((-x+cx,y-r+cy),(-x+cx,-y+r+cy),(-x+r+cx,-y+r+cy),180)]):
            e.extend([dict(kind='segment',id=f's{i}',start=a,end=b),dict(kind='arc',id=f'a{i}',center=c,radius=r,start_angle=angle,sweep=90)])
        return dict(kind='mixed',entities=e)

    @classmethod
    def feature(cls,fs,op,z,w,l,h,r,label,cx=0,cy=0):
        if r:
            fs.append(dict(kind='oriented_extrude_'+op,section=dict(plane=dict(origin=(0,0,z)),profile=cls.profile(w,l,r,cx,cy)),height=h,label=label))
        else:
            fs.append(dict(kind='box_'+op,x=cx,y=cy,z=z,width=w,length=l,height=h,label=label))

    @staticmethod
    def contains(w,l,r,x,y,margin=0):
        # Signed distance to a rounded rectangle; margin is required material around point.
        a=abs(x)-(w/2-r);b=abs(y)-(l/2-r)
        distance=hypot(max(a,0),max(b,0))+min(max(a,b),0)-r
        return distance<=-margin+1e-8
