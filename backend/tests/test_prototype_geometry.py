import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.prototyping import PrototypeRecipe
from forma.services.prototyping import PrototypeService
from forma.domain.assets import Footprint, FootprintPad


def project():
    c=Component(id='dip',name='DIP example',width=5,length=7,height=3,pins=[Pin(number=str(i+1),name=str(i+1),x=x,y=y) for i,(x,y) in enumerate([(-3.81,-2.54),(-3.81,0),(3.81,0),(3.81,-2.54)])])
    return Project(components=[c],instances=[Instance(id='u1',label='U1',component_id='dip')],nets=[])

def board(**kw):
    d=dict(id='bb',kind='breadboard',rows=8,columns=10,split=5,hole_diameter=1,x_positions=[0,2.54,5.08,7.62,10.16,17.78,20.32,22.86,25.4,27.94],thickness=8)
    d.update(kw);return d

def mount(**kw):
    d=dict(instance_id='u1',anchor=dict(board='bb',row=2,column=4),anchor_pin='1',lead_diameter=.6)
    d.update(kw);return d

def run(p=None,boards=None,mounts=None,**kw):
    return PrototypeService().check(p or project(),PrototypeRecipe(boards=boards if boards is not None else [board()],mounts=mounts if mounts is not None else [mount()],**kw))

def codes(report):return {i['code'] for i in report['geometry']['issues']}

def test_dip_real_gap():
    r=run();assert r['geometry']['valid'] and r['placed_pins']==4
    assert [(p['row'],p['column']) for p in r['geometry']['bodies'][0]['pins']]==[(2,4),(3,4),(3,5),(2,5)]

def test_wrong_gap_rejected():
    r=run(boards=[board(x_positions=None)]);assert 'PIN_OFF_GRID' not in codes(r) # DIP may fit three grid columns, not necessarily straddle gap
    assert r['geometry']['bodies'][0]['pins'][-1]['column']==7
    # Non-integral gap prevents exact matching.
    b=board(x_positions=[0,2.54,5.08,7.62,10.16,16,18.54,21.08,23.62,26.16])
    r=run(boards=[b]);assert 'PIN_OFF_GRID' in codes(r) and r['placed_pins']==0

def test_rotation_180():
    r=run(mounts=[mount(rotation=180,anchor=dict(board='bb',row=4,column=5))]);assert r['geometry']['valid'];assert r['geometry']['bodies'][0]['pins'][2]['column']==4

def test_bottom_mirror():
    b=board(kind='perfboard',split=None,x_positions=None,thickness=2)
    r=run(boards=[b],mounts=[mount(side='bottom',anchor=dict(board='bb',row=2,column=5))]);assert r['geometry']['valid'];a=r['geometry']['bodies'][0];assert a['pins'][-1]['column']==2 and a['bounds'][5]==-2

def test_bottom_breadboard_rejected():
    with pytest.raises(ValueError):run(mounts=[mount(side='bottom')])

def test_lead_size():
    r=run(mounts=[mount(lead_diameter=1.2)]);assert 'LEAD_TOO_LARGE' in codes(r) and r['placed_pins']==0

def test_unknown_diameter_warns():
    r=run(mounts=[mount(lead_diameter=None)]);assert 'LEAD_FIT_UNKNOWN' in codes(r) and r['geometry']['valid']

def test_overhang():
    p=project();p.components[0].length=40
    r=run(p=p);assert 'BODY_OUTSIDE_BOARD' in codes(r)

def test_body_and_board_collisions():
    p=project();p.instances.append(Instance(id='u2',label='U2',component_id='dip'))
    r=run(p=p,mounts=[mount(),mount(instance_id='u2')]);assert 'BODY_COLLISION' in codes(r) and any(i['code']=='HOLE_OCCUPIED' for i in r['issues'])
    r=run(boards=[board(),board(id='b2')]);assert 'BOARD_COLLISION' in codes(r)
    r=run(boards=[board(),board(id='b2',origin=(0,0,9))]);assert 'BODY_BOARD_COLLISION' in codes(r) and 'BOARD_COLLISION' not in codes(r)

