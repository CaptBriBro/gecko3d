import json
import pytest
from pydantic import ValidationError
from forma.core.errors import Conflict, InvalidInput
from forma.domain.assistant import AssistantContext, AssistantDraft, AssistantProposal, PreviewRequest, ApplyRequest
from forma.domain.models import Project, CableOpening
from forma.services.assistant import ProjectAssistantService, ProjectFingerprint
from forma.services.catalog import ComponentCatalog
from forma.services.document_context import DocumentContextService
from forma.services.assembly import AssemblyService
from forma.services.electronics import CircuitService
from forma.services.cad import CadService
from forma.services.enclosure import EnclosureService
from forma.llm.registry import ProviderRegistry, ProviderProfile
from test_design import pdf

class FakeStructuredProvider:
    def __init__(self,url,model,key): self.model=model
    def generate_structured(self,system,user,images,schema):
        assert 'GND pin 1' in user and images and 'prior turn' in user
        return schema.model_validate({'message':'Proposta test','operations':[{'kind':'rename_project','name':self.model}]})

def service():
    cad=CadService();circuits=CircuitService();assembly=AssemblyService(circuits,cad)
    profiles=[ProviderProfile('a','Fake A','test','http://127.0.0.1:8000','A',vision=True),ProviderProfile('b','Fake B','test','http://127.0.0.1:8000','B',vision=True)]
    return ProjectAssistantService(DocumentContextService(),ProviderRegistry(profiles,{'test':FakeStructuredProvider}),assembly,cad,EnclosureService(assembly.layout))

def proposal(p,ops):
    return AssistantProposal(draft=AssistantDraft(message='Proposta test',operations=ops),base_hash=ProjectFingerprint.base(p),instruction='Test',model='manual')

def approved(s,p,pr):
    preview=s.preview(PreviewRequest(project=p,proposal=pr));assert not preview.blockers
    # Simulate the full JSON round trip between preview and apply.
    request=ApplyRequest(project=p,proposal=pr,result_hash=preview.result_hash,acknowledged=True)
    return s.apply(ApplyRequest.model_validate_json(request.model_dump_json()))

def test_prepare_and_provider_switch():
    p=ComponentCatalog().demo();s=service();context=AssistantContext(project=p,instruction='Rename',conversation=[{'role':'user','text':'prior turn'}],vision=True,profile_id='a')
    pack=s.prepare(context,pdf(),['1']);assert pack.documents[0].selected_pages==[1] and pack.images
    assert p.instances[0].id in pack.user and 'prior turn' in pack.user
    for profile in ('a','b'):
        context.profile_id=profile;pr=s.generate(context,pdf(),['1']);assert pr.model==profile.upper()
    assert p.name!='A'

def test_approval_regeneration_and_undo():
    p=ComponentCatalog().demo();s=service();i=p.instances[1]
    from forma.cad.model import create
    p.cad_objects=[create('box',{'width':2,'depth':3,'height':1},(50,0,0),'Manual')]
    old=ProjectFingerprint.state(p)
    pr=proposal(p,[{'kind':'move_instance','instance_id':i.id,'x':22,'y':5,'rotation':90},{'kind':'set_enclosure','changes':{'wall':2.2}},{'kind':'generate_enclosure'}])
    result=approved(s,p,pr)
    assert result.instances[1].x==22 and result.enclosure.wall==2.2
    assert len(result.cad_objects)==3 and result.cad_objects[0]==p.cad_objects[0]
    assert len(result.assistant_history)==1 and ProjectFingerprint.state(p)==old
    result.revision+=1 # Saving to the repository must not invalidate undo.
    restored=s.undo(Project.model_validate_json(result.model_dump_json()))
    assert ProjectFingerprint.state(restored)==old and restored.revision==result.revision and not restored.assistant_history

def test_stale_review_and_manual_edit_undo_refused():
    p=ComponentCatalog().demo();s=service();pr=proposal(p,[{'kind':'rename_project','name':'New'}]);preview=s.preview(PreviewRequest(project=p,proposal=pr))
    with pytest.raises(InvalidInput,match='Conferma'):s.apply(ApplyRequest(project=p,proposal=pr,result_hash=preview.result_hash))
    with pytest.raises(Conflict):s.apply(ApplyRequest(project=p,proposal=pr,result_hash='0'*64,acknowledged=True))
    new=approved(s,p,pr);new.name='Manual edit'
    with pytest.raises(Conflict):s.undo(new)
    p.revision+=1
    with pytest.raises(Conflict):s.preview(PreviewRequest(project=p,proposal=pr))

