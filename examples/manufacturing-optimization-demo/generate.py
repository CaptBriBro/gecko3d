"""Reproducible local demo; run with PYTHONPATH=backend from repository root."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import trimesh
from forma.services.mesh_lattice import LatticeOptions,AutoDrain,ReinforcementZone,export_lattice
from forma.services.manufacturing_optimization import PrintJobOptions,export_print_job
from forma.services.mesh_editing import CutPlane,cut_glb
from forma.services.lattice_manufacturing import mesh_from_glb
ROOT=Path(__file__).parent
src=(ROOT.parent/'lattice-demo'/'source.glb').read_bytes();scale=20;(ROOT/'source.glb').write_bytes(src)
zone=ReinforcementZone(center_mm=(0,0,0),size_mm=(12,12,12),transition_mm=5,threshold_boost=.35)
base=dict(period_mm=16,voxel_mm=1,skin_mm=3)
recipes={'uniform':LatticeOptions(**base),'reinforced':LatticeOptions(**base,reinforcements=[zone]),'final-drained':LatticeOptions(**base,reinforcements=[zone],auto_drain=AutoDrain(),final_target_removed_fraction=.11,target_tolerance=.003,drain_probe_diameter_mm=3)}
reports={};checks={}
for name,o in recipes.items():
    zdata=export_lattice(src,scale,o);(ROOT/(name+'-kit.zip')).write_bytes(zdata)
    with ZipFile(BytesIO(zdata)) as z:
        assert z.testzip() is None
        reports[name]=json.loads(z.read('report.json'))
        for ext in ('glb','stl','3mf'):(ROOT/(name+'.'+ext)).write_bytes(z.read('lattice.'+ext))
    data=(ROOT/(name+'.glb')).read_bytes();_,section,_=cut_glb(data,CutPlane(normal=(0,1,0),offset=.017));(ROOT/(name+'-section.glb')).write_bytes(section)
    for suffix in ('.stl','.3mf'):
        m=trimesh.load(ROOT/(name+suffix),force='mesh');assert m.is_volume and abs(m.volume-reports[name]['material_volume_mm3'])<=max(.01,m.volume*1e-5)
        checks[name+suffix]={'faces':len(m.faces),'volume_mm3':float(m.volume)}
    for suffix in ('.glb','-section.glb'):
        sc=trimesh.load(ROOT/(name+suffix),force='scene');assert sc.geometry;assert mesh_from_glb((ROOT/(name+suffix)).read_bytes(),scale).is_volume
        checks[name+suffix]={'meshes':len(sc.geometry),'faces':sum(len(m.faces) for m in sc.geometry.values())}
    print(name,reports[name]['removed_fraction'],flush=True)
job=PrintJobOptions(build_axis='-x',bed_mm=(220,220,250),material='PETG');zdata=export_print_job((ROOT/'final-drained.glb').read_bytes(),scale,job);(ROOT/'print-job.zip').write_bytes(zdata)
with ZipFile(BytesIO(zdata)) as z:
    assert z.testzip() is None;pr=json.loads(z.read('report.json'))
    for ext in ['3mf','stl']:
        (ROOT/('print.'+ext)).write_bytes(z.read('print.'+ext));m=trimesh.load(ROOT/('print.'+ext),force='mesh');assert m.is_volume;checks['print.'+ext]={'volume_mm3':float(m.volume),'bounds_mm':m.bounds.tolist()}
(ROOT/'recipes.json').write_text(json.dumps({'lattice':{k:v.model_dump() for k,v in recipes.items()},'print_job':job.model_dump()},indent=2));(ROOT/'report.json').write_text(json.dumps(dict(reports=reports,print_job=pr,reimport=checks),indent=2,allow_nan=False))
print(json.dumps({'reports':{k:{'removed_fraction':r['removed_fraction'],'removed_mm3':r['removed_mm3'],'material_volume_mm3':r['material_volume_mm3'],'reinforcement_regions':r.get('reinforcement_regions'),'final_target':r.get('final_target'),'drainage':r.get('drainage')} for k,r in reports.items()},'print_job':pr,'reimport':checks},indent=2))
