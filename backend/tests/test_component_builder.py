import pytest
from hashlib import sha256
from forma.domain.builder import PadArray,PackageRecipe,PackageBlock,Keepout
from forma.domain.models import Component,Pin,Port,Instance,Project
from forma.electronics.pad_arrays import PadArrayGenerator
from forma.assembly.package import PackageGeometry
from forma.assembly.step import StepGeometry
from forma.assembly.keepouts import KeepoutChecker
from forma.services.library import LibraryService
from forma.services.component_builder import ComponentBuilder
from forma.services.document_archive import DocumentArchive
from test_library import MemoryLibrary
from test_document_intelligence import sample

class MemoryDocuments:
    def __init__(self):self.rows={}
    def all(self):return [r for r,d in self.rows.values()]
    def put(self,ref,data):self.rows.setdefault(ref.sha256,(ref,data));return self.rows[ref.sha256][0]
    def get(self,id):return self.rows[id]

def component(**kw):return Component(name='Module',width=18,length=22,height=5,**kw)

def test_pad_arrays_preserve_number_functions_and_are_provisional():
    g=PadArrayGenerator();pins=[Pin(number=str(i+1),name=f'P{i}',kind='ground' if i==0 else 'unknown') for i in range(8)]
    c=component(pins=pins);r=g.generate(c,PadArray())
    assert r.footprint.provisional and not r.verified
    assert [(p.x,p.y) for p in r.pins][:4]==pytest.approx([(-7.62,3.81),(-7.62,1.27),(-7.62,-1.27),(-7.62,-3.81)])
    assert r.pins[0].kind=='ground' and r.pins[7].number=='8'
    assert c.pins[0].x==0
    assert len(g.generate(component(),PadArray(pattern='grid',count=6,columns=3,kind='smd',side='back')).footprint.pads)==6
    with pytest.raises(ValueError):g.generate(c,PadArray(count=6))
    with pytest.raises(ValueError):g.generate(component(),PadArray(pitch=.5))
    with pytest.raises(ValueError):PadArray(count=3)

def test_step_generated_from_recipe_and_ports():
    repo=MemoryLibrary();library=LibraryService(repo,StepGeometry(repo));builder=ComponentBuilder(library)
    c=component(ports=[Port(width=9,height=3,bottom=1)])
    recipe=PackageRecipe(blocks=[PackageBlock(name='Chip',width=5,length=5,height=4,bottom=1)])
    result=builder.package(c,recipe);s=library.step.load(result.step_model)
    assert result.package_recipe==recipe and not result.verified
    assert len(s.Solids())==3
    b=s.BoundingBox();assert (b.xlen,b.ylen,b.zlen,b.zmin)==pytest.approx((18,22,5,0),abs=1e-5)
    with pytest.raises(ValueError,match='fuori'):builder.package(c,PackageRecipe(blocks=[PackageBlock(name='Oversize',width=50,length=5,height=2)]))

def test_pdf_archive_roundtrip_dedup_and_preview():
    data=sample();repo=MemoryDocuments();a=DocumentArchive(repo)
    r=a.save(data,'../sample.pdf');assert r.sha256==sha256(data).hexdigest() and r.filename=='sample.pdf'
    assert a.save(data,'renamed.pdf')==r and len(a.all())==1
    assert a.get(r.sha256)[1]==data and a.preview(r.sha256,1).sha256==r.sha256
    repo.rows[r.sha256]=(r,b'corrupted')
    with pytest.raises(ValueError,match='hash'):a.get(r.sha256)

def test_rotated_keepout_is_conservative():
    c=component(keepouts=[Keepout(name='Antenna',x=11,y=0,width=5,length=5,height=5)]);d=component()
    a=Instance(component_id=c.id,label='A',rotation=90);b=Instance(component_id=d.id,label='B',y=20)
    p=Project(components=[c,d],instances=[a,b]);assert KeepoutChecker().warnings(p,0)
    p.instances[1].y=30;assert not KeepoutChecker().warnings(p,0)
