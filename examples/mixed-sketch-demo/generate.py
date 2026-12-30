"""Run from the repository with PYTHONPATH=backend and installed dependencies."""
from pathlib import Path
import json
from forma.cad.bpy_bridge import Bridge
from forma.services.cad import CadService
from forma.domain.models import Project
from example import build, resize

out=Path(__file__).resolve().parent
cad=Bridge([], '').install()['cad'];service=CadService();results={}
body=build(cad)
for label in ('before','after'):
    if label=='after':body=resize(cad,body)
    p=Project(name='Mixed sketch demo',cad_objects=[body.d]);r=cad.measure(body)
    results[label]={'volume_mm3':r['volume_mm3'],'surface_mm2':r['surface_mm2'],'bounds_mm':r['bounds_mm'],'body_id':body.id,'solver':cad.solve_mixed_sketch(body.d['timeline']['profile'])}
    (out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(service.export(p.cad_objects,[body.id],fmt,p))
(out/'results.json').write_text(json.dumps(results,indent=2))
