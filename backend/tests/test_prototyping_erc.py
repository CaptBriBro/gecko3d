import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.prototyping import PrototypeRecipe
from forma.services.erc import ERCService
from forma.services.prototyping import PrototypeService
from forma.services.electronics import CircuitService


def ep(i,p='1'): return dict(instance_id=i,pin=p)
def hole(b,r,c): return dict(board=b,row=r,column=c)
def placement(i,b,r,c,p='1'): return dict(endpoint=ep(i,p),hole=hole(b,r,c))
def wire(a,b,kind='jumper'): return dict(first=hole(*a),second=hole(*b),kind=kind)
def project():
    c=Component(id='m',name='Test',width=4,length=4,height=3,verified=True,pins=[Pin(number='1',name='1',kind='passive')])
    return Project(components=[c],instances=[Instance(id=i,label=i,component_id='m') for i in 'abcd'],nets=[Net(id='n1',name='SIG',endpoints=[Endpoint(**ep(i)) for i in 'ab']),Net(id='n2',name='GND',endpoints=[Endpoint(**ep(i)) for i in 'cd'])])
def board(id='b',kind='breadboard',**kw): return dict(id=id,kind=kind,rows=4,columns=10,**({'split':5} if kind=='breadboard' and 'groups' not in kw else {}),**kw)
def check(boards,placements,wires=(),p=None): return PrototypeService().check(p or project(),PrototypeRecipe(boards=boards,placements=placements,wires=list(wires)))
def codes(report):return {i['code'] for i in report['issues']}

def test_breadboard_internal_contact_no_jumpers():
    r=check([board()],[placement('a','b',0,0),placement('b','b',0,4),placement('c','b',1,5),placement('d','b',1,9)])
    assert r['complete'] and not r['wires']
def test_center_gap_is_not_connected():
    r=check([board()],[placement('a','b',0,0),placement('b','b',0,5),placement('c','b',1,5),placement('d','b',1,9)])
    assert codes(r)=={'OPEN'}
def test_cross_board_jumper_and_soldered_wire():
    boards=[board(),board('p','perfboard',origin=(40,0,0))]
    places=[placement('a','b',0,0),placement('b','p',0,0),placement('c','p',2,0),placement('d','p',2,1)]
    r=check(boards,places,[wire(('b',0,1),('p',0,0)),wire(('p',2,0),('p',2,1),'soldered_wire')]); assert r['complete'] and r['boards']==2 and r['wires'][0]['straight_mm']==37.46
    assert codes(check(boards,places))=={'OPEN'}
def test_multiple_different_breadboards():
    b2=dict(id='b2',kind='breadboard',rows=7,columns=6,split=3,pitch=2)
    r=check([board(),b2],[placement('a','b',0,0),placement('b','b2',6,0),placement('c','b2',0,3),placement('d','b2',0,5)],[wire(('b',0,2),('b2',6,1))]);assert r['complete']
def test_short_across_groups_via_wire():
    r=check([board()],[placement('a','b',0,0),placement('b','b',0,1),placement('c','b',1,0),placement('d','b',1,1)],[wire(('b',0,2),('b',1,2))]);assert codes(r)=={'SHORT'} and not r['complete']
def test_short_native_group():
    r=check([board()],[placement('a','b',0,0),placement('b','b',0,1),placement('c','b',0,2),placement('d','b',0,3)]);assert codes(r)=={'SHORT'}
def test_hole_occupancy_breadboard():
    r=check([board()],[placement('a','b',0,0),placement('b','b',0,1),placement('c','b',1,0),placement('d','b',1,1)],[wire(('b',0,0),('b',0,2))]);assert codes(r)=={'HOLE_OCCUPIED'}
def test_perfboard_isolated_and_bridge():
    places=[placement('a','p',0,0),placement('b','p',0,1),placement('c','p',1,0),placement('d','p',1,1)]
    b=[board('p','perfboard')]; assert codes(check(b,places))=={'OPEN'}
    assert check(b,places,[wire(('p',0,0),('p',0,1),'solder_bridge'),wire(('p',1,0),('p',1,1),'solder_bridge')])['complete']
def test_custom_rail_split_or_strip_cuts():
    b=board('p','stripboard',groups=[[(0,0),(0,1)],[(0,2),(0,3)]])
    places=[placement(i,'p',0,c) for i,c in zip('abcd',range(4))]
    assert check([b],places)['complete'];assert 'SHORT' in codes(check([board('p','stripboard')],places))
def test_unplaced_endpoint_and_unknown_pin():
    assert 'UNPLACED' in codes(check([board()],[]))
    with pytest.raises(ValueError):check([board()],[placement('z','b',0,0)])
def test_invalid_topology_and_wire():
    with pytest.raises(ValueError):check([board(groups=[[(0,0),(0,1)],[(0,1),(0,2)]])],[])
    with pytest.raises(ValueError):check([board()],[placement('a','b',4,0)])
    with pytest.raises(ValueError):check([board()],[],[wire(('b',0,0),('b',0,1),'soldered_wire')])
    with pytest.raises(ValueError):check([board('p','perfboard')],[],[wire(('p',0,0),('p',0,2),'solder_bridge')])
def test_no_net_and_unexpected_contact():
    p=project();p.nets=p.nets[:1];r=check([board()],[placement(i,'b',0,c) for i,c in zip('abc',range(3))],p=p)
    assert 'UNEXPECTED_CONTACT' in codes(r)
    p.nets=[];assert 'NO_NETS' in codes(check([board()],[],p=p))
def test_recipe_roundtrip_and_purity():
    p=project(); before=p.model_dump_json(); recipe=PrototypeRecipe(boards=[board()],placements=[placement('a','b',0,0)])
    assert PrototypeService().check(p,recipe)==PrototypeService().check(p,PrototypeRecipe.model_validate_json(recipe.model_dump_json()))
    assert p.model_dump_json()==before

def erc_project(kinds,volts=None):
    p=project(); p.components=[Component(id=i,name=i,width=4,length=4,height=3,verified=True,pins=[Pin(number='1',name='1',kind=k,voltage=(volts or [None]*4)[j])]) for j,(i,k) in enumerate(zip('abcd',kinds))]
    for i in p.instances:i.component_id=i.id
    return p

def test_erc_conflicts_are_structured_and_shared():
    p=erc_project(['output','output','ground','power_out'],[None,None,0,5]); r=ERCService().check(p)
    assert {'OUTPUT_CONFLICT','POWER_GROUND','VOLTAGE_MISMATCH'}<=codes(r) and r['error_count']==2
    assert sum(i['severity']=='error' for i in CircuitService().analyze(p)['warnings'])==2
    assert r['issues'][0]['pins'][0]==ep('a')
def test_erc_input_supply_and_unconnected_are_warnings():
    p=erc_project(['input','input','power_in','ground']); p.nets=p.nets[:1]; r=ERCService().check(p)
    assert {'NO_DRIVER','UNCONNECTED_POWER'}<=codes(r) and r['error_count']==0
    p.nets=[Net(name='VCC',endpoints=[Endpoint(**ep(i)) for i in 'ac'])];assert 'SUPPLY_UNCONFIRMED' in codes(ERCService().check(p))
def test_erc_same_name_does_not_merge_nets():
    p=project();p.nets[1].name='sig';r=ERCService().check(p)
    assert [i['code'] for i in r['issues']].count('NET_NAME')==2 and r['net_count']==2
