"""Export all 28 separate local solids and render five actual assembly poses."""
from pathlib import Path
import json
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.geometry import solid
from forma.cad.parametric import TimelineKernel
from forma.cad.iris import IrisKernel
from forma.domain.models import Project
from forma.domain.mechanical import IrisSettings
from forma.services.mechanical import MechanicalService
from forma.services.interference import InterferenceService
from raster import render

folder=Path(__file__).parent
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def label(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)

def make(u,profile='curved'):
    s=IrisSettings(layout='assembly',blade_profile=profile,actuation=u)
    p=Project(name=f'Iride {profile} {u:.2f}');res=MechanicalService().execute(p,s);p.cad_objects=res.objects
    shapes=[solid(o,{}, {}) for o in res.objects]
    assert all(x.isValid() and len(x.Solids())==1 for x in shapes)
    return p,res,shapes

im=Image.new('RGB',(1500,410),'#182731');draw=ImageDraw.Draw(im)
label(draw,(22,14),'Iride ottimizzata — cinque pose reali',29,True)
label(draw,(24,55),'Ø esterno 80 mm · luce nominale Ø40 mm · sei lamelle su livelli distinti',17,False,'#b4c9d6')
report={'poses':[]};export_dir=folder/'parts';export_dir.mkdir(exist_ok=True)
for i,u in enumerate([0,.25,.5,.75,1]):
    p,res,shapes=make(u);(folder/f'pose-{i}.json').write_text(p.model_dump_json(indent=2))
    check=InterferenceService(budget=300).check(res.objects)
    area=IrisKernel.projected_open_area(res.objects,40)
    report['poses'].append({'actuation':u,'projected_area_mm2':area,'interference_report':check.model_dump(mode='json')})
    x=12+i*296;im.paste(render(shapes,[o['color'] for o in res.objects],0,90,288,288),(x,85))
    label(draw,(x+16,375),f'{u*100:.0f}% · {area:.1f} mm²',17,True)
    if i==0:
        report['curve']=[v.model_dump(mode='json') for v in res.iris_curve]
        for j,o in enumerate(res.objects):
            sh=TimelineKernel.build(o['timeline']);bb=sh.BoundingBox();sh=sh.translate(cq.Vector(0,0,-bb.zmin))
            for ext in ('stl','step'):cq.exporters.export(sh,str(export_dir/f'{j+1:02d}-{o["mechanical_role"]}.{ext}'))
    print(u,area,check.complete,len(check.issues),flush=True)
im.save(folder/'poses.png')
# Compare actual CAD blades in local coordinates; same scale and style via paired full assembly rendering.
classic,cr,cs=make(1,'classic');curved,rr,rs=make(1,'curved')
blade_c=next(o for o in cr.objects if o['mechanical_role']=='blade');blade_r=next(o for o in rr.objects if o['mechanical_role']=='blade')
img=Image.new('RGB',(1120,620),'#182731');d=ImageDraw.Draw(img)
label(d,(24,15),'Confronto profilo classico e ottimizzato',30,True);label(d,(25,57),'Vista assiale a fine corsa e profilo della singola lamella',18,False,'#b4c9d6')
for i,(objs,sh,bl,caption) in enumerate([(cr.objects,cs,blade_c,'Classico'),(rr.objects,rs,blade_r,'Curvo ottimizzato')]):
    x=20+i*550;img.paste(render(sh,[o['color'] for o in objs],0,90,300,340),(x,110));img.paste(render([TimelineKernel.build(bl['timeline'])],['#99b1c6'],0,90,240,340),(x+300,110));a=IrisKernel.projected_open_area(objs,40);label(d,(x+10,470),f'{caption}: {a:.2f} mm² liberi',21,True)
label(d,(24,553),'Sagome discretizzate; area proiettata stimata, non tenuta ottica certificata.',18,False,'#b4c9d6');img.save(folder/'comparison.png')
(folder/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
