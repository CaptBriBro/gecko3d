"""Generate and render actual OpenCascade bodies; references not exported."""
from pathlib import Path
import json, math
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.cad.parametric import TimelineKernel
from forma.cad.iris_drive import IrisDriveKernel
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings,IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from raster import render
folder=Path(__file__).parent; parts=folder/'parts';parts.mkdir(exist_ok=True)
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
    return r.objects,sh,r
report={};image=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(image);label(d,(24,16),'Iride azionata con servo, manovella e biella',30,True);label(d,(24,58),'Geometrie B-rep reali • servo nominale, piastra indipendente con guide laterali',19,False,'#b4c9d6')
frames=[]
for i,u in enumerate([0,.25,.5,.75,1]):
    s=IrisSettings(blade_profile='curved',layout='assembly',drive_post_diameter=3,drive_post_height=12,servo_linkage=True,servo_shaft_shape='d',actuation=u)
    rows,sh,res=make(f'iris-{i}',s,export=i==0);check=InterferenceService(budget=400).check(rows);post=next(f for o in rows if o['mechanical_role']=='driver' for f in o['timeline']['features'] if f.get('label')=='Presa esterna attuatore');sol=IrisDriveKernel.solve(s,post,u)
    report[str(u)]={'complete':check.complete,'issues':len(check.issues),'tested_pairs':check.tested_pairs,'servo_angle_deg':sol['angle_deg'],'link_mm':sol['length'],'area_mm2':res.iris_curve[round(20*u)].area_mm2}
    img=render(sh,[o['color'] for o in rows],25,55,450,460)
    if i%2==0:
        x=10+(i//2)*465;image.paste(img,(x,94));label(d,(x+8,555),f'Corsa {u*100:.0f}% · servo {sol["angle_deg"]:.1f}°',19,True)
    fr=Image.new('RGB',(700,560),'#182731');fr.paste(render(sh,[o['color'] for o in rows],25,55,680,480),(10,32));fd=ImageDraw.Draw(fr);label(fd,(15,8),'Iride · campione geometrico',18,True);label(fd,(15,524),f'Corsa {u*100:.0f}% | servo {sol["angle_deg"]:.1f}° | segnalazioni {len(check.issues)}',18,True);frames.append(fr)
image.save(folder/'iris-servo.png');frames[0].save(folder/'iris-motion.gif',save_all=True,append_images=frames[1:]+frames[-2:0:-1],duration=650,loop=0)
image=Image.new('RGB',(1260,565),'#182731');d=ImageDraw.Draw(image);label(d,(24,18),'Ritenzione cuscinetto, cinghia dentata, vite senza fine',28,True);label(d,(24,59),'Modelli effettivi • prototipi geometrici, non trasmissioni validate',18,False,'#b4c9d6')
for i,(name,cmd,caption) in enumerate([('bearing',DriveSettings(style='bearing_mount',bearing_retainer=3),'Ritegno anteriore a quattro fori'),('belt',DriveSettings(style='toothed_belt',teeth=20,belt_teeth=52),'52 denti, passo nominale 3 mm'),('worm',DriveSettings(style='worm_pair',bore=6,driven_teeth=24),'Vite e ruota non coniugate')]):
    rows,sh,res=make(name,cmd)
    if name=='bearing':sh[-1]=sh[-1].translate(cq.Vector(0,0,10))
    x=10+i*418;image.paste(render(sh,[o['color'] for o in rows],35,45 if name!='belt' else 65,410,420),(x,95));label(d,(x+5,530),caption,17,True)
image.save(folder/'transmission.png');(folder/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2),flush=True)
