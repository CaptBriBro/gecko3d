import pytest
from math import pi
from forma.cad.access import AccessKernel as A
from forma.cad.nest import NestKernel
from forma.cad.nest_connector import generate,plan
from forma.cad.closures import ClosureKernel
from forma.domain.nest import NestSettings
from forma.domain.nest_connector import JointKeySettings
from forma.domain.mechanical import BoxClosureSettings
from forma.cad.rail_joints import retainer_geometry
import cadquery as cq

R=dict(role='female',insertion='top',height=20,z=10,offset=0,depth=7,grip_overhang=5,retainer_diameter=2.4)
COMMON=dict(width=100,length=110,height=30,wall=3,panel_inset=14,frame_width=17)
def nest(side,mode='frame',**kw):
    return NestSettings(**(COMMON|dict(chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0,lid_mode=mode,side_rails=[dict(side=side,**R)])|kw))

@pytest.mark.parametrize('axis,sides',[('x',('right','left')),('y',('top','bottom'))])
def test_frame_key_with_retainer(axis,sides):
    a,b=[nest(s) for s in sides];k=plan(a,b,axis)['keys'][0]
    assert k['settings']['retainer_diameter']==2.4
    parts=NestKernel.generate(a)[0];assert len(parts)==3
    assert sum(f['label']=='Pilota fermo chiave' for f in parts[0]['timeline']['features'])==2
    assert sum(f['label']=='Foro coperchio fermo chiave' for f in parts[1]['timeline']['features'])==2
    assert not parts[2]['timeline']['features']
    key=generate(JointKeySettings(**k['settings']))[0][0]
    assert sum(f['label']=='Foro passante fermo' for f in key['timeline']['features'])==4

@pytest.mark.parametrize('mode',['recess','surface'])
def test_full_lid(mode):
    rail=R|dict(side='right',z=12.5 if mode=='surface' else 10)
    parts=NestKernel.generate(nest('right',mode,side_rails=[rail]))[0]
    assert len(parts)==2

@pytest.mark.parametrize('kw',[dict(grip_overhang=1),dict(retainer_pilot=2.4),dict(insertion='bottom'),dict(depth=3)])
def test_reject_invalid_retainer(kw):
    with pytest.raises(ValueError):NestKernel.generate(nest('right',side_rails=[R|dict(side='right')|kw]))

def test_reject_panel_overlap():
    with pytest.raises(ValueError):NestKernel.generate(nest('right',panel_inset=9))

def test_reject_nonflush():
    with pytest.raises(ValueError):NestKernel.generate(nest('right',lid_recess_depth=4))

def test_generic_frame_pair():
    a,b=[ClosureKernel.generate(BoxClosureSettings(**COMMON,style='panel_frame',layout='assembly',side_rails=[R|dict(side=s)]))[0] for s in ['right','left']]
    key=generate(JointKeySettings(depth=7,height=20,grip_height=3,grip_overhang=5,retainer_diameter=2.4))[0][0]
    key['assembly_pose']['position']=[50.125,0,10]
    sh=A.shape(key)
    fixed=[A.shape(o) for o in a]+[A.shape(o).translate((100.25,0,0)) for o in b]
    for i in range(9):
        for u in fixed:A.free(u,sh.translate((0,0,24*i/8)),'key')
    # Screw clearance from top cap through lid to the pilot mouth; pilot bottom remains solid.
    x,y,_=retainer_geometry(JointKeySettings(depth=7,grip_height=3,grip_overhang=5,retainer_diameter=2.4),.25)
    probe=cq.Workplane('XY').circle(.89).extrude(8.49).translate((50-x,y,24.61)).val()
    for u in fixed+[sh]:A.free(u,probe,'screw bore')
    bottom=cq.Workplane('XY').circle(.8).extrude(.4).translate((50-x,y,24)).val()
    assert fixed[0].intersect(bottom).Volume()==pytest.approx(bottom.Volume())

def test_generic_integrated_male():
    s=BoxClosureSettings(**COMMON,style='recess_adjustable',side_rails=[dict(side='right',role='male')])
    a=ClosureKernel.generate(s)[0][0]
    assert A.shape(a).BoundingBox().xmax>50

def test_generic_unsupported_style():
    with pytest.raises(ValueError):ClosureKernel.generate(BoxClosureSettings(side_rails=[dict(side='right',role='male')]))

def test_generic_assembly_regeneration():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.models import Project
    cad=Bridge([], '',Project().model_dump(mode='json')).install()['cad']
    C=cad.define_assembly_generator('GenericBox','box_closure',**COMMON,style='panel_frame',layout='assembly',side_rails=[R|dict(side='right')])
    a=C(name='A');ids=[p.id for p in a.parts]
    a.update(width=110)
    assert [p.id for p in a.parts]==ids
