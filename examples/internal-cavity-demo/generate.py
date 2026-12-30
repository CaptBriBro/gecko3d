"""Local texturised organic enclosure with two CAD-defined independent chambers."""
from pathlib import Path
import json
import numpy as np
import trimesh
import cadquery as cq
from forma.services.mesh_cavity import CavitySpec,CavityPost,CavityOptions,cavity_glb,_shape
from forma.services.mesh_editing import CutPlane,cut_glb,load
ROOT=Path(__file__).parent
src=(ROOT.parent/'organic-shell-demo'/'original.glb').read_bytes();scale=20
opt=CavityOptions(cavities=[CavitySpec(id='pcb',name='PCB nominale',center_mm=(0,0,-7),size_mm=(12,15,5),support_height_mm=3,posts=[CavityPost(xy_mm=(-3,-5),diameter_mm=3,pilot_mm=1.2,pilot_depth_mm=2),CavityPost(xy_mm=(3,5),diameter_mm=3)]),CavitySpec(id='sensor',name='Sensore cilindrico nominale',kind='cylinder',center_mm=(0,0,3),size_mm=(6,6,6))])
result,report=cavity_glb(src,scale,opt)
positive,negative,cut=cut_glb(result,CutPlane(normal=(0,1,0),offset=.115))
for name,data in [('original',src),('cavities',result),('positive',positive),('negative',negative)]:
    p=ROOT/(name+'.glb');p.write_bytes(data);scene=trimesh.load(p,force='scene');assert scene.geometry
    if name in ('positive','negative'):
        xyz=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in load(data)[3]])*scale
        m=trimesh.Trimesh(vertices=xyz,faces=np.arange(len(xyz)).reshape(-1,3),process=True);assert m.is_volume
        path=ROOT/(name+'.stl');m.export(path);re=trimesh.load(path,force='mesh');assert re.is_volume
        cut[name]['reimport_stl_volume_mm3']=float(re.volume)
for c in opt.cavities:
    p=ROOT/(c.id+'-void.step');cq.exporters.export(_shape(c),str(p));s=cq.importers.importStep(str(p)).val();assert s.isValid()
(ROOT/'recipe.json').write_text(opt.model_dump_json(indent=2));(ROOT/'report.json').write_text(json.dumps({'cavities':report,'cut':cut},indent=2));print(json.dumps(report,indent=2))
