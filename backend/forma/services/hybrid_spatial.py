"""Bounded orthogonal candidate search with analytic tangent fillets.

Uses the existing CableCurve sagitta bound, conservative carrier/body AABBs and
explicit outward terminal access. Does not modify logical or hybrid recipes.
"""
from math import dist
from hashlib import sha256
import json
from uuid import uuid5,NAMESPACE_URL
from ..domain.models import Project
from ..domain.hybrid import HybridRecipe
from ..domain.hybrid_spatial import HybridSpatialSettings
from ..domain.package_optimizer import SpatialCablePath
from ..domain.prototyping import terminal_mode
from .hybrid import compile_hybrid
from .prototyping import PrototypeService
from .erc import ERCService
from .prototype_geometry import hole_point,world,bbox,intersects
from ..cad.cable import CableCurve

EPS=.05
MAX_WIRES=64
MAX_ATTEMPTS=12000

def union(boxes):return [min(b[i] for b in boxes) for i in range(3)]+[max(b[i+3] for b in boxes) for i in range(3)]
def expand(b,r):return [v-r if i<3 else v+r for i,v in enumerate(b)]
def segment_hits(a,b,box):
    # Closed slab test, also works for curved-path samples (not just axial lines).
    lo,hi=0.,1.
    for i in range(3):
        d=b[i]-a[i]
        if abs(d)<1e-10:
            if not box[i]<=a[i]<=box[i+3]:return False
        else:
            l,h=sorted(((box[i]-a[i])/d,(box[i+3]-a[i])/d));lo=max(lo,l);hi=min(hi,h)
            if lo>hi:return False
    return True

def simplify(points):
    out=[]
    for p in points:
        p=tuple(p)
        if out and dist(out[-1],p)<1e-8:continue
        if len(out)>1:
            a,b=out[-2:];u=[b[i]-a[i] for i in range(3)];v=[p[i]-b[i] for i in range(3)]
            if sum(x*y for x,y in zip(u,v))>0 and abs(dist(a,b)+dist(b,p)-dist(a,p))<1e-8:out.pop()
        out.append(p)
    return tuple(out)

def candidate_paths(a,b,ea,eb,boxes,s):
    # Try a plane and at most one lateral detour; finite search, not complete.
    margin=s.bend_radius+s.diameter/2+s.clearance+EPS
    total=union([*boxes,[*ea,*ea],[*eb,*eb]])
    def coords(axis):
        outer=[total[axis]-margin,total[axis+3]+margin]
        inside=sorted({v for box in boxes for v in (box[axis]-margin,box[axis+3]+margin)},key=lambda v:(abs(v-(ea[axis]+eb[axis])/2),v))[:16]
        return sorted(set([ea[axis],eb[axis],*outer,*inside]))
    found=set()
    for z in coords(2):
        x,y=ea[:2];u,v=eb[:2]
        mids=[[(u,y,z)],[(x,v,z)]]
        mids += [[(k,y,z),(k,v,z)] for k in coords(0)]
        mids += [[(x,k,z),(u,k,z)] for k in coords(1)]
        for mid in mids:
            p=simplify([a,ea,(x,y,z),*mid,(u,v,z),eb,b])
            if len(p)>=2:found.add(p)
    # Opposite access faces need a lateral transition away from the carriers.
    # Use both escape planes and route up/down outside an intervening board.
    for axis in (0,1):
        other=1-axis
        for rail in coords(axis):
            for k in sorted(set([ea[other],eb[other],(ea[other]+eb[other])/2,*coords(other)])):
                c=list(ea);c[axis]=rail;d=list(c);d[other]=k
                e=list(d);e[2]=eb[2];f=list(e);f[other]=eb[other]
                pts=simplify([a,ea,c,d,e,f,eb,b])
                if len(pts)>=2:found.add(pts)
    return sorted(found,key=lambda p:(sum(dist(a,b) for a,b in zip(p,p[1:])),len(p),p))[:s.max_candidates]

def clear_curve(curve,path,obstacles,first_host,last_host,*,bridge=False):
    """Permit contact only at the two outward terminal escape segments.
    Bridges permit contact with their host on the whole short span.
    """
    r=curve.radius(path);pts=curve.points
    for id,box in obstacles:
        if bridge and id==first_host:continue
        inflated=expand(box,r)
        for j,(a,b) in enumerate(zip(pts,pts[1:])):
            if (j==0 and id==first_host) or (j==len(pts)-2 and id==last_host):continue
            if segment_hits(a,b,inflated):return False
    return True

def outward(points,sign,first=True):
    a,b=points[:2] if first else (points[-1],points[-2])
    return abs(a[0]-b[0])<1e-8 and abs(a[1]-b[1])<1e-8 and sign*(b[2]-a[2])>1e-8

