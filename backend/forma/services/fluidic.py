"""Parametric local fluid networks, mm. Exact CAD booleans; no pressure certification."""
from hashlib import sha256
from math import pi
from typing import Literal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
from pydantic import BaseModel, ConfigDict, Field, model_validator
from ..cad.cable import CableCurve

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)

class FluidNode(Strict):
    id:str=Field(pattern=r'^[A-Za-z0-9_-]+$',min_length=1,max_length=64)
    point_mm:tuple[float,float,float]

class FluidEdge(Strict):
    first:str
    second:str

class FluidRecipe(Strict):
    inner_diameter_mm:float=Field(default=4,ge=.5,le=80)
    wall_mm:float=Field(default=2,ge=.5,le=30)
    separation_mm:float=Field(default=2,ge=.5,le=100)
    nodes:list[FluidNode]=Field(min_length=2,max_length=24)
    edges:list[FluidEdge]=Field(min_length=1,max_length=23)
    @model_validator(mode='after')
    def graph(self):
        pts={n.id:np.array(n.point_mm) for n in self.nodes}
        if len(pts)!=len(self.nodes) or any(np.max(np.abs(p))>2000 for p in pts.values()):raise ValueError('Nodi duplicati o coordinate fuori limite')
        seen=set(); adj={n:[] for n in pts};r=self.inner_diameter_mm/2+self.wall_mm
        for e in self.edges:
            a,b=e.first,e.second;k=tuple(sorted((a,b)))
            if a not in pts or b not in pts or a==b or k in seen:raise ValueError('Arco non valido o duplicato')
            if np.linalg.norm(pts[a]-pts[b])<=4*r:raise ValueError('Segmento troppo corto per il diametro esterno')
            seen.add(k);adj[a].append(b);adj[b].append(a)
        reached=set();stack=[self.nodes[0].id]
        while stack:
            u=stack.pop()
            if u in reached:continue
            reached.add(u);stack+=adj[u]
        if len(reached)!=len(pts) or len(self.edges)!=len(pts)-1:raise ValueError('La rete deve essere un albero connesso senza cicli')
        for a,ns in adj.items():
            if len(ns)>4:raise ValueError('Massimo quattro rami per nodo')
            for i,b in enumerate(ns):
                u=pts[b]-pts[a];u=u/np.linalg.norm(u)
                for c in ns[:i]:
                    v=pts[c]-pts[a];v=v/np.linalg.norm(v)
                    if u@v>.5000001:raise ValueError('Angolo fra rami inferiore a 60 gradi')
        for i,e in enumerate(self.edges):
            for f in self.edges[:i]:
                if {e.first,e.second}&{f.first,f.second}:continue
                if CableCurve.segment_distance(pts[e.first],pts[e.second],pts[f.first],pts[f.second])<=2*r+self.separation_mm:raise ValueError('Rami non adiacenti troppo vicini')
        return self

def _graph(r):
    pts={n.id:np.asarray(n.point_mm) for n in r.nodes};adj={n:[] for n in pts}
    for e in r.edges:adj[e.first].append(e.second);adj[e.second].append(e.first)
    return pts,adj

def _solid(s):
    s=s.clean()
    if not s.isValid() or len(s.Solids())!=1 or s.Volume()<=1e-6:raise ValueError('Solido idraulico non valido o disconnesso')
    return s

def _network(r,radius):
    pts,adj=_graph(r);parts=[]
    # Merge collinear runs through junctions before building cylinders.
    # Separate coaxial cylinders sharing an end face can create fragile STEP seams.
    remaining={tuple(sorted((e.first,e.second))) for e in r.edges}
    def extend(run):
        while True:
            a,b=run[-2:];u=pts[b]-pts[a];u=u/np.linalg.norm(u)
            nxt=next((c for c in adj[b] if tuple(sorted((b,c))) in remaining and u@((pts[c]-pts[b])/np.linalg.norm(pts[c]-pts[b]))>1-1e-10),None)
            if nxt is None:return
            remaining.remove(tuple(sorted((b,nxt))));run.append(nxt)
    while remaining:
        a,b=min(remaining);remaining.remove((a,b));run=[a,b];extend(run);run.reverse();extend(run)
        a,b=pts[min(run[0],run[-1])],pts[max(run[0],run[-1])];v=b-a;l=float(np.linalg.norm(v));parts.append(cq.Solid.makeCylinder(radius,l,cq.Vector(*a),cq.Vector(*(v/l))))
    for id,p in pts.items():
        ns=adj[id]
        if len(ns)<2:continue
        dirs=[(pts[n]-p)/np.linalg.norm(pts[n]-p) for n in ns]
        # A continuous straight pair already contains the full node sphere.
        # Avoid redundant coincident spherical patches (unstable STEP roundtrip).
        if any(u@v < -1+1e-10 for i,u in enumerate(dirs) for v in dirs[:i]):continue
        parts.append(cq.Solid.makeSphere(radius,cq.Vector(*p),angleDegrees1=-90,angleDegrees2=90))
    return _solid(parts[0].fuse(*parts[1:]) if len(parts)>1 else parts[0])

