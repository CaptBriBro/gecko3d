import pytest
from forma.domain.models import Component, Instance, Pin, Net, Endpoint, Project
from forma.domain.schematic import SchematicCommand
from forma.services.schematic import SchematicService
from forma.services.manufacturing import ManufacturingService
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService


def fixture(method='jumper'):
    c=Component(id='m',name='Module',width=4,length=4,height=3,verified=True,pins=[Pin(number='1',name='GND',kind='ground',voltage=0,x=0,y=0),Pin(number='2',name='VCC',kind='power_in',voltage=3.3,x=0,y=2.54)])
    return Project(method=method,components=[c],instances=[Instance(id=i,label=i.upper(),component_id='m',x=x,y=0) for i,x in [('a',0),('b',10.16),('c',20.32)]])

def e(i,p='1'):return Endpoint(instance_id=i,pin=p)
def edit(p,action,**kw):return SchematicService().edit(p,SchematicCommand(action=action,**kw)).project

def test_create_extend_disconnect_atomic():
    p=fixture();q=edit(p,'connect',first=e('a'),second=e('b'));assert not p.nets
    assert len(q.nets)==1 and len(q.nets[0].endpoints)==2
    r=edit(q,'connect',first=e('a'),second=e('c'));assert len(r.nets[0].endpoints)==3 and len(q.nets[0].endpoints)==2
    r=edit(r,'disconnect',first=e('a'));assert len(r.nets[0].endpoints)==2
    r=edit(r,'disconnect',first=e('b'));assert not r.nets

def test_refuse_implicit_merge_and_validate():
    p=edit(fixture(),'connect',first=e('a'),second=e('b'))
    p=edit(p,'connect',first=e('a','2'),second=e('b','2'))
    with pytest.raises(ValueError):edit(p,'connect',first=e('a'),second=e('a','2'))
    with pytest.raises(ValueError):edit(p,'connect',first=e('c'),second=e('missing'))
    assert len(p.nets)==2
    q=edit(p,'merge',net_id=p.nets[0].id,other_net_id=p.nets[1].id)
    assert len(q.nets)==1 and len(q.nets[0].endpoints)==4
    assert any(x['severity']=='error' for x in CircuitService().analyze(q)['warnings'])
    q=edit(q,'rename',net_id=q.nets[0].id,name='Merged');assert q.nets[0].name=='Merged'
    q=edit(q,'delete',net_id=q.nets[0].id);assert not q.nets

def test_manufacturing_uses_physical_plan():
    p=edit(fixture(),'connect',first=e('a'),second=e('b'));circuit=CircuitService();layout=LayoutService(circuit)
    result=ManufacturingService(layout,circuit).report(p);plan=layout.plan(p)
    assert result.bom[0].quantity==3 and result.bom[0].references==['A','B','C']
    assert result.connections==plan.connections and result.total_wire_mm==sum(c.cut_length_mm or 0 for c in plan.connections)
    assert result.planned_connections==1 and result.ready_for_review and not result.production_ready

def test_unresolved_not_counted_as_wire():
    p=edit(fixture('perfboard'),'connect',first=e('a'),second=e('b'));p.instances[1].x+=.8
    c=CircuitService();r=ManufacturingService(LayoutService(c),c).report(p)
    assert r.unresolved_connections==1 and r.total_wire_mm==0 and not r.ready_for_review
    assert not any(m.description=='Filo isolato' for m in r.materials)

def test_empty_circuit_not_ready():
    c=CircuitService();r=ManufacturingService(LayoutService(c),c).report(fixture());assert not r.ready_for_review


def test_symbol_positions_are_saved_checked_and_left_out_of_empty_fingerprints():
    from forma.domain.models import SymbolPlace
    from forma.services.history import ProjectFingerprint
    p = fixture()
    before = ProjectFingerprint.snapshot(p)
    assert 'schematic' not in before
    r = SchematicService().edit(p, SchematicCommand(action='place', places={'a': SymbolPlace(x=120, y=-40, rotation=90)}))
    assert r.project.schematic['a'].rotation == 90 and p.schematic == {}
    assert ProjectFingerprint.snapshot(r.project)['schematic'] == {'a': {'x': 120.0, 'y': -40.0, 'rotation': 90}}
    with pytest.raises(ValueError, match='inesistente'):
        SchematicService().edit(p, SchematicCommand(action='place', places={'nope': SymbolPlace()}))
    with pytest.raises(ValueError):
        SymbolPlace(rotation=45)
