import pytest
from forma.domain.models import Project,Component,Instance,Pin,Net,Endpoint
from forma.domain.placement import PlacementSettings
from forma.domain.joints import JointRequest,JointSettings
from forma.services.electronics import CircuitService
from forma.services.layout import LayoutService
from forma.services.placement import PlacementService
from forma.services.enclosure import EnclosureService
from forma.services.joints import JointService
from forma.cad.model import create
from forma.cad.parametric import TimelineKernel
from forma.assembly.spatial import SpatialCableRouter

def stack_fixture():
    cs=[Component(id=k,name=k,width=20,length=15,height=3,pcb_thickness=1,pins=[Pin(number='1',name='SIG',kind='passive',x=-8 if k=='A' else 8,y=0)]) for k in ('A','B')]
    return Project(package_mode=True,components=cs,instances=[Instance(id=c.id,label=c.name,component_id=c.id,x=0,y=0) for c in cs])

def test_spatial_two_levels_case_and_lock():
    p=stack_fixture();p.instances[0].placement_locked=True
    layout=LayoutService(CircuitService());svc=PlacementService(layout)
    result=svc.optimize(p,PlacementSettings(allow_stack=True,vertical_gap=5))
    valid=[c for c in result.candidates if c.metrics.levels==2 and not c.metrics.errors and c.metrics.fits]
    assert valid,[(c.name,c.metrics,[(i.code,i.message) for i in c.layout.issues]) for c in result.candidates]
    c=valid[0];assert c.project.instances[0].model_dump()==p.instances[0].model_dump()
    case=EnclosureService(layout).generate(c.project)
    assert any('Mensola' in f['label'] for f in case['objects'][0]['timeline']['features'] if f.get('label'))
    assert case['dimensions_mm']==pytest.approx([c.metrics.width,c.metrics.length,c.metrics.height],abs=.002)
    assert all(TimelineKernel.build(o['timeline']).isValid() for o in case['objects'])

def test_side_retention():
    p=stack_fixture();p.instances=p.instances[:1];p.enclosure.retention=True
    p.enclosure.clearance=.8
    case=EnclosureService().generate(p)
    labels=[f['label'] for f in case['objects'][0]['timeline']['features'] if f.get('label')]
    assert sum(x.startswith('Battuta PCB') for x in labels)>=4
    assert TimelineKernel.build(case['objects'][0]['timeline']).isValid()

def body(name,x,h=8):
    a=create('parametric',{},(x,0,0),name);a['timeline']={'profile':{'kind':'rectangle','width':20,'length':20},'height':h,'features':[]};return a

@pytest.mark.parametrize('kind',['peg','screw'])
def test_joint_pair(kind):
    a,b=body('A',0),body('B',30);p=Project(cad_objects=[a,b]);s=JointSettings(lower_id=a['id'],upper_id=b['id'],kind=kind,x=2,y=2)
    r=JointService().generate(JointRequest(project=p,settings=s));aa,bb=r.objects
    assert aa['position']==a['position'] and bb['position']==b['position']
    assert not a['timeline']['features'] and len(aa['timeline']['features'])==len(bb['timeline']['features'])==1
    sa,sb=map(lambda o:TimelineKernel.build(o['timeline']),(aa,bb));assert sa.isValid() and sb.isValid()
    assert sa.intersect(sb.translate((0,0,r.assembly_offset_z))).Volume()<1e-5
    assert sb.Volume()<20*20*8
    assert (sa.Volume()>20*20*8)==(kind=='peg')
    s.x=50
    with pytest.raises(ValueError,match='materiale insufficiente'):JointService().generate(JointRequest(project=p,settings=s))

def test_xyz_cable_around_obstacle():
    r=SpatialCableRouter([('wall',(-2,-2,0,2,2,8))],(-4,-4,4,4),.3)
    path=r.route((-4,0,1),(4,0,10),'a','b','sig')
    assert path and len(set(p[2] for p in path))>1
    from forma.assembly.spatial import segment_hits
    assert not any(segment_hits(a,b,(-2,-2,0,2,2,8),.3) for a,b in zip(path,path[1:]))
