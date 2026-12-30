"""Resolve planar surfaces against the current B-rep, never mesh triangle IDs.
Coordinates in body-local mm; the face frame's +Z points outside material.
"""
import cadquery as cq
from copy import deepcopy
from ..domain.face import FaceReference,FacePick,PlanarFaceAnchor
from ..domain.parametric import FaceFastenerFeature,FaceHatchFeature,FaceCartridgeFeature,FaceOpeningFeature,BodyTimeline,Feature
from ..domain.rigid import euler_matrix,apply
from pydantic import TypeAdapter
from .parametric import TimelineKernel
from .joints import JointKernel

EPS=.02
class FaceKernel:
    @staticmethod
    def prepare(body):
        # JointKernel's primitive conversion works in local coordinates; preserve
        # rotation and compensate the primitive's centred origin in world space.
        if any(abs(v-1)>1e-8 for v in body['scale']):raise ValueError('Scala non unitaria: applica prima la scala')
        base=deepcopy(body);base['rotation']=[0,0,0]
        o=JointKernel.prepare(base)
        o['rotation']=list(body['rotation'])
        offset=tuple(a-b for a,b in zip(o['position'],body['position']))
        o['position']=[a+b for a,b in zip(body['position'],apply(euler_matrix(o['rotation']),offset))]
        return o

    @staticmethod
    def inverse_vector(o,v):
        r=euler_matrix(o['rotation']);return tuple(sum(r[j][i]*v[j] for j in range(3)) for i in range(3))

    @classmethod
    def make_reference(cls,shape,o,pick:FacePick):
        p=cq.Vector(*cls.inverse_vector(o,tuple(a-b for a,b in zip(pick.point,o['position']))))
        n=cq.Vector(*cls.inverse_vector(o,pick.normal)).normalized()
        xd=cq.Vector(*cls.inverse_vector(o,pick.x_dir)) if pick.x_dir is not None else (cq.Vector(1,0,0) if abs(n.x)<.95 else cq.Vector(0,1,0))
        xd=xd-n*xd.dot(n)
        if xd.Length<1e-7:raise ValueError('Direzione U parallela alla normale')
        xd=xd.normalized()
        bb=shape.BoundingBox();fractions=[]
        for k,v in zip('xyz',p.toTuple()):
            lo,hi=getattr(bb,k+'min'),getattr(bb,k+'max');f=(v-lo)/(hi-lo)
            if f<-.001 or f>1.001:raise ValueError('Punto esterno al corpo selezionato')
            fractions.append(max(0,min(1,f)))
        ref=FaceReference(fractions=fractions,normal=n.toTuple(),x_dir=xd.toTuple())
        plane=cls.resolve(shape,ref)
        if (plane.origin-p).Length>.002:raise ValueError('Il punto selezionato non appartiene a una faccia piana con questa normale')
        # Capture the actual selected planar face, not a mesh index.
        # Use plane.origin (already projected onto the plane) so UI rounding
        # to 2-3 decimals never causes a spurious 0-face mismatch.
        pv = cq.Vertex.makeVertex(*plane.origin.toTuple())
        selected=[f for f in shape.Faces() if cls._parallel(f,n) and f.distance(pv)<1e-4]
        if not selected:raise ValueError('Faccia piana non trovata nel punto selezionato: riselezionare la superficie')
        if len(selected)>1:raise ValueError('Riferimento faccia ambiguo: riselezionare la superficie')
        frame=cq.Plane(origin=(0,0,0),xDir=xd,normal=n)
        local=shape.moved(frame.location.inverse);bounds=local.BoundingBox()
        face=selected[0].moved(frame.location.inverse);fb=face.BoundingBox()
        lp=frame.toLocalCoords(plane.origin)
        outer,inner=cls._signature(face)
        ref.anchor=PlanarFaceAnchor(
            uv=(cls._fraction(lp.x,fb.xmin,fb.xlen),cls._fraction(lp.y,fb.ymin,fb.ylen)),
            plane_fraction=cls._fraction(face.Center().z,bounds.zmin,bounds.zlen),
            footprint=cls._footprint(fb,bounds),outer_edges=outer,inner_edges=inner)
        resolved=cls.resolve(shape,ref)
        if (resolved.origin-p).Length>.002:raise ValueError('Ancoraggio faccia non riproducibile')
        return ref

    @staticmethod
    def _parallel(face,n):
        return face.geomType()=='PLANE' and face.normalAt().normalized().dot(n)>1-1e-7

    @staticmethod
    def _signature(face):
        def edges(w):return tuple(sorted(e.geomType() for e in w.Edges()))
        outer=face.outerWire()
        return edges(outer),tuple(sorted(edges(w) for w in face.innerWires()))

    @staticmethod
    def _fraction(value,lo,span):
        if span<1e-8:raise ValueError('Riferimento faccia degenerato')
        f=(value-lo)/span
        if f < -1e-5 or f > 1+1e-5:raise ValueError('Ancoraggio fuori ingombro')
        return max(0.,min(1.,f))

    @classmethod
    def _footprint(cls,fb,bb):
        return tuple(cls._fraction(v,getattr(bb,k+'min'),getattr(bb,k+'len'))
                     for k,v in (('x',fb.xmin),('x',fb.xmax),('y',fb.ymin),('y',fb.ymax)))

    @staticmethod
    def _overlaps(a,b):
        # Conservative gate, never a nearest-face ranking. Require 40% of
        # the larger interval on each normalized axis to overlap.
        for i in (0,2):
            if min(a[i+1],b[i+1])-max(a[i],b[i]) < .4*max(a[i+1]-a[i],b[i+1]-b[i]):return False
        return True

    @classmethod
    def _resolve_anchor(cls,shape,ref,n,x):
        a=ref.anchor
        frame=cq.Plane(origin=(0,0,0),xDir=x,normal=n)
        local=shape.moved(frame.location.inverse);bb=local.BoundingBox()
        z=bb.zmin+a.plane_fraction*bb.zlen
        candidates=[]
        for face in local.Faces():
            if not cls._parallel(face,cq.Vector(0,0,1)):continue
            if abs(face.Center().z-z)>EPS:continue
            if cls._signature(face)!=(a.outer_edges,a.inner_edges):continue
            fb=face.BoundingBox()
            if not cls._overlaps(a.footprint,cls._footprint(fb,bb)):continue
            candidates.append((face,fb))
        if not candidates:raise ValueError('Faccia di riferimento modificata o mancante: riselezionare la superficie')
        if len(candidates)!=1:raise ValueError('Riferimento faccia ambiguo: riselezionare la superficie')
        face,fb=candidates[0]
        q=cq.Vector(fb.xmin+a.uv[0]*fb.xlen,fb.ymin+a.uv[1]*fb.ylen,face.Center().z)
        if face.distance(cq.Vertex.makeVertex(*q.toTuple()))>=1e-4:
            raise ValueError('Ancoraggio fuori dalla faccia: riselezionare la superficie')
        return cq.Plane(origin=frame.toWorldCoords(q),xDir=x,normal=n)

    @classmethod
    def resolve(cls,shape,ref):
        bb=shape.BoundingBox();p=cq.Vector(*(getattr(bb,k+'min')+f*getattr(bb,k+'len') for k,f in zip('xyz',ref.fractions)))
        n=cq.Vector(*ref.normal);x=cq.Vector(*ref.x_dir)
        if n.Length<1e-8 or x.Length<1e-8:raise ValueError('Riferimento faccia nullo')
        n=n.normalized();x=x-n*x.dot(n)
        if x.Length<1e-8:raise ValueError('Riferimento faccia degenerato')
        x=x.normalized()
        if ref.anchor is not None:return cls._resolve_anchor(shape,ref,n,x)
        candidates=[]
        for face in shape.Faces():
            if face.geomType()!='PLANE' or face.normalAt().normalized().dot(n)<1-1e-7:continue
            delta=(p-face.Center()).dot(n);q=p-n*delta
            if face.distance(cq.Vertex.makeVertex(*q.toTuple()))<1e-6:
                candidates.append((abs(delta),q))
        if not candidates:raise ValueError('Faccia piana di riferimento non trovata: riselezionare la superficie')
        # A shell can have another parallel face behind the selected exterior.
        # Only accept a unique plane at the predicted position, never jump to it.
        candidates.sort(key=lambda c:c[0])
        if candidates[0][0]>.02:raise ValueError('Faccia spostata rispetto al riferimento: riselezionare la superficie')
        if len(candidates)>1 and candidates[1][0]-candidates[0][0]<1e-5:raise ValueError('Riferimento faccia ambiguo: riselezionare la superficie')
        return cq.Plane(origin=candidates[0][1],xDir=x,normal=n)

    @staticmethod
    def _apply_tools(shape,tools):
        adapter=TypeAdapter(Feature)
        for f in tools:
            shape=TimelineKernel.apply(shape,adapter.validate_python(f));TimelineKernel.check(shape)
        return shape

    @classmethod
    def apply(cls,shape,f):
        from .access import AccessKernel
        plane=cls.resolve(shape,f.reference);local=shape.moved(plane.location.inverse)
        if isinstance(f,FaceFastenerFeature):
            positions=TimelineKernel.symmetric_positions(f.x,f.y,getattr(f,'mirror_x',False),getattr(f,'mirror_y',False))
            result=local
            for idx,(px,py) in enumerate(positions):
                pf=f.model_copy(update={'x':px,'y':py})
                tools=AccessKernel.fastener_features(result,pf,f'{f.id}-{idx}',top=0.)
                result=cls._apply_tools(result,tools)
        elif isinstance(f,FaceOpeningFeature):
            def box(w,l,z,h):return cq.Workplane('XY',origin=(0,0,z)).rect(w,l).extrude(h).val()
            # Check the border on the actual face surface so an opening crossing a prior
            # blind shell cavity / step cleanly cuts both the solid base and thin wall.
            check_depth=min(f.depth,.25)
            ring=box(f.width+2*f.border,f.length+2*f.border,-check_depth,check_depth).cut(box(f.width,f.length,-check_depth-EPS,check_depth+2*EPS))
            JointKernel.require_material(local,ring,'Bordo apertura')
            cutter=box(f.width,f.length,-f.depth-EPS,f.depth+2*EPS)
            if local.intersect(cutter).Volume()<1e-5:raise ValueError('Apertura senza materiale da tagliare')
            result=local.cut(cutter).clean()
            if f.through:
                # Probe immediately below the specified wall depth, not the opposite wall.
                probe=box(f.width,f.length,-f.depth-.15,.1)
                if result.intersect(probe).Volume()>1e-5:raise ValueError('Apertura non passante alla profondità indicata: aumenta Profondità o disattiva «Verifica passaggio»')
        elif isinstance(f,FaceCartridgeFeature):
            from .cartridge_mount import machine
            result=machine(local,f)
        else:
            # Hatch layout is defined on a plane whose frame top is zero.
            if f.layout=='print':raise ValueError('Sportello montato: scegli posa chiusa o aperta')
            parts,_=AccessKernel.hatch(f);frame=parts[0];p=frame['timeline']['profile'];depth=f.frame_thickness
            tool=cq.Workplane('XY',origin=(0,0,-depth)).rect(p['width'],p['length']).extrude(depth).val()
            JointKernel.require_material(local,tool,'Area piana per telaio sportellino')
            tools=[{**v,'z':v['z']-depth} for v in frame['timeline']['features']]
            result=cls._apply_tools(local,tools)
            travel=f.opening_length+f.overlap+f.clearance
            # Check every sampled panel pose against the actual host, not just its template.
            panel=AccessKernel.shape(parts[1]).translate((0,0,-depth))
            for i in range(9):AccessKernel.free(result,panel.translate((0,travel*i/8,0)),'sportello sulla superficie selezionata')
            for part in parts[2:]:AccessKernel.free(result,AccessKernel.shape(part).translate((0,0,-depth)),'fermo sulla superficie selezionata')
            # The opening must communicate with the cavity immediately behind the wall.
            probe=cq.Workplane('XY',origin=(0,-travel/2,-depth-.15)).rect(f.opening_width,f.opening_length).extrude(.1).val()
            if result.intersect(probe).Volume()>1e-5:raise ValueError('Spessore parete errato: apertura sportello ostruita')
        result=result.moved(plane.location);TimelineKernel.check(result);return result

    @classmethod
    def part(cls,host,recipe):
        from .access import AccessKernel
        from .geometry import transform
        t=deepcopy(host['timeline']);features=t['features'];index=next((i for i,f in enumerate(features) if f['id']==recipe.feature_id),None)
        if index is None:raise ValueError('Lavorazione sportello sorgente mancante')
        if features[index]['kind']=='face_cartridge':
            from .cartridge_mount import parts as cartridge_parts
            f=FaceCartridgeFeature.model_validate(features[index])
            if not f.enabled:raise ValueError('Cartuccia sorgente sospesa')
            t['features']=features[:index];plane=cls.resolve(TimelineKernel.build(t),f.reference)
            p=next((v for v in cartridge_parts(f) if v['mechanical_role']==recipe.role),None)
            if p is None:raise ValueError('Ruolo cartuccia non disponibile')
            return transform(AccessKernel.shape(p).translate((0,0,-f.recess_depth)).moved(plane.location),host)
        f=FaceHatchFeature.model_validate(features[index])
        if not f.enabled:raise ValueError('Sportello sorgente sospeso')
        t['features']=features[:index];shape=TimelineKernel.build(t);plane=cls.resolve(shape,f.reference)
        parts,_=AccessKernel.hatch(f)
        p=next((v for v in parts if v['mechanical_role']==recipe.role),None)
        if p is None:raise ValueError('Ruolo sportello non disponibile: aggiorna la ricetta')
        travel=f.opening_length+f.overlap+f.clearance if f.layout=='open' and recipe.role=='panel' else 0
        s=AccessKernel.shape(p).translate((0,travel,-f.frame_thickness)).moved(plane.location)
        return transform(s,host)
