"""Generate and verify two configurable flange kits. Run from repository root with PYTHONPATH=backend."""
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.closures import ClosureKernel
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.models import Project
from forma.services.cad import CadService
out=Path(__file__).resolve().parent
svc=CadService();results={}
for label,values in [('six',{}),('eight',dict(width=80,length=55,flange_front_count=3,flange_back_count=3,flange_left_count=1,flange_right_count=1,flange_x=10,flange_y=10,flange_edge_distance=5))]:
    p=Project(name='Flanged enclosure '+label);bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad']
    settings=dict(style='flange',layout='assembly',**values)
    cad.box_closure(**settings);p=Project.model_validate(bridge.export()['project']);(out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    spec=BoxClosureSettings(**settings);info=dict(settings=spec.model_dump(mode='json'),hole_centres=ClosureKernel.flange_positions(spec),parts={})
    for o in p.cad_objects:
        role=o['mechanical_role'];m=svc.measure(p.cad_objects,o['id'])
        for fmt in ('step','stl'):(out/f'{label}-{role}.{fmt}').write_bytes(svc.export(p.cad_objects,[o['id']],fmt,p))
        shape=cq.importers.importStep(str(out/f'{label}-{role}.step')).val();assert shape.isValid() and abs(shape.Volume()-m['volume_mm3'])<1e-5
        info['parts'][role]=dict(volume_mm3=m['volume_mm3'],step_volume_mm3=shape.Volume())
    results[label]=info
(out/'results.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
