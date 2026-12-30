import pytest
from forma.domain.prototyping import PrototypeRecipe, PrototypeRoutingOptions
from forma.services.prototype_routing import route_prototype
from forma.services.prototyping import PrototypeService
from test_prototyping_erc import project, board, placement, wire


def recipe(boards, places, wires=()):
    return PrototypeRecipe(boards=boards,placements=places,wires=list(wires))


def test_two_breadboards_free_holes_and_purity():
    p=project(); r=recipe([board(),board('b2',origin=(40,0,0))], [placement('a','b',0,0),placement('b','b2',0,0),placement('c','b',1,5),placement('d','b2',1,5)])
    old=p.model_dump_json(),r.model_dump_json(); result=route_prototype(p,r)
    assert result['status']=='complete' and len(result['added'])==2
    assert all(w['wire']['kind']=='jumper' for w in result['added'])
    assert result['after']['complete'] and (p.model_dump_json(),r.model_dump_json())==old
    assert result==route_prototype(p,r)
    assert not route_prototype(p,PrototypeRecipe.model_validate(result['recipe']))['added']


def test_hybrid_and_bridge():
    p=project();r=recipe([board(),board('p','perfboard',origin=(40,0,0))],[placement('a','b',0,0),placement('b','p',0,0),placement('c','p',2,0),placement('d','p',2,1)])
    result=route_prototype(p,r)
    assert result['status']=='complete' and {w['wire']['kind'] for w in result['added']}=={'hybrid_wire','solder_bridge'}


def test_manual_wires_preserved():
    r=recipe([board(),board('p','perfboard',origin=(40,0,0))],[placement('a','b',0,0),placement('b','p',0,0),placement('c','p',2,0),placement('d','p',2,1)],[wire(('b',0,1),('p',0,0))]);result=route_prototype(project(),r)
    assert result['status']=='complete' and len(result['added'])==1
    assert result['recipe']['wires'][0]==r.wires[0].model_dump(mode='json')


def test_existing_short_blocks():
    r=recipe([board()],[placement(i,'b',0,c) for i,c in zip('abcd',range(4))]); result=route_prototype(project(),r)
    assert result['status']=='blocked' and not result['added'] and result['recipe']==r.model_dump(mode='json')


def test_missing_pin_blocks():
    r=recipe([board()],[placement('a','b',0,0)]); assert route_prototype(project(),r)['status']=='blocked'


def test_geometry_blocks():
    r=recipe([board(),board('b2')],[placement('a','b',0,0),placement('b','b2',0,0),placement('c','b',1,0),placement('d','b2',1,0)]); assert route_prototype(project(),r)['status']=='blocked'


def test_full_breadboard_group_not_reused():
    r=recipe([dict(id='b',kind='breadboard',rows=4,columns=2,split=1)],[placement(i,'b',j,0) for j,i in enumerate('abcd')]);result=route_prototype(project(),r)
    assert result['status']=='partial' and not result['added']


def test_length_budget_and_wire_budget():
    r=recipe([board('p','perfboard')],[placement(i,'p',0,c) for i,c in zip('abcd',[0,1,6,9])]);p=project()
    assert route_prototype(p,r,PrototypeRoutingOptions(max_wire_length=1))['status']=='partial'
    result=route_prototype(p,r,PrototypeRoutingOptions(max_new_wires=1));assert result['status']=='partial' and len(result['added'])==1
    assert any(d['code']=='ROUTE_LIMIT' for d in result['diagnostics'])


def test_bridge_disable_and_nonuniform_span():
    r=recipe([board('p','perfboard',x_positions=[0,5,10,15,20,25,30,35,40,45])],[placement(i,'p',r,c) for i,r,c in [('a',0,0),('b',0,1),('c',1,0),('d',2,0)]])
    result=route_prototype(project(),r); assert {w['wire']['kind'] for w in result['added']}=={'soldered_wire','solder_bridge'}
    result=route_prototype(project(),r,PrototypeRoutingOptions(prefer_solder_bridges=False));assert all(w['wire']['kind']=='soldered_wire' for w in result['added'])


def test_explicit_cuts_split_native_group():
    r=recipe([board('p','stripboard',cuts=[(0,1)])],[placement(i,'p',0,c) for i,c in zip('abcd',[0,1,2,3])]);assert PrototypeService().check(project(),r)['complete']
    assert route_prototype(project(),r)['status']=='complete'
    r.boards[0].cuts=[]; assert route_prototype(project(),r)['status']=='blocked'


@pytest.mark.parametrize('cuts', [[(0,9)],[(4,0)],[(0,1),(0,1)]])
def test_invalid_cuts(cuts):
    with pytest.raises(ValueError): recipe([board('p','stripboard',cuts=cuts)],[])


