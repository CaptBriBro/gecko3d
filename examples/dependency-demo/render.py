"""Reproduce the two real CAD/ECAD dependency studies and export their shells."""
import sys,json
from pathlib import Path
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.domain.models import Project,Component,Instance,Port
from forma.domain.spatial_package import PackagePose
from forma.services.spatial_dependencies import SpatialDependencyService
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.cable import CableCurve
from forma.cad.geometry import solid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render
PLAN=dict(cables=[dict(name='link',start=dict(port=dict(instance_id='a',name='P'),offset=5),end=dict(port=dict(instance_id='b',name='Q'),offset=5),diameter=1,clearance=.5)],case=dict(clearance=3,cable_saddles=True))
def main():
 p=Project(package_mode=True,components=[Component(id='a',name='Socket',width=20,length=16,height=6,ports=[Port(name='P',side='right',width=4,height=3,bottom=1,confirmed=True)]),Component(id='b',name='Plug',width=12,length=10,height=6,ports=[Port(name='Q',side='right',width=4,height=3,bottom=1,confirmed=True)])],instances=[Instance(id='a',component_id='a',label='A',x=0),Instance(id='b',component_id='b',label='B',x=45)],package_poses={'module:b':PackagePose()})
 svc=SpatialDependencyService(AssemblyService(CircuitService(),CadService()));r=svc.regenerate(p,dict(plan=PLAN));q=r.pop('project');rr=svc.regenerate(q,dict(poses={'module:b':dict(translation=(0,18,0))}));f=rr.pop('project')
 im=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(im);font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
 d.text((24,12),'FORMA MAKER STUDIO / 2.17',font=ImageFont.truetype(bold,28),fill='#b9e3da');d.text((24,48),'Rigenerazione del cavo e del contenitore a partire dalla nuova posa della scheda',font=ImageFont.truetype(font,18),fill='#b4c6cf')
 for i,(tag,project,res) in enumerate([('initial',q,r),('updated',f,rr)]):
  study=svc.connections.study(project);path=project.spatial_cables[0];curve=CableCurve.from_path(path);bodies=[b[2] for b in study['_bodies'] if b[3]];tube=list(curve.capsules(path.diameter/2));byid={o['id']:o for o in project.cad_objects};body=solid(project.cad_objects[0],byid,{});bb=body.BoundingBox();section=body.intersect(cq.Workplane('XY').box(bb.xlen+2,bb.ylen-2.25,bb.zlen+2).val().translate(((bb.xmin+bb.xmax)/2,(bb.ymin+bb.ymax)/2-1.125,(bb.zmin+bb.zmax)/2)))
  shapes=[section,*bodies,*tube];colors=['#88a9c5','#5eb79c','#d6ae6e',*['#73d6b1']*len(tube)];im.paste(render(shapes,colors,azim=65,elev=43,width=700,height=460),(700*i,75));dims=' × '.join(f'{v:.1f}' for v in res['case']['outer_dimensions']);d.text((700*i+22,536),['A / Posa iniziale','B / Scheda spostata di 18 mm'][i],font=ImageFont.truetype(bold,22),fill='#e8f0f3');d.text((700*i+22,570),f'Case {dims} mm · cavo {curve.length:.2f} mm',font=ImageFont.truetype(font,16),fill='#b4c6cf')
  for o in project.cad_objects:
   shape=solid(o,byid,{});assert shape.isValid()
   for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f'{tag}-{o["generated_role"]}.{fmt}'))
  res['cable']=study['spatial']['cables'];res['dependencies']=study['spatial']['dependencies'];res['collisions']=study['collisions']
 im.save(HERE/'regeneration.png')
 for tag,obj in [('before',p),('initial',q),('updated',f)]: (HERE/f'{tag}-project.json').write_text(obj.model_dump_json(indent=2))
 (HERE/'report.json').write_text(json.dumps(dict(initial=r,updated=rr),indent=2,ensure_ascii=False));print('initial',r['case']['outer_dimensions'],r['cable']);print('updated',rr['case']['outer_dimensions'],rr['cable'])
if __name__=='__main__':main()
