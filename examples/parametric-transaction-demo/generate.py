"""Two simultaneous updates avoid an invalid intermediate dependent width."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
plate=create('box',{'width':10,'depth':8,'height':3},(0,0,1.5),'Plate');p=Project(name='Transaction demo',cad_objects=[plate]);bridge=Bridge(p.cad_objects,'',p.model_dump(mode='json'));cad=bridge.install()['cad']
Plate=cad.define_assembly([plate['id']],name='Plate');a=Plate(name='A',location=(40,0,0));b=Plate(name='B',location=(80,0,0));c=Plate(name='C',location=(120,0,0))
c.link_formula('m1_width','a-b+2',{'a':(a,'m1_width'),'b':(b,'m1_width')});before=bridge.export()['project']
try:b.update(m1_width=20)
except ValueError:pass
else:raise AssertionError('Invalid intermediate accepted')
assert bridge.export()['project']==before
updates=[dict(instance='A',values={'m1_width':25}),dict(instance='B',values={'m1_width':20})]
preview=cad.parametric_transaction(updates);assert bridge.export()['project']==before
applied=cad.parametric_transaction(updates,apply=True,expected_base=preview['base_hash']);assert applied['applied'] and c.parameters['m1_width']==7
svc=CadService();results={}
for label,data in [('before',before),('after',bridge.export()['project'])]:
    p=Project.model_validate(data);(out/f'{label}.json').write_text(p.model_dump_json(indent=2));info={}
    for i in p.cad_assembly_instances:
        oid=i.members[0];m=svc.measure(p.cad_objects,oid)
        for fmt in ('step','stl'):(out/f'{label}-{i.name}.{fmt}').write_bytes(svc.export(p.cad_objects,[oid],fmt,p))
        shape=cq.importers.importStep(str(out/f'{label}-{i.name}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
        info[i.name]=dict(width_mm=i.values['m1_width'],volume_mm3=m['volume_mm3'],body_id=oid)
    results[label]=info
assert all(results['before'][n]['body_id']==results['after'][n]['body_id'] for n in ('A','B','C'))
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
