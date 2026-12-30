import pytest
from forma.cad.xyz_ports import generate,plan
from forma.cad.access import AccessKernel as A
from forma.cad.joints import JointKernel as J
from forma.cad.closures import ClosureKernel
from forma.cad.nest import NestKernel
from forma.domain.xyz_ports import TubeAdapterSettings
from forma.domain.mechanical import BoxClosureSettings
from forma.domain.nest import NestSettings
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

BOX=dict(kind='box_closure',width=100,length=80,height=30,wall=4,floor=3,lid=3,style='recess_adjustable',layout='assembly')
NEST=dict(kind='modular_nest',width=100,length=80,height=30,wall=4,floor=3,lid=3,chambers=1,left_enabled=False,right_enabled=False,layout='assembly')
PORTS=[dict(face='upper',diameter=14,x=12,y=0),dict(face='lower',diameter=16,x=-10,y=0)]
ADAPTER=dict(lower_diameter=14,upper_diameter=16,bore=9,lower_insert=2,upper_insert=2,bridge_height=5)

def test_adapter_exact_bore():
    s=TubeAdapterSettings(**ADAPTER);rows,_=generate(s);sh=A.shape(rows[0]);assert sh.isValid() and len(sh.Solids())==1
    assert sh.intersect(J.cylinder(0,0,-2,9,9)).Volume()<1e-5
    assert sh.BoundingBox().zlen==pytest.approx(9)

@pytest.mark.parametrize('cfg,kernel,model',[(BOX,ClosureKernel,BoxClosureSettings),(NEST,NestKernel,NestSettings)])
def test_ports(cfg,kernel,model):
    rows=kernel.generate(model(**cfg,vertical_ports=PORTS))[0]
    body,lid=rows[:2]
    assert A.shape(body).intersect(J.cylinder(-10,0,0,16,3)).Volume()<1e-5
    z=lid['assembly_pose']['position'][2]
    assert A.shape(lid).intersect(J.cylinder(12,0,z,14,3)).Volume()<1e-5

@pytest.mark.parametrize('ports',[[dict(face='lower',x=47,diameter=8)],[dict(face='upper',x=49,diameter=10)],[dict(face='upper'),dict(face='upper',x=5)]])
def test_invalid_ports(ports):
    with pytest.raises(ValueError):ClosureKernel.generate(BoxClosureSettings(**BOX,vertical_ports=ports))

def test_wall_blocked():
    with pytest.raises(ValueError):NestKernel.generate(NestSettings(**{**NEST,'chambers':2},vertical_ports=[dict(face='lower',x=0,y=0)]))

def test_frame_panel():
    cfg={**BOX,'style':'panel_frame','panel_inset':12,'frame_width':16,'panel_thickness':2}
    rows=ClosureKernel.generate(BoxClosureSettings(**cfg,vertical_ports=[dict(face='upper')]))[0]
    panel=next(o for o in rows if o['mechanical_role']=='panel')
    z=panel['assembly_pose']['position'][2]
    assert A.shape(panel).intersect(J.cylinder(0,0,z,14,2)).Volume()<1e-5

def test_pair_plan():
    p=plan(dict(BOX,vertical_ports=PORTS),dict(NEST,vertical_ports=PORTS),ADAPTER)
    assert p['offset']==pytest.approx([22,0,35]);assert not p['structural']

@pytest.mark.parametrize('changes',[dict(lower_diameter=15),dict(upper_insert=4),dict(bore=14)])
def test_bad_adapter(changes):
    with pytest.raises(ValueError):plan(dict(BOX,vertical_ports=PORTS),dict(NEST,vertical_ports=PORTS),dict(ADAPTER,**changes))

def test_tower_plan():
    p=plan(dict(kind='tower_nest'),dict(BOX,vertical_ports=PORTS),dict(ADAPTER,lower_diameter=12,bore=8))
    assert p['excluded_lower_roles']==['plug'];assert p['offset'][2]==146

def test_python_and_oop():
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad']
    assert len(cad.tube_adapter(**ADAPTER))==1
    C=cad.define_assembly_generator('BoxZ','box_closure',**{k:v for k,v in BOX.items() if k!='kind'},vertical_ports=PORTS)
    a=C(name='A');ids=[p.id for p in a.parts];a.update(width=110);assert [p.id for p in a.parts]==ids
    T=cad.define_assembly_generator('Sleeve','tube_adapter',**ADAPTER);t=T(name='T');ids=[p.id for p in t.parts];t.update(bore=8);assert [p.id for p in t.parts]==ids

def test_tower_above_box():
    p=plan(dict(BOX,vertical_ports=PORTS),dict(kind='tower_nest',bottom_port=True),dict(ADAPTER,upper_diameter=10,bore=7))
    assert p['offset']==pytest.approx([-12,0,35]);assert p['excluded_lower_roles']==[]

def test_tower_bottom_wrong_position():
    from forma.cad.tower_nest import generate as tower
    from forma.domain.tower_nest import TowerNestSettings
    with pytest.raises(ValueError):tower(TowerNestSettings(bottom_port=True,bottom_port_x=0))

def test_tower_top_y():
    p=plan(dict(kind='tower_nest',top_port_y=5),dict(BOX,vertical_ports=PORTS),dict(ADAPTER,lower_diameter=12,bore=8))
    assert p['offset']==pytest.approx([10,5,146])

def test_multiple_ports_and_frame_plan():
    cfg={**BOX,'style':'panel_frame','panel_inset':12,'frame_width':16,'panel_thickness':2}
    low=dict(cfg,vertical_ports=[dict(face='upper',x=-15),dict(face='upper',x=15)])
    p=plan(low,dict(BOX,vertical_ports=PORTS),ADAPTER,lower_index=1)
    assert p['offset'][0]==25

def test_open_tower_recipe():
    p=plan(dict(kind='tower_nest',top_plug=False),dict(BOX,vertical_ports=PORTS),dict(ADAPTER,lower_diameter=12,bore=8))
    assert p['excluded_lower_roles']==[]
    from forma.cad.tower_nest import generate as tower
    from forma.domain.tower_nest import TowerNestSettings
    assert len(tower(TowerNestSettings(top_plug=False))[0])==4
