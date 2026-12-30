import json
from types import SimpleNamespace
import numpy as np
import pytest
from test_mesh_editing import cube,F,ring
from forma.services.mesh_shell import ShellOptions,Reinforcement,shell_glb
from forma.services.mesh_segmentation import unpack,pack
from forma.services.mesh_editing import cut_glb,CutPlane,analyze_glb,load

OPT=ShellOptions(wall_mm=3,pitch_mm=.6)

def test_cube_exact_exterior_and_volume():
    src=cube();out,r=shell_glb(src,20,OPT);d,b=unpack(src);dd,bb=unpack(out)
    assert bb[:len(b)]==b and dd['meshes'][0]['primitives'][0]==d['meshes'][0]['primitives'][0]
    for key in ('images','textures','nodes'):assert dd[key]==d[key]
    assert dd['materials'][0]==d['materials'][0] and dd['accessors'][:len(d['accessors'])]==d['accessors']
    assert r['topology']['closed_edge_manifold'] and r['conditional_clearance_lower_mm']>=3
    assert r['outer_volume_mm3']==pytest.approx(64000) and r['material_volume_mm3']+r['cavity_volume_mm3']==pytest.approx(64000,rel=1e-5)
    assert r['cavity_volume_mm3']>0 and dd['meshes'][0]['extras']['forma_shell']['options']==OPT.model_dump()
    assert shell_glb(src,20,OPT)[0]==out

def test_cut_shell_opens_cavity():
    out,r=shell_glb(cube(),20,OPT);a,b,report=cut_glb(out,CutPlane(offset=.973))
    assert report['positive']['contours']==report['negative']['contours']==2
    assert all(analyze_glb(v)['closed_edge_manifold'] for v in (a,b))
    assert report['volume_error_local3']<1e-5

def test_reinforcement_reduces_cavity():
    _,base=shell_glb(cube(),20,OPT)
    _,r=shell_glb(cube(),20,ShellOptions(wall_mm=3,pitch_mm=.6,reinforcements=[Reinforcement(center_mm=(4,20,20),radius_mm=13,extra_mm=4)]))
    assert r['cavity_volume_mm3']<base['cavity_volume_mm3'] and r['conditional_clearance_lower_mm']>=3

def test_wall_increases_material():
    _,a=shell_glb(cube(),20,OPT);_,b=shell_glb(cube(),20,ShellOptions(wall_mm=5,pitch_mm=.6))
    assert b['material_volume_mm3']>a['material_volume_mm3']

@pytest.mark.parametrize('scale,opt',[(0,OPT),(float('nan'),OPT),(1,OPT),(1000,OPT),(20,ShellOptions(wall_mm=3,pitch_mm=2)),(20,ShellOptions(wall_mm=30,pitch_mm=1))])
def test_reject_bad_inputs(scale,opt):
    with pytest.raises(ValueError):shell_glb(cube(),scale,opt)

@pytest.mark.parametrize('edit',[lambda d:d['nodes'][0].update(scale=[2,1,1]),lambda d:d['nodes'][0].update(scale=[-1,1,1]),lambda d:d.update(skins=[{'joints':[0]}])])
def test_reject_unsupported_transform(edit):
    d,b=unpack(cube());edit(d)
    with pytest.raises(ValueError):shell_glb(pack(d,b),20,OPT)

def test_reject_open_and_already_hollow():
    with pytest.raises(ValueError):shell_glb(cube(F[:-1]),20,OPT)
    data,_=shell_glb(cube(),20,OPT)
    with pytest.raises(ValueError):shell_glb(data,20,OPT)

def test_archive_preview_and_save(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app);base={'project_id':'p','asset_id':a.id,'options_json':OPT.model_dump_json()}
    r=c.post('/organic/shell',data={**base,'save':'false'});assert r.status_code==200 and analyze_glb(r.content)['closed_edge_manifold'] and len(store.list('p'))==1
    r=c.post('/organic/shell',data=base);assert r.status_code==200,r.text;ref=r.json()['asset'];assert ref['parent_id']==a.id and ref['mm_per_unit']==20 and ref['images']==1 and len(store.list('p'))==2 and store.read('p',a.id)[1]==src

    r=c.post('/organic/shell',data={**base,'save':'false','section_mm':19.46});assert r.status_code==200 and analyze_glb(r.content)['closed_edge_manifold'] and len(store.list('p'))==2
    assert analyze_glb(r.content)['signed_volume_local3']<analyze_glb(store.read('p',ref['id'])[1])['signed_volume_local3']


def test_annular_source_preserves_through_hole():
    src=ring();out,r=shell_glb(src,5,ShellOptions(wall_mm=1,pitch_mm=.25))
    assert r['conditional_clearance_lower_mm']>=1 and np.allclose(r['winding_samples'],1)
    a,b,rep=cut_glb(out,CutPlane(offset=.83))
    assert rep['positive']['contours']==4 and rep['negative']['contours']==4
    assert all(analyze_glb(v)['closed_edge_manifold'] for v in (a,b))

def test_rigid_transform_and_scale_in_mm():
    src=cube();d,b=unpack(src);d['nodes'][0]['rotation']=[0,0,np.sqrt(.5),np.sqrt(.5)]
    _,a=shell_glb(src,20,OPT);_,r=shell_glb(pack(d,b),20,OPT)
    assert r['cavity_volume_mm3']==a['cavity_volume_mm3'] and np.allclose(r['winding_samples'],1)
