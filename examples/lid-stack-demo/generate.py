"""Run from the root with PYTHONPATH=backend python examples/lid-stack-demo/generate.py."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
base=dict(width=174,length=87,height=26,wall=4.5,chamber_mode='paths',corner_radius=8,screw_style='boss',screw_count=4,opening_width=11,left_offset=18,right_offset=-18,right_open=True,bottom_enabled=True,bottom_offset=0,path_walls=[
 dict(kind='spline',points=[(-42,-40),(-62,-15),(-20,15),(-42,40)],thickness=3,entrances=[dict(position=21,width=9,height=7),dict(position=62,width=8,height=6)]),
 dict(kind='spline',points=[(42,-40),(22,-15),(65,15),(42,40)],thickness=3,entrances=[dict(position=22,width=8,height=6),dict(position=64,width=10,height=7)])])
svc=CadService();results={}
for label,kind,settings in [
 ('nest-frame','modular_nest',dict(**base,lid_mode='frame',panel_inset=12,frame_width=15,lid_recess_depth=-1,panel_thickness=2)),
 ('nest-recess','modular_nest',dict(**base,lid_mode='recess',lid_recess_depth=3.5)),
 ('box-frame','box_closure',dict(style='panel_frame',width=100,length=80,height=30,wall=4,corner_radius=8,lid=3,panel_thickness=2,layout='assembly'))]:
 bridge=Bridge([], '',Project(name=label).model_dump(mode='json'));cad=bridge.install()['cad'];C=cad.define_assembly_generator('Box','modular_nest' if kind=='modular_nest' else 'box_closure',**settings);a=C(name='A')
 p=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(p.model_dump_json(indent=2))
 results[label]={'settings':settings,'parts':{}}
 for o in p.cad_objects:
  role=o['mechanical_role'];m=svc.measure(p.cad_objects,o['id']);name=f'{label}-{role}'
  for fmt in ('step','stl'):(out/f'{name}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
  shape=cq.importers.importStep(str(out/f'{name}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-4
  results[label]['parts'][role]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume(),position=o['position'])
 (out/'results.json').write_text(json.dumps(results,indent=2))
 print(label,'verified',len(p.cad_objects),'STEP solids',flush=True)
