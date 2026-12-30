import pytest
from pydantic import TypeAdapter
from forma.domain.accessories import VentGrilleSettings, TubeHolderSettings, SensorBezelSettings
from forma.domain.mechanical import MechanicalCommand
from forma.cad.accessories import generate
from forma.cad.access import AccessKernel as A
from forma.cad.outworld import generate as arena
from forma.domain.outworld import OutworldSettings
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
import cadquery as cq

@pytest.mark.parametrize('cls',[VentGrilleSettings,TubeHolderSettings,SensorBezelSettings])
def test_valid_and_api(cls):
    s=cls();assert isinstance(TypeAdapter(MechanicalCommand).validate_python(s.model_dump()),cls)
    rows,_=generate(s);sh=A.shape(rows[0]);assert sh.isValid() and len(sh.Solids())==1

def test_vent_area():
    s=VentGrilleSettings(mesh_depth=0,mount_diameter=0);sh=A.shape(generate(s)[0][0])
    assert sh.Volume()==pytest.approx((s.width*s.length-s.slot_count*s.slot_width*(s.length-2*s.rim))*s.thickness)

def test_vent_recess():
    s=VentGrilleSettings();sh=A.shape(generate(s)[0][0]);plain=A.shape(generate(s.model_copy(update={'mesh_depth':0}))[0][0]);assert plain.Volume()>sh.Volume()

def test_tube_socket():
    s=TubeHolderSettings();sh=A.shape(generate(s)[0][0]);probe=cq.Solid.makeCylinder(s.tube_diameter/2,s.height-s.base_thickness,cq.Vector(0,0,s.base_thickness));assert sh.intersect(probe).Volume()<1e-5
    assert sh.intersect(cq.Solid.makeCylinder(s.outlet_diameter/2,s.base_thickness)).Volume()<1e-5
    assert sh.intersect(cq.Solid.makeCylinder(s.tube_diameter/2,s.base_thickness)).Volume()>0

def test_bezel_seat():
    s=SensorBezelSettings();sh=A.shape(generate(s)[0][0]);probe=cq.Workplane('XY').rect(s.device_width,s.device_length).extrude(s.seat_depth).val();assert sh.intersect(probe).Volume()<1e-5
    assert sh.intersect(cq.Workplane('XY').rect(s.window_width,s.window_length).extrude(s.thickness).val()).Volume()<1e-5

@pytest.mark.parametrize('s',[VentGrilleSettings(slot_count=24),VentGrilleSettings(mesh_depth=4),TubeHolderSettings(outlet_diameter=16),TubeHolderSettings(height=6,base_thickness=6),SensorBezelSettings(window_width=45),SensorBezelSettings(seat_depth=6)])
def test_invalid(s):
    with pytest.raises(ValueError):generate(s)

@pytest.mark.parametrize('kind,key,value',[('vent_grille','slot_count',6),('test_tube_holder','tube_diameter',20),('sensor_bezel','device_width',50)])
def test_oop(kind,key,value):
    b=Bridge([], '',Project().model_dump(mode='json'));cad=b.install()['cad'];assert len(getattr(cad,kind)())==1
    C=cad.define_assembly_generator('Access',kind);a=C(name='A');ids=[p.id for p in a.parts];a.update(**{key:value});assert ids==[p.id for p in a.parts]

def test_arena_vent_volume():
    s=OutworldSettings(vent_count=8);r,_=arena(s);old,_=arena(OutworldSettings());assert A.shape(old[2]).Volume()-A.shape(r[2]).Volume()==pytest.approx(8*s.vent_width*s.vent_length*s.hatch_thickness)

@pytest.mark.parametrize('kwargs',[dict(vent_pitch=1),dict(vent_y=32),dict(vertical_ports=[dict(face='upper',diameter=14)]),dict(vent_x=48)])
def test_arena_reject(kwargs):
    with pytest.raises(ValueError):arena(OutworldSettings(vent_count=8,**kwargs))
