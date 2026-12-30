"""Run from repo root: PYTHONPATH=backend python examples/parameter-links-demo/generate.py"""
from pathlib import Path
import json
from copy import deepcopy
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project
from forma.services.cad import CadService

out=Path(__file__).resolve().parent
plate=create('box',{'width':10,'depth':8,'height':3},(0,0,1.5),'Plate')
project=Project(name='Parameter links demo',cad_objects=[plate])
bridge=Bridge(deepcopy(project.cad_objects),'',project.model_dump(mode='json'));scope=bridge.install()
cad=scope['cad']
Plate=cad.define_assembly([plate['id']],name='Plate')
a=Plate(name='A',location=(40,0,0));b=Plate(name='B',location=(80,0,0));c=Plate(name='C',location=(120,0,0))
b.link_parameter('m1_width',a,'m1_width',scale=2,offset=1)
c.link_parameter('m1_width',b,'m1_width',scale=.5)
svc=CadService();results={}
for label in ('before','after'):
    if label=='after':a.update(m1_width=15)
    project=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(project.model_dump_json(indent=2))
    info={}
    for i in sorted(project.cad_assembly_instances,key=lambda i:i.name):
        oid=i.members[0];m=svc.measure(project.cad_objects,oid)
        for fmt in ('step','stl'):(out/f'{label}-{i.name}.{fmt}').write_bytes(svc.export(project.cad_objects,[oid],fmt,project))
        s=cq.importers.importStep(str(out/f'{label}-{i.name}.step')).val();assert s.isValid() and abs(s.Volume()-m['volume_mm3'])<1e-5
        info[i.name]=dict(instance_id=i.id,body_id=oid,width_mm=i.values['m1_width'],volume_mm3=m['volume_mm3'],step_volume_mm3=s.Volume(),step_valid=True)
    results[label]=info
assert [results['after'][k]['width_mm'] for k in ('A','B','C')]==[15,31,15.5]
for k in ('A','B','C'):assert results['before'][k]['body_id']==results['after'][k]['body_id']
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
