"""Generate real CAD tessellation renders and STEP/STL for shaft-bore examples."""
from pathlib import Path
import json, math
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.mechanical import GearSettings,DriveSettings
from forma.services.mechanical import MechanicalService
from raster import render
folder=Path(__file__).parent
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
svc=MechanicalService();report={}
def create(key,cmd):
    p=Project(name=key);r=svc.execute(p,cmd);p.cad_objects=r.objects
    sub=folder/key;sub.mkdir(exist_ok=True);(sub/'project.json').write_text(p.model_dump_json(indent=2))
    shapes=[solid(o,{}, {}) for o in r.objects]
    assert all(s.isValid() and len(s.Solids())==1 for s in shapes)
    for i,sh in enumerate(shapes):
        for ext in ('stl','step'):cq.exporters.export(sh,str(sub/f'part-{i+1}.{ext}'))
    report[key]={'solids':len(shapes),'volumes_mm3':[s.Volume() for s in shapes], 'command':cmd.model_dump(mode='json')}
    return shapes
cases=[('round','Circolare · Ø 6 mm',1),('d','D · Ø 6 / spianatura 1,5 mm',1.5),('half','Semicerchio · Ø 6 / spianatura 3 mm',3),('double_d','Doppia D · Ø 6 / spianature 1 mm',1),('square','Quadrato · 6 mm tra facce',1),('hex','Esagonale · 6 mm tra facce',1)]
w,h=400,320
im=Image.new('RGB',(3*w+40,2*(h+54)+110),'#182731');d=ImageDraw.Draw(im)
text(d,(25,18),'Fori albero parametrici',32,True);text(d,(26,61),'Ruote Z24, modulo 1 mm, spessore 5 mm · geometrie reali, nessun gioco aggiunto',18,False,'#b4c9d6')
for i,(k,label,flat) in enumerate(cases):
    shapes=create(k,GearSettings(teeth=24,bore=6,bore_shape='d' if k=='half' else k,bore_flat_depth=flat))
    x=20+(i%3)*w;y=100+(i//3)*(h+54)
    im.paste(render(shapes,['#72b7ae'],30,78,w-10,h),(x,y));text(d,(x+7,y+h+4),label,17,True)
im.save(folder/'shafts.png')
w,h=500,310
im=Image.new('RGB',(2*w+40,h+165),'#182731');d=ImageDraw.Draw(im)
text(d,(25,18),'Pignone e cremagliera',32,True);text(d,(26,61),'Posizioni calcolate: rotazione del pignone e traslazione coordinata della cremagliera',18,False,'#b4c9d6')
for i,a in enumerate((0,30)):
    sh=create(f'rack-{a}',DriveSettings(drive_angle=a,bore_shape='d',bore=5,bore_flat_depth=1))
    x=20+i*w;y=105;im.paste(render(sh,['#729fc4','#5cae9a'], -70,62,w-10,h),(x,y));text(d,(x+8,y+h+3),f'{a}° · corsa {math.radians(a)*10:.2f} mm',21,True)
im.save(folder/'rack.png');(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
