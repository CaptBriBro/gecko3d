"""Run from backend: PYTHONPATH=. python ../examples/sketch-constraint-demo/generate.py"""
from pathlib import Path
import json
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.services.cad import CadService

ROOT=Path(__file__).resolve().parent
points=[(0,0),(9,.3),(10,4),(-.2,5)]
constraints=[dict(kind='fix',a=0,point=(0,0)),dict(kind='horizontal',a=0),dict(kind='vertical',a=1),dict(kind='horizontal',a=2),dict(kind='vertical',a=3),dict(kind='length',a=0,value=10),dict(kind='length',a=1,value=5)]

def generate():
    bridge=Bridge([], '');cad=bridge.install()['cad'];service=CadService()
    body=cad.parametric(dict(kind='polygon',points=points,constraints=constraints),height=2)
    cad.advanced_cad(body,dict(kind='oriented_extrude_cut',section=dict(profile=dict(kind='circle',radius=.5)),height=2),face=dict(point=(5,2.5,2),normal=(0,0,1),x_dir=(1,0,0)))
    results={}
    for name in ('before','after'):
        if name=='after':cad.update_sketch(body,[dict(c,value=20) if c['kind']=='length' and c['a']==0 else c for c in constraints])
        objects=bridge.export()['objects'];p=Project(name=name,cad_objects=objects)
        (ROOT/f'{name}.json').write_text(p.model_dump_json(indent=2))
        for fmt in ('step','stl'):(ROOT/f'{name}.{fmt}').write_bytes(service.export(objects,[body.id],fmt))
        results[name]=service.measure(objects,body.id)
        results[name]['face_reference']=objects[0]['timeline']['features'][0]['face_reference']
        results[name]['face_angles']=service.measure_faces(objects,body.id)
    (ROOT/'results.json').write_text(json.dumps(results,indent=2))
if __name__=='__main__':generate()
