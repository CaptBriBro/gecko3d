"""Run from project root: PYTHONPATH=backend python examples/organic-tower-demo/generate.py.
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

chambers=[dict(height=17,depth=28,rounding=3,start_angle=-35,sweep=290),dict(height=25,depth=29,rounding=2,start_angle=140,sweep=290),dict(height=19,depth=30,rounding=3,start_angle=-35,sweep=290),dict(height=20,depth=29,rounding=4,start_angle=140,sweep=290)]
recipe=dict(core_style='organic',levels=5,organic_chambers=chambers,bottom_port=True,side_ports=[dict(angle=0,z=12,diameter=8),dict(angle=180,z=35,diameter=8)])
b,cad=start('Torre organica a settori');C=cad.define_assembly_generator('TorreOrganica','tower_nest',**recipe);C(name='Torre A');export(b,'sector')
b,cad=start('Torre con camere anulari');cad.tower_nest(core_style='organic',levels=7,chamber_rounding=3,passage_twist=60,top_plug=False);export(b,'ring')
(out/'recipe.json').write_text(json.dumps(recipe,indent=2))
