"""Run from repo root: PYTHONPATH=backend python examples/tower-nest-demo/generate.py."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Torre cilindrica').model_dump(mode='json'));cad=bridge.install()['cad']
Tower=cad.define_assembly_generator('Tower','tower_nest',diameter=80,tube_height=120,levels=7,top_port=True)
Tower(name='Torre A')
p=Project.model_validate(bridge.export()['project']);(out/'tower.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={}
for o in p.cad_objects:
    role=o['mechanical_role'];id=o['id'];m=svc.measure(p.cad_objects,id)
    for fmt in ('step','stl'):(out/f'{role}.{fmt}').write_bytes(svc.export(p.cad_objects,[id],fmt,p))
    shape=cq.importers.importStep(str(out/f'{role}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-4
    results[role]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume(),position=o['position']);print(role,'verified',flush=True)
(out/'results.json').write_text(json.dumps(results,indent=2))
