import pytest
from forma.cad.nest import NestKernel as N
from forma.cad.access import AccessKernel as A
from forma.domain.nest import NestSettings as S
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

BASE=dict(width=174,length=87,wall=4.5,chamber_mode='grid',grid_columns=3,grid_rows=2,top_enabled=True,bottom_enabled=True,left_offset=18,right_offset=-18,screw_count=4,opening_width=11,passage_width=9.5,passage_height=6.5)
def cfg(**kw):return S(**{**BASE,**kw})
def features(s,label):return [f for f in N.generate(s)[0][0]['timeline']['features'] if f.get('label')==label]

def test_four_sides_and_grid():
 p,_=N.generate(cfg());assert [x['mechanical_role'] for x in p]==['body','lid','gate_left','gate_right','gate_bottom','gate_top']
 assert all(A.shape(x).isValid() and len(A.shape(x).Solids())==1 for x in p)
 fs=p[0]['timeline']['features'];assert sum(f.get('label')=='Paratia griglia x' for f in fs)==4;assert sum(f.get('label')=='Paratia griglia y' for f in fs)==3
 assert sum(f.get('label')=='Passaggio griglia' for f in fs)==5

def test_custom_edges_and_dimensions():
 s=cfg(grid_x_splits=[.30,.70],grid_y_splits=[.55],grid_edges=[('x',0,0,3,7,5),('y',1,0,0,-1,0),('y',2,0,0,0,0)])
 p,_=N.generate(s);fs=p[0]['timeline']['features'];assert sum(f.get('label')=='Paratia griglia y' for f in fs)==2
 assert any(f.get('label')=='Passaggio griglia' and f['length']==7 and f['height']==pytest.approx(5.02) for f in fs)

def test_disabled_ports():
 p,_=N.generate(cfg(left_enabled=False,right_enabled=False,top_enabled=False,bottom_enabled=False));assert [x['mechanical_role'] for x in p]==['body','lid']

def test_mate_y():
 a=cfg(top_open=True);b=cfg(bottom_open=True,top_enabled=False,width=180,bottom_offset=2)
 assert N.mating_offset(a,b,axis='y')==pytest.approx((-2,87.25,0))

def test_bad_edges():
 for edits in [[('y',3,0,0,8,6)],[('x',0,0,100,8,6)],[('y',0,0,0,-2,0)],[('x',0,0,0,8,6),('x',0,0,0,8,6)]]:
  with pytest.raises(ValueError):N.generate(cfg(grid_edges=edits))

def test_assembly_grid_resize():
 p=Project();b=Bridge([], '',p.model_dump(mode='json'));cad=b.install()['cad'];C=cad.define_assembly_generator('Grid','modular_nest',**BASE);a=C();ids=[x.id for x in a.parts];a.update(width=180);assert [x.id for x in a.parts]==ids
 assert 'grid_edges' not in a.parameters

def test_reject_guide_and_screw_conflicts():
 with pytest.raises(ValueError):N.generate(cfg(left_offset=0))
 with pytest.raises(ValueError):N.generate(cfg(top_offset=26))


def test_feature_budget():
 with pytest.raises(ValueError,match='80 lavorazioni'):N.generate(cfg(grid_columns=8,grid_rows=8,left_enabled=False,right_enabled=False,top_enabled=False,bottom_enabled=False,passage_width=3))
