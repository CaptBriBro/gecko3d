"""Render/export actual local B-reps; bearing envelope excluded from print kit."""
from pathlib import Path
import json
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.cad.parametric import TimelineKernel
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings,IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from raster import render

folder=Path(__file__).parent
parts=folder/'parts';parts.mkdir(exist_ok=True)
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def label(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
def make(name,cmd,export=True):
    p=Project(name=name);r=MechanicalService().execute(p,cmd);p.cad_objects=r.objects
    sh=[solid(o,{}, {}) for o in r.objects]
    assert all(v.isValid() and len(v.Solids())==1 for v in sh)
    (folder/f'{name}.json').write_text(p.model_dump_json(indent=2))
    if export:
        for i,o in enumerate(r.objects):
            if o['id'] not in r.printable_ids:continue
            v=TimelineKernel.build(o['timeline']);v=v.translate(cq.Vector(0,0,-v.BoundingBox().zmin))
            for ext in ('stl','step'):cq.exporters.export(v,str(parts/f'{name}-{i+1:02d}-{o["mechanical_role"]}.{ext}'))
    return r.objects,sh

hub,hs=make('hub',DriveSettings(style='clamp_hub',width=28,thickness=10,bore=6,bore_shape='d',bore_flat_depth=1.5,bore_clearance=.15))
bearing,bs=make('bearing',DriveSettings(style='bearing_mount'))
image=Image.new('RGB',(1260,665),'#182731');d=ImageDraw.Draw(image)
label(d,(24,18),'Mozzo a morsetto e supporto cuscinetto',30,True);label(d,(24,59),'Geometrie B-rep reali • ferramenta e cuscinetto commerciali non inclusi',18,False,'#b4c9d6')
for i,(sh,cols,az,el,caption) in enumerate([(hs,['#5cae9a'],36,38,'Mozzo Ø28 · foro a D Ø6'),(hs,['#5cae9a'],105,20,'Vite trasversale Ø3,2'),([bs[0]],['#5cae9a'],35,45,'Sede Ø22,30 · battuta 3'),([bs[0],bs[1].translate(cq.Vector(0,0,9))],['#5cae9a','#b9c9d4'],35,36,'Cuscinetto 8 × 22 × 7')]):
    x=12+i*310;image.paste(render(sh,cols,az,el,300,470),(x,99));label(d,(x+4,580),caption,17,True)
label(d,(24,629),'Quote in mm. Serraggio elastico e ritenzione assiale non validati.',18,False,'#b4c9d6');image.save(folder/'mounting.png')
image=Image.new('RGB',(1200,490),'#182731');d=ImageDraw.Draw(image);label(d,(24,16),'Presa di comando integrata nel disco dell’iride',29,True);label(d,(24,56),'Perno Ø3 × 7 mm, solidale al disco attuatore — nessun motore incluso',17,False,'#b4c9d6')
report={}
for i,u in enumerate([0,.5,1]):
    rows,sh=make(f'iris-{i}',IrisSettings(layout='assembly',blade_profile='curved',drive_post_diameter=3,actuation=u),export=i==0)
    r=InterferenceService(budget=300).check(rows);report[str(u)]={'complete':r.complete,'issues':len(r.issues)}
    x=10+i*396;image.paste(render(sh,[o['color'] for o in rows],25,56,386,340),(x,88));label(d,(x+12,436),f'Corsa {u*100:.0f}% · interferenze {len(r.issues)}',19,True)
image.save(folder/'iris-post.png');(folder/'report.json').write_text(json.dumps(report,indent=2));print(report)
