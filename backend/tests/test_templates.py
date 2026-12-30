import json
from copy import deepcopy
import pytest
from pydantic import TypeAdapter
from forma.cad.model import create
from forma.cad.geometry import solid
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.parametric import BodyTimeline
from forma.domain.templates import TemplateCommand
from forma.services.templates import TemplateService
from forma.services.history import ProjectFingerprint
from forma.domain.assistant import AssistantProposal
from forma.services.assistant import ProjectPatchEngine

service=TemplateService()
command=TypeAdapter(TemplateCommand)

def apply(p,kind,**kwargs):return service.execute(p,command.validate_python(dict(kind=kind,**kwargs)))
def plate():
    obj=create('parametric',name='Piastra');obj['timeline']=BodyTimeline.model_validate({'profile':{'kind':'rectangle','width':40,'length':24},'height':3,'features':[{'id':'left','kind':'hole','x':-12,'diameter':3.2},{'id':'right','kind':'hole','x':12,'diameter':3.2}]}).model_dump(mode='json');return obj

def test_class_instances_independent_geometry_and_copy():
    p=Project(cad_objects=[plate()]);original=deepcopy(p.cad_objects[0]);p,_=apply(p,'define',object_id=original['id'],name='SupportoPCB');d=p.cad_templates[0]
    assert service.values(d,d.body)['width']==40
    p,a=apply(p,'instantiate',template=d.id,name='A',values={'width':50,'feature_1_diameter':4},location=[60,0,0]);p,b=apply(p,'instantiate',template='SupportoPCB',name='B',values={},location=[120,0,0]);p,c=apply(p,'copy',object_id=a,name='C',location=[180,0,0],values={'height':5})
    p,_=apply(p,'modify',object_id=a,values={'width':55});byid={o['id']:o for o in p.cad_objects};
    assert [byid[i]['timeline']['profile']['width'] for i in [original['id'],a,b,c]]==[40,55,40,50]
    assert byid[c]['timeline']['height']==5 and d.body['timeline']['height']==3
    assert solid(byid[a],byid,{}).BoundingBox().xlen==pytest.approx(55)
    assert solid(byid[c],byid,{}).Volume()>solid(byid[a],byid,{}).Volume()
    assert Project.model_validate_json(p.model_dump_json())==p
    fresh,_=apply(Project(),'import',definition=d.model_dump(mode='json'));fresh,id=apply(fresh,'instantiate',template=d.name,values={'length':30});assert fresh.cad_objects[0]['timeline']['profile']['length']==30

def test_bindings_link_two_holes_and_survive_reordering():
    o=plate();p,_=apply(Project(cad_objects=[o]),'define',object_id=o['id'],name='Twin',bindings={'diameter':['timeline.features.left.diameter','timeline.features.right.diameter']});p.cad_objects[0]['timeline']['features'].reverse();p,_=apply(p,'modify',object_id=o['id'],values={'diameter':4.5});assert [f['diameter'] for f in p.cad_objects[0]['timeline']['features']]==[4.5,4.5]
    with pytest.raises(ValueError):apply(p,'modify',object_id=o['id'],values={'fake':1})
    with pytest.raises(ValueError):apply(p,'modify',object_id=o['id'],values={'diameter':-1})
    detached,_=apply(p,'detach',object_id=o['id']);assert 'template_id' not in detached.cad_objects[0] and len(detached.cad_templates)==1

def test_python_real_classes_persist_and_reload():
    p=Project(cad_objects=[plate()]);b=Bridge(deepcopy(p.cad_objects),p.cad_objects[0]['id'],p.model_dump(mode='json'));scope=b.install();exec('Supporto = cad.define_template(bpy.context.object,"Supporto")\na = Supporto(width=55, name="A", location=(60,0,0))\nb = a.copy(name="B", height=7, location=(130,0,0))\na.update(width=60)\nassert isinstance(a, Supporto) and a.parameters["width"] == 60 and b.parameters["width"] == 55\nassert Supporto.defaults["width"] == 40\n',scope);out=b.export();p=Project.model_validate(out['project']);assert len(p.cad_templates)==1
    b2=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope2=b2.install();exec('a = cad.instance("A")\nassert a.parameters["width"] == 60\na.update(height=5)\nSupporto = cad.template("Supporto")\nc = Supporto(name="C")\nassert c.parameters["height"] == 3',scope2);assert len(b2.export()['objects'])==4

def test_assistant_same_service_and_stable_ids():
    o=plate();p,_=apply(Project(cad_objects=[o]),'define',object_id=o['id'],name='Supporto');cmd=dict(kind='instantiate',template='Supporto',values={'width':60},name='AI',location=[100,0,0]);direct,_=apply(p,**cmd)
    proposal=AssistantProposal.model_validate({'draft':{'message':'Copia','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Copia','model':'manual'})
    ai,changes,_=ProjectPatchEngine(None).build(p,proposal)
    assert ai==direct and changes

def test_reject_external_dependencies_and_invalid_geometry():
    o=plate();c=create('box');o['cuts']=[c['id']];p=Project(cad_objects=[o,c]);
    with pytest.raises(ValueError):apply(p,'define',object_id=o['id'],name='Bad')
    o=plate();p,_=apply(Project(cad_objects=[o]),'define',object_id=o['id'],name='Good')
    with pytest.raises(ValueError):apply(p,'instantiate',template='Good',values={'height':0})
    assert len(p.cad_objects)==1

def test_generated_member_snapshot_is_independent_of_group():
    obj=plate();obj.update(mechanical_group='group',mechanical_role='plate');p=Project(cad_objects=[obj]);p,_=apply(p,'define',object_id=obj['id'],name='Member');assert 'template_id' not in p.cad_objects[0]
    p,a=apply(p,'instantiate',template='Member',values={'height':4});p,b=apply(p,'instantiate',template='Member',values={});assert p.cad_objects[1]['name']!=p.cad_objects[2]['name'];assert 'mechanical_group' not in p.cad_objects[1];assert p.cad_objects[0]['timeline']['height']==3
