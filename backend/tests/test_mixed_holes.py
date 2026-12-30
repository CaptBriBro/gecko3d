import math
from copy import deepcopy
import cadquery as cq
import pytest
from pydantic import TypeAdapter, ValidationError
from forma.cad.mixed_sketch import solve_mixed
from forma.cad.parametric import TimelineKernel
from forma.cad.bpy_bridge import Bridge
from forma.domain.mechanical import MechanicalCommand
from forma.domain.models import Project
from forma.cad.model import create
from forma.services.mechanical import MechanicalService


def circle(id, center=(0,0), radius=2):
    return dict(kind='circle',id=id,center=center,radius=radius)


def profile(radius=2):
    return dict(kind='mixed',entities=[circle('outer',radius=10)],
                holes=[[circle('left',(-4,0),radius)],[circle('right',(4,0),radius)]])


def build(p):
    return TimelineKernel.build(dict(profile=p,height=2))


def test_two_exact_holes():
    s=build(profile()); assert s.isValid()
    assert s.Volume()==pytest.approx(184*math.pi)
    assert sum(f.geomType()=='CYLINDER' for f in s.Faces())==3


def test_polygon_outer_with_circular_hole():
    pts=[(-10,-5),(10,-5),(10,5),(-10,5)]
    p=profile(); p['entities']=[dict(kind='segment',id=f's{i}',start=a,end=pts[(i+1)%4]) for i,a in enumerate(pts)]
    assert build(p).Volume()==pytest.approx(400-16*math.pi)


def test_arc_inner_loop():
    p=profile(); p['holes']=[[dict(kind='arc',id='arc',center=[0,0],radius=3,start_angle=0,sweep=180),dict(kind='segment',id='diameter',start=[-3,0],end=[3,0])]]
    assert build(p).Volume()==pytest.approx(191*math.pi)


@pytest.mark.parametrize('bad', ['outside','crossing','outer_touch','overlap','inner_touch','nested','duplicate','empty','self_intersect','too_many'])
def test_invalid_regions(bad):
    p=profile()
    if bad=='outside': p['holes'][0][0]['center']=[20,0]
    elif bad=='crossing': p['holes'][0][0]['center']=[9,0]
    elif bad=='outer_touch': p['holes'][0][0]['center']=[8,0]
    elif bad=='overlap': p['holes'][0][0]['center']=[3,0]
    elif bad=='inner_touch': p['holes'][0][0]['center']=[0,0]
    elif bad=='nested': p['holes'][0][0].update(center=[4,0],radius=1)
    elif bad=='duplicate': p['holes'][0][0]['id']='outer'
    elif bad=='empty': p['holes'].append([])
    elif bad=='self_intersect':
        pts=[(-1,-1),(1,1),(-1,1),(1,-1)]
        p['holes']=[[dict(kind='segment',id=f's{i}',start=a,end=pts[(i+1)%4]) for i,a in enumerate(pts)]]
    else: p['holes']=[[circle(str(i))] for i in range(9)]
    with pytest.raises(ValueError): solve_mixed(p)


def test_constraints_solve_across_loops_and_preserve_ids():
    p=profile(); p['constraints']=[dict(kind='fix',a=dict(entity=i,point='center'),point=c) for i,c in [('outer',(0,0)),('left',(-4,0)),('right',(4,0))]]
    p['constraints'] += [dict(kind='radius',a=i,value=r) for i,r in [('outer',10),('left',3),('right',2)]]
    before=deepcopy(p); s=solve_mixed(p)
    assert p==before and s.fully_constrained and s.rank==9
    assert s.holes[0][0].id=='left' and s.holes[0][0].radius==pytest.approx(3)
    assert build(p).Volume()==pytest.approx(174*math.pi)


def test_cross_loop_tangent_rejected():
    p=profile();p['constraints']=[dict(kind='tangent',a='left',b='right')]
    with pytest.raises(ValidationError):solve_mixed(p)


