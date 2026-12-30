import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
from shapely.geometry import Point
from test_mesh_editing import cube,F
from forma.services.mesh_grid import MeshGridOptions,KeepOut,_cells,_frame,_raster,grid_glb
from forma.services.mesh_shell import ShellOptions,shell_glb
from forma.services.mesh_editing import load,analyze_glb
from forma.services.mesh_segmentation import unpack,pack

BASE=dict(center_mm=(20,20,40),normal=(0,0,1),x_dir=(1,0,0),width_mm=30,height_mm=30,front_mm=3,depth_mm=14,voxel_mm=.6,pitch_mm=8,web_mm=2,border_mm=2)

def options(**kwargs):return MeshGridOptions(**{**BASE,**kwargs})

@pytest.fixture(scope='module')
def shell():return shell_glb(cube(),20,ShellOptions(wall_mm=3,pitch_mm=.6))[0]

@pytest.mark.parametrize('pattern',['hex','square','round','diamond','triangle','voronoi'])
def test_cells_no_overlap_and_min_web(pattern):
    o=options(pattern=pattern);cells=_cells(o);assert cells
    for i,a in enumerate(cells):
        assert a.is_valid and a.area>0
        for b in cells[i+1:]:assert a.distance(b)>=o.web_mm-1e-7
    assert [a.wkb for a in cells]==[a.wkb for a in _cells(o)]

def test_keepout_and_variable_pitch():
    o=options(pattern='square',width_mm=60,height_mm=35,pitch_mm=12,pitch_right_mm=6,keepouts=[KeepOut(center_mm=(13,0),radius_mm=3)])
    cells=_cells(o);left=[c for c in cells if c.centroid.x<0];right=[c for c in cells if c.centroid.x>0]
    assert len(right)>len(left)>0
    assert all(c.distance(Point(13,0))>=4.2-1e-6 for c in cells)
    assert min(c.bounds[0] for c in right)>=o.web_mm/2 and max(c.bounds[2] for c in left)<=-o.web_mm/2

@pytest.mark.parametrize('extra',[dict(web_mm=.5),dict(pitch_mm=3),dict(border_mm=.2),dict(pitch_right_mm=3),dict(width_mm=3)])
def test_invalid_options(extra):
    with pytest.raises(ValueError):options(**extra)

def test_frame_normal_and_orientation():
    assert np.allclose(_frame(options(normal=(2,3,4),x_dir=(1,0,0))).T@_frame(options(normal=(2,3,4),x_dir=(1,0,0))),np.eye(3))
    with pytest.raises(ValueError):_frame(options(normal=(1,0,0),x_dir=(1,0,0)))

def winding(data,point):
    tri=np.concatenate([a['POSITION'][f] for a,f,_ in load(data)[3]]).astype(float)*20-np.asarray(point)
    a,b,c=tri.transpose(1,0,2);la,lb,lc=np.linalg.norm(tri,axis=2).T
    num=np.einsum('ij,ij->i',a,np.cross(b,c));den=la*lb*lc+np.einsum('ij,ij->i',a,b)*lc+np.einsum('ij,ij->i',b,c)*la+np.einsum('ij,ij->i',c,a)*lb
    return np.sum(2*np.arctan2(num,den))/(4*np.pi)

def test_grid_wall_and_far_wall(shell):
    o=options(pattern='square');out,r=grid_glb(shell,20,o)
    assert r['holes']>0 and r['removed_voxel_mm3']>0 and r['topology']['closed_edge_manifold']
    assert analyze_glb(out)['closed_edge_manifold'] and r['texture_preserved'] is False
    assert abs(winding(shell,(20,20,38))-1)<1e-5 and abs(winding(out,(20,20,38)))<1e-5
    assert abs(winding(out,(20,20,2))-1)<1e-5 and abs(winding(out,(24,20,38))-1)<1e-5
    d,b=unpack(shell);dd,bb=unpack(out);assert bb[:len(b)]==b and dd['nodes']==d['nodes']
    assert dd['meshes'][0]['extras']['forma_mesh_grid']['source_sha256']==r['source_sha256']
    assert 'TEXCOORD_0' not in load(out)[3][0][0]
    assert grid_glb(shell,20,o)[0]==out

def test_solid_open_or_wrong_depth_refused(shell):
    for data,opt in [(cube(),options()),(cube(F[:-1]),options()),(shell,options(depth_mm=3)),(shell,options(center_mm=(100,100,100)))]:
        with pytest.raises(ValueError):grid_glb(data,20,opt)

def test_curved_real_source():
    path=Path(__file__).resolve().parents[2]/'examples/organic-shell-demo/shell.glb';data=path.read_bytes()
    out,r=grid_glb(data,20,options(center_mm=(0,0,0),normal=(0,1,0),width_mm=30,height_mm=40,front_mm=40,depth_mm=20,pitch_mm=7,pattern='triangle'))
    assert r['holes']>=2 and analyze_glb(out)['closed_edge_manifold']

def test_api_preview_and_archive(tmp_path,shell):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from forma.api.routers.organic import router
    from forma.services.organic_assets import OrganicArchive
    store=OrganicArchive(tmp_path);a=store.add('p',shell,name='shell',mm_per_unit=20);app=FastAPI();app.include_router(router);app.state.settings=SimpleNamespace(organic_data=tmp_path);app.state.services=SimpleNamespace(projects=SimpleNamespace(get=lambda id:None));c=TestClient(app)
    base={'project_id':'p','asset_id':a.id,'options_json':options(pattern='square').model_dump_json()}
    r=c.post('/organic/grid',data=base);assert r.status_code==200 and len(store.list('p'))==1
    r=c.post('/organic/grid',data={**base,'save':'true'});assert r.status_code==200,r.text;result=r.json();assert result['asset']['parent_id']==a.id and result['report']['holes']>0 and len(store.list('p'))==2 and store.read('p',a.id)[1]==shell


def test_exact_resolution_threshold():
    assert options(voxel_mm=.8,web_mm=2.4,border_mm=2.4).web_mm==2.4
