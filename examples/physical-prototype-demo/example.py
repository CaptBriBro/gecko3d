"""Synthetic continuity/geometry demonstration, not a working electrical circuit."""
from pathlib import Path
import json
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototyping import PrototypeService

ROOT=Path(__file__).parent

def component(id,w,l,coords):
    return Component(id=id,name=id,width=w,length=l,height=3,pins=[Pin(number=str(i+1),name=str(i+1),kind='passive',x=x,y=y) for i,(x,y) in enumerate(coords)])

def endpoint(i,n):return Endpoint(instance_id=i,pin=str(n))
def hole(b,r,c):return dict(board=b,row=r,column=c)
def mount(i,b,r,c,**kw):return dict(instance_id=i,anchor=hole(b,r,c),anchor_pin='1',lead_diameter=.6,**kw)
def wire(a,b):return dict(first=hole(*a),second=hole(*b),kind='jumper')

p=Project(name='Demo geometrica multi-basetta (sintetica)',components=[component('DIP4',5,7,[(-3.81,-2.54),(-3.81,0),(3.81,0),(3.81,-2.54)]),component('THT2-X',4,3,[(-1.27,0),(1.27,0)]),component('THT2-Y',3,4,[(0,-1.27),(0,1.27)])],instances=[Instance(id=i,label=i,component_id=c) for i,c in [('U1','DIP4'),('P1','THT2-X'),('S1','THT2-Y')]],nets=[Net(id=f'N{j}',name=f'Rete {j}',endpoints=[endpoint('U1',j),endpoint(other,k)]) for j,other,k in [(1,'P1',1),(2,'P1',2),(3,'S1',1),(4,'S1',2)]])
r=PrototypeRecipe(boards=[dict(id='BB1',kind='breadboard',rows=10,columns=10,split=5,x_positions=[0,2.54,5.08,7.62,10.16,17.78,20.32,22.86,25.4,27.94],thickness=8,hole_diameter=1),dict(id='MF1',kind='perfboard',rows=8,columns=12,origin=(40,0,0),hole_diameter=1),dict(id='ST1',kind='stripboard',rows=8,columns=9,origin=(100,0,0),rotation=90,hole_diameter=1)],mounts=[mount('U1','BB1',2,4),mount('P1','MF1',3,3),mount('S1','ST1',3,3,side='bottom')],wires=[wire(('BB1',2,3),('MF1',3,3)),wire(('BB1',3,3),('MF1',3,4)),wire(('BB1',3,6),('ST1',3,4)),wire(('BB1',2,6),('ST1',4,4))])
report=PrototypeService().check(p,r)
assert report['complete'] and report['geometry']['valid'] and report['placed_pins']==8
for name,obj in [('project',p.model_dump(mode='json')),('recipe',r.model_dump(mode='json')),('report',report)]:
    (ROOT/f'{name}.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
print('Basette:',report['boards'],'Pin:',report['placed_pins'],'Reti:',len(report['nets']),'Jumper:',len(report['wires']),'Geometria:',report['geometry']['valid'],'Continuità:',report['complete'])
