"""PYTHONPATH=backend python examples/quick-lock-completion-demo/generate.py
Real CadQuery/OCC geometry, assembly poses, per-part STL/STEP and round-trip checks.
"""
from pathlib import Path
from itertools import combinations
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from forma.cad.model import validate
from forma.domain.nest import NestSettings
from forma.cad.nest_connector import plan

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

b,cad=start('Box con cartuccia a perno imperdibile')
C=cad.define_assembly_generator('BoxRapido','box_closure',style='recess_adjustable',width=100,length=90,height=55,wall=4,corner_radius=5,layout='assembly',side_cartridges=[dict(side='right',offset=0,z=26,recess_depth=1,pin_lock='bayonet_guarded',frame_thickness=5.5,pin_embed=4,pin_captive=True,variant='open')])
a=C(name='Box A');a.update(width=110)
export(b,'captive')
b,cad=start('Due moduli e chiave strutturale a baionetta')
rail=dict(role='female',insertion='top',height=20,z=10,offset=0,depth=9,grip_overhang=7,retainer_diameter=4,retainer_mode='bayonet',retainer_pilot=1.8,retainer_depth=3)
common=dict(width=100,length=110,height=30,wall=3,panel_inset=16,frame_width=19,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0,lid_mode='frame',layout='assembly')
a,b_spec=[NestSettings(**common,side_rails=[dict(rail,side=s)]) for s in ('right','left')]
pp=plan(a,b_spec,'x');k=pp['keys'][0]
(out/'structural-plan.json').write_text(json.dumps(pp,indent=2))
A=cad.define_assembly_generator('ModuloA','modular_nest',**a.model_dump(exclude={'kind'}));B=cad.define_assembly_generator('ModuloB','modular_nest',**b_spec.model_dump(exclude={'kind'}));K=cad.define_assembly_generator('ChiaveRapida','joint_key',**k['settings'])
A(name='Modulo A');B(name='Modulo B',location=pp['offset']);K(name='Chiave',location=k['position'])
export(b,'structural')
