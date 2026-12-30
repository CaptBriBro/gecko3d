"""Four selected CAD faces, inspired by a 240 x 200 x 140 mm crate."""
from pathlib import Path
import json
import cadquery as cq
import trimesh
from forma.cad.surface_grid import perforate
from forma.domain.face import FaceReference,GridParameters
ROOT=Path(__file__).parent
wall=4.;w,d,h=240.,200.,140.
source=cq.Workplane('XY').box(w,d,h,centered=(True,True,False)).val().cut(cq.Workplane('XY',origin=(0,0,wall)).box(w-2*wall,d-2*wall,h,centered=(True,True,False)).val())
shape=source;reports=[]
for normal,fraction,xd in [((1,0,0),(1,.5,.5),(0,1,0)),((-1,0,0),(0,.5,.5),(0,1,0)),((0,1,0),(.5,1,.5),(1,0,0)),((0,-1,0),(.5,0,.5),(1,0,0))]:
    p=GridParameters(pattern='diamond',pitch=30,web=5,border=12,depth=wall)
    shape,r=perforate(shape,FaceReference(fractions=fraction,normal=normal,x_dir=xd),p);reports.append({'normal':normal,**r})
assert shape.isValid() and len(shape.Solids())==1
for name,obj in [('solid-walls',source),('grid-crate',shape)]:
    for ext in ('stl','step'):
        f=ROOT/f'{name}.{ext}';cq.exporters.export(obj,str(f),tolerance=.05,angularTolerance=.15)
        if ext=='stl':
            m=trimesh.load(f,force='mesh');assert m.is_volume and abs(m.volume-obj.Volume())<max(.1,obj.Volume()*1e-5)
        else:
            back=cq.importers.importStep(str(f)).val();assert back.isValid() and len(back.Solids())==1 and abs(back.Volume()-obj.Volume())<.1
report={'dimensions_mm':[w,d,h],'wall_mm':wall,'source_volume_mm3':source.Volume(),'material_volume_mm3':shape.Volume(),'removed_mm3':source.Volume()-shape.Volume(),'removed_fraction':1-shape.Volume()/source.Volume(),'holes':sum(r['holes'] for r in reports),'faces':reports}
(ROOT/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
