"""Generate and verify exact rounded box/nest geometry. PYTHONPATH=backend python examples/rounded-nest-demo/generate.py"""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Formicai: raggi indipendenti e fissaggi').model_dump(mode='json'));cad=bridge.install()['cad']
base=dict(width=174,length=87,height=26,wall=4.5,chamber_mode='grid',grid_columns=3,grid_rows=2,top_enabled=False,bottom_enabled=True,left_offset=18,right_offset=-18,screw_count=4,opening_width=11,passage_width=9.5,passage_height=6.5,right_open=True,screw_style='boss',screw_boss_diameter=8,screw_pilot_depth=6,corner_radius=8,grid_edges=[('x',0,0,9,7,5),('x',1,0,-5,8,6),('y',2,0,12,9,6)])
A=cad.define_assembly_generator('Modulo','modular_nest',**base)
a=A(name='A');b=A(name='B',location=(220,0,0),corner_radius=12)
free=dict(width=120,length=90,height=26,wall=3,corner_radius=8,chamber_mode='free',left_enabled=False,right_enabled=False,screw_style='boss',screw_count=2,free_walls=[(-57,-30,57,30,2,27,8,6),(0,0,0,42,2,23,9,6),(0,-42,0,0,2,17,7,6)])
C=cad.define_assembly_generator('LabirintoLibero','modular_nest',**free);c=C(name='C',location=(0,140,0))
Box=cad.define_assembly_generator('Scatola','box_closure',style='flange',corner_radius=0,layout='assembly');d=Box(name='D',location=(180,140,0));e=Box(name='E',location=(280,140,0),corner_radius=10)
p=Project.model_validate(bridge.export()['project']);(out/'project.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'settings':{'A':base,'B':dict(base,corner_radius=12),'C':free,'D':{'corner_radius':0},'E':{'corner_radius':10}},'parts':{}}
for o in p.cad_objects:
 label=o['name'].split(' / ')[0]+'-'+o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
 for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
 shape=cq.importers.importStep(str(out/f'{label}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
 results['parts'][label]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
