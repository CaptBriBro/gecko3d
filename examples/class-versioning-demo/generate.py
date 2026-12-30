"""Run from repo root: PYTHONPATH=backend python examples/class-versioning-demo/generate.py"""
from pathlib import Path
import json
from copy import deepcopy
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
plate=create('box',{'width':10,'depth':8,'height':3},(0,0,1.5),'Plate')
p=Project(name='Class versioning demo',cad_objects=[plate])
bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
Plate=cad.define_assembly([plate['id']],name='Plate')
Unit=cad.define_composite('Unit',[dict(id='plate',template_id='Plate',expressions={'m1_width':'out'})],parameters={'width':10,'out':0},formulas={'out':'width'})
a=Unit(name='A',location=(40,0,0),width=12)
b=Unit(name='B',location=(80,0,0),width=10)
V2=Unit.revise('UnitV2',formulas={'out':'width * 2'})
svc=CadService();results={'diff':Unit.compare_revision(V2)}
for label in ('before','after','reverse'):
    if label=='after':a=a.migrate(V2)
    if label=='reverse':a=a.migrate(Unit)
    p=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    info={};byid={o['id']:o for o in p.cad_objects}
    for i in p.cad_assembly_instances:
        oid=i.members[0];m=svc.measure(p.cad_objects,oid)
        for fmt in ('step','stl'):(out/f'{label}-{i.name}.{fmt}').write_bytes(svc.export(p.cad_objects,[oid],fmt,p))
        s=cq.importers.importStep(str(out/f'{label}-{i.name}.step')).val();assert s.isValid() and abs(s.Volume()-m['volume_mm3'])<1e-5
        info[i.name]=dict(instance_id=i.id,definition_id=i.template_id,body_id=oid,width_mm=byid[oid]['params']['width'],volume_mm3=m['volume_mm3'],step_volume_mm3=s.Volume())
    results[label]=info
assert results['before']['A']['body_id']==results['after']['A']['body_id']==results['reverse']['A']['body_id']
assert results['before']['B']==results['after']['B']==results['reverse']['B']
assert [results[k]['A']['width_mm'] for k in ('before','after','reverse')]==[12,24,12]
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
