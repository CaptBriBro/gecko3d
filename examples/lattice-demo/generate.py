"""Create and reimport two TPMS models and genuine cut sections from the source."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import numpy as np
import trimesh
from forma.services.mesh_lattice import LatticeOptions,export_lattice
from forma.services.mesh_editing import load,CutPlane,cut_glb
ROOT=Path(__file__).parent
src=(ROOT/'source.glb').read_bytes();scale=20
recipes={'gyroid':LatticeOptions(),'schwarz-p':LatticeOptions(pattern='schwarz_p',threshold_low=.25,threshold_high=.55,gradient_axis='z')}
reports={};checks={}
for name,o in recipes.items():
    zdata=export_lattice(src,scale,o);(ROOT/(name+'-kit.zip')).write_bytes(zdata)
    with ZipFile(BytesIO(zdata)) as z:
        reports[name]=json.loads(z.read('report.json'))
        for ext in ('glb','stl'):(ROOT/(name+'.'+ext)).write_bytes(z.read('lattice.'+ext))
    m=trimesh.load(ROOT/(name+'.stl'),force='mesh');assert m.is_volume;checks[name+'.stl']={'faces':len(m.faces),'volume_mm3':float(m.volume)}
    d=(ROOT/(name+'.glb')).read_bytes();a,b,r=cut_glb(d,CutPlane(normal=(0,1,0),offset=.017));(ROOT/(name+'-section.glb')).write_bytes(b)
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(b)[3]])*scale;m=trimesh.Trimesh(vertices=tri.reshape(-1,3),faces=np.arange(tri.size//3).reshape(-1,3),process=True);assert m.is_volume
    m.export(ROOT/(name+'-section.stl'));re=trimesh.load(ROOT/(name+'-section.stl'),force='mesh');assert re.is_volume;checks[name+'-section.stl']={'faces':len(re.faces),'volume_mm3':float(re.volume)}
    for suffix in ('.glb','-section.glb'):
        sc=trimesh.load(ROOT/(name+suffix),force='scene');assert sc.geometry;checks[name+suffix]={'meshes':len(sc.geometry),'faces':sum(len(m.faces) for m in sc.geometry.values())}
(ROOT/'recipes.json').write_text(json.dumps({k:v.model_dump() for k,v in recipes.items()},indent=2));(ROOT/'report.json').write_text(json.dumps({'reports':reports,'reimport':checks},indent=2,allow_nan=False));print(json.dumps({k:{'removed_fraction':r['removed_fraction'],'removed_mm3':r['removed_mm3'],'material_volume_mm3':r['material_volume_mm3'],'conditional_clearance_lower_mm':r['conditional_clearance_lower_mm'],'closed_void_components':r['closed_void_components'],'bands':r['bands']} for k,r in reports.items()},indent=2));print(checks)
