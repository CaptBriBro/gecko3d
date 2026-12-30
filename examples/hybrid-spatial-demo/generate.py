"""Synthetic stacked electronics, using the existing hybrid example; no live hardware."""
from pathlib import Path
import sys,json
import cadquery as cq
from forma.domain.hybrid import HybridRecipe
from forma.domain.hybrid_spatial import HybridSpatialSettings
from forma.domain.models import Project
from forma.services.hybrid import route_hybrid
from forma.services.hybrid_spatial import plan_spatial,apply_spatial_case
from forma.cad.geometry import solid
ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT.parent/'hybrid-electronics-demo'))
from generate import make
p,r=make();raw=r.model_dump();raw['placements']=[]
raw['mounts']=[dict(instance_id=i,anchor=dict(board=b,row=row,column=0),anchor_pin='1',lead_diameter=.6) for i,b,row in [('a','BB',0),('b','BB',2),('c','MF',0)]]
q=route_hybrid(p,HybridRecipe.model_validate(raw));assert q['status']=='complete';raw=q['recipe']
raw['boards'][0]['origin']=(0,0,18);raw['boards'][0]['thickness']=8
raw['carriers'][1]['origin']=(38,0,0);raw['boards'][1]['origin']=(56,0,0)
r=HybridRecipe.model_validate(raw)
s=HybridSpatialSettings(supports=[dict(board='BB',x=21,y=4,width=4,length=4,pilot_diameter=1.6,pilot_depth=1,confirmed_hole=True)],openings=[dict(side='back',offset=0,z=8,width=8,height=4)])
report=plan_spatial(p,r,s);print(report['status'],report['diagnostics']);assert report['status']=='complete'
combined=apply_spatial_case(p,r,s,report['snapshot'],confirmed=True)
for n,obj in [('project',p.model_dump(mode='json')),('recipe',r.model_dump(mode='json')),('settings',s.model_dump(mode='json')),('report',report),('case-project',report['case']['cad_project']),('combined-project',combined['project'])]:
 (ROOT/f'{n}.json').write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
rows=report['case']['cad_objects'];byid={o['id']:o for o in rows};cache={};shapes=[];result=[]
for o in rows:
 sh=solid(o,byid,cache);shapes.append(sh);assert sh.isValid() and len(sh.Solids())==1
 name=o['generated_role'];cq.exporters.export(sh,str(ROOT/f'{name}.stl'));cq.exporters.export(sh,str(ROOT/f'{name}.step'));q=cq.importers.importStep(str(ROOT/f'{name}.step')).val();assert q.isValid() and len(q.Solids())==1 and abs(q.Volume()-sh.Volume())/sh.Volume()<1e-5
 result.append(dict(part=name,volume_mm3=sh.Volume(),step_volume_mm3=q.Volume()))
collision=shapes[0].intersect(shapes[1]).Volume();assert collision<1e-5
(ROOT/'cad-verification.json').write_text(json.dumps(dict(parts=result,intersection_mm3=collision),indent=2))
print('Routes',[(e['index'],round(e['length_mm'],2),e['bends']) for e in report['routes']]);print('Outer',report['case']['outer_dimensions'],'CAD',result,'intersection',collision)
