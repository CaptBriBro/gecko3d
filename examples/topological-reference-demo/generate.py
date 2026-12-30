"""Run from repo root: PYTHONPATH=backend python examples/topological-reference-demo/generate.py"""
from copy import deepcopy
from pathlib import Path
import json
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.parametric import TimelineKernel
from forma.cad.faces import FaceKernel
from forma.domain.face import FaceReference
from forma.services.cad import CadService
from forma.domain.models import Project
from example import build

out=Path(__file__).resolve().parent
bridge=Bridge([], '');cad=bridge.install()['cad'];body=build(cad)
original=deepcopy(bridge.export()['objects'][0]); changed=deepcopy(original)
# Explicit offline edit of a project copy, not a transactional GUI edit.
changed['timeline']['profile']['width']=30
service=CadService(); results={}
for label,obj in [('before',original),('after',changed)]:
    p=Project(name='Planar reference demo',cad_objects=[obj])
    prefix=deepcopy(obj['timeline']); last=prefix['features'].pop()
    ref=FaceReference.model_validate(last['face_reference'])
    prefix_shape=TimelineKernel.build(prefix)
    center=FaceKernel.resolve(prefix_shape,ref).origin.toTuple()
    m=service.measure(p.cad_objects,obj['id'])
    results[label]={'body_id':obj['id'],'width_mm':obj['timeline']['profile']['width'],'anchor_mm':center,'volume_mm3':m['volume_mm3'],'surface_mm2':m['surface_mm2'],'reference':ref.model_dump(mode='json')}
    (out/f'{label}.json').write_text(p.model_dump_json(indent=2))
    for fmt in ('step','stl'):(out/f'{label}.{fmt}').write_bytes(service.export(p.cad_objects,[obj['id']],fmt,p))
    s=cq.importers.importStep(str(out/f'{label}.step')).val()
    results[label].update(step_valid=s.isValid(),step_volume_mm3=s.Volume())
    assert s.isValid() and abs(s.Volume()-m['volume_mm3'])<1e-5
    assert abs(center[0]+5)<1e-6 and abs(center[1])<1e-6 and abs(center[2]-4)<1e-6
(out/'results.json').write_text(json.dumps(results,indent=2))
