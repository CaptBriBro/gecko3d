"""Generate and reimport standalone cartridges and the real organic/ECAD assembly."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np
import trimesh
import cadquery as cq
from forma.cad.organic_mounting import CartridgeRecipe,export_cartridge,check_enclosure_fit
from forma.services.organic_enclosure import OrganicEnclosureRequest
from forma.services.organic_mounting import MountingRequest,study_mounting,export_mounting
from forma.services.mesh_editing import CutPlane,cut_glb,analyze_glb
ROOT=Path(__file__).parent
for name,r in [('full',CartridgeRecipe()),('frame',CartridgeRecipe(frame_opening_mm=(48,25)))]:
    data=export_cartridge(r);(ROOT/(name+'-kit.zip')).write_bytes(data)
    with ZipFile(BytesIO(data)) as z:z.extractall(ROOT/name)
previous=ROOT.parent/'organic-enclosure-demo'
old=json.loads((previous/'kit'/'report.json').read_text())
(ROOT/'nominal-fit-example.json').write_text(json.dumps(check_enclosure_fit(CartridgeRecipe(),old),indent=2))
electronics=OrganicEnclosureRequest.model_validate_json((previous/'kit'/'recipe.json').read_text())
cart=CartridgeRecipe(width_mm=94,depth_mm=58,height_mm=45,screw_xy_mm=[(-38,-20),(38,-20),(-38,20),(38,20)],posts=[{'xy_mm':[x,y],'height_mm':5} for x in (-19,19) for y in (-20,20)],frame_opening_mm=(48,25))
req=MountingRequest(cartridge=cart,center_mm=(0,0,-55),angle_deg=15,anchor_height_mm=5,anchors=[{'xy_mm':[0,-20]},{'xy_mm':[0,20]}],electronics=electronics,electronics_center_mm=(0,0,24))
source=(previous/'original.glb').read_bytes();(ROOT/'original.glb').write_bytes(source);scale=110
report=study_mounting(source,scale,req);data=export_mounting(source,scale,req,report['snapshot'],True);(ROOT/'integrated-kit.zip').write_bytes(data)
with ZipFile(BytesIO(data)) as z:
    assert z.testzip() is None;z.extractall(ROOT/'integrated')
checks={}
for p in sorted((ROOT/'integrated').iterdir()):
    if p.suffix=='.glb':
        sc=trimesh.load(p,force='scene',process=False);assert sc.geometry;checks[p.name]={'meshes':len(sc.geometry),'faces':sum(len(m.faces) for m in sc.geometry.values())}
    elif p.suffix=='.stl':
        m=trimesh.load(p,force='mesh');assert m.is_volume;checks[p.name]={'volume_mm3':float(m.volume),'faces':len(m.faces),'watertight':bool(m.is_watertight)}
    elif p.suffix=='.step':
        m=cq.importers.importStep(str(p)).val();assert m.isValid() and len(m.Solids())==1;checks[p.name]={'volume_mm3':m.Volume(),'valid':True}
# Visual section through both nominal pilot bores; offset avoids coincident edges.
normal=np.asarray(report['rotation'])[:,0]
_,section,_=cut_glb((ROOT/'integrated'/'organic-body.glb').read_bytes(),CutPlane(normal=tuple(normal),offset=.13/scale))
(ROOT/'anchor-section.glb').write_bytes(section)
assert analyze_glb(section)['closed_edge_manifold']
scene=trimesh.load(ROOT/'anchor-section.glb',force='scene');assert scene.geometry
checks['anchor-section.glb']={'meshes':len(scene.geometry),'faces':sum(len(m.faces) for m in scene.geometry.values()),'visual_section_only':True}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps({'pocket_mm':report['pocket_mm'],'split_mm':report['split_mm'],'anchor_count':report['anchor_count'],'cavity_removed_mm3':report['cavity']['removed_mm3'],'electronics':len(report['electronics']['entries']),'assembly_size_mm':report['electronics']['assembly_size_mm'],'cartridge':report['cartridge']['outer_size_mm'],'checks':checks},indent=2))
