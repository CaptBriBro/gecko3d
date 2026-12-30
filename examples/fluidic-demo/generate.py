"""Generate and independently reimport CAD and organic fluidic examples."""
from pathlib import Path
import json
import numpy as np
import cadquery as cq
import trimesh
from forma.services.fluidic import FluidRecipe,FluidNode,FluidEdge,BlockSpec,build_tube,build_manifold,channel_glb
from forma.services.mesh_editing import load,CutPlane,cut_glb
ROOT=Path(__file__).parent
r=FluidRecipe(nodes=[FluidNode(id=id,point_mm=p) for id,p in [('in',(0,20,20)),('junction',(20,20,20)),('out1',(40,20,20)),('out2',(20,40,20))]],edges=[FluidEdge(first='junction',second=id) for id in ('in','out1','out2')])
b=BlockSpec(min_mm=(0,0,0),max_mm=(40,40,40))
checks={}
def export(name,s,step=True):
    p=ROOT/(name+'.stl');cq.exporters.export(s,str(p),tolerance=.025,angularTolerance=.12);m=trimesh.load(p,force='mesh');assert m.is_volume,(name,m.is_watertight,m.volume);checks[name]={'stl_faces':len(m.faces),'stl_volume_mm3':float(m.volume)}
    if step:
        p=ROOT/(name+'.step');cq.exporters.export(s,str(p));v=cq.importers.importStep(str(p)).val();assert v.isValid() and len(v.Solids())==1;checks[name]['step_volume_mm3']=v.Volume()
    return m
s,l,tr=build_tube(r);export('tube',s);export('lumen',l)
s,l,br=build_manifold(r,b);export('manifold',s);section=s.intersect(cq.Solid.makeBox(40,40,20,cq.Vector(0,0,0)));export('manifold-section',section,False)
# The exact organic geometry of the previous release, already containing PCB and sensor voids.
inner=FluidRecipe(inner_diameter_mm=2,wall_mm=1,separation_mm=1,nodes=[FluidNode(id='a',point_mm=(-6,0,-20)),FluidNode(id='b',point_mm=(6,0,-20))],edges=[FluidEdge(first='a',second='b')])
src=(ROOT/'source.glb').read_bytes();out,orep=channel_glb(src,20,inner);p,n,cut=cut_glb(out,CutPlane(normal=(0,1,0),offset=.01));
for name,data in [('channel',out),('positive',p),('negative',n)]:
    path=ROOT/(name+'.glb');path.write_bytes(data);scene=trimesh.load(path,force='scene');assert scene.geometry
    if name!='channel':
        xyz=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in load(data)[3]])*20
        m=trimesh.Trimesh(vertices=xyz,faces=np.arange(len(xyz)).reshape(-1,3),process=True);assert m.is_volume
        path=ROOT/(name+'.stl');m.export(path);re=trimesh.load(path,force='mesh');assert re.is_volume;checks[name]={'stl_faces':len(re.faces),'stl_volume_mm3':float(re.volume)}
(ROOT/'recipe.json').write_text(json.dumps({'tube':r.model_dump(),'block':b.model_dump(),'organic':inner.model_dump()},indent=2));(ROOT/'report.json').write_text(json.dumps({'tube':tr,'block':br,'organic':orep,'reimport':checks},indent=2,allow_nan=False));print(json.dumps({'tube':tr,'block':br,'organic_removed_mm3':orep['removed_mm3'],'reimport':checks},indent=2))
