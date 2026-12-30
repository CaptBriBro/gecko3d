"""Run from repo root with PYTHONPATH=backend. Local explicit reviewed workflow."""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
import json
from hashlib import sha256
import cadquery as cq
import trimesh
from forma.services.catalog import ComponentCatalog
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.services.document_context import DocumentContextService
from forma.services.assistant import ProjectAssistantService
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import UnifiedDesigner
from forma.services.unified_workflow import UnifiedWorkflow,WorkflowPlan,WorkflowRequest,WorkflowPreview,WorkflowExport
from forma.services.mesh_editing import CutPlane,cut_glb
from forma.services.lattice_manufacturing import mesh_from_glb
from forma.services.history import ProjectFingerprint
from forma.domain.models import Project
from forma.llm.registry import ProviderRegistry
ROOT=Path(__file__).parent

def write(name,value):
    p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(value,bytes):p.write_bytes(value)
    else:p.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False))
    return p

with TemporaryDirectory() as tmp:
    cad=CadService();assembly=AssemblyService(CircuitService(),cad);providers=ProviderRegistry();assistant=ProjectAssistantService(DocumentContextService(),providers,assembly,cad,EnclosureService(assembly.layout));store=OrganicArchive(Path(tmp));w=UnifiedWorkflow(UnifiedDesigner(assistant,providers,store))
    p=ComponentCatalog().demo();original_hash=ProjectFingerprint.base(p)
    src=(ROOT.parent/'unified-designer-demo'/'lattice-source.glb').read_bytes();a=store.add(p.id,src,name='Forma organica TPMS',mm_per_unit=20)
    opts=json.loads((ROOT.parent/'manufacturing-analysis-demo'/'recipes.json').read_text())['automatic']
    plan=WorkflowPlan.model_validate({'message':'Progetto CAD/ECAD aggiornato, alleggerimento organico e produzione, con ramo fluidico separato','steps':[
        {'id':'cad','title':'Riposiziona U2 e rigenera il case','action':{'kind':'project_patch','options':{'message':'Riposiziona U2 e rigenera case','operations':[{'kind':'move_instance','instance_id':p.instances[1].id,'x':22,'y':5,'rotation':90},{'kind':'set_enclosure','changes':{'wall':2.2}},{'kind':'generate_enclosure'}]}}},
        {'id':'lattice','title':'Reticolo Gyroid drenato','project_from':'cad','asset_from':'root','action':{'kind':'lattice','options':opts}},
        {'id':'analysis','title':'Analisi non distruttiva','project_from':'cad','asset_from':'lattice','action':{'kind':'manufacturing_analysis','options':{'voxel_mm':1,'minimum_thickness_mm':3,'build_axis':'+z'}}},
        {'id':'print','title':'Prepara 3MF orientato','project_from':'cad','asset_from':'lattice','after':['analysis'],'action':{'kind':'print_job','options':{'build_axis':'-x','bed_mm':[220,220,250],'edge_margin_mm':5,'nozzle_mm':.4,'layer_mm':.2,'material':'PETG'}}},
        {'id':'tube','title':'Tubo curvo indipendente','project_from':'cad','action':{'kind':'bent_tube','options':{'points_mm':[[0,0,0],[30,0,0],[30,30,0]],'inner_diameter_mm':4,'wall_mm':2,'bend_radius_mm':10,'separation_mm':2}}}
    ]})
    c=WorkflowRequest(project=p,instruction='Ricetta manuale verificata: quote dimostrative confermate, senza chiamate provider.',asset_id=a.id,plan=plan)
    write('schema.json',WorkflowPlan.model_json_schema());write('plan.json',plan.model_dump(mode='json'))
    previews={}
    for i in range(len(plan.steps)):
        report=w.review(c);node=report['next'];assert not node['review']['blockers'],node['review']['blockers'];write('review-'+node['id']+'.json',report)
        if node['review']['output']=='asset':previews[node['id']]=w.preview(WorkflowPreview(**c.model_dump(),review_hash=node['approval_hash']))
        c=c.model_copy(update={'approved':[*c.approved,node['approval_hash']]});print(i+1,node['id'],node['review']['output'],flush=True)
    end=w.review(c);assert end['complete'];kit=w.export(WorkflowExport(**c.model_dump(),confirmed=True));write('workflow-kit.zip',kit)
    assert len(store.list(p.id))==1 and store.read(p.id,a.id)[1]==src and ProjectFingerprint.base(p)==original_hash
    with ZipFile(BytesIO(kit)) as z:
        assert z.testzip() is None and z.read('inputs/source.glb')==src and z.read('steps/lattice/model.glb')==previews['lattice']
        manifest=json.loads(z.read('manifest.json'));write('manifest.json',manifest)
        assert manifest['completed'][2]['source_sha256']==manifest['completed'][3]['source_sha256']==manifest['completed'][1]['output_asset']['sha256']
        changed=Project.model_validate_json(z.read('steps/cad/project.json'));assert changed.instances[1].x==22 and changed.enclosure.wall==2.2 and len(changed.cad_objects)==2
        for f in ('inputs/source.glb','steps/lattice/model.glb','steps/cad/project.json'):write(Path(f).name,z.read(f))
        for name in ('print','tube'):
            with ZipFile(BytesIO(z.read('steps/'+name+'/kit.zip'))) as inner:
                assert inner.testzip() is None
                for f in inner.namelist():
                    if f.endswith(('.stl','.step','.3mf')):write(name+'-'+f,inner.read(f))
    for i,ob in enumerate(changed.cad_objects):
        for fmt in ('stl','step'):write(f'case-{i+1}.{fmt}',cad.export(changed.cad_objects,[ob['id']],fmt,changed))
    _,section,_=cut_glb(previews['lattice'],CutPlane(normal=(0,1,0),offset=.017));write('lattice-section.glb',section)
    checks={}
    for f in sorted(ROOT.iterdir()):
        if f.suffix=='.step':
            sh=cq.importers.importStep(str(f)).val();assert sh.isValid() and sh.Solids();checks[f.name]={'volume_mm3':sh.Volume()}
        elif f.suffix in ('.glb','.stl','.3mf'):
            m=mesh_from_glb(f.read_bytes(),20) if f.suffix=='.glb' else trimesh.load(f,force='mesh');assert m.is_volume;checks[f.name]={'volume_mm3':float(m.volume),'faces':len(m.faces),'bounds_mm':m.bounds.tolist()}
    write('verification.json',{'reimport':checks,'originals_unchanged':True,'provider_called':False,'asset_count':len(store.list(p.id)),'kit_sha256':sha256(kit).hexdigest()})
    print(json.dumps({'nodes':len(end['completed']),'reimported':len(checks),'kit_bytes':len(kit),'checks':checks},indent=2),flush=True)
