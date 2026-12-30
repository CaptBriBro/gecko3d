import pytest
import cadquery as cq
from forma.cad.access import AccessKernel as A
from forma.cad.door_cartridge import generate
from forma.domain.door_cartridge import DoorCartridgeSettings as S
from forma.domain.mechanical import MechanicalCommand
from pydantic import TypeAdapter

@pytest.mark.parametrize('variant',['open','blind'])
def test_assembly(variant):
    p,_=generate(S(variant=variant));assert len(p)==3
    sh=[A.shape(o) for o in p]
    for i,a in enumerate(sh):
        assert a.isValid() and len(a.Solids())==1
        for b in sh[i+1:]:assert a.intersect(b).Volume()<1e-5

def test_interchangeable():
    a,b=[generate(S(variant=v))[0] for v in ['open','blind']]
    for i in [0,2]:assert A.shape(a[i]).Volume()==pytest.approx(A.shape(b[i]).Volume())
    assert A.shape(b[1]).Volume()-A.shape(a[1]).Volume()==pytest.approx(12*10*2.5)
    probe=cq.Workplane('XY').rect(11.9,9.9).extrude(6.5).val()
    assert A.shape(a[1]).intersect(probe).Volume()<1e-5
    assert A.shape(b[1]).intersect(probe).Volume()==pytest.approx(11.9*9.9*2.5)

def test_manual_stop():
    p,_=generate(S());frame,insert,pin=map(A.shape,p)
    shifted=insert.translate((0,-4,0));assert shifted.intersect(pin).Volume()>1
    assert shifted.intersect(frame).Volume()<1e-5
    assert pin.translate((0,0,10)).intersect(frame).Volume()<1e-5

@pytest.mark.parametrize('kw',[dict(pin_embed=4),dict(opening_width=4,overlap=2,pin_diameter=6),dict(frame_thickness=2,pin_embed=2)])
def test_incompatible(kw):
    with pytest.raises(ValueError):generate(S(**kw))

@pytest.mark.parametrize('layout',['print','exploded'])
def test_layout(layout):
    p,_=generate(S(layout=layout));assert len(p)==3
    assert any(o['position']!=o['assembly_pose']['position'] for o in p)

def test_mount_optional():
    p,_=generate(S(mount_diameter=0));assert not any(f['label']=='Foro montaggio' for f in p[0]['timeline']['features'])
    q,_=generate(S());assert sum(f['label']=='Foro montaggio' for f in q[0]['timeline']['features'])==4

def test_command_and_python():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    cmd=TypeAdapter(MechanicalCommand).validate_python({'kind':'door_cartridge','variant':'open'})
    assert isinstance(cmd,S)
    cad=Bridge([], '',Project().model_dump(mode='json')).install()['cad']
    assert len(cad.door_cartridge(variant='open'))==3

def test_oop_regeneration():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    cad=Bridge([], '',Project().model_dump(mode='json')).install()['cad']
    C=cad.define_assembly_generator('Door','door_cartridge')
    a=C(name='A');ids=[p.id for p in a.parts]
    a.update(opening_width=18)
    assert [p.id for p in a.parts]==ids
    assert a.parameters['opening_width']==18
