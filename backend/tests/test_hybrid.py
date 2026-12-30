import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.hybrid import HybridRecipe,HybridWire,CarrierTerminal
from forma.domain.prototyping import PrototypeRoutingOptions
from forma.services.hybrid import compile_hybrid,check_hybrid,route_hybrid,approve_hybrid


def ep(i,p='1'):return dict(instance_id=i,pin=p)
def term(i,mode='internal',p='1'):return dict(endpoint=ep(i,p),mode=mode)
def hole(b,r,c):return dict(board=b,row=r,column=c)
def placement(i,b,r,c):return dict(endpoint=ep(i),hole=hole(b,r,c))
def wire(a,b,kind):
    return HybridWire(first=hole(*a),second=hole(*b),kind=kind,first_terminal=ep(('s','t')[a[2]]) if a[0]=='PCB' else None,second_terminal=ep(('s','t')[b[2]]) if b[0]=='PCB' else None)
def comp(i,kind=None):
    fp=Footprint(name=i,filename=i+'.kicad_mod',width=2,length=2,origin=[0,0],pads=[FootprintPad(number='1',kind=kind,shape='circle',x=0,y=0,width=1.6,length=1.6,drill=[.8] if kind=='thru_hole' else [],layers=['*.Cu'] if kind=='thru_hole' else ['F.Cu'])]) if kind else None
    return Component(id=i,name=i,width=2,length=2,height=2,verified=True,pins=[Pin(number='1',name='1',kind='passive')],footprint=fp)

def fixture():
    # Synthetic components, not an electrical circuit.
    p=Project(components=[comp('SMD','smd'),comp('THT','thru_hole'),comp('external'),comp('module')],instances=[Instance(id=i,label=i,component_id=c,x=x) for i,c,x in [('s','SMD',0),('t','THT',10),('a','external',0),('b','external',0),('m','module',0),('c','external',0)]],nets=[Net(id='n1',name='SIG',endpoints=[Endpoint(**ep(i)) for i in ('s','t','a')]),Net(id='n2',name='GND',endpoints=[Endpoint(**ep(i)) for i in ('b','m','c')])])
    r=HybridRecipe(boards=[dict(id='BB',kind='breadboard',rows=4,columns=10,split=5,origin=(30,0,0)),dict(id='MF',kind='perfboard',rows=3,columns=4,origin=(80,0,0))],carriers=[dict(id='PCB',kind='pcb',instances=['s','t'],terminals=[term('s'),term('t','solder')]),dict(id='MOD',kind='module',instances=['m'],terminals=[term('m','plug')],origin=(57,0,0))],placements=[placement('a','BB',0,0),placement('b','BB',2,0),placement('c','MF',0,0)])
    return p,r

def test_actual_pcb_copper_and_hybrid_routing():
    p,r=fixture();before=check_hybrid(p,r);assert before['physical']['geometry']['valid'];assert not before['physical']['complete']
    pcb=before['carriers'][0];assert pcb['internal_groups']==[[[0,0],[0,1]]] and pcb['layout']['connections'][0]['copper']
    old=p.model_dump_json(),r.model_dump_json();proposal=route_hybrid(p,r);assert proposal['status']=='complete' and len(proposal['added'])==3
    assert {a['wire']['kind'] for a in proposal['added']}=={'hybrid_wire','jumper'}
    assert all(not(h['board']=='PCB' and h['column']==0) for a in proposal['added'] for h in (a['wire']['first'],a['wire']['second']))
    assert (p.model_dump_json(),r.model_dump_json())==old
    assert route_hybrid(p,r)==proposal
    assert check_hybrid(p,HybridRecipe.model_validate(proposal['recipe']))['physical']['complete']

def test_approval_and_snapshot():
    p,r=fixture();o=PrototypeRoutingOptions();proposal=route_hybrid(p,r,o)
    with pytest.raises(ValueError,match='esplicita'):approve_hybrid(p,r,o,proposal['approval_token'])
    assert approve_hybrid(p,r,o,proposal['approval_token'],confirmed=True)==proposal
    p.instances[1].x+=1
    with pytest.raises(ValueError,match='obsoleta'):approve_hybrid(p,r,o,proposal['approval_token'],confirmed=True)

def test_no_exposed_pad_partial():
    p,r=fixture();r.carriers[0].terminals[1].mode='internal';proposal=route_hybrid(p,r);assert proposal['status']=='partial' and not proposal['after']['nets'][0]['connected']

def test_smd_rejects_external_solder():
    p,r=fixture();r.carriers[0].terminals[0].mode='solder'
    with pytest.raises(ValueError,match='non THT'):check_hybrid(p,r)

def test_internal_terminal_not_wirable():
    p,r=fixture();r.wires=[wire(('PCB',0,0),('BB',0,1),'hybrid_wire')]
    with pytest.raises(ValueError,match='interno'):check_hybrid(p,r)

