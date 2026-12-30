"""Exercise the exact generated frontend recipes with the real geometry and ERC engines."""
from pathlib import Path
from io import BytesIO
import json
import pytest
import cadquery as cq
import trimesh
from forma.domain.models import Project
from forma.domain.mechanical import BoxClosureSettings
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService
from forma.services.catalog import ComponentCatalog
from forma.services.electronics import CircuitService
from forma.cad.geometry import solid
ROOT=Path(__file__).resolve().parents[2]
RECIPES=json.loads((ROOT/'examples/guided-box-demo/recipes.json').read_text())

@pytest.mark.parametrize('recipe',RECIPES,ids=[r['style'] for r in RECIPES])
def test_guided_box_real_kit(recipe,tmp_path):
    p=Project();before=p.model_dump_json();r=MechanicalService().execute(p,BoxClosureSettings.model_validate(recipe));parts=r.objects;cad=CadService();assert p.model_dump_json()==before
    assert len(parts)==(3 if recipe['style']=='hinge' else 2) and set(r.printable_ids)=={o['id'] for o in parts}
    assert all(o['assembly_pose'] for o in parts)
    mounted=[{**o,**o['assembly_pose']} for o in parts];shapes=[solid(o,{}, {}) for o in mounted]
    assert all(x.isValid() and len(x.Solids())==1 for x in shapes)
    assert all(x.intersect(y).Volume()<1e-5 for i,x in enumerate(shapes) for y in shapes[i+1:])
    for o in parts:
        assert solid(o,{},{}).BoundingBox().zmin==pytest.approx(0,abs=1e-5)
        # STL tessellation may not sample the exact low point of a curved surface.
        m=trimesh.load(BytesIO(cad.export(parts,[o['id']],'stl')),file_type='stl',force='mesh');assert m.is_volume and m.bounds[0,2]==pytest.approx(0,abs=.001)
        f=tmp_path/(o['id']+'.step');f.write_bytes(cad.export(parts,[o['id']],'step'));assert cq.importers.importStep(str(f)).val().Volume()==pytest.approx(solid(o,{},{}).Volume(),rel=1e-6)
    if recipe['style']=='recess':
        for pose in (parts,mounted):
            m=cad.mesh(pose);assert not m['errors'] and len(m['meshes'])==2

def test_guided_box_connection_trial_and_short():
    p=ComponentCatalog().demo();p.nets=[];before=p.model_dump_json();a,b=p.instances
    def draft(pin_a,pin_b):
        raw=p.model_dump();raw['nets']=[{'id':'trial','name':'Collegamento 1','endpoints':[{'instance_id':a.id,'pin':pin_a},{'instance_id':b.id,'pin':pin_b}]}];return Project.model_validate(raw)
    service=CircuitService();ok=service.analyze(draft('GND','GND'));bad=service.analyze(draft('3V3','GND'))
    assert not any(w['severity']=='error' for w in ok['warnings']) and any(w['severity']=='error' and 'corto' in w['message'] for w in bad['warnings']);assert p.model_dump_json()==before
