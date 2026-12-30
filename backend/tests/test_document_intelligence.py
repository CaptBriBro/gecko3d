import json,base64,hashlib
import pymupdf,pytest
from forma.services.document_context import DocumentContextService
from forma.services.pdf_pages import PDFPageReader
from forma.core.errors import InvalidInput
from forma.domain.design import ReviewRequest
from forma.domain.models import Project
from test_design import service,draft


def sample():
    with pymupdf.open() as doc:
        p=doc.new_page(width=400,height=400)
        for x in (20,170,320):p.draw_line((x,30),(x,110))
        for y in (30,70,110):p.draw_line((20,y),(320,y))
        for pos,txt in [((30,55),'Pin'),((180,55),'Function'),((30,95),'1'),((180,95),'GND'),((40,250),'Dimensions 10 x 12 mm')]:p.insert_text(pos,txt)
        p.set_rotation(90)
        doc.new_page().insert_text((50,50),'SECOND PAGE')
        return doc.tobytes()


def selection(page=1):return json.dumps({'pages':'1','regions':[{'page':page,'kind':'pinout','x0':.03,'y0':.05,'x1':.85,'y1':.3}]})


def test_preview_and_crops_tables():
    data=sample();s=DocumentContextService();p=s.reader.preview(data,'fixture.pdf',1)
    assert p.sha256==hashlib.sha256(data).hexdigest() and p.page_count==2
    assert p.tables and p.tables[0].rows==[['Pin','Function'],['1','GND']]
    assert base64.b64decode(p.image).startswith(b'\x89PNG')
    c=s.collect([('fixture.pdf',data)],[selection()],True)[0]
    assert len(c.images)==2 and c.summary.regions[0].page==1
    assert 'GND' in c.pages[0]['regions'][0]['text'] and 'Dimensions' not in c.pages[0]['regions'][0]['text']
    assert c.pages[0]['image_index']==1 and c.pages[0]['regions'][0]['image_index']==2
    with pymupdf.open(stream=base64.b64decode(c.images[1]),filetype='png') as im:assert im[0].rect.width>im[0].rect.height
    assert not s.collect([('fixture.pdf',data)],[selection()],False)[0].images


def test_invalid_regions_and_pages():
    s=DocumentContextService();data=sample()
    with pytest.raises(InvalidInput):s.collect([('fixture.pdf',data)],[selection(2)],True)
    with pytest.raises(InvalidInput):s.reader.preview(data,'fixture.pdf',3)
    with pytest.raises(InvalidInput):s.collect([('fixture.pdf',data)],['{"pages":"1","regions":[{"page":1,"x0":0.9,"y0":0,"x1":0.1,"y1":1}]}'],False)


def test_review_preserves_evidence():
    s=service();pack=s.prepare([('fixture.pdf',sample())],[selection()],'ground','jumper',True)
    from forma.domain.design import DesignProposal
    p=DesignProposal(draft=draft(),documents=pack.documents,method='jumper',model='manual')
    from forma.domain.documents import RegionBox
    box=RegionBox(x0=.03,y0=.05,x1=.85,y1=.3)
    p.draft.components[0].pins[0].source.box=box
    r=s.review(ReviewRequest(proposal=p,project=Project(),acknowledged=True))
    c=r.project.components[0]
    assert c.evidence and c.pins[0].evidence.sha256==pack.documents[0].sha256
    assert c.pins[0].evidence.box==box and not c.verified


def test_provisional_footprint_never_fabricated():
    s=service();pack=s.prepare([('fixture.pdf',sample())],[selection()],'ground','pcb',False)
    from forma.domain.design import DesignProposal,DraftPad
    from forma.services.layout import LayoutService
    from forma.services.electronics import CircuitService
    p=DesignProposal(draft=draft(),documents=pack.documents,method='pcb',model='manual')
    pin=p.draft.components[0].pins[0]
    pin.pad=DraftPad(kind='thru_hole',shape='circle',width=1.6,length=1.6,drill=.8,side='both',source=pin.source)
    r=s.review(ReviewRequest(proposal=p,project=Project(),acknowledged=True))
    c=r.project.components[0];assert c.footprint.provisional and c.pins[0].pad_evidence.sha256
    c.verified=True  # even the general verification flag must not allow manufacturing
    plan=LayoutService(CircuitService()).plan(r.project)
    assert not plan.fabrication_exportable and any(i.code=='PROVISIONAL_PAD' for i in plan.issues)
    pin.pad.drill=2
    with pytest.raises(InvalidInput,match='Foratura'):s.review(ReviewRequest(proposal=p,project=Project(),acknowledged=True))


def test_multiple_documents_image_order():
    s=DocumentContextService();data=sample()
    contexts=s.collect([('a.pdf',data),('b.pdf',data)],[selection(),'2'],True)
    assert [c.summary.id for c in contexts]==['D1','D2']
    assert [len(c.images) for c in contexts]==[2,1]
    assert contexts[1].pages[0]['image_index']==1 and 'SECOND PAGE' in contexts[1].pages[0]['text']
