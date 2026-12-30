from copy import deepcopy
from math import pi
import pytest
from forma.cad.parametric import TimelineKernel
from forma.domain.parametric import BodyTimeline
from forma.cad.model import create

BASE=dict(profile=dict(kind='rectangle',width=30,length=20),height=4)

def hole(**changes):return dict(dict(kind='hole',id='seed',x=-8,diameter=2),**changes)
def pattern(**changes):return dict(dict(kind='feature_pattern',id='copies',source_id='seed',vector=(8,0,0),count=3),**changes)
def timeline(*features):return dict(BASE,features=list(features))
def build(*features):return TimelineKernel.build(timeline(*features))
def section(z,r):return dict(plane=dict(origin=(-8,0,z)),profile=dict(kind='circle',radius=r))

@pytest.mark.parametrize('diameter',[2,3,4])
def test_linear_regenerates_seed(diameter):
    s=build(hole(diameter=diameter),pattern())
    assert s.Volume()==pytest.approx(2400-3*pi*diameter**2)
    assert s.isValid() and len(s.Solids())==1

@pytest.mark.parametrize('mode,source,settings',[
    ('circular',hole(x=6),dict(vector=(0,0,1),count=4,angle_step=90)),
    ('mirror',hole(x=-8),dict(vector=(1,0,0),count=2)),
])
def test_circular_mirror(mode,source,settings):
    assert build(source,pattern(mode=mode,**settings)).Volume()==pytest.approx(2400-settings['count']*4*pi)

def test_loft_cut_uses_real_material():
    seed=dict(kind='loft_cut',id='seed',sections=[section(0,1),section(4,2)],ruled=True)
    assert build(seed,pattern()).Volume()==pytest.approx(2400-3*28*pi/3,rel=1e-6)

def test_sweep_cut():
    seed=dict(kind='sweep_cut',id='seed',section=section(0,1),path=[(-8,0,0),(-8,0,4)])
    assert build(seed,pattern()).Volume()==pytest.approx(2400-12*pi)

def test_additive_boss():
    seed=dict(kind='boss',id='seed',x=-8,diameter=2,height=2)
    assert build(seed,pattern()).Volume()==pytest.approx(2400+6*pi)

def test_clipped_source_replicates_delta_not_full_tool():
    seed=hole(x=-15)
    # The source cuts half a circle at the boundary; a translated full-material
    # copy removes that same half-circle, not a new complete hole.
    assert build(seed,pattern(vector=(8,0,0),count=2)).Volume()==pytest.approx(2400-4*pi)

@pytest.mark.parametrize('settings',[dict(vector=(0,0,0)),dict(vector=(1,0,0)),dict(vector=(23,0,0)),dict(vector=(100,0,0)),dict(mode='mirror',count=3),dict(mode='circular',count=5,angle_step=90)])
def test_invalid_copies(settings):
    with pytest.raises(ValueError):build(hole(),pattern(**settings))

@pytest.mark.parametrize('features',[
    [pattern(),hole()], [pattern()], [hole(enabled=False),pattern()],
    [hole(),pattern(source_id='missing')], [hole(),pattern(),pattern(id='nested',source_id='copies')],
    [hole(id='auto-seed'),pattern(source_id='auto-seed')],
    [dict(kind='shell',id='seed',thickness=1),pattern()],
])
def test_invalid_references(features):
    with pytest.raises(ValueError):BodyTimeline.model_validate(timeline(*features))

def test_disabled_pattern_and_source():
    assert build(hole(enabled=False),pattern(enabled=False)).Volume()==pytest.approx(2400)

def test_total_budget():
    features=[hole()]+[pattern(id=f'pat{i}',count=32) for i in range(4)]
    with pytest.raises(ValueError,match='96'):BodyTimeline.model_validate(timeline(*features))

def test_intermediate_cut_overlap_rejected():
    with pytest.raises(ValueError,match='effetto completo'):
        build(hole(),dict(kind='hole',x=0,diameter=2),pattern())

