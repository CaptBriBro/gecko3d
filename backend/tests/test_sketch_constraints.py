import pytest
from forma.cad.sketch import solve_polygon
from forma.cad.parametric import TimelineKernel
from forma.cad.bpy_bridge import Bridge

POINTS=[(0,0),(9,.3),(10,4),(-.2,5)]
C=[dict(kind='fix',a=0,point=(0,0)),dict(kind='horizontal',a=0),dict(kind='vertical',a=1),dict(kind='horizontal',a=2),dict(kind='vertical',a=3),dict(kind='length',a=0,value=10),dict(kind='length',a=1,value=5)]

def test_rectangle():
    r=solve_polygon(POINTS,C)
    assert r['fully_constrained'] and r['degrees_of_freedom']==0
    for p,q in zip(r['points'],[(0,0),(10,0),(10,5),(0,5)]): assert p==pytest.approx(q,abs=1e-6)

def test_regenerate():
    profile=dict(kind='polygon',points=POINTS,constraints=C)
    assert TimelineKernel.build(dict(profile=profile,height=2)).Volume()==pytest.approx(100)
    profile['constraints']=[dict(c,value=20) if c['kind']=='length' and c['a']==0 else c for c in C]
    assert TimelineKernel.build(dict(profile=profile,height=2)).Volume()==pytest.approx(200)
    assert profile['points']==POINTS

def test_underconstrained():
    assert solve_polygon(POINTS,[C[0]])['degrees_of_freedom']==6

def test_conflict():
    with pytest.raises(ValueError,match='non risolti'):solve_polygon(POINTS,C+[dict(kind='length',a=0,value=20)])

@pytest.mark.parametrize('c',[dict(kind='length',a=9,value=3),dict(kind='fix',a=0,point=(float('nan'),0)),dict(kind='angle',a=0,b=1,value=200),dict(kind='length',a=0,value=0)])
def test_bad(c):
    with pytest.raises(ValueError):solve_polygon(POINTS,[c])

def test_angle_parallel_equal_distance():
    c=[dict(kind='fix',a=0,point=(0,0)),dict(kind='horizontal',a=0),dict(kind='length',a=0,value=5),dict(kind='angle',a=0,b=1,value=90),dict(kind='parallel',a=0,b=2),dict(kind='perpendicular',a=2,b=3),dict(kind='equal',a=0,b=1),dict(kind='distance',a=0,b=2,value=5*2**.5)]
    assert solve_polygon(POINTS,c)['fully_constrained']

def test_advanced_section():
    f=dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=(-5,-2,0),normal=(0,0,1),x_dir=(1,0,0)),profile=dict(kind='polygon',points=POINTS,constraints=C)),height=2)
    assert TimelineKernel.build(dict(profile=dict(kind='rectangle',width=30,length=20),height=2,features=[f])).Volume()==pytest.approx(1100)

def test_python():
    bridge=Bridge([], '');cad=bridge.install()['cad'];assert cad.solve_sketch(POINTS,C)['fully_constrained']
    cad.parametric(dict(kind='polygon',points=POINTS,constraints=C),height=2)
    assert bridge.export()['objects'][0]['timeline']['profile']['constraints']
