"""Closed rigid multi-joint assemblies, atomic updates, stable reference frames."""
from copy import deepcopy
import pytest
from forma.cad.model import create,validate
from forma.cad.geometry import solid
from forma.domain.models import Project
from forma.domain.access import FaceCoupleSettings,FaceCoupleUpdateSettings,FaceCoupleRemoveSettings
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge

S=MechanicalService()
def make():
    p=Project();a=create('box',dict(width=40,depth=30,height=12),(0,0,6),name='Base');b=create('box',dict(width=40,depth=30,height=12),(65,0,6),name='Cover');p.cad_objects=[a,b];return p,a['id'],b['id']
def pick(x,y=0,z=12,n=(0,0,1)):return dict(point=(x,y,z),normal=n,x_dir=(1,0,0))
def add(p,a,b,pa,pb,**kw):
    r=S.execute(p,FaceCoupleSettings(first_id=a,second_id=b,first_face=pa,second_face=pb,**kw));p.cad_objects=r.objects;return r

def clean(p):
    validate(p.cad_objects);byid={o['id']:o for o in p.cad_objects};ss=[solid(o,byid,{}) for o in p.cad_objects]
    assert all(s.isValid() and len(s.Solids())==1 for s in ss)
    assert all(a.intersect(b).Volume()<1e-5 for i,a in enumerate(ss) for b in ss[i+1:]);return ss

def double():
    p,a,b=make();r=add(p,a,b,pick(-10),pick(55),style='peg',diameter=4,depth=2)
    q=add(p,a,b,pick(10),pick(10,n=(0,0,-1)),style='magnet',diameter=5,depth=2)
    return p,a,b,r.joint_id,q.joint_id

def test_two_features_shared_baseline_and_remove_first():
    p,a,b,c1,c2=double();clean(p);before=deepcopy(p.cad_objects)
    r=S.execute(p,FaceCoupleUpdateSettings(coupling_id=c1,changes={'depth':4}));p.cad_objects=r.objects;clean(p)
    assert all(o['timeline']['features'][1]==old['timeline']['features'][1] for o,old in zip(p.cad_objects,before))
    r=S.execute(p,FaceCoupleRemoveSettings(coupling_id=c1));p.cad_objects=r.objects;clean(p)
    assert all(len(o['timeline']['features'])==1 and o['timeline']['features'][0]['coupling_id']==c2 for o in p.cad_objects)
    assert Project.model_validate(p.model_dump())

def test_incompatible_pose_and_opening_atomic():
    p,a,b,c1,c2=double();before=deepcopy(p.cad_objects)
    with pytest.raises(ValueError,match='posa chiusa'):S.execute(p,FaceCoupleUpdateSettings(coupling_id=c1,changes={'separation':5}))
    with pytest.raises(ValueError):add(p,a,b,pick(0,7),pick(4,7,n=(0,0,-1)),style='peg',diameter=2,depth=1)
    assert p.cad_objects==before
    with pytest.raises(ValueError):validate([p.cad_objects[0]])

def test_hinge_and_snap_closed():
    p,a,b=make();r=add(p,a,b,pick(0),pick(65),style='hinge',width=16,length=15,diameter=3,collar=1,clearance=.25)
    q=add(p,a,b,pick(0,-8),pick(0,-8,n=(0,0,-1)),style='snap',width=6,length=2,depth=5,collar=1,clearance=.25)
    clean(p);assert len(q.printable_ids)==3
    with pytest.raises(ValueError,match='posa chiusa'):S.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'angle':30}))
    p.cad_objects=S.execute(p,FaceCoupleRemoveSettings(coupling_id=q.joint_id)).objects
    p.cad_objects=S.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={'angle':60})).objects;clean(p)

def test_multiple_partners_and_python():
    p,a,b,c1,c2=double();c=create('box',dict(width=40,depth=30,height=12),(65,0,6));p.cad_objects.append(c)
    # Opposite side of A: world z=0. Pick B free face originally top.
    r=add(p,a,c['id'],pick(0,z=0,n=(0,0,-1)),pick(65),style='peg',diameter=4,depth=2)
    clean(p);assert len(r.printable_ids)==3
    bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.update_face_coupling(c2,clearance=.35)
    assert bridge.export()['objects']==S.execute(p,FaceCoupleUpdateSettings(coupling_id=c2,changes={'clearance':.35})).objects

def test_chain_realign_from_root_after_resize():
    p,a,b=make();c=create('box',dict(width=40,depth=30,height=12),(130,0,6),name='Third');p.cad_objects.append(c)
    r=add(p,a,b,dict(point=(20,0,6),normal=(1,0,0),x_dir=(0,1,0)),dict(point=(45,0,6),normal=(-1,0,0),x_dir=(0,1,0)),style='peg',diameter=4,depth=2)
    q=add(p,b,c['id'],dict(point=(60,0,6),normal=(1,0,0),x_dir=(0,1,0)),dict(point=(110,0,6),normal=(-1,0,0),x_dir=(0,1,0)),style='peg',diameter=4,depth=2)
    clean(p);before=[o['position'][0] for o in p.cad_objects]
    p.cad_objects[0]['timeline']['profile']['width']=50
    p.cad_objects=S.execute(p,FaceCoupleUpdateSettings(coupling_id=r.joint_id,changes={})).objects;clean(p)
    assert [o['position'][0]-x for o,x in zip(p.cad_objects,before)]==pytest.approx([0,5,5])

def test_class_closed_joints_shared_bindings_copy_and_pin():
    p,a,b=make();r=add(p,a,b,pick(0),pick(65),style='hinge',width=16,length=15,diameter=3,collar=1,clearance=.25)
    q=add(p,a,b,pick(0,-8),pick(0,-8,n=(0,0,-1)),style='snap',width=6,length=2,depth=5,collar=1,clearance=.25)
    bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
    group=cad.define_assembly([o['id'] for o in p.cad_objects],'Closure',use_generator=False)
    assert group.defaults['joint_c1_diameter']==3
    assert group.defaults['joint_c2_clearance']==.25
    x=group(name='A',location=(100,0,0));y=x.copy(name='B',location=(200,0,0),joint_c1_diameter=3.2,joint_c2_clearance=.35)
    assert x.parameters['joint_c1_diameter']==3 and y.parameters['joint_c1_diameter']==3.2
    rows=bridge.export()['objects'];validate(rows)
    ax=[o for o in rows if o.get('assembly_instance_id')==x.id];by=[o for o in rows if o.get('assembly_instance_id')==y.id]
    assert next(o for o in by if o.get('coupling_pin'))['params']['radius']==pytest.approx(1.6)
    assert {f['coupling_id'] for o in ax for f in o.get('timeline',{}).get('features',[])}.isdisjoint({f['coupling_id'] for o in by for f in o.get('timeline',{}).get('features',[])})
    old=deepcopy(ax);y.update(joint_c2_clearance=.4);assert [o for o in bridge.export()['objects'] if o.get('assembly_instance_id')==x.id]==old
    cid=next(f['coupling_id'] for o in by for f in o.get('timeline',{}).get('features',[]))
    with pytest.raises(ValueError,match='classe'):cad.update_face_coupling(cid,clearance=.3)