def test_wrong_termination_rejected():
    p,r=fixture();r.wires=[wire(('PCB',0,1),('BB',0,1),'jumper')]
    with pytest.raises(ValueError,match='Terminazioni'):check_hybrid(p,r)

def test_drc_rejects_pcb():
    p,r=fixture();p.instances[1].x=0
    with pytest.raises(ValueError,match='PCB non validato'):check_hybrid(p,r)

def test_unverified_pcb_rejected():
    p,r=fixture();p.components[0].verified=False
    with pytest.raises(ValueError,match='PCB non validato'):check_hybrid(p,r)

def test_incomplete_terminal_list_rejected():
    p,r=fixture();r.carriers[0].terminals.pop()
    with pytest.raises(ValueError,match='tutti i pin'):check_hybrid(p,r)

def test_duplicate_assignment_rejected():
    p,r=fixture();r.carriers[1].instances=['t'];r.carriers[1].terminals=[CarrierTerminal(**term('t','plug'))]
    with pytest.raises(ValueError,match='più carrier'):check_hybrid(p,r)

def test_overlap_blocks():
    p,r=fixture();r.carriers[1].origin=(30,0,0)
    proposal=route_hybrid(p,r);assert proposal['status']=='blocked' and any(d['code']=='BOARD_COLLISION' for d in proposal['diagnostics'])

def test_rotated_pcb_nominal_terminal_coordinates():
    p,r=fixture();r.carriers[0].rotation=90;r.carriers[0].origin=(-30,0,5);report=check_hybrid(p,r);b=next(b for b in report['physical']['geometry']['boards'] if b['id']=='PCB')
    assert b['terminals'][1]['position']==pytest.approx([-30,10,5-p.layout.board_thickness])

def test_manual_short_and_preservation():
    p,r=fixture();r.wires=[wire(('PCB',0,1),('BB',2,1),'hybrid_wire')];proposal=route_hybrid(p,r);assert proposal['status']=='blocked' and proposal['recipe']==r.model_dump(mode='json')
    r.wires=[wire(('PCB',0,1),('BB',0,1),'hybrid_wire')];proposal=route_hybrid(p,r);assert proposal['status']=='complete' and proposal['recipe']['wires'][0]==r.wires[0].model_dump(mode='json')

def test_multiple_pcbs_no_inferred_cross_board_copper():
    p,r=fixture();r.carriers[0].instances=['t'];r.carriers[0].terminals=[CarrierTerminal(**term('t','solder'))];r.carriers.append(type(r.carriers[0])(id='PCB2',kind='pcb',instances=['s'],terminals=[term('s')],origin=(-40,0,0)))
    report=check_hybrid(p,r);assert all(not c['internal_groups'] for c in report['carriers']);assert route_hybrid(p,r)['status']=='partial'


def test_terminal_identity_prevents_reordering():
    p,r=fixture();r.wires=[wire(('PCB',0,1),('BB',0,1),'hybrid_wire')]
    r.carriers[0].terminals.reverse()
    with pytest.raises(ValueError,match='Identità terminale'):check_hybrid(p,r)

def test_pcb_to_pcb_soldered():
    p,r=fixture();r.carriers[0].instances=['t'];r.carriers[0].terminals=[CarrierTerminal(**term('t','solder'))]
    p.components[0]=comp('SMD','thru_hole')
    r.carriers.append(type(r.carriers[0])(id='PCB2',kind='pcb',instances=['s'],terminals=[term('s','solder')],origin=(-40,0,0)))
    # BB and both PCB terminals are on one net; one external wire per terminal is enforced.
    proposal=route_hybrid(p,r);assert proposal['status']=='complete'
    assert all(w['wire']['first_terminal'] or w['wire']['second_terminal'] for w in proposal['added'] if 'PCB' in w['wire']['first']['board'] or 'PCB' in w['wire']['second']['board'])

def test_roundtrip_approved_recipe():
    p,r=fixture();proposal=route_hybrid(p,r);rr=HybridRecipe.model_validate_json(HybridRecipe.model_validate(proposal['recipe']).model_dump_json());assert check_hybrid(p,rr)['physical']['complete']

def test_two_pcbs_direct_solder_wire():
    p=Project(components=[comp('T','thru_hole')],instances=[Instance(id=i,label=i,component_id='T') for i in ('a','b')],nets=[Net(id='n',name='SIG',endpoints=[Endpoint(**ep(i)) for i in ('a','b')])])
    r=HybridRecipe(carriers=[dict(id=i,kind='pcb',instances=[i],terminals=[term(i,'solder')],origin=(x,0,0)) for i,x in [('a',0),('b',20)]])
    q=route_hybrid(p,r);assert q['status']=='complete' and q['added'][0]['wire']['kind']=='soldered_wire'
    assert q['added'][0]['wire']['first_terminal']==ep('a')
