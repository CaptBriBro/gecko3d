"""Generate real B-rep examples, export and render. Run with backend on PYTHONPATH."""
from pathlib import Path
import json, math
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.cad.iris import IrisKernel
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings,IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from raster import render
folder=Path(__file__).parent
report={}
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
def create(key,cmd,export=True):
    p=Project(name=key);res=MechanicalService().execute(p,cmd);p.cad_objects=res.objects
    sub=folder/key;sub.mkdir(exist_ok=True);(sub/'project.json').write_text(p.model_dump_json(indent=2))
    sh=[solid(o,{}, {}) for o in res.objects]
    assert all(x.isValid() and len(x.Solids())==1 for x in sh)
    if export:
        for i,(o,x) in enumerate(zip(res.objects,sh)):
            if o['id'] not in res.printable_ids:continue
            for ext in ('stl','step'):cq.exporters.export(x,str(sub/f'part-{i+1:02d}.{ext}'))
    report[key]={'objects':len(sh),'printable':len(res.printable_ids),'warnings':res.warnings,'exports':export}
    return sh,res.objects
pulleys,po=create('timing',DriveSettings(style='timing_pulley',bore=5,bore_shape='d',teeth=20,driven_teeth=24,timing_pitch=3,thickness=7))
im=Image.new('RGB',(1060,500),'#182731');d=ImageDraw.Draw(im);text(d,(25,15),'Pulegge dentate parametriche',32,True);text(d,(26,59),'Z20 / Z24 · passo nominale 3 mm · profilo generico · cinghia solo ingombro',18,False,'#b4c9d6')
im.paste(render(pulleys,['#72b7ae','#729fc4','#c6a06b'],60,35,650,350),(15,95));im.paste(render([pulleys[0]],['#72b7ae'],45,13,370,350),(675,95));text(d,(35,450),'Assemblaggio nominale',19,True);text(d,(687,450),'Denti e flange · foro D',19,True);im.save(folder/'timing.png')
threads,to=create('trapezoid',DriveSettings(style='lead_screw',bore=6,width=16,stroke=6,travel=1.5,thread_profile='trapezoid'))
section=threads[1].cut(cq.Solid.makeBox(20,20,40,cq.Vector(-10,-20,0))).clean()
im=Image.new('RGB',(940,520),'#182731');d=ImageDraw.Draw(im);text(d,(25,15),'Vite e madrevite trapezoidali',32,True);text(d,(26,59),'Passo 3 mm · geometria elicoidale sperimentale, non standard ACME/ISO',18,False,'#b4c9d6')
for i,(sh,lab) in enumerate([(threads,'Assemblata · corsa 1,5 mm'),([threads[0],section],'Sezione della madrevite')]):
    x=20+i*450;im.paste(render(sh,['#d4aa70','#729fc4'],-60,18,440,360),(x,100));text(d,(x+8,465),lab,18,True)
im.save(folder/'thread.png')
im=Image.new('RGB',(1260,550),'#182731');d=ImageDraw.Draw(im);text(d,(25,15),'Iride multicomponente: tre pose coordinate',32,True);text(d,(26,59),'28 pezzi · vista assiale del passaggio · non raggiunge la chiusura completa',18,False,'#b4c9d6')
for i,u in enumerate([0,.5,1]):
    key=f'iris-{i}';sh,objs=create(key,IrisSettings(layout='assembly',actuation=u),export=i==0)
    a=IrisKernel.projected_open_area(objs,40);r=InterferenceService(budget=250).check(objs);report[key].update(area_mm2=a,interference_report=r.model_dump(mode='json'))
    x=20+i*410;im.paste(render(sh,[o['color'] for o in objs],0,90,400,390),(x,100));text(d,(x+8,495),f'Corsa {u*100:.0f}% · area {a:.0f} mm²',19,True)
im.save(folder/'iris.png');(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
