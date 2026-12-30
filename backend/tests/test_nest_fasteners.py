import pytest
from forma.cad.nest import NestKernel as N
from forma.cad.access import AccessKernel as A
from forma.domain.nest import NestSettings as S

BASE=dict(width=174,length=87,wall=4.5,chamber_mode='grid',grid_columns=3,grid_rows=2,top_enabled=False,bottom_enabled=True,left_offset=18,right_offset=-18,screw_count=4,opening_width=11,passage_width=9.5,passage_height=6.5)
def settings(**kw):return S(**{**BASE,**kw})
def test_boss_and_independent_entries():
 s=settings(screw_style='boss',grid_edges=[('x',0,0,9,7,5),('x',1,0,-5,8,6),('y',2,0,12,9,6)])
 p,_=N.generate(s);fs=p[0]['timeline']['features'];ls=p[1]['timeline']['features']
 bosses=[f for f in fs if f.get('label')=='Colonnina vite'];pilots=[f for f in fs if f.get('label')=='Pilota vite'];holes=[f for f in ls if f.get('label')=='Foro coperchio'];assert len(bosses)==len(pilots)==len(holes)==8
 assert [(f['x'],f['y']) for f in bosses]==[(f['x'],f['y']) for f in holes]==[(f['x'],f['y']) for f in pilots]
 assert all(f['diameter']==8 for f in bosses);assert all(f['z']==20 for f in pilots)
 assert all(A.shape(x).isValid() and len(A.shape(x).Solids())==1 for x in p)
 entries=[f for f in fs if f.get('label')=='Passaggio griglia'];assert any(f['y']==pytest.approx(-10.5) and f['length']==7 for f in entries);assert any(f['y']==pytest.approx(-24.5) and f['length']==8 for f in entries);assert any(f['x']==pytest.approx(67) and f['width']==9 for f in entries)

def test_boss_colliding_entry_rejected():
 with pytest.raises(ValueError,match='colonnina e passaggio'):N.generate(settings(screw_style='boss',grid_edges=[('x',1,0,-9,8,6)]))

def test_bad_boss_and_pilot():
 for args in [dict(screw_boss_diameter=3),dict(screw_pilot_depth=25),dict(lid_holes=[(86,0)]),dict(lid_holes=[(0,20),(1,20)])]:
  with pytest.raises(ValueError):N.generate(settings(screw_style='boss',**args))

def test_custom_boss_coordinates():
 p,_=N.generate(settings(screw_style='boss',lid_holes=[(-55,30),(55,30)],screw_boss_diameter=10,screw_pilot_depth=8))
 fs=p[0]['timeline']['features'];assert [(f['x'],f['y'],f['diameter']) for f in fs if f.get('label')=='Colonnina vite']==[(-55,30,10),(55,30,10)]
 assert [(f['x'],f['y']) for f in p[1]['timeline']['features'] if f.get('label')=='Foro coperchio']==[(-55,30),(55,30)]
