"""Read-only confirmed electronic dimensions, stale drafts and atomic refresh."""
import pytest
from pydantic import ValidationError
from forma.domain.models import Project,Component,Instance
from forma.domain.electronic_parameters import electronic_parameter_status
from forma.domain.spatial_dependencies import require_exportable_scene
from test_parameter_links import scene,apply,record,row,width,link


def fixture(verified=True):
    p=scene()
    p.components=[Component(id='pcb',name='PCB',width=20,length=30,height=5,verified=verified)]
    p.instances=[Instance(id='board',component_id='pcb',label='Board')]
    return p


def bind(p,expression='pcb + a + 2',dimension='width',**extra):
    return apply(p,'assembly_parameter_link',instance='B',parameter='m1_width',link=dict(expression=expression,sources={'pcb':dict(electronic_instance='board',dimension=dimension,**extra),'a':dict(source_instance='A',source_parameter='m1_width')}))


def refresh(p):return apply(p,'assembly_electronic_refresh')


def test_bridge_roundtrip_and_transitive_regeneration():
    p=link(bind(fixture()),'C','B',scale=.5)
    assert width(p,'B')==pytest.approx(32) and width(p,'C')==pytest.approx(16)
    ids={i.id:i.members for i in p.cad_assembly_instances}
    p.components[0].width=30
    p=Project.model_validate_json(p.model_dump_json())
    assert electronic_parameter_status(p)[0]['stale']
    assert width(p,'B')==pytest.approx(32)
    before=p.model_dump_json();q=refresh(p)
    assert p.model_dump_json()==before
    assert width(q,'B')==pytest.approx(42) and width(q,'C')==pytest.approx(21)
    assert ids=={i.id:i.members for i in q.cad_assembly_instances}
    assert not electronic_parameter_status(q)[0]['stale']
    assert refresh(q)==q

@pytest.mark.parametrize('dimension,value',[('length',30),('height',5),('pcb_thickness',1)])
def test_nominal_dimensions(dimension,value):
    p=bind(fixture(),dimension=dimension);assert width(p,'B')==pytest.approx(value+12)
    p.instances[0].rotation=90;p.instances[0].x=100
    assert not electronic_parameter_status(p)[0]['stale']


def test_capture_ignores_client_value():
    p=bind(fixture(),captured_value=99,component_id='fake')
    ref=record(p,'B').parameter_links['m1_width'].sources['pcb']
    assert ref.captured_value==20 and ref.component_id=='pcb'


def test_unverified_source_rejected():
    p=fixture(False);before=p.model_dump_json()
    with pytest.raises(ValueError,match='non confermato'):bind(p)
    assert p.model_dump_json()==before

@pytest.mark.parametrize('change',['delete','unverify','replace'])
def test_stale_missing_or_replaced_and_recovery(change):
    p=bind(fixture())
    if change=='delete':p.instances=[]
    elif change=='unverify':p.components[0].verified=False
    else:
        p.components.append(Component(id='new',name='Replacement',width=20,length=30,height=5,verified=True));p.instances[0].component_id='new'
    p=Project.model_validate_json(p.model_dump_json())
    assert electronic_parameter_status(p)[0]['stale']
    before=p.model_dump_json()
    with pytest.raises(ValueError):refresh(p)
    assert p.model_dump_json()==before
    with pytest.raises(ValueError,match='OBSOLETE'):require_exportable_scene(p.cad_objects,p)
    q=apply(p,'assembly_parameter_unlink',instance='B',parameter='m1_width')
    assert not electronic_parameter_status(q)
    require_exportable_scene(q.cad_objects,q)


def test_export_guard_refresh():
    p=bind(fixture());require_exportable_scene(p.cad_objects,p)
    p.components[0].width=25
    with pytest.raises(ValueError,match='OBSOLETE'):require_exportable_scene(p.cad_objects,p)
    q=refresh(p);require_exportable_scene(q.cad_objects,q)


