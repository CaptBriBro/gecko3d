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
    p=Project(name='Mixed holes demo',cad_objects=[body.d]);r=cad.measure(body)
    results[label]={'volume_mm3':r['volume_mm3'],'surface_mm2':r['surface_mm2'],'bounds_mm':r['bounds_mm'],'body_id':body.id,'solver':cad.solve_mixed_sketch(body.d['timeline']['profile'])}
    (out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(service.export(p.cad_objects,[body.id],fmt,p))
(out/'results.json').write_text(json.dumps(results,indent=2))
import cadquery as cq
for label,row in results.items():
    shape=cq.importers.importStep(str(out/f'{label}.step')).val()
    row['step_valid']=shape.isValid();row['step_volume_mm3']=shape.Volume()
    assert row['step_valid'] and abs(row['step_volume_mm3']-row['volume_mm3'])<1e-5
(out/'results.json').write_text(json.dumps(results,indent=2))
