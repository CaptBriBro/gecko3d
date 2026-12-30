"""Reproducible local hinge-attachment demonstration, no remote access."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import trimesh
import cadquery as cq
from forma.services.organic_hinge import AnchoredHingeRequest,ClosureBridgeSpec,study_hinge_attachment,export_hinge_attachment
from forma.services.organic_mounting import MountingRequest
from forma.services.organic_seal import GasketSpec
from forma.services.organic_ports import PortSpec,PortFastening
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-mounting-demo';src=(p/'original.glb').read_bytes();m=MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text());scale=110
r=AnchoredHingeRequest(mounting=m,face_x_mm=75,bridge=ClosureBridgeSpec(y_mm=32),gasket=GasketSpec(),ports=PortSpec(flange_diameter_mm=26),port_fastening=PortFastening());report=study_hinge_attachment(src,scale,r);kit=export_hinge_attachment(src,scale,r,report['snapshot'],True)
(ROOT/'original.glb').write_bytes(src);(ROOT/'combined-kit.zip').write_bytes(kit)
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
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));print(json.dumps({'axis':report['hinge_axis_mm'],'pilot_holes':report['pilot_holes'],'bridge':report['bridge'],'poses':report['sampled_angles_deg'],'trim_mm3':report['trim_removed_mm3'],'gasket_squeeze_pct':report['seal']['nominal_squeeze_pct'],'gasket_fill_pct':report['seal']['nominal_fill_pct'],'port_centerline_mm':report['ports']['retained_centerline_mm'],'port_fastening':report['ports']['fastening'],'checks':checks},indent=2))
