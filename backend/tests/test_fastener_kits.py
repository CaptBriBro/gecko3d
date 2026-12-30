import math
import cadquery as cq
import pytest
from pydantic import TypeAdapter
from forma.domain.fastener_kits import GasketFlangeSettings,PortPlugSettings,RetainingFrameSettings
from forma.domain.mechanical import MechanicalCommand
from forma.cad.fastener_kits import generate
from forma.cad.access import AccessKernel as A
from forma.cad.parametric import TimelineKernel
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project

def bridge():
    b=Bridge([], '',Project().model_dump(mode='json'));return b,b.install()['cad']

@pytest.mark.parametrize('cls,n',[ (GasketFlangeSettings,2),(PortPlugSettings,1),(RetainingFrameSettings,1)])
def test_api_oop(cls,n):
    s=cls();assert isinstance(TypeAdapter(MechanicalCommand).validate_python(s.model_dump()),cls)
    b,cad=bridge();assert len(getattr(cad,s.kind)())==n
    C=cad.define_assembly_generator('Kit',s.kind);a=C(name='A',location=(300,0,0));ids=[p.id for p in a.parts]
    key,value={'gasket_flange':('width',80),'port_plug':('diameter',16),'retaining_frame':('width',60)}[s.kind]
    a.update(**{key:value});assert ids==[p.id for p in a.parts]
    Project.model_validate_json(Project.model_validate(b.export()['project']).model_dump_json())

@pytest.mark.parametrize('radius',[0,8,15])
def test_gasket(radius):
    s=GasketFlangeSettings(corner_radius=radius);rows,_=generate(s);a,b=map(A.shape,rows)
    assert a.isValid() and b.isValid() and a.intersect(b).Volume()<1e-5
    assert b.BoundingBox().zmax==pytest.approx(s.thickness-s.groove_depth+s.gasket_height)
    probe=cq.Workplane('XY').rect(s.width-2*s.rim,s.length-2*s.rim).extrude(s.thickness).val()
    if radius<=s.rim:assert a.intersect(probe).Volume()<1e-5
    # Cross section of the groove at straight edge, with intact floor below it.
    x=s.width/2-s.rim/2
    probe=cq.Solid.makeCylinder(.3,s.groove_depth,cq.Vector(x,0,s.thickness-s.groove_depth));assert a.intersect(probe).Volume()<1e-5
    assert a.intersect(probe.translate((0,0,-s.groove_depth))).Volume()>0

def test_plug():
    s=PortPlugSettings();sh=A.shape(generate(s)[0][0]);seat=cq.Solid.makeCylinder(s.diameter/2,s.insert_depth)
    stem=sh.intersect(seat);assert stem.Volume()==pytest.approx(math.pi*(s.diameter/2-s.clearance)**2*s.insert_depth)
    assert sh.BoundingBox().zmax==pytest.approx(s.insert_depth+s.flange_thickness+s.grip_height)

def test_retainer_matches_grille():
    from forma.cad.accessories import generate as accessories
    from forma.domain.accessories import VentGrilleSettings
    g=VentGrilleSettings();s=RetainingFrameSettings();a=A.shape(accessories(g)[0][0]);b=A.shape(generate(s)[0][0]).translate((0,0,g.thickness))
    assert a.intersect(b).Volume()<1e-5
    for x in (-1,1):
        for y in (-1,1):
            probe=cq.Solid.makeCylinder(g.mount_diameter/2-.05,g.thickness+s.thickness,cq.Vector(x*(g.width-g.rim)/2,y*(g.length-g.rim)/2,0));assert a.intersect(probe).Volume()+b.intersect(probe).Volume()<1e-5

@pytest.mark.parametrize('s',[GasketFlangeSettings(groove_width=9),GasketFlangeSettings(gasket_height=1),GasketFlangeSettings(groove_depth=5),PortPlugSettings(diameter=4,clearance=1,grip_width=40),RetainingFrameSettings(opening_width=49),RetainingFrameSettings(mount_inset=9)])
def test_invalid(s):
    with pytest.raises(ValueError):generate(s)

@pytest.mark.parametrize('face',[False,True])
def test_countersink(face):
    b,cad=bridge();p=cad.box(30,25,8);old=p.id
    args=dict(style='countersink',diameter=6,bore=3,depth=1.5,clearance=0)
    if face:cad.face_fastener(p,point=(0,0,4),normal=(0,0,1),**args)
    else:cad.fastener(p,**args)
    row=b.export()['objects'][0];assert row['id']==old
    sh=TimelineKernel.build(row['timeline']);r,R=1.5,3;h=1.5
    removed=math.pi*r*r*(8-h)+math.pi*h*(r*r+r*R+R*R)/3
    assert sh.Volume()==pytest.approx(30*25*8-removed,rel=1e-6)
