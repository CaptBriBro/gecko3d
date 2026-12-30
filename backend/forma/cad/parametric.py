"""Exact B-rep feature evaluation; independent of API, DB, and UI."""
import cadquery as cq
from shapely.geometry import Polygon as PlanarPolygon
from .sketch import resolved_points
from ..domain.parametric import OrientedExtrusion, RevolveFeature, LoftFeature, SweepFeature, PatternFeature, FeaturePattern, ShellFeature, BodyTimeline, Rectangle, Circle, Polygon, Hole, Pocket, Boss, Fillet, Chamfer, BoxFeature, CylinderFeature, PolygonCut, PrismFeature, ShaftBore, HelicalThread, FaceFastenerFeature, FaceHatchFeature,FaceCartridgeFeature, FaceOpeningFeature, FaceGridFeature, FaceCouplingFeature, FaceJointFeature

from ..domain.mixed_sketch import MixedProfile
from .mixed_sketch import mixed_wires

class TimelineKernel:
    tolerance = 1e-6

    @staticmethod
    def symmetric_positions(x, y, mirror_x=False, mirror_y=False):
        """Return deduplicated (u, v) coordinates for optional X/Y mirroring around face center."""
        xs = [float(x)]
        if mirror_x and abs(float(x)) > 1e-6:
            xs.append(-float(x))
        ys = [float(y)]
        if mirror_y and abs(float(y)) > 1e-6:
            ys.append(-float(y))
        return [(px, py) for px in xs for py in ys]

    @staticmethod
    def face_cut_frame(bb, face, u, v, eps=0.02):
        """Return (cq.Plane facing inward from outer face, depth_span_mm)."""
        cx = (bb.xmin + bb.xmax) / 2
        cy = (bb.ymin + bb.ymax) / 2
        cz = (bb.zmin + bb.zmax) / 2
        if face == '+Z':
            return cq.Plane(origin=(u, v, bb.zmax + eps), xDir=(1, 0, 0), normal=(0, 0, -1)), bb.zlen
        if face == '-Z':
            return cq.Plane(origin=(u, v, bb.zmin - eps), xDir=(1, 0, 0), normal=(0, 0, 1)), bb.zlen
        if face == '+X':
            return cq.Plane(origin=(bb.xmax + eps, cy + u, cz + v), xDir=(0, 1, 0), normal=(-1, 0, 0)), bb.xlen
        if face == '-X':
            return cq.Plane(origin=(bb.xmin - eps, cy + u, cz + v), xDir=(0, 1, 0), normal=(1, 0, 0)), bb.xlen
        if face == '+Y':
            return cq.Plane(origin=(cx + u, bb.ymax + eps, cz + v), xDir=(1, 0, 0), normal=(0, -1, 0)), bb.ylen
        if face == '-Y':
            return cq.Plane(origin=(cx + u, bb.ymin - eps, cz + v), xDir=(1, 0, 0), normal=(0, 1, 0)), bb.ylen
        raise ValueError(f'Faccia non supportata: {face}')

    @classmethod
    def nested_pocket_start_depth(cls, prior_features, face, px, py, base_bb=None):
        """Return effective start depth when cutting/fusing inside an earlier blind pocket or explicit-depth shell on the same face."""
        best = 0.0
        for pf in prior_features:
            if not getattr(pf, 'enabled', True):
                continue
            if isinstance(pf, ShellFeature) and pf.depth is not None and pf.opening == face and base_bb is not None:
                t = float(pf.thickness)
                if face in ('+Z', '-Z'):
                    inside = (base_bb.xmin + t <= px <= base_bb.xmax - t) and (base_bb.ymin + t <= py <= base_bb.ymax - t)
                elif face in ('+X', '-X'):
                    hw, hh = base_bb.ylen / 2 - t, base_bb.zlen / 2 - t
                    inside = (-hw <= px <= hw) and (-hh <= py <= hh)
                else:
                    hw, hh = base_bb.xlen / 2 - t, base_bb.zlen / 2 - t
                    inside = (-hw <= px <= hw) and (-hh <= py <= hh)
                if inside:
                    best = max(best, float(pf.depth))
                continue
            if not isinstance(pf, Pocket):
                continue
            if (getattr(pf, 'face', '+Z') or '+Z') != face or pf.through:
                continue
            hw, hh = pf.width / 2.0, pf.length / 2.0
            for sx, sy in cls.symmetric_positions(pf.x, pf.y, getattr(pf, 'mirror_x', False), getattr(pf, 'mirror_y', False)):
                if sx - hw <= px <= sx + hw and sy - hh <= py <= sy + hh:
                    base = cls.nested_pocket_start_depth(
                        prior_features[:prior_features.index(pf)], face, sx, sy, base_bb=base_bb
                    ) if getattr(pf, 'start_depth', 0.0) <= 0 else float(pf.start_depth)
                    best = max(best, base + float(pf.depth))
        return best

    @classmethod
    def build(cls, data):
        timeline = BodyTimeline.model_validate(data)
        shape = cls.extrusion(timeline)
        base_bb = shape.BoundingBox()
        cls.check(shape)
        coupling_base = None
        # Keep B-rep snapshots only for sources actually referenced by enabled patterns.
        targets = {f.source_id for f in timeline.features if isinstance(f,FeaturePattern) and f.enabled}
        deltas = {}
        for index, feature in enumerate(timeline.features, 1):
            if not feature.enabled:
                continue
            try:
                before = shape
                if isinstance(feature, FeaturePattern):
                    from .feature_pattern import FeaturePatternKernel
                    shape = FeaturePatternKernel.apply(shape,feature,deltas[feature.source_id])
                elif isinstance(feature, FaceCouplingFeature):
                    from .coupling import CouplingKernel
                    if coupling_base is None: coupling_base = shape
                    shape = CouplingKernel.apply(shape, feature, reference_shape=coupling_base)
                else:
                    shape = cls.apply(shape, feature, prior_features=timeline.features[:index - 1], base_bb=base_bb)
                cls.check(shape)
                if feature.id in targets:
                    from .feature_pattern import FeaturePatternKernel
                    deltas[feature.id] = FeaturePatternKernel.delta(before,shape)
            except Exception as exc:
                raise ValueError(f'Lavorazione {index} ({feature.kind}): {exc}') from exc
        return shape

    @staticmethod
    def extrusion(timeline):
        p = timeline.profile
        wp = cq.Workplane('XY')
        if isinstance(p,MixedProfile):
            if timeline.twist_degrees or timeline.top_scale!=1: raise ValueError('Profilo misto: torsione e scala superiore non supportate')
            outer,holes=mixed_wires(p,wp.plane)
            return cq.Solid.extrudeLinear(outer,holes,cq.Vector(0,0,timeline.height))
        if isinstance(p, Rectangle):
            wp = wp.center(p.x,p.y).rect(p.width,p.length)
        elif isinstance(p, Circle):
            wp = wp.center(p.x,p.y).circle(p.radius)
        elif isinstance(p, Polygon):
            points = resolved_points(p)
            polygon = PlanarPolygon(points)
            if not polygon.is_valid or polygon.area < 1e-8:
                raise ValueError('Profilo auto-intersecante o area nulla')
            wp = wp.polyline(points).close()
        if timeline.twist_degrees or timeline.top_scale!=1:
            if not isinstance(p,Polygon):raise ValueError('Loft dentato richiede un profilo poligonale')
            import math
            # Ruled sections keep the bounded polygon approximation explicit.
            count=max(1,math.ceil(abs(timeline.twist_degrees)/5))
            wires=[]
            for i in range(count+1):
                t=i/count; a=math.radians(timeline.twist_degrees*t); k=1+(timeline.top_scale-1)*t
                pts=[(k*(x*math.cos(a)-y*math.sin(a)),k*(x*math.sin(a)+y*math.cos(a))) for x,y in points]
                wires.append(cq.Workplane('XY',origin=(0,0,t*timeline.height)).polyline(pts).close().val())
            return cq.Solid.makeLoft(wires,ruled=True)
        return wp.extrude(timeline.height).val()

    @classmethod
    def check(cls, shape):
        if not shape.isValid() or len(shape.Solids()) != 1 or shape.Volume() <= cls.tolerance:
            raise ValueError('La lavorazione deve produrre un unico solido valido')

    @classmethod
    def apply(cls, shape, f, prior_features=(), base_bb=None):
        if isinstance(f,(OrientedExtrusion,RevolveFeature,LoftFeature,SweepFeature,PatternFeature,ShellFeature)):
            from .advanced import AdvancedKernel
            return AdvancedKernel.apply(shape,f,base_bb=base_bb)
        if isinstance(f, FaceCouplingFeature):
            from .coupling import CouplingKernel
            return CouplingKernel.apply(shape, f)
        if isinstance(f, FaceJointFeature):
            from .coupling import CouplingKernel
            from .faces import FaceKernel
            mx = bool(getattr(f, 'mirror_x', False))
            my = bool(getattr(f, 'mirror_y', False))
            if not mx and not my:
                return CouplingKernel.apply(shape, f)
            plane = FaceKernel.resolve(shape, f.reference)
            local = shape.moved(plane.location.inverse)
            bb_l = local.BoundingBox()
            # Offset in face-local U/V relative to the face center so mirroring stays symmetric.
            fc_u = (bb_l.xmin + bb_l.xmax) / 2.0
            fc_v = (bb_l.ymin + bb_l.ymax) / 2.0
            positions = cls.symmetric_positions(-fc_u, -fc_v, mx, my)
            result = local
            for du, dv in positions:
                tu, tv = fc_u + du, fc_v + dv
                shifted = result.translate((-tu, -tv, 0))
                from ..domain.face import FaceReference
                rbb = shifted.BoundingBox()
                fx = (0 - rbb.xmin) / max(1e-8, rbb.xlen)
                fy = (0 - rbb.ymin) / max(1e-8, rbb.ylen)
                fz = (0 - rbb.zmin) / max(1e-8, rbb.zlen)
                local_ref = FaceReference(
                    fractions=(max(0.0, min(1.0, fx)), max(0.0, min(1.0, fy)), max(0.0, min(1.0, fz))),
                    normal=(0.0, 0.0, 1.0),
                    x_dir=(1.0, 0.0, 0.0),
                )
                sf = f.model_copy(update={'reference': local_ref, 'mirror_x': False, 'mirror_y': False})
                result = CouplingKernel.apply(shifted, sf).translate((tu, tv, 0))
            return result.moved(plane.location)
        if isinstance(f,FaceGridFeature):
            from .surface_grid import perforate
            return perforate(shape,f.reference,f)[0]
        if isinstance(f,(FaceFastenerFeature,FaceHatchFeature,FaceCartridgeFeature,FaceOpeningFeature)):
            from .faces import FaceKernel
            return FaceKernel.apply(shape,f)
        if isinstance(f,PrismFeature):
            polygon=PlanarPolygon(f.points)
            if not polygon.is_valid or polygon.area<1e-8:raise ValueError('Profilo del prisma non valido')
            plane = 'XY' if f.plane=='xy' else cq.Plane(origin=(0,f.z,0), xDir=(1,0,0), normal=(0,-1,0))
            tool=(cq.Workplane(plane,origin=(0,0,f.z)) if f.plane=='xy' else cq.Workplane(plane)).polyline(f.points).close().extrude(f.height).val()
            result=(shape.fuse(tool) if f.kind=='prism_add' else shape.cut(tool)).clean()
            if abs(result.Volume()-shape.Volume())<=cls.tolerance:raise ValueError('Utensile senza effetto sul solido')
            return result
        if isinstance(f,(BoxFeature,CylinderFeature)):
            if isinstance(f,CylinderFeature) and f.axis!='z':
                tool=cq.Solid.makeCylinder(f.diameter/2,f.height,cq.Vector(f.x,f.y,f.z),cq.Vector(*({'x':(1,0,0),'y':(0,1,0)}[f.axis])))
            else:
                wp = cq.Workplane('XY', origin=(f.x,f.y,f.z))
                wp = wp.rect(f.width,f.length) if isinstance(f,BoxFeature) else wp.circle(f.diameter/2)
                tool = wp.extrude(f.height).val()
            result = (shape.fuse(tool) if f.kind.endswith('_add') else shape.cut(tool)).clean()
            if abs(result.Volume()-shape.Volume()) <= cls.tolerance:
                if f.kind=='box_add' and f.id.startswith('auto-') and (f.label or '').startswith('Battuta PCB '):return shape
                raise ValueError('Utensile senza effetto sul solido')
            return result
        bb = shape.BoundingBox()
        top = bb.zmax
        if isinstance(f,HelicalThread):
            from .thread import ThreadKernel
            return ThreadKernel.apply(shape,f)
        if isinstance(f,ShaftBore):
            from .shaft import ShaftKernel
            face = getattr(f, 'face', '+Z') or '+Z'
            positions = cls.symmetric_positions(f.x, f.y, getattr(f, 'mirror_x', False), getattr(f, 'mirror_y', False))
            result = shape
            for px, py in positions:
                pf = f.model_copy(update={'x': px, 'y': py})
                start_d = (
                    cls.nested_pocket_start_depth(prior_features, face, px, py, base_bb=base_bb)
                    if (pf.blind_depth is not None and prior_features)
                    else 0.0
                )
                if face == '+Z':
                    depth = pf.blind_depth or bb.zlen
                    if pf.blind_depth is not None and start_d + depth >= bb.zlen:
                        raise ValueError('Sede cieca troppo profonda')
                    z = bb.zmin - .01 if pf.side == 'bottom' or pf.blind_depth is None else bb.zmax - start_d - depth
                    extra = .02 if pf.blind_depth is None else .02
                    tool = ShaftKernel.cutter(pf, z, depth + extra)
                else:
                    plane, span = cls.face_cut_frame(bb, face, px, py, eps=0.02 - start_d)
                    depth = pf.blind_depth if pf.blind_depth is not None else span
                    if pf.blind_depth is not None and start_d + depth >= span:
                        raise ValueError('Sede cieca troppo profonda')
                    cut_len = depth + (0.04 if pf.blind_depth is None else 0.02)
                    tool = ShaftKernel.cutter_on_plane(pf, plane, cut_len)
                result = result.cut(tool).clean()
            if shape.Volume() - result.Volume() <= cls.tolerance:
                raise ValueError(
                    f'Taglio albero senza effetto su faccia {face}: sposta Centro X/Y sul materiale o cambia faccia.'
                )
            return result
        if isinstance(f,PolygonCut):
            polygon=PlanarPolygon(f.points)
            if not polygon.is_valid or polygon.area<1e-8:raise ValueError('Profilo del taglio non valido')
            tool=cq.Workplane('XY',origin=(0,0,bb.zmin-.01)).polyline(f.points).close().extrude(bb.zlen+.02).val()
            result=shape.cut(tool).clean()
            if shape.Volume()-result.Volume()<=cls.tolerance:raise ValueError('Taglio senza effetto')
            return result
        if isinstance(f,(Hole,Pocket)):
            face = getattr(f, 'face', '+Z') or '+Z'
            positions = cls.symmetric_positions(f.x, f.y, getattr(f, 'mirror_x', False), getattr(f, 'mirror_y', False))
            explicit_start = float(getattr(f, 'start_depth', 0.0) or 0.0)
            result = shape
            for px, py in positions:
                start_d = explicit_start
                if not f.through and start_d <= 0 and prior_features:
                    start_d = cls.nested_pocket_start_depth(prior_features, face, px, py, base_bb=base_bb)
                if face == '+Z':
                    cut_top = top - start_d
                    bottom = bb.zmin - 0.01 if f.through else cut_top - f.depth
                    wp = cq.Workplane('XY', origin=(px, py, bottom))
                    wp = wp.circle(f.diameter / 2) if isinstance(f, Hole) else wp.rect(f.width, f.length)
                    cutter = wp.extrude(cut_top - bottom + .02).val()
                else:
                    plane, span = cls.face_cut_frame(bb, face, px, py, eps=0.02 - start_d)
                    cut_len = (span + 0.04) if f.through else (f.depth + 0.02)
                    wp = cq.Workplane(plane)
                    wp = wp.circle(f.diameter / 2) if isinstance(f, Hole) else wp.rect(f.width, f.length)
                    cutter = wp.extrude(cut_len).val()
                result = result.cut(cutter).clean()
            if shape.Volume() - result.Volume() <= cls.tolerance:
                label = 'Il foro' if isinstance(f, Hole) else 'La tasca'
                raise ValueError(
                    f'{label} non tocca il materiale su faccia {face}: sposta il centro su una parete/bordo, '
                    f'attiva «Passante» o scegli un’altra faccia (+Z, −Z, +X, −X, +Y, −Y).'
                )
            return result
        if isinstance(f,Boss):
            face = getattr(f, 'face', '+Z') or '+Z'
            positions = cls.symmetric_positions(f.x, f.y, getattr(f, 'mirror_x', False), getattr(f, 'mirror_y', False))
            result = shape
            for px, py in positions:
                start_d = cls.nested_pocket_start_depth(prior_features, face, px, py, base_bb=base_bb) if prior_features else 0.0
                if face == '+Z':
                    boss_base = top - start_d
                    boss = cq.Workplane('XY', origin=(px, py, boss_base - .001)).circle(f.diameter / 2).extrude(f.height + .001).val()
                else:
                    # Build plane pointing outward so extruding +height adds material externally.
                    inward_plane, _ = cls.face_cut_frame(bb, face, px, py, eps=-0.001 - start_d)
                    outward_plane = cq.Plane(origin=inward_plane.origin, xDir=inward_plane.xDir, normal=-inward_plane.zDir)
                    boss = cq.Workplane(outward_plane).circle(f.diameter / 2).extrude(f.height + .001).val()
                result = result.fuse(boss).clean()
            if len(result.Solids()) != 1:
                raise ValueError(
                    f'Il supporto cilindrico non tocca il solido su faccia {face} (se il pezzo è svuotato o forato qui, sposta Centro X/Y sul materiale).'
                )
            return result
        if isinstance(f,(Fillet,Chamfer)):
            wp = cq.Workplane('XY').newObject([shape])
            selector = {'vertical':'|Z','top':'>Z','bottom':'<Z','all':None}[f.edges]
            wp = wp.edges(selector) if selector else wp.edges()
            if not wp.vals():
                raise ValueError('Nessuno spigolo corrisponde al selettore')
            try:
                return (wp.fillet(f.radius) if isinstance(f,Fillet) else wp.chamfer(f.distance)).val().clean()
            except Exception as exc:
                kind_label = 'Raccordo' if isinstance(f, Fillet) else 'Smusso'
                val = f.radius if isinstance(f, Fillet) else f.distance
                min_dim = min(bb.xlen, bb.ylen, bb.zlen)
                max_safe = max(0.05, round(min_dim * 0.45, 2))
                suggested = max(0.05, round(min_dim * 0.2, 2))
                raise ValueError(
                    f'{kind_label} troppo grande ({val:g} mm) per il solido ({bb.xlen:.1f} × {bb.ylen:.1f} × {bb.zlen:.1f} mm) '
                    f'o spigoli incompatibili: usa un valore ≤ {max_safe:g} mm (es. {suggested:g} mm) o cambia gli spigoli.'
                ) from exc
        raise ValueError('Lavorazione non supportata')
