from io import BytesIO
from zipfile import ZipFile
from shapely.geometry import LineString
import pytest
from forma.domain.models import Project, Component, Instance, Pin, Net, Endpoint, LayoutSettings
from forma.domain.assets import Footprint, FootprintPad
from forma.domain.layout import BoardBounds, Pad, CopperSegment, PhysicalConnection
from forma.electronics.multilayer import MultilayerRouter, route_parts
from forma.electronics.drc import BoardRules
from forma.services.layout import LayoutService
from forma.services.electronics import CircuitService


def pad(key,x,y,net,layers=('F.Cu','B.Cu')):
    return Pad(endpoint=Endpoint(instance_id=key,pin='1'),label=key,x=x,y=y,net_id=net,layers=list(layers))


def test_router_requires_via_between_smd_layers():
    a=pad('a',1,1,'n',('F.Cu',));b=pad('b',9,1,'n',('B.Cu',));board=BoardBounds(xmin=-2,ymin=-3,xmax=12,ymax=5,thickness=1.6,bottom_z=3)
    path=MultilayerRouter(board,LayoutSettings(),[a,b]).route(a,b,'n')
    assert path[0]==(1,1,'F.Cu') and path[-1]==(9,1,'B.Cu')
    tracks,vias=route_parts(path)
    assert len(vias)==1 and {l for l,_ in tracks}=={'F.Cu','B.Cu'}
    assert MultilayerRouter(board,LayoutSettings(pcb_layers=1),[a,b]).route(a,b,'n') is None


def test_crossing_nets_use_separate_layers():
    b=BoardBounds(xmin=-1.1,ymin=-1.1,xmax=11.1,ymax=11.1,thickness=1.6,bottom_z=3)
    a,c=pad('a',0,5,'n1'),pad('c',10,5,'n1')
    d,e=pad('d',5,0,'n2'),pad('e',5,10,'n2')
    router=MultilayerRouter(b,LayoutSettings(),[a,c,d,e]);r1=router.route(a,c,'n1');r2=router.route(d,e,'n2')
    assert r1 and r2
    t1,_=route_parts(r1);t2,_=route_parts(r2)
    assert t1[0][0]=='F.Cu' and t2[0][0]=='B.Cu'
    assert LineString(t1[0][1]).intersects(LineString(t2[0][1]))


def fixture_project():
    # Synthetic test components, not parts recommended for a real circuit.
    def component(id,layer,shape):
        fp=Footprint(name=id,filename=id+'.kicad_mod',width=2,length=2,origin=[0,0],pads=[FootprintPad(number='1',kind='smd',shape=shape,x=0,y=0,width=1.5,length=1.5 if shape=='circle' else 1.0,rotation=35,layers=[layer])])
        return Component(id=id,name=id,width=2,length=2,height=1,pins=[Pin(number='1',name='Test',kind='passive')],verified=True,footprint=fp)
    a,b=component('A','F.Cu','rect'),component('B','B.Cu','circle')
    return Project(name='Synthetic PCB routing demo',method='pcb',components=[a,b],instances=[Instance(id='a',label='A',component_id='A'),Instance(id='b',label='B',component_id='B',x=10)],nets=[Net(id='n',name='TEST',endpoints=[Endpoint(instance_id='a',pin='1'),Endpoint(instance_id='b',pin='1')])])


def test_fabrication_zip_and_export_gate():
    p=fixture_project();service=LayoutService(CircuitService());plan=service.plan(p)
    assert plan.complete and plan.fabrication_exportable and not plan.production_ready
    assert len(plan.connections[0].vias)==1
    with ZipFile(BytesIO(service.fabrication(p))) as z:
        assert z.testzip() is None
        assert {'board-F_Cu.gbr','board-B_Cu.gbr','board-PTH.drl','board-Edge_Cuts.gbr','board-F_Mask.gbr','board-B_Mask.gbr'}<=set(z.namelist())
        assert 'G36*' in z.read('board-F_Cu.gbr').decode()
        assert 'T01C0.400000' in z.read('board-PTH.drl').decode()
        assert z.read('board-B_Cu.gbr').decode().rstrip().endswith('M02*')
    p.components[0].verified=False
    assert not service.plan(p).fabrication_exportable
    with pytest.raises(ValueError):service.fabrication(p)
    p.components[0].verified=True;p.layout.via_drill=.7
    assert any(i.code=='VIA_RING' for i in service.plan(p).issues)
    with pytest.raises(ValueError):service.fabrication(p)


def test_drc_detects_foreign_copper_and_drill_ring():
    p=fixture_project();service=LayoutService(CircuitService());plan=service.plan(p)
    c=plan.connections[0].model_copy(deep=True)
    c.copper.append(CopperSegment(layer='F.Cu',points=[(0,-1),(0,1)]))
    c.net_id='foreign'
    issues=BoardRules().check(plan.board,plan.settings,plan.pads,[c])
    assert any(x[0]=='COPPER_CLEARANCE' for x in issues)
