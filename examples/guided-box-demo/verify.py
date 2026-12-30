"""Generate and reimport real independent box kits; no provider or project writes."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import json
import cadquery as cq
import trimesh
from forma.domain.models import Project
from forma.domain.mechanical import BoxClosureSettings
from forma.services.mechanical import MechanicalService
from forma.services.cad import CadService
from forma.cad.geometry import solid
ROOT=Path(__file__).parent
recipes=json.loads((ROOT/'recipes.json').read_text());cad=CadService();report={}
for recipe in recipes:
    style=recipe['style'];p=Project();before=p.model_dump_json();r=MechanicalService().execute(p,BoxClosureSettings.model_validate(recipe));parts=r.objects;mounted=[{**o,**o['assembly_pose']} for o in parts];shapes=[solid(o,{}, {}) for o in mounted];assert all(x.intersect(y).Volume()<1e-5 for i,x in enumerate(shapes) for y in shapes[i+1:]);assert p.model_dump_json()==before
    item={'warnings':r.warnings,'parts':[],'recipe':recipe}
    for o in parts:
        name=style+'-'+o['mechanical_role'];s=solid(o,{},{});stl=cad.export(parts,[o['id']],'stl');step=cad.export(parts,[o['id']],'step');(ROOT/(name+'.stl')).write_bytes(stl);(ROOT/(name+'.step')).write_bytes(step);m=trimesh.load(BytesIO(stl),file_type='stl',force='mesh');assert m.is_volume and abs(m.bounds[0,2])<.001;assert abs(cq.importers.importStep(str(ROOT/(name+'.step'))).val().Volume()-s.Volume())<.01
        item['parts'].append({'role':o['mechanical_role'],'volume_mm3':s.Volume(),'triangles':len(m.faces),'stl_zmin_mm':float(m.bounds[0,2])})
    with ZipFile(ROOT/(style+'-kit.zip'),'w',ZIP_DEFLATED) as z:
        for o in parts:
            for ext in ['stl','step']:
                f=ROOT/(style+'-'+o['mechanical_role']+'.'+ext);z.write(f,f.name)
        z.writestr('recipe.json',json.dumps(recipe,indent=2));z.writestr('report.json',json.dumps(item,indent=2,ensure_ascii=False))
    with ZipFile(ROOT/(style+'-kit.zip')) as z:assert z.testzip() is None
    report[style]=item
(ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n');print({k:len(v['parts']) for k,v in report.items()});print('18 geometries reimported; all four kits valid; source project unchanged')
