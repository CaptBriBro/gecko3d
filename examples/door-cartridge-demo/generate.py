"""Run from repo root: PYTHONPATH=backend python examples/door-cartridge-demo/generate.py."""
from pathlib import Path
import json
from itertools import combinations
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService
from forma.cad.geometry import solid
out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Cartucce universali intercambiabili').model_dump(mode='json'));cad=bridge.install()['cad']
for name,variant,x in [('A','open',0),('B','blind',60)]:
    C=cad.define_assembly_generator('Cartuccia'+name,'door_cartridge',variant=variant);C(name=name,location=(x,0,0))
p=Project.model_validate(bridge.export()['project']);(out/'cartridges.json').write_text(p.model_dump_json(indent=2))
svc=CadService();results={'parts':{},'max_pair_intersection_mm3':0}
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
