"""Run from the root with PYTHONPATH=backend; all geometry generated locally."""
from pathlib import Path
import json
import trimesh
from forma.services.mesh_shell import ShellOptions,Reinforcement,shell_glb
from forma.services.mesh_editing import CutPlane,cut_glb,load
import numpy as np
ROOT=Path(__file__).parent
src=(ROOT.parent/'mesh-planar-edit-demo'/'original.glb').read_bytes()
(ROOT/'original.glb').write_bytes(src)
scale=20
base,r0=shell_glb(src,scale,ShellOptions(wall_mm=3,pitch_mm=.6))
shell,r=shell_glb(src,scale,ShellOptions(wall_mm=3,pitch_mm=.6,reinforcements=[Reinforcement(center_mm=(13,0,-12),radius_mm=12,extra_mm=3)]))
positive,negative,cut=cut_glb(shell,CutPlane(offset=.031))
for name,data in [('uniform',base),('shell',shell),('positive',positive),('negative',negative)]:
    (ROOT/(name+'.glb')).write_bytes(data)
    scene=trimesh.load(ROOT/(name+'.glb'),force='scene')
    assert scene.geometry
    if name in ('positive','negative'):
        parts=load(data)[3];xyz=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in parts])*scale
        mesh=trimesh.Trimesh(vertices=xyz,faces=np.arange(len(xyz)).reshape(-1,3),process=True)
        assert mesh.is_volume
        path=ROOT/(name+'.stl');mesh.export(path);m=trimesh.load(path,force='mesh');assert m.is_volume
        cut[name]['reimport_stl_volume_mm3']=float(m.volume)
(ROOT/'report.json').write_text(json.dumps({'uniform':r0,'reinforced':r,'cut':cut},indent=2))
print('Cavity uniform:',r0['cavity_volume_mm3'],'reinforced:',r['cavity_volume_mm3'],'lower:',r['conditional_clearance_lower_mm'],'cut contours:',cut['positive']['contours'])
