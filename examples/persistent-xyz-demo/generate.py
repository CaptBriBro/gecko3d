"""Run from repo root: PYTHONPATH=backend python examples/persistent-xyz-demo/generate.py.
Nominal assembly poses only. Supports for the tower and physical validation not included.
"""
from pathlib import Path
from itertools import combinations
import json
from copy import deepcopy
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from forma.cad.model import validate
out=Path(__file__).resolve().parent
b=Bridge([], '',Project(name='Rete XYZ persistente').model_dump(mode='json'));cad=b.install()['cad']
rail=dict(style='dovetail',width=10,depth=4,flare=2,height=12,z=3)
ports=[dict(face='upper',diameter=14,x=12,y=0)]
Box=cad.define_assembly_generator('ModuloBox','box_closure',width=100,length=80,height=30,wall=8,floor=3,lid=3,style='recess_adjustable',layout='assembly',vertical_ports=ports,side_rails=[dict(rail,side='right',role='male')])
Arena=cad.define_assembly_generator('ModuloArena','modular_outworld',width=120,length=100,side_rails=[dict(rail,side='left',role='female')],vent_count=8)
Tower=cad.define_assembly_generator('ModuloTorre','tower_nest',bottom_port=True,top_plug=False,levels=7)
a=Box(name='A');ar=Arena(name='B',location=(300,0,0));t=Tower(name='C',location=(600,0,0))
ar.mate_rail(a);t.mate_vertical(a,dict(lower_diameter=14,upper_diameter=10,bore=7,lower_insert=2,upper_insert=2,bridge_height=5))
def state():return {i.name:{'location':i.location,'members':[p.id for p in i.parts]} for i in (a,ar,t)}
def export(label):
    p=Project.model_validate(b.export()['project']);(out/f'{label}-project.json').write_text(p.model_dump_json(indent=2))
    rows=p.cad_objects;validate(rows);byid={o['id']:o for o in rows};cache={};shapes=[solid(o,byid,cache) for o in rows]
    result={'parts':{},'state':state(),'max_pair_intersection_mm3':max((u.intersect(v).Volume() for u,v in combinations(shapes,2)),default=0)}
    assert result['max_pair_intersection_mm3']<1e-5
    inst={i.id:i.name for i in p.cad_assembly_instances}
    for i,(row,sh) in enumerate(zip(rows,shapes)):
        name=f'{label}-{inst[row["assembly_instance_id"]]}-{i+1:02d}-{row.get("mechanical_role",row["type"])}'
        for fmt in ('step','stl'):cq.exporters.export(sh,str(out/f'{name}.{fmt}'))
        imported=cq.importers.importStep(str(out/f'{name}.step')).val();assert imported.isValid() and len(imported.Solids())==1 and abs(imported.Volume()-sh.Volume())/sh.Volume()<1e-5
        result['parts'][name]={'volume_mm3':sh.Volume(),'step_volume_mm3':imported.Volume()}
        print(name,'verified',flush=True)
    return result
before=export('before');new_ports=deepcopy(ports);new_ports[0]['x']=16
a.update(width=110,height=38,vertical_ports=new_ports)
after=export('after')
for k in before['state']:assert before['state'][k]['members']==after['state'][k]['members']
(out/'results.json').write_text(json.dumps({'before':before,'after':after},indent=2))
