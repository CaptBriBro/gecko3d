"""Perforate a selected planar B-rep face; preserve boundary and existing holes.
All dimensions mm. No structural, watertightness or curved-mesh claims.
"""
import math
import cadquery as cq

MAX_CANDIDATES=1800
MAX_HOLES=180

def perforate(shape, reference, settings):
    from .faces import FaceKernel
    plane=FaceKernel.resolve(shape,reference)
    local=shape.moved(plane.location.inverse)
    origin=cq.Vertex.makeVertex(0,0,0)
    faces=[f for f in local.Faces() if f.geomType()=='PLANE' and f.normalAt().z>1-1e-7 and f.distance(origin)<1e-6]
    if len(faces)!=1:raise ValueError('Superficie piana non univoca')
    face=faces[0];bounds=face.BoundingBox();edges=face.Wires();s=settings
    pitch=s.pitch;dy=pitch*(math.sqrt(3)/2 if s.pattern in ('hex','triangle','voronoi') else 1)
    half=(pitch-s.web)/2
    # The lattice is anchored to the face bounding-box centre, not the clicked point.
    cx=(bounds.xmin+bounds.xmax)/2;cy=(bounds.ymin+bounds.ymax)/2
    radius=math.hypot(bounds.xlen,bounds.ylen)/2
    nx=math.ceil(radius/pitch)+1;ny=math.ceil(radius/dy)+1
    if (2*nx+1)*(2*ny+1)>MAX_CANDIDATES:raise ValueError('Troppe celle candidate: aumentare il passo')
    theta=math.radians(s.angle);ct,st=math.cos(theta),math.sin(theta)
    def rot(x,y):return cx+ct*x-st*y,cy+st*x+ct*y
    cutters=[];probes=[];areas=[]
    advanced=s.pattern in ('diamond','triangle','voronoi') or s.pitch_right>0 or s.protect_radius>0
    def candidate_wires():
        if advanced:
            from types import SimpleNamespace
            from .grid_patterns import generate_cells
            o=SimpleNamespace(width_mm=bounds.xlen,height_mm=bounds.ylen,border_mm=s.border,web_mm=s.web,pitch_mm=pitch,pitch_right_mm=s.pitch_right or None,pattern=s.pattern,angle_deg=s.angle,seed=s.seed,voxel_mm=0,keepouts=[SimpleNamespace(center_mm=(s.protect_x,s.protect_y),radius_mm=s.protect_radius)] if s.protect_radius else [])
            for poly in generate_cells(o):
                xy=poly.centroid;px,py=cx+xy.x,cy+xy.y
                if s.pattern=='round':
                    radius=max(math.hypot(x-xy.x,y-xy.y) for x,y in poly.exterior.coords)
                    wire=cq.Wire.makeCircle(radius,cq.Vector(px,py,0),cq.Vector(0,0,1))
                else:
                    wire=cq.Wire.makePolygon([cq.Vector(cx+x,cy+y,0) for x,y in list(poly.exterior.coords)[:-1]],close=True)
                yield px,py,wire
            return
        for j in range(-ny,ny+1):
            for i in range(-nx,nx+1):
                x=i*pitch+(pitch/2 if s.pattern=='hex' and j%2 else 0);y=j*dy
                px,py=rot(x,y)
                if px<bounds.xmin+s.border or px>bounds.xmax-s.border or py<bounds.ymin+s.border or py>bounds.ymax-s.border:continue
                if face.distance(cq.Vertex.makeVertex(px,py,0))>1e-6:continue
                if s.pattern=='round':wire=cq.Wire.makeCircle(half,cq.Vector(px,py,0),cq.Vector(0,0,1))
                else:
                    if s.pattern=='square':offsets=[(-half,-half),(half,-half),(half,half),(-half,half)]
                    else:
                        r=2*half/math.sqrt(3);offsets=[(r*math.cos(math.radians(30+60*k)),r*math.sin(math.radians(30+60*k))) for k in range(6)]
                    pts=[cq.Vector(*rot(x+u,y+v),0) for u,v in offsets]
                    wire=cq.Wire.makePolygon(pts,close=True)
                yield px,py,wire
    for px,py,wire in candidate_wires():
        if face.distance(cq.Vertex.makeVertex(px,py,0))>1e-6:continue
        if s.protect_radius:
            keep=cq.Face.makeFromWires(cq.Wire.makeCircle(s.protect_radius,cq.Vector(cx+s.protect_x,cy+s.protect_y,0),cq.Vector(0,0,1)))
            if cq.Face.makeFromWires(wire).intersect(keep).Area()>1e-8:continue
        if any(wire.distance(boundary)<s.border-1e-7 for boundary in edges):continue
        # Boundary distance and centre containment exclude crossing any wire;
        # additionally reject an aperture enclosing a pre-existing interior hole.
        aperture=cq.Face.makeFromWires(wire)
        if abs(face.intersect(aperture).Area()-aperture.Area())>1e-6*max(1,aperture.Area()):continue
        cutters.append(cq.Solid.extrudeLinear(wire,[],cq.Vector(0,0,-s.depth)))
        probes.append(cq.Solid.extrudeLinear(wire.translate((0,0,-s.depth)),[],cq.Vector(0,0,-.02)))
        areas.append(aperture.Area())
        if len(cutters)>MAX_HOLES:raise ValueError('Troppe aperture: aumentare il passo')
    if not cutters:raise ValueError('Nessuna apertura compatibile con bordo, passo e nervature')
    tools=cq.Compound.makeCompound(cutters);probe=cq.Compound.makeCompound(probes)
    expected=sum(areas)*s.depth;tol=max(1e-6,expected*1e-7)
    if abs(local.intersect(tools).Volume()-expected)>tol:raise ValueError('Parete non piena o spessore non uniforme alle aperture')
    if local.intersect(probe).Volume()>1e-6:raise ValueError('Spessore insufficiente: materiale presente dietro le aperture')
    result=local.cut(tools).clean()
    if not result.isValid() or len(result.Solids())!=1 or abs(local.Volume()-result.Volume()-expected)>tol:raise ValueError('Griglia non valida o volume rimosso incompatibile')
    return result.moved(plane.location),dict(pattern=s.pattern,holes=len(cutters),open_area_mm2=sum(areas),face_area_mm2=face.Area(),open_fraction=sum(areas)/face.Area(),removed_mm3=expected,body_fraction=expected/local.Volume(),pitch_mm=pitch,web_mm=s.web,border_mm=s.border,depth_mm=s.depth,cells_per_cm2=(200 if s.pattern=='triangle' else 100)/(pitch*dy),pitch_right_mm=s.pitch_right,protect_radius_mm=s.protect_radius,seed=s.seed)
