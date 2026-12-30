import pytest
from forma.domain.nest import NestSettings
from forma.cad.nest import NestKernel
from forma.cad.nest_accessories import mating_offset
from forma.cad.access import AccessKernel as A
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

def s(**kw):
    return NestSettings(**(dict(width=100,length=80,height=30,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0)|kw))

def parts(v):
    result=NestKernel.generate(v)[0]
    for o in result:assert A.shape(o).isValid() and len(A.shape(o).Solids())==1
    return result

def test_hydration():
    p=parts(s(hydration_enabled=True));assert [o['mechanical_role'] for o in p][-2:]==['hydration_cup','hydration_cap']
    assert A.shape(p[-2]).Volume()==pytest.approx(25*18*10-22*15*8,abs=1e-5)

def test_reservoir_reject():
    with pytest.raises(ValueError):parts(s(hydration_enabled=True,chambers=2))

@pytest.mark.parametrize('style',['dovetail','rectangular'])
@pytest.mark.parametrize('axis',['x','y'])
def test_rails(style,axis):
    a,b=('right','left') if axis=='x' else ('top','bottom')
    q=s(side_rails=[dict(side=a,role='male',style=style)])
    r=s(side_rails=[dict(side=b,role='female',style=style)])
    assert mating_offset(q,r,axis)==((100.25,0,0) if axis=='x' else (0,80.25,0))

def test_stack():
    a=s(stack_posts=True)
    assert mating_offset(a,a)==(0,0,33)

def test_stack_gate_collision():
    a=s(stack_posts=True,right_enabled=True,right_open=True,right_offset=0)
    with pytest.raises(ValueError):mating_offset(a,a)

def test_bad_rail():
    with pytest.raises(ValueError):parts(s(right_enabled=True,side_rails=[dict(side='right',role='male')]))

def test_stack_mismatch():
    with pytest.raises(ValueError):mating_offset(s(stack_posts=True),s(stack_posts=True,width=110))

def test_class():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    C=cad.define_assembly_generator('Wet','modular_nest',**s(hydration_enabled=True).model_dump(mode='json',exclude={'kind'}));a=C(name='A');ids=[p.id for p in a.parts]
    a.update(hydration_width=28)
    assert [p.id for p in a.parts]==ids

def test_frame_combined():
    common=dict(lid_mode='frame',panel_inset=10,frame_width=14,stack_posts=True)
    a=s(**common,side_rails=[dict(side='top',role='male')],hydration_enabled=True)
    b=s(**common,side_rails=[dict(side='bottom',role='female')])
    assert mating_offset(a,b,'y')==(0,80.25,0)
    assert mating_offset(a,s(**common),'z')==(0,0,33)


def test_two_guides():
    a=s(side_rails=[dict(side='right',role='male',offset=y) for y in (-15,15)])
    b=s(side_rails=[dict(side='left',role='female',offset=y) for y in (-15,15)])
    assert mating_offset(a,b,'x')==(100.25,0,0)


def test_legacy_defaults():
    a=s();b=s(hydration_enabled=False,side_rails=[],stack_posts=False)
    sa,sb=A.shape(parts(a)[0]),A.shape(parts(b)[0]);assert sa.cut(sb).Volume()<1e-6 and sb.cut(sa).Volume()<1e-6


def test_independent_stack_ends():
    a=s(stack_posts=True,stack_bottom=False);b=s(stack_posts=True,stack_top=False)
    assert A.shape(parts(a)[0]).BoundingBox().zmin==pytest.approx(0,abs=1e-6)
    assert mating_offset(a,b)==(0,0,33)
    with pytest.raises(ValueError):mating_offset(b,a)
