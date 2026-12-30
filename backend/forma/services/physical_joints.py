"""Bind an independent hinge kit to an approved-by-user rigid rig recipe.
Coordinates use GLB scene XYZ scaled to millimetres, no implicit axis swap.
A reference frame is not an attachment or a mesh-to-CAD conversion.
"""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import numpy as np
import cadquery as cq
from pydantic import BaseModel, ConfigDict, Field
from ..cad.physical_joints import HingeSpec, hinge, check_motion
from .mesh_rigging import RigRecipe, pose_rig, _parts

class HingeRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    recipe:RigRecipe
    node:int=Field(ge=0)
    dimensions:HingeSpec=Field(default_factory=HingeSpec)
    sample_step:float=Field(default=15,ge=5,le=90)


def study_hinge(data,mm_per_unit,request):
    req=HingeRequest.model_validate(request.model_dump() if isinstance(request,HingeRequest) else request)
    if not np.isfinite(mm_per_unit) or not 1e-6<=mm_per_unit<=1e6:raise ValueError('Scala in mm non valida')
    # Full validation of hash, part identity, hierarchy, limits, transforms.
    pose_rig(data,req.recipe)
    _,_,_,parts=_parts(data)
    j=next((x for x in req.recipe.joints if x.node==req.node),None)
    if j is None or j.parent is None:raise ValueError('Selezionare un’articolazione non radice')
    origin=np.asarray(j.pivot)*mm_per_unit
    if np.max(np.abs(origin))>1e5:raise ValueError('Pivot fuori dal volume di lavoro CAD (100 m)')
    z=np.asarray(j.axis)/np.linalg.norm(j.axis)
    # Positive local X towards child, negative local X towards parent; fallback if collinear.
    x=np.asarray(parts[j.node]['center'])-np.asarray(parts[j.parent]['center']);x=x-z*np.dot(x,z)
    fallback=np.linalg.norm(x)<1e-9
    if fallback:
        x=np.eye(3)[np.argmin(np.abs(z))];x=x-z*np.dot(x,z)
    x=x/np.linalg.norm(x);y=np.cross(z,x)
    kit=hinge(req.dimensions);motion=check_motion(kit,'hinge',j.minimum,j.maximum,req.sample_step)
    frame=cq.Plane(origin=tuple(origin),xDir=tuple(x),normal=tuple(z)).location
    world={n:s.moved(frame) for n,s in kit.items()}
    # Report nominal AABBs for manual positioning, no intersection proof with organic surfaces.
    def bounds(s):
        b=s.BoundingBox();return [[b.xmin,b.ymin,b.zmin],[b.xmax,b.ymax,b.zmax]]
    report={'source_sha256':req.recipe.source_sha256,'node':j.node,'parent':j.parent,'mm_per_unit':mm_per_unit,
            'origin_mm':origin.tolist(),'x_axis':x.tolist(),'y_axis':y.tolist(),'z_axis':z.tolist(),'fallback_axis':bool(fallback),
            'pose':'rest','requested_angle_deg':j.angle,'dimensions':req.dimensions.model_dump(mode='json'),
            'parts':[{'name':n,'volume_mm3':s.Volume(),'world_bounds_mm':bounds(world[n])} for n,s in kit.items()],
            'motion':motion,'attachment_verified':False,
            'note':'Kit in posa zero: nessuna fusione/taglio sulla mesh, nessuna verifica di ancoraggio, collisioni con il modello, ritenzione del perno o resistenza.'}
    return kit,world,report


def export_hinge(data,mm_per_unit,request):
    kit,world,report=study_hinge(data,mm_per_unit,request)
    if not report['motion']['clear_at_samples']:raise ValueError('Interferenza nel kit: ridurre i limiti o correggere le dimensioni')
    out=BytesIO()
    with TemporaryDirectory() as tmp, ZipFile(out,'w',ZIP_DEFLATED) as z:
        root=Path(tmp)
        for name,shape in kit.items():
            for ext in ('step','stl'):
                path=root/f'{name}.{ext}';cq.exporters.export(shape,str(path),tolerance=.05,angularTolerance=.15);z.write(path,path.name)
        path=root/'assembly-world.step';cq.exporters.export(cq.Compound.makeCompound(list(world.values())),str(path));z.write(path,path.name)
        z.writestr('report.json',json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False))
        z.writestr('recipe.json',HingeRequest.model_validate(request.model_dump() if isinstance(request,HingeRequest) else request).model_dump_json(indent=2))
        z.writestr('README.txt','STEP/STL singoli in coordinate locali, millimetri. assembly-world.step in coordinate scena GLB scalate, posa zero. Kit non fissato alla mesh. Perno da trattenere con soluzione separata. Controllo collisioni solo tra pezzi del kit, campionato. Non certificato per carichi o stampa.\n')
    return out.getvalue()


def preview_hinge(data,mm_per_unit,request):
    """Append tessellated B-reps in scene units. Original GLB geometry/UV/BIN retained.
    Preview only; no boolean or modified organic surfaces. Can show an interfering kit.
    """
    from .mesh_segmentation import unpack,pack
    _,world,report=study_hinge(data,mm_per_unit,request)
    doc,original=unpack(data);raw=bytearray(original)
    def add_vec3(values):
        a=np.asarray(values,dtype='<f4');raw.extend(b'\0'*(-len(raw)%4));offset=len(raw);raw.extend(a.tobytes())
        view=len(doc['bufferViews']);doc['bufferViews'].append({'buffer':0,'byteOffset':offset,'byteLength':a.nbytes,'target':34962})
        index=len(doc['accessors']);doc['accessors'].append({'bufferView':view,'componentType':5126,'count':len(a),'type':'VEC3','min':a.min(0).tolist(),'max':a.max(0).tolist()});return index
    colors={'fixed':[.17,.43,.72,1.],'moving':[.9,.55,.16,1.],'pin':[.27,.68,.48,1.]}
    for name,shape in world.items():
        vertices,faces=shape.tessellate(.08,.15)
        xyz=np.asarray([v.toTuple() for v in vertices],dtype=float)/mm_per_unit
        triangles=xyz[np.asarray(faces,dtype=int)];norm=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]);length=np.linalg.norm(norm,axis=1);keep=length>1e-20
        triangles=triangles[keep];norm=norm[keep]/length[keep,None]
        if not 0<len(triangles)<=100000:raise ValueError('Tessellazione anteprima oltre limite')
        pos=add_vec3(triangles.reshape(-1,3));normal=add_vec3(np.repeat(norm,3,axis=0))
        materials=doc.setdefault('materials',[]);mi=len(materials);materials.append({'name':'CAD '+name,'pbrMetallicRoughness':{'baseColorFactor':colors[name],'metallicFactor':0.,'roughnessFactor':.55},'doubleSided':True})
        mesh=len(doc['meshes']);doc['meshes'].append({'name':'CAD '+name,'primitives':[{'attributes':{'POSITION':pos,'NORMAL':normal},'material':mi,'mode':4}]})
        node=len(doc['nodes']);doc['nodes'].append({'name':'CAD '+name,'mesh':mesh,'extras':{'forma_joint_preview':True}});doc['scenes'][0]['nodes'].append(node)
    extras=doc.get('extras',{});doc['extras']={**(extras if isinstance(extras,dict) else {}),'forma_hinge_preview':{'source_sha256':report['source_sha256'],'node':report['node'],'attachment_verified':False}}
    return pack(doc,raw)
