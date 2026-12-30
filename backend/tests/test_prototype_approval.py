import pytest
from forma.domain.prototyping import PrototypeRecipe,PrototypeRoutingOptions
from forma.services.prototype_routing import route_prototype,approve_prototype
from test_prototyping_erc import project,board,placement,wire

def example():
    p=project();r=PrototypeRecipe(boards=[board('s','stripboard',cuts=[(1,2)])],placements=[placement(i,'s',0,c) for i,c in zip('abcd',[0,1,3,4])],wires=[wire(('s',1,0),('s',1,1),'soldered_wire')]);return p,r

def options(**kw):return PrototypeRoutingOptions(**{'suggest_strip_cuts':True,'allow_wired_strip_cuts':True,**kw})

def test_wired_strip_preserved_and_approved():
    p,r=example();before=p.model_dump_json(),r.model_dump_json();o=options();x=route_prototype(p,r,o)
    assert x['status']=='complete' and x['cuts_added'] and x['recipe']['boards'][0]['cuts'][0]==[1,2]
    assert x['recipe']['wires'][0]==r.wires[0].model_dump(mode='json')
    assert approve_prototype(p,r,o,x['approval_token'],confirmed=True)==x
    assert (p.model_dump_json(),r.model_dump_json())==before

def test_approval_and_stale():
    p,r=example();o=options();x=route_prototype(p,r,o)
    with pytest.raises(ValueError,match='esplicita'):approve_prototype(p,r,o,x['approval_token'])
    p.name='Changed'
    with pytest.raises(ValueError,match='obsoleta'):approve_prototype(p,r,o,x['approval_token'],confirmed=True)

def test_fixed_short_rejected():
    p,r=example();r.wires.append(wire_model:=type(r.wires[0]).model_validate(wire(('s',0,0),('s',0,4),'soldered_wire')))
    x=route_prototype(p,r,options());assert x['status']=='blocked' and not x['cuts_added'] and x['recipe']==r.model_dump(mode='json')
    assert any(d['code']=='FIXED_CONNECTIVITY_CONFLICT' for d in x['diagnostics'])

def test_cut_budget():
    p,r=example();x=route_prototype(p,r,options(max_new_cuts=0));assert x['status']=='blocked' and not x['cuts_added']
    assert any(d['code']=='CUT_LIMIT' for d in x['diagnostics'])

def test_partial_approval():
    p=project();r=PrototypeRecipe(boards=[board('s','perfboard')],placements=[placement(i,'s',0,c) for i,c in zip('abcd',[0,1,3,4])]);o=options(max_new_wires=0);x=route_prototype(p,r,o);assert x['status']=='partial'
    with pytest.raises(ValueError,match='parziale'):approve_prototype(p,r,o,x['approval_token'],confirmed=True)
    assert approve_prototype(p,r,o,x['approval_token'],confirmed=True,allow_partial=True)==x

def test_options_are_bound_to_approval():
    p,r=example();x=route_prototype(p,r,options())
    with pytest.raises(ValueError,match='obsoleta'):approve_prototype(p,r,options(pair_budget=10),x['approval_token'],confirmed=True)
