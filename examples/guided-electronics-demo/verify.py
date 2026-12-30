"""Run from repo root: PYTHONPATH=backend python examples/guided-electronics-demo/verify.py.
Actual ERC, physical layout and local 3D reference meshes; not hardware or PCB certification.
"""
from pathlib import Path
import json
from io import BytesIO
import numpy as np
import trimesh
from forma.domain.models import Project
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
from forma.services.assembly import AssemblyService
from forma.services.cad import CadService
ROOT=Path(__file__).parent
load=lambda name:Project.model_validate_json((ROOT/f'{name}.json').read_text())
circuit=CircuitService();report={}
for name in ['base','inserted','good','bad','final']:
    p=load(name);r=circuit.analyze(p);report[name]={'instances':len(p.instances),'nets':len(p.nets),'endpoints':{n.name:len(n.endpoints) for n in p.nets},'erc':r,'errors':sum(w['severity']=='error' for w in r['warnings'])}
assert report['bad']['errors']>0 and report['final']['errors']==0
p=load('final');layout=LayoutService(circuit).plan(p);(ROOT/'layout.json').write_text(layout.model_dump_json(indent=2));assert not any(i.code=='OVERLAP' for i in layout.issues)
assembly=AssemblyService(circuit,CadService()).preview(p);assert not assembly['errors']
scene=trimesh.Scene();count=0
for m in assembly['meshes']:
    if not m.get('vertices') or not m.get('triangles'):continue
    mesh=trimesh.Trimesh(vertices=m['vertices'],faces=m['triangles'],process=False)
    color=m.get('color','#83b2d8').lstrip('#');rgba=[int(color[i:i+2],16) for i in (0,2,4)]+[255];mesh.visual.face_colors=rgba
    scene.add_geometry(mesh,node_name=f'part_{count}',geom_name=f'part_{count}');count+=1
assert count>0
# GLB standard metres, source meshes are in millimetres.
scene.apply_scale(.001);raw=scene.export(file_type='glb');(ROOT/'assembly-reference.glb').write_bytes(raw)
r=trimesh.load(BytesIO(raw),file_type='glb',force='scene');assert len(r.geometry)==count and np.allclose(r.bounds,scene.bounds,atol=1e-6)
report['reference_geometry']={'mesh_count':count,'bounds_mm':(r.bounds*1000).tolist(),'mm_per_unit':1000,'note':'Ingombri di riferimento e contatti del motore di assemblaggio, non un modello di produzione. Collegamenti concettuali.'}
report['layout_issues']=[i.model_dump(mode='json') for i in layout.issues];report['assembly_warnings']=assembly['warnings'];(ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print('5 scenari ERC, 1 corto intenzionale rilevato; GLB di riferimento reimportato:',count,'mesh')
