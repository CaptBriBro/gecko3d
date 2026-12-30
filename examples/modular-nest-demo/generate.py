"""Run from the root with PYTHONPATH=backend. Exports two compatible modules."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Formicaio modulare').model_dump(mode='json'));cad=bridge.install()['cad']
settings_a=dict(right_offset=3,right_open=True)
settings_b=dict(width=120,left_offset=-2,left_open=True,chambers=2)
Class=cad.define_assembly_generator('Formicaio','modular_nest',layout='assembly')
offset=cad.nest_mating_offset(settings_a,settings_b)
a=Class(name='A',**settings_a);b=Class(name='B',location=offset,**settings_b)
p=Project.model_validate(bridge.export()['project']);(out/'pair.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'offset_mm':offset,'parts':{}}
for o in p.cad_objects:
    label=o['name'].split(' / ')[0]+'-'+o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
    shape=cq.importers.importStep(str(out/f'{label}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
    results['parts'][label]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
