"""Local-coordinate advanced tooling; all operations use exact OCCT B-reps."""
import cadquery as cq
from shapely.geometry import Polygon as PlanarPolygon
from .sketch import resolved_points
from ..domain.parametric import Rectangle, Circle, Polygon, OrientedExtrusion, RevolveFeature, LoftFeature, SweepFeature, PatternFeature, ShellFeature

from ..domain.mixed_sketch import MixedProfile
from .mixed_sketch import mixed_wire, mixed_wires

class AdvancedKernel:
    @staticmethod
    def wire(section, plane=None):
        frame=section.plane
        wp=cq.Workplane(plane if plane is not None else cq.Plane(origin=frame.origin,xDir=frame.x_dir,normal=frame.normal))
        p=section.profile
        if isinstance(p,MixedProfile): return mixed_wire(p,wp.plane)
        if isinstance(p,Rectangle): wp=wp.center(p.x,p.y).rect(p.width,p.length)
        elif isinstance(p,Circle): wp=wp.center(p.x,p.y).circle(p.radius)
        elif isinstance(p,Polygon):
            points=resolved_points(p)
            polygon=PlanarPolygon(points)
            if not polygon.is_valid or polygon.area<1e-8:raise ValueError('Profilo non valido')
            wp=wp.polyline(points).close()
        return wp.val()

    @classmethod
    def extrude(cls,section,direction,plane=None):
        if isinstance(section.profile,MixedProfile):
            frame=section.plane
            actual=plane if plane is not None else cq.Plane(origin=frame.origin,xDir=frame.x_dir,normal=frame.normal)
            outer,holes=mixed_wires(section.profile,actual)
            return cq.Solid.extrudeLinear(outer,holes,direction)
        return cq.Solid.extrudeLinear(cls.wire(section,plane),[],direction)

    @classmethod
    def tool(cls,f):
        if isinstance(f,(OrientedExtrusion,PatternFeature)):
            v=cq.Vector(*f.section.plane.normal).normalized()*f.height
            return cls.extrude(f.section,v)
        if isinstance(f,RevolveFeature):
            return cq.Solid.revolve(cls.wire(f.section),[],f.angle,f.axis_start,f.axis_end)
        if isinstance(f,LoftFeature):
            return cq.Solid.makeLoft([cls.wire(s) for s in f.sections],ruled=f.ruled)
        if isinstance(f,SweepFeature):
            path=cq.Wire.makePolygon(f.path)
            return cq.Solid.sweep(cls.wire(f.section),[],path,transitionMode='right')
        raise ValueError('Utensile avanzato non supportato')

    @staticmethod
    def checked(tool):
        if not tool.isValid() or len(tool.Solids())!=1 or tool.Volume()<=1e-6:
            raise ValueError('Utensile non valido')
        return tool

    @classmethod
    def apply(cls,shape,f,base_bb=None):
        if isinstance(f,ShellFeature):
            t = float(f.thickness)
            req_depth = float(f.depth) if f.depth is not None else None

            def cavity_shell():
                bb = base_bb if base_bb is not None else shape.BoundingBox()
                eps = 0.02
                if f.opening in ('+Z', '-Z'):
                    w, l, span = bb.xlen - 2 * t, bb.ylen - 2 * t, bb.zlen
                    d = req_depth if req_depth is not None else span - t
                    if w <= 0.1 or l <= 0.1:
                        raise ValueError(f'Spessore parete ({t:g} mm) troppo grande per il solido ({bb.xlen:.1f} × {bb.ylen:.1f} mm).')
                    if d <= 0.05 or d >= span:
                        raise ValueError(f'Profondità svuotamento ({d:g} mm) non valida per altezza {span:.1f} mm.')
                    cx, cy = (bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2
                    z0 = (bb.zmax - d) if f.opening == '+Z' else (bb.zmin - eps)
                    cavity = cq.Workplane('XY', origin=(cx, cy, z0)).rect(w, l).extrude(d + eps).val()
                elif f.opening in ('+X', '-X'):
                    w, l, span = bb.ylen - 2 * t, bb.zlen - 2 * t, bb.xlen
                    d = req_depth if req_depth is not None else span - t
                    if w <= 0.1 or l <= 0.1:
                        raise ValueError(f'Spessore parete ({t:g} mm) troppo grande per la faccia ({bb.ylen:.1f} × {bb.zlen:.1f} mm).')
                    if d <= 0.05 or d >= span:
                        raise ValueError(f'Profondità svuotamento ({d:g} mm) non valida per larghezza {span:.1f} mm.')
                    cy, cz = (bb.ymin + bb.ymax) / 2, (bb.zmin + bb.zmax) / 2
                    x0 = (bb.xmax + eps) if f.opening == '+X' else (bb.xmin - eps)
                    nx = -1 if f.opening == '+X' else 1
                    plane = cq.Plane(origin=(x0, cy, cz), xDir=(0, 1, 0), normal=(nx, 0, 0))
                    cavity = cq.Workplane(plane).rect(w, l).extrude(d + eps).val()
                else:
                    w, l, span = bb.xlen - 2 * t, bb.zlen - 2 * t, bb.ylen
                    d = req_depth if req_depth is not None else span - t
                    if w <= 0.1 or l <= 0.1:
                        raise ValueError(f'Spessore parete ({t:g} mm) troppo grande per la faccia ({bb.xlen:.1f} × {bb.zlen:.1f} mm).')
                    if d <= 0.05 or d >= span:
                        raise ValueError(f'Profondità svuotamento ({d:g} mm) non valida per profondità {span:.1f} mm.')
                    cx, cz = (bb.xmin + bb.xmax) / 2, (bb.zmin + bb.zmax) / 2
                    y0 = (bb.ymax + eps) if f.opening == '+Y' else (bb.ymin - eps)
                    ny = -1 if f.opening == '+Y' else 1
                    plane = cq.Plane(origin=(cx, y0, cz), xDir=(1, 0, 0), normal=(0, ny, 0))
                    cavity = cq.Workplane(plane).rect(w, l).extrude(d + eps).val()
                res = shape.cut(cavity).clean()
                if res.Volume() >= shape.Volume() - 1e-6:
                    raise ValueError('Svuotamento senza asportazione')
                return res

            if req_depth is not None:
                return cavity_shell()
            # Try exact OCCT hollow first; fall back cleanly if prior holes/bosses break hollowing.
            direction = cq.Vector(*{'+X':(1,0,0),'-X':(-1,0,0),'+Y':(0,1,0),'-Y':(0,-1,0),'+Z':(0,0,1),'-Z':(0,0,-1)}[f.opening])
            candidates = [face for face in shape.Faces() if face.geomType()=='PLANE' and face.normalAt().dot(direction)>1-1e-7]
            if candidates:
                extreme = max(face.Center().dot(direction) for face in candidates)
                faces = [face for face in candidates if abs(face.Center().dot(direction)-extreme)<1e-6]
                if len(faces) == 1:
                    try:
                        result = shape.Solids()[0].hollow(faces, -t, kind='intersection').clean()
                        if result.Volume() < shape.Volume() - 1e-6 and result.isValid() and len(result.Solids()) == 1:
                            return result
                    except Exception:
                        pass
            return cavity_shell()
        if isinstance(f,OrientedExtrusion) and f.face_reference is not None:
            from .faces import FaceKernel
            plane=FaceKernel.resolve(shape,f.face_reference)
            direction=plane.zDir*f.height*(1 if f.kind.endswith('_add') else -1)
            tool=cls.checked(cls.extrude(f.section,direction,plane))
        else:
            tool=cls.checked(cls.tool(f))
        tools=[tool]
        if isinstance(f,PatternFeature):
            v=cq.Vector(*f.vector);o=cq.Vector(*f.origin)
            if f.mode=='linear':tools += [tool.translate(v*i) for i in range(1,f.count)]
            elif f.mode=='circular':tools += [tool.rotate(o,o+v,i*f.angle_step) for i in range(1,f.count)]
            else:tools.append(tool.mirror(v,o))
        result=shape
        for item in tools:
            cls.checked(item)
            next_shape=(result.fuse(item) if f.kind.endswith('_add') else result.cut(item)).clean()
            if abs(next_shape.Volume()-result.Volume())<=1e-6:raise ValueError('Utensile senza effetto sul solido')
            if not next_shape.isValid() or len(next_shape.Solids())!=1 or next_shape.Volume()<=1e-6:
                raise ValueError('La lavorazione deve produrre un unico solido valido')
            result=next_shape
        return result
