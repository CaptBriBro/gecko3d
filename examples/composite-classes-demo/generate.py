"""Run from repo root: PYTHONPATH=backend python examples/composite-classes-demo/generate.py"""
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
p=Project(name='Composite classes demo',cad_objects=[plate])
bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
Plate=cad.define_assembly([plate['id']],name='Plate')
Pair=cad.define_composite('Pair',[
    dict(id='left',template_id='Plate',expressions={'m1_width':'width'}),
    dict(id='right',template_id='Plate',expressions={'m1_width':'width'},location={'point':['pitch',0,0]})
],parameters={'width':10,'gap':4,'pitch':0},formulas={'pitch':'width + gap'})
Device=cad.define_composite('Device',[
    dict(id='pair',template_id='Pair',expressions={'width':'size'}),
    dict(id='cover',template_id='Plate',expressions={'m1_width':'2 * size'},location={'point':[0,0,8]})
],parameters={'size':10})
a=Device(name='A',location=(40,0,0));svc=CadService();results={}
for label in ('before','after'):
    if label=='after':a.update(size=15)
    p=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    i=next(i for i in p.cad_assembly_instances if i.name=='A');byid={o['id']:o for o in p.cad_objects};info=[]
    for index,oid in enumerate(i.members):
        m=svc.measure(p.cad_objects,oid)
        for fmt in ('step','stl'):(out/f'{label}-{index+1}.{fmt}').write_bytes(svc.export(p.cad_objects,[oid],fmt,p))
        s=cq.importers.importStep(str(out/f'{label}-{index+1}.step')).val();assert s.isValid() and abs(s.Volume()-m['volume_mm3'])<1e-5
        info.append(dict(body_id=oid,name=byid[oid]['name'],position=byid[oid]['position'],width_mm=byid[oid]['params']['width'],volume_mm3=m['volume_mm3'],step_volume_mm3=s.Volume()))
    results[label]=dict(instance_id=i.id,parts=info,total_volume_mm3=sum(x['volume_mm3'] for x in info))
assert [x['body_id'] for x in results['before']['parts']]==[x['body_id'] for x in results['after']['parts']]
assert [x['width_mm'] for x in results['after']['parts']]==[15,15,30]
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
