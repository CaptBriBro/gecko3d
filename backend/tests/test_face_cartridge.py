import math
from copy import deepcopy
import pytest
import cadquery as cq
from forma.cad.bpy_bridge import Bridge
from forma.cad.geometry import solid
from forma.cad.model import validate
from forma.domain.models import Project
from forma.services.cad import CadService

def start():
    b=Bridge([], '',Project().model_dump(mode='json'));return b,b.install()['cad']
def shapes(b):
    rows=b.export()['objects'];byid={o['id']:o for o in rows};cache={};return rows,[solid(o,byid,cache) for o in rows]
def mount(cad,a,**kw):return cad.face_cartridge(a,point=(0,0,4),normal=(0,0,1),**kw)

@pytest.mark.parametrize('variant',['open','blind'])
def test_mount_surface(variant):
    b,cad=start();a=cad.box(80,80,4,location=(0,0,2));mount(cad,a,variant=variant)
    rows,ss=shapes(b);assert len(ss)==4
    assert ss[0].Volume()==pytest.approx(80*80*4-12*10*4-4*math.pi*1.1**2*2)
    for i,x in enumerate(ss):
        assert x.isValid()
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5
    probe=cq.Workplane('XY').rect(11.9,9.9).extrude(15).val()
    v=sum(x.intersect(probe).Volume() for x in ss)
    assert v==pytest.approx(0 if variant=='open' else 11.9*9.9*2.5)

def test_recess_and_ids():
    b,cad=start();a=cad.box(80,80,4,location=(0,0,2));mount(cad,a,recess_depth=1,variant='blind');rows,ss=shapes(b)
    fid=cad.face_features(a)[0]['id'];ids=[o['id'] for o in rows]
    cad.update_face_feature(a,fid,variant='open',opening_width=15)
    new,tt=shapes(b);assert [o['id'] for o in new]==ids
    assert tt[0].Volume()<ss[0].Volume()
    with pytest.raises(ValueError):validate(new[:-1])
    cad.remove_face_feature(a,fid);assert len(shapes(b)[0])==1
    assert shapes(b)[1][0].Volume()==pytest.approx(80*80*4)

@pytest.mark.parametrize('kw',[{'wall_depth':2},{'recess_depth':3},{'pilot_diameter':3.5},{'opening_width':80}])
def test_reject_rollback(kw):
    b,cad=start();a=cad.box(80,80,4,location=(0,0,2));before=deepcopy(b.export()['objects'])
    with pytest.raises(ValueError):mount(cad,a,**kw)
    assert b.export()['objects']==before

def test_box_wall_and_rotation():
    b,cad=start();a=cad.parametric(profile={'kind':'rectangle','width':100,'length':90},height=50,features=[{'kind':'box_cut','width':92,'length':82,'height':48,'z':4}]);cad.face_cartridge(a,point=(50,0,24),normal=(1,0,0),x_dir=(0,1,0),wall_depth=4,variant='open',recess_depth=.5)
    rows,ss=shapes(b);assert len(ss)==4
    a.rotation_euler=(0,0,math.pi/4);a.location=(5,2,0)
    new,tt=shapes(b);assert all(x.isValid() for x in tt)
    for x,y in zip(ss,tt):assert x.Volume()==pytest.approx(y.Volume(),abs=1e-4)
    assert len(CadService().export(new,[new[1]['id']],'step'))>100

def test_update_rollback():
    b,cad=start();a=cad.box(80,80,4,location=(0,0,2));mount(cad,a);fid=cad.face_features(a)[0]['id'];before=deepcopy(b.export()['objects'])
    with pytest.raises(ValueError):cad.update_face_feature(a,fid,recess_depth=4)
    assert b.export()['objects']==before

def test_generic_box_generated():
    b,cad=start();parts=cad.box_closure(style='recess_adjustable',width=100,length=90,height=55,wall=4,layout='assembly')
    a=next(o for o in parts if o.d.get('mechanical_role')=='body')
    cad.face_cartridge(a,point=(50,0,26),normal=(1,0,0),x_dir=(0,1,0),wall_depth=4,recess_depth=1,variant='blind')
    rows,ss=shapes(b);assert len(ss)==5
    assert all(x.isValid() for x in ss)
    for i,x in enumerate(ss):
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5
