"""Frontend-generated candidates tested by the actual project and ERC models."""
from pathlib import Path
import pytest
from forma.domain.models import Project
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
ROOT=Path(__file__).resolve().parents[2]/'examples/guided-electronics-demo'
def load(name):return Project.model_validate_json((ROOT/f'{name}.json').read_text())
def test_component_insertion_preserves_existing_project():
    p=load('base');q=load('inserted');assert q.components==p.components and q.nets==p.nets and q.instances[:-1]==p.instances and q.cad_objects==p.cad_objects
    assert len(q.instances)==3 and q.instances[-1].id=='sensor2'
    r=LayoutService(CircuitService()).plan(q);assert not any(i.code=='OVERLAP' for i in r.issues)
    assert not any(w['severity']=='error' for w in CircuitService().analyze(q)['warnings'])
def test_extension_preserves_network_identity_and_endpoints():
    p=load('inserted');q=load('good');assert len(p.nets)==len(q.nets) and q.instances==p.instances
    before=next(n for n in p.nets if n.id=='net-GND');after=next(n for n in q.nets if n.id==before.id)
    assert after.name==before.name and after.color==before.color and after.endpoints[:-1]==before.endpoints and len(after.endpoints)==3
    assert not any(w['severity']=='error' for w in CircuitService().analyze(q)['warnings'])
def test_extension_short_is_blocked_by_erc():
    q=load('bad');assert any(w['severity']=='error' and 'corto' in w['message'] for w in CircuitService().analyze(q)['warnings'])
def test_two_extended_networks_are_valid():
    q=load('final');assert len(q.instances)==3 and len(q.nets)==4
    assert [len(n.endpoints) for n in q.nets]==[3,3,2,2]
    r=CircuitService().analyze(q);assert not any(w['severity']=='error' for w in r['warnings']);assert len(r['wires'])==6
@pytest.mark.parametrize('which',['good','final'])
def test_duplicate_pin_still_rejected_by_backend(which):
    p=load(which).model_dump();p['nets'][0]['endpoints'].append(p['nets'][1]['endpoints'][0]);
    with pytest.raises(ValueError,match='multiple nets'):Project.model_validate(p)

def test_library_add_new_definition_without_mutating_original():
    from forma.services.library import LibraryService
    from forma.services.catalog import ComponentCatalog
    p=load('base');c=ComponentCatalog().samples()[1];p=Project.model_validate({**p.model_dump(),'components':[p.components[0]],'instances':[p.instances[0]],'nets':[]})
    before=p.model_dump_json();q=LibraryService(None,None).add_to_project(p,c,False)
    assert p.model_dump_json()==before and q.instances==p.instances and q.components==[p.components[0],c]
    with pytest.raises(ValueError,match='già'):LibraryService(None,None).add_to_project(q,c,False)
