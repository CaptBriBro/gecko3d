import pytest
from forma.cad.access import AccessKernel as A
from forma.cad.nest import NestKernel
from forma.cad.nest_connector import generate,plan
from forma.cad.nest_accessories import mating_offset
from forma.domain.nest import NestSettings
from forma.domain.nest_connector import JointKeySettings,NestConnectorSettings
from forma.domain.mechanical import MechanicalRequest
from forma.domain.models import Project
from forma.cad.bpy_bridge import Bridge


def box(**kw):
    return NestSettings(**(dict(width=100,length=110,height=30,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0)|kw))


def rail(side,**kw):
    return dict(side=side,role='female',insertion='top',height=20,z=12.5)|kw


@pytest.mark.parametrize('axis,sides',[('x',('right','left')),('y',('top','bottom'))])
def test_top_key(axis,sides):
    a,b=[box(side_rails=[rail(s,offset=15)]) for s in sides]
    result=plan(a,b,axis);k=result['keys'][0]
    assert k['insertion']=='top' and k['settings']['grip_height']==3
    assert k['position'][2]==12.5
    assert A.shape(generate(NestConnectorSettings(**k['settings']))[0][0]).BoundingBox().zmax==pytest.approx(23)
    body,lid=NestKernel.generate(a)[0]
    assert any(f['label'].startswith('Accesso superiore') for f in lid['timeline']['features'])
    # The blind cavity leaves a solid bottom instead of cutting through the floor.
    assert A.shape(body).BoundingBox().zmin==pytest.approx(0)


def test_two_keys_tunnel():
    a=box(right_enabled=True,right_open=True,side_rails=[rail('right',offset=x) for x in (-33,33)])
    b=box(left_enabled=True,left_open=True,side_rails=[rail('left',offset=x) for x in (-33,33)])
    assert len(plan(a,b)['keys'])==2


@pytest.mark.parametrize('changes',[dict(z=10),dict(role='male'),dict(z=1,height=31.5)])
def test_invalid_top(changes):
    with pytest.raises(ValueError):NestKernel.generate(box(side_rails=[rail('right',**changes)]))


def test_frame_not_silently_cut():
    with pytest.raises(ValueError):NestKernel.generate(box(lid_mode='frame',side_rails=[rail('right')]))


def test_reverse_integrated():
    a=box(side_rails=[dict(side='right',role='female')]);b=box(side_rails=[dict(side='left',role='male')])
    assert mating_offset(a,b,'x')==(100.25,0,0)


def test_generic_api_and_class():
    assert isinstance(MechanicalRequest(project=Project(),command=dict(kind='joint_key')).command,JointKeySettings)
    cad=Bridge([], '',Project().model_dump(mode='json')).install()['cad']
    assert cad.joint_key(grip_height=3)
    C=cad.define_assembly_generator('Key','joint_key',grip_height=3)
    a=C(name='A');ids=[p.id for p in a.parts];a.update(grip_height=5)
    assert [p.id for p in a.parts]==ids


def test_grip_volume():
    s=JointKeySettings(grip_height=3,grip_overhang=1)
    base=A.shape(generate(NestConnectorSettings())[0][0]).Volume()
    cap=(2*s.depth+s.clearance+2)*(s.width+2*s.flare+2)*3
    assert A.shape(generate(s)[0][0]).Volume()==pytest.approx(base+cap)


def test_legacy_saved_project():
    from pathlib import Path
    path=Path(__file__).resolve().parents[2]/'examples/removable-key-demo/pair.json'
    p=Project.model_validate_json(path.read_text())
    cad=Bridge(p.cad_objects,'',p.model_dump(mode='json')).install()['cad']
    key=cad.assembly_instance('K1');ids=[v.id for v in key.parts]
    key.update(height=13)
    assert [v.id for v in key.parts]==ids and key.parameters['grip_height']==0
