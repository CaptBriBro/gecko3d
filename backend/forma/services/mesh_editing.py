"""Conservative planar GLB editing. Coordinates are in the active mesh's local frame.
Original BIN, UV/material references and scene transforms survive; new faces use a neutral cap.
Edge topology checks are not self-intersection, thickness or printability certification.
"""
from collections import defaultdict
from copy import deepcopy
import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon
from .mesh_segmentation import unpack, pack, integer, accessor, MAX_FACES, MAX_VERTICES

MAX_EDIT_FACES=100_000
MAX_LOOP=4096

class CutPlane(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    normal:tuple[float,float,float]=(0,0,1)
    offset:float=Field(default=0,ge=-1e9,le=1e9)


def _read(doc,raw,idx,kind,limit):
    a=doc['accessors'][integer(idx,len(doc['accessors']))];n={'VEC2':2,'VEC3':3,'VEC4':4}[kind]
    if a.get('type')!=kind or a.get('componentType')!=5126 or a.get('normalized') or 'sparse' in a:raise ValueError('Attributi richiesti FLOAT non sparsi')
    v=doc['bufferViews'][integer(a.get('bufferView'),len(doc['bufferViews']))];c=a.get('count');o=a.get('byteOffset',0);s=v.get('byteStride',4*n)
    if v.get('extensions') or type(c)!=int or not 0<c<=limit or type(o)!=int or o<0 or type(s)!=int or s<4*n or s%4 or o+(c-1)*s+4*n>v['byteLength']:raise ValueError('Accessor attributo non valido')
    arr=np.ndarray((c,n),dtype='<f4',buffer=raw,offset=v.get('byteOffset',0)+o,strides=(s,4)).copy()
    if not np.isfinite(arr).all():raise ValueError('Attributo non finito')
    return arr


def load(data):
    doc,raw=unpack(data)
    if any(doc.get(k) for k in ('skins','animations','extensionsUsed','extensionsRequired','extensions')):raise ValueError('Richiesto GLB statico standard non compresso')
    nodes=doc.get('nodes',[]);scenes=doc.get('scenes',[])
    if len(scenes)!=1 or doc.get('scene',0)!=0:raise ValueError('Richiesta una sola scena')
    seen=set();stack=list(scenes[0].get('nodes',[]))
    while stack:
        i=integer(stack.pop(),len(nodes))
        if i in seen:raise ValueError('Gerarchia non ad albero')
        seen.add(i);stack.extend(nodes[i].get('children',[]))
    if len(seen)!=len(nodes):raise ValueError('Nodi fuori scena')
    active=[n for n in nodes if 'mesh' in n]
    if len(active)!=1:raise ValueError('Isolare una sola mesh attiva prima della lavorazione')
    node=active[0];mi=integer(node['mesh'],len(doc['meshes']));mesh=doc['meshes'][mi];parts=[];count=vertices=0
    if mesh.get('weights') or node.get('weights') or mesh.get('extensions') or node.get('extensions'):raise ValueError('Mesh non statica')
    for p in mesh['primitives']:
        if p.get('mode',4)!=4 or p.get('targets') or p.get('extensions'):raise ValueError('Solo triangoli statici')
        attrs={}
        for k,idx in p['attributes'].items():
            kind={'POSITION':'VEC3','NORMAL':'VEC3','TANGENT':'VEC4','TEXCOORD_0':'VEC2','TEXCOORD_1':'VEC2'}.get(k)
            if k=='COLOR_0':kind=doc['accessors'][integer(idx,len(doc['accessors']))].get('type');kind=kind if kind in ('VEC3','VEC4') else None
            if kind is None:raise ValueError('Attributo non supportato: '+k)
            attrs[k]=_read(doc,raw,idx,kind,MAX_VERTICES)
        n=len(attrs['POSITION']);vertices+=n
        if vertices>MAX_VERTICES or any(len(a)!=n for a in attrs.values()):raise ValueError('Numero vertici incoerente o oltre limite')
        f=accessor(doc,raw,p['indices'],'SCALAR',{5121,5123,5125},MAX_EDIT_FACES*3).ravel() if 'indices' in p else np.arange(n)
        if len(f)%3 or not len(f) or f.max()>=n:raise ValueError('Indici non validi')
        f=f.reshape(-1,3);count+=len(f)
        if count>MAX_EDIT_FACES:raise ValueError('Limite 100000 triangoli attivi')
        if 'material' in p:integer(p['material'],len(doc.get('materials',[])))
        parts.append((attrs,f,p.get('material')))
    return doc,raw,mi,parts


def _topology(parts):
    # Exact weld by float32 position only; do not merge UV or normal attributes.
    xyz=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in parts]);points,inv=np.unique(xyz,axis=0,return_inverse=True);f=inv.reshape(-1,3)
    tri=points[f].astype(float);cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);deg=int(np.sum(np.linalg.norm(cross,axis=1)==0))
    edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]);keys=np.sort(edges,axis=1);_,inv,cnt=np.unique(keys,axis=0,return_inverse=True,return_counts=True);sign=np.where(edges[:,0]<edges[:,1],1,-1);balance=np.bincount(inv,weights=sign)
    boundary=edges[cnt[inv]==1];volume=float(np.einsum('ij,ij->i',tri[:,0]-points[0],np.cross(tri[:,1]-points[0],tri[:,2]-points[0])).sum()/6)
    nonman=int(np.sum(cnt>2));bad=int(np.sum((cnt==2)&(balance!=0)));duplicate=len(f)-len(np.unique(np.sort(f,axis=1),axis=0))
    result=dict(faces=len(f),vertices=len(points),boundary_edges=len(boundary),nonmanifold_edges=nonman,inconsistent_edges=bad,degenerate_faces=deg,duplicate_faces=duplicate,closed_edge_manifold=not(len(boundary) or nonman or bad or deg or duplicate),signed_volume_local3=volume)
    return result,points,boundary


