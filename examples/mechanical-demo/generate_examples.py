"""Generate synthetic two-carrier assembly and mechanical samples (actual B-reps)."""
import json
from pathlib import Path
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.placement import PlacementSettings
from forma.domain.mechanical import GearSettings,MotorMountSettings,IrisSettings,SplitSettings,JointCommand
from forma.domain.joints import JointSettings
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
from forma.services.placement import PlacementService
from forma.services.enclosure import EnclosureService
from forma.services.assembly import AssemblyService
from forma.services.cad import CadService
from forma.services.mechanical import MechanicalService
from forma.cad.model import create
ROOT=Path(__file__).parent

def stacked():
    cs=[]
    for name,w,l,x in [('A',32,25,-14.5),('B',12,10,4.5)]:
        fp=Footprint(name=name,filename=name+'.kicad_mod',width=w,length=l,origin=[0,0],pads=[FootprintPad(number='1',kind='thru_hole',shape='circle',x=x,y=0,width=1.6,length=1.6,drill=[.8],layers=['*.Cu'])])
        cs.append(Component(id=name,name='Scheda '+name,width=w,length=l,height=3,pins=[Pin(number='1',name='SIG',kind='passive',x=x,y=0)],footprint=fp,verified=True))
    p=Project(name='Demo 2 carrier su livelli Z',package_mode=True,components=cs,instances=[Instance(id=c.id,label=c.name,component_id=c.id,carrier=c.id,cable_pins=['1']) for c in cs],nets=[Net(name='SIG',color='#d9b56c',endpoints=[Endpoint(instance_id=c.id,pin='1') for c in cs])]);p.enclosure.retention=True;p.enclosure.clearance=.8
    layout=LayoutService(CircuitService());svc=PlacementService(layout);r=svc.optimize(p,PlacementSettings(allow_stack=True,vertical_gap=8,max_width=50,max_length=40,max_height=50));c=r.candidates[0]
    assert c.metrics.levels==2 and c.metrics.fits and c.metrics.errors==c.metrics.unrouted==0
    case=EnclosureService(layout).generate(c.project);assembly=AssemblyService(CircuitService(),CadService(),layout).preview(c.project);meshes=CadService().mesh(case['objects']);assert not meshes['errors'] and not assembly['errors']
    result={'project':c.project.model_dump(mode='json'),'case':case,'assembly':assembly,'case_mesh':meshes,'metrics':c.metrics.model_dump(mode='json'),'alternatives':[{'name':a.name,'metrics':a.metrics.model_dump(mode='json')} for a in r.candidates]}
    target=ROOT/'stacked';target.mkdir(exist_ok=True);(target/'project.json').write_text(c.project.model_dump_json(indent=2));(target/'metrics.json').write_text(json.dumps(result['metrics'],indent=2));(target/'case.json').write_text(json.dumps(case,indent=2));
    for name,obj in zip(['body','lid'],case['objects']):(target/(name+'.stl')).write_bytes(CadService().export(case['objects'],[obj['id']],'stl'))
    return result

def mechanics():
    svc=MechanicalService();cad=CadService();out={};original=create('box',dict(width=280,depth=65,height=24),(0,0,12),'Corpo 280 mm')
    def body(x,name):
        o=create('parametric',{},(x,0,0),name);o['timeline']={'profile':{'kind':'rectangle','width':30,'length':20},'height':8,'features':[]};return o
    a,b=body(0,'Base'),body(40,'Coperchio')
    for name,p,command in [('split',Project(cad_objects=[original]),SplitSettings(object_id=original['id'])),('gears',Project(),GearSettings(style='pair')),('rack',Project(),GearSettings(style='rack')),('motor',Project(),MotorMountSettings()),('iris',Project(),IrisSettings()),('joints',Project(cad_objects=[a,b]),JointCommand(settings=JointSettings(lower_id=a['id'],upper_id=b['id'],automatic=True,count=2)))]:
        r=svc.execute(p,command);target=ROOT/name;target.mkdir(exist_ok=True);project=p.model_copy(update={'cad_objects':r.objects});(target/'project.json').write_text(project.model_dump_json(indent=2));(target/'report.json').write_text(json.dumps({'printable_ids':r.printable_ids,'warnings':r.warnings},indent=2,ensure_ascii=False))
        for i,id in enumerate(r.printable_ids):(target/f'part-{i+1:02}.stl').write_bytes(cad.export(r.objects,[id],'stl'))
        m=cad.mesh(r.objects);assert not m['errors'];out[name]={'result':r.model_dump(mode='json'),'mesh':m}
    return out

if __name__=='__main__':
    result=stacked();mech=mechanics();Path('/tmp/forma14_examples.json').write_text(json.dumps({'stacked':result,'mechanical':mech}));print(result['metrics']);print({k:len(v['result']['printable_ids']) for k,v in mech.items()})
