import pytest
from math import pi
from forma.cad.cable import CableCurve
from forma.domain.package_optimizer import SpatialCablePath
from forma.domain.models import Project
from forma.services.package_optimizer import SpatialPackageOptimizer
from test_spatial_connections import fixture,svc,ROUTE


def path(name,points,r=2):
    return SpatialCablePath(name=name,points=points,diameter=1,clearance=.5,min_bend_radius=r)


def test_analytic_fillet_and_bound():
    p=path('bend',[(0,0,0),(10,0,0),(10,10,0)])
    c=CableCurve.from_path(p)
    assert c.length==pytest.approx(16+pi)
    assert c.points[1]==pytest.approx((8,0,0));assert c.points[-2]==pytest.approx((10,2,0));assert c.bends==1
    assert c.sagitta>0 and c.sagitta<.02
    assert c.radius(p)>1

@pytest.mark.parametrize('points,r', [([(0,0,0),(1,0,0),(1,1,0)],2), ([(0,0,0),(4,0,0),(0,0,0)],2), ([(0,0,0),(4,0,0)],.4)])
def test_reject_invalid_curvature(points,r):
    with pytest.raises(ValueError,match='[Rr]aggio'):CableCurve.from_path(path('bad',points,r))


def test_route_and_serialized_centerline():
    s=svc();p=fixture();r=s.route(p,{**ROUTE,'min_bend_radius':2});q=r['project'];assert not p.spatial_cables
    assert r['report']['bends']==2 and r['report']['clear']
    assert q.spatial_cables[0].min_bend_radius==2
    q=Project.model_validate_json(q.model_dump_json());d=s.study(q);assert d['spatial']['cables'][0]['clear']
    line=next(m['line'] for m in d['meshes'] if m['id']=='spatial-cable:0');assert len(line)>len(q.spatial_cables[0].points)


def test_crossing_cables_reported_and_case_rejected():
    p=fixture();p.spatial_cables=[path('a',[(-30,-20,20),(30,-20,20)],0),path('b',[(0,-30,20),(0,-10,20)],0)]
    s=svc();r=s.study(p)['spatial']['cables'];assert not r[0]['clear'] and not r[1]['clear'];assert 'cable:b' in r[0]['obstacles']
    with pytest.raises(ValueError,match='cavi salvati'):SpatialPackageOptimizer(s.spatial.assembly).case(p)


def test_router_avoids_existing_and_replacement():
    p=fixture();p.spatial_cables=[path('existing',[(-30,-20,20),(30,-20,20)],0)]
    r=svc().route(p,dict(name='second',start=(0,-30,20),end=(0,-10,20),diameter=1,clearance=.5))
    assert r['report']['clear'] and r['report']['length_mm']>20
    assert all(c['clear'] for c in svc().study(r['project'])['spatial']['cables'])
    q=svc().route(r['project'],dict(name='second',start=(0,-30,20),end=(0,-10,20),diameter=1,clearance=.5,replace=True))['project'];assert len(q.spatial_cables)==2


def test_open_saddle_and_case():
    p=fixture();p.spatial_cables=[path('cavo',[(-16,-20,5),(16,-20,5)],0)]
    s=svc();r=SpatialPackageOptimizer(s.spatial.assembly).case(p,dict(clearance=3,cable_saddles=True));assert r['mounting']['cable_saddles']==['cavo']
    q=r['project'];assert all(c['clear'] for c in s.study(q)['spatial']['cables']);assert len(q.cad_objects)==2
    assert sum('Guida cavo' in (f.get('label') or '') for f in q.cad_objects[0]['timeline']['features'])==3


def test_shared_rounded_route_and_case():
    from forma.cad.bpy_bridge import Bridge
    from forma.domain.assistant import AssistantDraft,AssistantProposal
    from forma.services.assistant import ProjectPatchEngine
    from forma.services.enclosure import EnclosureService
    from forma.services.history import ProjectFingerprint
    p=fixture();settings={**ROUTE,'min_bend_radius':2}
    bridge=Bridge([], '',p.model_dump(mode='json'));cad=bridge.install()['cad'];cad.route_spatial_cable(apply=True,**settings)
    q=Project.model_validate(bridge.export()['project']);proposal=AssistantProposal(draft=AssistantDraft(message='test',operations=[dict(kind='route_spatial_cable',settings=settings)]),base_hash=ProjectFingerprint.base(p),instruction='test',model='manual')
    out,_,_=ProjectPatchEngine(EnclosureService()).build(p,proposal)
    assert ProjectFingerprint.state(q)==ProjectFingerprint.state(out)
    assert cad.preview_spatial_case(clearance=3,cable_saddles=True)['mounting']['cable_saddles']==['C1']
    assert len(cad.generate_spatial_case(clearance=3,cable_saddles=True))==2
    assert cad.package_study()['spatial']['cables'][0]['clear']


def test_explicit_cable_against_saved():
    p=fixture();p.spatial_cables=[path('saved',[(-30,-20,20),(30,-20,20)],0)]
    s=svc();r=SpatialPackageOptimizer(s.spatial.assembly).case(p,dict(clearance=3,cable_paths=[path('test',[(0,-30,20),(0,-10,20)],0)]))
    assert 'cable:saved' in r['mounting']['cables'][0]['obstacles']
    assert len(r['project'].spatial_cables)==1


def test_segment_crossing_and_skew_distance():
    assert CableCurve.segment_distance((-10,0,0),(10,0,0),(0,-10,0),(0,10,0))==pytest.approx(0)
    assert CableCurve.segment_distance((-10,0,0),(10,0,0),(0,-10,2),(0,10,2))==pytest.approx(2)
