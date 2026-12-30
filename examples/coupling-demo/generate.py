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

report={};panels=[]
for style,label in [('peg','Perno'),('tongue','Incastro rettangolare'),('trapezoid','Incastro trapezoidale'),('magnet','Sedi magneti'),('screw','Fori per vite')]:
    b,cad,p=scene(label);a=cad.box(30,30,12,location=(0,0,6));c=cad.box(30,30,12,location=(60,0,6))
    cad.face_couple(a,c,first_face=dict(point=(15,0,6),normal=(1,0,0),x_dir=(0,0,1)),second_face=dict(point=(60,0,12),normal=(0,0,1),x_dir=(1,0,0)),style=style,diameter=4,width=6,length=5,depth=2,wall_b=12)
    objs=deepcopy(b.export()['objects']);ss=save(style,objs,p);cid=cad.face_couplings(a)[0]['coupling_id'];cad.update_face_coupling(cid,separation=14);exploded=geometry(b.export()['objects'])
    # Opposite individual views reveal both mating faces instead of hiding one.
    panels.append(([exploded[0]],label+' · lato A',25,20,[colors[0]]));panels.append(([exploded[1]],label+' · lato B',155,20,[colors[1]]))
    report[style]={'intersection_mm3':ss[0].intersect(ss[1]).Volume(),'solids':2}
canvas('Accoppiamenti parametrici su facce','A e B partono con orientamenti diversi; il sistema allinea i riferimenti.',panels,cols=2,w=540,h=265).save(folder/'couplings.png')

b,cad,p=scene('Portale faccia-faccia')
def shell(x):return cad.parametric(profile=dict(kind='rectangle',width=48,length=50),height=34,features=[dict(kind='box_cut',width=38,length=40,z=5,height=30)],location=(x,0,0))
a,c=shell(0),shell(80)
cad.face_couple(a,c,first_face=dict(point=(24,0,18),normal=(1,0,0),x_dir=(0,1,0)),second_face=dict(point=(56,0,18),normal=(-1,0,0),x_dir=(0,1,0)),style='portal',width=16,length=12,depth=2,wall_a=5,wall_b=5)
objs=deepcopy(b.export()['objects']);ss=save('portal',objs,p);cid=cad.face_couplings(a)[0]['coupling_id'];cad.update_face_coupling(cid,separation=18);exploded=geometry(b.export()['objects'])
# A horizontal section through the passage, with the upper material removed for viewing.
section=cq.Solid.makeBox(160,100,18,cq.Vector(-40,-50,0));sectioned=[s.intersect(section) for s in ss]
canvas('Portale tra due scatole','Passaggio 16 × 12 mm · innesto 2 mm · gioco per lato 0,25 mm.',[(exploded,'Vista separata',28,40,colors),(ss,'Montato',28,40,colors),(sectioned,'Sezione orizzontale del passaggio',28,62,colors),([exploded[1]],'Scasso femmina',150,25,[colors[1]])],cols=2,w=620,h=340).save(folder/'portal.png')
report['portal']={'intersection_mm3':ss[0].intersect(ss[1]).Volume(),'solids':2,'opening_mm':[16,12]}
(folder/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
