"""Regenerate exact CAD from restored form data; no real browser storage or remote calls."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json
import cadquery as cq
import trimesh
from forma.domain.models import Project
from forma.services.guided_case_access import GuidedCaseRequest,Access,generate_accesses
from forma.services.enclosure import EnclosureService
from forma.services.portable_project import make_copy,CopyProjectRequest
from forma.services.cad import CadService
from forma.cad.geometry import solid
ROOT=Path(__file__).parent
c=GuidedCaseRequest.model_validate_json((ROOT/'restored-request.json').read_text());p=c.project;before=p.model_dump_json();q=make_copy(CopyProjectRequest(project=p,name='Contenitore recuperato',confirmed=True));c=GuidedCaseRequest(project=q,accesses=c.accesses);r=generate_accesses(c,EnclosureService());cad=CadService();parts=r['objects'];assert not cad.mesh(parts)['errors'];assert p.model_dump_json()==before
report={k:v for k,v in r.items() if k!='objects'};report['components']=len(p.instances);report['source_id']=p.id;report['copy_id']=q.id;report['copy_revision']=q.revision;assert q.id!=p.id and q.revision==0;report['parts']=[]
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
