"""Independent winding probes of all eight blind pilots on final exported GLBs."""
from pathlib import Path
import json
import numpy as np
from forma.services.organic_seal import _tri
from forma.services.mesh_cavity import _winding
ROOT=Path(__file__).parent
q=json.loads((ROOT/'kit/report.json').read_text());scale=q['mm_per_unit']
tb=_tri((ROOT/'kit/organic-body.glb').read_bytes(),scale);tl=_tri((ROOT/'kit/organic-lid.glb').read_bytes(),scale)
checks=[]
for h in q['pilot_holes']+q['bridge']['pilot_holes']:
    t=tb if h['side'] in ('fixed','lower') else tl;x,y,z=h['center_mm'];d=h['depth_mm'];a=h['pilot_mm']/2
    vals=[_winding(t,(x-d*.5,y,z)),_winding(t,(x-d-.5,y,z)),_winding(t,(x-d*.5,y+a+.5,z))]
    assert np.allclose(vals,[0,1,1],atol=1e-4);checks.append({'side':h['side'],'center_mm':h['center_mm'],'probe_winding':vals})
for h in q['ports']['fastening']['holes']:
    x,y,z=h['center_mm'];d=h['depth_mm'];a=h['pilot_mm']/2
    vals=[_winding(tb,(x,y,z+d*.5)),_winding(tb,(x,y,z+d+.5)),_winding(tb,(x,y+a+.5,z+d*.5))]
    assert np.allclose(vals,[0,1,1],atol=1e-4);checks.append({'side':'port','center_mm':h['center_mm'],'probe_winding':vals})
(ROOT/'pilot-verification.json').write_text(json.dumps(checks,indent=2));print('Piloti indipendentemente verificati:',len(checks))
