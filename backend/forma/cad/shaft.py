"""Exact shaft profiles; all dimensions in mm, angle in degrees around local +Z."""
import math
import cadquery as cq

class ShaftKernel:
    @staticmethod
    def radius(shape,diameter,clearance=0,key_width=2,key_depth=1):
        r=diameter/2+clearance
        if shape=='square':return math.sqrt(2)*r
        if shape=='hex':return r/math.cos(math.pi/6)
        if shape in ('keyed','spline'):return math.hypot(r+key_depth,key_width/2+clearance)
        return r

    @classmethod
    def cutter(cls,f,z,height):
        r=f.diameter/2;R=r+f.clearance
        wp=cq.Workplane('XY',origin=(0,0,z))
        if f.shape in ('square','hex'):
            n=4 if f.shape=='square' else 6
            radius=cls.radius(f.shape,f.diameter,f.clearance)
            points=[(radius*math.cos((2*i+1)*math.pi/n),radius*math.sin((2*i+1)*math.pi/n)) for i in range(n)]
            tool=wp.polyline(points).close().extrude(height).val()
        else:
            tool=wp.circle(R).extrude(height).val()
            if f.shape in ('keyed','spline'):
                count=f.spline_count if f.shape=='spline' else 1
                half=f.key_width/2+f.clearance
                if half>=R:raise ValueError('Cava troppo larga')
                low=math.sqrt(R*R-half*half)-.05
                high=R+f.key_depth
                tooth=cq.Workplane('XY',origin=((low+high)/2,0,z)).rect(high-low,2*half).extrude(height).val()
                for i in range(count):tool=tool.fuse(tooth.rotate((0,0,0),(0,0,1),360*i/count)).clean()
            if f.shape in ('d','double_d'):
                low=-r+f.flat_depth-f.clearance
                high=-low if f.shape=='double_d' else R
                clip=cq.Workplane('XY',origin=(0,(low+high)/2,z-.01)).rect(2*R+2,high-low).extrude(height+.02).val()
                tool=tool.intersect(clip).clean()
        if f.angle:tool=tool.rotate((0,0,0),(0,0,1),f.angle)
        return tool.translate((f.x,f.y,0))

    @classmethod
    def cutter_on_plane(cls, f, plane, height):
        """Build shaft cutter at local (0,0,0..height) and place on arbitrary inward-facing Plane."""
        local_f = f.model_copy(update={'x': 0.0, 'y': 0.0})
        tool = cls.cutter(local_f, 0.0, height)
        return tool.moved(cq.Location(plane))

    @staticmethod
    def feature(s):
        if s.bore_shape=='round' and not s.bore_clearance:
            return dict(kind='hole',diameter=s.bore,x=0,y=0)
        return dict(kind='shaft_bore',shape=s.bore_shape,diameter=s.bore,flat_depth=s.bore_flat_depth,angle=s.bore_angle,clearance=s.bore_clearance,key_width=s.bore_key_width,key_depth=s.bore_key_depth,spline_count=s.bore_spline_count,label='Foro albero parametrico')
