"""Generate and render actual composite-joint solids. Run from backend with dependencies installed."""
from pathlib import Path
import json
from copy import deepcopy
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from raster import render

folder=Path(__file__).parent
p=Project(name='Composite Joint Studio — hinged enclosure')
b=Bridge([], '',p.model_dump(mode='json'));ns=b.install()
exec((folder/'example.py').read_text(),ns)
result=b.export();rows=result['objects'];print('Objects',len(rows))
# Bridge returns project-level definitions and instance metadata alongside objects.
print('Export keys',list(result))
project_data=p.model_dump(mode='json');project_data['cad_objects']=rows
for key in ('cad_assembly_templates','cad_assembly_instances','cad_templates'):
    if key in result:project_data[key]=result[key]
# Versions of Bridge expose project metadata in project_patch instead.
if 'project_patch' in result:project_data.update(result['project_patch'])
if 'project' in result and isinstance(result['project'],dict):
    for key in ('cad_assembly_templates','cad_assembly_instances','cad_templates'):
        if key in result['project']:project_data[key]=result['project'][key]
project=Project.model_validate(project_data)
(folder/'project.json').write_text(project.model_dump_json(indent=2))
byid={o['id']:o for o in rows};cache={};shapes=[solid(o,byid,cache) for o in rows]
assert all(s.isValid() and len(s.Solids())==1 for s in shapes)
for i,s in enumerate(shapes):
    for ext in ('stl','step'):cq.exporters.export(s,str(folder/f'part-{i+1:02d}.{ext}'))
inter=max(a.intersect(c).Volume() for i,a in enumerate(shapes) for c in shapes[i+1:]);assert inter<1e-5
colors=['#64c8b3','#9cbce3','#e9b86c'];font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def text(d,xy,s,size=21,strong=False,fill='#e8f1f5'):
    d.text(xy,s,font=ImageFont.truetype(bold if strong else font,size),fill=fill)
def canvas(title,sub,panels,cols=2,w=620,h=370):
    im=Image.new('RGB',(cols*w+60,((len(panels)+cols-1)//cols)*(h+65)+145),'#182731');d=ImageDraw.Draw(im)
    text(d,(35,25),title,35,True);text(d,(36,77),sub,19,False,'#b4c9d6')
    for i,(ss,caption,az,elev,cs) in enumerate(panels):
        x=30+(i%cols)*w;y=120+(i//cols)*(h+65);im.paste(render(ss,cs,az,elev,w-10,h),(x,y));text(d,(x+12,y+h+5),caption,20,True)
    return im
s=shapes[:3]
# Flip cover to show its underside in a display-only exploded view.
cover=s[1].rotate((0,0,24),(1,0,24),180).translate((80,0,0))
pin=s[2].translate((20,0,0))
canvas('Chiusura composita — quattro giunzioni','Cerniera posteriore, snap-fit frontale e due sedi magnete contrapposte.',[
    (s,'Posa nominale chiusa',45,30,colors),
    ([s[0],cover,pin],'Vista separata — coperchio capovolto',45,35,colors),
    ([s[0]],'Scatola: cerniera, gancio e due scassi',-55,48,colors[:1]),
    ([cover],'Coperchio: sedi e nocca centrale',-55,48,colors[1:2])],w=620,h=370).save(folder/'preview.png')
canvas('Una classe, due istanze indipendenti','Variante A: 60 mm, perno Ø 3 mm. Variante B: 70 mm, perno Ø 3,2 mm.',[
    (shapes[3:6],'Variante A · gioco snap 0,25 mm',45,35,colors),
    (shapes[6:9],'Variante B · gioco snap 0,35 mm',45,35,colors)],w=620,h=370).save(folder/'instances.png')
(folder/'report.json').write_text(json.dumps({'solids':len(shapes),'max_intersection_mm3':inter,'joints_per_instance':4,'base_width_mm':60,'variant_b_width_mm':70},indent=2))
