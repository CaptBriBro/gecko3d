import math
from copy import deepcopy
import pytest
from pydantic import ValidationError, TypeAdapter
from forma.cad.mixed_sketch import solve_mixed
from forma.cad.parametric import TimelineKernel
from forma.cad.bpy_bridge import Bridge
from forma.cad.model import create
from forma.domain.models import Project
from forma.domain.mechanical import MechanicalCommand
from forma.services.mechanical import MechanicalService


def stadium(radius=5):
    p=dict(kind='mixed',entities=[
        dict(kind='segment',id='bottom',start=[-5,0],end=[5,0]),
        dict(kind='arc',id='right',center=[5,5],radius=5,start_angle=-90,sweep=180),
        dict(kind='segment',id='top',start=[5,10],end=[-5,10]),
        dict(kind='arc',id='left',center=[-5,5],radius=5,start_angle=90,sweep=180)],
        constraints=[dict(kind='tangent',a=a,b=b) for a,b in [('bottom','right'),('right','top'),('top','left'),('left','bottom')]])
    p['constraints'] += [dict(kind='fix',a=dict(entity='bottom',point='start'),point=[-5,0]),
                         dict(kind='horizontal',a='bottom'),dict(kind='length',a='bottom',value=10),
                         dict(kind='radius',a='right',value=radius),dict(kind='radius',a='left',value=radius),
                         dict(kind='coincident',a=dict(entity='right',point='end'),b=dict(entity='top',point='start'))]
    return p


def circle(r=3):
    return dict(kind='mixed',entities=[dict(kind='circle',id='c',center=[0,0],radius=2)],constraints=[dict(kind='radius',a='c',value=r),dict(kind='fix',a=dict(entity='c',point='center'),point=[0,0])])


def test_exact_stadium():
    p=stadium();shape=TimelineKernel.build(dict(profile=p,height=2))
    assert shape.Volume()==pytest.approx(2*(100+25*math.pi),rel=1e-8)
    assert sum(f.geomType()=='CYLINDER' for f in shape.Faces())==2
    assert shape.isValid()


def test_tangent_dimension_change():
    p=stadium(4);before=deepcopy(p);r=solve_mixed(p)
    assert p==before
    assert r.max_residual<1e-8
    assert r.entities[1].radius==pytest.approx(4)
    assert [e.id for e in r.entities]==['bottom','right','top','left']
    assert TimelineKernel.build(dict(profile=p,height=2)).Volume()==pytest.approx(2*(80+16*math.pi),rel=1e-7)


def test_circle_rank_and_exact_volume():
    r=solve_mixed(circle());assert r.fully_constrained and r.rank==3 and r.degrees_of_freedom==0
    assert TimelineKernel.build(dict(profile=circle(),height=2)).Volume()==pytest.approx(18*math.pi)


def test_free_circle():
    p=circle();p['constraints']=[];r=solve_mixed(p);assert r.degrees_of_freedom==3


def test_reverse_arc():
    p=dict(kind='mixed',entities=[dict(kind='segment',id='s',start=[-5,0],end=[5,0]),dict(kind='arc',id='a',center=[0,0],radius=5,start_angle=0,sweep=-180)])
    assert TimelineKernel.build(dict(profile=p,height=2)).Volume()==pytest.approx(25*math.pi)


@pytest.mark.parametrize('bad', ['duplicate','missing','circle_plus','wrong_point','nonadjacent','nonfinite','bad_sweep'])
def test_schema_guards(bad):
    p=stadium()
    if bad=='duplicate':p['entities'][1]['id']='bottom'
    elif bad=='missing':p['constraints'].append(dict(kind='length',a='missing',value=2))
    elif bad=='circle_plus':p['entities'].append(circle()['entities'][0])
    elif bad=='wrong_point':p['constraints'].append(dict(kind='fix',a=dict(entity='bottom',point='center'),point=[0,0]))
    elif bad=='nonadjacent':p['constraints'].append(dict(kind='tangent',a='bottom',b='top'))
    elif bad=='nonfinite':p['entities'][1]['radius']=float('nan')
    else:p['entities'][1]['sweep']=0
    with pytest.raises(ValidationError):solve_mixed(p)


