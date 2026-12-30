"""Run from backend with PYTHONPATH=. and the project's installed dependencies.
Generates JSON projects, actual B-rep STEP/STL and a numerical report.
"""
from pathlib import Path
import json
from forma.cad.model import create
from forma.domain.parametric import BodyTimeline
from forma.domain.models import Project
from forma.services.cad import CadService

ROOT=Path(__file__).resolve().parent

def section(origin=(0,0,0),normal=(0,0,1),x_dir=(1,0,0),profile=None):
    return dict(plane=dict(origin=origin,normal=normal,x_dir=x_dir),profile=profile or dict(kind='circle',radius=1))

cases={
    'oriented':dict(kind='oriented_extrude_cut',section=section((15,0,2),(-1,0,0),(0,1,0)),height=30),
    'revolve':dict(kind='revolve_add',section=section((0,0,0),(0,-1,0),(1,0,0),dict(kind='rectangle',x=4,y=4,width=2,length=4)),axis_start=(0,0,0),axis_end=(0,0,1),angle=360),
    'loft':dict(kind='loft_cut',sections=[section(),section((0,0,4),profile=dict(kind='circle',radius=2))],ruled=True),
    'sweep':dict(kind='sweep_cut',section=section(),path=[(0,0,0),(0,0,2),(15,0,2)]),
    'linear':dict(kind='pattern_cut',section=section((-8,0,0)),height=4,vector=(8,0,0),count=3),
    'circular':dict(kind='pattern_cut',section=section((5,0,0)),height=4,mode='circular',vector=(0,0,1),count=4,angle_step=90),
    'mirror':dict(kind='pattern_cut',section=section((5,0,0)),height=4,mode='mirror',vector=(1,0,0)),
    'shell':dict(kind='shell',thickness=1),
}

def generate():
    results={};service=CadService();objects=[]
    for i,(name,feature) in enumerate(cases.items()):
        feature={**feature,'id':f'demo-{name}-feature'}
        o=create('parametric',name=name);o['id']=f'demo-{name}'
        o['timeline']=BodyTimeline.model_validate(dict(profile=dict(kind='rectangle',width=30,length=20),height=4,features=[feature])).model_dump(mode='json')
        project=Project(name=name,cad_objects=[o]);(ROOT/f'{name}.json').write_text(project.model_dump_json(indent=2))
        for fmt in ('step','stl'):(ROOT/f'{name}.{fmt}').write_bytes(service.export([o],[o['id']],fmt))
        results[name]=service.measure([o],o['id'])
        objects.append({**o,'position':[(i%4)*40,-(i//4)*30,0]})
    (ROOT/'project.json').write_text(Project(name='Advanced CAD examples',cad_objects=objects).model_dump_json(indent=2))
    (ROOT/'results.json').write_text(json.dumps(results,indent=2))

if __name__=='__main__':generate()
