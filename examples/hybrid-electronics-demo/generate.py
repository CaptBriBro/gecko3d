from pathlib import Path
import json
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.hybrid import HybridRecipe,HybridWire,CarrierTerminal
from forma.domain.prototyping import PrototypeRoutingOptions
from forma.services.hybrid import compile_hybrid,check_hybrid,route_hybrid,approve_hybrid


def ep(i,p='1'):return dict(instance_id=i,pin=p)
def term(i,mode='internal',p='1'):return dict(endpoint=ep(i,p),mode=mode)
def hole(b,r,c):return dict(board=b,row=r,column=c)
def placement(i,b,r,c):return dict(endpoint=ep(i),hole=hole(b,r,c))
def wire(a,b,kind):
    return HybridWire(first=hole(*a),second=hole(*b),kind=kind,first_terminal=ep(('s','t')[a[2]]) if a[0]=='PCB' else None,second_terminal=ep(('s','t')[b[2]]) if b[0]=='PCB' else None)
def comp(i,kind=None):
    fp=Footprint(name=i,filename=i+'.kicad_mod',width=2,length=2,origin=[0,0],pads=[FootprintPad(number='1',kind=kind,shape='circle',x=0,y=0,width=1.6,length=1.6,drill=[.8] if kind=='thru_hole' else [],layers=['*.Cu'] if kind=='thru_hole' else ['F.Cu'])]) if kind else None
    return Component(id=i,name=i,width=2,length=2,height=2,verified=True,pins=[Pin(number='1',name='1',kind='passive')],footprint=fp)

def make():
    # Synthetic components, not an electrical circuit.
    p=Project(components=[comp('SMD','smd'),comp('THT','thru_hole'),comp('external'),comp('module')],instances=[Instance(id=i,label=i,component_id=c,x=x) for i,c,x in [('s','SMD',0),('t','THT',10),('a','external',0),('b','external',0),('m','module',0),('c','external',0)]],nets=[Net(id='n1',name='SIG',endpoints=[Endpoint(**ep(i)) for i in ('s','t','a')]),Net(id='n2',name='GND',endpoints=[Endpoint(**ep(i)) for i in ('b','m','c')])])
    r=HybridRecipe(boards=[dict(id='BB',kind='breadboard',rows=4,columns=10,split=5,origin=(30,0,0)),dict(id='MF',kind='perfboard',rows=3,columns=4,origin=(80,0,0))],carriers=[dict(id='PCB',kind='pcb',instances=['s','t'],terminals=[term('s'),term('t','solder')]),dict(id='MOD',kind='module',instances=['m'],terminals=[term('m','plug')],origin=(57,0,0))],placements=[placement('a','BB',0,0),placement('b','BB',2,0),placement('c','MF',0,0)])
    return p,r

if __name__=='__main__':
    p,r=make();o=PrototypeRoutingOptions();q=route_hybrid(p,r,o)
    assert q['status']=='complete' and q['after']['geometry']['valid']
    approved=approve_hybrid(p,r,o,q['approval_token'],confirmed=True)
    assert approved==q
    root=Path(__file__).parent
    for n,obj in [('project',p.model_dump(mode='json')),('before',r.model_dump(mode='json')),('proposal',q),('after',approved['recipe'])]:
        (root/f'{n}.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
    print('Supporti:',q['after']['boards'],'Pin:',q['after']['placed_pins'],'Reti:',len(q['after']['nets']),'Nuovi fili:',len(q['added']),'Piste PCB:',len(q['carriers'][0]['layout']['connections']),'Stato:',q['status'])
