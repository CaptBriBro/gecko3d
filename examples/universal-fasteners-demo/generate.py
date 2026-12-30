"""Run from project root: PYTHONPATH=backend python examples/modular-outworld-demo/generate.py.
Outputs are nominal posed parts, not print layouts. Requires CadQuery and backend dependencies.
"""
from pathlib import Path
from itertools import combinations
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from forma.cad.model import validate

out=Path(__file__).resolve().parent
results={}
def start(name):
    b=Bridge([], '',Project(name=name).model_dump(mode='json'));return b,b.install()['cad']
def export(b,label):
    project=Project.model_validate(b.export()['project']);(out/f'{label}-project.json').write_text(project.model_dump_json(indent=2))
    rows=project.cad_objects;validate(rows);byid={o['id']:o for o in rows};cache={};ss=[solid(o,byid,cache) for o in rows]
    result={'parts':{},'max_pair_intersection_mm3':max((u.intersect(v).Volume() for u,v in combinations(ss,2)),default=0)}
    assert result['max_pair_intersection_mm3']<1e-5
    for i,(o,sh) in enumerate(zip(rows,ss)):
        name=f'{label}-{i+1:02d}-{o.get("mechanical_role",o["type"])}'
        for fmt in ('step','stl'):cq.exporters.export(sh,str(out/f'{name}.{fmt}'))
        imported=cq.importers.importStep(str(out/f'{name}.step')).val()
        assert imported.isValid() and len(imported.Solids())==1 and abs(imported.Volume()-sh.Volume())/sh.Volume()<1e-5
        result['parts'][name]={'volume_mm3':sh.Volume(),'step_volume_mm3':imported.Volume()}
        print(name,'verified',flush=True)
    results[label]=result;(out/'results.json').write_text(json.dumps(results,indent=2))
b,cad=start('Chiusure universali')
for kind,loc in [('gasket_flange',(-70,0,0)),('port_plug',(0,0,0)),('retaining_frame',(55,0,0))]:
    C=cad.define_assembly_generator(kind.capitalize(),kind);C(name=kind,location=loc)
export(b,'kits')
b,cad=start('Fissaggi su piastra')
p=cad.box(70,30,8)
for x,style in [(-22,'nut_trap'),(0,'heat_insert'),(22,'countersink')]:
    cad.fastener(p,style=style,x=x,diameter=6,depth=1.5,bore=3,clearance=0)
export(b,'plate')
