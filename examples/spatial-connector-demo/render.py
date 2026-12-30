"""Generate and render real B-rep study geometry, not an electrical model."""
import json,sys
from pathlib import Path
from math import dist
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.spatial_connections import SpatialConnections
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.geometry import solid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render

def fixture():
    return Project(name='Connettori e percorso geometrico',package_mode=True,components=[Component(id='a',name='Presa dimostrativa',width=20,length=16,height=6,ports=[Port(name='P',side='right',width=4,height=3,bottom=1,confirmed=True)]),Component(id='b',name='Spina dimostrativa',width=12,length=10,height=6,ports=[Port(name='Q',side='right',width=4,height=3,bottom=1,confirmed=True)])],instances=[Instance(id='a',component_id='a',label='A',x=0),Instance(id='b',component_id='b',label='B',x=45)],package_poses={'module:b':PackagePose(pivot=(45,0,3),rotation=(90,20,35),translation=(0,4,10))})
MATE=dict(fixed=dict(instance_id='a',name='P'),moving=dict(instance_id='b',name='Q'),compatibility_confirmed=True,gap=2)
ROUTE=dict(name='Cavo 1',start=(-16,0,5),end=(30,0,5),diameter=1,clearance=.5)

def tubes(points,radius):
    shapes=[]
    for a,b in zip(points,points[1:]):
        l=dist(a,b);shapes.append(cq.Solid.makeCylinder(radius,l,cq.Vector(*a),cq.Vector(*[(y-x)/l for x,y in zip(a,b)])))
    for p in points:shapes.append(cq.Solid.makeSphere(radius,cq.Vector(*p),angleDegrees1=-90,angleDegrees2=90))
    return shapes

def marker(p):
    # Reference disk outside nominal port plane; not a model of the connector or hardware.
    return cq.Solid.makeCylinder(1.3,.5,cq.Vector(*p['center']),cq.Vector(*p['normal']))

def sheet(filename,subtitle,views):
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    im=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(im);d.text((24,12),'FORMA MAKER STUDIO / 2.15',font=ImageFont.truetype(bold,28),fill='#b9e3da');d.text((24,48),subtitle,font=ImageFont.truetype(font,18),fill='#b4c6cf')
    for i,(sh,cs,angle,title,note) in enumerate(views):
        x=i*700;im.paste(render(sh,cs,azim=angle,elev=-30 if filename=="routing.png" else 44,width=700,height=460),(x,75));d.text((x+22,536),title,font=ImageFont.truetype(bold,22),fill='#e8f0f3');d.text((x+22,570),note,font=ImageFont.truetype(font,16),fill='#b4c6cf')
    im.save(HERE/filename)

def main():
    assembly=AssemblyService(CircuitService(),CadService());svc=SpatialConnections(assembly);p=fixture();m=svc.mate(p,MATE);q=m.pop('project');r=svc.route(q,ROUTE);z=r.pop('project');case=SpatialPackageOptimizer(assembly).case(z,dict(clearance=3));f=case.pop('project');before=svc.study(p);after=svc.study(q);final=svc.study(f);elec=lambda data:[b[2] for b in data['_bodies'] if b[3]];colors=['#5eb79c','#d6ae6e'];marker_colors=['#f1cb83','#a3e5d7']
    sheet('mating.png','Ingombri B-rep • dischi di riferimento alle facce porta, non connettori reali',[(elec(before)+[marker(v) for v in before['spatial']['ports']],colors+marker_colors,55,'A / Posa iniziale','Unità B inclinata sui tre assi'),(elec(after)+[marker(v) for v in after['spatial']['ports']],colors+marker_colors,55,'B / Posa proposta','Centri allineati · normali opposte · gap 2 mm')])
    points=r['path']['points'];path=tubes(points,.5);direct=tubes([ROUTE['start'],ROUTE['end']],.5)
    sheet('routing.png','Volumi geometrici reali • punti liberi dichiarati, non terminali elettrici',[(elec(after)+direct,colors+['#ef7972']*len(direct),-65,'A / Percorso diretto','46 mm · attraversa un ingombro'),(elec(after)+path,colors+['#73d6b1']*len(path),-65,'B / Percorso trovato',f"{r['report']['length_mm']:.2f} mm · {len(points)} punti · verifica libera")])
    body=next(x[2] for x in final['_bodies'] if x[0]=='cad:'+f.cad_objects[0]['id']);lid=next(x[2] for x in final['_bodies'] if x[0]=='cad:'+f.cad_objects[1]['id']);bb=body.BoundingBox();section=body.intersect(cq.Workplane('XY').box(bb.xlen+2,bb.ylen-2.25,bb.zlen+2).val().translate(((bb.xmin+bb.xmax)/2,(bb.ymin+bb.ymax)/2-1.125,(bb.zmin+bb.zmax)/2)))
    sheet('case.png','Case dimensionato anche sul volume del percorso salvato',[( [section,*elec(final),*path],['#8baec8',*colors,*['#73d6b1']*len(path)],70,'A / Sezione del case','Controllo cavo dopo generazione'),([body,lid],['#8baec8','#b5cedb'],55,'B / Case chiuso',' × '.join(f'{v:.1f}' for v in case['outer_dimensions'])+' mm')])
    for o in f.cad_objects:
        shape=solid(o,{x['id']:x for x in f.cad_objects},{});assert shape.isValid()
        for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f"{o['generated_role']}.{fmt}"))
    for name,obj in [('before',p),('mated',q),('routed',z),('case',f)]: (HERE/f'{name}-project.json').write_text(obj.model_dump_json(indent=2))
    direct_check=svc.path_check(after,dict(name='direct',points=[ROUTE['start'],ROUTE['end']],diameter=1,clearance=.5));report=dict(mating=m,route=r,direct=direct_check,case=case,stored_cable=final['spatial']['cables'])
    (HERE/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