def analyze_glb(data):
    try:return _topology(load(data)[3])[0]
    except (KeyError,IndexError,TypeError,OverflowError) as e:raise ValueError('Struttura GLB non supportata') from e


def _loops(points,edges):
    if not len(edges):return []
    if len(edges)>16384:raise ValueError('Troppi spigoli di contorno')
    nxt={};prev=set()
    for a,b in edges:
        if a in nxt or b in prev:raise ValueError('Bordi ramificati o orientamento incoerente')
        nxt[a]=b;prev.add(b)
    if set(nxt)!=prev:raise ValueError('Bordo non chiuso')
    loops=[]
    while nxt:
        start=min(nxt);ids=[start];p=nxt.pop(start)
        while p!=start:
            if p not in nxt or len(ids)>=MAX_LOOP:raise ValueError('Contorno non semplice o troppo lungo')
            ids.append(p);p=nxt.pop(p)
        if len(ids)<3:raise ValueError('Contorno degenere')
        # Cap must oppose the boundary orientation of the retained surface.
        loops.append(points[ids[::-1]].astype(float))
        if len(loops)>128:raise ValueError('Troppi contorni')
    return loops


def _basis(normal):
    u=np.cross(normal,np.eye(3)[np.argmin(np.abs(normal))]);u/=np.linalg.norm(u);return u,np.cross(normal,u)


