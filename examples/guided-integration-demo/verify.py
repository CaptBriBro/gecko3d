"""Actual local geometry and a simulated selection. Run PYTHONPATH=backend:backend/tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from hashlib import sha256
import json
import cadquery as cq
import trimesh
import numpy as np
from forma.domain.models import Project
from forma.services.enclosure import EnclosureService
from forma.services.cad import CadService
from forma.services.electronics import CircuitService
from forma.services.assembly import AssemblyService
from forma.cad.geometry import solid
from forma.services.catalog import ComponentCatalog
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import UnifiedDesigner
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowRequest,WorkflowSourcePreview,WorkflowExport
from test_assistant import service
from test_mesh_editing import cube
ROOT=Path(__file__).parent
load=lambda name:json.loads((ROOT/name).read_text());write=lambda name,obj:(ROOT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
report={};cad=CadService();circuits=CircuitService()
for style in ['flat','lip']:
    p=Project.model_validate(load('case-'+style+'.json'));before=p.model_dump_json();ref=AssemblyService(circuits,cad).preview(p)
    assert not ref['errors'] and not any(i['severity']=='error' for i in ref['layout']['issues']) and not any(w['severity']=='error' for w in ref['circuit']['warnings'])
    r=EnclosureService().generate(p);parts=r['objects'];byid={o['id']:o for o in parts};meshes=cad.mesh(parts);assert not meshes['errors'];assert p.model_dump_json()==before
    item={'dimensions_mm':r['dimensions_mm'],'components':len(p.instances),'nets':len(p.nets),'parts':[],'warnings':r['warnings']};names=[]
    for o in parts:
        name=style+'-'+o['generated_role'];s=solid(o,byid,{});assert s.Volume()>0
        for fmt in ['stl','step']:
            file=ROOT/(name+'.'+fmt);file.write_bytes(cad.export(parts,[o['id']],fmt));names.append(file)
        mesh=trimesh.load(ROOT/(name+'.stl'),force='mesh');assert mesh.is_volume
        exact=cq.importers.importStep(str(ROOT/(name+'.step'))).val();assert abs(exact.Volume()-s.Volume())<.01
        item['parts'].append({'role':o['generated_role'],'volume_mm3':s.Volume(),'triangles':len(mesh.faces)})
    with ZipFile(ROOT/(style+'-kit.zip'),'w',ZIP_DEFLATED) as z:
        for f in names:z.write(f,f.name)
        z.writestr('report.json',json.dumps(item,indent=2,ensure_ascii=False));z.writestr('project.json',before)
    with ZipFile(ROOT/(style+'-kit.zip')) as z:assert z.testzip() is None
    if style=='lip':
        scene=trimesh.Scene();body=next(o for o in parts if o['generated_role']=='body');all_mesh=[m for m in meshes['meshes'] if m['id']==body['id']]+ref['meshes'];count=0
        for m in all_mesh:
            if not m.get('vertices') or not m.get('triangles'):continue
            mesh=trimesh.Trimesh(vertices=m['vertices'],faces=m['triangles'],process=False);color=m['color'].lstrip('#');mesh.visual.face_colors=[int(color[i:i+2],16) for i in (0,2,4)]+[255];scene.add_geometry(mesh,node_name=f'part{count}',geom_name=f'part{count}');count+=1
        scene.apply_scale(.001);raw=scene.export(file_type='glb');(ROOT/'open-reference.glb').write_bytes(raw);re=trimesh.load(BytesIO(raw),file_type='glb',force='scene');assert len(re.geometry)==count and np.allclose(re.bounds,scene.bounds,atol=1e-6);item['reference_meshes']=count
    report[style]=item
with TemporaryDirectory() as td:
    p=ComponentCatalog().demo();a=OrganicArchive(Path(td));raw=cube();root=a.add(p.id,raw,name='Example cube',mm_per_unit=20);old=service();w=UnifiedWorkflow(UnifiedDesigner(old,old.providers,a));t=load('template.json');c=WorkflowRequest(project=p,instruction=t['instruction'],asset_id=root.id,plan=t['plan'])
    def approve(c):
        r=w.review(c);assert not r['next']['review']['blockers'];return c.model_copy(update={'approved':[*c.approved,r['next']['approval_hash']]}),r
    c1,_=approve(c);mesh=w.source_preview(WorkflowSourcePreview(**c1.model_dump(),target_id='grid'));binding={'sha256':sha256(mesh).hexdigest(),'mm_per_unit':20};t['plan']['steps'][1].update(action=load('pick.json')['action'],surface_source=binding);write('bound-plan.json',t['plan']);c=WorkflowRequest(project=p,instruction=t['instruction'],asset_id=root.id,plan=t['plan']);c1,_=approve(c);assert w.source_preview(WorkflowSourcePreview(**c1.model_dump(),target_id='grid'))==mesh;c2,r=approve(c1);assert r['next']['review']['report']['holes']==9
    kit=w.export(WorkflowExport(**c2.model_dump(),confirmed=True));(ROOT/'grid-workflow.zip').write_bytes(kit)
    with ZipFile(BytesIO(kit)) as z:
        assert z.testzip() is None
        for n,path in [('source.glb','inputs/source.glb'),('shell.glb','steps/shell/model.glb'),('grid.glb','steps/grid/model.glb')]:
            b=z.read(path);(ROOT/n).write_bytes(b);m=trimesh.load(BytesIO(b),file_type='glb',force='mesh');assert m.is_volume
    assert len(a.list(p.id))==1 and a.read(p.id,root.id)[1]==raw
    report['grid']={'surface_source':binding,'pick_simulated':True,'report':r['next']['review']['report'],'original_unchanged':True}
write('report.json',report);print('8 STEP/STL reimportati; 3 GLB solidi e 1 scena di riferimento; griglia:',report['grid']['report']['holes'],'fori');print('Dimensioni case:',{k:report[k]['dimensions_mm'] for k in ['flat','lip']})