def test_atomic_shared_command_and_roundtrip():
    from forma.domain.models import Project
    from forma.domain.mechanical import AdvancedCadSettings
    from forma.services.mechanical import MechanicalService
    o=create('parametric');o['timeline']=timeline(hole())
    p=Project(cad_objects=[o]);before=p.model_dump_json()
    cmd=AdvancedCadSettings(object_id=o['id'],feature=pattern())
    service=MechanicalService();a=service.execute(p,cmd);b=service.execute(p,cmd)
    assert a.objects==b.objects and p.model_dump_json()==before
    t=a.objects[0]['timeline']; assert t['features'][-1]['source_id']=='seed'
    assert TimelineKernel.build(BodyTimeline.model_validate_json(BodyTimeline.model_validate(t).model_dump_json())).Volume()==pytest.approx(2400-12*pi)
    with pytest.raises(ValueError):service.execute(p,AdvancedCadSettings(object_id=o['id'],feature=pattern(vector=(100,0,0))))
    assert p.model_dump_json()==before

def test_python_and_step_roundtrip(tmp_path):
    import cadquery as cq
    from forma.cad.bpy_bridge import Bridge
    from forma.services.cad import CadService
    bridge=Bridge([], '');cad=bridge.install()['cad'];o=cad.parametric(BASE['profile'],height=4,features=[hole()])
    cad.pattern_feature(o,'seed',vector=(8,0,0),count=3)
    objects=bridge.export()['objects'];assert objects[0]['id']==o.id
    data=CadService().export(objects,[o.id],'step');path=tmp_path/'pattern.step';path.write_bytes(data)
    assert cq.importers.importStep(str(path)).val().Volume()==pytest.approx(2400-12*pi,rel=1e-6)

def test_template_binding_regenerates_source():
    from forma.services.templates import TemplateService
    from forma.domain.templates import TemplateDefinition
    o=create('parametric');o['timeline']=timeline(hole(),pattern());body=TemplateService.body(o)
    definition=TemplateDefinition(id='test',name='PatternBody',body=body,bindings={'diameter':['timeline.features.seed.diameter']})
    patched=TemplateService.patch(definition,body,{'diameter':3})
    assert TimelineKernel.build(patched['timeline']).Volume()==pytest.approx(2400-27*pi)
    assert body['timeline']['features'][0]['diameter']==2

def test_structured_proposal_matches_direct_service():
    from forma.domain.models import Project
    from forma.domain.assistant import AssistantProposal
    from forma.domain.mechanical import AdvancedCadSettings
    from forma.services.assistant import ProjectPatchEngine,ProjectFingerprint
    from forma.services.mechanical import MechanicalService
    o=create('parametric');o['timeline']=timeline(hole());p=Project(cad_objects=[o])
    payload=dict(kind='advanced_cad',object_id=o['id'],feature=pattern())
    proposal=AssistantProposal.model_validate(dict(draft=dict(message='Pattern',operations=[dict(kind='mechanical',command=payload)]),base_hash=ProjectFingerprint.base(p),instruction='Pattern',model='manual'))
    ai,changes,_=ProjectPatchEngine(None).build(p,proposal)
    direct=MechanicalService().execute(p,AdvancedCadSettings.model_validate(payload))
    assert ai.cad_objects==direct.objects and changes


def test_actual_python_class_update_and_failed_update():
    from forma.domain.models import Project
    from forma.cad.bpy_bridge import Bridge
    p=Project();bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad']
    o=cad.parametric(BASE['profile'],height=4,features=[hole()]);o=cad.pattern_feature(o,'seed',vector=(8,0,0),count=3)
    cad.define_template(o,'PatternPlate',bindings={'diameter':['timeline.features.seed.diameter']})
    body=cad.instance(o.id);body=body.update(diameter=3)
    assert cad.measure(body)['volume_mm3']==pytest.approx(2400-27*pi)
    before=deepcopy(bridge.export()['objects'])
    with pytest.raises(ValueError):body.update(diameter=10)
    assert bridge.export()['objects']==before


def test_mixed_delta_rejected():
    import cadquery as cq
    from forma.cad.feature_pattern import FeaturePatternKernel
    a=cq.Workplane('XY').box(5,5,5).val()
    b=a.translate((1,0,0))
    with pytest.raises(ValueError,match='aggiunge e rimuove'):FeaturePatternKernel.delta(a,b)
