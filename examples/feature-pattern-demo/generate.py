"""Run from the root using PYTHONPATH=backend with real dependencies installed."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.services.cad import CadService
from forma.domain.models import Project
from example import build,resize

out=Path(__file__).resolve().parent
bridge=Bridge([], '',Project(name='Associative pattern demo').model_dump(mode='json'))
cad=bridge.install()['cad'];service=CadService();results={};body=build(cad)
for label in ('before','after'):
    if label=='after':body=resize(body)
    p=Project.model_validate(bridge.export()['project']);r=cad.measure(body)
    row=dict(diameter_mm=body.parameters['diameter'],count=3,volume_mm3=r['volume_mm3'],surface_mm2=r['surface_mm2'],bounds_mm=r['bounds_mm'],body_id=body.id,source_id='seed')
    (out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(service.export(p.cad_objects,[body.id],fmt,p))
    imported=cq.importers.importStep(str(out/f'{label}.step')).val()
    row['step_volume_mm3']=imported.Volume();row['step_valid']=imported.isValid()
    assert row['step_valid'] and abs(row['step_volume_mm3']-row['volume_mm3'])<1e-5
    results[label]=row
(out/'results.json').write_text(json.dumps(results,indent=2))