def test_new_instance_alias_and_net_validation():
    p=ComponentCatalog().demo();s=service();a=p.instances[0]
    ops=[{'kind':'add_instance','component_id':p.components[1].id,'alias':'U3','label':'U3','x':30,'y':20,'rotation':0},{'kind':'set_net','net_id':p.nets[1].id,'name':'GND','endpoints':[e.model_dump() for e in p.nets[1].endpoints]+[{'instance_id':'@U3','pin':'GND'}]}]
    new=approved(s,p,proposal(p,ops));assert len(new.instances)==3 and len(new.nets[1].endpoints)==3
    invalid=proposal(p,[{'kind':'set_net','name':'duplicate','endpoints':[{'instance_id':a.id,'pin':'GND'},{'instance_id':p.instances[1].id,'pin':'GND'}]}])
    with pytest.raises(ValidationError):s.preview(PreviewRequest(project=p,proposal=invalid))
    with pytest.raises(InvalidInput):s.preview(PreviewRequest(project=p,proposal=proposal(p,[{'kind':'remove_instance','instance_id':a.id}])))

def test_short_circuit_blocks_apply_and_unknown_operations():
    p=ComponentCatalog().demo();s=service();a=p.instances[0];b=p.instances[1]
    pr=proposal(p,[{'kind':'remove_net','net_id':p.nets[0].id},{'kind':'remove_net','net_id':p.nets[1].id},{'kind':'set_net','name':'short','endpoints':[{'instance_id':a.id,'pin':'3V3'},{'instance_id':b.id,'pin':'GND'}]}]);pv=s.preview(PreviewRequest(project=p,proposal=pr));assert pv.blockers
    with pytest.raises(InvalidInput,match='bloccanti'):s.apply(ApplyRequest(project=p,proposal=pr,result_hash=pv.result_hash,acknowledged=True))
    with pytest.raises(ValidationError):AssistantDraft.model_validate({'message':'run','operations':[{'kind':'run_python','code':'print(1)'}]})

def test_partial_settings_json_roundtrip_and_multiple_undo():
    p=ComponentCatalog().demo();p.enclosure.cable_opening=CableOpening();s=service()
    pr=proposal(p,[{'kind':'set_enclosure','changes':{'wall':2.5}}]);n=approved(s,p,pr);assert n.enclosure.cable_opening is not None
    n2=approved(s,n,proposal(n,[{'kind':'set_enclosure','changes':{},'clear_cable_opening':True}]))
    assert n2.enclosure.cable_opening is None and len(n2.assistant_history)==2
    n1=s.undo(n2);assert n1.enclosure.cable_opening is not None and len(n1.assistant_history)==1
    assert ProjectFingerprint.state(s.undo(n1))==ProjectFingerprint.state(p)

def test_initial_pdf_apply_uses_same_history_and_undo():
    from forma.domain.design import ReviewRequest,DesignApplyRequest
    from test_design import service as design_service
    s=design_service();p=ComponentCatalog().demo();pr=s.generate('a',pdf(),['1'],'Connect grounds','jumper',True)
    preview=s.review(ReviewRequest(proposal=pr,project=p,acknowledged=True))
    req=DesignApplyRequest(proposal=pr,project=p,acknowledged=True,base_hash=preview.base_hash,result_hash=preview.result_hash)
    new=s.apply(DesignApplyRequest.model_validate_json(req.model_dump_json()))
    assert new.assistant_history and len(new.nets)==1
    assert ProjectFingerprint.state(service().undo(new))==ProjectFingerprint.state(p)
    p.name='Changed'
    with pytest.raises(Conflict):s.apply(DesignApplyRequest(proposal=pr,project=p,acknowledged=True,base_hash=preview.base_hash,result_hash=preview.result_hash))

def test_history_survives_browser_number_roundtrip():
    p=ComponentCatalog().demo();s=service()
    r=approved(s,p,proposal(p,[{'kind':'generate_enclosure'}]))
    # The browser stringifies a JSON number such as 0.0 as 0.
    wire=json.loads(ProjectFingerprint.encode(r.model_dump(mode='json')))
    wire['revision']=1
    saved=Project.model_validate(wire)
    assert ProjectFingerprint.state(s.undo(saved))==ProjectFingerprint.state(p)
