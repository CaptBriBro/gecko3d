"""Run from the root with PYTHONPATH=backend python examples/nest-levels-demo/generate.py."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
settings=dict(width=174,length=87,height=26,wall=4.5,corner_radius=8,screw_style='boss',screw_count=4,opening_width=11,left_offset=18,right_offset=-18,right_open=True,bottom_enabled=True,bottom_offset=0,chamber_mode='paths',path_walls=[
 dict(kind='line',start=(-42,-39),end=(-42,39),thickness=3,entrances=[dict(position=39,width=9,height=7)]),
 dict(kind='line',start=(42,-39),end=(42,39),thickness=3,entrances=[dict(position=39,width=9,height=7)])],
 lid_mode='frame',lid=3.5,lid_recess_depth=3.5,panel_inset=12,frame_width=15,panel_thickness=2,lid_rim=1.2,lid_fit_clearance=.25,panel_fit_clearance=.25,lid_support_thickness=6.5,panel_support_overlap=8,
 floor_levels=[dict(center=(0,0),width=24,length=20,rise=6,ramp_side='left',ramp_length=15),dict(center=(62,12),width=16,length=12,rise=3,ramp_side='bottom',ramp_length=10)])
bridge=Bridge([], '',Project(name='Nest levels').model_dump(mode='json'));cad=bridge.install()['cad'];C=cad.define_assembly_generator('Levels','modular_nest',**settings);a=C(name='A')
p=Project.model_validate(bridge.export()['project']);(out/'nest-levels.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'settings':settings,'parts':{}}
for o in p.cad_objects:
 role=o['mechanical_role'];m=svc.measure(p.cad_objects,o['id']);name=f'nest-levels-{role}'
 for fmt in ('step','stl'):(out/f'{name}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
 shape=cq.importers.importStep(str(out/f'{name}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-4
 results['parts'][role]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume(),position=o['position'])
 (out/'results.json').write_text(json.dumps(results,indent=2))
 print(role,'verified',flush=True)
