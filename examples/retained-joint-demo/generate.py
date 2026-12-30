"""Run from repo root: PYTHONPATH=backend python examples/retained-joint-demo/generate.py."""
from pathlib import Path
import json
from itertools import combinations
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
from forma.cad.geometry import solid
out=Path(__file__).resolve().parent
common=dict(width=100,length=110,height=30,wall=3,corner_radius=6,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',lid_holes=[(-25,-47),(25,-47),(-25,47),(25,47)],lid_mode='frame',panel_inset=14,frame_width=17)
a=common|dict(right_enabled=True,right_open=True,side_rails=[dict(side='right',role='female',offset=y,insertion='top',height=20,z=10,depth=7,grip_overhang=5,retainer_diameter=2.4) for y in (-33,33)])
b=common|dict(width=120,left_enabled=True,left_open=True,side_rails=[dict(side='left',role='female',offset=y,insertion='top',height=20,z=10,depth=7,grip_overhang=5,retainer_diameter=2.4) for y in (-33,33)])
bridge=Bridge([], '',Project(name='Due moduli a cornice, chiavi con fermo').model_dump(mode='json'));cad=bridge.install()['cad']
plan=cad.nest_connector_plan(a,b,axis='x')
for name,settings,off in [('A',a,(0,0,0)),('B',b,plan['offset'])]:
    C=cad.define_assembly_generator('Modulo'+name,'modular_nest',**settings);C(name=name,location=off)
for i,k in enumerate(plan['keys'],1):
    Key=cad.define_assembly_generator('Chiave'+str(i),'joint_key',**k['settings']);Key(name='K'+str(i),location=k['position'])
p=Project.model_validate(bridge.export()['project']);(out/'pair.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'plan':plan,'parts':{},'max_pair_intersection_mm3':0}
byid={o['id']:o for o in p.cad_objects};cache={};shapes=[solid(o,byid,cache) for o in p.cad_objects]
for u,v in combinations(shapes,2):results['max_pair_intersection_mm3']=max(results['max_pair_intersection_mm3'],u.intersect(v).Volume())
assert results['max_pair_intersection_mm3']<1e-5
for inst in p.cad_assembly_instances:
    for id in inst.members:
        o=byid[id];name=inst.name+'-'+o['mechanical_role'];m=svc.measure(p.cad_objects,id)
        for fmt in ('step','stl'):(out/f'{name}.{fmt}').write_bytes(svc.export(p.cad_objects,[id],fmt,p))
        sh=cq.importers.importStep(str(out/f'{name}.step')).val();assert sh.isValid() and abs(sh.Volume()-m['volume_mm3'])<1e-4
        results['parts'][name]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=sh.Volume(),position=o['position']);print(name,'verified',flush=True)
        (out/'results.json').write_text(json.dumps(results,indent=2))
