from copy import deepcopy
from math import pi
import pytest
from pydantic import ValidationError
from forma.domain.nest import NestSettings
from forma.cad.nest import NestKernel
from forma.cad.access import AccessKernel
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project


def arc(**changes):
    return dict(kind='arc',center=(0,0),radius=22,start_angle=-90,sweep=180,thickness=3,entrances=[dict(position=15,width=7,height=5),dict(position=45,width=8,height=6)])|changes

def line(**changes):
    return dict(kind='line',start=(-40,-20),end=(-40,20),thickness=2,entrances=[dict(position=10,width=5,height=4),dict(position=29,width=6,height=5)])|changes

def settings(walls,**kw):
    return NestSettings(**(dict(width=120,length=90,corner_radius=6,chamber_mode='paths',left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0,path_walls=walls)|kw))

def volume(s):
    parts,_=NestKernel.generate(s)
    body=AccessKernel.shape(parts[0]);assert body.isValid() and len(body.Solids())==1
    return body.Volume()

@pytest.mark.parametrize('wall,added',[(arc(),3*(22*pi*24-7*5-8*6)),(arc(sweep=-180),3*(22*pi*24-7*5-8*6)),(line(),2*(40*24-5*4-6*5))])
def test_exact_wall_and_entrance_volume(wall,added):
    assert volume(settings([wall]))-volume(settings([]))==pytest.approx(added,abs=1e-3)

@pytest.mark.parametrize('wall',[arc(radius=2,thickness=4),arc(sweep=0),arc(center=(90,0)),arc(entrances=[dict(position=3,width=7,height=5)]),arc(entrances=[dict(position=15,width=7,height=5),dict(position=20,width=7,height=5)]),line(entrances=[dict(position=10,width=5,height=25)])])
def test_invalid_geometry(wall):
    with pytest.raises(ValueError):NestKernel.generate(settings([wall]))

def test_other_wall_crosses_entrance():
    w=line(start=(0,-30),end=(0,30),entrances=[dict(position=30,width=8,height=6)])
    other=line(start=(-20,0),end=(20,0),entrances=[])
    with pytest.raises(ValueError,match='altra parete'):NestKernel.generate(settings([w,other]))

def test_shell_entrance():
    w=line(start=(57,-20),end=(57,20))
    with pytest.raises(ValueError,match='parete esterna'):NestKernel.generate(settings([w]))

def test_schema_and_modes():
    with pytest.raises(ValidationError):settings([arc(entrances=[dict(position=15,width=7,height=5,typo=1)])])
    with pytest.raises(ValueError,match='modalità paths'):NestKernel.generate(settings([arc()],chamber_mode='free'))
    with pytest.raises(ValueError,match='modalità free'):NestKernel.generate(settings([arc()],free_walls=[]))

def test_roundtrip_class_and_independent_radius():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad'];C=cad.define_assembly_generator('Curved','modular_nest',**settings([arc(),line()]).model_dump(mode='json',exclude={'kind'}))
    a=C(name='A');b=C(name='B',location=(200,0,0));ids=[x.id for x in b.parts];b.update(corner_radius=10)
    assert a.parameters['corner_radius']==6 and b.parameters['corner_radius']==10 and 'path_walls' not in b.parameters and [x.id for x in b.parts]==ids
    p=Project.model_validate(bridge.export()['project']);assert p.model_dump(mode='json')
