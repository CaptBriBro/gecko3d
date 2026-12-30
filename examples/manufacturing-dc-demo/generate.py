"""Reproducible review packages and linear DC example (not a tested physical circuit)."""
from pathlib import Path
import json
from forma.domain.models import Project,Component,Pin,Instance,Net,Endpoint
from forma.domain.production import ProductionRequest,DCRecipe
from forma.services.production import production_report,export_production,board_svg
from forma.services.dc_simulation import simulate_dc

ROOT=Path(__file__).parent

def write(name,value): (ROOT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')

def make_divider():
    p=Project(name='Partitore ideale 10 V',components=[Component(id=i,name=name,width=4,length=3,height=3,pins=[Pin(number='1',name='+'),Pin(number='2',name='−')]) for i,name in [('source','Sorgente ideale 10 V'),('resistor','Resistenza ideale 1 kΩ')]],instances=[Instance(id=i,label=i,component_id=c) for i,c in [('V1','source'),('R1','resistor'),('R2','resistor')]],nets=[Net(id=n,name=n,endpoints=[Endpoint(instance_id=i,pin=k) for i,k in ends]) for n,ends in [('VCC',[('V1','1'),('R1','1')]),('OUT',[('R1','2'),('R2','1')]),('GND',[('V1','2'),('R2','2')])]])
    dc=DCRecipe(ground_net_id='GND',elements=[dict(instance_id=i,kind=k,value=v,positive_pin='1',negative_pin='2') for i,k,v in [('V1','voltage',10),('R1','resistor',1000),('R2','resistor',1000)]])
    placements=[dict(endpoint=dict(instance_id=i,pin=k),hole=dict(board='ST1',row=r,column=c)) for i,k,r,c in [('V1','1',0,0),('R1','1',0,1),('R1','2',0,3),('R2','1',0,4),('V1','2',2,1),('R2','2',2,4)]]
    req=ProductionRequest(project=p,recipe=dict(boards=[dict(id='ST1',kind='stripboard',rows=5,columns=8,cuts=[[0,1]])],placements=placements,wires=[]))
    return p,dc,req

if __name__=='__main__':
    p,dc,req=make_divider();r=simulate_dc(p,dc);assert abs(next(n['voltage_v'] for n in r['nodes'] if n['net_id']=='OUT')-5)<1e-10
    write('dc-project.json',p.model_dump(mode='json'));write('dc-recipe.json',dc.model_dump(mode='json'));write('dc-report.json',r);(ROOT/'divider.op.cir').write_text(r['spice'])
    report=production_report(req);assert report['ready_for_review'];write('stripboard-request.json',req.model_dump(mode='json'));write('stripboard-report.json',report);(ROOT/'stripboard-review.zip').write_bytes(export_production(req))
    for side in ('top','bottom'):(ROOT/f'stripboard-{side}.svg').write_text(board_svg(report['boards'][0],report['wires'],side))
    base=ROOT.parent/'hybrid-spatial-demo';req=ProductionRequest(project=json.loads((base/'project.json').read_text()),recipe=json.loads((base/'recipe.json').read_text()),spatial=json.loads((base/'settings.json').read_text()))
    report=production_report(req);assert report['ready_for_review'];write('hybrid-request.json',req.model_dump(mode='json'));write('hybrid-report.json',report);(ROOT/'hybrid-review.zip').write_bytes(export_production(req))
    print('Hybrid',len(report['boards']),'boards',len(report['wires']),'wires',[(w['path_mm'],w['cut_estimate_mm']) for w in report['wires']]);print('DC',[(n['name'],n['voltage_v']) for n in r['nodes']], 'balance',r['power_balance_w']); print('Stripboard: 1 cut, 3 nets, no new wires')
