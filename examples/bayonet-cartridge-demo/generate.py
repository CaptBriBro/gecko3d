"""PYTHONPATH=backend python examples/bayonet-cartridge-demo/generate.py"""
from pathlib import Path
from itertools import combinations
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
from forma.cad.geometry import solid
out=Path(__file__).resolve().parent
b=Bridge([], '',Project(name='Cartucce a baionetta montate su box e piastra').model_dump(mode='json'));cad=b.install()['cad']
a=next(o for o in cad.box_closure(style='recess_adjustable',width=100,length=90,height=55,wall=4,corner_radius=5,layout='assembly') if o.d.get('mechanical_role')=='body')
cad.face_cartridge(a,point=(50,0,26),normal=(1,0,0),x_dir=(0,1,0),wall_depth=4,recess_depth=1,variant='open',pin_lock='bayonet')
p=cad.box(70,65,4,location=(140,0,2));cad.face_cartridge(p,point=(140,0,4),normal=(0,0,1),recess_depth=1,variant='blind',pin_lock='bayonet')
project=Project.model_validate(b.export()['project']);(out/'project.json').write_text(project.model_dump_json(indent=2))
svc=CadService();byid={o['id']:o for o in project.cad_objects};cache={};results={'parts':{},'max_pair_intersection_mm3':0}
ss=[solid(o,byid,cache) for o in project.cad_objects]
for u,v in combinations(ss,2):results['max_pair_intersection_mm3']=max(results['max_pair_intersection_mm3'],u.intersect(v).Volume())
assert results['max_pair_intersection_mm3']<1e-5
for o,sh in zip(project.cad_objects,ss):
    recipe=o.get('face_part_recipe',{});name=('box' if o['id']==a.id or o.get('mechanical_role')=='lid' or recipe.get('host_id')==a.id else 'plate')+'-'+(recipe.get('role') or o.get('mechanical_role') or 'host')
    if name=='box-body':name='box-host'
    for fmt in ('step','stl'):(out/f'{name}.{fmt}').write_bytes(svc.export(project.cad_objects,[o['id']],fmt,project))
    imported=cq.importers.importStep(str(out/f'{name}.step')).val();assert imported.isValid() and abs(imported.Volume()-sh.Volume())<1e-4
    results['parts'][name]={'volume_mm3':sh.Volume(),'step_volume_mm3':imported.Volume()};print(name,'verified',flush=True)
    (out/'results.json').write_text(json.dumps(results,indent=2))
