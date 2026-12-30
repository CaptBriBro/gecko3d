"""Generate and reimport a modular formicarium with exact arc walls and multiple entrances.
Run from project root with PYTHONPATH=backend python examples/curved-nest-demo/generate.py.
"""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Formicaio curvo con ingressi multipli').model_dump(mode='json'));cad=bridge.install()['cad']
base=dict(width=174,length=87,height=26,wall=4.5,chamber_mode='paths',corner_radius=8,screw_style='boss',screw_count=4,opening_width=11,left_offset=18,right_offset=-18,right_open=True,bottom_enabled=True,bottom_offset=0,path_walls=[
 dict(kind='arc',center=(-18,0),radius=39,start_angle=-90,sweep=-180,thickness=3,entrances=[dict(position=28,width=9,height=7),dict(position=92,width=8,height=6)]),
 dict(kind='arc',center=(18,0),radius=39,start_angle=-90,sweep=180,thickness=3,entrances=[dict(position=35,width=8,height=6),dict(position=88,width=10,height=7)]),
 dict(kind='line',start=(-57,0),end=(57,0),thickness=2.5,entrances=[dict(position=27,width=8,height=6),dict(position=81,width=9,height=7)])])
C=cad.define_assembly_generator('ModuloCurvo','modular_nest',**base);a=C(name='A')
p=Project.model_validate(bridge.export()['project']);(out/'project.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'settings':base,'parts':{}}
for o in p.cad_objects:
 label='A-'+o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
 for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
 shape=cq.importers.importStep(str(out/f'{label}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-4
 results['parts'][label]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
