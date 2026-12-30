"""Local rigid-part kinematics, in glTF scene coordinates. No skin weight inference.
Original mesh buffers/materials remain byte-identical. Recipe bound to source SHA-256.
"""
from hashlib import sha256
from math import sin, cos, radians
from typing import Annotated
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .mesh_segmentation import unpack, pack, accessor, integer, MAX_FACES, MAX_VERTICES
from modelli_3d import matrice_locale as local_matrix, mondo_scena as scene_world  # nucleo GLB centralizzato in mimir

Vec = tuple[float,float,float]
class Joint(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    node:int=Field(ge=0)
    parent:int|None=None
    pivot:Vec
    axis:Vec=(0,0,1)
    minimum:float=Field(default=-90,ge=-360,le=360)
    maximum:float=Field(default=90,ge=-360,le=360)
    angle:float=0
    @model_validator(mode='after')
    def limits(self):
        if self.minimum>0 or self.maximum<0 or not self.minimum<=self.angle<=self.maximum:raise ValueError('Limiti articolazione non validi: includere la posa zero e l’angolo scelto')
        if not 1e-12<np.linalg.norm(self.axis)<1e12 or max(map(abs,self.pivot))>1e9:raise ValueError('Asse o pivot non valido')
        return self

class RigRecipe(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    source_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    joints:list[Joint]=Field(min_length=1,max_length=256)


def _parts(data):
    doc,raw=unpack(data)
    if any(doc.get(k) for k in ('skins','animations','extensionsUsed','extensionsRequired','extensions','cameras')) or any(n.get('extras',{}).get('forma_joint') for n in doc.get('nodes',[]) if isinstance(n.get('extras',{}),dict)):raise ValueError('Rig locale: usare il GLB statico originale o segmentato, senza estensioni, skin, camere, animazioni o rig preesistente')
    world,_=scene_world(doc);parts={};total=vertices=0
    for i,n in enumerate(doc['nodes']):
        if any(k in n for k in ('skin','camera','weights','extensions')):raise ValueError('Nodo non statico')
        if 'mesh' not in n:continue
        mesh=doc['meshes'][integer(n['mesh'],len(doc['meshes']))]
        if 'weights' in mesh or mesh.get('extensions'):raise ValueError('Mesh non statica')
        m=world[i];local_matrix({'matrix':m.T.ravel().tolist()});lo=np.full(3,np.inf);hi=-lo;count=0
        for prim in mesh['primitives']:
            if prim.get('mode',4)!=4 or 'targets' in prim or prim.get('extensions'):raise ValueError('Richiesti triangoli statici')
            pos=accessor(doc,raw,prim['attributes']['POSITION'],'VEC3',{5126},MAX_VERTICES);vertices+=len(pos)
            if vertices>MAX_VERTICES or not np.isfinite(pos).all():raise ValueError('Vertici non validi o oltre limite')
            idx=accessor(doc,raw,prim['indices'],'SCALAR',{5121,5123,5125},MAX_FACES*3).ravel() if 'indices' in prim else np.arange(len(pos))
            if len(idx)%3 or idx.max()>=len(pos):raise ValueError('Indici non validi')
            count+=len(idx)//3;xyz=pos[np.unique(idx)]@m[:3,:3].T+m[:3,3];lo=np.minimum(lo,xyz.min(0));hi=np.maximum(hi,xyz.max(0))
        total+=count
        if total>MAX_FACES or len(parts)>=256:raise ValueError('Limite rig: 200000 triangoli, 256 parti')
        parts[i]={'node':i,'name':str(n.get('name',f'Part_{i}'))[:160],'faces':count,'center':((lo+hi)/2).tolist(),'bounds':[lo.tolist(),hi.tolist()]}
    if not parts:raise ValueError('Nessuna parte')
    return doc,raw,world,parts


def suggest_rig(data,root=None):
    """Deterministic centroid minimum spanning tree; not anatomical recognition."""
    _,_,_,parts=_parts(data)
    root=max(parts,key=lambda i:(parts[i]['faces'],-i)) if root is None else root
    if root not in parts:raise ValueError('Radice non valida')
    centers={i:np.array(p['center']) for i,p in parts.items()};done={root};remaining=set(parts)-done
    joints=[Joint(node=root,pivot=tuple(centers[root]))]
    # Prim O(n²) maintaining nearest candidate per unconnected part.
    best={i:(float(np.linalg.norm(centers[i]-centers[root])),root) for i in remaining}
    while remaining:
        i=min(remaining,key=lambda i:(best[i],i));p=best[i][1];joints.append(Joint(node=i,parent=p,pivot=tuple((centers[i]+centers[p])/2)));remaining.remove(i)
        for k in remaining:
            candidate=(float(np.linalg.norm(centers[i]-centers[k])),i)
            if candidate<best[k]:best[k]=candidate
    return {'recipe':RigRecipe(source_sha256=sha256(data).hexdigest(),joints=joints).model_dump(mode='json'),'parts':list(parts.values()),'note':'Proposta geometrica MST tra centri degli ingombri; modificare gerarchia, pivot e assi. Non rig anatomico, non verifica contatti.'}


def pose_rig(data,recipe):
    recipe=RigRecipe.model_validate(recipe.model_dump() if isinstance(recipe,RigRecipe) else recipe)
    if recipe.source_sha256!=sha256(data).hexdigest():raise ValueError('Ricetta riferita a un originale differente')
    doc,raw,world,parts=_parts(data);joints={j.node:j for j in recipe.joints}
    if len(joints)!=len(recipe.joints) or set(joints)!=set(parts):raise ValueError('Ogni parte deve comparire esattamente una volta')
    roots=[j.node for j in joints.values() if j.parent is None]
    if len(roots)!=1:raise ValueError('Richiesta una radice')
    for i,j in joints.items():
        seen={i};p=j.parent
        while p is not None:
            if p not in joints or p in seen:raise ValueError('Genitore sconosciuto o ciclo')
            seen.add(p);p=joints[p].parent
    # Every pivot is expressed in original scene coordinates. Mesh local bind offsets
    # cancel translations in zero pose; child joint follows all ancestor rotations.
    old=doc['nodes'];new=[];ids={i:2*k for k,i in enumerate(joints)}
    for i,j in joints.items():
        p=np.array(j.pivot);parent_p=np.array(joints[j.parent].pivot) if j.parent is not None else np.zeros(3)
        axis=np.array(j.axis)/np.linalg.norm(j.axis);a=radians(j.angle)/2
        q=[*(axis*sin(a)).tolist(),cos(a)];children=[ids[i]+1]+[ids[k] for k,c in joints.items() if c.parent==i]
        new.append({'name':f'Joint_{i:03d}','translation':(p-parent_p).tolist(),'rotation':q,'children':children,'extras':{'forma_joint':True,'source_node':i}})
        m=world[i].copy();m[:3,3]-=p
        n={'name':parts[i]['name'],'mesh':old[i]['mesh'],'matrix':m.T.ravel().tolist()};new.append(n)
    doc['nodes']=new;doc['scenes']=[{'nodes':[ids[roots[0]]]}];doc['scene']=0
    extras=doc.get('extras',{});doc['extras']={**(extras if isinstance(extras,dict) else {}),'forma_rigid_recipe':recipe.model_dump(mode='json')}
    posed_world,_=scene_world(doc)
    # Parent rotations with nonuniform bind scales affect mesh child only, not bones.
    report={'joints':[{'node':i,'parent':j.parent,'position':posed_world[ids[i]][:3,3].tolist(),'angle':j.angle} for i,j in joints.items()],'parts':len(parts),'note':'Cinematica rigida, nessun peso di skin né verifica collisioni. Coordinate di scena in unità GLB.'}
    return pack(doc,raw),report


def inspect_rig(data):
    doc,_=unpack(data);world,parents=scene_world(doc);nodes=doc['nodes'];bones=set()
    for skin in doc.get('skins',[]):bones.update(skin['joints'])
    for i,n in enumerate(nodes):
        if isinstance(n.get('extras'),dict) and n['extras'].get('forma_joint'):bones.add(i)
    result=[]
    for i in sorted(bones):
        p=parents[i]
        while p is not None and p not in bones:p=parents[p]
        result.append({'node':i,'parent':p,'name':str(nodes[i].get('name',f'Joint_{i}'))[:160],'position':world[i][:3,3].tolist()})
    return {'bones':result,'skins':len(doc.get('skins',[])),'animations':len(doc.get('animations',[])),'recipe':doc.get('extras',{}).get('forma_rigid_recipe') if isinstance(doc.get('extras'),dict) else None,'note':'Ispezione posa di riferimento; nessuna modifica a skin o animazioni importate.'}
