"""Run from repo root with PYTHONPATH=backend; actual mesh analysis and exports."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import shutil
import trimesh
from forma.services.mesh_lattice import LatticeOptions,AutoDrain,export_lattice
from forma.services.manufacturing_analysis import AnalysisOptions,analyze_manufacturing
from forma.services.mesh_editing import CutPlane,cut_glb
from forma.services.lattice_manufacturing import mesh_from_glb
ROOT=Path(__file__).parent
src=(ROOT.parent/'lattice-demo'/'source.glb').read_bytes();scale=20
(ROOT/'source.glb').write_bytes(src)
recipes={'sealed':LatticeOptions(period_mm=16,voxel_mm=1,skin_mm=3),'automatic':LatticeOptions(period_mm=16,voxel_mm=1,skin_mm=3,auto_drain=AutoDrain(diameter_mm=6))}
reports={};checks={};analyses={'source':analyze_manufacturing(src,scale,AnalysisOptions(section_axis='y',section_mm=0))}
for name,opts in recipes.items():
    zdata=export_lattice(src,scale,opts);(ROOT/(name+'-kit.zip')).write_bytes(zdata)
    with ZipFile(BytesIO(zdata)) as z:
        assert z.testzip() is None
        reports[name]=json.loads(z.read('report.json'))
        for ext in ('glb','stl','3mf'):(ROOT/(name+'.'+ext)).write_bytes(z.read('lattice.'+ext))
    data=(ROOT/(name+'.glb')).read_bytes();analyses[name]=analyze_manufacturing(data,scale,AnalysisOptions(section_axis='y',section_mm=0))
    _,section,_=cut_glb(data,CutPlane(normal=(0,1,0),offset=.017));(ROOT/(name+'-section.glb')).write_bytes(section)
    mesh_from_glb(section,scale).export(ROOT/(name+'-section.stl'))
    for suffix in ('.stl','.3mf','-section.stl'):
        m=trimesh.load(ROOT/(name+suffix),force='mesh');assert m.is_volume
        if suffix!='-section.stl':assert abs(m.volume-reports[name]['material_volume_mm3'])<=max(.01,m.volume*1e-5)
        checks[name+suffix]={'faces':len(m.faces),'volume_mm3':float(m.volume)}
    for suffix in ('.glb','-section.glb'):
        sc=trimesh.load(ROOT/(name+suffix),force='scene');assert sc.geometry;checks[name+suffix]={'meshes':len(sc.geometry),'faces':sum(len(m.faces) for m in sc.geometry.values())}
(ROOT/'recipes.json').write_text(json.dumps({k:o.model_dump() for k,o in recipes.items()},indent=2))
(ROOT/'report.json').write_text(json.dumps(dict(reports=reports,analyses=analyses,reimport=checks),indent=2,allow_nan=False))
print(json.dumps({k:{'removed_fraction':r['removed_fraction'],'removed_mm3':r['removed_mm3'],'material_volume_mm3':r['material_volume_mm3'],'closed_void_components':r['closed_void_components'],'automatic_drainage':r.get('automatic_drainage')} for k,r in reports.items()},indent=2))
print(json.dumps({k:{'thickness':r['thickness'],'support':r['support'],'closed_voids':r['closed_voids'],'section_coordinate_mm':r['section']['coordinate_mm'],'raster_phase':r['raster_phase'],'voxelization_error_fraction':r['voxelization_error_fraction']} for k,r in analyses.items()},indent=2));print(checks)