def test_conflicting_dimensions():
    p=circle();p['constraints'].append(dict(kind='radius',a='c',value=4))
    with pytest.raises(ValueError,match='non risolti'):solve_mixed(p)


def test_self_intersection():
    pts=[(0,0),(2,2),(0,2),(2,0)]
    p=dict(kind='mixed',entities=[dict(kind='segment',id=str(i),start=a,end=pts[(i+1)%4]) for i,a in enumerate(pts)])
    with pytest.raises(ValueError):solve_mixed(p)


def test_oriented_cut():
    f=dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=[0,0,0],normal=[0,0,1],x_dir=[1,0,0]),profile=circle()),height=4)
    s=TimelineKernel.build(dict(profile=dict(kind='rectangle',width=20,length=20),height=4,features=[f]))
    assert s.Volume()==pytest.approx(1600-36*math.pi)


def test_python_and_update_roundtrip():
    cad=Bridge([], '').install()['cad'];o=cad.parametric(circle(),height=2)
    assert cad.solve_mixed_sketch(circle())['fully_constrained']
    new=cad.update_mixed_sketch(o,circle(4));assert new.id==o.id
    assert cad.measure(new)['volume_mm3']==pytest.approx(32*math.pi)


def test_update_atomic_and_managed():
    o=create('parametric');o['timeline']=dict(profile=circle(),height=2,features=[])
    p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    bad=circle();bad['constraints'].append(dict(kind='radius',a='c',value=4))
    command=lambda profile:TypeAdapter(MechanicalCommand).validate_python(dict(kind='mixed_sketch_update',object_id=o['id'],profile=profile))
    with pytest.raises(ValueError):MechanicalService().execute(p,command(bad))
    assert p.model_dump(mode='json')==before
    r=MechanicalService().execute(p,command(circle(4)))
    assert r.objects[0]['id']==o['id'] and p.model_dump(mode='json')==before
    o['generated_group']='enclosure';managed=Project(cad_objects=[o])
    with pytest.raises(ValueError,match='autonomo'):MechanicalService().execute(managed,command(circle(4)))


def test_downstream_invalid_update():
    o=create('parametric');o['timeline']=dict(profile=circle(5),height=2,features=[dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=[4,0,0]),profile=dict(kind='circle',radius=.5)),height=2)])
    p=Project(cad_objects=[o]);before=p.model_dump(mode='json')
    cmd=TypeAdapter(MechanicalCommand).validate_python(dict(kind='mixed_sketch_update',object_id=o['id'],profile=circle(2)))
    with pytest.raises(ValueError):MechanicalService().execute(p,cmd)
    assert p.model_dump(mode='json')==before


def test_llm_command_schema():
    from forma.domain.assistant import MechanicalOperation
    op=MechanicalOperation.model_validate(dict(kind='mechanical',command=dict(kind='mixed_sketch_update',object_id='body',profile=circle())))
    assert op.command.kind=='mixed_sketch_update'
    assert 'mixed_sketch_update' in str(MechanicalOperation.model_json_schema())


def test_export_exact_step_and_stl(tmp_path):
    from forma.services.cad import CadService
    import cadquery as cq
    o=create('parametric');o['timeline']=dict(profile=stadium(),height=2,features=[])
    p=Project(cad_objects=[o]); service=CadService()
    for fmt in ('step','stl'):
        data=service.export(p.cad_objects,[o['id']],fmt,p)
        assert len(data)>100
        path=tmp_path/f'body.{fmt}';path.write_bytes(data)
        if fmt=='step':
            s=cq.importers.importStep(str(path)).val()
            assert s.Volume()==pytest.approx(2*(100+25*math.pi),rel=1e-8)
