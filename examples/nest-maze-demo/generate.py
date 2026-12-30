"""Generate and verify two labyrinth modules; run from project root with PYTHONPATH=backend."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Formicai modulari a labirinto').model_dump(mode='json'));cad=bridge.install()['cad']
a_settings=dict(width=102,length=64,height=26,wall=4,chambers=5,opening_width=11,left_offset=3,right_offset=3,screw_count=4,right_open=True,chamber_mode='maze',maze_offset=14,chamber_widths=[17,15,20,16,18])
b_settings=dict(width=120,length=70,height=26,wall=3,chambers=4,opening_width=11,left_offset=-2,left_open=True,chamber_mode='maze',maze_offset=-15,passage_width=10,screw_count=3)
# Fixed width lists belong to the generator recipe; separate definitions allow different lists.
A=cad.define_assembly_generator('LabirintoA','modular_nest',**a_settings)
B=cad.define_assembly_generator('LabirintoB','modular_nest',**b_settings)
offset=cad.nest_mating_offset(a_settings,b_settings)
a=A(name='A');b=B(name='B',location=offset)
p=Project.model_validate(bridge.export()['project']);(out/'pair.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'settings':{'A':a_settings,'B':b_settings},'offset_mm':offset,'parts':{}}
for o in p.cad_objects:
    label=o['name'].split(' / ')[0]+'-'+o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
    shape=cq.importers.importStep(str(out/f'{label}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
    results['parts'][label]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
