"""Generate printable examples and render the actual tessellated B-reps."""
from pathlib import Path
import json,sys
from copy import deepcopy
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from raster import render

folder=Path(__file__).parent
colors=['#64c8b3','#9cbce3']
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(draw,xy,s,size=22,strong=False,fill='#e8f1f5'):
    draw.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
def canvas(title,sub,panels,cols=2,w=620,h=370):
    rows=(len(panels)+cols-1)//cols;im=Image.new('RGB',(cols*w+60,rows*(h+65)+145),'#182731');d=ImageDraw.Draw(im)
    text(d,(35,25),title,35,True);text(d,(36,77),sub,19,False,'#b4c9d6')
    for i,(shapes,caption,az,elev,cs) in enumerate(panels):
        x=30+(i%cols)*w;y=120+(i//cols)*(h+65);im.paste(render(shapes,cs,az,elev,w-10,h),(x,y));text(d,(x+12,y+h+5),caption,20,True)
    return im

def scene(name):
    p=Project(name=name);b=Bridge([], '',p.model_dump(mode='json'));return b,b.install()['cad'],p

def geometry(objs):
    cache={};byid={o['id']:o for o in objs};return [solid(o,byid,cache) for o in objs]
def save(slug,objs,p):
    p.cad_objects=objs;(folder/f'{slug}.json').write_text(p.model_dump_json(indent=2))
    ss=geometry(objs)
    for i,s in enumerate(ss):
        assert s.isValid() and len(s.Solids())==1
        for ext in ('stl','step'):cq.exporters.export(s,str(folder/f'{slug}-{i+1}.{ext}'))
    return ss

report={};saved={}
for style in ('hinge','dovetail','snap','gasket'):
    b,cad,p=scene(style);a=cad.box(30,30,12,location=(0,0,6));c=cad.box(30,30,12,location=(60,0,6))
    cad.face_couple(a,c,first_face=dict(point=(0,0,12),normal=(0,0,1),x_dir=(1,0,0)),second_face=dict(point=(60,0,12),normal=(0,0,1),x_dir=(1,0,0)),style=style,width=16 if style=='hinge' else 10,length=15 if style=='hinge' else 2 if style=='snap' else 6,depth=8 if style=='snap' else 2,diameter=3,collar=1,clearance=.25)
    objs=deepcopy(b.export()['objects']);ss=save(style,objs,p);cid=cad.face_couplings(a)[0]['coupling_id']
    report[style]={'solids':len(ss),'intersection_mm3':max(x.intersect(y).Volume() for i,x in enumerate(ss) for y in ss[i+1:])}
    if style=='hinge':
        cad.update_face_coupling(cid,angle=60);opened=geometry(b.export()['objects']);save('hinge-open',deepcopy(b.export()['objects']),p)
        pin_sep=opened[2].translate((20,0,0));cs=colors+['#e9b86c']
        canvas('Cerniera applicata a due solidi','Tre nocche integrate · perno Ø 3 mm · gioco radiale 0,25 mm.',[(ss,'Posa chiusa · 0°',52,28,cs),(opened,'Posa aperta · 60°',52,28,cs),([opened[0],opened[1],pin_sep],'Perno separato (vista illustrativa)',52,28,cs),([opened[0]],'Due nocche integrate nel corpo A',52,28,[colors[0]])],cols=2,w=540,h=305).save(folder/'hinge.png')
    elif style=='dovetail':
        cad.update_face_coupling(cid,separation=13);partial=geometry(b.export()['objects']);cad.update_face_coupling(cid,separation=22);apart=geometry(b.export()['objects'])
        # Cross-section perpendicular to U reveals the actual undercut.
        clip=cq.Solid.makeBox(1,60,60,cq.Vector(-.5,-30,-5));sect=[s.intersect(clip) for s in ss]
        canvas('Coda di rondine scorrevole','Profilo sottosquadro · inserimento laterale lungo U · gioco 0,25 mm.',[(ss,'Posa nominale',35,35,colors),(partial,'Scorrimento parziale · 13 mm',35,35,colors),(apart,'Separati lungo U · 22 mm',35,35,colors),(sect,'Sezione B-rep: ritenzione verticale',2,1,colors)],cols=2,w=540,h=305).save(folder/'dovetail.png')
    elif style=='snap':
        # Exploded view is a display transform only, not a valid rigid assembly path.
        apart=[ss[0],ss[1].translate((0,0,13))];clip=cq.Solid.makeBox(1,60,60,cq.Vector(-.5,-30,-5));sect=[s.intersect(clip) for s in ss]
        canvas('Snap-fit a linguetta','Gancio a rampa · sede sottosquadro · flessione non simulata.',[([ss[0]],'Linguetta integrata · lato A',25,24,[colors[0]]),([ss[1].rotate((0,0,12),(1,0,12),180)],'Sede · lato B (capovolto)',25,24,[colors[1]]),(apart,'Vista separata, non percorso di montaggio',30,20,colors),(sect,'Sezione B-rep: spalla di ritenzione',2,1,colors)],cols=2,w=540,h=305).save(folder/'snap.png')
    else:
        cad.update_face_coupling(cid,separation=10);apart=geometry(b.export()['objects']);clip=cq.Solid.makeBox(1,60,60,cq.Vector(-.5,-30,-5));sect=[s.intersect(clip) for s in ss]
        canvas('Scanalatura per guarnizione','Anello rettangolare · sede larga 1 mm e profonda 2 mm · guarnizione non inclusa.',[([ss[0]],'Scanalatura continua · lato A',30,38,[colors[0]]),(apart,'Superficie di appoggio contrapposta',30,22,colors),(sect,'Sezione B-rep della scanalatura',2,1,colors)],cols=2,w=540,h=305).save(folder/'gasket.png')
(folder/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
