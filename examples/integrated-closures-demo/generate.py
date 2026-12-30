"""Run from project root: PYTHONPATH=backend python examples/integrated-closures-demo/generate.py.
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
        name=f'{label}-{i+1:02d}-{o.get("mechanical_role",o.get("generated_role",o["type"]))}'
        for fmt in ('step','stl'):cq.exporters.export(sh,str(out/f'{name}.{fmt}'))
        imported=cq.importers.importStep(str(out/f'{name}.step')).val()
        assert imported.isValid() and len(imported.Solids())==1 and abs(imported.Volume()-sh.Volume())/sh.Volume()<1e-5
        result['parts'][name]={'volume_mm3':sh.Volume(),'step_volume_mm3':imported.Volume()}
        print(name,'verified',flush=True)
    results[label]=result;(out/'results.json').write_text(json.dumps(results,indent=2))
b,cad=start('Box con guarnizione, svasature e tappi')
cad.box_closure(style='flange',layout='assembly',width=100,length=80,height=30,wall=6,corner_radius=8,seal_width=2,seal_inset=3,lid_countersink_diameter=6,lid_countersink_depth=1,vertical_ports=[dict(face='upper',x=-10,plugged=True),dict(face='lower',x=10,plugged=True)])
export(b,'box')
b,cad=start('Formicaio con guarnizione')
cad.modular_nest(width=100,length=64,wall=6,seal_width=2,seal_inset=3)
export(b,'nest')
b,cad=start('Griglia con cornice')
cad.vent_grille(retainer_thickness=3)
export(b,'grille')
from forma.services.catalog import ComponentCatalog
p=ComponentCatalog().demo();p.enclosure.lid_style='screws';p.enclosure.wall=6;p.enclosure.lid=3;p.enclosure.seal_width=2;p.enclosure.lid_countersink_diameter=6
b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];cad.generate_enclosure()
export(b,'ecad')
