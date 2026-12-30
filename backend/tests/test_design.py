"""No network or real LLM required; exercise the injected provider and design workflow."""
import json
import pymupdf
import pytest
from forma.domain.design import DesignDraft, ReviewRequest
from forma.domain.models import Project
from forma.core.errors import InvalidInput
from forma.llm.registry import ProviderRegistry, ProviderProfile
from forma.services.design import DesignService
from forma.services.document_context import DocumentContextService
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService


def pdf():
    with pymupdf.open() as doc:
        page=doc.new_page();page.insert_text((50,50),'Test module 10 x 12 mm. GND pin 1.')
        return [('module.pdf',doc.tobytes())]


def draft():
    ref={'document':'D1','page':1,'excerpt':'Test module 10 x 12 mm. GND pin 1.'}
    return DesignDraft.model_validate({'name':'Test','summary':'Test proposal','components':[{
      'key':'m','name':'Module','document':'D1','width':10,'length':12,'height':3,'pcb_thickness':1,
      'sources':[ref],'pins':[{'number':'1','name':'GND','kind':'ground','voltage':0,'x':0,'y':0,'source':ref}], 'ports':[]}],
      'instances':[{'key':'a','component':'m','label':'A','x':-10,'y':0,'rotation':0},{'key':'b','component':'m','label':'B','x':10,'y':0,'rotation':90}],
      'nets':[{'name':'GND','endpoints':[{'instance':'a','pin':'1'},{'instance':'b','pin':'1'}],'rationale':'common ground'}], 'questions':[],'warnings':[]})


class FakeProvider:
    def __init__(self, base_url, model, key): self.model=model
    def generate(self, system, user, images):
        assert 'untrusted' in system and 'GND pin 1' in user and images
        return draft()


def service():
    registry=ProviderRegistry([ProviderProfile('a','Fake A','test','http://127.0.0.1:8000','A',vision=True),ProviderProfile('b','Fake B','test','http://127.0.0.1:8000','B',vision=True)],{'test':FakeProvider})
    return DesignService(DocumentContextService(),registry,AssemblyService(CircuitService(),CadService()))


def test_provider_neutral_review():
    s=service();p=Project(name='Old')
    assert ProviderRegistry().list()==[]
    for key,model in [('a','A'),('b','B')]:
        proposal=s.generate(key,pdf(),['1'],'Connect grounds','jumper',True)
        assert proposal.model==model
        result=s.review(ReviewRequest(proposal=proposal,project=p,acknowledged=True))
        assert result.project.id==p.id and len(result.project.nets)==1
        assert not result.project.components[0].verified
        assert len(result.assembly['wires'])==1 and not result.assembly['errors']
        assert len(result.assembly['meshes'])>2
    assert p.name=='Old' and not p.components


def test_incomplete_and_bad_references_rejected():
    s=service();proposal=s.generate('a',pdf(),['1'],'Connect grounds','jumper',True)
    with pytest.raises(InvalidInput):s.review(ReviewRequest(proposal=proposal,project=Project()))
    proposal.draft.components[0].width=None
    with pytest.raises(InvalidInput,match='Completa'):s.review(ReviewRequest(proposal=proposal,project=Project(),acknowledged=True))
    proposal.draft.components[0].width=10;proposal.draft.components[0].pins[0].source.page=2
    with pytest.raises(InvalidInput,match='pagina'):s.review(ReviewRequest(proposal=proposal,project=Project(),acknowledged=True))


def test_manual_prompt_and_registry():
    s=service();pack=s.prepare(pdf(),['1'],'Ground test','perfboard',False)
    assert pack.documents[0].selected_pages==[1] and not pack.images
    with pytest.raises(InvalidInput):s.providers.resolve('unknown',False)
    with pytest.raises(InvalidInput):s.prepare(pdf(),['99'],'Ground test','pcb',False)