def _cap(loops,normal,tol):
    if not loops:raise ValueError('Nessun contorno da chiudere')
    origin=loops[0][0];u,v=_basis(normal);polys=[];lookup={};coords=[]
    for loop in loops:
        if np.max(np.abs((loop-origin)@normal))>tol:raise ValueError('Contorno non planare')
        xy=np.column_stack(((loop-origin)@u,(loop-origin)@v));keys=[tuple(p) for p in xy];poly=Polygon(keys)
        if not poly.is_valid or poly.area<=tol*tol:raise ValueError('Contorno planare non semplice')
        for k,p in zip(keys,loop):
            if k in lookup and not np.array_equal(lookup[k],p):raise ValueError('Proiezione ambigua')
            lookup[k]=p
        polys.append(poly);coords.append(keys)
    for i,a in enumerate(polys):
        for b in polys[i+1:]:
            if a.boundary.intersects(b.boundary):raise ValueError('Contorni a contatto o intersecanti')
    parents=[min((j for j,b in enumerate(polys) if i!=j and b.contains(a)),key=lambda j:polys[j].area,default=None) for i,a in enumerate(polys)]
    def depth(i):
        d=0
        while parents[i] is not None:i=parents[i];d+=1
        return d
    triangles=[]
    for i,p in enumerate(polys):
        # Cap orientation is required, not inferred from arbitrary triangulator winding.
        xy=np.asarray(coords[i]);signed=np.sum(xy[:,0]*np.roll(xy[:,1],-1)-xy[:,1]*np.roll(xy[:,0],-1))
        if (signed>0)!=(depth(i)%2==0):raise ValueError('Orientamento contorni cap incoerente')
        if depth(i)%2:continue
        region=Polygon(coords[i],[coords[j] for j in range(len(polys)) if parents[j]==i]);ts=constrained_delaunay_triangles(region)
        if abs(sum(t.area for t in ts.geoms)-region.area)>max(tol*tol,region.area*1e-8):raise ValueError('Triangolazione incompleta')
        for t in ts.geoms:
            pts=np.array([lookup[tuple(k)] for k in list(t.exterior.coords)[:-1]])
            if np.dot(np.cross(pts[1]-pts[0],pts[2]-pts[0]),normal)<0:pts=pts[[0,2,1]]
            triangles.append(pts)
    pos=np.asarray(triangles,dtype='<f4').reshape(-1,3);return ({'POSITION':pos,'NORMAL':np.tile(normal,(len(pos),1)).astype('<f4')},np.arange(len(pos)).reshape(-1,3),None)


def _encode(doc,raw,mi,parts):
    if sum(len(f) for _,f,_ in parts)>MAX_EDIT_FACES or sum(len(a['POSITION']) for a,_,_ in parts)>MAX_VERTICES:raise ValueError('Derivato oltre limite di lavorazione')
    doc=deepcopy(doc);buf=bytearray(raw);prims=[]
    def add(a,kind,component,target):
        a=np.ascontiguousarray(a);buf.extend(b'\0'*(-len(buf)%4));o=len(buf);buf.extend(a.tobytes());vi=len(doc['bufferViews']);doc['bufferViews'].append(dict(buffer=0,byteOffset=o,byteLength=a.nbytes,target=target));ai=len(doc['accessors']);doc['accessors'].append(dict(bufferView=vi,componentType=component,count=len(a),type=kind));return ai
    capmat=len(doc.setdefault('materials',[]));doc['materials'].append(dict(name='Forma · superficie interna',pbrMetallicRoughness=dict(baseColorFactor=[.65,.67,.7,1],metallicFactor=0,roughnessFactor=.85)))
    for a,f,m in parts:
        attrs={}
        for k,x in a.items():
            ai=add(x.astype('<f4'),f'VEC{x.shape[1]}',5126,34962);attrs[k]=ai
            if k=='POSITION':doc['accessors'][ai].update(min=x.min(axis=0).tolist(),max=x.max(axis=0).tolist())
        idx=add(f.astype('<u4').ravel(),'SCALAR',5125,34963);p=dict(attributes=attrs,indices=idx)
        if m is not None:p['material']=capmat if m==-1 else m
        prims.append(p)
    doc['meshes'][mi]['primitives']=prims;return pack(doc,buf)


def _clip(parts,normal,offset,side):
    out=[]
    for attrs,f,m in parts:
        p=attrs['POSITION'];dist=p.astype(float)@normal-offset;rows={k:[] for k in attrs};fs=[]
        # Canonical edge intersection by position ordering across seams and primitives.
        def intersection(i,j):
            if tuple(p[i])>tuple(p[j]):i,j=j,i
            t=float(dist[i]/(dist[i]-dist[j]));r={k:(x[i].astype(float)+t*(x[j].astype(float)-x[i])).astype('<f4') for k,x in attrs.items()}
            for k in ('NORMAL','TANGENT'):
                if k in r:
                    norm=np.linalg.norm(r[k][:3]);
                    if norm<=1e-8:raise ValueError('Normale o tangente interpolata degenere')
                    r[k][:3]/=norm
                    if k=='TANGENT':
                        if attrs[k][i,3]!=attrs[k][j,3]:raise ValueError('Handedness tangente incompatibile sul taglio')
                        r[k][3]=attrs[k][i,3]
            return r
        for tri in f:
            poly=[]
            for i,j in zip(tri,np.roll(tri,-1)):
                inside=side*dist[i]>0;next_inside=side*dist[j]>0
                if inside:poly.append({k:x[i] for k,x in attrs.items()})
                if inside!=next_inside:poly.append(intersection(i,j))
            if len(poly)<3:continue
            start=len(rows['POSITION']);
            for r in poly:
                for k,x in r.items():rows[k].append(x)
            fs.extend([start,start+i,start+i+1] for i in range(1,len(poly)-1))
        if fs:out.append(({k:np.asarray(x,dtype='<f4') for k,x in rows.items()},np.asarray(fs),m))
    if not out:raise ValueError('Taglio senza geometria')
    return out


