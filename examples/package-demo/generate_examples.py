import sys,json
from pathlib import Path
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint,Port
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.placement import PlacementSettings
from forma.services.layout import LayoutService
from forma.services.electronics import CircuitService
from forma.services.placement import PlacementService
from forma.services.enclosure import EnclosureService
from forma.services.assembly import AssemblyService
from forma.services.cad import CadService

def part(id,name,w,l,h,ports=None):
    pins=[Pin(number=str(k+1),name=n,kind='passive',x=0,y=(k-1)*2.54) for k,n in enumerate(['VCC','GND','SIG'])]
    fp=Footprint(name=id,filename=id+'.kicad_mod',width=w,length=l,origin=[0,0],pads=[FootprintPad(number=q.number,kind='thru_hole',shape='circle',x=q.x,y=q.y,width=1.6,length=1.6,drill=[.8],layers=['*.Cu']) for q in pins])
    return Component(id=id,name=name,width=w,length=l,height=h,pins=pins,ports=ports or [],footprint=fp,verified=True)
def make(mode):
    cs=[part('ic','Controllore',10,10,3),part('header','J1',5.08,10.16,7),part('sensor','Sensore',12,10,4),part('header2','J2',5.08,10.16,7),part('module','Modulo USB',18,22.52,5,[Port(name='USB',side='front',width=9,height=3.5,bottom=.6,confirmed=True)])]
    ins=[Instance(id=c.id,component_id=c.id,label=c.name,x=0,y=0,carrier='A' if c.id in ('ic','header') else 'B' if c.id in ('sensor','header2') else None,carrier_method='pcb' if c.id in ('ic','header') else 'perfboard',cable_pins=['1','2','3'] if 'header' in c.id else []) for c in cs]
    if mode=='common':
        for i in ins:i.carrier='A';i.carrier_method='pcb'
    elif mode=='modules':
        for i in ins:i.carrier=None
    return Project(name='Esempio sintetico '+mode,package_mode=True,components=cs,instances=ins,nets=[Net(id='n'+str(k),name=n,color=c,endpoints=[Endpoint(instance_id=i.id,pin=str(k)) for i in ins]) for k,(n,c) in enumerate([('VCC','#e78763'),('GND','#8ca1c6'),('SIG','#e9c66c')],1)])

if __name__=='__main__':
    for mode in ['common','mixed','modules']:
        p=make(mode);circuit=CircuitService();layout=LayoutService(circuit);svc=PlacementService(layout);r=svc.optimize(p,PlacementSettings());c=r.candidates[0]
        print(mode,c.name,c.metrics,[(i.code,i.message) for i in c.layout.issues]);
        if c.metrics.errors or c.metrics.unrouted or c.metrics.blocked_ports:continue
        out=AssemblyService(circuit,CadService(),layout).preview(c.project);case=EnclosureService(layout).generate(c.project);meshes=CadService().mesh(case['objects']);print('mesh',len(out['meshes']),len(meshes['meshes']),case['dimensions_mm']);
        folder=Path('examples/package-demo')/mode;folder.mkdir(parents=True,exist_ok=True);(folder/'project.json').write_text(c.project.model_dump_json(indent=2));(folder/'layout.json').write_text(c.layout.model_dump_json(indent=2));(folder/'metrics.json').write_text(c.metrics.model_dump_json(indent=2));(folder/'case.json').write_text(json.dumps(case,indent=2));
        (folder/'render-data.json').write_text(json.dumps({'project':c.project.model_dump(mode='json'),'assembly':out,'case':case,'case_mesh':meshes,'metrics':c.metrics.model_dump(mode='json')}))
        for name,obj in zip(['body','lid'],case['objects']): (folder/(name+'.stl')).write_bytes(CadService().export(case['objects'],[obj['id']],'stl'))
