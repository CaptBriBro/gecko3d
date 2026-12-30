"""Render actual CAD/ECAD previews and export the static envelope pieces."""
import sys,json
from pathlib import Path
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.cad.geometry import solid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render
class MeshShape:
    def __init__(self,m):self.m=m
    def tessellate(self,*_):return [cq.Vector(*v) for v in self.m['vertices']],self.m['triangles']
def fixture():
    cs=[Component(id=i,name=n,width=w,length=l,height=h,pins=[Pin(number='1',name='SIG',kind='passive')]) for i,n,w,l,h in [('sensor','Sensore',26,34,5),('battery','Batteria',16,10,6),('ctrl','Controller',18,12,4)]]
    ins=[Instance(id=i,component_id=i,label=n,x=x,y=y) for i,n,x,y in [('sensor','Sensore',0,0),('battery','Batteria',65,0),('ctrl','Controller',30,26)]]
    return Project(name='Package compatto 3D dimostrativo',package_mode=True,components=cs,instances=ins,nets=[Net(id='n',name='Collegamento da verificare',endpoints=[Endpoint(instance_id='sensor',pin='1'),Endpoint(instance_id='ctrl',pin='1')])])
def main():
    svc=SpatialPackageOptimizer(AssemblyService(CircuitService(),CadService()));p=fixture()
    r=svc.optimize(p,dict(max_width=35,max_length=28,max_height=50,gap=2));q=r.pop('project');c=svc.case(q);closed=c.pop('project')
    # View with lid hidden without modifying the saved project.
    opened=closed.model_copy(update={'cad_objects':[{**o,'visible':False} if o.get('generated_role')=='lid' else o for o in closed.cad_objects]})
    for name,proj in [('before',p),('optimized',q),('case',closed),('open',opened)]:
        preview=svc.spatial.preview(proj);assert svc.ready(preview);(HERE/f'{name}-project.json').write_text(proj.model_dump_json(indent=2))
        meshes=[m for m in preview['meshes'] if 'vertices' in m];img=render([MeshShape(m) for m in meshes],[m['color'] for m in meshes],azim=-56,elev=37,width=700,height=470);img.save(HERE/f'{name}.png')
    for o in closed.cad_objects:
        shape=solid(o,{x['id']:x for x in closed.cad_objects},{});assert shape.isValid()
        for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f"{o['generated_role']}.{fmt}"))
    report={'optimization':r,'case':c,'poses':{k:v.model_dump(mode='json') for k,v in q.package_poses.items()},'unrouted_nets':svc.spatial.preview(q)['spatial']['unrouted_nets']};(HERE/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));print(json.dumps(report,indent=2,ensure_ascii=False))
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    for output,items,heading in [('comparison',[('before','A / Disposizione iniziale',r['before']),('optimized','B / Disposizione ottimizzata',r['after'])],'Ottimizzazione spaziale • geometrie effettive'),('enclosure',[('open','A / Corpo aperto',None),('case','B / Coperchio montato',None)],'Involucro statico • senza supporti o porte')]:
        sheet=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(sheet);d.text((24,12),'FORMA MAKER STUDIO / 2.13',font=ImageFont.truetype(bold,28),fill='#b9e3da');d.text((24,48),heading,font=ImageFont.truetype(font,18),fill='#b4c6cf')
        for i,(name,title,metrics) in enumerate(items):
            x=i*700;sheet.paste(Image.open(HERE/f'{name}.png'),(x,76));d.text((x+22,536),title,font=ImageFont.truetype(bold,22),fill='#e8f0f3');sub=(' × '.join(f'{metrics[k]:.1f}' for k in ('width','length','height'))+' mm') if metrics else ' × '.join(f'{v:.1f}' for v in c['outer_dimensions'])+' mm esterni';d.text((x+22,568),sub,font=ImageFont.truetype(font,16),fill='#b4c6cf')
        sheet.save(HERE/f'{output}.png')
if __name__=='__main__':main()
