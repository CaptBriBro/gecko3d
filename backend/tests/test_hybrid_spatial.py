import pytest
from copy import deepcopy
from math import dist
from forma.domain.models import Project
from forma.domain.hybrid import HybridRecipe
from forma.domain.hybrid_spatial import HybridSpatialSettings,SupportPad
from forma.services.hybrid import route_hybrid
from forma.services.hybrid_spatial import plan_spatial,segment_hits,clear_curve,intersects
from forma.domain.package_optimizer import SpatialCablePath
from forma.cad.cable import CableCurve
from forma.cad.geometry import solid
from test_hybrid import fixture


def study_fixture(stacked=False):
    p,r=fixture();raw=r.model_dump();raw['placements']=[]
    raw['mounts']=[dict(instance_id=i,anchor=dict(board=b,row=row,column=0),anchor_pin='1',lead_diameter=.6) for i,b,row in [('a','BB',0),('b','BB',2),('c','MF',0)]]
    r=HybridRecipe.model_validate(raw);q=route_hybrid(p,r);assert q['status']=='complete';raw=q['recipe']
    if stacked:
        # Preserve already approved wiring after moving the carrier, rather than routing a new electrical tree.
        raw['boards'][0]['origin']=(0,0,18);raw['boards'][0]['thickness']=8
        raw['carriers'][1]['origin']=(38,0,0);raw['boards'][1]['origin']=(56,0,0)
    return p,HybridRecipe.model_validate(raw)


def test_orthogonal_and_curved_clearance():
    p,r=study_fixture();q=plan_spatial(p,r);assert q['status']=='complete';assert len(q['routes'])==3
    g=q['physical']['geometry'];obstacles=[('board:'+b['id'],b['bounds']) for b in g['boards']]+[('body:'+b['instance_id'],b['bounds']) for b in g['bodies']]
    curves=[]
    for e in q['routes']:
        path=SpatialCablePath.model_validate(e['path']);curve=CableCurve.from_path(path)
        assert curve.bends and curve.length==pytest.approx(e['length_mm']) and curve.length>dist(path.points[0],path.points[-1])
        assert clear_curve(curve,path,obstacles,'board:'+e['first']['board'],'board:'+e['second']['board'])
        for a,b in curves:assert not curve.overlaps(b,curve.radius(path)+b.radius(a))
        curves.append((path,curve))


def test_stacked_assembly_and_case():
    p,r=study_fixture(True);q=plan_spatial(p,r);assert q['status']=='complete'
    boxes={b['id']:b['bounds'] for b in q['physical']['geometry']['boards']};a,b=boxes['BB'],boxes['PCB']
    assert min(a[3],b[3])>max(a[0],b[0]) and a[2]>b[5]
    c=q['case'];parts=c['cad_objects'];byid={o['id']:o for o in parts};cache={};shapes=[solid(o,byid,cache) for o in parts]
    assert all(sh.isValid() and len(sh.Solids())==1 for sh in shapes) and shapes[0].intersect(shapes[1]).Volume()<1e-5
    assert Project.model_validate(c['cad_project']).cad_objects==parts
    assert all(c['inner_bounds'][i]<=e['bounds'][i] and e['bounds'][i+3]<=c['inner_bounds'][i+3] for e in q['routes'] for i in range(3))


def test_stable_replay_purity_and_stale_fingerprint():
    p,r=study_fixture();before=p.model_dump_json(),r.model_dump_json();q=plan_spatial(p,r);assert q==plan_spatial(p,r)
    assert (p.model_dump_json(),r.model_dump_json())==before
    s=HybridSpatialSettings(wall=3);new=plan_spatial(p,r,s);assert new['snapshot']!=q['snapshot']
    assert [o['id'] for o in new['case']['cad_objects']]==[o['id'] for o in q['case']['cad_objects']]


def test_block_unmodeled_by_default():
    p,r=fixture();r=HybridRecipe.model_validate(route_hybrid(p,r)['recipe']);q=plan_spatial(p,r)
    assert q['status']=='blocked' and q['case'] is None and q['diagnostics'][0]['code']=='UNMODELED'
    q=plan_spatial(p,r,HybridSpatialSettings(allow_unmodeled=True));assert q['status']=='complete' and any(d['code']=='UNMODELED' for d in q['diagnostics'])


def test_open_net_rejected():
    p,r=fixture();q=plan_spatial(p,r);assert q['status']=='blocked' and not q['routes']


def test_collision_rejected():
    p,r=study_fixture();r.carriers[1].origin=(30,0,0);q=plan_spatial(p,r);assert q['status']=='blocked'


def test_length_budget_and_case_dimensions():
    p,r=study_fixture();q=plan_spatial(p,r,HybridSpatialSettings(max_length=5));assert q['status']=='partial' and q['case'] is None
    q=plan_spatial(p,r,HybridSpatialSettings(max_outer=(20,20,20)));assert q['status']=='routed' and q['case'] is None


def test_radii_and_search_budget():
    with pytest.raises(ValueError):HybridSpatialSettings(diameter=2,bend_radius=1)
    p,r=study_fixture();q=plan_spatial(p,r,HybridSpatialSettings(max_candidates=1));assert q['status']=='partial' and all(e['attempts']<=1 for e in q['routes'])


