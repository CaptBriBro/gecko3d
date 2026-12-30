"""Reproduce the two kits locally from previous verified source and mounting recipe."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import trimesh
import cadquery as cq
from forma.services.organic_closure import ClosureRequest,ClosureSeat,study_closure,export_closure
from forma.services.organic_mounting import MountingRequest
from forma.cad.panel_retention import PanelRetentionRecipe,export_retained_panel
ROOT=Path(__file__).parent
p=ROOT.parent/'organic-mounting-demo';src=(p/'original.glb').read_bytes();m=MountingRequest.model_validate_json((p/'integrated/recipe.json').read_text());scale=110
r=ClosureRequest(mounting=m,seats=[ClosureSeat(xy_mm=(-65,0)),ClosureSeat(xy_mm=(65,0),kind='magnet')]);report=study_closure(src,scale,r);closure=export_closure(src,scale,r,report['snapshot'],True)
pr=PanelRetentionRecipe();panel=export_retained_panel(pr)
checks={}
for name,data in [('closure',closure),('panel',panel)]:
    (ROOT/f'{name}-kit.zip').write_bytes(data)
    with ZipFile(BytesIO(data)) as z:
        assert z.testzip() is None;z.extractall(ROOT/name)
    for path in (ROOT/name).rglob('*'):
        key=name+'/'+str(path.relative_to(ROOT/name))
        if path.suffix=='.stl':
            mesh=trimesh.load(path,force='mesh');assert mesh.is_volume;checks[key]={'volume_mm3':float(mesh.volume),'faces':len(mesh.faces),'closed':bool(mesh.is_watertight)}
        elif path.suffix=='.step':
            sh=cq.importers.importStep(str(path)).val();assert sh.isValid() and len(sh.Solids())==1;checks[key]={'volume_mm3':sh.Volume(),'valid':True}
        elif path.suffix=='.glb':
            sc=trimesh.load(path,force='scene',process=False);assert sc.geometry;checks[key]={'meshes':len(sc.geometry),'faces':sum(len(g.faces) for g in sc.geometry.values())}
(ROOT/'verification.json').write_text(json.dumps(checks,indent=2));(ROOT/'closure-recipe.json').write_text(r.model_dump_json(indent=2));(ROOT/'panel-recipe.json').write_text(pr.model_dump_json(indent=2));print(json.dumps({'seats':report['seats'],'removed_mm3':report['cavity']['removed_mm3'],'split_mm':report['split_mm'],'checks':checks},indent=2))
