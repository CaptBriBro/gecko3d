"""Generic timing-pulley polygon. Pitch is nominal, not a catalog belt standard."""
import math
class TimingKernel:
    @staticmethod
    def profile(teeth,radius,depth):
        if radius<=depth:raise ValueError('Raggio insufficiente')
        points=[]
        for i in range(teeth):
            for f,rad in ((-.5,radius-depth),(-.38,radius-depth),(-.22,radius),(-.11,radius),(0,radius),(.11,radius),(.22,radius),(.38,radius-depth)):
                a=2*math.pi*(i+f)/teeth
                points.append((rad*math.cos(a),rad*math.sin(a)))
        return points
    @staticmethod
    def belt_length(r1,r2,center):
        if center<=r1+r2:raise ValueError('Interasse insufficiente')
        delta=r2-r1
        return 2*math.sqrt(center**2-delta**2)+math.pi*(r1+r2)+2*delta*math.asin(delta/center)

    @staticmethod
    def toothed_loop(teeth,pulley_teeth,pitch,depth,wall):
        """Standalone equal-pulley capsule: teeth spaced by arc length at datum.
        Generic trapezoidal teeth, not a catalog belt or a meshing certificate."""
        r=pulley_teeth*pitch/(2*math.pi);center=(teeth-pulley_teeth)*pitch/2
        if center<=2*r+2 or depth>=min(r,pitch*.45):raise ValueError('Cinghia: interasse o profondità denti non compatibili')
        total=teeth*pitch
        def point(d,offset):
            d=d%total
            if d<center:return (d,-r-offset)
            d-=center
            if d<math.pi*r:
                a=-math.pi/2+d/r;return(center+(r+offset)*math.cos(a),(r+offset)*math.sin(a))
            d-=math.pi*r
            if d<center:return(center-d,r+offset)
            a=math.pi/2+(d-center)/r;return((r+offset)*math.cos(a),(r+offset)*math.sin(a))
        outer=[point(i*total/240,wall) for i in range(240)]
        inner=[point((i+f)*pitch,-depth*k) for i in range(teeth) for f,k in ((0,0),(.15,0),(.35,1),(.65,1),(.85,0),(.95,0))]
        return outer,inner,center