def test_support_pilot_opening_and_guard():
    import cadquery as cq
    p,r=study_fixture();s=HybridSpatialSettings(supports=[dict(board='BB',x=15,y=4,width=4,length=4,pilot_diameter=1.6,pilot_depth=1,confirmed_hole=True)],openings=[dict(side='back',offset=0,z=8,width=8,height=4)])
    q=plan_spatial(p,r,s);assert q['status']=='complete';c=q['case'];parts=c['cad_objects'];body=solid(parts[0],{o['id']:o for o in parts},{})
    sp=c['supports'][0];b=sp['bounds'];witness=cq.Solid.makeCylinder(.7,1,cq.Vector((b[0]+b[3])/2,(b[1]+b[4])/2,b[5]-1));assert body.intersect(witness).Volume()<1e-5
    inner=c['inner_bounds'];x=(inner[0]+inner[3])/2;witness=cq.Solid.makeBox(7.8,s.wall+.02,3.8,cq.Vector(x-3.9,inner[4]-.01,inner[2]+6.1));assert body.intersect(witness).Volume()<1e-5
    with pytest.raises(ValueError):SupportPad(board='BB',x=0,y=0,pilot_diameter=2)
    s=HybridSpatialSettings(supports=[dict(board='BB',x=100,y=4)]);assert plan_spatial(p,r,s)['status']=='routed'
    s=HybridSpatialSettings(openings=[dict(side='back',z=1,width=8,height=4)]);assert plan_spatial(p,r,s)['status']=='routed'


def test_support_hits_wire():
    p,r=study_fixture();q=plan_spatial(p,r);route=next(e for e in q['routes'] if e['second']['board']=='MF');h=route['second'];b=next(b for b in r.boards if b.id=='MF');s=HybridSpatialSettings(supports=[dict(board='MF',x=h['column']*b.pitch,y=h['row']*b.pitch,width=2,length=2)])
    q=plan_spatial(p,r,s);assert q['status']=='routed' and 'cablaggio' in q['diagnostics'][-1]['message']


def test_segment_slab():
    b=[0,0,0,1,1,1];assert segment_hits((-1,.5,.5),(2,.5,.5),b);assert not segment_hits((-1,2,.5),(2,2,.5),b);assert segment_hits((.5,.5,-1),(.5,.5,0),b)


def test_erc_error_blocks():
    p,r=study_fixture();p.components[1].pins[0].kind='output';p.components[2].pins[0].kind='output'
    q=plan_spatial(p,r);assert q['status']=='blocked' and q['erc']['error_count']>=1


def test_solder_bridge_local_span():
    from forma.domain.models import Instance,Net,Endpoint
    from forma.domain.hybrid import HybridWire
    p,r=study_fixture();p.instances.extend([Instance(id=i,label=i,component_id='external') for i in ('d','e')]);p.nets.append(Net(id='n3',name='BRIDGE',endpoints=[Endpoint(instance_id=i,pin='1') for i in ('d','e')]))
    raw=r.model_dump();raw['mounts'] += [dict(instance_id=i,anchor=dict(board='MF',row=2,column=c),anchor_pin='1',lead_diameter=.6) for i,c in [('d',2),('e',3)]]
    raw['wires'].append(HybridWire(first=dict(board='MF',row=2,column=2),second=dict(board='MF',row=2,column=3),kind='solder_bridge').model_dump())
    r=HybridRecipe.model_validate(raw);q=plan_spatial(p,r);assert q['status']=='complete';e=q['routes'][-1];assert e['kind']=='solder_bridge' and e['bends']==0 and e['length_mm']==pytest.approx(2.54)
    q=plan_spatial(p,r,HybridSpatialSettings(max_bridge_span=2));assert q['status']=='partial' and q['case'] is None


def test_total_search_limit(monkeypatch):
    import forma.services.hybrid_spatial as m
    monkeypatch.setattr(m,'MAX_ATTEMPTS',1)
    p,r=study_fixture();q=plan_spatial(p,r);assert q['status']=='partial' and q['candidate_checks']==1 and any(x['code']=='SEARCH_LIMIT' for x in q['diagnostics'])


def test_curve_cannot_enter_other_obstacle():
    path=SpatialCablePath(name='test',points=[(0,0,0),(0,0,5),(10,0,5),(10,0,0)],diameter=1,clearance=.5,min_bend_radius=2)
    c=CableCurve.from_path(path);hosts=[('a',[-1,-1,-1,1,1,0]),('b',[9,-1,-1,11,1,0])]
    assert clear_curve(c,path,hosts,'a','b')
    assert not clear_curve(c,path,hosts+[('obstacle',[4,-1,4,6,1,6])],'a','b')


def test_apply_preserves_existing_and_rejects_stale_or_duplicate():
    from forma.services.hybrid_spatial import apply_spatial_case
    from forma.cad.model import create
    p,r=study_fixture();p.cad_objects=[create('box',location=(300,0,0))];s=HybridSpatialSettings();q=plan_spatial(p,r,s);before=p.model_dump_json()
    with pytest.raises(ValueError,match='Conferma'):apply_spatial_case(p,r,s,q['snapshot'])
    with pytest.raises(ValueError,match='obsoleto'):apply_spatial_case(p,r,s.model_copy(update={'wall':3}),q['snapshot'],confirmed=True)
    a=apply_spatial_case(p,r,s,q['snapshot'],confirmed=True);new=Project.model_validate(a['project'])
    assert new.cad_objects[0]==p.cad_objects[0] and len(new.cad_objects)==3 and p.model_dump_json()==before
    assert new.nets==p.nets and len(a['added_ids'])==2
    newq=plan_spatial(new,r,s)
    with pytest.raises(ValueError,match='già presente'):apply_spatial_case(new,r,s,newq['snapshot'],confirmed=True)


def test_apply_provisional_rejected():
    from forma.services.hybrid_spatial import apply_spatial_case
    p,r=fixture();r=HybridRecipe.model_validate(route_hybrid(p,r)['recipe']);s=HybridSpatialSettings(allow_unmodeled=True);q=plan_spatial(p,r,s)
    assert q['case']['provisional']
    with pytest.raises(ValueError,match='provvisorio'):apply_spatial_case(p,r,s,q['snapshot'],confirmed=True)
