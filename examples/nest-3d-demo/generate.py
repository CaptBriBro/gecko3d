"""Run from repo root: PYTHONPATH=backend python examples/nest-3d-demo/generate.py."""
from pathlib import Path
import json
from itertools import combinations
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
from forma.cad.geometry import solid
out=Path(__file__).resolve().parent
common=dict(width=100,length=80,height=30,wall=3,corner_radius=6,chambers=3,chamber_mode='maze',maze_offset=10,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=2,lid_holes=[(-30,-33),(30,-33),(-30,33),(30,33)],lid_mode='frame',panel_inset=10,frame_width=14,stack_posts=True)
a=common|dict(side_rails=[dict(side='top',role='male')],hydration_enabled=True,hydration_x=-30,hydration_width=18,hydration_length=16)
b=common|dict(chambers=2)
c=common|dict(side_rails=[dict(side='bottom',role='female')],stack_posts=False)
bridge=Bridge([], '',Project(name='Moduli 3D').model_dump(mode='json'));cad=bridge.install()['cad']
off_b=cad.nest_mechanical_offset(a,b,axis='z');off_c=cad.nest_mechanical_offset(a,c,axis='y')
for name,settings,off in [('A',a,(0,0,0)),('B',b,off_b),('C',c,off_c)]:
    C=cad.define_assembly_generator('Modulo'+name,'modular_nest',**settings);C(name=name,location=off)
p=Project.model_validate(bridge.export()['project']);(out/'nest-3d.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'offset_B':off_b,'offset_C':off_c,'parts':{},'max_pair_intersection_mm3':0}
byid={o['id']:o for o in p.cad_objects};cache={};shapes=[solid(o,byid,cache) for o in p.cad_objects]
for u,v in combinations(shapes,2):results['max_pair_intersection_mm3']=max(results['max_pair_intersection_mm3'],u.intersect(v).Volume())
assert results['max_pair_intersection_mm3']<1e-5
for inst in p.cad_assembly_instances:
    for id in inst.members:
        o=byid[id];role=o['mechanical_role'];name=inst.name+'-'+role;m=svc.measure(p.cad_objects,id)
        for fmt in ('step','stl'):(out/f'{name}.{fmt}').write_bytes(svc.export(p.cad_objects,[id],fmt,p))
        shape=cq.importers.importStep(str(out/f'{name}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-4
        results['parts'][name]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume(),position=o['position'])
        (out/'results.json').write_text(json.dumps(results,indent=2));print(name,'verified',flush=True)
print('All verified',flush=True)
