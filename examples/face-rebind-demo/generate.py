"""From repo root: PYTHONPATH=backend python examples/face-rebind-demo/generate.py"""
from copy import deepcopy
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.mechanical import FaceRebindSettings
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService

out=Path(__file__).resolve().parent
bridge=Bridge([], '');cad=bridge.install()['cad']
body=cad.parametric(dict(kind='rectangle',width=20,length=10),height=2,
    features=[dict(kind='box_add',x=-5,y=0,z=2,width=4,length=4,height=2)])
cad.advanced_cad(body,dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2),face=dict(point=(-5,0,4),normal=(0,0,1)))
original=deepcopy(bridge.export()['objects'][0]); draft=deepcopy(original)
draft['timeline']['features'][0]['enabled']=False
fid=draft['timeline']['features'][1]['id'];oid=draft['id']
p=Project(name='Face rebind demo',cad_objects=[draft]);before=p.model_dump(mode='json')
service=MechanicalService();metrics=CadService();results={'body_id':oid,'feature_id':fid,'old_pick_mm':[-5,0,4],'new_pick_mm':[3,0,2]}
(out/'broken.json').write_text(p.model_dump_json(indent=2))
try:metrics.measure(p.cad_objects,oid)
except ValueError as exc:results['broken_error']=str(exc)
else:raise AssertionError('Expected invalid old reference')
(out/'prefix-mesh.json').write_text(json.dumps(service.rebind_preview(p,oid,fid)))
r=service.execute(p,FaceRebindSettings(object_id=oid,feature_id=fid,face=dict(point=(3,0,2),normal=(0,0,1))))
assert p.model_dump(mode='json')==before
for label,obj in [('original',original),('repaired',r.objects[0])]:
    project=Project(name='Face rebind demo',cad_objects=[obj]);m=metrics.measure(project.cad_objects,oid)
    (out/f'{label}.json').write_text(project.model_dump_json(indent=2))
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(metrics.export(project.cad_objects,[oid],fmt,project))
    shape=cq.importers.importStep(str(out/f'{label}.step')).val()
    assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
    assert obj['timeline']['features'][1]['id']==fid
    results[label]={'volume_mm3':m['volume_mm3'],'step_volume_mm3':shape.Volume(),'step_valid':True,'bounds_mm':m['bounds_mm']}
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
