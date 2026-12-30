"""Run from the repository with PYTHONPATH=backend; no live provider call.
Independent real CAD/ECAD and organic examples, followed by a derived print job.
The draft JSON is authored by hand, not represented as a live LLM output.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from zipfile import ZipFile
import json
import cadquery as cq
import trimesh
from forma.domain.models import Project
from forma.services.catalog import ComponentCatalog
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.services.document_context import DocumentContextService
from forma.services.assistant import ProjectAssistantService
from forma.services.organic_assets import OrganicArchive
from forma.services.unified_designer import UnifiedDesigner,UnifiedContext,UnifiedDraft,BindRequest,ReviewRequest,ExecuteRequest
from forma.services.organic_enclosure import OrganicEnclosureRequest
from forma.services.mesh_editing import CutPlane,cut_glb
from forma.services.lattice_manufacturing import mesh_from_glb
from forma.llm.registry import ProviderRegistry
ROOT=Path(__file__).parent
checks={};records=[]

def save(name,obj):
    if hasattr(obj,'model_dump'):obj=obj.model_dump(mode='json')
    (ROOT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False))

with TemporaryDirectory() as tmp:
    cad=CadService();assembly=AssemblyService(CircuitService(),cad);registry=ProviderRegistry()
    assistant=ProjectAssistantService(DocumentContextService(),registry,assembly,cad,EnclosureService(assembly.layout))
    store=OrganicArchive(Path(tmp));svc=UnifiedDesigner(assistant,registry,store)
    def run(name,p,instruction,action,asset=None,preview=False):
        c=UnifiedContext(project=p,instruction=instruction,asset_id=asset.id if asset else None)
        d=UnifiedDraft(message=instruction,action=action)
        pr=svc.bind(BindRequest(**c.model_dump(),draft=d));rq=ReviewRequest(**c.model_dump(),proposal=pr);report=svc.review(rq)
        assert not report['blockers'],report['blockers'];e=ExecuteRequest(**rq.model_dump(),review_hash=report['review_hash'],confirmed=True)
        save(name+'-draft.json',d);save(name+'-review.json',report)
        if preview:
            count=len(store.list(p.id));data=svc.preview_mesh(e);assert len(store.list(p.id))==count
            (ROOT/(name+'-preview.glb')).write_bytes(data)
        result=svc.execute(e)
        if isinstance(result,bytes):
            (ROOT/(name+'-kit.zip')).write_bytes(result)
            with ZipFile(BytesIO(result)) as z:
                assert z.testzip() is None
                for f in z.namelist():
                    if f.endswith(('.stl','.3mf','.step')):
                        path=ROOT/(name+'-'+f);path.write_bytes(z.read(f))
                        if path.suffix=='.step':
                            sh=cq.importers.importStep(str(path)).val();assert sh.isValid() and sh.Solids();checks[path.name]={'volume_mm3':sh.Volume()}
                        else:
                            m=trimesh.load(path,force='mesh');assert m.is_volume;checks[path.name]={'volume_mm3':float(m.volume),'faces':len(m.faces),'bounds_mm':m.bounds.tolist()}
        elif result['output']=='asset':
            ref,geometry=store.read(p.id,result['asset'].id);assert ref.parent_id==asset.id
            if preview:assert geometry==data
            (ROOT/(name+'.glb')).write_bytes(geometry);save(name+'-asset.json',ref)
            m=mesh_from_glb(geometry,ref.mm_per_unit);assert m.is_volume;checks[name+'.glb']={'volume_mm3':float(m.volume),'faces':len(m.faces),'texture_preserved':report['report'].get('texture_preserved',report['report'].get('cavity',{}).get('texture_preserved'))}
        elif result['output']=='project':save(name+'-project.json',result['project'])
        records.append(dict(name=name,kind=report['kind'],output=report['output'],review_hash=report['review_hash'],source_asset_id=asset.id if asset else None,derived_asset_id=result['asset'].id if isinstance(result,dict) and result['output']=='asset' else None,model=pr.model,provider_called=False))
        print(name,report['kind'],report['output'],flush=True)
        return result,report
    # 1. CAD and ECAD project edits on the same snapshot, using measured demo dimensions.
    project=ComponentCatalog().demo();save('ecad-original-project.json',project)
    patch={'kind':'project_patch','options':{'message':'Riposiziona U2 e rigenera il case','operations':[{'kind':'move_instance','instance_id':project.instances[1].id,'x':22,'y':5,'rotation':90},{'kind':'set_enclosure','changes':{'wall':2.2}},{'kind':'generate_enclosure'}]}}
    out,r=run('ecad-cad',project,'Sposta U2 a X22 Y5 mm e 90 gradi; parete case 2,2 mm; rigenera.',patch);changed=out['project'];assert not project.cad_objects and len(changed.cad_objects)==2
    for i,ob in enumerate(changed.cad_objects):
        for fmt in ('stl','step'):
            path=ROOT/f'ecad-case-{i+1}.{fmt}';path.write_bytes(cad.export(changed.cad_objects,[ob['id']],fmt,changed))
            if fmt=='step':
                sh=cq.importers.importStep(str(path)).val();assert sh.isValid() and sh.Solids();checks[path.name]={'volume_mm3':sh.Volume()}
            else:
                m=trimesh.load(path,force='mesh');assert m.is_volume;checks[path.name]={'volume_mm3':float(m.volume),'faces':len(m.faces)}
    # 2. Organic/ECAD bridge uses an independent, existing validated hybrid recipe.
    q=OrganicEnclosureRequest.model_validate_json((ROOT.parent/'organic-enclosure-demo'/'kit'/'recipe.json').read_text());save('hybrid-project.json',q.project)
    src=(ROOT.parent/'mesh-planar-edit-demo'/'original.glb').read_bytes();(ROOT/'hybrid-source.glb').write_bytes(src);ref=store.add(q.project.id,src,name='Forma organica per ECAD',mm_per_unit=70)
    # The unified action archives the complete cavity, not the lid/body kit.
    out,r=run('organic-enclosure',q.project,'Usa la ricetta ibrida confermata e crea il vano con posa dichiarata.',{'kind':'organic_enclosure','recipe':q.recipe.model_dump(),'settings':q.settings.model_dump(),'placement':q.placement.model_dump()},ref,True)
    # 3. Fluidic CAD kit independent of the organic enclosure.
    run('bent-tube',changed,'Tubo: Ø interno 4 mm, parete 2 mm, raggio 10 mm, punti 0/0/0, 30/0/0, 30/30/0.',{'kind':'bent_tube','options':{'points_mm':[[0,0,0],[30,0,0],[30,30,0]],'inner_diameter_mm':4,'wall_mm':2,'bend_radius_mm':10,'separation_mm':2}})
    # 4. Organic lattice -> read-only analysis -> oriented print kit; each separately approved.
    src=(ROOT.parent/'manufacturing-optimization-demo'/'source.glb').read_bytes();(ROOT/'lattice-source.glb').write_bytes(src);ref=store.add(changed.id,src,name='Forma organica per TPMS',mm_per_unit=20)
    opts=json.loads((ROOT.parent/'manufacturing-analysis-demo'/'recipes.json').read_text())['automatic']
    out,r=run('lattice',changed,'Gyroid periodo 16 mm, voxel 1 mm, pelle 3 mm, drenaggi automatici Ø6 mm, usa ricetta confermata.',{'kind':'lattice','options':opts},ref,True);child=out['asset'];assert store.read(changed.id,ref.id)[1]==src
    _,section,_=cut_glb((ROOT/'lattice.glb').read_bytes(),CutPlane(normal=(0,1,0),offset=.017));(ROOT/'lattice-section.glb').write_bytes(section);assert mesh_from_glb(section,20).is_volume
    checks['lattice-section.glb']={'volume_mm3':float(mesh_from_glb(section,20).volume)}
    run('analysis',changed,'Analizza la mesh derivata a voxel 1 mm, spessore soglia 3 mm, orientamento +Z.',{'kind':'manufacturing_analysis','options':{'voxel_mm':1,'minimum_thickness_mm':3,'build_axis':'+z'}},child)
    run('print-job',changed,'Orienta il derivato su -X, piatto 220 x 220 x 250 mm, margine 5 mm, ugello .4, strato .2, PETG.',{'kind':'print_job','options':{'build_axis':'-x','bed_mm':[220,220,250],'edge_margin_mm':5,'nozzle_mm':.4,'layer_mm':.2,'material':'PETG'}},child)
    save('workflow.json',{'records':records,'reimport':checks,'provider_called':False,'originals_unchanged':True})
print(json.dumps({'actions':len(records),'reimported':len(checks),'records':records},indent=2),flush=True)
