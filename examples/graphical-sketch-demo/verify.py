"""Validate frontend-generated sketch with the real geometry kernel and export."""
import json, math
from pathlib import Path
import cadquery as cq
from forma.cad.mixed_sketch import solve_mixed
from forma.cad.parametric import TimelineKernel

root = Path(__file__).parent
p = json.loads((root / 'profile.json').read_text())
r = solve_mixed(p)
s = TimelineKernel.build(dict(profile=p, height=2))
assert s.isValid() and abs(s.Volume()-2*(100+21*math.pi))<1e-6
cq.exporters.export(s, str(root/'sample.step'))
cq.exporters.export(s, str(root/'sample.stl'))
reimported = cq.importers.importStep(str(root/'sample.step')).val()
assert reimported.isValid() and abs(s.Volume()-reimported.Volume())<1e-6
result = dict(volume_mm3=s.Volume(), step_volume_mm3=reimported.Volume(), degrees_of_freedom=r.degrees_of_freedom, max_residual=r.max_residual, valid=True)
(root/'results.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result))
