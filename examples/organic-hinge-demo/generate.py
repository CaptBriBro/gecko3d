"""Reproducible local hinge-attachment demonstration, no remote access."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import trimesh
import cadquery as cq
from forma.services.organic_hinge import AnchoredHingeRequest,ClosureBridgeSpec,study_hinge_attachment,export_hinge_attachment
from forma.services.organic_mounting import MountingRequest
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-mounting-demo';src=(p/'original.glb').read_bytes();m=MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text());scale=110
r=AnchoredHingeRequest(mounting=m,face_x_mm=65,bridge=ClosureBridgeSpec(y_mm=32));report=study_hinge_attachment(src,scale,r);kit=export_hinge_attachment(src,scale,r,report['snapshot'],True)
(ROOT/'original.glb').write_bytes(src);(ROOT/'hinge-kit.zip').write_bytes(kit)
with ZipFile(BytesIO(kit)) as z:
    assert z.testzip() is None;z.extractall(ROOT/'kit')
checks={}
for p in (ROOT/'kit').rglob('*'):
    key=str(p.relative_to(ROOT/'kit'))
    if p.suffix=='.step':
        s=cq.importers.importStep(str(p)).val();assert s.isValid() and len(s.Solids())==1;checks[key]={'valid':True,'volume_mm3':s.Volume()}
    elif p.suffix=='.stl':
        s=trimesh.load(p,force='mesh');assert s.is_volume and s.body_count==1;checks[key]={'closed':True,'volume_mm3':float(s.volume),'faces':len(s.faces)}
    elif p.suffix=='.glb':
        s=trimesh.load(p,force='scene',process=False);assert s.geometry;checks[key]={'meshes':len(s.geometry),'faces':sum(len(m.faces) for m in s.geometry.values())}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps({'axis':report['hinge_axis_mm'],'pilot_holes':report['pilot_holes'],'bridge':report['bridge'],'poses':report['sampled_angles_deg'],'trim_mm3':report['trim_removed_mm3'],'checks':checks},indent=2))
