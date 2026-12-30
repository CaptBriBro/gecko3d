"""Maze partitions and nominal chamber dimensions; exact CAD, not animal validation."""
from copy import deepcopy
from pathlib import Path
import pytest
from forma.cad.nest import NestKernel as N
from forma.cad.access import AccessKernel as A
from forma.domain.nest import NestSettings
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

USER=dict(width=102,length=64,height=26,wall=4,chambers=5,opening_width=11,left_offset=3,right_offset=3,screw_count=4,right_open=True)

def passages(parts):
    return [f for f in parts[0]['timeline']['features'] if f.get('label')=='Passaggio fra camere']

def test_user_configuration_and_exact_widths():
    s=NestSettings(**USER,chamber_mode='maze',maze_offset=14,chamber_widths=[17,15,20,16,18]);p,_=N.generate(s)
    fs=passages(p)
    assert [f['x'] for f in fs]==pytest.approx([-29,-12,10,28])
    assert [f['y'] for f in fs]==[14,-14,14,-14]
    assert len([f for f in p[1]['timeline']['features'] if f.get('label')=='Foro coperchio'])==8
    body=A.shape(p[0]);assert body.isValid() and len(body.Solids())==1
    for f in fs:
        opening=N.block(f['x'],f['y'],s.floor,s.chamber_wall,8,6)
        A.free(body,opening,'passaggio')
        blocked=N.block(f['x'],-f['y'],s.floor,s.chamber_wall,8,6)
        assert body.intersect(blocked).Volume()==pytest.approx(96)


def test_alternation_and_manual_passages():
    s=NestSettings(**USER,chamber_mode='maze',maze_offset=-13)
    p,_=N.generate(s);assert [f['y'] for f in passages(p)]==[-13,13,-13,13]
    s=s.model_copy(update={'chamber_passages':[(12,5,4),(-10,6,5),(16,7,7),(-14,8,8)]})
    p,_=N.generate(s);assert [(f['y'],f['length']) for f in passages(p)]==[(12,5),(-10,6),(16,7),(-14,8)]


@pytest.mark.parametrize('bad',[dict(maze_offset=2),dict(maze_offset=27),dict(chamber_widths=[17,15,20,16,17]),dict(chamber_widths=[17,15]),dict(chamber_widths=[17,15,20,16,18],chamber_splits=[.2,.4,.6,.8]),dict(chamber_passages=[(12,5,4),(12,6,5),(16,7,7),(-14,8,8)])])
def test_bad_maze(bad):
    with pytest.raises(ValueError):N.generate(NestSettings(**{**USER,'chamber_mode':'maze',**bad}))


def test_assembly_update_and_rollback():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    C=cad.define_assembly_generator('Maze','modular_nest',**USER,chamber_mode='maze',maze_offset=14)
    a=C();ids=[p.id for p in a.parts];a.update(chambers=4,maze_offset=-12)
    assert [p.id for p in a.parts]==ids and a.parameters['chambers']==4
    before=deepcopy(bridge.export())
    with pytest.raises(ValueError):a.update(maze_offset=1)
    assert bridge.export()==before


def test_legacy_recipe_and_instance():
    path=Path(__file__).resolve().parents[2]/'examples/modular-nest-demo/pair.json'
    p=Project.model_validate_json(path.read_text());bridge=Bridge(p.cad_objects, '',p.model_dump(mode='json'));cad=bridge.install()['cad']
    a=cad.assembly_instance('A');ids=[v.id for v in a.parts];a.update(width=102)
    assert [v.id for v in a.parts]==ids and a.parameters['chamber_mode']=='straight'


def test_mate_maze_to_straight():
    a=NestSettings(**USER,chamber_mode='maze',maze_offset=14)
    b=NestSettings(width=120,opening_width=11,left_offset=-2,left_open=True,chambers=2)
    assert N.mating_offset(a,b)==pytest.approx((111.25,5,0))
