"""Run from project root: PYTHONPATH=backend python examples/xyz-connection-demo/generate.py.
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
        assert imported.isValid() and abs(imported.Volume()-sh.Volume())<1e-4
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

lower=dict(kind='modular_nest',width=174,length=87,height=26,wall=4.5,floor=3,lid=3.5,corner_radius=8,chambers=3,left_enabled=False,right_enabled=False,lid_mode='frame',panel_thickness=2,panel_inset=12,frame_width=15,screw_style='boss',screw_count=4,layout='assembly',vertical_ports=[dict(face='upper',x=-45,y=0,diameter=14)])
upper=dict(kind='modular_nest',width=100,length=80,height=30,wall=4,floor=3,lid=3,chambers=1,left_enabled=False,right_enabled=False,layout='assembly',vertical_ports=[dict(face='lower',x=-10,y=0,diameter=16)])
adapter=dict(lower_diameter=14,upper_diameter=16,bore=9,lower_insert=2,upper_insert=2,bridge_height=10)
b,p=assembly('Due formicai sovrapposti',lower,upper,adapter);(out/'pair-plan.json').write_text(json.dumps(p,indent=2));export(b,'pair')
box=dict(kind='box_closure',width=110,length=90,height=30,wall=4,floor=3,lid=3,corner_radius=6,style='recess_adjustable',layout='assembly',vertical_ports=[dict(face='upper',x=12,y=0,diameter=14)])
tower=dict(kind='tower_nest',bottom_port=True,bottom_port_diameter=10,top_port=True)
adapter=dict(lower_diameter=14,upper_diameter=10,bore=7,lower_insert=2,upper_insert=2,bridge_height=5)
b,p=assembly('Torre collegata sopra il box',box,tower,adapter);(out/'tower-plan.json').write_text(json.dumps(p,indent=2));export(b,'tower')
