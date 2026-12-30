"""Run from the root with PYTHONPATH=backend python examples/prototyping-demo/example.py."""
from pathlib import Path
import json
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototyping import PrototypeService
from forma.services.erc import ERCService

def pin(n,name,kind='passive',voltage=None,x=0): return Pin(number=n,name=name,kind=kind,voltage=voltage,x=x)
def e(i,p):return Endpoint(instance_id=i,pin=p)
def h(b,r,c):return dict(board=b,row=r,column=c)
def place(i,p,b,r,c):return dict(endpoint=e(i,p),hole=h(b,r,c))
def wire(a,b,kind='jumper'):return dict(first=h(*a),second=h(*b),kind=kind)
def net(id,name,*ends):return Net(id=id,name=name,endpoints=[e(*p) for p in ends])

def make():
    p=Project(name='Demo 3 basette — LED',components=[
        Component(id='source',name='Alimentatore 3,3 V (modello nominale)',width=8,length=5,height=3,verified=False,pins=[pin('1','+','power_out',3.3),pin('2','−','ground',0,2.54)]),
        Component(id='res',name='Resistenza 330 Ω (esempio)',width=8,length=3,height=3,verified=False,pins=[pin('1','A'),pin('2','B',x=7.62)]),
        Component(id='led',name='LED (esempio)',width=5,length=5,height=7,verified=False,pins=[pin('1','A'),pin('2','K',x=2.54)])],
        instances=[Instance(id='PS',component_id='source',label='PS1'),Instance(id='R',component_id='res',label='R1'),Instance(id='D',component_id='led',label='D1')],
        nets=[net('vcc','VCC',('PS','1'),('R','1')),net('sig','LED_A',('R','2'),('D','1')),net('gnd','GND',('PS','2'),('D','2'))])
    recipe=PrototypeRecipe(boards=[dict(id='BB1',kind='breadboard',rows=6,columns=10,split=5),dict(id='MF1',kind='perfboard',rows=5,columns=8,origin=(35,0,0)),dict(id='BB2',kind='breadboard',rows=8,columns=6,split=3,origin=(65,0,0))],
        placements=[place('PS','1','BB1',0,0),place('PS','2','BB1',1,0),place('R','1','MF1',1,0),place('R','2','MF1',1,3),place('D','1','BB2',0,0),place('D','2','BB2',1,0)],
        wires=[wire(('BB1',0,1),('MF1',1,1)),wire(('MF1',1,1),('MF1',1,0),'solder_bridge'),wire(('MF1',1,3),('BB2',0,1)),wire(('BB1',1,1),('BB2',1,1))])
    return p,recipe

if __name__=='__main__':
    p,r=make();svc=PrototypeService();report=svc.check(p,r);assert report['complete']
    base=Path(__file__).parent
    (base/'project.json').write_text(p.model_dump_json(indent=2))
    (base/'recipe.json').write_text(r.model_dump_json(indent=2))
    (base/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
    (base/'erc.json').write_text(json.dumps(ERCService().check(p),indent=2,ensure_ascii=False))
    broken=r.model_copy(update={'wires':r.wires[1:]});assert not svc.check(p,broken)['complete']
    (base/'open-report.json').write_text(json.dumps(svc.check(p,broken),indent=2,ensure_ascii=False))
    print(f"{report['boards']} basette, {report['placed_pins']} pin, {len(report['nets'])} reti: continuità nominale OK")
