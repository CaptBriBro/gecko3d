"""Generate and verify grid nest modules, run PYTHONPATH=backend python examples/nest-grid-demo/generate.py."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
base=dict(width=174,length=87,height=26,wall=4.5,chamber_mode='grid',grid_columns=3,grid_rows=2,top_enabled=True,bottom_enabled=True,left_offset=18,right_offset=-18,screw_count=4,opening_width=11,passage_width=9.5,passage_height=6.5)
a_settings=dict(base,top_open=True)
b_settings=dict(base,width=180,bottom_offset=2,bottom_open=True,top_enabled=False,grid_x_splits=[.30,.70],grid_y_splits=[.55],grid_edges=[['x',0,0,3,7,5],['y',1,0,0,-1,0],['y',2,0,0,0,0]])
bridge=Bridge([], '',Project(name='Formicai modulari XY').model_dump(mode='json'));cad=bridge.install()['cad']
A=cad.define_assembly_generator('GrigliaA','modular_nest',**a_settings)
B=cad.define_assembly_generator('GrigliaB','modular_nest',**b_settings)
offset=cad.nest_mating_offset(a_settings,b_settings,axis='y')
a=A(name='A');b=B(name='B',location=offset)
p=Project.model_validate(bridge.export()['project']);(out/'pair.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'settings':{'A':a_settings,'B':b_settings},'offset_mm':offset,'parts':{}}
for o in p.cad_objects:
 label=o['name'].split(' / ')[0]+'-'+o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
 for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
 shape=cq.importers.importStep(str(out/f'{label}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
 results['parts'][label]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