def test_manual_changes_and_invalid_geometry_rollback():
    p=bind(fixture());p.components[0].width=25;row(p,'B')['params']['width']=13
    before=p.model_dump_json()
    with pytest.raises(ValueError,match='modificate direttamente'):refresh(p)
    assert p.model_dump_json()==before
    p=link(bind(fixture(),expression='pcb-a'),'C','B',scale=-1,offset=15)
    p.components[0].width=40;before=p.model_dump_json()
    with pytest.raises(ValueError):refresh(p)
    assert p.model_dump_json()==before


def test_snapshot_validation():
    p=bind(fixture());d=p.model_dump(mode='json');i=next(x for x in d['cad_assembly_instances'] if x['name']=='B');i['parameter_links']['m1_width']['sources']['pcb']['component_id']=None
    with pytest.raises(ValidationError,match='Snapshot'):Project.model_validate(d)


def test_pure_electronic_and_python_llm_parity():
    from forma.cad.bpy_bridge import Bridge
    from copy import deepcopy
    from forma.domain.assistant import AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.history import ProjectFingerprint
    p=fixture();bridge=Bridge(deepcopy(p.cad_objects),'',p.model_dump(mode='json'));cad=bridge.install()['cad']
    cad.assembly_instance('B').link_formula('m1_width','pcb+2',{'pcb':dict(electronic_instance='board',dimension='width')})
    out=Project.model_validate(bridge.export()['project']);assert width(out,'B')==22
    cmd=dict(kind='assembly_parameter_link',instance='B',parameter='m1_width',link=dict(expression='pcb+2',sources={'pcb':dict(electronic_instance='board',dimension='width')}))
    proposal=AssistantProposal.model_validate({'draft':{'message':'Link','operations':[{'kind':'template','command':cmd}]},'base_hash':ProjectFingerprint.base(p),'instruction':'Link','model':'manual'})
    ai,_,_=ProjectPatchEngine(None).build(p,proposal);assert ai==out
    out.components[0].width=30;bridge=Bridge(deepcopy(out.cad_objects),'',out.model_dump(mode='json'));cad=bridge.install()['cad']
    assert cad.electronic_parameter_status()[0]['stale'];assert not cad.refresh_electronic_parameters()[0]['stale']
    assert width(Project.model_validate(bridge.export()['project']),'B')==32


def test_multiple_electronic_sources_refresh_as_one_transaction():
    p=fixture();p.components.append(Component(id='battery',name='Battery',width=8,length=12,height=4,verified=True));p.instances.append(Instance(id='cell',component_id='battery',label='Cell'))
    p=apply(p,'assembly_parameter_link',instance='B',parameter='m1_width',link=dict(expression='pcb+cell+2',sources={'pcb':dict(electronic_instance='board',dimension='width'),'cell':dict(electronic_instance='cell',dimension='width')}))
    assert width(p,'B')==30
    p.components[0].width=25;p.components[1].width=10
    q=refresh(p);assert width(q,'B')==37 and not any(x['stale'] for x in electronic_parameter_status(q))
    p.components[1].verified=False;before=p.model_dump_json()
    with pytest.raises(ValueError):refresh(p)
    assert p.model_dump_json()==before


def test_real_export_guard_both_formats(tmp_path):
    from forma.services.cad import CadService
    from forma.cad.geometry import export_step
    p=bind(fixture());p.components[0].width=25;oid=record(p,'B').members[0]
    for fmt in ('step','stl'):
        with pytest.raises(ValueError,match='OBSOLETE'):CadService().export(p.cad_objects,[oid],fmt,p)
    with pytest.raises(ValueError,match='OBSOLETE'):export_step(p.cad_objects,str(tmp_path/'stale.step'),p)
    q=refresh(p)
    for fmt in ('step','stl'):assert CadService().export(q.cad_objects,[oid],fmt,q)
