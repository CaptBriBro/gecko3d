import pytest
from copy import deepcopy
from pydantic import TypeAdapter
from forma.cad.model import create
from forma.cad.bpy_bridge import Bridge
from forma.domain.models import Project
from forma.domain.templates import TemplateCommand
from forma.domain.formulas import FormulaEngine
from forma.services.interference import InterferenceService
from forma.services.templates import TemplateService
from forma.services.cad import CadService

adapter=TypeAdapter(TemplateCommand);service=TemplateService()
def cmd(p,kind,**kw):return service.execute_report(p,adapter.validate_python(dict(kind=kind,**kw)))
def box(name,x=0,width=10):return create('box',dict(width=width,depth=10,height=10),(x,0,0),name)

def test_exact_interference_touch_and_hidden_tool():
    a,b,c=box('A'),box('B',8),box('C',18)
    t=box('Tool');t['visible']=False
    report=InterferenceService().check([a,b,c,t]);assert report.complete and len(report.issues)==1
    assert report.issues[0].volume_mm3==pytest.approx(200)
    assert {report.issues[0].first,report.issues[0].second}=={a['id'],b['id']}
    r=InterferenceService(budget=0).check([a,b]);assert not r.complete and r.issues[0].status=='possible'
    assert CadService().mesh([a,b])['interference']['issues'][0]['volume_mm3']==pytest.approx(200)

def test_hole_and_insert_no_interference():
    a=box('Plate');c=create('cylinder',dict(radius=2,height=12));c['visible']=False;a['cuts']=[c['id']]
    pin=create('cylinder',dict(radius=1.8,height=10),name='Pin')
    r=InterferenceService().check([a,c,pin]);assert r.complete and not r.issues and r.tested_pairs==1
    pin['params']['radius']=2.5;r=InterferenceService().check([a,c,pin]);assert r.issues[0].volume_mm3==pytest.approx(70.6858,rel=1e-4)

def test_class_instance_collision_and_regeneration():
    a=box('Original');p=Project(cad_objects=[a]);p,_,_=cmd(p,'define',object_id=a['id'],name='Part',formulas={'height':'width / 2'})
    p,id,r=cmd(p,'instantiate',template='Part',name='A',location=[20,0,0],values={'width':20});assert not r.issues
    p,id2,r=cmd(p,'copy',object_id=id,name='B',location=[32,0,0],values={'width':10});assert r.issues[0].volume_mm3==pytest.approx(150)
    p,_,r=cmd(p,'modify',object_id=id,values={'width':12});assert not r.issues
    o=next(o for o in p.cad_objects if o['id']==id);assert o['params']['height']==6
    with pytest.raises(ValueError,match='derivato'):cmd(p,'modify',object_id=id,values={'height':100})

def test_assembly_formula_internal_and_external_collision():
    a,b=box('Left'),box('Right',12);p=Project(cad_objects=[a,b]);p,_,_=cmd(p,'assembly_define',name='Pair',object_ids=[a['id'],b['id']],formulas={'m2_width':'m1_width / 2'})
    p,_,r=cmd(p,'assembly_instantiate',template='Pair',name='Group',location=[50,0,0],values={'m1_width':20});assert r.issues[0].volume_mm3==pytest.approx(300)
    p,_,r=cmd(p,'assembly_update',instance='Group',values={'m1_width':8});assert not r.issues
    p,_,r=cmd(p,'assembly_copy',instance='Group',name='Group2',location=[100,0,0],values={'m1_width':12});assert not r.issues
    g=next(i for i in p.cad_assembly_instances if i.name=='Group');h=next(i for i in p.cad_assembly_instances if i.name=='Group2');assert g.values['m2_width']==4 and h.values['m2_width']==6
    p,_,r=cmd(p,'assembly_update',instance='Group2',location=[50,0,0]);assert r.issues

def test_formulas_reject_cycles_unknown_code_and_zero():
    for formulas in ({'a':'b','b':'a'},{'a':'bad+1'},{'a':'__import__("os")'},{'a':'b/0'},{'a':'b**100000'}):
        with pytest.raises(ValueError):FormulaEngine.resolve({'a':2,'b':4},formulas)
    assert FormulaEngine.resolve({'a':2,'b':4,'c':5},{'a':'b + c','b':'c*2'},{'c':3})=={'a':9,'b':6,'c':3}

def test_python_warning_and_formula(capsys):
    p=Project(cad_objects=[box('Original')]);b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install()
    exec('base=cad.box(10,10,10,location=(30,0,0))\nPart=cad.define_template(base,"Part",formulas={"height":"width / 2"})\na=Part(width=12,location=(0,0,0))\nassert a.parameters["height"]==6\nassert cad.check_interferences([a])["issues"]\na.update(width=14)\nassert a.parameters["height"]==7',scope)
    assert '[INTERFERENZA]' in capsys.readouterr().out

def slider_project():
    p=Project(cad_objects=[box('Original',-100)]);p,_,_=cmd(p,'assembly_define',name='Block',object_ids=[p.cad_objects[0]['id']]);p,_,_=cmd(p,'assembly_instantiate',template='Block',name='Fixed',location=[0,0,0]);p,_,_=cmd(p,'assembly_instantiate',template='Block',name='Moving',location=[20,0,0]);return p

def test_slider_joint_sweep_nonmutating_and_parent_motion():
    p=slider_project();p,_,_=cmd(p,'assembly_slider_define',instance='Moving',parent='Fixed',axis=[-2,0,0],minimum=0,maximum=20,travel=0)
    original=p.model_dump_json();r=service.sweep(p,'Moving',5);assert r['complete'] and not r['continuous'];assert [len(s['report']['issues']) for s in r['samples']]==[0,0,0,1,1];assert p.model_dump_json()==original
    p,_,r=cmd(p,'assembly_slider_set',instance='Moving',travel=15);assert r.issues[0].volume_mm3==pytest.approx(500)
    with pytest.raises(ValueError):cmd(p,'assembly_slider_set',instance='Moving',travel=30)
    with pytest.raises(ValueError,match='Giunto lineare attivo'):cmd(p,'assembly_update',instance='Moving',location=[8,0,0])
    p,_,_=cmd(p,'assembly_update',instance='Fixed',location=[10,20,30]);i=next(i for i in p.cad_assembly_instances if i.name=='Moving');assert i.location==(15,20,30) and i.slider.travel==15
    assert Project.model_validate_json(p.model_dump_json())==p
    p,_,_=cmd(p,'assembly_slider_release',instance='Moving');p,_,_=cmd(p,'assembly_update',instance='Moving',location=[40,0,0]);assert next(i for i in p.cad_assembly_instances if i.name=='Moving').slider is None

def test_slider_python_and_llm_parity():
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=slider_project();command=dict(kind='assembly_slider_define',instance='Moving',parent='Fixed',axis=[-1,0,0],minimum=0,maximum=20,travel=0)
    direct,_=service.execute(p,adapter.validate_python(command))
    proposal=AssistantProposal.model_validate({'draft':{'message':'Slide','operations':[{'kind':'template','command':command}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Slide','model':'manual'});ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==direct
    b=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=b.install();exec('a=cad.assembly_instance("Fixed")\nb=cad.assembly_instance("Moving")\nb.constrain_slider(a,axis=(-1,0,0),maximum=20)\nassert b.sweep()["samples"][-1]["report"]["issues"]\nb.slide_to(15)\nassert b.location==(5,0,0)',scope);assert Project.model_validate(b.export()['project']).cad_assembly_instances[-1].slider.travel==15
