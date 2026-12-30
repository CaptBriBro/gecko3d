"""Create a local ECAD/CAD organic enclosure from earlier checked examples."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import shutil
import trimesh
import cadquery as cq
from forma.cad.model import create
from forma.domain.models import Project
from forma.domain.hybrid import HybridRecipe
from forma.services.organic_enclosure import OrganicEnclosureRequest,EnclosurePlacement,study_enclosure,export_enclosure
ROOT=Path(__file__).parent
p=ROOT.parent/'hybrid-spatial-demo'
project=Project.model_validate_json((p/'project.json').read_text())
recipe=HybridRecipe.model_validate_json((p/'recipe.json').read_text())
# A discrete CAD cylinder, not a fastener attached to the enclosure.
part=create('cylinder',{'radius':3,'height':5},(30,16,5),'Distanziatore CAD indipendente');part['id']='spacer-demo'
project.cad_objects=[part]
scale=70
req=OrganicEnclosureRequest(project=project,recipe=recipe,placement=EnclosurePlacement(center_mm=(0,0,-35),angle_deg=15,cad_ids=[part['id']]))
source=(ROOT.parent/'mesh-planar-edit-demo'/'original.glb').read_bytes();(ROOT/'original.glb').write_bytes(source)
report=study_enclosure(source,scale,req);data=export_enclosure(source,scale,req,report['snapshot'],True)
(ROOT/'enclosure-kit.zip').write_bytes(data)
with ZipFile(BytesIO(data)) as kit:
    assert kit.testzip() is None
    kit.extractall(ROOT/'kit')
checks={}
for name in ['enclosure','body','lid','REFERENCE-only']:
    scene=trimesh.load(ROOT/'kit'/f'{name}.glb',force='scene',process=False)
    checks[name+'.glb']={'meshes':len(scene.geometry),'nodes':len(scene.graph.nodes_geometry),'faces':sum(len(m.faces) for m in scene.geometry.values()),'textured_meshes':sum(getattr(getattr(m.visual,'material',None),'baseColorTexture',None) is not None for m in scene.geometry.values())}
for name in ['body','lid']:
    mesh=trimesh.load(ROOT/'kit'/f'{name}.stl',force='mesh');assert mesh.is_volume
    checks[name+'.stl']={'watertight':bool(mesh.is_watertight),'winding_consistent':bool(mesh.is_winding_consistent),'volume_mm3':float(mesh.volume),'faces':len(mesh.faces)}
sh=cq.importers.importStep(str(ROOT/'kit'/'CAD-references'/'cad-01.step')).val();assert sh.isValid() and len(sh.Solids())==1
checks['cad-01.step']={'valid':sh.isValid(),'volume_mm3':sh.Volume()}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2))
print(json.dumps({'entries':len(report['entries']),'assembly_size_mm':report['assembly_size_mm'],'removed_mm3':report['cavity']['removed_mm3'],'material_mm3':report['cavity']['material_volume_mm3'],'source_mm3':report['cavity']['source_volume_mm3'],'split_mm':report['split']['offset_mm'],'checks':checks},indent=2))