def _report(r,lumen):
    pts,adj=_graph(r);ports=[]
    for id,ns in adj.items():
        if len(ns)==1:
            v=pts[id]-pts[ns[0]];v=v/np.linalg.norm(v)
            ports.append(dict(id=id,point_mm=pts[id].tolist(),outward=v.tolist(),area_mm2=pi*(r.inner_diameter_mm/2)**2))
    return dict(recipe=r.model_dump(),ports=ports,junctions=sum(len(n)>2 for n in adj.values()),centerline_mm=sum(float(np.linalg.norm(pts[e.first]-pts[e.second])) for e in r.edges),lumen_volume_mm3=lumen.Volume(),note='Rami rettilinei e raccordi sferici locali, non curve a raggio di piega garantito. Nessuna verifica di portata, pressione, tenuta o stampa.')

def _verify_ports(shape,lumen,r,report):
    rad=r.inner_diameter_mm/2
    for p in report['ports']:
        v=np.asarray(p['outward']);point=np.asarray(p['point_mm']);length=min(rad/2,.5)
        probe=cq.Solid.makeCylinder(rad*.8,2*length,cq.Vector(*(point-length*v)),cq.Vector(*v))
        expected=pi*(rad*.8)**2*length
        if shape.intersect(probe).Volume()>max(1e-8,expected*1e-6) or abs(lumen.intersect(probe).Volume()-expected)>max(1e-7,expected*1e-5):raise ValueError('Bocca del canale non libera al controllo CAD')
    report['port_probe_verified']=True

def build_tube(recipe):
    r=FluidRecipe.model_validate(recipe.model_dump());inner=r.inner_diameter_mm/2
    lumen=_network(r,inner);outer=_network(r,inner+r.wall_mm);tube=_solid(outer.cut(lumen))
    if abs(outer.Volume()-lumen.Volume()-tube.Volume())>max(.01,outer.Volume()*1e-5):raise ValueError('Bilancio del tubo non valido')
    report=_report(r,lumen);_verify_ports(tube,lumen,r,report);report.update(material_volume_mm3=tube.Volume(),open_ports=True)
    return tube,lumen,report

class BlockSpec(Strict):
    min_mm:tuple[float,float,float]
    max_mm:tuple[float,float,float]
    @model_validator(mode='after')
    def bounds(self):
        if any(not .5<=b-a<=500 for a,b in zip(self.min_mm,self.max_mm)) or max(map(abs,self.min_mm+self.max_mm))>2000:raise ValueError('Dimensioni blocco non valide')
        return self

def build_manifold(recipe,block):
    r=FluidRecipe.model_validate(recipe.model_dump());b=BlockSpec.model_validate(block.model_dump());lo=np.array(b.min_mm);hi=np.array(b.max_mm);pts,adj=_graph(r);margin=r.inner_diameter_mm/2+r.wall_mm
    # Non-terminal junctions fully inside; port terminals exactly on one face,
    # perpendicular to it with sufficient distance to all other faces.
    for id,p in pts.items():
        if len(adj[id])>1:
            if np.any(p-lo<margin) or np.any(hi-p<margin):raise ValueError('Giunzione troppo vicina al bordo del blocco')
        else:
            on=[(i,s) for i in range(3) for s,x in [(-1,lo[i]),(1,hi[i])] if abs(p[i]-x)<1e-7]
            if len(on)!=1:raise ValueError('Porta deve essere su una sola faccia del blocco')
            axis,sign=on[0];v=pts[adj[id][0]]-p
            if v[axis]*sign>=0 or any(abs(v[j])>1e-7 for j in range(3) if j!=axis):raise ValueError('Porta non perpendicolare alla faccia')
            if any(min(p[j]-lo[j],hi[j]-p[j])<margin for j in range(3) if j!=axis):raise ValueError('Porta troppo vicina a uno spigolo')
    # Straight terminal-to-terminal links must cross parallel opposing faces;
    # the convex block and the checks above bound all remaining segments.
    lumen=_network(r,r.inner_diameter_mm/2)
    blank=cq.Solid.makeBox(*(hi-lo),cq.Vector(*lo));part=_solid(blank.cut(lumen))
    if abs(blank.Volume()-lumen.Volume()-part.Volume())>max(.01,blank.Volume()*1e-6):raise ValueError('Canale non completamente contenuto nel blocco')
    report=_report(r,lumen);_verify_ports(part,lumen,r,report);report.update(block=b.model_dump(),material_volume_mm3=part.Volume(),open_ports=True)
    return part,lumen,report

