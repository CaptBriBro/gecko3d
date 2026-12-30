import pytest
from forma.cad.access import AccessKernel as A
from forma.cad.door_cartridge import generate, pin_motion
from forma.domain.door_cartridge import DoorCartridgeSettings as S
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.cad.geometry import solid
from forma.cad.model import validate

GUARD=dict(pin_lock='bayonet_guarded',frame_thickness=5.5,pin_embed=4)
CARTRIDGE=dict(side='right',z=26,wall_depth=4,recess_depth=1,**GUARD)
BOX=dict(style='recess_adjustable',width=100,length=90,height=55,wall=4,layout='assembly',side_cartridges=[CARTRIDGE])

def start():
    b=Bridge([], '',Project().model_dump(mode='json'));return b,b.install()['cad']
def shapes(b):
    rows=b.export()['objects'];validate(rows);byid={o['id']:o for o in rows};cache={};return rows,[solid(o,byid,cache) for o in rows]

@pytest.mark.parametrize('variant',['open','blind'])
def test_guarded_motion(variant):
    s=S(**GUARD,variant=variant);p,_=generate(s);frame,insert,pin=map(A.shape,p);py=p[2]['position'][1]
    assert frame.intersect(pin.rotate((0,py,0),(0,py,1),30)).Volume()>.1
    assert frame.intersect(pin.translate((0,0,.5))).Volume()>.1
    for moving in pin_motion(pin,s,py):
        assert frame.intersect(moving).Volume()<1e-5
        assert insert.intersect(moving).Volume()<1e-5

def test_guard_requires_depth():
    with pytest.raises(ValueError):generate(S(pin_lock='bayonet_guarded'))

def test_recipe_box():
    b,cad=start();cad.box_closure(**BOX);rows,ss=shapes(b);assert len(rows)==5
    assert sum(o['type']=='face_part' for o in rows)==3
    for i,x in enumerate(ss):
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5

def test_recipe_oop_regenerates():
    b,cad=start();C=cad.define_assembly_generator('BoxPorta','box_closure',**BOX);a=C(name='A',location=(10,0,0));ids=[p.id for p in a.parts];rows,ss=shapes(b)
    a.update(width=110,location=(20,0,0));new,tt=shapes(b);assert [p.id for p in a.parts]==ids
    assert tt[2].BoundingBox().xmin-ss[2].BoundingBox().xmin==pytest.approx(15)
    assert all(o['position']==[0,0,0] for o in new if o['type']=='face_part')

def test_recipe_bad_rollback():
    b,cad=start();before=b.export()['objects']
    with pytest.raises(ValueError):cad.box_closure(**{**BOX,'side_cartridges':[dict(CARTRIDGE,z=3)]})
    assert b.export()['objects']==before

def test_recipe_nest():
    b,cad=start();cad.modular_nest(width=100,length=90,height=55,wall=4,chambers=1,left_enabled=False,right_enabled=False,layout='assembly',side_cartridges=[CARTRIDGE]);rows,ss=shapes(b);assert len(rows)==5
    for i,x in enumerate(ss):
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5

def test_captive_guarded():
    s=S(**GUARD,pin_captive=True);p,_=generate(s);frame,insert,pin,left,right=map(A.shape,p);py=p[2]['position'][1]
    poses=list(pin_motion(pin,s,py));raised=poses[-1]
    for moving in poses:
        for fixed in (frame,insert,left,right):assert fixed.intersect(moving).Volume()<1e-5
    assert sum(k.intersect(raised.translate((0,0,.5))).Volume() for k in (left,right))>.1
    for i in range(9):
        moving=insert.translate((0,-30*i/8,0))
        for fixed in (raised,left,right):assert fixed.intersect(moving).Volume()<1e-5

def test_captive_mounted_toggle():
    b,cad=start();a=cad.box(80,80,4,location=(0,0,2));cad.face_cartridge(a,point=(0,0,4),normal=(0,0,1),recess_depth=1,**GUARD);old,_=shapes(b);fid=cad.face_features(a)[0]['id'];cad.update_face_feature(a,fid,pin_captive=True);new,ss=shapes(b);assert len(new)==6;assert {o['id'] for o in old} <= {o['id'] for o in new}
    for i,x in enumerate(ss):
        for y in ss[i+1:]:assert x.intersect(y).Volume()<1e-5
    cad.update_face_feature(a,fid,pin_captive=False);assert len(shapes(b)[0])==4

def test_captive_recipe_inferred_wall_and_regeneration():
    b,cad=start();recipe={k:v for k,v in CARTRIDGE.items() if k!='wall_depth'};recipe['pin_captive']=True
    C=cad.define_assembly_generator('BoxImperdibile','box_closure',**{**BOX,'side_cartridges':[recipe]});a=C(name='A');ids=[p.id for p in a.parts];assert len(ids)==7
    a.update(width=104,wall=4.5);new,ss=shapes(b);assert [p.id for p in a.parts]==ids
    assert sum(o['type']=='face_part' for o in new)==5
    assert next(f for f in new[0]['timeline']['features'] if f['kind']=='face_cartridge')['wall_depth']==4.5

def test_recipe_single_per_side():
    from forma.cad.closures import ClosureKernel
    from forma.domain.mechanical import BoxClosureSettings
    with pytest.raises(ValueError,match='Una cartuccia per lato'):
        ClosureKernel.generate(BoxClosureSettings(**{**BOX,'side_cartridges':[CARTRIDGE,CARTRIDGE]}))
