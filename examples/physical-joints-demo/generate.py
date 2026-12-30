"""Generate and independently reimport STEP/STL and original-textured overlay."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import cadquery as cq
import trimesh
from forma.cad.physical_joints import slider,check_motion
from forma.services.physical_joints import study_hinge,export_hinge,preview_hinge
from forma.services.mesh_rigging import suggest_rig
from forma.services.mesh_segmentation import unpack
ROOT=Path(__file__).parent
source=ROOT.parent/'textured-segmentation-demo/geodesic.glb'
data=source.read_bytes();recipe=suggest_rig(data)['recipe'];node=recipe['joints'][1]['node'];recipe['joints'][1].update(axis=[0,1,0],minimum=-90,maximum=90)
request={'recipe':recipe,'node':node,'sample_step':15,'dimensions':{'pin_diameter':5,'radial_clearance':.25}}
kit,world,report=study_hinge(data,30,request)
assert report['motion']['clear_at_samples'];(ROOT/'hinge-kit.zip').write_bytes(export_hinge(data,30,request));(ROOT/'overlay.glb').write_bytes(preview_hinge(data,30,request))
with ZipFile(ROOT/'hinge-kit.zip') as z:z.extractall(ROOT/'hinge')
rail=slider();motion=check_motion(rail,'slider',-15,15,5);assert motion['clear_at_samples']
(ROOT/'slider').mkdir(exist_ok=True)
for name,solid in rail.items():
    for ext in ['step','stl']:cq.exporters.export(solid,str(ROOT/'slider'/f'{name}.{ext}'),tolerance=.05,angularTolerance=.15)
checks={}
for folder,parts in [('hinge',kit),('slider',rail)]:
    for name,shape in parts.items():
        path=ROOT/folder/name;step=cq.importers.importStep(str(path.with_suffix('.step'))).val();stl=trimesh.load(path.with_suffix('.stl'),force='mesh',process=True)
        checks[f'{folder}/{name}']={'step_valid':bool(step.isValid()),'step_volume_mm3':step.Volume(),'stl_watertight':bool(stl.is_watertight),'stl_winding_consistent':bool(stl.is_winding_consistent),'stl_faces':len(stl.faces)}
        assert step.isValid() and abs(step.Volume()-shape.Volume())<1e-4 and stl.is_watertight and stl.is_winding_consistent
assembly=cq.importers.importStep(str(ROOT/'hinge/assembly-world.step')).val();assert assembly.isValid() and len(assembly.Solids())==3
scene=trimesh.load(ROOT/'overlay.glb',force='scene',process=False);doc,raw=unpack(data);overlay,buf=unpack((ROOT/'overlay.glb').read_bytes());assert buf[:len(raw)]==raw and overlay['images']==doc['images'];assert len(scene.graph.nodes_geometry)==8
result={'hinge':report,'slider':motion,'reimport':checks,'world_assembly_solids':len(assembly.Solids()),'overlay':{'mesh_nodes':len(scene.graph.nodes_geometry),'original_buffer_prefix_preserved':True,'original_texture_preserved':True}}
(ROOT/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps({'reimport':checks,'overlay':result['overlay'],'hinge_samples':len(report['motion']['samples']),'slider_samples':len(motion['samples'])},indent=2))