def test_explicit_coordinates_and_rotated_wire_length():
    r=run(boards=[board(),board(id='b2',origin=(50,0,0),rotation=90)],mounts=[],wires=[dict(first=dict(board='bb',row=0,column=0),second=dict(board='b2',row=1,column=0),kind='jumper')]);assert r['wires'][0]['straight_mm']==47.46

def test_bad_axes():
    for x in ([0,1],[0,2,1,3,4,5,6,7,8,9],[1,2,3,4,5,6,7,8,9,10]):
        with pytest.raises(ValueError):run(boards=[board(x_positions=x)])

def test_double_manual_mount_rejected():
    with pytest.raises(ValueError):run(placements=[dict(endpoint=dict(instance_id='u1',pin='1'),hole=dict(board='bb',row=2,column=4))])

def test_ambiguous_hole():
    p=project();p.components[0].pins[1].y=-2.24
    r=run(p=p,boards=[board(y_positions=[0,1,2,2.4,5,8,10,12])],mounts=[mount(tolerance=.5)]);assert 'AMBIGUOUS_HOLE' in codes(r)

def test_footprint_source_and_smd_rejection():
    p=project();c=p.components[0];c.footprint=Footprint(name='test',filename='test.kicad_mod',width=9,length=7,origin=[0,0],pads=[FootprintPad(number=q.number,kind='thru_hole',shape='circle',x=q.x,y=q.y,width=1.5,length=1.5,drill=[.8]) for q in c.pins]);assert run(p=p,mounts=[mount(source='footprint')])['geometry']['valid']
    c.footprint.pads[0].kind='smd';assert 'UNSUPPORTED_PAD' in codes(run(p=p,mounts=[mount(source='footprint')]))

def test_generated_pins_share_netlist_and_no_mutation():
    p=project();p.nets=[Net(id='n',name='test',endpoints=[Endpoint(instance_id='u1',pin='1'),Endpoint(instance_id='u1',pin='4')])]
    # Copper groups explicitly join only the two wanted holes.
    b=board(split=None,groups=[[(2,4),(2,5)]])
    rec=PrototypeRecipe(boards=[b],mounts=[mount()]);before=p.model_dump_json();data=rec.model_dump_json()
    r=PrototypeService().check(p,rec);assert r['complete'] and r['geometry']['valid']
    assert p.model_dump_json()==before and rec.model_dump_json()==data and r==PrototypeService().check(p,PrototypeRecipe.model_validate_json(data))

def test_pcb_configurable_ring_and_drill_clearance():
    from forma.domain.models import LayoutSettings
    from forma.domain.layout import BoardBounds,Pad
    from forma.electronics.drc import BoardRules
    b=BoardBounds(xmin=-5,ymin=-5,xmax=5,ymax=5,thickness=1.6,bottom_z=0)
    pads=[Pad(endpoint=Endpoint(instance_id=i,pin='1'),label=i,x=x,y=0,width=1.5,length=1.5,drill=1,net_id='same') for i,x in [('a',0),('b',1.3)]]
    assert BoardRules().check(b,LayoutSettings(),pads,[])==[]
    issues=BoardRules().check(b,LayoutSettings(min_annular_ring=.3,min_drill_clearance=.4),pads,[])
    assert {i[0] for i in issues}=={'ANNULAR_RING','DRILL_CLEARANCE'}

def test_pcb_stricter_via_rule_blocks_export():
    from test_pcb import fixture_project
    from forma.services.layout import LayoutService
    from forma.services.electronics import CircuitService
    p=fixture_project();service=LayoutService(CircuitService());assert service.plan(p).fabrication_exportable
    p.layout.min_annular_ring=.3
    r=service.plan(p);assert not r.fabrication_exportable and any(i.code=='VIA_RING' for i in r.issues)
