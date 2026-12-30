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
def assembly(name,lower,upper,adapter,li=0,ui=0):
    b,cad=start(name)
    p=cad.vertical_connection_plan(lower,upper,adapter,lower_index=li,upper_index=ui)
    A=cad.define_assembly_generator('ModuloInferiore',lower['kind'],**{k:v for k,v in lower.items() if k!='kind'})
    B=cad.define_assembly_generator('ModuloSuperiore',upper['kind'],**{k:v for k,v in upper.items() if k!='kind'})
    C=cad.define_assembly_generator('Raccordo','tube_adapter',**adapter)
    if p['excluded_lower_roles']:raise ValueError('Questo esempio non rimuove parti di classi')
    A(name='Inferiore');B(name='Superiore',location=p['offset']);C(name='Raccordo',location=p['adapter_position'])
    return b,p

arena=dict(kind='modular_outworld',width=120,length=100,height=80,side_ports=[dict(side='bottom',offset=0,z=12,diameter=10)],side_rails=[dict(side='right',role='male',width=10,depth=4,flare=2,height=12,z=3)],vertical_ports=[dict(face='lower',diameter=16)])
nest=dict(kind='modular_nest',width=100,length=80,height=30,wall=4,floor=3,lid=3,chambers=1,left_enabled=False,right_enabled=False,layout='assembly',vertical_ports=[dict(face='upper',diameter=14)])
adapter=dict(lower_diameter=14,upper_diameter=16,bore=9,lower_insert=2,upper_insert=2,bridge_height=5)
b,p=assembly('Arena sopra formicaio — sostegni non inclusi',nest,arena,adapter);(out/'vertical-plan.json').write_text(json.dumps(p,indent=2));export(b,'vertical')
b,cad=start('Arena affiancata a formicaio');a={**arena,'vertical_ports':[]};n={**nest,'vertical_ports':[],'side_rails':[dict(side='left',role='female',width=10,depth=4,flare=2,height=12,z=3)]};p=cad.side_rail_connection_plan(a,n);A=cad.define_assembly_generator('Arena','modular_outworld',**{k:v for k,v in a.items() if k!='kind'});N=cad.define_assembly_generator('Nido','modular_nest',**{k:v for k,v in n.items() if k!='kind'});A(name='Arena');N(name='Nido',location=p['offset']);(out/'side-plan.json').write_text(json.dumps(p,indent=2));export(b,'side')
(out/'recipe.json').write_text(json.dumps(dict(arena=arena,nest=nest,adapter=adapter),indent=2))
