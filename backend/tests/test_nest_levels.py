import pytest
from forma.domain.nest import NestSettings
from forma.cad.nest import NestKernel
from forma.cad.access import AccessKernel as A
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project


def level(**kw):
    return dict(center=(0,0),width=20,length=12,rise=4,ramp_side='left',ramp_length=12)|kw


def settings(**kw):
    return NestSettings(**(dict(width=120,length=90,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0)|kw))


def shape(s):
    body=A.shape(NestKernel.generate(s)[0][0]);assert body.isValid() and len(body.Solids())==1
    return body

@pytest.mark.parametrize('side',['none','left','right','top','bottom'])
def test_volume(side):
    a=shape(settings());b=shape(settings(floor_levels=[level(ramp_side=side)]))
    expected=20*12*4+(0 if side=='none' else 12*4*(12 if side in ('left','right') else 20)/2)
    assert b.Volume()-a.Volume()==pytest.approx(expected,abs=1e-4)

@pytest.mark.parametrize('zones,extra', [([level(center=(55,0))],{}),([level(rise=15,ramp_length=10)],{}),([level(),level(center=(4,0))],{}),([level(rise=24,ramp_side='none')],{}),([level()],{'chambers':2}),([level(center=(0,35),length=12)],{'screw_style':'boss','screw_count':1}),([level(center=(-42,0))],{'left_enabled':True})])
def test_reject(zones,extra):
    with pytest.raises(ValueError):shape(settings(floor_levels=zones,**extra))

def test_class_roundtrip_and_frame():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    s=settings(floor_levels=[level()],lid_mode='frame',panel_inset=10,frame_width=14)
    C=cad.define_assembly_generator('Levels','modular_nest',**s.model_dump(mode='json',exclude={'kind'}));a=C(name='A');ids=[p.id for p in a.parts]
    a.update(height=30)
    assert [p.id for p in a.parts]==ids and 'floor_levels' not in a.parameters
    p=Project.model_validate(bridge.export()['project']);assert p.model_dump(mode='json')

def test_legacy_recipe_unchanged():
    a=shape(settings());b=shape(settings(floor_levels=[]))
    assert a.Volume()==pytest.approx(b.Volume(),abs=1e-8)
    assert a.cut(b).Volume()<1e-6 and b.cut(a).Volume()<1e-6


def test_frame_minimum_height():
    with pytest.raises(ValueError,match='altezza libera'):
        shape(settings(lid_mode='frame',floor_levels=[level(rise=20,ramp_side='none')]))