def channel_glb(data,mm_per_unit,recipe):
    """Sealed internal network; original GLB primitives and UV left intact.
    Conservative per-segment AABB exclusion of source triangles, including old cavities.
    """
    import trimesh
    from .mesh_editing import load,_topology,_healthy,_encode,MAX_EDIT_FACES
    from .mesh_segmentation import unpack,pack,MAX_VERTICES
    from .mesh_rigging import scene_world
    from .mesh_cavity import _winding
    r=FluidRecipe.model_validate(recipe.model_dump());pts,adj=_graph(r)
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala non valida')
    doc,raw,mi,parts=load(data);before,_,_=_topology(parts);_healthy(before,True)
    world,_=scene_world(doc);node=next(i for i,n in enumerate(doc['nodes']) if 'mesh' in n);a=world[node][:3,:3]
    if not np.allclose(a.T@a,np.eye(3),atol=1e-6,rtol=0) or np.linalg.det(a)<=0:raise ValueError('Trasformazione mesh non rigida')
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in parts]).astype(float)*mm_per_unit;low,high=tri.min(1),tri.max(1)
    margin=r.inner_diameter_mm/2+max(r.wall_mm,r.separation_mm)+max(1e-5,float(np.max(np.abs(tri)))*2e-6)
    for e in r.edges:
        a,b=pts[e.first],pts[e.second];lo=np.minimum(a,b)-margin;hi=np.maximum(a,b)+margin
        if np.any(np.all((high>=lo)&(low<=hi),axis=1)):raise ValueError('Margine canale da superficie o vano preesistente non verificabile')
        if abs(_winding(tri,(a+b)/2)-1)>1e-4:raise ValueError('Canale non interamente nel materiale')
    lumen=_network(r,r.inner_diameter_mm/2);vv,ff=lumen.tessellate(.025,.12);m=trimesh.Trimesh(vertices=np.array([v.toTuple() for v in vv])/mm_per_unit,faces=ff,process=True)
    if not m.is_volume or m.body_count!=1:raise ValueError('Triangolazione canale non valida')
    v=np.asarray(m.vertices,dtype='<f4');new=[({'POSITION':v,'NORMAL':-np.asarray(m.vertex_normals,dtype='<f4')},np.asarray(m.faces[:,::-1]),-1)]
    if sum(len(f) for _,f,_ in parts+new)>MAX_EDIT_FACES or sum(len(a['POSITION']) for a,_,_ in parts+new)>MAX_VERTICES:raise ValueError('Derivato oltre limite di lavorazione')
    after,_,_=_topology(parts+new);_healthy(after,True);original=before['signed_volume_local3']*mm_per_unit**3;remaining=after['signed_volume_local3']*mm_per_unit**3
    removed=float(m.volume*mm_per_unit**3)
    if remaining<=0 or abs(original-remaining-removed)>max(.01,original*1e-5) or abs(removed-lumen.Volume())>max(.1,lumen.Volume()*.01):raise ValueError('Bilancio volume incompatibile')
    d,bin=unpack(_encode(doc,raw,mi,new));d['meshes'][mi]['primitives']=doc['meshes'][mi]['primitives']+d['meshes'][mi]['primitives']
    report=_report(r,lumen);report.update(source_sha256=sha256(data).hexdigest(),mm_per_unit=mm_per_unit,source_volume_mm3=original,material_volume_mm3=remaining,removed_mm3=removed,texture_preserved=True,topology=after,open_ports=False,note='Canale sigillato nel materiale: porte nominali, da aprire con lavorazione successiva. Margini AABB conservativi rispetto anche ai vani esistenti; nessuna verifica di tenuta, pressione o portata.')
    extras=d['meshes'][mi].get('extras',{})
    if not isinstance(extras,dict):raise ValueError('Extras non supportati')
    d['meshes'][mi]['extras']={**extras,'forma_fluidic':report}
    return pack(d,bin),report

def export_network(recipe,block=None):
    shape,lumen,report=build_tube(recipe) if block is None else build_manifold(recipe,block)
    out=BytesIO()
    with TemporaryDirectory() as tmp,ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,obj in [('part',shape),('lumen',lumen)]:
            for ext in ('step','stl'):
                p=Path(tmp)/f'{name}.{ext}';cq.exporters.export(obj,str(p),tolerance=.025,angularTolerance=.12)
                if ext=='step':
                    re=cq.importers.importStep(str(p)).val()
                    if not re.isValid() or len(re.Solids())!=1 or abs(re.Volume()-obj.Volume())>max(.01,obj.Volume()*1e-5):raise ValueError('Reimportazione STEP non valida')
                else:
                    import trimesh
                    re=trimesh.load(p,force='mesh')
                    if not re.is_volume or re.body_count!=1:raise ValueError('Reimportazione STL non valida')
                z.write(p,p.name)
        z.writestr('report.json',json.dumps(report,indent=2,allow_nan=False))
        z.writestr('README.txt','part = tubo o blocco, lumen = volume di fluido, non pezzo da stampare. Verificare fisicamente tenuta e pressione.')
    return out.getvalue()
