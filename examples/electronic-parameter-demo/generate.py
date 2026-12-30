"""Synthetic confirmed dimensions. Run at repo root with PYTHONPATH=backend python examples/electronic-parameter-demo/generate.py."""
from pathlib import Path
import json
from copy import deepcopy
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project, Component, Instance
from forma.services.cad import CadService

out=Path(__file__).resolve().parent
plate=create('box',{'width':10,'depth':8,'height':3},(0,0,1.5),'Plate')
p=Project(name='CAD/ECAD bridge demo',cad_objects=[plate],components=[
    Component(id='demo-pcb',name='PCB demo',width=20,length=30,height=5,verified=True),
    Component(id='demo-battery',name='Battery demo',width=10,length=15,height=6,verified=True)],instances=[
    Instance(id='board',component_id='demo-pcb',label='PCB',x=-40),
    Instance(id='cell',component_id='demo-battery',label='Battery',x=-70)])
bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
Plate=cad.define_assembly([plate['id']],name='Plate')
a=Plate(name='Allowance',location=(40,0,0),m1_width=4)
b=Plate(name='Support',location=(100,0,0))
c=Plate(name='Dependent',location=(160,0,0))
b.link_formula('m1_width','pcb + battery + gap',{'pcb':dict(electronic_instance='board',dimension='width'),'battery':dict(electronic_instance='cell',dimension='width'),'gap':(a,'m1_width')})
c.link_parameter('m1_width',b,'m1_width',scale=.5)
svc=CadService();results={}
for label in ('before','after'):
    if label=='after':
        p.components[0].width=30;p.components[1].width=12
        (out/'stale.json').write_text(p.model_dump_json(indent=2))
        bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
        assert all(x['stale'] for x in cad.electronic_parameter_status())
        try:svc.export(p.cad_objects,[p.cad_assembly_instances[0].members[0]],'step',p)
        except ValueError as exc:assert 'OBSOLETE' in str(exc)
        else:raise AssertionError('stale export accepted')
        assert not any(x['stale'] for x in cad.refresh_electronic_parameters())
    p=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    info={};byid={o['id']:o for o in p.cad_objects}
    for i in p.cad_assembly_instances:
        oid=i.members[0];m=svc.measure(p.cad_objects,oid)
        for fmt in ('step','stl'):(out/f'{label}-{i.name}.{fmt}').write_bytes(svc.export(p.cad_objects,[oid],fmt,p))
        s=cq.importers.importStep(str(out/f'{label}-{i.name}.step')).val();assert s.isValid() and abs(s.Volume()-m['volume_mm3'])<1e-5
        info[i.name]=dict(instance_id=i.id,body_id=oid,width_mm=byid[oid]['params']['width'],volume_mm3=m['volume_mm3'],step_volume_mm3=s.Volume())
    results[label]=info
assert [results[k]['Support']['width_mm'] for k in ('before','after')]==[34,46]
assert [results[k]['Dependent']['width_mm'] for k in ('before','after')]==[17,23]
assert all(results['before'][n]['body_id']==results['after'][n]['body_id'] for n in ('Allowance','Support','Dependent'))
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
