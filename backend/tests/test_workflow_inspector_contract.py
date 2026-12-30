from pathlib import Path
import json
import pytest
from pydantic import ValidationError
from forma.services.unified_workflow import WorkflowPlan
ROOT=Path(__file__).resolve().parents[2]
def test_inspector_schema_matches_backend():
    path=ROOT/'frontend/src/lib/workflow/action-schema.json'
    assert json.loads(path.read_text())==WorkflowPlan.model_json_schema()
@pytest.mark.parametrize('variant',['before','after'])
def test_inspector_demo_plan_valid(variant):
    p=WorkflowPlan.model_validate_json((ROOT/'examples/workflow-inspector-demo'/f'plan-{variant}.json').read_text())
    assert p.steps[0].action.options.inner_diameter_mm==({'before':4,'after':6}[variant])
def test_backend_cross_field_validation_remains_authoritative():
    d={'message':'demo','steps':[{'id':'tube','title':'tube','action':{'kind':'bent_tube','options':{'points_mm':[[0,0,0],[0,0,0]],'inner_diameter_mm':4,'wall_mm':2,'bend_radius_mm':10}}}]}
    # Model accepts the syntactic recipe; geometric solver rejects coincident points.
    from forma.services.fluidic_advanced import build_bent_tube
    p=WorkflowPlan.model_validate(d)
    with pytest.raises(ValueError):build_bent_tube(p.steps[0].action.options)
def test_simulated_pick_drives_real_grid():
    from forma.services.mesh_grid import grid_glb
    from forma.services.mesh_editing import analyze_glb
    p=WorkflowPlan.model_validate_json((ROOT/'examples/workflow-inspector-demo/grid-plan.json').read_text())
    data=(ROOT/'examples/workflow-inspector-demo/grid-source.glb').read_bytes()
    assert p.steps[0].action.options.center_mm==(20,20,40)
    derived,r=grid_glb(data,20,p.steps[0].action.options)
    assert r['holes']>0 and analyze_glb(derived)['closed_edge_manifold']
