"""Synthetic local mesh demo. Not Tripo output or automatic segmentation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import numpy as np
import trimesh
from forma.services.organic_assets import OrganicArchive
ROOT=Path(__file__).parent

def shape(scale,center,seed):
    m=trimesh.creation.icosphere(subdivisions=3,radius=1)
    v=m.vertices.copy();r=1+.09*np.sin(v[:,0]*5+seed)*np.cos(v[:,1]*4)+.04*np.sin(v[:,2]*7+seed)
    m.vertices=v*r[:,None]*np.array(scale)+np.array(center);return m

parts=[('body',shape((.045,.032,.028),(0,0,.03),1)),('part_left',shape((.015,.021,.022),(-.045,0,.025),2)),('part_right',shape((.015,.021,.022),(.045,0,.025),3))]
scene=trimesh.Scene();
for name,mesh in parts:scene.add_geometry(mesh,node_name=name,geom_name=name)
original=scene.export(file_type='glb');derived=trimesh.Scene(parts[1][1]).export(file_type='glb')
(ROOT/'original.glb').write_bytes(original);(ROOT/'part-left.glb').write_bytes(derived)
with TemporaryDirectory() as tmp:
    archive=OrganicArchive(tmp);a=archive.add('organic-demo',original,name='Forma organica sintetica',mm_per_unit=1000);b=archive.add('organic-demo',derived,name='Parte sinistra predefinita',mm_per_unit=1000,stage='segment',parent_id=a.id)
    for r,data in ((a,original),(b,derived)):
        _,read=archive.read('organic-demo',r.id);assert read==data
        loaded=trimesh.load_scene(__import__('io').BytesIO(read),file_type='glb');assert len(loaded.geometry)==r.meshes
    report={'note':'Esempio sintetico locale, non generato da Tripo. Parte derivata da geometria predefinita, non segmentazione automatica. Scala 1000 mm per unità dichiarata.', 'assets':[a.model_dump(mode='json'),b.model_dump(mode='json')],'readback_verified':True}
    (ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print('GLB original and part archived and reimported:',a.meshes,b.meshes)
