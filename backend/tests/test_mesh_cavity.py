import numpy as np
import pytest
from test_mesh_editing import cube,F
from forma.services.mesh_cavity import CavitySpec,CavityPost,CavityOptions,cavity_glb
from forma.services.mesh_editing import load,analyze_glb,CutPlane,cut_glb
from forma.services.mesh_segmentation import unpack

def spec(**kw):return CavitySpec(**{**dict(id='pcb',center_mm=(12,20,20),size_mm=(12,18,8)),**kw})
def opts(*c,**kw):return CavityOptions(cavities=list(c),**kw)
def test_multiple_and_texture():
    src=cube();o=opts(spec(),spec(id='battery',kind='cylinder',center_mm=(29,20,20),size_mm=(8,8,12)))
    out,r=cavity_glb(src,20,o);d,b=unpack(src);dd,bb=unpack(out)
    assert bb[:len(b)]==b and dd['meshes'][0]['primitives'][0]==d['meshes'][0]['primitives'][0] and dd['images']==d['images'] and dd['textures']==d['textures']
    assert r['cavities'][0]['removed_mm3']==pytest.approx(13*19*9,rel=1e-5)
    assert r['topology']['closed_edge_manifold'] and r['texture_preserved'] and analyze_glb(out)['signed_volume_local3']<8
    a,b,_=cut_glb(out,CutPlane(offset=1.03));assert all(analyze_glb(x)['closed_edge_manifold'] for x in (a,b))

def test_posts_and_pilot():
    c=spec(support_height_mm=3,posts=[CavityPost(xy_mm=(-3,-5),diameter_mm=4,pilot_mm=1.5,pilot_depth_mm=2),CavityPost(xy_mm=(3,5),diameter_mm=4)])
    out,r=cavity_glb(cube(),20,opts(c));v=r['cavities'][0];assert v['posts']==2 and v['pilot_holes']==1 and r['topology']['closed_edge_manifold']
    assert 13*19*11.5-2*np.pi*4*3 < v['removed_mm3'] < 13*19*11.5

@pytest.mark.parametrize('c',[dict(center_mm=(1,20,20)),dict(center_mm=(60,20,20)),dict(center_mm=(20,20,20),size_mm=(39,10,10)),dict(center_mm=(12,20,20),angle_deg=90,size_mm=(18,30,8))])
def test_outside_or_wall(c):
    with pytest.raises(ValueError):cavity_glb(cube(),20,opts(spec(**c)))

def test_partition_and_existing_void():
    with pytest.raises(ValueError):cavity_glb(cube(),20,opts(spec(),spec(id='b',center_mm=(24,20,20))))
    out,_=cavity_glb(cube(),20,opts(spec()))
    with pytest.raises(ValueError):cavity_glb(out,20,opts(spec(id='b')))
    result,_=cavity_glb(out,20,opts(spec(id='b',center_mm=(29,20,20),size_mm=(8,8,8))));assert analyze_glb(result)['closed_edge_manifold']

@pytest.mark.parametrize('kw',[dict(size_mm=(0,5,5)),dict(kind='cylinder'),dict(support_height_mm=3),dict(posts=[CavityPost(xy_mm=(0,0))]),dict(support_height_mm=3,posts=[CavityPost(xy_mm=(7,0))]),dict(support_height_mm=3,posts=[CavityPost(xy_mm=(0,0),pilot_mm=4,pilot_depth_mm=3)])])
def test_invalid_specs(kw):
    with pytest.raises(ValueError):spec(**kw)

def test_open_and_invalid_scale():
    with pytest.raises(ValueError):cavity_glb(cube(F[:-1]),20,opts(spec()))
    with pytest.raises(ValueError):cavity_glb(cube(),0,opts(spec()))

def test_archive(tmp_path):
    from types import SimpleNamespace
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);src=cube();a=store.add('p',src,name='cube',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'options_json':opts(spec()).model_dump_json()}
    r=c.post('/organic/cavity',data={**base,'section_mm':'20.6'});assert r.status_code==200 and len(store.list('p'))==1
    r=c.post('/organic/cavity',data={**base,'save':'true'});assert r.status_code==200,r.text;assert r.json()['asset']['parent_id']==a.id and store.read('p',a.id)[1]==src and len(store.list('p'))==2

def test_post_top_and_blind_pilot():
    from forma.services.mesh_cavity import _winding
    c=spec(support_height_mm=3,posts=[CavityPost(xy_mm=(0,0),diameter_mm=4,pilot_mm=1.5,pilot_depth_mm=2)])
    out,_=cavity_glb(cube(),20,opts(c));tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(out)[3]])*20
    # component bottom z=16, post floor z=13, pilot open to cavity from z=14 to 16
    for p,w in [((12,20,13.5),1),((12,20,15),0),((13.5,20,15),1),((13.5,20,16.3),0),((15,20,15),0)]:
        assert _winding(tri,p)==pytest.approx(w,abs=1e-5)

def test_rotation_and_partition_gap():
    c=spec(center_mm=(20,20,20),size_mm=(8,14,5),angle_deg=45)
    _,r=cavity_glb(cube(),20,opts(c));lo,hi=np.array(r['cavities'][0]['bounds_mm']);assert hi[0]-lo[0]==pytest.approx(24/np.sqrt(2));assert hi[1]-lo[1]==pytest.approx(24/np.sqrt(2))

def test_cavity_inside_existing_empty_volume_rejected():
    from forma.services.mesh_shell import shell_glb,ShellOptions
    shell,_=shell_glb(cube(),20,ShellOptions(wall_mm=3,pitch_mm=.6))
    with pytest.raises(ValueError):cavity_glb(shell,20,opts(spec(center_mm=(20,20,20),size_mm=(4,4,4))))
