"""Bounded static GLB face partition. Original attributes/materials/BIN are retained.
No remeshing, semantic claims, cap creation or network calls.
"""
import json, struct
from collections import defaultdict
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from .organic_assets import inspect_glb, MAX_BYTES, MAX_JSON
from modelli_3d import spacchetta as unpack, impacchetta as pack, indice as integer  # nucleo GLB centralizzato in mimir

MAX_FACES=200_000
MAX_PARTS=256
MAX_VERTICES=600_000

class SegmentOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    method:Literal['connected','crease','geodesic']='connected'
    angle:float=Field(default=45,ge=1,le=180)
    regions:int=Field(default=4,ge=1,le=24)
    curvature_weight:float=Field(default=4,ge=0,le=30)


def accessor(doc,raw,index,kind,types,limit):
    a=doc['accessors'][integer(index,len(doc['accessors']))]
    if 'sparse' in a or a.get('normalized') or a.get('type')!=kind or a.get('componentType') not in types:raise ValueError('Accessor geometrico non supportato')
    v=doc['bufferViews'][integer(a.get('bufferView'),len(doc['bufferViews']))]
    if v.get('extensions'):raise ValueError('Buffer compresso non supportato')
    dtype=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]);n=3 if kind=='VEC3' else 1
    count=a.get('count');offset=a.get('byteOffset',0);stride=v.get('byteStride',n*dtype.itemsize)
    if type(count) is not int or not 0<count<=limit or type(offset) is not int or offset<0 or type(stride) is not int or stride<n*dtype.itemsize or stride%dtype.itemsize or offset+(count-1)*stride+n*dtype.itemsize>v['byteLength']:raise ValueError('Accessor fuori buffer o limite')
    return np.ndarray((count,n),dtype=dtype,buffer=raw,offset=v.get('byteOffset',0)+offset,strides=(stride,dtype.itemsize)).copy()


def graph_parts(pos,faces,opt):
    # Weld exact coincident coordinates only for adjacency, never alter UVs or vertices.
    _,weld=np.unique(pos,axis=0,return_inverse=True);f=weld[faces]
    if np.any((f[:,0]==f[:,1])|(f[:,1]==f[:,2])|(f[:,2]==f[:,0])):raise ValueError('Triangoli degeneri: riparare prima della segmentazione')
    xyz=pos[faces].astype(float);norm=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]);mag=np.linalg.norm(norm,axis=1)
    if np.any(mag<=0):raise ValueError('Triangoli di area nulla')
    norm/=mag[:,None];cent=xyz.mean(axis=1)
    edges=np.sort(f[:,[[0,1],[1,2],[2,0]]].reshape(-1,2),axis=1);owners=np.repeat(np.arange(len(f)),3)
    order=np.lexsort((edges[:,1],edges[:,0]));edges=edges[order];owners=owners[order]
    starts=np.r_[0,np.flatnonzero(np.any(edges[1:]!=edges[:-1],axis=1))+1,len(edges)];counts=np.diff(starts)
    pairs=starts[:-1][counts==2];a,b=owners[pairs],owners[pairs+1];dots=np.clip(np.sum(norm[a]*norm[b],axis=1),-1,1)
    angle=np.degrees(np.arccos(dots));keep=angle<=opt.angle+1e-8 if opt.method=='crease' else np.ones(len(a),bool)
    a,b,dots=a[keep],b[keep],dots[keep];w=np.maximum(np.linalg.norm(cent[a]-cent[b],axis=1),1e-12)*(1+opt.curvature_weight*(1-dots)) if opt.method=='geodesic' else np.ones(len(a))
    graph=coo_matrix((np.r_[w,w],(np.r_[a,b],np.r_[b,a])),shape=(len(f),len(f))).tocsr()
    count,labels=connected_components(graph,directed=False)
    if count>MAX_PARTS:raise ValueError('Troppe parti: ridurre granularità o riparare la mesh')
    if opt.method=='geodesic' and opt.regions>count:
        # Seed every connected island, then farthest-point sampling by weighted surface distance.
        seeds=[int(np.flatnonzero(labels==i)[0]) for i in range(count)]
        best=np.full(len(f),np.inf);out=np.full(len(f),-1,int)
        def add(seed,label):
            dd=dijkstra(graph,directed=False,indices=seed);mask=dd<best;best[mask]=dd[mask];out[mask]=label
        for i,seed in enumerate(seeds):add(seed,i)
        while len(seeds)<min(opt.regions,len(f)):
            seed=int(np.argmax(best));add(seed,len(seeds));seeds.append(seed)
        labels=out
    groups=[np.flatnonzero(labels==i) for i in sorted(set(labels.tolist()))]
    return groups,dict(boundary_edges=int(np.sum(counts==1)),nonmanifold_edges=int(np.sum(counts>2)))


def segment_glb(data,options=None):
    try:return _segment_glb(data,options or SegmentOptions())
    except (TypeError,KeyError,IndexError,OverflowError) as e:raise ValueError("Struttura mesh GLB non supportata") from e


