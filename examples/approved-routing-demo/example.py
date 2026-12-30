"""Synthetic multi-board routing, not a circuit to build or energize."""
from pathlib import Path
import json
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.prototyping import PrototypeRecipe, PrototypeRoutingOptions
from forma.services.prototype_routing import route_prototype, approve_prototype

ROOT=Path(__file__).parent
BASE=ROOT
p=Project.model_validate_json((BASE/'input-project.json').read_text())
r=PrototypeRecipe.model_validate_json((BASE/'input-recipe.json').read_text())
p.name='Demo sintetica — routing multi-basetta'
r.wires=r.wires[:1] # retain one manually declared wire
p.components.append(Component(id='test-terminal',name='Terminale sintetico',width=1,length=1,height=1,pins=[Pin(number='1',name='1',kind='passive')]))
for j,(b,r1,c1,r2,c2) in enumerate([('MF1',6,0,6,1),('MF1',7,0,7,5),('ST1',0,0,0,1),('ST1',0,4,0,5)],start=5):
    endpoints=[]
    for i,rr,cc in [('a',r1,c1),('b',r2,c2)]:
        name=f'T{j}{i}'
        p.instances.append(Instance(id=name,label=name,component_id='test-terminal'))
        e=Endpoint(instance_id=name,pin='1'); endpoints.append(e)
        from forma.domain.prototyping import PinPlacement
        r.placements.append(PinPlacement(endpoint=e,hole=dict(board=b,row=rr,column=cc)))
    p.nets.append(Net(id=f'N{j}',name=f'Rete {j}',endpoints=endpoints))
p=Project.model_validate(p.model_dump());r=PrototypeRecipe.model_validate(r.model_dump())
opts=PrototypeRoutingOptions(suggest_strip_cuts=True,allow_wired_strip_cuts=True)
# Preserve a pre-existing, redundant wire and an earlier cut on the stripboard.
from forma.domain.prototyping import PrototypeWire
r.boards[-1].cuts.append((1,2))
r.wires.append(PrototypeWire(first=dict(board="ST1",row=2,column=0),second=dict(board="ST1",row=2,column=1),kind="soldered_wire"))
result=route_prototype(p,r,opts)
assert result['status']=='complete' and result['after']['complete'] and result['after']['geometry']['valid']
assert len(result['cuts_added'])==1 and len(result['added'])==5
assert approve_prototype(p,r,opts,result['approval_token'],confirmed=True)==result
assert result['recipe']['wires'][:2]==[w.model_dump(mode='json') for w in r.wires]
assert [1,2] in result['recipe']['boards'][-1]['cuts']
assert result['recipe']['wires'][0]==r.wires[0].model_dump(mode='json')
for name,obj in [('project',p.model_dump(mode='json')),('before',r.model_dump(mode='json')),('after',result['recipe']),('options',opts.model_dump(mode='json')),('routing-report',result)]:
    (ROOT/f'{name}.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
print('Reti:',len(result['after']['nets']),'pin:',result['after']['placed_pins'],'fili nuovi:',len(result['added']),'tagli:',result['cuts_added'],'tipi:',[a['wire']['kind'] for a in result['added']])
