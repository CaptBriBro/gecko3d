"""Exact B-rep checks for the modular nest; no physical escape/seal claim."""
from copy import deepcopy
import pytest
from pydantic import TypeAdapter
from forma.cad.nest import NestKernel as N
from forma.cad.access import AccessKernel as A
from forma.cad.geometry import solid
from forma.domain.nest import NestSettings
from forma.domain.mechanical import MechanicalCommand
from forma.domain.models import Project
from forma.services.mechanical import MechanicalService
from forma.cad.bpy_bridge import Bridge


def test_default_nest_and_screw_alignment():
    s=NestSettings();parts,_=N.generate(s)
    assert [o['mechanical_role'] for o in parts]==['body','lid','gate_left','gate_right']
    shapes=list(map(A.shape,parts));assert all(o.isValid() and len(o.Solids())==1 for o in shapes)
    body,lid=parts[:2]
    fs=body['timeline']['features'];ls=lid['timeline']['features']
    assert [(x['x'],x['y']) for x in fs if x.get('label')=='Pilota vite']==[(x['x'],x['y']) for x in ls if x.get('label')=='Foro coperchio']
    assert sum(x.get('label')=='Paratia camera' for x in fs)==2
    a=next(x for x in fs if x.get('label')=='Pilota blocco innesto');b=next(x for x in fs if x.get('label')=='Vite blocco innesto')
    assert a['x']==pytest.approx(b['x']+s.width+s.clearance)
    assert a['y']==b['y']


def test_mate_different_sizes_and_positions():
    a=NestSettings(right_offset=3,right_open=True)
    b=NestSettings(width=120,left_offset=-2,left_open=True,chambers=2)
    assert N.mating_offset(a,b)==pytest.approx((110.25,5,0))


def test_individual_chambers_and_lid():
    s=NestSettings(chamber_splits=[.36,.70],chamber_passages=[(-5,5,4),(7,10,7)],lid_holes=[(-20,-25.5),(10,25.5)],left_open=True)
    p,_=N.generate(s);fs=p[0]['timeline']['features']
    div=[x for x in fs if x.get('label')=='Paratia camera']
    assert [x['x'] for x in div]==pytest.approx([-47+94*.36,-47+94*.7])
    assert [(x['y'],x['length']) for x in fs if x.get('label')=='Passaggio fra camere']==[(-5,5),(7,10)]
    assert len([x for x in p[1]['timeline']['features'] if x.get('label')=='Foro coperchio'])==2
    closed=N.generate(s.model_copy(update={'left_open':False}))[0]
    assert p[2]['position'][2]-closed[2]['position'][2]==pytest.approx(s.opening_height+s.gate_overlap+s.clearance)


@pytest.mark.parametrize('bad',[dict(left_bottom=3),dict(right_offset=30),dict(chamber_splits=[.1,.7]),dict(chamber_splits=[.7,.4]),dict(chamber_passages=[(0,4,3)]),dict(lid_holes=[(0,0)]),dict(lock_depth=2.4),dict(chambers=8)])
def test_bad_geometry(bad):
    with pytest.raises(ValueError):N.generate(NestSettings(**bad))


def test_incompatible_mating():
    with pytest.raises(ValueError):N.mating_offset(NestSettings(),NestSettings(opening_width=13))
    with pytest.raises(ValueError):N.mating_offset(NestSettings(),NestSettings(left_bottom=9))


def test_print_layout():
    s=NestSettings(layout='print');p,_=N.generate(s)
    shapes=[solid(x,{}, {}) for x in p]
    for i,x in enumerate(shapes):
        assert x.BoundingBox().zmin==pytest.approx(0,abs=1e-6)
        for y in shapes[i+1:]:assert x.intersect(y).Volume()<1e-7


def test_class_and_command_contract():
    p=Project();settings=dict(chambers=2,lock_screw=False)
    cmd=TypeAdapter(MechanicalCommand).validate_python({'kind':'modular_nest',**settings})
    expected=MechanicalService().execute(p,cmd)
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.modular_nest(**settings)
    assert bridge.export()['objects']==expected.objects
    C=cad.define_assembly_generator('Nest','modular_nest',**settings,chamber_splits=[.5])
    a=C(location=(300,0,0));ids=[x.id for x in a.parts];a.update(width=110,right_open=True)
    assert [x.id for x in a.parts]==ids and a.parameters['right_open']
    assert 'chamber_splits' not in a.parameters
    before=deepcopy(bridge.export())
    with pytest.raises(ValueError):a.update(right_offset=50)
    assert bridge.export()==before
