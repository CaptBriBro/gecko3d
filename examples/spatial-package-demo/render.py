"""Rebuild the images from the actual service meshes and export only mechanical parts."""
import sys,json
from pathlib import Path
from copy import deepcopy
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.domain.models import Project,Component,Instance,Port,Pin,Net,Endpoint
from forma.domain.mechanical import DriveSettings
from forma.services.mechanical import MechanicalService
from forma.services.assembly import AssemblyService
from forma.services.spatial_package import SpatialPackageService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.model import create
from forma.cad.geometry import solid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render

class MeshShape:
    def __init__(self,m):self.m=m
    def tessellate(self,*_):return [cq.Vector(*v) for v in self.m['vertices']],self.m['triangles']

def component(id,name,w,l,h,port=False):
    return Component(id=id,name=name,width=w,length=l,height=h,pcb_thickness=1.6,pins=[Pin(number='1',name='SIG',kind='passive')],ports=[Port(name='Connettore',side='front',width=6,height=3,bottom=1,confirmed=False)] if port else [])

def fixture():
    cs=[component('controller','Controller dimostrativo',18,18,5),component('header','Modulo I/O',8,12,4),component('sensor','Scheda sensore',26,34,5,True),component('battery','Ingombro batteria',26,22,7)]
    ins=[Instance(id='ctrl',component_id='controller',label='Controller',carrier='Main',x=-23,y=-15,cable_pins=['1']),Instance(id='io',component_id='header',label='I/O',carrier='Main',x=-7,y=-15,cable_pins=['1']),Instance(id='sensor',component_id='sensor',label='Sensore',x=25,y=-12),Instance(id='battery',component_id='battery',label='Batteria',x=25,y=19)]
    nets=[Net(id='internal',name='Bus locale',endpoints=[Endpoint(instance_id='ctrl',pin='1'),Endpoint(instance_id='io',pin='1')]),Net(id='external',name='Collegamento da definire',endpoints=[Endpoint(instance_id='sensor',pin='1'),Endpoint(instance_id='battery',pin='1')])]
    p=Project(name='Studio spaziale dimostrativo',package_mode=True,components=cs,instances=ins,nets=nets)
    base=create('box',{'width':100,'depth':75,'height':1.6},(0,0,.8),'Piastra telaio');base['id']='frame';base['color']='#8396a9'
    motor=MechanicalService().execute(p,DriveSettings(style='motor_kit',width=24,length=24,hole_spacing_x=18,hole_spacing_y=18,center_opening=10,motor_depth=15,bore=4,thickness=3)).objects
    for o in motor:
        o['position']=[a+b for a,b in zip(o['position'],(-24,22,17))]
        o['assembly_pose']={'position':list(o['position']),'rotation':list(o['rotation'])}
    return Project.model_validate({**p.model_dump(),'cad_objects':[base,*motor]})


def main():
    p=fixture();pose=dict(pivot=(25,-12,2.8),rotation=(90,0,0),translation=(0,0,20))
    vertical=SpatialPackageService.set_pose(p,'module:sensor',pose)
    # Manually modeled sample brackets, not automatically inferred from unspecified mounting holes.
    rails=[]
    for i,x in enumerate((16,34)):
        o=create('box',{'width':4,'depth':5,'height':4.2},(x,-14.5,3.7),'Appoggio manuale '+str(i+1));o['id']=f'rail-{i}';o['color']='#dbad68';rails.append(o)
    vertical=Project.model_validate({**vertical.model_dump(),'cad_objects':[*vertical.cad_objects,*rails]})
    # Deliberately move battery into the vertical module envelope as a positive collision control.
    blocked=SpatialPackageService.set_pose(vertical,'module:battery',dict(translation=(0,-34,5)))
    svc=SpatialPackageService(AssemblyService(CircuitService(),CadService()));reports={}
    variants=[('planar',p),('vertical',vertical),('blocked',blocked)]
    for name,q in variants:
        r=svc.preview(q);assert not r['errors'];assert r['spatial']['complete'];reports[name]={k:r[k] for k in ('spatial','collisions','warnings')};(HERE/f'{name}-project.json').write_text(q.model_dump_json(indent=2))
        print(name,r['spatial']['bounds'],[(x['first'],x['second'],x['volume_mm3']) for x in r['collisions']]);
        if name=='vertical':assert not r['collisions']
        if name=='blocked':assert r['collisions']
        meshes=[m for m in r['meshes'] if 'vertices' in m];colors=[m['color'] for m in meshes]
        if name=='blocked':
            colliding={x['first'] for x in r['collisions']}|{x['second'] for x in r['collisions']}
            colors=['#e77870' if m['id'] in colliding or 'cad:'+m['id'] in colliding else m['color'] for m in meshes]
        img=render([MeshShape(m) for m in meshes],colors,azim=-56,elev=37,width=760,height=540);img.save(HERE/f'{name}.png')
    (HERE/'report.json').write_text(json.dumps(reports,indent=2,ensure_ascii=False))
    byid={o['id']:o for o in vertical.cad_objects};cache={}
    for i,o in enumerate(vertical.cad_objects):
        if o.get('manufacturing_reference'):continue
        shape=solid(o,byid,cache);assert shape.isValid()
        for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f'part-{i+1}.{fmt}'))
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    sheet=Image.new('RGB',(1520,682),'#182731');d=ImageDraw.Draw(sheet);d.text((24,16),'FORMA MAKER STUDIO  /  2.12',font=ImageFont.truetype(bold,30),fill='#b9e3da');d.text((24,55),'Electronic & Mechanical Package 3D  •  mesh effettive del servizio',font=ImageFont.truetype(font,19),fill='#b4c6cf')
    for i,(name,title,sub) in enumerate([('planar','A  /  Disposizione planare','Scheda sensore orizzontale, carrier e batteria'),('vertical','B  /  Scheda verticale a 90°','Stesso carrier, motore e due appoggi CAD manuali')]):
        x=i*760;sheet.paste(Image.open(HERE/f'{name}.png'),(x,90));d.text((x+24,620),title,font=ImageFont.truetype(bold,22),fill='#e8f0f3');d.text((x+24,650),sub,font=ImageFont.truetype(font,16),fill='#b4c6cf')
    sheet.save(HERE/'package.png')
    sheet2=Image.new('RGB',(760,650),'#182731');d=ImageDraw.Draw(sheet2);d.text((20,16),'Controllo positivo delle interferenze',font=ImageFont.truetype(bold,25),fill='#f0c4bd');sheet2.paste(Image.open(HERE/'blocked.png'),(0,50));d.text((20,600),'La batteria spostata occupa l’ingombro della scheda verticale.',font=ImageFont.truetype(font,16),fill='#e8f0f3');sheet2.save(HERE/'collision.png')

if __name__=='__main__':main()
