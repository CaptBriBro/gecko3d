"""Verify the front-end edited plans against actual Pydantic and CAD geometry."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
from forma.services.unified_workflow import WorkflowPlan
from forma.services.fluidic_advanced import build_bent_tube,export_bent_tube
import trimesh
ROOT=Path(__file__).parent
reports={}
for variant in ('before','after'):
    plan=WorkflowPlan.model_validate_json((ROOT/f'plan-{variant}.json').read_text())
    opts=plan.steps[0].action.options
    part,lumen,report=build_bent_tube(opts)
    kit=export_bent_tube(opts)
    with ZipFile(BytesIO(kit)) as z:
        assert z.testzip() is None
        for name in ('part','lumen'):
            (ROOT/f'{variant}-{name}.stl').write_bytes(z.read(name+'.stl'))
            m=trimesh.load(BytesIO(z.read(name+'.stl')),file_type='stl',force='mesh');assert m.is_volume
    (ROOT/f'{variant}-kit.zip').write_bytes(kit)
    reports[variant]={'parameters':opts.model_dump(mode='json'),'material_mm3':part.Volume(),'lumen_mm3':lumen.Volume(),'report':report}
assert reports['after']['material_mm3']>reports['before']['material_mm3']
(ROOT/'cad-report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False)+'\n');print(json.dumps(reports,indent=2,ensure_ascii=False))
# Synthetic pick uses actual local coordinates of a test cube shell.
from forma.services.mesh_grid import grid_glb
from forma.services.mesh_shell import shell_glb, ShellOptions
from forma.services.mesh_editing import analyze_glb
from test_mesh_editing import cube
source,_=shell_glb(cube(),20,ShellOptions(wall_mm=3,pitch_mm=.6))
(ROOT/'grid-source.glb').write_bytes(source)
plan=WorkflowPlan.model_validate_json((ROOT/'grid-plan.json').read_text())
result,report=grid_glb(source,20,plan.steps[0].action.options)
assert report['holes']>0 and analyze_glb(result)['closed_edge_manifold']
(ROOT/'grid-result.glb').write_bytes(result)
(ROOT/'grid-report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
for name in ('grid-source','grid-result'):
    scene=trimesh.load(ROOT/f'{name}.glb',force='scene');assert scene.geometry
print('Grid holes:',report['holes'],'removed mm3:',report['removed_voxel_mm3'])