def _healthy(r,closed=False):
    if any(r[k] for k in ('nonmanifold_edges','inconsistent_edges','degenerate_faces','duplicate_faces')) or (closed and not r['closed_edge_manifold']):raise ValueError('Topologia incompatibile: bordi, orientamento o triangoli difettosi')


def cut_glb(data,plane):
    """Return positive and negative GLBs and a shared volume/topology report."""
    try:
        plane=CutPlane.model_validate(plane.model_dump());doc,raw,mi,parts=load(data);before,points,_=_topology(parts);_healthy(before,True)
        normal=np.asarray(plane.normal);norm=np.linalg.norm(normal)
        if not np.isfinite(norm) or norm<1e-12:raise ValueError('Normale piano non valida')
        normal/=norm;offset=plane.offset;tol=max(float(np.ptp(points,axis=0).max())*2e-6,1e-9);d=points.astype(float)@normal-offset
        if d.min()>=-tol or d.max()<=tol:raise ValueError('Il piano non attraversa la mesh')
        if np.any(np.abs(d)<=tol):raise ValueError('Piano troppo vicino a un vertice: spostare leggermente il taglio')
        if before['signed_volume_local3']<=0:raise ValueError('Volume orientato non positivo')
        results=[];reports=[]
        for side in (1,-1):
            out=_clip(parts,normal,offset,side);r,ps,edges=_topology(out);_healthy(r);loops=_loops(ps,edges)
            a,f,_=_cap(loops,-side*normal,tol);out.append((a,f,-1));after,_,_=_topology(out);_healthy(after,True)
            if after['signed_volume_local3']<=0:raise ValueError('Volume derivato non positivo')
            reports.append(dict(**after,cap_faces=len(f),contours=len(loops)));results.append(_encode(doc,raw,mi,out))
        err=abs(sum(r['signed_volume_local3'] for r in reports)-before['signed_volume_local3'])
        if err>max(before['signed_volume_local3']*1e-5,tol**3):raise ValueError('Bilancio volume non rispettato')
        return *results,dict(before=before,positive=reports[0],negative=reports[1],volume_error_local3=err,normal=normal.tolist(),offset=offset)
    except (KeyError,IndexError,TypeError,OverflowError) as e:raise ValueError('Struttura GLB non supportata') from e


def repair_glb(data):
    """Close one or more coplanar oriented boundary loops; refuse other defects."""
    try:
        doc,raw,mi,parts=load(data);before,points,edges=_topology(parts);_healthy(before);loops=_loops(points,edges)
        if not loops:raise ValueError('Nessun bordo aperto da riparare')
        normals=[np.sum(np.cross(loop-loop[0],np.roll(loop,-1,axis=0)-loop[0]),axis=0) for loop in loops];normal=max(normals,key=np.linalg.norm);n=np.linalg.norm(normal)
        if n<=0:raise ValueError('Contorno degenere')
        tol=max(float(np.ptp(points,axis=0).max())*2e-6,1e-9);a,f,_=_cap(loops,normal/n,tol);out=parts+[(a,f,-1)];after,_,_=_topology(out);_healthy(after,True)
        if after['signed_volume_local3']<=0:raise ValueError('Volume orientato non positivo dopo chiusura')
        return _encode(doc,raw,mi,out),dict(before=before,after=after,cap_faces=len(f),contours=len(loops))
    except (KeyError,IndexError,TypeError,OverflowError) as e:raise ValueError('Struttura GLB non supportata') from e
