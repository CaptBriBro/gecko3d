"""Reproducible example, ideal RLC only, from the canonical project."""
from pathlib import Path
import json, math
from forma.domain.models import Project
from forma.domain.spice import SpiceRecipe
from forma.services.spice_simulation import simulate_spice
base=Path(__file__).parent
p=Project.model_validate_json((base.parent/'manufacturing-dc-demo'/'dc-project.json').read_text())
r=json.loads((base.parent/'manufacturing-dc-demo'/'dc-recipe.json').read_text())
# Label the reused bipoles for the new examples without altering the original project.
for inst in p.instances:
    if inst.id=='R2':inst.label='C1/L1 (modello esplicito)'
(base/'project.json').write_text(p.model_dump_json(indent=2))
for kind in ['capacitor','inductor']:
    for analysis in ['ac','transient']:
        recipe=SpiceRecipe.model_validate({**r,'analysis':analysis,'f_start':10,'f_stop':2000,'steps':200,'dt':1e-5})
        for e in recipe.elements:
            if e.instance_id=='V1':e.ac_magnitude=1
            if e.instance_id=='R2':e.kind=kind;e.value=1e-6 if kind=='capacitor' else 1
        report=simulate_spice(p,recipe);name=('rc' if kind=='capacitor' else 'rl')+'-'+analysis
        (base/(name+'-recipe.json')).write_text(recipe.model_dump_json(indent=2));(base/(name+'-report.json')).write_text(json.dumps(report,indent=2,ensure_ascii=False));(base/(name+'.cir')).write_text(report['spice'])
        print(name,len(report['samples']),report['residual'])