def fingerprint(p,r,s):
    return sha256(json.dumps([p.model_dump(mode='json'),r.model_dump(mode='json'),s.model_dump(mode='json')],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def plan_spatial(project,recipe,settings=None):
    p=Project.model_validate(project.model_dump());r=HybridRecipe.model_validate(recipe.model_dump());s=HybridSpatialSettings.model_validate((settings or HybridSpatialSettings()).model_dump())
    compiled,carriers=compile_hybrid(p,r);physical=PrototypeService().check(p,compiled);erc=ERCService().check(p)
    g=physical['geometry'];boards={b.id:b for b in compiled.boards};layouts={b['id']:b for b in g['boards']}
    obstacles=[('board:'+b['id'],b['bounds']) for b in g['boards']]+[('body:'+b['instance_id'],b['bounds']) for b in g['bodies']]
    result=dict(snapshot=fingerprint(p,r,s),status='blocked',physical=physical,erc=erc,carriers=carriers,routes=[],diagnostics=[],case=None,
        note='Studio nominale su inviluppi AABB; nessuna verifica di forza, accessibilità di montaggio, saldabilità o capacità elettrica. Ricalcolare dopo ogni modifica.')
    def warn(code,message):result['diagnostics'].append(dict(code=code,message=message))
    if len(compiled.wires)>MAX_WIRES:warn('WIRE_LIMIT','Studio spaziale: massimo 64 collegamenti');return result
    if not physical['complete'] or not g['valid'] or erc['error_count']:
        warn('ELECTRICAL_OR_GEOMETRY','Completare la continuità, correggere gli errori ERC e gli ingombri prima dello studio');return result
    if g['unmodeled_instances']:
        warn('UNMODELED','Corpi non modellati: '+', '.join(g['unmodeled_instances']))
        if not s.allow_unmodeled:return result
    if any(abs(v)>900 for _,box in obstacles for v in box):warn('BOUNDS','Coordinate studio oltre ±900 mm');return result
    curves=[];failed=False;total_attempts=0
    def terminal(h):
        b=boards[h.board];mode=terminal_mode(b,h.column);sign=1 if mode=='plug' else -1
        pt=hole_point(b,h.row,h.column,'top' if sign==1 else 'bottom')
        # For declared solderable module terminals on the top surface, use the actual face.
        if b.kind=='terminal_block' and abs(pt[2]-layouts[b.id]['bounds'][5])<1e-7:sign=1
        bounds=layouts[b.id]['bounds'];face=bounds[5] if sign==1 else bounds[2]
        if abs(pt[2]-face)>1e-7:raise ValueError('Terminale non sulla faccia esterna nominale')
        z=face+sign*(s.bend_radius+s.diameter/2+s.clearance+EPS+.2)
        return tuple(pt), (pt[0],pt[1],z),sign
    for idx,w in enumerate(compiled.wires):
        a,ea,sa=terminal(w.first);b,eb,sb=terminal(w.second);ha,hb='board:'+w.first.board,'board:'+w.second.board
        is_bridge=w.kind=='solder_bridge';found=None;attempts=0
        if is_bridge:
            candidates=[(a,b)] if dist(a,b)<=s.max_bridge_span else []
        else:candidates=candidate_paths(a,b,ea,eb,[box for _,box in obstacles]+[c.bounds(path) for path,c in curves],s)
        for pts in candidates:
            if total_attempts>=MAX_ATTEMPTS:break
            attempts+=1;total_attempts+=1
            if not is_bridge and (not outward(pts,sa) or not outward(pts,sb,False)):continue
            if not is_bridge and sum(dist(a,b) for a,b in zip(pts,pts[1:]))>s.max_length+len(pts)*s.bend_radius:continue
            # Cheap raw-polyline test with only the intended access segments exempt.
            if not is_bridge:
                rad=s.diameter/2+s.clearance
                if any(segment_hits(c,d,expand(box,rad)) for id,box in obstacles for j,(c,d) in enumerate(zip(pts,pts[1:])) if not ((j==0 and id==ha) or (j==len(pts)-2 and id==hb))):continue
            try:
                path=SpatialCablePath(name=f'wire-{idx}',points=pts,diameter=s.bridge_diameter if is_bridge else s.diameter,clearance=s.clearance,min_bend_radius=0 if is_bridge else s.bend_radius)
                curve=CableCurve.from_path(path)
            except ValueError:continue
            if curve.length>s.max_length or not clear_curve(curve,path,obstacles,ha,hb,bridge=is_bridge):continue
            if any(curve.overlaps(other,curve.radius(path)+other.radius(op)) for op,other in curves):continue
            found=(path,curve);break
        entry=dict(index=idx,kind=w.kind,first=w.first.model_dump(),second=w.second.model_dump(),attempts=attempts,status='unrouted')
        if found:
            path,curve=found;curves.append(found);entry.update(status='routed',path=path.model_dump(mode='json'),centerline=[list(v) for v in curve.points],length_mm=curve.length,bends=curve.bends,bounds=curve.bounds(path),envelope_radius=curve.radius(path))
        else:failed=True;warn('PATH_UNAVAILABLE',f'Collegamento {idx}: nessun percorso trovato nei candidati consentiti')
        result['routes'].append(entry)
    result['candidate_checks']=total_attempts
    if failed:
        if total_attempts>=MAX_ATTEMPTS:warn('SEARCH_LIMIT','Limite totale di ricerca raggiunto')
        result['status']='partial';return result
    result['status']='routed'
    try:result['case']=build_case(p,s,boards,layouts,obstacles,curves)
    except ValueError as exc:warn('CASE_BLOCKED',str(exc));return result
    result['case']['provisional']=bool(g['unmodeled_instances'])
    result['status']='complete';return result

def build_case(p,s,boards,layouts,obstacles,curves):
    """Independent CAD proposal using existing enclosure timeline and B-rep kernel."""
    from ..cad.enclosure import EnclosureRecipe
    from ..cad.geometry import solid
    import cadquery as cq
    from ..cad.model import validate
    allboxes=[b for _,b in obstacles]+[c.bounds(path) for path,c in curves]
    inner=expand(union(allboxes),s.case_clearance)
    iw,il,ih=[inner[i+3]-inner[i] for i in range(3)]
    w,l,h=iw+2*s.wall,il+2*s.wall,ih+s.floor
    if any(a>b for a,b in zip((w,l,h+s.lid),s.max_outer)):raise ValueError('Contenitore oltre le dimensioni massime')
    cx,cy=(inner[0]+inner[3])/2,(inner[1]+inner[4])/2;z=inner[2]-s.floor
    # Separate namespace: never overwrite the existing enclosure or persistent case.
    namespace=p.id+'/hybrid-spatial'
    body=EnclosureRecipe(namespace,'body','Case ibrido · corpo',w,l,h,(cx,cy,z),'#759cb7')
    body.box('cavity','cut',0,0,s.floor,iw,il,ih+.02,'Cavità assemblaggio ibrido')
    support_boxes=[];support_report=[]
    for i,pad in enumerate(s.supports):
        if pad.board not in boards:raise ValueError('Appoggio: basetta inesistente')
        b=boards[pad.board];layout=layouts[b.id];x0,y0,x1,y1=layout['rect'];rect=[pad.x-pad.width/2,pad.y-pad.length/2,pad.x+pad.width/2,pad.y+pad.length/2]
        if rect[0]<x0 or rect[1]<y0 or rect[2]>x1 or rect[3]>y1:raise ValueError('Appoggio fuori sagoma della basetta')
        bottom=layout['bounds'][2];box=bbox(b,rect,inner[2]-b.origin[2],bottom-b.origin[2]);bw,bl,bh=[box[j+3]-box[j] for j in range(3)]
        if bh<.8:raise ValueError('Appoggio troppo basso')
        if any(intersects(box,other) for _,other in obstacles) or any(intersects(box,other) for other in support_boxes):raise ValueError('Appoggio interferisce con supporto o componente')
        if any(any(segment_hits(a,b,expand(box,c.radius(path))) for a,b in zip(c.points,c.points[1:])) for path,c in curves):raise ValueError('Appoggio interferisce con cablaggio')
        support_boxes.append(box);body.box(f'support-{i}','add',(box[0]+box[3])/2-cx,(box[1]+box[4])/2-cy,s.floor-.02,bw,bl,bh+.02,'Appoggio nominale '+pad.board)
        if pad.pilot_diameter:
            if bh-pad.pilot_depth<.8:raise ValueError('Pilota: fondo appoggio insufficiente')
            body.cylinder(f'pilot-{i}','cut',(box[0]+box[3])/2-cx,(box[1]+box[4])/2-cy,s.floor+bh-pad.pilot_depth,pad.pilot_diameter,pad.pilot_depth+.02,'Foro pilota appoggio '+pad.board)
        support_report.append(dict(board=pad.board,bounds=box,pilot_diameter=pad.pilot_diameter,pilot_depth=pad.pilot_depth if pad.pilot_diameter else 0))
    opening_boxes=[]
    for i,op in enumerate(s.openings):
        span=il if op.side in ('left','right') else iw
        if abs(op.offset)+op.width/2>span/2-.8 or op.z-op.height/2<.8 or op.z+op.height/2>ih-.8:raise ValueError('Passaggio: mantenere 0,8 mm rispetto a spigoli, fondo e coperchio')
        if op.side in ('left','right'):
            x=(-1 if op.side=='left' else 1)*(iw/2+s.wall/2);y=op.offset;bw,bl=s.wall+.04,op.width
        else:
            x=op.offset;y=(-1 if op.side=='front' else 1)*(il/2+s.wall/2);bw,bl=op.width,s.wall+.04
        bz=s.floor+op.z-op.height/2;box=[cx+x-bw/2,cy+y-bl/2,z+bz,cx+x+bw/2,cy+y+bl/2,z+bz+op.height]
        if any(intersects(expand(box,.4),other) for other in opening_boxes):raise ValueError('Passaggi troppo vicini o sovrapposti')
        opening_boxes.append(box);body.box(f'opening-{i}','cut',x,y,bz,bw,bl,op.height,'Passaggio cavo '+op.side)

    lid=EnclosureRecipe(namespace,'lid','Case ibrido · coperchio piano',w,l,s.lid,(cx,cy,z+h),'#a6c5d9')
    rows=[body.finish(),lid.finish()]
    for o in rows:o['generated_group']='hybrid_enclosure';o['mechanical_role']='hybrid_'+o['generated_role'];o['assembly_pose']={'position':o['position'],'rotation':[0,0,0]}
    validate(rows);byid={o['id']:o for o in rows};cache={};shapes=[solid(o,byid,cache) for o in rows]
    if any(len(sh.Solids())!=1 for sh in shapes) or shapes[0].intersect(shapes[1]).Volume()>1e-5:raise ValueError('Case CAD non valido')
    for _,box in obstacles:
        dims=[box[i+3]-box[i] for i in range(3)]
        if min(dims)<=0:raise ValueError('Ingombro privo di volume')
        witness=cq.Solid.makeBox(*dims,cq.Vector(*box[:3]))
        if any(sh.intersect(witness).Volume()>1e-5 for sh in shapes):raise ValueError('Case interferisce con inviluppo elettronico')
    # The complete cable envelope is strictly inside the cavity; supports were checked above.
    for path,curve in curves:
        cb=curve.bounds(path)
        if any(cb[i]<inner[i] or cb[i+3]>inner[i+3] for i in range(3)):raise ValueError('Cavo fuori cavità')
    return dict(outer_dimensions=[w,l,h+s.lid],inner_bounds=inner,supports=support_report,openings=[o.model_dump(mode='json') for o in s.openings],cad_objects=rows,
                cad_project=Project(id=str(uuid5(NAMESPACE_URL,namespace+'/project')),name=p.name+' / Case ibrido',cad_objects=rows).model_dump(mode='json'),
                note='Due solidi CAD autonomi; appoggi integrali e piloti dichiarati, passaggi esterni opzionali (nessun filo esterno instradato). Coperchio appoggiato; hardware e ritenzione da verificare. Nessun aggiornamento automatico del progetto.')

def apply_spatial_case(project,recipe,settings,snapshot,*,confirmed=False):
    """Return a new project with the proposed body and lid. No implicit replace.

    This is not a DB transaction. Existing CAD geometry is preserved and may
    require additional positioning/collision validation before manufacture.
    """
    if confirmed is not True:raise ValueError('Conferma esplicita necessaria')
    p=Project.model_validate(project.model_dump());r=HybridRecipe.model_validate(recipe.model_dump());s=HybridSpatialSettings.model_validate(settings.model_dump())
    if snapshot!=fingerprint(p,r,s):raise ValueError('Studio obsoleto: ricalcolare')
    report=plan_spatial(p,r,s)
    if report['status']!='complete' or not report['case'] or report['case']['provisional']:raise ValueError('Case incompleto o provvisorio: inserimento rifiutato')
    rows=report['case']['cad_objects'];ids={o['id'] for o in rows}
    if any(o['id'] in ids or o.get('generated_group')=='hybrid_enclosure' for o in p.cad_objects):raise ValueError('Case ibrido già presente: nessuna sovrascrittura automatica')
    from ..cad.model import validate
    objects=[*p.cad_objects,*rows];validate(objects)
    candidate=Project.model_validate({**p.model_dump(),'cad_objects':objects})
    return dict(project=candidate.model_dump(mode='json'),added_ids=sorted(ids),snapshot=snapshot,note='Nuovo progetto restituito, non salvato nel DB. Nessuna sovrascrittura; collisioni rispetto ad altri oggetti CAD indipendenti non verificate.')
