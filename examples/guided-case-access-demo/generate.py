"""Local CAD demo, using previous three-component example; no remote calls."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json
import cadquery as cq
import trimesh
from forma.domain.models import Project
from forma.services.guided_case_access import GuidedCaseRequest,Access,generate_accesses
from forma.services.enclosure import EnclosureService
from forma.services.cad import CadService
from forma.cad.geometry import solid
ROOT=Path(__file__).parent
p=Project.model_validate_json((ROOT.parent/'guided-integration-demo'/'case-lip.json').read_text());p.enclosure.headroom=8
before=p.model_dump_json();accesses=[Access(side='back',shape='rectangle',offset_mm=-8,bottom_mm=7,width_mm=6,height_mm=4),Access(side='back',shape='circle',offset_mm=8,bottom_mm=7,width_mm=5,height_mm=5)]
c=GuidedCaseRequest(project=p,accesses=accesses);r=generate_accesses(c,EnclosureService());cad=CadService();parts=r['objects'];assert not cad.mesh(parts)['errors'];assert p.model_dump_json()==before
report={k:v for k,v in r.items() if k!='objects'};report['components']=len(p.instances);report['parts']=[]
for o in parts:
    role=o['generated_role'];s=solid(o,{x['id']:x for x in parts},{});assert s.isValid() and len(s.Solids())==1
    for fmt in ('stl','step'):(ROOT/f'{role}.{fmt}').write_bytes(cad.export(parts,[o['id']],fmt))
    m=trimesh.load(ROOT/f'{role}.stl',force='mesh');assert m.is_volume
    exact=cq.importers.importStep(str(ROOT/f'{role}.step')).val();assert abs(exact.Volume()-s.Volume())<.01
    report['parts'].append({'role':role,'volume_mm3':s.Volume(),'triangles':len(m.faces)})
(ROOT/'request.json').write_text(c.model_dump_json(indent=2));(ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False));(ROOT/'objects.json').write_text(json.dumps(parts,indent=2,ensure_ascii=False))
with ZipFile(ROOT/'case-kit.zip','w',ZIP_DEFLATED) as z:
    for name in ('body.step','body.stl','lid.step','lid.stl','request.json','report.json','objects.json'):z.write(ROOT/name,name)
with ZipFile(ROOT/'case-kit.zip') as z:assert z.testzip() is None
print(json.dumps(report,indent=2,ensure_ascii=False))
