"""Run from backend with dependencies installed: PYTHONPATH=. python ../examples/advanced-motion-demo/generate.py"""
from pathlib import Path
import json,math
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.mechanical import DriveSettings
from forma.services.mechanical import MechanicalService
from raster import render

folder=Path(__file__).parent
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
def canvas(title,sub,panels,cols=2,w=620,h=370):
    im=Image.new('RGB',(cols*w+60,((len(panels)+cols-1)//cols)*(h+65)+145),'#182731');d=ImageDraw.Draw(im)
    text(d,(35,25),title,35,True);text(d,(36,77),sub,19,False,'#b4c9d6')
    for i,(ss,caption,az,elev,cs) in enumerate(panels):
        x=30+(i%cols)*w;y=120+(i//cols)*(h+65);im.paste(render(ss,cs,az,elev,w-10,h),(x,y));text(d,(x+12,y+h+5),caption,20,True)
    return im

data={};report={};svc=MechanicalService()
for style in ['helical','bevel','rack_pinion','pulley_pair','planetary','linear_actuator','motor_kit']:
    p=Project(name='Advanced Motion — '+style);r=svc.execute(p,DriveSettings(style=style));p.cad_objects=r.objects
    d=folder/style;d.mkdir(exist_ok=True);(d/'project.json').write_text(p.model_dump_json(indent=2))
    shapes=[solid(o,{}, {}) for o in r.objects];colors=[o['color'] for o in r.objects];data[style]=(shapes,colors)
    assert all(sh.isValid() and len(sh.Solids())==1 for sh in shapes)
    maximum=max((a.intersect(b).Volume() for i,a in enumerate(shapes) for b in shapes[i+1:]),default=0)
    assert maximum<1e-5
    for i,(o,sh) in enumerate(zip(r.objects,shapes)):
        if o.get('manufacturing_reference'):continue
        # Place each export on Z=0, centred on XY for standalone slicer import.
        bb=sh.BoundingBox();sh=sh.translate((-(bb.xmin+bb.xmax)/2,-(bb.ymin+bb.ymax)/2,-bb.zmin))
        for ext in ('stl','step'):cq.exporters.export(sh,str(d/f'{i+1:02d}-{o["mechanical_role"]}.{ext}'))
    report[style]={'solids':len(shapes),'printable':len(r.printable_ids),'references':len(r.reference_ids),'max_intersection_mm3':maximum,'warnings':r.warnings}
    print(style,report[style],flush=True)
def panel(style,label,az=40,el=40):
    sh,c=data[style];return (sh,label,az,el,c)
canvas('Dentature parametriche','Elica a sezioni ruotate e ruota rastremata: prototipi, non dentature coniugate.',[panel('helical','Ruota elicoidale · Z20, m1, beta 20°',30,20),panel('bevel','Ruota conica approssimata · Z20',30,25)],h=320).save(folder/'gears.png')
sh,c=data['planetary'];exploded=[s.translate((0,0,12 if i==0 else 8 if i in (2,3,4) else -9 if i==5 else 0)) for i,s in enumerate(sh)]
canvas('Riduttore planetario parametrico','Solare Z20 · satelliti Z16 · corona Z52 · portasatelliti con perni integrati.',[panel('planetary','Posa nominale',35,65),(exploded,'Vista esplosa: sei solidi indipendenti',40,30,c)],h=400).save(folder/'planetary.png')
canvas('Trasmissioni lineari e a cinghia','Pignone e cremagliera; cinghia liscia di riferimento (non destinata alla stampa).',[panel('rack_pinion','Pignone Z20 · cremagliera Z24',-65,55),panel('pulley_pair','Pulegge Ø20 / Ø24 mm · interasse 45 mm',-70,55)],h=320).save(folder/'transmission.png')
sh,c=data['motor_kit'];act=data['linear_actuator'];s2=MechanicalService().execute(Project(),DriveSettings(style='linear_actuator',travel=25));extend=[solid(o,{}, {}) for o in s2.objects];side=[s.translate((15,0,0)) for s in extend]
canvas('Attuatori e supporti motore','Modelli generici dimensionati; motore e albero sono riferimenti non stampabili.',[(act[0]+side,'Stelo: corsa 10 mm e 25 mm',30,12,act[1]*2),(sh,'Flangia, ingombro motore e albero',45,30,c)],h=420).save(folder/'actuators.png')
(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
