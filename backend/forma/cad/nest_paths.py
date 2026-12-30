"""Exact line/circular and sampled Bézier wall strips, with independently dimensioned openings.

The canonical recipe stores centreline dimensions, not tessellated geometry.
All additions precede the cuts; no portal may cut another wall or the shell.
"""
from math import hypot, radians, degrees, cos, sin, isfinite
import cadquery as cq
from .parametric import TimelineKernel
from .rounded_box import RoundedBox
from .access import AccessKernel
from ..domain.nest import LineWall, ArcWall, SplineWall
from . import nest_spline

EPS=.02

def length(wall):
    if isinstance(wall,LineWall):return hypot(wall.end[0]-wall.start[0],wall.end[1]-wall.start[1])
    if isinstance(wall,SplineWall):return nest_spline.length(wall)
    return abs(radians(wall.sweep))*wall.radius

def strip(wall,a,b,half):
    """Closed strip between centreline distances a and b (mm)."""
    if isinstance(wall,LineWall):
        x,y=wall.start;dx,dy=wall.end[0]-x,wall.end[1]-y;span=length(wall)
        u,v=dx/span,dy/span
        return dict(kind='polygon',points=[(x+u*d-v*n,y+v*d+u*n) for d,n in ((a,-half),(b,-half),(b,half),(a,half))])
    if isinstance(wall,SplineWall):return nest_spline.strip(wall,a,b,half)
    sign=1 if wall.sweep>0 else -1
    start=wall.start_angle+sign*degrees(a/wall.radius)
    sweep=sign*degrees((b-a)/wall.radius)
    r1,r2=wall.radius+half,wall.radius-half
    if r2<=.1:raise ValueError('Raggio parete curva insufficiente per lo spessore')
    def pt(r,angle):
        x,y=wall.center;t=radians(angle);return (x+r*cos(t),y+r*sin(t))
    end=start+sweep
    return dict(kind='mixed',entities=[
        dict(kind='arc',id='outer',center=wall.center,radius=r1,start_angle=start,sweep=sweep),
        dict(kind='segment',id='end',start=pt(r1,end),end=pt(r2,end)),
        dict(kind='arc',id='inner',center=wall.center,radius=r2,start_angle=end,sweep=-sweep),
        dict(kind='segment',id='start',start=pt(r2,start),end=pt(r1,start))])

def shape(profile,height,z):
    return TimelineKernel.build(dict(profile=profile,height=height)).translate((0,0,z))

def feature(profile,height,z,op,label):
    return dict(kind='oriented_extrude_'+op,section=dict(plane=dict(origin=(0,0,z)),profile=profile),height=height,label=label)

def contained(obj,container,label):
    if obj.cut(container).Volume()>1e-5:raise ValueError(label)

def append_path_walls(s,fs,guides,witnesses,ro,ri,seats):
    if any(v is not None for v in (s.free_walls,s.chamber_widths,s.chamber_splits,s.chamber_passages,s.grid_edges,s.grid_x_splits,s.grid_y_splits)):
        raise ValueError('Pareti paths: non combinare con ricette precedenti')
    f,h=s.floor,s.height
    envelope=shape(RoundedBox.profile(s.width,s.length,ro),h,0)
    cavity=shape(RoundedBox.profile(s.width-2*s.wall,s.length-2*s.wall,ri),h-f,f)
    walls=[]; cuts=[]
    for i,wall in enumerate(s.path_walls or []):
        span=length(wall)
        coords=wall.start+wall.end if isinstance(wall,LineWall) else wall.center if isinstance(wall,ArcWall) else tuple(v for p in wall.points for v in p)
        if not all(isfinite(v) and abs(v)<=1000 for v in coords) or not isfinite(span) or span<3:
            raise ValueError('Percorso parete non valido')
        if isinstance(wall,ArcWall) and (abs(wall.sweep)<1 or wall.radius-wall.thickness/2<=.2):
            raise ValueError('Arco o raggio parete non valido')
        profile=strip(wall,0,span,wall.thickness/2)
        solid=shape(profile,h-f,f)
        contained(solid,envelope,'Parete a percorso fuori dal box')
        # Avoid decorative material entirely buried in the shell.
        if solid.intersect(cavity).Volume()<1e-5:raise ValueError('Parete a percorso fuori dalla cavità')
        for g_idx,guide in enumerate(guides):
            try:AccessKernel.free(solid,guide,f'parete P{i+1} e guida porticina')
            except ValueError as exc:raise ValueError(f'Parete P{i+1} tocca la guida della porticina (uscita #{g_idx+1}): sposta la parete o l’uscita opposta.') from exc
        walls.append(solid)
        fs.append(feature(profile,h-f+EPS,f-EPS,'add',f'Parete percorso {i+1}'))
        last=0.
        for j,entry in enumerate(sorted(wall.entrances,key=lambda e:e.position)):
            a,b=entry.position-entry.width/2,entry.position+entry.width/2
            if a<last+1-1e-8 or b>span-1+1e-8 or entry.height>=h-f-s.rim_thickness:
                raise ValueError('Ingressi fuori parete, troppo vicini o troppo alti')
            last=b
            witness=shape(strip(wall,a,b,wall.thickness/2),entry.height,f)
            cutter_profile=strip(wall,a,b,wall.thickness/2+EPS)
            cutter=shape(cutter_profile,entry.height,f)
            contained(cutter,cavity,'Ingresso a percorso invade la parete esterna')
            for g_idx,guide in enumerate(guides):
                try:AccessKernel.free(cutter,guide,f'porta in P{i+1} e guida porticina')
                except ValueError as exc:raise ValueError(f'Porta {i+1}.{j+1} troppo vicina alla guida della porticina (uscita #{g_idx+1}): spostala lungo la parete.') from exc
            for seat in seats:AccessKernel.free(cutter,seat,'colonnina e ingresso a percorso')
            witnesses.append(witness)
            cuts.append((i,cutter,feature(cutter_profile,entry.height,f,'cut',f'Ingresso percorso {i+1}.{j+1}')))
    for i,cutter,feat in cuts:
        for j,wall in enumerate(walls):
            if i!=j:AccessKernel.free(wall,cutter,'ingresso e altra parete a percorso')
        fs.append(feat)
