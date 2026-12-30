"""Export and render the actual CAD solids of v2.7. Run with backend on PYTHONPATH."""
from pathlib import Path
import json,math
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.mechanical import GearSettings,DriveSettings
from forma.services.mechanical import MechanicalService
from raster import render
folder=Path(__file__).parent
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(draw,xy,s,size=22,strong=False,fill='#e8f1f5'):
    draw.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
report={}
def create(key,cmd):
    p=Project(name=key);res=MechanicalService().execute(p,cmd);p.cad_objects=res.objects
    sub=folder/key;sub.mkdir(exist_ok=True);(sub/'project.json').write_text(p.model_dump_json(indent=2))
    shapes=[solid(o,{}, {}) for o in res.objects]
    assert all(sh.isValid() and len(sh.Solids())==1 for sh in shapes)
    for i,sh in enumerate(shapes):
        for ext in ('stl','step'):cq.exporters.export(sh,str(sub/f'part-{i+1}.{ext}'))
    report[key]={'volumes_mm3':[sh.Volume() for sh in shapes],'intersection_mm3':sum(a.intersect(b).Volume() for i,a in enumerate(shapes) for b in shapes[i+1:]),'command':cmd.model_dump(mode='json')}
    return shapes
k=create('keyed',GearSettings(bore=6,bore_shape='keyed',bore_key_width=2,bore_key_depth=1))
s=create('spline',GearSettings(bore=6,bore_shape='spline',bore_key_width=1.2,bore_key_depth=1))
a=create('adapter',DriveSettings(style='shaft_adapter',width=16,bore=6,bore_shape='keyed',secondary_bore=5,secondary_shape='d',socket_depth=6,thickness=5,set_screw_diameter=2))
w,h=400,330;im=Image.new('RGB',(3*w+40,h+165),'#182731');d=ImageDraw.Draw(im)
text(d,(25,18),'Fori sagomati e adattatore per alberi',32,True);text(d,(26,61),'Geometrie B-rep effettive · cava 2 × 1 mm · sei cave da 1,2 × 1 mm',18,False,'#b4c9d6')
for i,(sh,lab) in enumerate([(k,'Cava per chiavetta'),(s,'Scanalature radiali'),(a,'Adattatore a due sedi cieche')]):
    x=20+i*w;im.paste(render(sh,['#72b7ae'],30,75 if i<2 else 25,w-10,h),(x,100));text(d,(x+7,435),lab,18,True)
im.save(folder/'shafts.png')
# Section to show blind sockets and web, actual boolean section only for visualization.
cut=a[0].cut(cq.Solid.makeBox(20,20,25,cq.Vector(-10,0,-1))).clean()
im=Image.new('RGB',(940,470),'#182731');d=ImageDraw.Draw(im);text(d,(25,18),'Adattatore: due sedi e setto centrale',30,True);text(d,(25,60),'Vista del corpo e sezione reale · fori radiali per grani, non filettati',18,False,'#b4c9d6')
for i,(sh,elev,lab) in enumerate([(a,30,'Corpo intero'),([cut],15,'Sezione longitudinale')]):
    x=20+i*450;im.paste(render(sh,['#72b7ae'],55,elev,440,320),(x,100));text(d,(x+12,425),lab,19,True)
im.save(folder/'adapter.png')
first=create('screw-0',DriveSettings(style='lead_screw',bore=6,width=16,stroke=9,travel=0,clearance=.25))
last=create('screw-7',DriveSettings(style='lead_screw',bore=6,width=16,stroke=9,travel=7,clearance=.25))
# Compare positions using identical extents from the same screw; section of the nut to expose the thread.
section=first[1].cut(cq.Solid.makeBox(20,20,30,cq.Vector(-10,-20,0))).clean()
w,h=400,400;im=Image.new('RGB',(3*w+40,h+165),'#182731');d=ImageDraw.Draw(im)
text(d,(25,18),'Vite e madrevite a passo singolo',32,True);text(d,(26,61),'Passo 3 mm/giro · profilo triangolare sperimentale · corsa utile 9 mm',18,False,'#b4c9d6')
for i,(sh,lab) in enumerate([(first,'Corsa 0 mm'),(last,'Corsa 7 mm'),([first[0],section],'Sezione della madrevite')]):
    x=20+i*w;im.paste(render(sh,['#d4aa70','#729fc4'],-60,18,w-10,h),(x,100));text(d,(x+7,h+105),lab,18,True)
im.save(folder/'screw.png');(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
