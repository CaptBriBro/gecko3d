"""Generate and render conservative cable geometry and the printed enclosure."""
import sys,json
from pathlib import Path
import cadquery as cq
from PIL import Image,ImageDraw,ImageFont
from forma.cad.cable import CableCurve
from forma.cad.geometry import solid
from forma.services.spatial_connections import SpatialConnections
from forma.services.package_optimizer import SpatialPackageOptimizer
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.domain.models import Project
from forma.domain.package_optimizer import SpatialCablePath
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'face-demo'))
from raster import render


def sheet(name,subtitle,views):
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    im=Image.new('RGB',(1400,600),'#182731');d=ImageDraw.Draw(im)
    d.text((24,12),'FORMA MAKER STUDIO / 2.16',font=ImageFont.truetype(bold,28),fill='#b9e3da');d.text((24,48),subtitle,font=ImageFont.truetype(font,18),fill='#b4c6cf')
    for i,(sh,cs,angle,elev,title,note) in enumerate(views):
        x=i*700;im.paste(render(sh,cs,azim=angle,elev=elev,width=700,height=460),(x,75));d.text((x+22,536),title,font=ImageFont.truetype(bold,22),fill='#e8f0f3');d.text((x+22,570),note,font=ImageFont.truetype(font,16),fill='#b4c6cf')
    im.save(HERE/name)


def main():
    s=SpatialConnections(AssemblyService(CircuitService(),CadService()))
    p=Project.model_validate_json((HERE.parent/'spatial-connector-demo'/'mated-project.json').read_text())
    opts=dict(name='Cavo 1',start=(-16,0,5),end=(30,0,5),diameter=1,clearance=.5,min_bend_radius=2)
    r=s.route(p,opts);q=r.pop('project');path=q.spatial_cables[0];curve=CableCurve.from_path(path)
    case=SpatialPackageOptimizer(s.spatial.assembly).case(q,dict(clearance=3,cable_saddles=True));f=case.pop('project');study=s.study(f)
    elec=[b[2] for b in study['_bodies'] if b[3]];colors=['#5eb79c','#d6ae6e'];tube=list(curve.capsules(path.diameter/2));envelope=list(curve.capsules(curve.radius(path)))
    sheet('rounded.png','Raccordi circolari tangenti; verifica mediante capsule maggiorate dalla sagitta',[(elec+tube,colors+['#72d6bb']*len(tube),-65,-28,'A / Percorso con raccordi',f"Raggio 2 mm · {curve.length:.2f} mm · due curve"),(elec+envelope,colors+['#72b3d6']*len(envelope),-65,-28,'B / Inviluppo di controllo',f"Gioco 0,5 mm · maggiorazione {curve.sagitta:.3f} mm")])
    body=solid(f.cad_objects[0],{o['id']:o for o in f.cad_objects},{});lid=solid(f.cad_objects[1],{o['id']:o for o in f.cad_objects},{});bb=body.BoundingBox()
    # Cut the front wall only for a view; exported body remains whole.
    section=body.intersect(cq.Workplane('XY').box(bb.xlen+2,bb.ylen-2.25,bb.zlen+2).val().translate(((bb.xmin+bb.xmax)/2,(bb.ymin+bb.ymax)/2-1.125,(bb.zmin+bb.zmax)/2)))
    # Local view of the actual body around the guide, preserving the floor.
    m=(curve.points[7][0]+curve.points[8][0])/2;z=curve.points[7][2]
    local=body.intersect(cq.Workplane('XY').box(10,9,12).val().translate((m,0,z-2)))
    lo=cq.Solid.makeCylinder(.5,8,cq.Vector(m-4,0,z),cq.Vector(1,0,0))
    sheet('saddle.png','Guida aperta integrata nel fondo; nessun serraggio o ritenzione elastica',[( [section,*tube],['#8baec8',*['#73d6b1']*len(tube)],68,38,'A / Involucro in sezione','Guida a U e percorso salvato'),([local,lo],['#8baec8','#73d6b1'],20,27,'B / Dettaglio del fondo','Volume libero tra cavo e guida')])
    for o in f.cad_objects:
        shape=solid(o,{x['id']:x for x in f.cad_objects},{});assert shape.isValid()
        for fmt in ('stl','step'):cq.exporters.export(shape,str(HERE/f"{o['generated_role']}.{fmt}"))
    for name,obj in [('before',p),('routed',q),('case',f)]: (HERE/f'{name}-project.json').write_text(obj.model_dump_json(indent=2))
    report=dict(route=r,case=case,stored_cable=study['spatial']['cables']);(HERE/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));print(json.dumps(report,ensure_ascii=False))
if __name__=='__main__':main()
