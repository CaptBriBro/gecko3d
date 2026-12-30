from copy import deepcopy
import pytest
from forma.cad.nest import NestKernel
from forma.cad.nest_paths import length, strip
from forma.cad.nest_spline import samples
from forma.domain.nest import SplineWall
from forma.cad.access import AccessKernel
from test_nest_paths import settings, volume
from shapely.geometry import Polygon

def spline(**changes):
    return dict(kind='spline',points=[(-35,-25),(-15,22),(15,-22),(35,25)],thickness=3,entrances=[dict(position=16,width=7,height=5),dict(position=55,width=8,height=6)])|changes

def test_spline_wall_and_openings():
    w=SplineWall.model_validate(spline());span=length(w)
    whole=Polygon(strip(w,0,span,1.5)['points']).area
    cuts=sum(Polygon(strip(w,e.position-e.width/2,e.position+e.width/2,1.5)['points']).area*e.height for e in w.entrances)
    assert volume(settings([spline()]))-volume(settings([]))==pytest.approx(whole*24-cuts,abs=.01)

def test_straight_spline_length():
    w=SplineWall.model_validate(spline(points=[(-30,0),(-10,0),(10,0),(30,0)],entrances=[]));assert length(w)==pytest.approx(60)

@pytest.mark.parametrize('wall',[spline(points=[(0,0),(0,0),(10,0),(20,0)]),spline(points=[(0,0),(20,0),(-20,0),(0,0)]),spline(points=[(0,0),(1,0),(1,1),(0,1)],thickness=8),spline(points=[(60,0),(70,10),(80,20),(90,30)]),spline(entrances=[dict(position=3,width=7,height=5)]),spline(entrances=[dict(position=16,width=7,height=5),dict(position=18,width=7,height=5)])])
def test_invalid_spline(wall):
    with pytest.raises(ValueError):NestKernel.generate(settings([wall]))

def test_spline_recipe_roundtrip():
    s=settings([spline()]);assert settings([spline()]).model_dump()==type(s).model_validate_json(s.model_dump_json()).model_dump()