def _segment_glb(data,options):
    opt=SegmentOptions.model_validate(options.model_dump());doc,raw=unpack(data)
    if doc.get('skins') or doc.get('animations') or doc.get('extensionsRequired') or doc.get('extensionsUsed') or doc.get('extensions'):
        raise ValueError('Segmentazione locale: GLB statico non compresso, senza estensioni, skin o animazioni')
    meshes=doc['meshes'];nodes=doc.get('nodes',[]);scenes=doc.get('scenes',[])
    if not nodes or not scenes:raise ValueError('GLB senza scena esplicita')
    # Restrict to a static tree with all mesh nodes reachable in the default scene.
    scene=scenes[integer(doc.get('scene',0),len(scenes))];seen=set();stack=list(scene.get('nodes',[]))
    while stack:
        i=integer(stack.pop(),len(nodes))
        if i in seen:raise ValueError('Gerarchia ciclica o istanza multipla non supportata')
        seen.add(i);stack.extend(nodes[i].get('children',[]))
    if len(seen)!=len(nodes) or len(scenes)!=1:raise ValueError('Richiesta una sola scena completa')
    original_mesh_nodes=[(i,n) for i,n in enumerate(nodes) if 'mesh' in n]
    buf=bytearray(raw);new_meshes=[];parts=[];total=0;total_vertices=0;boundary=0;nonmanifold=0
    for node_id,node in original_mesh_nodes:
        mesh=meshes[integer(node['mesh'],len(meshes))]
        if node.get('extensions') or 'weights' in node or 'weights' in mesh or mesh.get('extensions'):raise ValueError('Nodo o mesh non statica')
        children=list(node.get('children',[]))
        for pi,prim in enumerate(mesh['primitives']):
            if prim.get('mode',4)!=4 or prim.get('extensions') or 'targets' in prim:raise ValueError('Solo triangoli statici non compressi')
            attrs=prim['attributes'];pos=accessor(doc,raw,attrs['POSITION'],'VEC3',{5126},MAX_VERTICES)
            total_vertices+=len(pos)
            if total_vertices>MAX_VERTICES:raise ValueError('Limite 600000 vertici processati per asset (incluse istanze)')
            if not np.isfinite(pos).all():raise ValueError('Coordinate non finite')
            for k,idx in attrs.items():
                a=doc['accessors'][integer(idx,len(doc['accessors']))]
                if a.get('count')!=len(pos):raise ValueError('Numero attributi vertice incoerente')
            indices=accessor(doc,raw,prim['indices'],'SCALAR',{5121,5123,5125},MAX_FACES*3).reshape(-1) if 'indices' in prim else np.arange(len(pos))
            if len(indices)%3 or np.max(indices)>=len(pos):raise ValueError('Indici triangoli non validi')
            faces=indices.reshape(-1,3);total+=len(faces)
            if total>MAX_FACES:raise ValueError('Limite 200000 triangoli per asset (incluse istanze)')
            groups,stats=graph_parts(pos,faces,opt);boundary+=stats['boundary_edges'];nonmanifold+=stats['nonmanifold_edges']
            for g in groups:
                if len(parts)>=MAX_PARTS:raise ValueError('Limite 256 parti')
                idx=faces[g].astype('<u4').reshape(-1);buf.extend(b'\0'*(-len(buf)%4));offset=len(buf);buf.extend(idx.tobytes())
                view=len(doc['bufferViews']);doc['bufferViews'].append(dict(buffer=0,byteOffset=offset,byteLength=idx.nbytes,target=34963))
                ai=len(doc['accessors']);doc['accessors'].append(dict(bufferView=view,componentType=5125,count=len(idx),type='SCALAR',min=[int(idx.min())],max=[int(idx.max())]))
                name=f'Part_{len(parts)+1:03d}';mi=len(new_meshes);new_meshes.append(dict(name=name,primitives=[{**prim,'indices':ai}]))
                child=len(nodes);nodes.append(dict(name=name,mesh=mi));children.append(child)
                parts.append(dict(name=name,node=child,source_node=node_id,source_primitive=pi,faces=len(g),material=prim.get('material'),uv='TEXCOORD_0' in attrs))
        del node['mesh'];node['children']=children
    if not parts:raise ValueError('Nessuna geometria attiva')
    doc['meshes']=new_meshes
    report=dict(method=opt.method,parts=parts,faces=total,boundary_edges=boundary,nonmanifold_edges=nonmanifold,materials=len(doc.get('materials',[])),images=len(doc.get('images',[])),note='Partizioni geometriche per primitiva, non semantiche; bordi dei tagli non chiusi. Originali UV, attributi, materiali e immagini conservati. Distanze in coordinate locali, prima delle trasformazioni del nodo.')
    return pack(doc,buf),report


def isolate_part(data,node_id):
    """Export one named local segmentation part in its original scene transform.
    Other nodes remain only as transform ancestors; original shared buffers retained.
    """
    doc,raw=unpack(data)
    if doc.get('skins') or doc.get('animations') or doc.get('extensionsUsed') or doc.get('extensionsRequired'):raise ValueError('Estrazione disponibile solo per segmenti statici locali')
    nodes=doc.get('nodes',[]);node=nodes[integer(node_id,len(nodes))]
    if not isinstance(node.get('name'),str) or not node['name'].startswith('Part_') or 'mesh' not in node:raise ValueError('Selezionare un nodo di segmentazione locale')
    mesh=doc['meshes'][integer(node['mesh'],len(doc['meshes']))]
    for i,n in enumerate(nodes):
        if i!=node_id:n.pop('mesh',None)
    node['mesh']=0;doc['meshes']=[mesh]
    return pack(doc,raw),node['name']


def describe_parts(data):
    """List saved static partition nodes; no external resources or recomputation."""
    doc,raw=unpack(data);parts=[]
    for i,node in enumerate(doc.get('nodes',[])):
        name=node.get('name','')
        if 'mesh' not in node or not isinstance(name,str) or not name.startswith('Part_'):continue
        mesh=doc['meshes'][integer(node['mesh'],len(doc['meshes']))]
        if len(mesh['primitives'])!=1:continue
        p=mesh['primitives'][0];a=doc['accessors'][integer(p.get('indices'),len(doc['accessors']))];count=a.get('count')
        if type(count) is not int or count<=0 or count%3:raise ValueError('Indice parte non valido')
        parts.append(dict(name=name,node=i,faces=count//3,material=p.get('material'),uv='TEXCOORD_0' in p['attributes']))
    return parts
