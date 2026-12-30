from itertools import combinations
import pytest
from forma.cad.tower_nest import generate
from forma.cad.access import AccessKernel as A
from forma.domain.tower_nest import TowerNestSettings
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

def test_tower_parts():
    s=TowerNestSettings();parts,_=generate(s)
    assert [o['mechanical_role'] for o in parts]==['base','tube','core','lid','plug']
    for a,b in combinations(map(A.shape,parts),2):assert a.intersect(b).Volume()<1e-5
    assert len([f for f in parts[2]['timeline']['features'] if f['kind']=='cylinder_cut'])==s.levels

def test_port_disabled():
    assert len(generate(TowerNestSettings(top_port=False))[0])==4

@pytest.mark.parametrize('kw',[dict(levels=16,tube_height=40),dict(passage_offset=5),dict(top_port_x=37),dict(seat_depth=8,base_height=6)])
def test_bad_dimensions(kw):
    with pytest.raises(ValueError):generate(TowerNestSettings(**kw))

def test_class_regeneration():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    C=cad.define_assembly_generator('Tower','tower_nest');a=C(name='A');ids=[p.id for p in a.parts]
    a.update(tube_height=130,levels=8)
    assert [p.id for p in a.parts]==ids
    assert a.parameters['levels']==8

def test_standalone():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    assert len(cad.tower_nest())==5
