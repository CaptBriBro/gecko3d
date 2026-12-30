from copy import deepcopy
import pytest
from test_revolute import cmd,fixture,instance,row,joint
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.rigid import euler_matrix,matmul,matrix
from forma.cad.bpy_bridge import Bridge


def anchors(p):
    p=cmd(p,'assembly_anchor_define',template='Part',name='left',point=['-m1_width / 2',0,0])
    return cmd(p,'assembly_anchor_define',template='Part',name='right',point=['m1_width / 2',0,0])

def test_anchors_follow_parameter_changes_and_chain():
    p=anchors(fixture())
    p=cmd(p,'assembly_anchor_mate',instance='Driver',parent='Fixed',own='left',target='right',offset=(2,0,0))
    p=cmd(p,'assembly_anchor_mate',instance='Follower',parent='Driver',own='left',target='right',offset=(2,0,0))
    assert instance(p,'Driver').location==pytest.approx((10,0,0))
    assert instance(p,'Follower').location==pytest.approx((20,0,0))
    p=cmd(p,'assembly_update',instance='Fixed',values={'m1_width':16},location=(3,4,0))
    assert instance(p,'Driver').location==pytest.approx((17,4,0))
    assert instance(p,'Follower').location==pytest.approx((27,4,0))
    p=cmd(p,'assembly_update',instance='Driver',values={'m1_width':12})
    assert instance(p,'Driver').location==pytest.approx((19,4,0))
    assert instance(p,'Follower').location==pytest.approx((31,4,0))
    assert Project.model_validate_json(p.model_dump_json())==p
    with pytest.raises(ValueError):cmd(p,'assembly_update',instance='Driver',location=(0,0,0))
    with pytest.raises(ValueError):cmd(p,'assembly_anchor_mate',instance='Fixed',parent='Follower',own='left',target='right')
    p=cmd(p,'assembly_anchor_release',instance='Driver');assert instance(p,'Driver').location==pytest.approx((19,4,0))
    p=cmd(p,'assembly_copy',instance='Follower',name='Independent');assert instance(p,'Independent').mate is None


def test_anchor_validation_and_atomic_failure():
    p=anchors(fixture());before=p.model_dump_json()
    for expr in ['__import__("os")','unknown','1 / (m1_width-8)']:
        with pytest.raises(ValueError):cmd(p,'assembly_anchor_define',template='Part',name='invalid',point=[expr,0,0])
    assert p.model_dump_json()==before
    p=cmd(p,'assembly_anchor_define',template='Part',name='singular',point=['1 / (m1_width-12)',0,0]);before=p.model_dump_json()
    with pytest.raises(ValueError):cmd(p,'assembly_update',instance='Fixed',values={'m1_width':12})
    assert p.model_dump_json()==before


def test_arbitrary_axis_and_regeneration():
    p=joint(fixture(),'Driver',axis=(0,5,0),pivot=(0,0,0),minimum=-90,maximum=90)
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=90)
    assert instance(p,'Driver').location==pytest.approx((0,0,-20))
    o=row(p,'Driver');s=solid(o,{o['id']:o},{})
    assert s.BoundingBox().zlen==pytest.approx(8)
    p=cmd(p,'assembly_update',instance='Driver',values={'m1_width':12});o=row(p,'Driver');s=solid(o,{o['id']:o},{})
    assert s.BoundingBox().zlen==pytest.approx(12)
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=0)
    assert row(p,'Driver')['position']==pytest.approx((20,0,0))
    assert row(p,'Driver')['rotation']==[0,0,0]
    with pytest.raises(ValueError):joint(fixture(),'Driver',axis=(0,0,0))


def test_rotation_composition():
    from forma.domain.rigid import rotate_pose
    pose={'position':[1,2,3],'rotation':[.7,-.4,.2]};prior=deepcopy(pose)
    rotate_pose(pose,(0,0,0),(1,2,3),.9)
    expect=matmul(matrix((1,2,3),.9),euler_matrix(prior['rotation']))
    for a,b in zip(euler_matrix(pose['rotation']),expect):assert a==pytest.approx(b)


def test_python_and_llm_mate_parity():
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=anchors(fixture());command=dict(kind='assembly_anchor_mate',instance=instance(p,'Driver').id,parent=instance(p,'Fixed').id,own='left',target='right',offset=[2,0,0])
    direct=cmd(p,**command)
    proposal=AssistantProposal.model_validate({'draft':{'message':'Mate','operations':[{'kind':'template','command':command}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Mate','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install()
    exec('a=cad.assembly_instance("Fixed")\nb=cad.assembly_instance("Driver")\nb.mate_to(a,own="left",target="right",offset=(2,0,0))\nassert b.anchors["left"]==(6,0,0)',scope)
    assert Project.model_validate(b.export()['project'])==direct


def test_gear_chain_propagation_and_atomic_limits():
    p=fixture();p=cmd(p,'assembly_instantiate',template='Part',name='Third',location=(80,0,0))
    p=joint(p,'Driver',minimum=-180,maximum=180);p=joint(p,'Follower',minimum=-120,maximum=120);p=joint(p,'Third',minimum=-40,maximum=40)
    p=cmd(p,'assembly_gear_couple',instance='Follower',driver='Driver',driver_teeth=20,driven_teeth=40)
    p=cmd(p,'assembly_gear_couple',instance='Third',driver='Follower',driver_teeth=20,driven_teeth=20)
    p=cmd(p,'assembly_revolute_set',instance='Driver',angle=60)
    assert instance(p,'Follower').revolute.angle==-30
    assert instance(p,'Third').revolute.angle==30
    before=p.model_dump_json()
    with pytest.raises(ValueError):cmd(p,'assembly_revolute_set',instance='Driver',angle=100)
    with pytest.raises(ValueError):cmd(p,'assembly_gear_couple',instance='Driver',driver='Third',driver_teeth=20,driven_teeth=20)
    assert p.model_dump_json()==before
    assert Project.model_validate_json(before)==p
    from forma.services.templates import TemplateService
    report=TemplateService().sweep(p,'Driver',5)
    assert [s['error'] is not None for s in report['samples']]==[True,True,False,True,True]


def test_legacy_history_snapshot_keeps_default_hash_fields():
    from forma.services.history import ProjectFingerprint
    p=joint(fixture(),'Driver')
    old=ProjectFingerprint.snapshot(p)
    assert 'anchors' not in old['cad_assembly_templates'][0]
    assert all('mate' not in i for i in old['cad_assembly_instances'])
    assert all('axis' not in i['revolute'] for i in old['cad_assembly_instances'] if 'revolute' in i)
    loaded=Project.model_validate(old)
    assert ProjectFingerprint.state(loaded)==ProjectFingerprint.state(p)
    p=anchors(p)
    assert 'anchors' in ProjectFingerprint.snapshot(p)['cad_assembly_templates'][0]
