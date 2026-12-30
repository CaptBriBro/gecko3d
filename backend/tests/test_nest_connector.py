import math
import pytest
from forma.domain.nest import NestSettings
from forma.domain.nest_connector import NestConnectorSettings
from forma.cad.nest_connector import generate,plan
from forma.cad.access import AccessKernel as A
from forma.cad.nest import NestKernel
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project


def settings(**kw):
    return NestSettings(**(dict(width=100,length=110,height=30,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0)|kw))


def rail(side,**kw):return dict(side=side,role='female')|kw


@pytest.mark.parametrize('style',['dovetail','rectangular'])
def test_key_exact_volume(style):
    s=NestConnectorSettings(style=style)
    sh=A.shape(generate(s)[0][0]);assert sh.isValid() and len(sh.Solids())==1
    expected=(s.width*(2*s.depth+s.clearance)+2*s.depth*(s.flare if style=='dovetail' else 0))*s.height
    assert sh.Volume()==pytest.approx(expected,abs=1e-6)


@pytest.mark.parametrize('axis,side1,side2,expected',[('x','right','left',[110.25,4,0]),('y','top','bottom',[4,115.25,0])])
def test_different_sizes_offsets(axis,side1,side2,expected):
    a=settings(side_rails=[rail(side1,offset=4)])
    b=settings(width=120,length=120,side_rails=[rail(side2)])
    p=plan(a,b,axis);assert p['offset']==expected
    assert p['keys'][0]['rotation'][2]==(0 if axis=='x' else math.pi/2)
    assert p['insertion_samples']==9 and p['structural_only']


def test_two_keys_with_tunnel():
    a=settings(right_enabled=True,right_open=True,side_rails=[rail('right',offset=y) for y in (-33,33)])
    b=settings(left_enabled=True,left_open=True,side_rails=[rail('left',offset=y) for y in (-33,33)])
    p=plan(a,b);assert not p['structural_only'] and len(p['keys'])==2
    assert p['offset']==[100.25,0,0]


def test_rail_overlaps_tunnel():
    with pytest.raises(ValueError):NestKernel.generate(settings(right_enabled=True,side_rails=[rail('right')]))


@pytest.mark.parametrize('changes',[dict(role='male'),dict(width=12),dict(z=5),dict(style='rectangular'),dict(flare=3)])
def test_incompatible(changes):
    with pytest.raises(ValueError):plan(settings(side_rails=[rail('right')]),settings(side_rails=[rail('left',**changes)]))


def test_one_sided_tunnel():
    with pytest.raises(ValueError,match='un solo modulo'):
        plan(settings(right_enabled=True,side_rails=[rail('right',offset=33)]),settings(side_rails=[rail('left',offset=33)]))


def test_tunnel_misalignment():
    with pytest.raises(ValueError,match='disallineati'):
        plan(settings(right_enabled=True,side_rails=[rail('right',offset=33)]),settings(left_enabled=True,side_rails=[rail('left',offset=30)]))


def test_class_and_command():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    assert len(cad.nest_connector())==1
    Key=cad.define_assembly_generator('Key','nest_connector');a=Key(name='A',location=(40,0,0));ids=[p.id for p in a.parts]
    a.update(height=14,depth=5)
    assert [p.id for p in a.parts]==ids and a.parameters['height']==14
    p=cad.nest_connector_plan(settings(side_rails=[rail('right')]).model_dump(),settings(side_rails=[rail('left')]).model_dump())
    assert len(p['keys'])==1


def test_rectangular_pair():
    p=plan(settings(side_rails=[rail('right',style='rectangular')]),settings(side_rails=[rail('left',style='rectangular')]))
    assert p['keys'][0]['settings']['style']=='rectangular'