def test_oriented_annular_cut():
    p=dict(kind='mixed',entities=[circle('outer',radius=4)],holes=[[circle('hole',radius=2)]])
    feature=dict(kind='oriented_extrude_cut',section=dict(plane=dict(origin=[0,0,1]),profile=p),height=2)
    s=TimelineKernel.build(dict(profile=dict(kind='rectangle',width=20,length=20),height=4,features=[feature]))
    assert s.Volume()==pytest.approx(1600-24*math.pi)


def test_loft_does_not_drop_holes():
    f=dict(kind='loft_cut',sections=[dict(plane=dict(origin=[0,0,0]),profile=profile()),dict(plane=dict(origin=[0,0,2]),profile=profile())])
    with pytest.raises(ValueError,match='contorni interni'):
        TimelineKernel.build(dict(profile=dict(kind='rectangle',width=30,length=30),height=4,features=[f]))


def test_python_update_and_rollback():
    cad=Bridge([], '').install()['cad']; body=cad.parametric(profile(),height=2)
    new=cad.update_mixed_sketch(body,profile(3));assert new.id==body.id
    assert cad.measure(new)['volume_mm3']==pytest.approx(164*math.pi)
    with pytest.raises(ValueError):cad.update_mixed_sketch(new,profile(5))
    assert cad.measure(new)['volume_mm3']==pytest.approx(164*math.pi)


def test_service_keeps_solved_holes():
    obj=create('parametric');obj['timeline']=dict(profile=profile(),height=2,features=[])
    project=Project(cad_objects=[obj]);before=project.model_dump(mode='json')
    p=profile();p['constraints']=[dict(kind='radius',a='left',value=3)]
    cmd=TypeAdapter(MechanicalCommand).validate_python(dict(kind='mixed_sketch_update',object_id=obj['id'],profile=p))
    out=MechanicalService().execute(project,cmd).objects[0]
    assert out['timeline']['profile']['holes'][0][0]['radius']==pytest.approx(3)
    assert project.model_dump(mode='json')==before


def test_step_roundtrip(tmp_path):
    s=build(profile()); path=tmp_path/'holes.step';cq.exporters.export(s,str(path))
    restored=cq.importers.importStep(str(path)).val()
    assert restored.isValid() and restored.Volume()==pytest.approx(s.Volume(),rel=1e-8)


def test_rotated_plane_annular_add():
    p=dict(kind='mixed',entities=[circle('outer',radius=4)],holes=[[circle('hole',radius=2)]])
    f=dict(kind='oriented_extrude_add',section=dict(plane=dict(origin=[10,0,10],normal=[1,0,0],x_dir=[0,1,0]),profile=p),height=3)
    s=TimelineKernel.build(dict(profile=dict(kind='rectangle',width=20,length=20),height=20,features=[f]))
    assert s.Volume()==pytest.approx(8000+36*math.pi)


def test_associative_pattern_of_annular_cut():
    p=dict(kind='mixed',entities=[circle('outer',radius=3)],holes=[[circle('hole',radius=1)]])
    f=dict(kind='oriented_extrude_cut',id='seed',section=dict(plane=dict(origin=[-5,0,1]),profile=p),height=2)
    pattern=dict(kind='feature_pattern',source_id='seed',mode='linear',vector=[10,0,0],count=2)
    s=TimelineKernel.build(dict(profile=dict(kind='rectangle',width=30,length=20),height=4,features=[f,pattern]))
    assert s.Volume()==pytest.approx(2400-32*math.pi)


@pytest.mark.parametrize('kind,options',[('revolve_cut',dict(axis_start=[0,0,0],axis_end=[0,1,0],angle=90)),('sweep_cut',dict(path=[[0,0,0],[0,0,5]]))])
def test_unsupported_operations_reject_holes(kind,options):
    f=dict(kind=kind,section=dict(plane=dict(origin=[0,0,0]),profile=profile()),**options)
    with pytest.raises(ValueError,match='contorni interni'):
        TimelineKernel.build(dict(profile=dict(kind='rectangle',width=30,length=30),height=4,features=[f]))


def test_structured_llm_command():
    from forma.domain.assistant import MechanicalOperation
    op=MechanicalOperation.model_validate(dict(kind='mechanical',command=dict(kind='mixed_sketch_update',object_id='body',profile=profile())))
    assert len(op.command.profile.holes)==2
