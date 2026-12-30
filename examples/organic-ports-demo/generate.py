"""Local verified ports example from previous release's full skin and seal recipe."""
from pathlib import Path
from zipfile import ZipFile
import json
import trimesh
import cadquery as cq
from forma.services.organic_seal import SealRequest
from forma.services.organic_ports import PortRequest,study_ports,export_ports
from forma.services.mesh_editing import CutPlane,cut_glb
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-seal-demo';data=(p/'original.glb').read_bytes();s=SealRequest.model_validate_json((p/'seal/recipe.json').read_text());s.hydraulic=None;r=PortRequest(seal=s);scale=110
q=study_ports(data,scale,r);(ROOT/'ports-kit.zip').write_bytes(export_ports(data,scale,r,q['snapshot'],True))
with ZipFile(ROOT/'ports-kit.zip') as z:assert z.testzip() is None;z.extractall(ROOT/'kit')
_,section,_=cut_glb((ROOT/'kit'/'organic-body.glb').read_bytes(),CutPlane(normal=(0,1,0),offset=.071/scale));(ROOT/'channel-section.glb').write_bytes(section)
checks={}
for path in [*(ROOT/'kit').rglob('*'),ROOT/'channel-section.glb']:
    if path.suffix=='.step':
        sh=cq.importers.importStep(str(path)).val();assert sh.isValid() and len(sh.Solids())==1;checks[str(path.relative_to(ROOT))]={'volume_mm3':sh.Volume()}
    elif path.suffix=='.stl':
        m=trimesh.load(path,force='mesh');assert m.is_volume;checks[str(path.relative_to(ROOT))]={'volume_mm3':float(m.volume),'faces':len(m.faces)}
    elif path.suffix=='.glb':
        scene=trimesh.load(path,force='scene',process=False);assert scene.geometry;checks[str(path.relative_to(ROOT))]={'meshes':len(scene.geometry),'faces':sum(len(m.faces) for m in scene.geometry.values())}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps({k:q[k] for k in ('ports','retained_centerline_mm','retained_lumen_cad_mm3','body_removed_mm3','trimmed_material_mm3','nominal_gasket_squeeze_pct','nominal_gasket_fill_pct')},indent=2));print('Reimported',len(checks),'files')
