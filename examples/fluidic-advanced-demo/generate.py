"""Run from the repository with PYTHONPATH=backend. Local demo, no provider calls."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np
import trimesh
import cadquery as cq
from forma.services.fluidic_advanced import (BendRecipe,ReducerRecipe,OpenChannelRecipe,export_bent_tube,export_reducer,open_channel_glb,build_reducer)
from forma.services.mesh_editing import load,CutPlane,cut_glb
ROOT=Path(__file__).parent
bend=BendRecipe(points_mm=[(0,0,0),(30,0,0),(30,30,0)])
reducer=ReducerRecipe()
channel=OpenChannelRecipe(points_mm=[(-30,-4,-20),(0,-4,-20),(0,30,-20)],inner_diameter_mm=3,wall_mm=2,separation_mm=2,bend_radius_mm=6,voxel_mm=.5,protected_boxes=[{'min_mm':(-6.5,-8,-12.5),'max_mm':(6.5,8,-4)},{'min_mm':(-3.5,-3.5,-.5),'max_mm':(3.5,3.5,6.5)}])
reports={};checks={}
for name,export,recipe in [('bend',export_bent_tube,bend),('reducer',export_reducer,reducer)]:
    zdata=export(recipe);(ROOT/(name+'-kit.zip')).write_bytes(zdata)
    with ZipFile(BytesIO(zdata)) as z:
        reports[name]=json.loads(z.read('report.json'))
        for f in ('part.step','part.stl','lumen.step','lumen.stl'):
            path=ROOT/(name+'-'+f);path.write_bytes(z.read(f))
            if path.suffix=='.step':
                s=cq.importers.importStep(str(path)).val();assert s.isValid() and len(s.Solids())==1;checks[path.name]={'volume_mm3':s.Volume()}
            else:
                m=trimesh.load(path,force='mesh');assert m.is_volume;checks[path.name]={'volume_mm3':float(m.volume),'faces':len(m.faces)}
s,_,_=build_reducer(reducer);section=s.intersect(cq.Solid.makeBox(30,15,30,cq.Vector(-15,0,-1)))
p=ROOT/'reducer-section.stl';cq.exporters.export(section,str(p),tolerance=.025,angularTolerance=.12);m=trimesh.load(p,force='mesh');assert m.is_volume;checks[p.name]={'volume_mm3':float(m.volume),'faces':len(m.faces)}
src=(ROOT/'source.glb').read_bytes();out,reports['organic']=open_channel_glb(src,20,channel)
(ROOT/'open-channel.glb').write_bytes(out)
# Cut a plane close to the horizontal channel axis; use another axis to expose the cavity.
# These are visual sections of the actual derived mesh, not a reconstruction of nominal paths.
for name,plane in [('channel-section',CutPlane(normal=(0,0,1),offset=-.998)),('cavity-section',CutPlane(normal=(0,1,0),offset=.017))]:
    pos,neg,report=cut_glb(out,plane);(ROOT/(name+'.glb')).write_bytes(neg)
    checks[name]={'cut':report}
for name in ['open-channel','channel-section','cavity-section']:
    data=(ROOT/(name+'.glb')).read_bytes();scene=trimesh.load(ROOT/(name+'.glb'),force='scene');assert scene.geometry
    xyz=np.concatenate([a['POSITION'][f].reshape(-1,3) for a,f,_ in load(data)[3]])*20
    m=trimesh.Trimesh(vertices=xyz,faces=np.arange(len(xyz)).reshape(-1,3),process=True);assert m.is_volume,(name,m.is_watertight,m.volume)
    p=ROOT/(name+'.stl');m.export(p);m=trimesh.load(p,force='mesh');assert m.is_volume;checks[p.name]={'volume_mm3':float(m.volume),'faces':len(m.faces),'body_count':m.body_count}
(ROOT/'recipe.json').write_text(json.dumps({'bend':bend.model_dump(),'reducer':reducer.model_dump(),'organic':channel.model_dump()},indent=2));(ROOT/'report.json').write_text(json.dumps({'reports':reports,'reimport':checks},indent=2,allow_nan=False));print(json.dumps({'reports':reports,'reimport':{k:v for k,v in checks.items() if 'cut' not in v}},indent=2))
