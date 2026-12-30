import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint,Port
from forma.domain.assets import Footprint,FootprintPad
from forma.domain.placement import PlacementSettings,PlacementApply
from forma.core.errors import InvalidInput
from forma.services.layout import LayoutService
from forma.services.electronics import CircuitService
from forma.services.placement import PlacementService
from forma.services.enclosure import EnclosureService
from forma.services.assembly import AssemblyService
from forma.services.cad import CadService
from forma.services.history import ProjectFingerprint,ProjectHistory
from forma.services.assistant import ProjectPatchEngine
from forma.domain.assistant import AssistantDraft,AssistantProposal
from forma.cad.geometry import solid

def part(id,ports=None):
    fp=Footprint(name=id,filename=id+'.kicad_mod',width=3,length=3,origin=[0,0],pads=[FootprintPad(number='1',kind='thru_hole',shape='circle',x=0,y=0,width=1.6,length=1.6,drill=[.8],layers=['*.Cu'])])
    return Component(id=id,name=id,width=3,length=3,height=3,pins=[Pin(number='1',name='SIG',kind='passive')],ports=ports or [],footprint=fp,verified=True)
def fixture(mode='mixed'):
    # Synthetic integrated circuit and board-to-board header terminals, not a production design.
    cs=[part('ic'),part('header'),part('sensor'),part('header2'),part('module',[Port(name='USB',side='front',width=2,height=1,bottom=1,confirmed=True)])]
    ins=[Instance(id=c.id,component_id=c.id,label=c.name,x=0,y=0,carrier='A' if c.id in ('ic','header') else 'B' if c.id in ('sensor','header2') else None,carrier_method='pcb' if c.id in ('ic','header') else 'perfboard',cable_pins=['1'] if 'header' in c.id else []) for c in cs]
    if mode=='common':
        for i in ins:i.carrier='A';i.carrier_method='pcb'
    elif mode=='modules':
        for i in ins:i.carrier=None
    return Project(name='Synthetic packaging fixture',package_mode=True,components=cs,instances=ins,nets=[Net(id='n',name='SIGNAL',endpoints=[Endpoint(instance_id=i.id,pin='1') for i in ins])])

def services():
    circuits=CircuitService();layout=LayoutService(circuits);return layout,PlacementService(layout)

@pytest.mark.parametrize('mode',['common','mixed','modules'])
def test_modes_optimize_and_render(mode):
    p=fixture(mode);layout,svc=services();result=svc.optimize(p,PlacementSettings());candidate=result.candidates[0];r=candidate.layout
    assert p.instances[0].x==p.instances[-1].x==0
    assert candidate.metrics.errors==0,[(x.code,x.message) for x in r.issues]
    assert r.complete and candidate.metrics.unrouted==0
    assert len(r.carriers)=={'common':1,'mixed':2,'modules':0}[mode]
    assert len(r.connections)==4
    assert all(c.kind=='copper' for c in r.connections) if mode=='common' else any(c.kind=='jumper' for c in r.connections)
    if mode=='mixed':
        assert {c.kind for c in r.connections}=={'copper','soldered_wire','jumper'}
        assert r.mounting_by_instance['ic']>r.mounting_by_instance['module']
        assert r.mounting_by_instance['sensor']>=r.mounting_by_instance['ic']
    out=AssemblyService(CircuitService(),CadService(),layout).preview(candidate.project);assert not out['errors'] and out['meshes'] and len(out['wires'])==4
    case=EnclosureService(layout).generate(candidate.project)
    for o in case['objects']:
        shape=solid(o,{v['id']:v for v in case['objects']},{})
        assert shape.isValid() and len(shape.Solids())==1
    assert case['dimensions_mm'][:2]==pytest.approx([candidate.metrics.width,candidate.metrics.length],abs=.002)

def test_missing_connector_pin_is_not_routed():
    p=fixture();p.instances[1].cable_pins=[];layout,svc=services();c=svc.optimize(p,PlacementSettings()).candidates[0]
    assert any(i.code=='MISSING_TERMINAL' for i in c.layout.issues)
    assert any(x.status=='unrouted' and not x.points for x in c.layout.connections)
    with pytest.raises(InvalidInput):svc.apply(PlacementApply(project=p,settings=PlacementSettings(),base_hash=ProjectFingerprint.base(p),candidate_name=c.name))

def test_locked_and_stale_review_and_undo():
    p=fixture('modules');p.instances[0].x=-15;p.instances[0].placement_locked=True;_,svc=services();settings=PlacementSettings();r=svc.optimize(p,settings);c=r.candidates[0]
    assert c.project.instances[0].model_dump()==p.instances[0].model_dump()
    assert [n.model_dump() for n in p.nets]==[n.model_dump() for n in c.project.nets]
    assert svc.optimize(p,settings).model_dump()==r.model_dump()
    req=PlacementApply(project=p,settings=settings,base_hash=r.base_hash,candidate_name=c.name)
    out=svc.apply(req);assert out.assistant_history
    assert ProjectFingerprint.state(ProjectHistory.undo(out))==ProjectFingerprint.state(p)
    p.name='changed';
    with pytest.raises(Exception,match='modificato'):svc.apply(PlacementApply(project=p,settings=settings,base_hash=r.base_hash,candidate_name=c.name))

def test_internal_ports_and_ai_optimizer_same_service():
    p=fixture();p.instances[-1].internal_ports=['USB'];layout,svc=services();settings=PlacementSettings();candidate=svc.optimize(p,settings).candidates[0]
    assert not candidate.metrics.blocked_ports and candidate.metrics.port_gap_mm==0
    case=EnclosureService(layout).generate(candidate.project);assert not any('USB' in f.get('label','') for f in case['objects'][0]['timeline']['features'])
    proposal=AssistantProposal(draft=AssistantDraft(message='Optimize',operations=[{'kind':'optimize_placement','objective':'compact'}]),base_hash=ProjectFingerprint.base(p),instruction='Optimize',model='test')
    out,_,_=ProjectPatchEngine(EnclosureService(layout)).build(p,proposal)
    assert ProjectFingerprint.state(out)==ProjectFingerprint.state(candidate.project)
