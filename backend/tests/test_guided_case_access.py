from math import pi
from copy import deepcopy
import pytest
import cadquery as cq
from forma.services.guided_case_access import Access,GuidedCaseRequest,generate_accesses
from forma.services.enclosure import EnclosureService
from forma.services.catalog import ComponentCatalog
from forma.cad.parametric import TimelineKernel

@pytest.fixture
def project():
    p=ComponentCatalog().demo();p.enclosure.headroom=8;return p

def access(**kw):return Access(**{'side':'back','shape':'rectangle','offset_mm':0,'bottom_mm':7,'width_mm':4,'height_mm':4,**kw})
def run(p,*aa):return generate_accesses(GuidedCaseRequest(project=p,accesses=list(aa)),EnclosureService())
def body(r):return TimelineKernel.build(next(o for o in r['objects'] if o['generated_role']=='body')['timeline'])

def test_legacy_identical_and_port_report(project):
    before=project.model_dump_json();r=run(project);old=EnclosureService().generate(project)
    assert r['objects']==old['objects'] and r['dimensions_mm']==old['dimensions_mm'] and project.model_dump_json()==before
    port=r['ports'][0];assert port['name']=='USB-C' and port['side']=='front' and port['confirmed'] is False
    assert port['width_mm']==pytest.approx(project.components[0].ports[0].width+2*project.enclosure.clearance)

@pytest.mark.parametrize('side',['front','back','left','right'])
@pytest.mark.parametrize('shape',['rectangle','circle'])
def test_exact_cut_one_wall(project,side,shape):
    r=run(project,access(side=side,shape=shape));base=body(run(project));b=body(r);bb=base.BoundingBox();area=16 if shape=='rectangle' else pi*4
    assert b.isValid() and len(b.Solids())==1
    assert base.Volume()-b.Volume()==pytest.approx(area*project.enclosure.wall,abs=1e-5)
    assert r['accesses'][0]['removed_mm3']==pytest.approx(area*project.enclosure.wall,abs=1e-5)
    # Opposite wall is still entirely solid at the same tangent coordinate and height.
    w=project.enclosure.wall;z=7; along=side in ('front','back');low=(bb.ymax-w if side=='front' else bb.ymin if side=='back' else bb.xmax-w if side=='left' else bb.xmin)
    probe=cq.Workplane('XY',origin=(0,low+w/2,z) if along else (low+w/2,0,z)).rect(4,w) .extrude(4).val() if along else cq.Workplane('XY',origin=(low+w/2,0,z)).rect(w,4).extrude(4).val()
    assert b.intersect(probe).Volume()==pytest.approx(probe.Volume(),abs=1e-5)
    assert r['objects'][1]==run(project)['objects'][1]

@pytest.mark.parametrize('args',[{'bottom_mm':0},{'offset_mm':100},{'bottom_mm':18,'height_mm':8},{'side':'front','offset_mm':-10.25,'bottom_mm':4}])
def test_reject_unsafe_placement(project,args):
    with pytest.raises(ValueError):run(project,access(**args))

def test_protect_prior_margin_and_original(project):
    before=project.model_dump_json();a=access(offset_mm=-3,margin_mm=3);b=access(offset_mm=2,margin_mm=.5)
    with pytest.raises(ValueError,match='bordo|vicine'):run(project,a,b)
    assert before==project.model_dump_json()

def test_multiple_accesses_and_flat(project):
    project.enclosure.lid_style='flat';r=run(project,access(offset_mm=-7),access(offset_mm=7,shape='circle'));assert len(r['accesses'])==2
    assert body(r).isValid()

def test_rounded_corner_rejected(project):
    project.enclosure.corner_radius=5;r=run(project);w=body(r).BoundingBox().xlen
    with pytest.raises(ValueError,match='angoli'):run(project,access(offset_mm=w/2-3))

def test_advanced_case_refused(project):
    project.enclosure.lid_style='screws'
    with pytest.raises(ValueError,match='completo'):run(project,access())

def test_rotation_changes_port_side(project):
    project.instances[0].rotation=180
    # Isolate single component so rotation cannot collide with sensor.
    project=project.model_copy(update={'instances':project.instances[:1],'nets':[]});r=run(project)
    assert r['ports'][0]['side']=='back'

def test_http_route(project):
    import sqlmodel
    if not hasattr(sqlmodel,'Session'):pytest.skip('SQLModel reale non installato; route integrale non testata')
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.enclosures import router
    from forma.api.dependencies import get_enclosures
    from forma.api.errors import install_error_handlers
    app=FastAPI();app.include_router(router);install_error_handlers(app);app.dependency_overrides[get_enclosures]=lambda:EnclosureService();cli=TestClient(app)
    url='/enclosure/guided-access';p=project.model_dump(mode='json');r=cli.post(url,json={'project':p,'accesses':[access().model_dump()]});assert r.status_code==200,r.text;assert r.json()['accesses'][0]['removed_mm3']>0
    assert cli.post(url,json={'project':p,'accesses':[access(bottom_mm=0).model_dump()]}).status_code==400
