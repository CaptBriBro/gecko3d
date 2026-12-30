"""Render exact case and conservative electronic envelope geometry; export only CAD."""
import json,sys
from pathlib import Path
from math import dist
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.geometry import solid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render

def fixture():
    p=Project(name='Studio montaggio verticale',package_mode=True,components=[Component(id='v',name='Scheda dimostrativa',width=20,length=30,height=4,ports=[Port(name='USB',side='right',width=6,height=3,bottom=.5,confirmed=True)]),Component(id='b',name='Batteria dimostrativa',width=16,length=12,height=6)],instances=[Instance(id='v',component_id='v',label='Scheda',x=0,y=0),Instance(id='b',component_id='b',label='Batteria',x=-26,y=0)])
    p.package_poses={'module:v':PackagePose(rotation=(90,0,0),translation=(0,0,18))}
    return p
SETTINGS=dict(clearance=4,floor_supports=True,vertical_guides=True,port_openings=True,check_extraction=True,cable_paths=[dict(name='Libero',points=[(-19,4,10),(-13,4,10)],diameter=1,clearance=.2),dict(name='Ostruito',points=[(-26,0,3),(-26,0,12)],diameter=1,clearance=.2)])
def tube(path):
    # Render nominal diameter, checks use larger clearance cylinder.
    shapes=[]
    for a,b in zip(path['points'],path['points'][1:]):
        l=dist(a,b);shapes.append(cq.Solid.makeCylinder(path['diameter']/2,l,cq.Vector(*a),cq.Vector(*[(y-x)/l for x,y in zip(a,b)])))
    return shapes

def main():
    svc=SpatialPackageOptimizer(AssemblyService(CircuitService(),CadService()));p=fixture();r=svc.case(p,SETTINGS);q=r.pop('project');data=svc.spatial.preview(q,include_geometry=True);bodies=data['_bodies'];assert svc.ready(data)
    body=next(x[2] for x in bodies if x[0]=='cad:'+q.cad_objects[0]['id']);lid=next(x[2] for x in bodies if x[0]=='cad:'+q.cad_objects[1]['id']);elec=[x[2] for x in bodies if x[3]];colors=['#5eb79c','#d6ae6e'];base='#8baec8'
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    def sheet(filename,subtitle,views):
        im=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(im);d.text((24,12),'FORMA MAKER STUDIO / 2.14',font=ImageFont.truetype(bold,28),fill='#b9e3da');d.text((24,48),subtitle,font=ImageFont.truetype(font,18),fill='#b4c6cf')
        for i,(sh,cs,angle,title,note) in enumerate(views):
            x=i*700;im.paste(render(sh,cs,azim=angle,elev=44,width=700,height=460),(x,75));d.text((x+22,536),title,font=ImageFont.truetype(bold,22),fill='#e8f0f3');d.text((x+22,570),note,font=ImageFont.truetype(font,16),fill='#b4c6cf')
        im.save(HERE/filename)
    bb=body.BoundingBox();section=body.intersect(cq.Workplane('XY').box(bb.xlen+2,bb.ylen-2.25,bb.zlen+2).val().translate(((bb.xmin+bb.xmax)/2,(bb.ymin+bb.ymax)/2-1.125,(bb.zmin+bb.zmax)/2)))
    sheet('mounting.png','Geometrie CAD effettive • sezione illustrativa del corpo', [([section],[base],70,'A / Sezione del corpo','4 appoggi · 2 guide · apertura laterale'),([section,*elec],[base,*colors],70,'B / Assemblaggio in sezione','Scheda verticale · batteria orizzontale')])
    sheet('enclosure.png','Geometrie CAD effettive • involucro integro', [([body,*elec],[base,*colors],35,'A / Contenitore aperto','Apertura laterale ricavata da quote confermate'),([body,lid],[base,'#b5cedb'],35,'B / Coperchio montato','56 × 24,8 × 42,2 mm')])
    good,bad=r['mounting']['cables'];gs=tube(good);bs=tube(bad)
    # Render electronic envelope and actual cable paths in isolation for visibility.
    sheet('wiring.png','Percorsi geometrici dichiarati • non collegamenti elettrici', [([*elec,*gs],[*colors,*['#73d6b1']*len(gs)],-50,'A / Percorso libero','6 mm · nessun ostacolo rilevato'),([*elec,*bs],[*colors,*['#ef7972']*len(bs)],-50,'B / Percorso ostruito','9 mm · attraversa la batteria')])
    for o in q.cad_objects:
        shape=solid(o,{x['id']:x for x in q.cad_objects},{});assert shape.isValid()
        for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f"{o['generated_role']}.{fmt}"))
    (HERE/'before-project.json').write_text(p.model_dump_json(indent=2));(HERE/'case-project.json').write_text(q.model_dump_json(indent=2));(HERE/'report.json').write_text(json.dumps(r,indent=2,ensure_ascii=False));print(json.dumps(r,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
