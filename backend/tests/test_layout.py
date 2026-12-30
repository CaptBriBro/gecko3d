"""Regression tests for the physical layout and its shared mechanical envelope."""
from math import hypot
from shapely.geometry import LineString, Point
from forma.domain.models import Project, Component, Instance, Pin, Net, Endpoint
from forma.domain.layout import BoardBounds, Pad
from forma.domain.models import LayoutSettings
from forma.electronics.routing import CopperRouter
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
from forma.services.assembly import AssemblyService
from forma.services.enclosure import EnclosureService
from forma.services.cad import CadService


def project(method='jumper', bad_grid=False):
    c=Component(id='m',name='Test module',width=4,length=4,height=3,pins=[Pin(number='1',name='GND',kind='ground',voltage=0,x=0,y=0)],verified=True)
    a=Instance(id='a',label='A',component_id=c.id,x=0,y=0)
    b=Instance(id='b',label='B',component_id=c.id,x=10.16+(0.7 if bad_grid else 0),y=0)
    n=Net(id='g',name='GND',endpoints=[Endpoint(instance_id=a.id,pin='1'),Endpoint(instance_id=b.id,pin='1')])
    return Project(method=method,components=[c],instances=[a,b],nets=[n])


def test_jumper_bounds_and_lengths():
    p=project();plan=LayoutService(CircuitService()).plan(p)
    assert plan.complete and not plan.production_ready and not plan.board
    c=plan.connections[0]
    assert c.status=='planned' and c.length_mm>10.16 and c.cut_length_mm>=c.length_mm*1.15-.01
    assert plan.max_z>plan.mounting_z+p.components[0].height
    enclosure=EnclosureService().generate(p)
    assert enclosure['dimensions_mm'][2]>=plan.max_z+p.enclosure.headroom+p.enclosure.lid-.001
    assert len(enclosure['printable_ids'])==2  # fused rails, separate lid
    assembly=AssemblyService(CircuitService(),CadService()).preview(p)
    assert not assembly['errors'] and assembly['wires'][0]['points']==[list(v) for v in c.points]
    assert any(m.get('radius') for m in assembly['meshes'])
    assert not CadService().mesh(enclosure['objects'])['errors']


def test_perfboard_alignment_and_underboard_clearance():
    plan=LayoutService(CircuitService()).plan(project('perfboard'))
    assert plan.complete and plan.board and plan.pads[1].hole==(4,0)
    assert plan.connections[0].kind=='soldered_wire'
    assert min(p[2] for p in plan.connections[0].points)-plan.settings.wire_diameter/2>=1.6
    bad=LayoutService(CircuitService()).plan(project('perfboard',True))
    assert not bad.complete and any(i.code=='OFF_GRID' for i in bad.issues)
    assert bad.connections[0].status=='unrouted'


def test_pcb_route_avoids_foreign_pad():
    board=BoardBounds(xmin=-3,ymin=-5,xmax=13,ymax=5,thickness=1.6,bottom_z=3)
    settings=LayoutSettings()
    def pad(key,x,y,net):return Pad(endpoint=Endpoint(instance_id=key,pin='1'),label=key,x=x,y=y,net_id=net)
    a,b,foreign=pad('a',0,0,'n'),pad('b',10,0,'n'),pad('c',5,0,'other')
    router=CopperRouter(board,settings,[a,b,foreign]);path=router.route(a,b,'n')
    assert path and path[0]==(0,0) and path[-1]==(10,0)
    clearance=settings.pad_diameter/2+settings.track_width/2+settings.clearance
    assert LineString(path).distance(Point(5,0))>=clearance-1e-6
    assert all(x[0]==y[0] or x[1]==y[1] for x,y in zip(path,path[1:]))


def test_pcb_reports_conflict():
    p=project('pcb');c=p.components[0];c.pins.append(Pin(number='2',name='Other',x=.3,y=0))
    plan=LayoutService(CircuitService()).plan(p)
    assert not plan.complete and any(i.code=='PAD_CLEARANCE' for i in plan.issues)
    assert plan.connections[0].status=='unrouted'


def test_pcb_route_and_legacy_settings():
    p=project('pcb');raw=p.model_dump();raw.pop('layout');p=Project.model_validate(raw)
    plan=LayoutService(CircuitService()).plan(p)
    assert plan.complete and plan.board and plan.connections[0].kind=='copper'
    assert plan.connections[0].length_mm==10.16
    assert plan.mounting_z==plan.board.bottom_z+plan.board.thickness