def test_no_bridge_over_explicit_cut():
    r=recipe([dict(id='s',kind='stripboard',rows=2,columns=2,cuts=[(0,0)])],[placement(i,'s',rr,c) for i,rr,c in [('a',0,0),('b',0,1),('c',1,0),('d',1,1)]])
    result=route_prototype(project(),r);assert result['status']=='complete' and result['added'][0]['wire']['kind']=='soldered_wire'


def test_budget_exhaustion(monkeypatch):
    import forma.services.prototype_routing as routing
    monkeypatch.setattr(routing,'PAIR_BUDGET',1)
    r=recipe([board()],[placement('a','b',0,0),placement('b','b',1,0),placement('c','b',2,0),placement('d','b',3,0)])
    result=route_prototype(project(),r); assert result['candidate_checks']==1 and result['status']=='partial'


def test_three_island_chain_and_pad_limit():
    from forma.domain.models import Endpoint
    p=project();p.nets[0].endpoints.append(Endpoint(instance_id='c',pin='1'));p.nets=p.nets[:1]
    r=recipe([board('p','perfboard')],[placement(i,'p',0,j) for i,j in [('a',0),('b',2),('c',4)]])
    # With one spare use per occupied solder pad, a three-terminal chain may be impossible;
    # no unsafe duplicate capacity may be silently introduced.
    result=route_prototype(p,r,PrototypeRoutingOptions(solder_pad_capacity=2)); assert result['status']=='partial' and len(result['added'])==1
    result=route_prototype(p,r); assert result['status']=='complete' and len(result['added'])==2


def test_opt_in_strip_cuts_resolve_native_short():
    r=recipe([board('s','stripboard')],[placement(i,'s',0,c) for i,c in zip('abcd',[0,1,3,4])]);p=project()
    assert route_prototype(p,r)['status']=='blocked'
    result=route_prototype(p,r,PrototypeRoutingOptions(suggest_strip_cuts=True))
    assert result['status']=='complete' and result['cuts_added']==[dict(board='s',row=0,column=1)]
    assert result['after']['complete'] and not r.boards[0].cuts and not result['added']


def test_opt_in_cuts_do_not_modify_manually_wired_stripboard():
    r=recipe([board('s','stripboard')],[placement(i,'s',0,c) for i,c in zip('abcd',[0,1,3,4])],[wire(('s',1,0),('s',1,1),'soldered_wire')]);p=project()
    result=route_prototype(p,r,PrototypeRoutingOptions(suggest_strip_cuts=True))
    assert result['status']=='blocked' and not result['cuts_added'] and result['recipe']==r.model_dump(mode='json')


def test_cut_plan_rollback_if_external_short_remains():
    r=recipe([board('s','stripboard'),board('b',origin=(40,0,0))],[placement('a','s',0,0),placement('c','s',0,2),placement('b','b',0,0),placement('d','b',0,1)])
    result=route_prototype(project(),r,PrototypeRoutingOptions(suggest_strip_cuts=True));assert result['status']=='blocked' and not result['cuts_added'] and result['recipe']==r.model_dump(mode='json')


def test_hybrid_termination_length_and_kind_validation():
    p=project();r=recipe([board(),board('p','perfboard',origin=(40,0,0),thickness=3)],[placement('a','b',0,0),placement('b','p',0,0),placement('c','p',2,0),placement('d','p',2,1)])
    result=route_prototype(p,r); added=result['added'][0]
    assert added['wire']['kind']=='hybrid_wire'
    assert result['after']['wires'][0]['termination_mm']==added['straight_mm']
    assert result['after']['wires'][0]['straight_mm']<added['straight_mm']
    with pytest.raises(ValueError):
        recipe([board()],[],[wire(('b',0,0),('b',1,0),'hybrid_wire')])


def test_route_from_mounted_pin_does_not_use_hole_under_body():
    from test_prototype_geometry import project as dip_project, board as dip_board, mount
    from forma.domain.models import Net, Endpoint
    p=dip_project();p.nets=[Net(id='n',name='n',endpoints=[Endpoint(instance_id='u1',pin='1'),Endpoint(instance_id='u1',pin='3')])]
    r=PrototypeRecipe(boards=[dip_board()],mounts=[mount()])
    result=route_prototype(p,r);assert result['status']=='complete' and len(result['added'])==1
    w=result['added'][0]['wire']
    body=result['before']['geometry']['bodies'][0]['rect']; xs=r.boards[0].x_positions
    for end in (w['first'],w['second']):
        x=xs[end['column']];y=end['row']*r.boards[0].pitch
        assert not (body[0]<=x<=body[2] and body[1]<=y<=body[3])
