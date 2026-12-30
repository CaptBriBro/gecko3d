"""Reproducible rigid rig demo from earlier texture-segmentation example."""
from pathlib import Path
import json
from forma.services.mesh_rigging import suggest_rig,pose_rig,inspect_rig
from forma.services.mesh_segmentation import unpack
import trimesh
ROOT=Path(__file__).parent
src=(ROOT.parent/'textured-segmentation-demo/geodesic.glb').read_bytes()
proposal=suggest_rig(src);recipe=proposal['recipe']
(ROOT/'proposal.json').write_text(json.dumps(proposal,indent=2))
zero,report0=pose_rig(src,recipe);(ROOT/'rest.glb').write_bytes(zero)
for joint,axis,angle in zip(recipe['joints'][1:],[[0,1,0],[1,0,0],[0,1,0],[1,0,0]],[32,-38,30,-25]):joint.update(axis=axis,angle=angle)
posed,report=pose_rig(src,recipe);(ROOT/'pose.glb').write_bytes(posed);(ROOT/'pose-recipe.json').write_text(json.dumps(recipe,indent=2))
checks={}
for name,data in [('rest',zero),('pose',posed)]:
    scene=trimesh.load(ROOT/(name+'.glb'),force='scene',process=False)
    d,b=unpack(data);orig,raw=unpack(src)
    count=sum(len(scene.geometry[scene.graph[n][1]].faces) for n in scene.graph.nodes_geometry)
    checks[name]={'faces':count,'mesh_nodes':len(scene.graph.nodes_geometry),'textured_meshes':sum(g.visual.kind=='texture' for g in scene.geometry.values()),'original_buffer_equal':b==raw,'material_equal':d['materials']==orig['materials']}
    assert count==5640 and checks[name]['mesh_nodes']==5 and checks[name]['textured_meshes']==5 and b==raw
(ROOT/'report.json').write_text(json.dumps({'rest':report0,'pose':report,'inspection':inspect_rig(posed),'checks':checks},indent=2));print(json.dumps(checks,indent=2))
