import pytest
from forma.cad.nest_connector import generate,plan,retainer_motion
from forma.domain.nest_connector import JointKeySettings
from forma.domain.nest import NestSettings
from forma.cad.access import AccessKernel as A
from forma.cad.closures import ClosureKernel
from forma.domain.mechanical import BoxClosureSettings
from forma.cad.geometry import transform

R=dict(role='female',insertion='top',height=20,z=10,offset=0,depth=9,grip_overhang=7,retainer_diameter=4,retainer_mode='bayonet',retainer_pilot=1.8,retainer_depth=3)
COMMON=dict(width=100,length=110,height=30,wall=3,panel_inset=16,frame_width=19)

def nest(side):
    return NestSettings(**COMMON,chambers=1,left_enabled=False,right_enabled=False,screw_style='boss',screw_count=0,lid_mode='frame',side_rails=[dict(R,side=side)])

@pytest.mark.parametrize('axis,sides',[('x',('right','left')),('y',('top','bottom'))])
def test_structural_pair(axis,sides):
    a,b=[nest(s) for s in sides];k=plan(a,b,axis)['keys'][0]
    assert k['settings']['retainer_mode']=='bayonet'
    p,_=generate(JointKeySettings(**k['settings']));assert len(p)==5

@pytest.mark.parametrize('changes',[dict(retainer_diameter=0),dict(retainer_diameter=2.4),dict(retainer_depth=1)])
def test_bad_structural(changes):
    with pytest.raises(ValueError):generate(JointKeySettings(**({k:v for k,v in R.items() if k not in ('role','insertion','z','offset')}|{'grip_height':3}|changes)))

def test_generic_structural_pair():
    a,b=[ClosureKernel.generate(BoxClosureSettings(**COMMON,style='panel_frame',layout='assembly',side_rails=[dict(R,side=s)]))[0] for s in ('right','left')]
    p,_=generate(JointKeySettings(depth=9,height=20,grip_height=3,grip_overhang=7,retainer_diameter=4,retainer_mode='bayonet',retainer_pilot=1.8,retainer_depth=3,retainer_cover=2.4))
    pose={'position':[50.125,0,10],'rotation':[0,0,0],'scale':[1,1,1]}
    fixed=[A.shape(o) for o in a]+[A.shape(o).translate((100.25,0,0)) for o in b]
    key=transform(A.shape(p[0]),pose)
    for o in p[1:]:
        sh=transform(A.shape(o),pose)
        for host in fixed+[key]:A.free(host,sh,'fermo montato')
        assert sum(u.intersect(sh.translate((0,0,.5))).Volume() for u in fixed)>.01
        assert key.translate((0,0,.5)).intersect(sh).Volume()>.01
