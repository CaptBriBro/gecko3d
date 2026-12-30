"""Local demonstration on previous organic assets, no provider calls."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import cadquery as cq
import trimesh
from forma.services.organic_seal import SealRequest,study_seal,export_seal
from forma.services.organic_mounting import MountingRequest
from forma.services.fluidic import FluidRecipe
from forma.services.organic_insert import InsertRecipe,study_insert,export_insert
from forma.services.mesh_editing import CutPlane,cut_glb
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-mounting-demo';src=(p/'original.glb').read_bytes();m=MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text())
r=SealRequest(mounting=m,hydraulic=FluidRecipe(inner_diameter_mm=3,wall_mm=2,separation_mm=2,nodes=[{'id':'a','point_mm':[-15,0,-100]},{'id':'b','point_mm':[15,0,-100]}],edges=[{'first':'a','second':'b'}]));report=study_seal(src,110,r)
(ROOT/'original.glb').write_bytes(src);(ROOT/'seal-kit.zip').write_bytes(export_seal(src,110,r,report['snapshot'],True))
p=ROOT.parent/'organic-enclosure-demo'/'kit';q=json.loads((p/'report.json').read_text());z=q['placement']['center_mm'][2]-q['assembly_size_mm'][2]/2-q['placement']['clearance_mm'];body=(p/'body.glb').read_bytes();(ROOT/'insert-source.glb').write_bytes(body)
r2=InsertRecipe(floor_z_mm=z,size_mm=(30,15));q2=study_insert(body,70,r2);(ROOT/'insert-kit.zip').write_bytes(export_insert(body,70,r2,q2['snapshot'],True))
checks={}
for kind in ['seal','insert']:
    with ZipFile(ROOT/(kind+'-kit.zip')) as z:
        assert z.testzip() is None;z.extractall(ROOT/kind)
    for p in (ROOT/kind).rglob('*'):
        key=str(p.relative_to(ROOT))
        if p.suffix=='.step':
            s=cq.importers.importStep(str(p)).val();assert s.isValid() and len(s.Solids())==1;checks[key]={'valid':True,'volume_mm3':s.Volume()}
        elif p.suffix=='.stl':
            s=trimesh.load(p,force='mesh');assert s.is_volume;checks[key]={'closed':True,'volume_mm3':float(s.volume),'faces':len(s.faces)}
        elif p.suffix=='.glb':
            s=trimesh.load(p,force='scene',process=False);assert s.geometry;checks[key]={'meshes':len(s.geometry),'faces':sum(len(m.faces) for m in s.geometry.values())}
# Section through the sealed lumen, a visualization only.
_,section,_=cut_glb((ROOT/'seal'/'organic-body.glb').read_bytes(),CutPlane(normal=(0,1,0),offset=.37/110));(ROOT/'hydraulic-section.glb').write_bytes(section)
section_scene=trimesh.load(ROOT/'hydraulic-section.glb',force='scene',process=False);assert section_scene.geometry;checks['hydraulic-section.glb']={'meshes':len(section_scene.geometry),'faces':sum(len(m.faces) for m in section_scene.geometry.values())}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps({'gland_mm3':report['gland_volume_mm3'],'removed_mm3':report['removed_mm3'],'squeeze_pct':report['nominal_squeeze_pct'],'fill_pct':report['nominal_fill_pct'],'hydraulic_removed_mm3':report['hydraulic']['removed_mm3'],'insert_mm3':q2['volume_mm3'],'checks':checks},indent=2))
