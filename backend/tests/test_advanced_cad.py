from math import pi
import pytest
from forma.cad.parametric import TimelineKernel
from forma.cad.model import create
from forma.cad.geometry import solid
from forma.services.cad import CadService

BASE=dict(profile=dict(kind='rectangle',width=30,length=20),height=4)

def section(origin=(0,0,0),normal=(0,0,1),x_dir=(1,0,0),profile=None):
    return dict(plane=dict(origin=origin,normal=normal,x_dir=x_dir),profile=profile or dict(kind='circle',radius=1))

def build(f):return TimelineKernel.build(dict(BASE,features=[f]))

def test_oriented_side_bore():
    f=dict(kind='oriented_extrude_cut',section=section((15,0,2),(-2,0,0),(0,1,0)),height=30)
    assert build(f).Volume()==pytest.approx(2400-30*pi)
    assert build(dict(f,enabled=False)).Volume()==pytest.approx(2400)

def test_revolve_add():
    f=dict(kind='revolve_add',section=section((0,0,0),(0,-1,0),(1,0,0),dict(kind='rectangle',x=4,y=4,width=2,length=4)),axis_start=(0,0,0),axis_end=(0,0,1),angle=360)
    assert build(f).Volume()==pytest.approx(2400+32*pi)

def test_loft_cut():
    f=dict(kind='loft_cut',sections=[section(),section((0,0,4),profile=dict(kind='circle',radius=2))],ruled=True)
    assert build(f).Volume()==pytest.approx(2400-28*pi/3,rel=1e-6)

@pytest.mark.parametrize('f',[
    dict(kind='oriented_extrude_cut',section=section(normal=(0,0,0)),height=2),
    dict(kind='oriented_extrude_cut',section=section(normal=(1,0,0)),height=2),
    dict(kind='oriented_extrude_add',section=section((100,100,100)),height=2),
    dict(kind='oriented_extrude_cut',section=section((100,100,100)),height=2),
    dict(kind='revolve_add',section=section(),axis_start=(0,0,0),axis_end=(0,0,0)),
])
def test_invalid_feature(f):
    with pytest.raises(ValueError):build(f)

def test_export_new_timeline():
    o=create('parametric');o['timeline']=dict(BASE,features=[dict(kind='oriented_extrude_cut',section=section(),height=4)])
    assert len(CadService().export([o],[o['id']],'step'))>500
    assert len(CadService().export([o],[o['id']],'stl'))>100

@pytest.mark.parametrize('missing',[True,False])
def test_export_invalid_boolean(missing):
    o=create('box');tool=create('box',dict(width=4,depth=4,height=4));o['cuts']=[tool['id']]
    with pytest.raises(ValueError):CadService().export([o] if missing else [o,tool],[o['id']],'step')

def test_shared_command_is_atomic_and_deterministic():
    from forma.domain.models import Project
    from forma.domain.mechanical import AdvancedCadSettings
    from forma.services.mechanical import MechanicalService
    o=create('parametric');o['timeline']=dict(BASE,features=[])
    p=Project(cad_objects=[o]);before=p.model_dump_json()
    payload=dict(object_id=o['id'],feature=dict(kind='oriented_extrude_cut',section=section(),height=4))
    service=MechanicalService()
    a=service.execute(p,AdvancedCadSettings.model_validate(payload));b=service.execute(p,AdvancedCadSettings.model_validate(payload))
    assert a.objects==b.objects and a.printable_ids==[o['id']]
    assert p.model_dump_json()==before
    payload['feature']['section']=section((100,100,100))
    with pytest.raises(ValueError):service.execute(p,AdvancedCadSettings.model_validate(payload))
    assert p.model_dump_json()==before

def test_python_advanced_command():
    from forma.cad.bpy_bridge import Bridge
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(BASE['profile'],height=4)
    cad.advanced_cad(o,dict(kind='oriented_extrude_cut',section=section(),height=4))
    objects=bridge.export()['objects'];assert len(objects)==1 and objects[0]['timeline']['features'][0]['kind']=='oriented_extrude_cut'

@pytest.mark.parametrize('mode,origin,vector,count,angle,xy',[
    ('linear',(0,0,0),(5,0,0),3,90,(-5,0)),
    ('circular',(0,0,0),(0,0,1),4,90,(5,0)),
    ('mirror',(0,0,0),(1,0,0),2,90,(5,0)),
])
def test_pattern_cut(mode,origin,vector,count,angle,xy):
    f=dict(kind='pattern_cut',section=section((*xy,0)),height=4,mode=mode,origin=origin,vector=vector,count=count,angle_step=angle)
    assert build(f).Volume()==pytest.approx(2400-count*4*pi)

def test_pattern_reject_missed_copy():
    with pytest.raises(ValueError):build(dict(kind='pattern_cut',section=section(),height=4,vector=(100,0,0)))

def test_sweep_straight():
    f=dict(kind='sweep_cut',section=section(),path=[(0,0,0),(0,0,4)])
    assert build(f).Volume()==pytest.approx(2400-4*pi)

def test_sweep_bent():
    f=dict(kind='sweep_cut',section=section((0,0,0)),path=[(0,0,0),(0,0,2),(15,0,2)])
    s=build(f);assert s.isValid() and 0<s.Volume()<2400

@pytest.mark.parametrize('path',[[(1,0,0),(1,0,4)],[(0,0,0),(4,0,0)],[(0,0,0),(0,0,0)]])
def test_sweep_invalid_path(path):
    with pytest.raises(ValueError):build(dict(kind='sweep_cut',section=section(),path=path))

def test_shell():
    assert build(dict(kind='shell',thickness=1)).Volume()==pytest.approx(2400-28*18*3)

def test_shell_too_thick():
    with pytest.raises(ValueError):build(dict(kind='shell',thickness=30))

def test_measure_world():
    a=create('box',dict(width=2,depth=3,height=4));b=create('box',dict(width=2,depth=3,height=4));b['position']=[5,0,0]
    result=CadService().measure([a,b],a['id'],b['id'])
    assert result['volume_mm3']==pytest.approx(24)
    assert result['surface_mm2']==pytest.approx(52)
    assert result['minimum_distance_mm']==pytest.approx(3)
    assert result['intersection_mm3']==pytest.approx(0)

@pytest.mark.parametrize('f',[
    dict(kind='shell',thickness=1),
    dict(kind='sweep_cut',section=section(),path=[(0,0,0),(0,0,4)]),
    dict(kind='pattern_cut',section=section((-5,0,0)),height=4,vector=(5,0,0),count=3),
])
def test_new_shared_features(f):
    from forma.cad.bpy_bridge import Bridge
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(BASE['profile'],height=4)
    cad.advanced_cad(o,f)
    assert cad.measure(o)['volume_mm3']<2400
