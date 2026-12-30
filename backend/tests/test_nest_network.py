"""Persistent translation-only nest mates: geometry, rollback and domain reload."""
from copy import deepcopy
import pytest
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from pydantic import TypeAdapter


def kit():
    bridge=Bridge([], '',Project().model_dump(mode='json'));cad=bridge.install()['cad']
    C=cad.define_assembly_generator('Nest','modular_nest',width=100,length=64,chambers=1,screw_count=0,lock_screw=False,top_enabled=True,bottom_enabled=True,left_offset=0,right_offset=0,top_offset=0,bottom_offset=0)
    return bridge,C


def test_chain_realign_serialization_and_release():
    b,C=kit();a=C(name='A');c=C(name='B',location=(300,0,0));d=C(name='C',location=(600,0,0))
    c.mate_nest(a);d.mate_nest(c,axis='x')
    ids=[x.id for x in c.parts];assert c.location==pytest.approx((100.25,0,0));assert d.location==pytest.approx((200.5,0,0))
    a.update(width=110);assert c.location==pytest.approx((105.25,0,0));assert d.location==pytest.approx((205.5,0,0));assert [x.id for x in c.parts]==ids
    p=Project.model_validate(b.export()['project']);assert Project.model_validate_json(p.model_dump_json())==p
    c.release_mate();old=c.location;a.update(width=108);assert c.location==old


def test_axis_y_and_incompatible_update_rollback():
    b,C=kit();a=C(name='A');c=C(name='B',location=(0,300,0));c.mate_nest(a,axis='y');assert c.location==pytest.approx((0,64.25,0))
    a.update(length=70);assert c.location==pytest.approx((0,67.25,0))
    before=deepcopy(b.export())
    with pytest.raises(ValueError,match='Interfacce incompatibili'):a.update(opening_width=13)
    assert b.export()==before
    with pytest.raises(ValueError,match='Attacchi richiesti disabilitati'):a.update(top_enabled=False)
    assert b.export()==before


def test_occupied_port_and_cycle():
    b,C=kit();a=C(name='A');c=C(name='B',location=(300,0,0));d=C(name='C',location=(600,0,0));c.mate_nest(a)
    before=deepcopy(b.export())
    with pytest.raises(ValueError,match='Attacco modulo già occupato'):d.mate_nest(a)
    assert b.export()==before
    with pytest.raises(ValueError,match='Ciclo'):a.mate_nest(c)
    assert b.export()==before


def test_tampered_position_and_command_type():
    b,C=kit();a=C(name='A');c=C(name='B',location=(300,0,0));c.mate_nest(a)
    p=deepcopy(b.export()['project']);next(i for i in p['cad_assembly_instances'] if i['name']=='B')['location'][0]+=1
    with pytest.raises(ValueError,match='Posizione modulo incoerente'):Project.model_validate(p)
    assert TypeAdapter(TemplateCommand).validate_python(dict(kind='assembly_nest_mate',instance=c.id,parent=a.id,axis='x')).axis=='x'
