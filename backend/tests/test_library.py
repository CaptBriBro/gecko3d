"""Native CadQuery and service tests; use real SQLModel when installed."""
from pathlib import Path
import pytest
import cadquery as cq
from forma.domain.models import Component,Pin,Project,Instance,Net,Endpoint
from forma.electronics.footprints import KiCadFootprintImporter
from forma.assembly.step import StepGeometry
from forma.services.library import LibraryService
from forma.services.collisions import CollisionService
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService

FOOTPRINT=b'''(footprint "Example" (layer "F.Cu")
(fp_rect (start -5 -3) (end 5 3) (layer "F.CrtYd"))
(pad "1" thru_hole rect (at -2.54 1.27) (size 1.6 1.6) (drill 0.8) (layers "*.Cu" "*.Mask"))
(pad "2" smd roundrect (at 2.54 -1.27 90) (size 1.5 2) (layers "F.Cu"))
(pad "" np_thru_hole circle (at 0 0) (size 1 1) (drill 1) (layers "*.Cu"))
(model "${KICAD9_3DMODEL_DIR}/example.step"))'''

class MemoryLibrary:
    def __init__(self):self.assets={};self.components={}
    def all(self):return list(self.components.values())
    def put_asset(self,id,data):self.assets[id]=data
    def get_asset(self,id):return self.assets[id]
    def save(self,c,replace=False):self.components[c.id]=c;return c

@pytest.fixture
def library():
    repo=MemoryLibrary();return LibraryService(repo,StepGeometry(repo))

@pytest.fixture
def model(library,tmp_path):
    path=tmp_path/'offset.step';cq.exporters.export(cq.Workplane('XY').box(8,4,3).translate((15,-10,9)),str(path))
    return library.import_step(path.read_bytes(),path.name,90)

def test_footprint(library):
    f=library.footprint(FOOTPRINT,'example.kicad_mod')
    assert (f.width,f.length)==(10,6)
    assert f.pads[0].x==-2.54 and f.pads[0].y==-1.27
    assert f.pads[1].rotation==-90 and f.pads[0].drill==[.8]
    c=Component(name='Test',width=9,length=5,height=3,pins=[Pin(number='1',name='GND',kind='ground')])
    result=library.apply_footprint(c,f)
    assert len(result.pins)==2 and result.pins[0].name=='GND' and result.pins[1].kind=='unknown'
    assert result.width==10 and not result.verified
    assert c.pins[0].x==0
    with pytest.raises(ValueError):library.footprint(b'(footprint "bad" (pad', 'bad.kicad_mod')

def test_footprint_mapping_requires_review(library):
    f=library.footprint(FOOTPRINT,'example.kicad_mod')
    c=Component(name='Test',width=10,length=6,height=3,pins=[Pin(number='GND',name='GND')])
    with pytest.raises(ValueError,match='Pin esistenti'):library.apply_footprint(c,f)
    duplicate=FOOTPRINT.replace(b'(pad "2"',b'(pad "1"')
    with pytest.raises(ValueError,match='Pad ripetuti'):library.apply_footprint(c.model_copy(update={'pins':[]}),library.footprint(duplicate,'duplicate'))

def test_step_normalization(library,model):
    assert [model.width,model.length,model.height]==pytest.approx([4,8,3],abs=1e-5)
    b=library.step.load(model).BoundingBox()
    assert (b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax)==pytest.approx((-2,2,-4,4,0,3),abs=1e-5)
    c=library.apply_step(Component(name='Small',width=2,length=2,height=1),model)
    assert c.height==pytest.approx(3) and c.length==pytest.approx(8)
    with pytest.raises(ValueError):library.step.load(model.model_copy(update={'height':7}))
    with pytest.raises(ValueError):library.import_step(b'invalid','bad.step',0)

def test_collision_and_preview(library,model):
    c=library.apply_step(Component(name='Solid',width=4,length=8,height=3),model)
    a=Instance(component_id=c.id,label='A');b=Instance(component_id=c.id,label='B',x=2)
    p=Project(components=[c],instances=[a,b]);service=AssemblyService(CircuitService(),CadService(),step=library.step)
    result=service.preview(p)
    assert set(result['step_instances'])=={a.id,b.id}
    assert not result['errors']
    assert result['collisions'][0]['status']=='intersection'
    assert result['collisions'][0]['volume_mm3']==pytest.approx(48,abs=1e-4)
    p.instances[1].x=10
    assert not service.preview(p)['collisions']
    p.instances[1].x=2
    assert service.collisions.check(p,0,{})[0].status=='possible'

def test_project_snapshot_keeps_net_references(library):
    c=Component(name='Test',width=10,length=6,height=3,pins=[Pin(number='1',name='one'),Pin(number='2',name='two')]);a=Instance(component_id=c.id,label='A');b=Instance(component_id=c.id,label='B')
    p=Project(components=[c],instances=[a,b],nets=[Net(name='net',endpoints=[Endpoint(instance_id=a.id,pin='1'),Endpoint(instance_id=b.id,pin='2')])])
    with pytest.raises(ValueError):library.add_to_project(p,c.model_copy(update={'pins':[]}),True)
    assert len(p.nets)==1


def test_rotated_port_and_access_obstruction():
    from forma.domain.models import Port
    from forma.services.enclosure import EnclosureService
    from forma.assembly.ports import PortPlacement
    c=Component(name='Controller',width=10,length=8,height=4,ports=[Port(name='USB',side='front',width=4,height=2,bottom=1,confirmed=True)])
    b=Component(name='Blocker',width=4,length=4,height=4)
    i=Instance(component_id=c.id,label='Controller',rotation=90)
    j=Instance(component_id=b.id,label='Blocker',x=9)
    p=Project(components=[c,b],instances=[i,j]);port=PortPlacement.place(i,c,c.ports[0],3)
    assert (port.dx,port.dy)==(1,0) and port.x==pytest.approx(4)
    r=EnclosureService().generate(p)
    assert any('ostruito da Blocker' in w for w in r['warnings'])
    assert all(o.get('generated_group')=='enclosure' for o in r['objects'])
    assert all(o['id'] not in r['printable_ids'] for o in r['objects'] if o.get('reference_kind'))
    mesh=CadService().mesh(r['objects']);assert not mesh['errors']
