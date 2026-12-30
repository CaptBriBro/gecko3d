import pytest
from forma.cad.access import AccessKernel as A
from forma.cad.door_cartridge import generate, pin_motion
from forma.domain.door_cartridge import DoorCartridgeSettings as S

@pytest.mark.parametrize('variant',['open','blind'])
def test_bayonet(variant):
    s=S(pin_lock='bayonet',variant=variant);p,_=generate(s);frame,insert,pin=map(A.shape,p);py=p[2]['position'][1]
    assert frame.intersect(pin).Volume()<1e-5
    assert frame.intersect(pin.translate((0,0,.5))).Volume()>.1
    for moving in pin_motion(pin,s,py):
        assert frame.intersect(moving).Volume()<1e-5
        assert insert.intersect(moving).Volume()<1e-5
    assert insert.translate((0,-4,0)).intersect(pin).Volume()>1

@pytest.mark.parametrize('kw',[{'pin_embed':1.5},{'pin_lug':.6,'clearance':.5},{'pin_lug':2,'opening_width':4,'overlap':2}])
def test_bad(kw):
    with pytest.raises(ValueError):generate(S(pin_lock='bayonet',**kw))

def test_oop():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    cad=Bridge([], '',Project().model_dump(mode='json')).install()['cad'];C=cad.define_assembly_generator('Door','door_cartridge',pin_lock='bayonet');a=C(name='A');ids=[p.id for p in a.parts];a.update(pin_lug=1.2);assert [p.id for p in a.parts]==ids

def test_mounted():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    from forma.cad.geometry import solid
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];a=cad.box(80,80,4,location=(0,0,2));cad.face_cartridge(a,point=(0,0,4),normal=(0,0,1),recess_depth=1,pin_lock='bayonet');rows=b.export()['objects'];byid={o['id']:o for o in rows};cache={};ss=[solid(o,byid,cache) for o in rows];assert len(ss)==4
    for i,x in enumerate(ss):
        assert x.isValid()
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5
    ids=[o['id'] for o in rows];fid=cad.face_features(a)[0]['id'];cad.update_face_feature(a,fid,pin_lock='free');assert [o['id'] for o in b.export()['objects']]==ids
