"""Formula links share the assembly DAG, including legacy affine links."""
import pytest
from pydantic import ValidationError
from forma.domain.models import Project
from test_parameter_links import scene, apply, record, row, width, link

def formula(p,target='C',expression='a + 2*b + 1',sources=None,parameter='m1_width'):
    sources=sources if sources is not None else {'a':('A','m1_width'),'b':('B','m1_width')}
    return apply(p,'assembly_parameter_link',instance=target,parameter=parameter,link={'expression':expression,'sources':{k:dict(source_instance=i,source_parameter=v) for k,(i,v) in sources.items()}})

def test_fan_in_propagates_and_roundtrips():
    p=formula(link(scene(),'B','A',scale=2))
    assert width(p,'C')==pytest.approx(51)
    ids={i.id:i.members for i in p.cad_assembly_instances}
    p=Project.model_validate_json(p.model_dump_json())
    p=apply(p,'assembly_update',instance='A',values={'m1_width':12})
    assert width(p,'B')==pytest.approx(24) and width(p,'C')==pytest.approx(61)
    assert ids=={i.id:i.members for i in p.cad_assembly_instances}
    assert record(p,'C').parameter_links['m1_width'].sources['a'].source_instance==record(p,'A').id

def test_multiple_parameters_and_derived_source():
    p=scene({'m1_depth':'m1_width / 2'})
    p=formula(p,expression='a+b',sources={'a':('A','m1_width'),'b':('A','m1_depth')})
    p=apply(p,'assembly_update',instance='A',values={'m1_width':20})
    assert width(p,'C')==pytest.approx(30)
    assert row(p,'C')['params']['depth']==pytest.approx(15)

@pytest.mark.parametrize('expr',['a+b+unknown','a','a**b','abs(a)+b','a.__class__+b','a+b+True','a+b+1e100','a+b+1e309'])
def test_invalid_expressions(expr):
    with pytest.raises(ValidationError):formula(scene(),expression=expr)

def test_cycle_and_missing_source():
    p=formula(scene());before=p.model_dump_json()
    with pytest.raises(ValueError,match='Ciclo'):link(p,'A','C')
    with pytest.raises(ValueError,match='Sorgente|inesistente|trovato'):formula(scene(),sources={'a':('A','m1_width'),'b':('B','missing')})
    assert p.model_dump_json()==before

def test_transient_stale_denominator_not_evaluated():
    p=link(scene(),'B','A',scale=2)
    p=formula(p,expression='100 / (b-a)')
    # Old B=20 equals new A=20, but after B rebuild denominator is 20.
    p=apply(p,'assembly_update',instance='A',values={'m1_width':20})
    assert width(p,'C')==pytest.approx(5)

def test_division_by_zero_and_invalid_geometry_rollback():
    p=formula(scene(),expression='100 / (a+b-5)');before=p.model_dump_json()
    with pytest.raises(ValueError):apply(p,'assembly_update',instance='A',values={'m1_width':-5})
    assert p.model_dump_json()==before
    p=formula(scene(),expression='100/(a-b+5)');before=p.model_dump_json()
    with pytest.raises(ValueError,match='Divisione'):apply(p,'assembly_update',instance='B',values={'m1_width':15})
    assert p.model_dump_json()==before

def test_guards_copy_unlink_and_dirty_source():
    p=formula(scene())
    for name in ('A','B','C'):
        with pytest.raises(ValueError,match='collegamenti parametrici'):apply(p,'assembly_delete',instance=name)
    with pytest.raises(ValueError,match='Parametro collegato'):apply(p,'assembly_update',instance='C',values={'m1_width':12})
    p=apply(p,'assembly_copy',instance='C',name='D',location=(140,0,0));assert not record(p,'D').parameter_links
    row(p,'B')['params']['width']=13;before=p.model_dump_json()
    with pytest.raises(ValueError,match='modificate direttamente'):apply(p,'assembly_update',instance='A',values={'m1_width':12})
    assert p.model_dump_json()==before
    p=apply(p,'assembly_parameter_unlink',instance='C',parameter='m1_width');assert width(p,'C')==31

def test_import_rejects_unsynchronized_formula():
    p=formula(scene());data=p.model_dump(mode='json');i=next(x for x in data['cad_assembly_instances'] if x['name']=='C');i['values']['m1_width']=123
    with pytest.raises(ValidationError,match='non sincronizzato'):Project.model_validate(data)

def test_python_and_llm_parity():
    from forma.cad.bpy_bridge import Bridge
    from copy import deepcopy
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=scene();bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));scope=bridge.install()
    exec('a=cad.assembly_instance("A")\nb=cad.assembly_instance("B")\nc=cad.assembly_instance("C")\nc.link_formula("m1_width","a+b",{"a":(a,"m1_width"),"b":(b,"m1_width")})',scope)
    out=Project.model_validate(bridge.export()['project']);assert width(out,'C')==20
    cmd=dict(kind='assembly_parameter_link',instance='C',parameter='m1_width',link=dict(expression='a+b',sources={x.lower():dict(source_instance=x,source_parameter='m1_width') for x in ('A','B')}))
    proposal=AssistantProposal.model_validate({'draft':{'message':'Link','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Link','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==out
